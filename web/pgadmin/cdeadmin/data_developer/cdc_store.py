##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local store of capture flows, their saved snapshot, their events and their passes, ``capture.fdb`` (docs/DATA_DEVELOPER.md DD-CDC, DD-D17).

A flow's state is ``new`` (no baseline yet), ``ready``, ``stopped`` (a schema change waits for a decision) or ``unknown`` (a delivery to the sink did not confirm). A pass saves its events
and the new snapshot in one transaction, so a position is never ahead of its events. ``delivered_seq`` is the last event a sink is known to hold; events after it are *pending*. An
unknown delivery is kept as unknown: nothing delivers again until a person has looked at the sink and chosen.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

SCHEMA_VERSION = 2
KEEP_EVENTS = 100_000
TABLES = (
    ('cdc_meta', 'CREATE TABLE cdc_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)'),
    ('cdc_flow', 'CREATE TABLE cdc_flow (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, flow_name VARCHAR(200) NOT NULL, definition_json BLOB SUB_TYPE TEXT NOT NULL, '
                 'version_no INTEGER NOT NULL, flow_state VARCHAR(12) NOT NULL, schema_json BLOB SUB_TYPE TEXT, snapshot_json BLOB SUB_TYPE TEXT, snapshot_at DOUBLE PRECISION, '
                 'last_seq INTEGER NOT NULL, delivered_seq INTEGER NOT NULL, first_seq INTEGER NOT NULL, note_text VARCHAR(1000), created_at DOUBLE PRECISION NOT NULL, '
                 'updated_at DOUBLE PRECISION NOT NULL, log_json BLOB SUB_TYPE TEXT)'),
    ('cdc_event', 'CREATE TABLE cdc_event (id VARCHAR(36) NOT NULL PRIMARY KEY, flow_id VARCHAR(36) NOT NULL, seq INTEGER NOT NULL, pass_id VARCHAR(36) NOT NULL, kind VARCHAR(10) NOT NULL, '
                  'key_json VARCHAR(1000) NOT NULL, before_json BLOB SUB_TYPE TEXT, after_json BLOB SUB_TYPE TEXT, captured_at DOUBLE PRECISION NOT NULL)'),
    ('cdc_pass', 'CREATE TABLE cdc_pass (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, flow_id VARCHAR(36) NOT NULL, started_at DOUBLE PRECISION NOT NULL, rows_seen INTEGER, '
                 'events_found INTEGER, from_seq INTEGER, to_seq INTEGER, outcome VARCHAR(12) NOT NULL, detail_json BLOB SUB_TYPE TEXT)'),
)
INDEXES = (
    ('idx_cdc_flow_owner', 'CREATE UNIQUE INDEX idx_cdc_flow_owner ON cdc_flow(owner_id, flow_name)'),
    ('idx_cdc_event_flow', 'CREATE UNIQUE INDEX idx_cdc_event_flow ON cdc_event(flow_id, seq)'),
    ('idx_cdc_pass_flow', 'CREATE INDEX idx_cdc_pass_flow ON cdc_pass(owner_id, flow_id, started_at)'),
)


