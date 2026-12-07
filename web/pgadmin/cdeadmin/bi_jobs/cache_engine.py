##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Cached and local datasources in the local BI database (docs/ANALYTICS_JOB_MODEL.md sections 5 and 7).

The engine pulls rows from a *remote reader* (an object with ``columns(ds)`` and ``rows(ds, ...)``, supplied by the caller
so this module never touches a connection or a credential) into tables of ``bi_local.fdb``:

* **replace** refresh loads a new revision table and then swaps the catalog pointer, so readers never see a half-loaded
  copy; the previous revision is kept as a snapshot when the datasource keeps history, otherwise dropped.
* **keyed** refresh merges rows by key (optionally only those newer than an incremental column).
* a refresh that fails keeps the last good copy and marks it stale (the DDN rule: stale, never an empty success).
* retention, maximum size, first-pull limit, schema drift and redaction are applied here.
* a **local** datasource is a table that exists only here and may be written to; a *keyed* cache may be written to as an
  overlay that survives refreshes and is merged on read (the rows are marked locally edited).

Writes never go to a remote database.  Everything here is FirebirdSQL.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import threading
from typing import Any, Callable, Iterable, Mapping, Protocol

from .errors import BIJobError
from .join_engine import build_join_sql, right_key_sql
from .local_query import DEFAULT_ROW_CAP, build_local_query
from .local_store import LocalBiStore, quote, utcnow
from .type_map import TypeChoiceNeeded, plan_columns

LOADED_AT = '_BI_LOADED_AT'
SEQ = '_BI_SEQ'
BATCH = 500
STATES = ('empty', 'refreshing', 'current', 'stale', 'partial', 'failed')


# A route builds a new CacheEngine for every request, so the guards that keep two threads (a manual refresh and the scheduler) from working
# on the same cache at once live here, shared by every engine of the process.
_REFRESH_LOCKS: dict[str, threading.Lock] = {}
_GUARD = threading.Lock()
_ENSURE = threading.Lock()


def _refresh_lock(key: str) -> threading.Lock:
    with _GUARD:
        return _REFRESH_LOCKS.setdefault(key, threading.Lock())


class SchemaDrift(BIJobError):
    """The remote table changed shape and the datasource says to stop."""


class RemoteReader(Protocol):
    def columns(self, ds: Mapping) -> list[dict]: ...
    def rows(self, ds: Mapping, *, columns: list[str], since: Any = None, limit: int | None = None) -> Iterable[Mapping]: ...


def identity_key(ds: Mapping) -> str:
    """What makes two caches the same copy: connection, object, columns and filter (docs section 5.2)."""
    cols = sorted(c['name'] for c in ds.get('columns') or [] if not c.get('redacted'))
    payload = {'conn': ds.get('connection_ref'), 'object': ds.get('object'), 'columns': cols, 'filter': ds.get('filter'),
               'sort': ds.get('sort'), 'limit': ds.get('limit'), 'mode': ds.get('mode')}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:16]


def cache_id_for(job_id: str, ds: Mapping) -> str:
    """A shareable cache is identified by what it holds; a private one belongs to its job and datasource."""
    if ds['mode'] == 'cached' and (ds.get('cache') or {}).get('share') == 'shareable':
        return 'S' + identity_key(ds)
    return 'J' + hashlib.sha256(f'{job_id}/{ds["name"]}'.encode()).hexdigest()[:15]


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def _is_stale(cat: Mapping, ds: Mapping, now) -> bool:
    if cat['state'] == 'stale':
        return True
    after = (ds.get('cache') or {}).get('stale_after_seconds')
    last = cat.get('last_success_at')
    return bool(after and last and (now - last).total_seconds() > after)