def default_path() -> str:
    explicit = os.environ.get('CDEADMIN_CAPTURE_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('capture.fdb'))


class StoreRefused(ValueError):
    pass


def _text(value):
    return value.read() if hasattr(value, 'read') else value


class CaptureStore:
    def __init__(self, db_path=None):
        self.db_path = str(db_path) if db_path is not None else default_path()
        self._lock = threading.RLock()
        self._conn = None

    def _run(self, work):
        with self._lock:
            if self._conn is None:
                conn, _created = open_database(self.db_path)
                have = table_names(conn)
                for name, ddl in TABLES:
                    if name not in have:
                        conn.execute(ddl)
                conn.commit()
                if not conn.execute("SELECT 1 FROM RDB$RELATION_FIELDS WHERE RDB$RELATION_NAME = 'CDC_FLOW' AND RDB$FIELD_NAME = 'LOG_JSON'").fetchall():
                    conn.execute('ALTER TABLE cdc_flow ADD log_json BLOB SUB_TYPE TEXT')                         # version 2: the slot and position of a log-based flow
                    conn.commit()
                present = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
                for name, ddl in INDEXES:
                    if name not in present:
                        conn.execute(ddl)
                conn.commit()
                conn.upsert('cdc_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
                conn.commit()
                self._conn = conn
            try:
                result = work(self._conn)
                self._conn.commit()
                return result
            except Exception:
                self._conn.rollback()
                raise

    def close(self):
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    @staticmethod
    def _flow(r):
        return {'id': str(r[0]), 'name': str(r[1]), 'definition': json.loads(_text(r[2])), 'version': int(r[3]), 'state': str(r[4]), 'schema': json.loads(_text(r[5]) or 'null'),
                'snapshot_at': float(r[6]) if r[6] is not None else None, 'last_seq': int(r[7]), 'delivered_seq': int(r[8]), 'first_seq': int(r[9]), 'note': r[10],
                'log': json.loads(_text(r[11])) if r[11] is not None else None}
    COLS = 'id, flow_name, definition_json, version_no, flow_state, schema_json, snapshot_at, last_seq, delivered_seq, first_seq, note_text, log_json'

    def save(self, owner: int, definition: dict, flow_id: str | None = None) -> dict:
        now = time.time()

        def work(conn):
            clash = conn.execute('SELECT id FROM cdc_flow WHERE owner_id = ? AND flow_name = ?', (owner, definition['name'])).fetchone()
            if flow_id:
                row = conn.execute('SELECT version_no, definition_json FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
                if row is None:
                    raise StoreRefused('That capture flow was not found.')
                if clash and str(clash[0]) != flow_id:
                    raise StoreRefused('You already have a capture flow with that name.')
                old = json.loads(_text(row[1]))
                changed = {k: old.get(k) for k in ('source', 'key', 'columns')} != {k: definition.get(k) for k in ('source', 'key', 'columns')} or old.get('method', 'compare') != definition.get('method', 'compare')
                if changed and conn.execute('SELECT log_json FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()[0] is not None:
                    raise StoreRefused('This flow follows a log (a publication and a slot on PostgreSQL, a saved position on MySQL and MariaDB). Remove the log first, then change the source, key, columns or method.')
                conn.execute('UPDATE cdc_flow SET flow_name = ?, definition_json = ?, version_no = ?, updated_at = ? WHERE id = ? AND owner_id = ?',
                             (definition['name'], json.dumps(definition, sort_keys=True), int(row[0]) + 1, now, flow_id, owner))
                if changed:
                    conn.execute("UPDATE cdc_flow SET flow_state = 'new', snapshot_json = NULL, snapshot_at = NULL, schema_json = NULL, note_text = ? WHERE id = ? AND owner_id = ?",
                                 ('The source, key or columns changed, so the saved snapshot was dropped. Take a new baseline.', flow_id, owner))
                return {'id': flow_id, 'version': int(row[0]) + 1, 'rebaseline': changed}
            if clash:
                raise StoreRefused('You already have a capture flow with that name.')
            new = uuid7()
            conn.execute('INSERT INTO cdc_flow (id, owner_id, flow_name, definition_json, version_no, flow_state, last_seq, delivered_seq, first_seq, created_at, updated_at) '
                         "VALUES (?, ?, ?, ?, 1, 'new', 0, 0, 1, ?, ?)", (new, owner, definition['name'], json.dumps(definition, sort_keys=True), now, now))
            return {'id': new, 'version': 1, 'rebaseline': False}
        return self._run(work)

    def flows(self, owner: int) -> list:
        return self._run(lambda c: [self._flow(r) for r in c.execute('SELECT %s FROM cdc_flow WHERE owner_id = ? ORDER BY flow_name' % self.COLS, (owner,)).fetchall()])

    def flow(self, owner: int, flow_id: str) -> dict | None:
        def work(c):
            r = c.execute('SELECT %s FROM cdc_flow WHERE id = ? AND owner_id = ?' % self.COLS, (flow_id, owner)).fetchone()
            return self._flow(r) if r else None
        return self._run(work)

    def snapshot(self, owner: int, flow_id: str):
        def work(c):
            r = c.execute('SELECT snapshot_json FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            text = _text(r[0]) if r else None
            return json.loads(text) if text else None
        return self._run(work)

    def delete(self, owner: int, flow_id: str) -> bool:
        def work(c):
            r = c.execute('SELECT flow_state FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if r and str(r[0]) == 'unknown':
                raise StoreRefused('A flow whose last delivery has an unknown outcome cannot be deleted. Look at the sink and settle it first.')
            held = c.execute('SELECT log_json FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if held and held[0] is not None:
                raise StoreRefused('This flow follows a log (a publication and a slot on PostgreSQL, which holds back the server\'s log; a saved position on MySQL and MariaDB). Remove the log first.')
            c.execute('DELETE FROM cdc_event WHERE flow_id = ?', (flow_id,))
            c.execute('DELETE FROM cdc_pass WHERE flow_id = ? AND owner_id = ?', (flow_id, owner))
            return c.execute('DELETE FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).rowcount > 0
        return self._run(work)

    # -- passes -----------------------------------------------------------------------------------------------------------------------------------
    def baseline(self, owner: int, flow_id: str, schema: list, snap: dict, rows: int, reason: str) -> dict:
        """The snapshot from now: no events for what is already there; events from here on."""
        now = time.time()

        def work(c):
            r = c.execute('SELECT flow_state, last_seq FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if r is None:
                raise StoreRefused('That capture flow was not found.')
            if str(r[0]) in ('unknown',):
                raise StoreRefused('The last delivery of this flow has an unknown outcome. Settle it first.')
            pid = uuid7()
            c.execute("UPDATE cdc_flow SET flow_state = 'ready', schema_json = ?, snapshot_json = ?, snapshot_at = ?, note_text = ?, updated_at = ? WHERE id = ? AND owner_id = ?",
                      (json.dumps(schema), json.dumps(snap), now, None, now, flow_id, owner))
            c.execute('INSERT INTO cdc_pass (id, owner_id, flow_id, started_at, rows_seen, events_found, from_seq, to_seq, outcome, detail_json) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?, ?)',
                      (pid, owner, flow_id, now, rows, int(r[1]), int(r[1]), 'baseline', json.dumps({'reason': reason})))
            return {'pass': pid, 'last_seq': int(r[1])}
        return self._run(work)

    def record_pass(self, owner: int, flow_id: str, snap: dict, rows: int, events: list) -> dict:
        """Save the events and the new snapshot together."""
        now = time.time()

        def work(c):
            r = c.execute('SELECT flow_state, last_seq FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if r is None or str(r[0]) != 'ready':
                raise StoreRefused('This flow is not ready for a pass (state: %s).' % (str(r[0]) if r else 'missing'))
            pid, last = uuid7(), int(r[1])
            for i, e in enumerate(events, 1):
                c.execute('INSERT INTO cdc_event (id, flow_id, seq, pass_id, kind, key_json, before_json, after_json, captured_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                          (uuid7(), flow_id, last + i, pid, e['kind'], json.dumps(e['key']), json.dumps(e['before']) if e['before'] is not None else None,
                           json.dumps(e['after']) if e['after'] is not None else None, now))
            top = last + len(events)
            c.execute('UPDATE cdc_flow SET snapshot_json = ?, snapshot_at = ?, last_seq = ?, updated_at = ? WHERE id = ? AND owner_id = ?', (json.dumps(snap), now, top, now, flow_id, owner))
            c.execute('INSERT INTO cdc_pass (id, owner_id, flow_id, started_at, rows_seen, events_found, from_seq, to_seq, outcome) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (pid, owner, flow_id, now, rows, len(events), last, top, 'captured'))
            cut = top - KEEP_EVENTS
            if cut > 0:
                c.execute('DELETE FROM cdc_event WHERE flow_id = ? AND seq <= ?', (flow_id, cut))
                c.execute('UPDATE cdc_flow SET first_seq = ? WHERE id = ? AND owner_id = ?', (cut + 1, flow_id, owner))
            return {'pass': pid, 'from_seq': last, 'to_seq': top}
        return self._run(work)

    # -- log-based flows --------------------------------------------------------------------------------------------------------------------------
    def log_begin(self, owner: int, flow_id: str, log: dict) -> None:
        """Remember the names *before* anything is made on the server, so a crash leaves something to remove."""
        def work(c):
            c.execute("UPDATE cdc_flow SET log_json = ?, updated_at = ? WHERE id = ? AND owner_id = ? AND log_json IS NULL", (json.dumps(log, sort_keys=True), time.time(), flow_id, owner))
        self._run(work)

    def log_ready(self, owner: int, flow_id: str, log: dict, schema: list) -> dict:
        now = time.time()

        def work(c):
            r = c.execute('SELECT last_seq FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if r is None:
                raise StoreRefused('That capture flow was not found.')
            c.execute("UPDATE cdc_flow SET flow_state = 'ready', schema_json = ?, log_json = ?, snapshot_json = NULL, snapshot_at = ?, note_text = NULL, updated_at = ? WHERE id = ? AND owner_id = ?",
                      (json.dumps(schema), json.dumps(log, sort_keys=True), now, now, flow_id, owner))
            c.execute('INSERT INTO cdc_pass (id, owner_id, flow_id, started_at, rows_seen, events_found, from_seq, to_seq, outcome, detail_json) VALUES (?, ?, ?, ?, 0, 0, ?, ?, ?, ?)',
                      (uuid7(), owner, flow_id, now, int(r[0]), int(r[0]), 'baseline', json.dumps({'reason': 'log set up', 'lsn': log.get('lsn')})))
            return {'last_seq': int(r[0])}
        return self._run(work)

    def log_clear(self, owner: int, flow_id: str, note: str) -> None:
        def work(c):
            c.execute("UPDATE cdc_flow SET log_json = NULL, flow_state = 'new', schema_json = NULL, snapshot_json = NULL, note_text = ?, updated_at = ? WHERE id = ? AND owner_id = ?", (note, time.time(), flow_id, owner))
        self._run(work)

    def record_log(self, owner: int, flow_id: str, log: dict, events: list, transactions: int) -> dict:
        """Save the events and the new log position together; the slot is advanced after this returns."""
        now = time.time()

        def work(c):
            r = c.execute('SELECT flow_state, last_seq FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone()
            if r is None or str(r[0]) != 'ready':
                raise StoreRefused('This flow is not ready for a pass (state: %s).' % (str(r[0]) if r else 'missing'))
            pid, last = uuid7(), int(r[1])
            for i, e in enumerate(events, 1):
                c.execute('INSERT INTO cdc_event (id, flow_id, seq, pass_id, kind, key_json, before_json, after_json, captured_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                          (uuid7(), flow_id, last + i, pid, e['kind'], json.dumps(e['key']), json.dumps(e['before']) if e['before'] is not None else None,
                           json.dumps(e['after']) if e['after'] is not None else None, now))
            top = last + len(events)
            c.execute('UPDATE cdc_flow SET log_json = ?, last_seq = ?, updated_at = ? WHERE id = ? AND owner_id = ?', (json.dumps(log, sort_keys=True), top, now, flow_id, owner))
            c.execute('INSERT INTO cdc_pass (id, owner_id, flow_id, started_at, rows_seen, events_found, from_seq, to_seq, outcome, detail_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                      (pid, owner, flow_id, now, transactions, len(events), last, top, 'captured', json.dumps({'lsn': log.get('lsn'), 'transactions': transactions})))
            cut = top - KEEP_EVENTS
            if cut > 0:
                c.execute('DELETE FROM cdc_event WHERE flow_id = ? AND seq <= ?', (flow_id, cut))
                c.execute('UPDATE cdc_flow SET first_seq = ? WHERE id = ? AND owner_id = ?', (cut + 1, flow_id, owner))
            return {'pass': pid, 'from_seq': last, 'to_seq': top}
        return self._run(work)

    def stop(self, owner: int, flow_id: str, change: dict, note: str) -> None:
        self._run(lambda c: c.execute("UPDATE cdc_flow SET flow_state = 'stopped', schema_json = schema_json, note_text = ?, updated_at = ? WHERE id = ? AND owner_id = ? AND flow_state = 'ready'",
                                      (note + ' ' + json.dumps(change), time.time(), flow_id, owner)))

    def events(self, owner: int, flow_id: str, after: int = 0, upto: int | None = None, limit: int = 200) -> list:
        def work(c):
            if c.execute('SELECT 1 FROM cdc_flow WHERE id = ? AND owner_id = ?', (flow_id, owner)).fetchone() is None:
                raise StoreRefused('That capture flow was not found.')
            rows = c.execute('SELECT FIRST %d seq, kind, key_json, before_json, after_json, captured_at, pass_id FROM cdc_event WHERE flow_id = ? AND seq > ? AND seq <= ? ORDER BY seq'
                             % max(1, min(int(limit), 5000)), (flow_id, int(after), int(upto) if upto is not None else 2 ** 31 - 1)).fetchall()
            return [{'seq': int(r[0]), 'kind': str(r[1]), 'key': json.loads(r[2]), 'before': json.loads(_text(r[3])) if r[3] else None, 'after': json.loads(_text(r[4])) if r[4] else None,
                     'captured_at': float(r[5]), 'pass': str(r[6])} for r in rows]
        return self._run(work)

    def passes(self, owner: int, flow_id: str, limit: int = 30) -> list:
        def work(c):
            rows = c.execute('SELECT FIRST %d started_at, rows_seen, events_found, from_seq, to_seq, outcome, detail_json FROM cdc_pass WHERE owner_id = ? AND flow_id = ? ORDER BY started_at DESC'
                             % max(1, min(int(limit), 200)), (owner, flow_id)).fetchall()
            return [{'started_at': float(r[0]), 'rows_seen': r[1], 'events_found': r[2], 'from_seq': r[3], 'to_seq': r[4], 'outcome': str(r[5]), 'detail': json.loads(_text(r[6]) or '{}')} for r in rows]
        return self._run(work)

    # -- delivery ---------------------------------------------------------------------------------------------------------------------------------
    def delivered(self, owner: int, flow_id: str, seq: int) -> None:
        self._run(lambda c: c.execute("UPDATE cdc_flow SET delivered_seq = ?, updated_at = ? WHERE id = ? AND owner_id = ? AND ? > delivered_seq", (seq, time.time(), flow_id, owner, seq)))

    def ignore_new(self, owner: int, flow_id: str, definition: dict) -> None:
        """Keep capturing the columns already tracked and ignore the new ones: the flow names its columns from now on."""
        def work(c):
            c.execute("UPDATE cdc_flow SET definition_json = ?, flow_state = 'ready', note_text = NULL, updated_at = ? WHERE id = ? AND owner_id = ? AND flow_state = 'stopped'",
                      (json.dumps(definition, sort_keys=True), time.time(), flow_id, owner))
        self._run(work)

    def mark_unknown(self, owner: int, flow_id: str, note: str) -> None:
        self._run(lambda c: c.execute("UPDATE cdc_flow SET flow_state = 'unknown', note_text = ?, updated_at = ? WHERE id = ? AND owner_id = ?", (note, time.time(), flow_id, owner)))

    def settle(self, owner: int, flow_id: str, delivered_seq: int | None) -> bool:
        """A person has looked at the sink. ``delivered_seq`` is what it holds (the flow's ``last_seq`` or earlier); ``None`` leaves it where it was, so the pending events are delivered again."""
        def work(c):
            r = c.execute("SELECT last_seq, delivered_seq FROM cdc_flow WHERE id = ? AND owner_id = ? AND flow_state = 'unknown'", (flow_id, owner)).fetchone()
            if r is None:
                return False
            seq = int(r[1]) if delivered_seq is None else max(int(r[1]), min(int(delivered_seq), int(r[0])))
            c.execute("UPDATE cdc_flow SET flow_state = 'ready', delivered_seq = ?, note_text = ?, updated_at = ? WHERE id = ? AND owner_id = ?", (seq, 'The unknown delivery was settled by a person.', time.time(), flow_id, owner))
            return True
        return self._run(work)


_shared: CaptureStore | None = None


def shared_store() -> CaptureStore:
    global _shared
    path = default_path()
    if _shared is None or _shared.db_path != path:
        _shared = CaptureStore(path)
    return _shared