class CacheEngine:
    def __init__(self, store: LocalBiStore, reader: RemoteReader | None = None, *, clock: Callable[[], datetime.datetime] = utcnow):
        self.store, self.reader, self.clock = store, reader, clock

    # ---- catalog ----------------------------------------------------------------------------------------------------
    def _row(self, conn, cache_id):
        cur = conn.execute('SELECT * FROM BI_CACHE WHERE CACHE_ID = ?', (cache_id,))
        r = cur.fetchone()
        return None if r is None else _plain(dict(r))

    def ensure(self, job_id: str, ds: Mapping) -> dict:
        cache_id = cache_id_for(job_id, ds)
        with _ENSURE, self.store.lock:
            conn = self.store.connect()
            try:
                row = self._row(conn, cache_id)
                if row is None:
                    conn.execute(
                        'INSERT INTO BI_CACHE (CACHE_ID, JOB_ID, DATASOURCE, IDENTITY_KEY, KIND, STATE, CREATED_AT, SETTINGS_JSON) '
                        'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                        (cache_id, job_id, ds['name'], identity_key(ds), ds['mode'], 'empty', self.clock(), _json(ds.get('cache') or {})))
                    conn.commit()
                    row = self._row(conn, cache_id)
                return row
            finally:
                conn.close()

    def peek(self, job_id: str, ds: Mapping) -> dict | None:
        """The cache row of a datasource if it has one; unlike ``status`` it never creates the row (the Monitor only reads)."""
        conn = self.store.connect()
        try:
            return self._row(conn, cache_id_for(job_id, ds))
        finally:
            conn.close()

    def status(self, job_id: str, ds: Mapping) -> dict:
        row = self.ensure(job_id, ds)
        row['stale'] = _is_stale(row, ds, self.clock())
        row['schema'] = json.loads(row['schema_json']) if row.get('schema_json') else []
        return row

    def log(self, cache_id: str, limit: int = 50) -> list[dict]:
        conn = self.store.connect()
        try:
            return [_plain(dict(r)) for r in conn.execute(
                f'SELECT FIRST {int(limit)} * FROM BI_REFRESH_LOG WHERE CACHE_ID = ? ORDER BY LOG_ID DESC', (cache_id,)).fetchall()]
        finally:
            conn.close()

    # ---- structure --------------------------------------------------------------------------------------------------
    def _selected(self, ds: Mapping) -> list[dict]:
        remote = self.reader.columns(ds)
        redact = {c['name'] for c in ds.get('columns') or [] if c.get('redacted')} | set((ds.get('cache') or {}).get('protect', {}).get('redact') or [])
        wanted = [c['name'] for c in ds.get('columns') or [] if not c.get('hidden') and not c.get('redacted')]
        by_name = {c['name']: c for c in remote}
        picked = [by_name[n] for n in wanted if n in by_name] if wanted else [c for c in remote if c['name'] not in redact]
        return [c for c in picked if c['name'] not in redact]

    def _create_table(self, conn, table, local_cols, key_cols):
        defs = [f'{quote(c["name"])} {c["type"]}' for c in local_cols]
        defs += [f'{quote(LOADED_AT)} TIMESTAMP', f'{quote(SEQ)} BIGINT GENERATED BY DEFAULT AS IDENTITY']
        if key_cols:
            defs.append('PRIMARY KEY (' + ', '.join(quote(k) for k in key_cols) + ')')
        conn.execute(f'CREATE TABLE {quote(table)} ({", ".join(defs)})')
        conn.commit()

    # ---- refresh ----------------------------------------------------------------------------------------------------
    def refresh(self, job_id: str, ds: Mapping, *, trigger: str = 'manual') -> dict:
        """Refresh a cached datasource.  Two refreshes of the same cache never run together: the second waits for the first."""
        if ds['mode'] != 'cached':
            raise BIJobError('only a cached datasource is refreshed', path=ds['name'])
        if self.reader is None:
            raise BIJobError('no remote reader is available', path=ds['name'])
        with _refresh_lock(f'{getattr(self.store, "path", "")}:{cache_id_for(job_id, ds)}'):
            return self._refresh(job_id, ds, trigger)

    def _refresh(self, job_id: str, ds: Mapping, trigger: str) -> dict:
        cat = self.ensure(job_id, ds)
        cache_id, cache = cat['cache_id'], ds['cache']
        started = self.clock()
        method = cache['refresh']['method']
        if method == 'replace' and self._edit_count(cache_id):
            raise BIJobError('a full replace would discard local edits; refresh by key instead', path=ds['name'])
        self._set(cache_id, STATE='refreshing')
        try:
            result = self._load(job_id, ds, cat)
        except Exception as error:                       # keep the last good copy and say so
            return self._failed(cat, ds, started, trigger, error)
        finished = self.clock()
        self._set(cache_id, STATE=result['state'], NUM_ROWS=result['rows_total'], NUM_BYTES=result['bytes'],
                  LAST_REFRESH_AT=finished, LAST_SUCCESS_AT=finished, FAILURE_COUNT=0, LAST_ERROR=None)
        self._log(cache_id, started, finished, trigger, 'ok' if result['state'] == 'current' else result['state'],
                  result['rows_loaded'], result.get('message', ''))
        return {**result, 'cache_id': cache_id, 'outcome': 'ok'}

    def _failed(self, cat, ds, started, trigger, error) -> dict:
        cache_id = cat['cache_id']
        failures = int(cat['failure_count']) + 1
        had_copy = bool(cat.get('table_name'))
        message = str(error)[:480]
        self._set(cache_id, STATE='stale' if had_copy else 'failed', FAILURE_COUNT=failures, LAST_ERROR=message,
                  LAST_REFRESH_AT=self.clock())
        self._log(cache_id, started, self.clock(), trigger, 'failed', 0, message)
        alert_after = ds['cache']['failure']['alert_after']
        return {'cache_id': cache_id, 'outcome': 'failed', 'state': 'stale' if had_copy else 'failed', 'error': message,
                'failure_count': failures, 'alert': bool(alert_after and failures >= alert_after),
                'retry': failures <= ds['cache']['failure']['retries']}

    def _load(self, job_id, ds, cat) -> dict:
        cache = ds['cache']
        local_cols, need = plan_columns(self._selected(ds), cache.get('type_choices'))
        if need:
            raise TypeChoiceNeeded(need)
        stored = json.loads(cat['schema_json']) if cat.get('schema_json') else None
        method = cache['refresh']['method']
        key_cols = cache['refresh']['key'] if method == 'keyed' else []
        missing_key = [k for k in key_cols if k not in {c['name'] for c in local_cols}]
        if missing_key:
            raise BIJobError(f'key column {missing_key[0]} is not among the cached columns', path=ds['name'])
        drift = stored is not None and [(c['name'], c['type']) for c in stored] != [(c['name'], c['type']) for c in local_cols]
        if drift and cache['schema_drift'] == 'stop':
            raise SchemaDrift('the remote table changed shape; review the datasource before refreshing', path=ds['name'])
        rebuild = cat.get('table_name') is None or method == 'replace' or drift
        limit = cache.get('first_pull_limit') if cat.get('table_name') is None else None
        max_rows = cache['max_size']['rows']
        on_limit = cache['max_size']['on_limit']
        cap = limit
        if max_rows and on_limit == 'stop':
            cap = min(cap, max_rows) if cap else max_rows
        names = [c['name'] for c in local_cols]
        types = {c['name']: c['type'] for c in local_cols}
        since = None
        if not rebuild and cache['refresh'].get('incremental_column'):
            since = self._max_value(cat['table_name'], cache['refresh']['incremental_column'])
        now = self.clock()
        rev = int(cat['revision']) + 1 if rebuild else int(cat['revision'])
        table = f'BIC_{cat["cache_id"][:14]}_{rev}' if rebuild else cat['table_name']
        loaded = size = 0
        partial = False
        message = ''
        conn = self.store.connect()
        try:
            if rebuild:
                self._create_table(conn, table, local_cols, key_cols)
            insert = (f'INSERT INTO {quote(table)} (' + ', '.join(quote(n) for n in names + [LOADED_AT]) + ') VALUES (' +
                      ', '.join('?' for _ in names + [LOADED_AT]) + ')')
            merge = self._upsert_sql(table, names, key_cols) if key_cols and not rebuild else None
            batch = []
            for row in self.reader.rows(ds, columns=names, since=since, limit=cap + 1 if cap else None):
                if cap and loaded >= cap:
                    partial = True
                    message = f'stopped at the limit of {cap} rows'
                    break
                values = [_coerce(row.get(n), types[n]) for n in names]
                size += sum(len(str(v)) for v in values)
                loaded += 1
                batch.append(values + [now])
                if len(batch) >= BATCH:
                    self._flush(conn, merge or insert, batch)
                    batch = []
            if batch:
                self._flush(conn, merge or insert, batch)
            conn.commit()
            self._apply_retention(conn, table, cache, now)
            if max_rows and on_limit == 'drop_oldest':
                self._drop_oldest(conn, table, max_rows)
            rows_total = int(conn.execute(f'SELECT COUNT(*) FROM {quote(table)}').fetchone()[0])
            conn.commit()
        except Exception:
            conn.rollback()
            if rebuild:
                self._drop_quietly(conn, table)
            raise
        finally:
            conn.close()
        if rebuild:
            self._swap(cat, table, rev, rows_total, local_cols, cache, now)
        else:
            self._set(cat['cache_id'], SCHEMA_JSON=_json(local_cols))
        state = 'partial' if partial else 'current'
        return {'state': state, 'rows_loaded': loaded, 'rows_total': rows_total, 'bytes': size, 'message': message,
                'revision': rev, 'method': 'replace' if rebuild else 'keyed'}

    @staticmethod
    def _upsert_sql(table, names, key_cols):
        """UPDATE OR INSERT ... MATCHING: Firebird's keyed merge, with plain bound parameters."""
        cols = names + [LOADED_AT]
        return (f'UPDATE OR INSERT INTO {quote(table)} (' + ', '.join(quote(c) for c in cols) + ') VALUES (' +
                ', '.join('?' for _ in cols) + ') MATCHING (' + ', '.join(quote(k) for k in key_cols) + ')')

    @staticmethod
    def _flush(conn, sql, batch):
        for values in batch:
            conn.execute(sql, values)

    # ---- helpers (defined after the merge builder is bound) ------------------------------------------------------------
    def _set(self, cache_id, **fields):
        with self.store.lock:
            conn = self.store.connect()
            try:
                sets = ', '.join(f'{k} = ?' for k in fields)
                conn.execute(f'UPDATE BI_CACHE SET {sets} WHERE CACHE_ID = ?', tuple(fields.values()) + (cache_id,))
                conn.commit()
            finally:
                conn.close()

    def _log(self, cache_id, started, finished, trigger, outcome, rows, message):
        conn = self.store.connect()
        try:
            conn.execute('INSERT INTO BI_REFRESH_LOG (CACHE_ID, STARTED_AT, FINISHED_AT, TRIGGER_KIND, OUTCOME, ROWS_LOADED, MESSAGE) '
                         'VALUES (?, ?, ?, ?, ?, ?, ?)', (cache_id, started, finished, trigger[:12], outcome[:12], rows, (message or '')[:480]))
            conn.commit()
        finally:
            conn.close()

    # ---- load helpers -----------------------------------------------------------------------------------------------
    def _max_value(self, table, column):
        conn = self.store.connect()
        try:
            return conn.execute(f'SELECT MAX({quote(column)}) FROM {quote(table)}').fetchone()[0]
        finally:
            conn.close()

    @staticmethod
    def _apply_retention(conn, table, cache, now):
        days = cache.get('retention_days')
        if days:
            conn.execute(f'DELETE FROM {quote(table)} WHERE {quote(LOADED_AT)} < ?', (now - datetime.timedelta(days=days),))
            conn.commit()

    @staticmethod
    def _drop_oldest(conn, table, max_rows):
        total = int(conn.execute(f'SELECT COUNT(*) FROM {quote(table)}').fetchone()[0])
        extra = total - max_rows
        if extra > 0:
            conn.execute(f'DELETE FROM {quote(table)} WHERE {quote(SEQ)} IN '
                         f'(SELECT FIRST {int(extra)} {quote(SEQ)} FROM {quote(table)} ORDER BY {quote(SEQ)})')
            conn.commit()

    def _drop_quietly(self, conn, table):
        try:
            conn.execute(f'DROP TABLE {quote(table)}')
            conn.commit()
        except Exception:                                  # the table may never have been created
            conn.rollback()

    def _swap(self, cat, table, rev, rows_total, local_cols, cache, now):
        """Point the catalog at the new revision; keep the old one as a snapshot or drop it."""
        previous = cat.get('table_name')
        conn = self.store.connect()
        try:
            keep = cache['history']['snapshots']
            if previous and keep > 0:
                conn.execute('UPDATE OR INSERT INTO BI_CACHE_SNAPSHOT (CACHE_ID, REVISION, TABLE_NAME, NUM_ROWS, TAKEN_AT) '
                             'VALUES (?, ?, ?, ?, ?) MATCHING (CACHE_ID, REVISION)',
                             (cat['cache_id'], int(cat['revision']), previous, int(cat['num_rows']), now))
            conn.execute('UPDATE BI_CACHE SET TABLE_NAME = ?, REVISION = ?, SCHEMA_JSON = ? WHERE CACHE_ID = ?',
                         (table, rev, _json(local_cols), cat['cache_id']))
            conn.commit()
            if previous and keep <= 0:
                self._drop_quietly(conn, previous)
            self._prune_snapshots(conn, cat['cache_id'], cache, now)
        finally:
            conn.close()

    def _prune_snapshots(self, conn, cache_id, cache, now):
        keep, max_age = cache['history']['snapshots'], cache['history'].get('max_age_days')
        rows = conn.execute('SELECT REVISION, TABLE_NAME, TAKEN_AT FROM BI_CACHE_SNAPSHOT WHERE CACHE_ID = ? ORDER BY REVISION DESC',
                            (cache_id,)).fetchall()
        for index, r in enumerate(rows):
            too_many = index >= max(keep, 0)
            too_old = bool(max_age and (now - r['taken_at']).days >= max_age)
            if too_many or too_old:
                self._drop_quietly(conn, r['table_name'])
                conn.execute('DELETE FROM BI_CACHE_SNAPSHOT WHERE CACHE_ID = ? AND REVISION = ?', (cache_id, r['revision']))
                conn.commit()

    def snapshots(self, cache_id: str) -> list[dict]:
        conn = self.store.connect()
        try:
            return [_plain(dict(r)) for r in conn.execute(
                'SELECT * FROM BI_CACHE_SNAPSHOT WHERE CACHE_ID = ? ORDER BY REVISION DESC', (cache_id,)).fetchall()]
        finally:
            conn.close()

    # ---- local datasources and overlay edits ------------------------------------------------------------------------
    def ensure_local(self, job_id: str, ds: Mapping) -> dict:
        """Create the table of a local (cache-only) datasource from its column list."""
        if ds['mode'] != 'local':
            raise BIJobError('not a local datasource', path=ds['name'])
        cat = self.ensure(job_id, ds)
        if cat.get('table_name'):
            return cat
        cols = [{'name': c['name'], 'type': _local_type(c.get('type')), 'primary_key': c.get('primary_key')} for c in ds['columns']]
        table = f'BIL_{cat["cache_id"][:14]}'
        conn = self.store.connect()
        try:
            self._create_table(conn, table, cols, [c['name'] for c in cols if c['primary_key']])
        finally:
            conn.close()
        self._set(cat['cache_id'], TABLE_NAME=table, STATE='current', SCHEMA_JSON=_json(cols), LAST_SUCCESS_AT=self.clock())
        return self.ensure(job_id, ds)

    def _edit_count(self, cache_id) -> int:
        conn = self.store.connect()
        try:
            return int(conn.execute('SELECT COUNT(*) FROM BI_LOCAL_EDIT WHERE CACHE_ID = ?', (cache_id,)).fetchone()[0])
        finally:
            conn.close()

    def write(self, job_id: str, ds: Mapping, kind: str, values: Mapping, *, user: str = '') -> dict:
        """Apply a declared write action.  Local: directly on the table.  Keyed cache: as an overlay edit."""
        if not ds.get('writable'):
            raise BIJobError('this datasource is not writable', path=ds['name'])
        action = next((a for a in ds['write_actions'] if a['kind'] == kind), None)
        if action is None:
            raise BIJobError(f'the write action {kind} is not declared', path=ds['name'])
        names = {c['name'] for c in ds['columns']}
        unknown = [k for k in values if k not in names]
        if unknown:
            raise BIJobError(f'unknown column {unknown[0]}', path=ds['name'])
        key = {k: values.get(k) for k in action['key']}
        if kind in ('update', 'delete') and any(v is None for v in key.values()):
            raise BIJobError('the key value is required', path=ds['name'])
        if ds['mode'] == 'local':
            self.ensure_local(job_id, ds)
            return self._write_local(job_id, ds, kind, dict(values), key)
        cat = self.ensure(job_id, ds)
        conn = self.store.connect()
        try:
            conn.execute('INSERT INTO BI_LOCAL_EDIT (CACHE_ID, OP, KEY_JSON, ROW_JSON, EDITED_AT, EDITED_BY) VALUES (?, ?, ?, ?, ?, ?)',
                         (cat['cache_id'], kind, _json(key), _json(dict(values)), self.clock(), user[:80]))
            conn.commit()
        finally:
            conn.close()
        return {'ok': True, 'overlay': True}

    def _write_local(self, job_id, ds, kind, values, key):
        cat = self.ensure(job_id, ds)
        table = cat['table_name']
        conn = self.store.connect()
        try:
            if kind == 'insert':
                cols = list(values)
                conn.execute(f'INSERT INTO {quote(table)} (' + ', '.join(quote(c) for c in cols + [LOADED_AT]) + ') VALUES (' +
                             ', '.join('?' for _ in cols + [LOADED_AT]) + ')', [_clean(values[c]) for c in cols] + [self.clock()])
            elif kind == 'update':
                sets = [c for c in values if c not in key]
                if sets:
                    conn.execute(f'UPDATE {quote(table)} SET ' + ', '.join(f'{quote(c)} = ?' for c in sets) + ' WHERE ' +
                                 ' AND '.join(f'{quote(k)} = ?' for k in key), [_clean(values[c]) for c in sets] + [key[k] for k in key])
            else:
                conn.execute(f'DELETE FROM {quote(table)} WHERE ' + ' AND '.join(f'{quote(k)} = ?' for k in key), [key[k] for k in key])
            conn.commit()
            count = int(conn.execute(f'SELECT COUNT(*) FROM {quote(table)}').fetchone()[0])
        finally:
            conn.close()
        self._set(cat['cache_id'], NUM_ROWS=count, LAST_SUCCESS_AT=self.clock())
        return {'ok': True, 'overlay': False, 'rows': count}

    # ---- reading ----------------------------------------------------------------------------------------------------
    def read(self, job_id: str, ds: Mapping, *, columns: list[str] | None = None, where: Mapping | None = None,
             limit: int | None = None, order: list[str] | None = None, hide: Iterable[str] = (),
             row_filter: Callable[[Mapping], bool] | None = None) -> dict:
        """Rows of a cached or local datasource, overlay edits merged, hidden columns removed, row policy applied."""
        cat = self.ensure_local(job_id, ds) if ds['mode'] == 'local' else self.ensure(job_id, ds)
        if not cat.get('table_name'):
            return {'columns': columns or [], 'rows': [], 'state': cat['state'], 'stale': False, 'locally_edited': 0}
        schema = [c['name'] for c in json.loads(cat['schema_json'])]
        hidden = set(hide)
        names = [c for c in (columns or schema) if c in schema and c not in hidden]
        sql = f'SELECT {", ".join(quote(n) for n in schema)} FROM {quote(cat["table_name"])}'
        params = []
        base_where = {k: v for k, v in (where or {}).items() if k in schema}
        if base_where:
            sql += ' WHERE ' + ' AND '.join(f'{quote(k)} = ?' for k in base_where)
            params = list(base_where.values())
        if order:
            sql += ' ORDER BY ' + ', '.join(f'{quote(o.lstrip("-"))}{" DESC" if o.startswith("-") else ""}' for o in order if o.lstrip('-') in schema)
        conn = self.store.connect()
        try:
            rows = [{c: _plain_value(r[c]) for c in schema} for r in conn.execute(sql, params).fetchall()]
            edits = [dict(e) for e in conn.execute('SELECT * FROM BI_LOCAL_EDIT WHERE CACHE_ID = ? ORDER BY EDIT_ID', (cat['cache_id'],)).fetchall()]
        finally:
            conn.close()
        edited = set()
        key_cols = (ds.get('cache') or {}).get('refresh', {}).get('key') or [c['name'] for c in ds.get('columns', []) if c.get('primary_key')]
        for e in edits:
            key, values = json.loads(e['key_json']), json.loads(e['row_json'] or '{}')
            match = lambda r: all(r.get(k) == v for k, v in key.items())          # noqa: E731
            if e['op'] == 'delete':
                rows = [r for r in rows if not match(r)]
            elif e['op'] == 'update':
                for r in rows:
                    if match(r):
                        r.update(values)
                        edited.add(tuple(r.get(k) for k in key_cols))
            else:
                ikey = {k: values.get(k) for k in key_cols}
                rows = [r for r in rows if not all(r.get(k) == v for k, v in ikey.items())] if ikey else rows
                rows.append({c: values.get(c) for c in schema})
                edited.add(tuple(values.get(k) for k in key_cols))
        if where:
            rows = [r for r in rows if all(r.get(k) == v for k, v in where.items() if k in schema)]
        if row_filter:
            rows = [r for r in rows if row_filter(r)]
        if limit:
            rows = rows[:limit]
        out_rows = [[r.get(n) for n in names] + [tuple(r.get(k) for k in key_cols) in edited] for r in rows]
        return {'columns': names + ['_locally_edited'], 'rows': out_rows, 'state': cat['state'], 'locally_edited': len(edited),
                'stale': _is_stale(cat, ds, self.clock()), 'last_success_at': cat.get('last_success_at')}

    # ---- joins ------------------------------------------------------------------------------------------------------
    def read_joined(self, job_id: str, ds: Mapping, sources: Mapping[str, Mapping], *, limit: int | None = None) -> dict:
        """Rows of a joined datasource, computed in the local BI database over the cached copies of its inputs (FirebirdSQL).

        Inputs with row or column security, and hidden or redacted columns, are refused rather than joined around; local edits of an
        input are not part of the join and are reported, as are repeated join keys that would multiply rows.
        """
        derived = ds['derived']
        cats: dict[str, dict] = {}
        for name in derived['inputs']:
            src = sources.get(name)
            if src is None or src.get('mode') not in ('cached', 'local'):
                raise BIJobError(f'join input {name} must be a cached or local datasource', path=ds['name'])
            if (src.get('security') or {}).get('policies'):
                raise BIJobError(f'datasource {name} has row or column security and cannot be joined yet', path=ds['name'])
            cats[name] = self.ensure_local(job_id, src) if src['mode'] == 'local' else self.ensure(job_id, src)
        for c in derived['select']:
            col = next((x for x in sources[c['source']].get('columns', []) if x['name'] == c['column']), None)
            if col is not None and (col.get('hidden') or col.get('redacted')):
                raise BIJobError(f'column {c["column"]} of {c["source"]} is hidden or redacted and cannot be an output column', path=ds['name'])
        names = [c['as'] for c in derived['select']]
        empty = [n for n, cat in cats.items() if not cat.get('table_name')]
        if empty:
            return {'columns': names + ['_locally_edited'], 'rows': [], 'state': 'empty', 'stale': False, 'locally_edited': 0,
                    'warnings': [{'kind': 'empty', 'source': n, 'message': f'datasource {n} has no data yet; refresh it'} for n in empty]}
        schema = {n: [c['name'] for c in json.loads(cat['schema_json'])] for n, cat in cats.items()}
        table = {n: cat['table_name'] for n, cat in cats.items()}
        sql = build_join_sql(derived, schema.__getitem__, table.__getitem__, limit=limit)
        warnings: list[dict] = []
        for n, cat in cats.items():
            edits = self._edit_count(cat['cache_id'])
            if edits:
                warnings.append({'kind': 'local_edits', 'source': n, 'message': f'{edits} local edit(s) of {n} are not included in the join'})
        conn = self.store.connect()
        try:
            for j in derived['joins']:
                repeated = int(conn.execute(right_key_sql(j, schema.__getitem__, table.__getitem__)).fetchone()[0])
                if repeated and j['cardinality'] != 'many_to_many' and j['cardinality'] != 'one_to_many':
                    declared = j['cardinality'] != 'undeclared'
                    warnings.append({'kind': 'fan_out', 'source': j['source'], 'message': (
                        f'{repeated} key value(s) of {j["source"]} occur more than once, so rows of the left side repeat'
                        + (f' (declared {j["cardinality"].replace("_to_", " to ")})' if declared else ''))})
            rows = [[_plain_value(r[n]) for n in names] + [False] for r in conn.execute(sql).fetchall()]
        finally:
            conn.close()
        stale = any(_is_stale(cat, sources[n], self.clock()) for n, cat in cats.items())
        state = next((cat['state'] for cat in cats.values() if cat['state'] != 'current'), 'current')
        if stale:
            warnings.append({'kind': 'stale', 'source': '', 'message': 'at least one input is stale'})
        return {'columns': names + ['_locally_edited'], 'rows': rows, 'state': state, 'stale': stale, 'locally_edited': 0, 'warnings': warnings,
                'sql': sql}

    # ---- local queries ---------------------------------------------------------------------------------------------
    def read_query(self, job_id: str, ds: Mapping, sources: Mapping[str, Mapping], *, values: Mapping | None = None,
                   limit: int | None = DEFAULT_ROW_CAP, timeout: float | None = None) -> dict:
        """Rows of a query datasource that runs locally (SQ-17): the structured query, written in FirebirdSQL by the one
        generator, over the cached copies of the datasources it names, with a row cap and a time limit (SQ-19, SQ-20).

        An input that is not cached or local, one with row or column security, or one with a hidden or redacted column is refused
        rather than read around.  Local edits of an input are not part of the query and are reported.
        """
        from ..sdk.query_guard import DEFAULT_TIMEOUT, Guard, QueryStopped, engine_cancel
        from ..providers import query_cancel  # noqa: F401  (registers how each engine stops a statement)
        obj = ds['object']
        cats: dict[str, dict] = {}
        for name in ds['inputs']:
            src = sources.get(name)
            if src is None or src.get('mode') not in ('cached', 'local'):
                raise BIJobError(f'query input {name} must be a cached or local datasource', path=ds['name'])
            if (src.get('security') or {}).get('policies'):
                raise BIJobError(f'datasource {name} has row or column security and cannot be queried locally yet', path=ds['name'])
            if any(c.get('hidden') or c.get('redacted') for c in src.get('columns', [])):
                raise BIJobError(f'datasource {name} has hidden or redacted columns and cannot be queried locally yet', path=ds['name'])
            cats[name] = self.ensure_local(job_id, src) if src['mode'] == 'local' else self.ensure(job_id, src)
        empty = [n for n, cat in cats.items() if not cat.get('table_name')]
        if empty:
            return {'columns': [], 'rows': [], 'state': 'empty', 'stale': False, 'locally_edited': 0, 'engine': 'firebird',
                    'warnings': [{'kind': 'empty', 'source': n, 'message': f'datasource {n} has no data yet; refresh it'} for n in empty]}
        table = {n: cat['table_name'] for n, cat in cats.items()}
        sql, params = build_local_query(obj['model'], ds['inputs'], table.__getitem__, values=values, limit=limit)
        warnings = [{'kind': 'local_edits', 'source': n, 'message': f'{c} local edit(s) of {n} are not included in the query'}
                    for n, cat in cats.items() if (c := self._edit_count(cat['cache_id']))]
        conn = self.store.connect()
        try:
            native = conn._native                       # the driver's connection: exact column names, and its cancel call
            guard = Guard(engine_cancel('firebird', native), timeout or DEFAULT_TIMEOUT)

            def run():
                cursor = native.cursor()
                try:
                    cursor.execute(sql, tuple(params))
                    return [d[0] for d in cursor.description or ()], cursor.fetchall()
                finally:
                    cursor.close()
            try:
                names, fetched = guard.run(run)
            except QueryStopped as exc:
                raise BIJobError(str(exc) or 'the query was stopped') from None
            except Exception as exc:                 # the engine's own refusal, such as its recursion depth limit
                raise BIJobError(f'the local query failed: {str(exc).strip()[:300]}') from None
            rows = [[_plain_value(item) for item in row] for row in fetched]
        finally:
            conn.close()
        stale = any(_is_stale(cat, sources[n], self.clock()) for n, cat in cats.items())
        state = next((cat['state'] for cat in cats.values() if cat['state'] != 'current'), 'current')
        if stale:
            warnings.append({'kind': 'stale', 'source': '', 'message': 'at least one input is stale'})
        if limit and len(rows) >= limit:
            warnings.append({'kind': 'row_cap', 'source': '', 'message': f'only the first {limit} rows are shown'})
        return {'columns': names, 'rows': rows, 'state': state, 'stale': stale, 'locally_edited': 0, 'warnings': warnings,
                'sql': sql, 'engine': 'firebird'}

    # ---- removal ----------------------------------------------------------------------------------------------------
    def purge(self, job_id: str, ds: Mapping) -> None:
        """Drop the cache tables, snapshots and edits of a datasource (a private cache is purged with its job)."""
        cache_id = cache_id_for(job_id, ds)
        conn = self.store.connect()
        try:
            row = self._row(conn, cache_id)
            if row is None:
                return
            for r in conn.execute('SELECT TABLE_NAME FROM BI_CACHE_SNAPSHOT WHERE CACHE_ID = ?', (cache_id,)).fetchall():
                self._drop_quietly(conn, r['table_name'])
            if row.get('table_name'):
                self._drop_quietly(conn, row['table_name'])
            for table in ('BI_CACHE_SNAPSHOT', 'BI_LOCAL_EDIT', 'BI_REFRESH_LOG'):
                conn.execute(f'DELETE FROM {table} WHERE CACHE_ID = ?', (cache_id,))
            conn.execute('DELETE FROM BI_CACHE WHERE CACHE_ID = ?', (cache_id,))
            conn.commit()
        finally:
            conn.close()


def _coerce(value, fb_type: str):
    """A value as it arrives (the typed result boundary delivers many types as text) to the Firebird column's type."""
    import datetime as _dt
    import decimal
    if value is None or not isinstance(value, str):
        return _clean(value)
    base = fb_type.split('(')[0].strip().upper()
    text = value.strip()
    try:
        if base in ('INTEGER', 'SMALLINT', 'BIGINT', 'INT128'):
            return int(text) if text != '' else None
        if base in ('NUMERIC', 'DECIMAL'):
            return decimal.Decimal(text) if text != '' else None
        if base in ('FLOAT', 'DOUBLE PRECISION'):
            return float(text) if text != '' else None
        if base == 'BOOLEAN':
            return text.lower() in ('1', 't', 'true', 'yes', 'y') if text != '' else None
        if base == 'DATE':
            return _dt.date.fromisoformat(text[:10]) if text != '' else None
        if base in ('TIMESTAMP', 'TIMESTAMP WITH TIME ZONE'):
            if text == '':
                return None
            moment = _dt.datetime.fromisoformat(text.replace('Z', '+00:00'))
            if base == 'TIMESTAMP':
                return moment.replace(tzinfo=None) if moment.tzinfo is None else moment.astimezone(_dt.timezone.utc).replace(tzinfo=None)
            # Firebird needs a *named* zone on a value with a time zone; an offset has none, so keep the instant in UTC
            from firebird.driver.types import get_timezone      # the driver's own named zones (zoneinfo ones carry no driver name)
            utc = get_timezone('UTC')
            return (moment.replace(tzinfo=utc) if moment.tzinfo is None else moment.astimezone(utc))
        if base in ('TIME', 'TIME WITH TIME ZONE'):
            return _dt.time.fromisoformat(text).replace(tzinfo=None) if text != '' else None
    except ValueError:
        raise BIJobError(f'a value does not fit its column type {fb_type}: {text[:40]!r}') from None
    return value


def _local_type(declared) -> str:
    from .type_map import map_type
    fb, _lossy, _note = map_type(declared or 'varchar(255)')
    return fb


def _clean(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, default=str)
    return value


def _plain_value(value):
    if hasattr(value, 'read'):
        value = value.read()
    return value


def _plain(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        out[k] = _plain_value(v)
    return out
