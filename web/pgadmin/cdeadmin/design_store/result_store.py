##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""BI result sets and refresh sets (``bi_results.fdb``).

Owner clarification, 2026-11-29: configuration stays in the local
configuration database, and result sets and refresh sets live in another
Firebird database.  This file holds only derived data that can be rebuilt by
running the questions again; losing it loses no design.  It is therefore kept
apart from ``designs.fdb`` (which holds the versioned designs) so it can be
purged, restored from a backup of its own, or moved to a different volume.

A result set is the rows one question version returned for one set of
parameter values, stored in chunks of JSON rows.  A refresh set is a named
group of questions refreshed together on a schedule; each execution is a
refresh run that produces result sets.  Retention is by expiry time and by a
byte budget; ``purge`` enforces both and never touches a result set a running
refresh still needs.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any, Iterable, Sequence

from .firebird_connection import Connection, open_database, table_names
from .identifiers import uuid7
from .service import DesignStoreConflict, DesignStoreError, DesignStoreNotFound, _utc_now

SCHEMA_VERSION = 2
CHUNK_ROWS = 1000
DEFAULT_RETENTION_DAYS = 7
DEFAULT_BYTE_BUDGET = 512 * 1024 * 1024
DEFAULT_USER_LIMIT = 256 * 1024 * 1024
DEFAULT_LIMIT_USER = 0  # result_limit row that holds the default allowance


class ResultQuotaExceeded(DesignStoreConflict):
    """Storing a result would take its owner over their result allowance."""

RESULT_STATES = ('running', 'complete', 'failed', 'expired')
RUN_STATES = ('queued', 'running', 'complete', 'partial', 'failed', 'cancelled')

TABLES: tuple[tuple[str, str], ...] = (
    ('store_meta', """
    CREATE TABLE store_meta (
        meta_key    VARCHAR(80) NOT NULL PRIMARY KEY,
        meta_value  VARCHAR(400) NOT NULL
    )"""),
    ('refresh_set', """
    CREATE TABLE refresh_set (
        id             VARCHAR(36) NOT NULL PRIMARY KEY,
        project_id     VARCHAR(100) NOT NULL,
        name           VARCHAR(200) NOT NULL,
        enabled        SMALLINT DEFAULT 0 NOT NULL,
        schedule_json  BLOB SUB_TYPE TEXT,
        retention_days INTEGER DEFAULT 7 NOT NULL,
        created_by     INTEGER NOT NULL,
        created_at     VARCHAR(40) NOT NULL,
        updated_by     INTEGER NOT NULL,
        updated_at     VARCHAR(40) NOT NULL,
        UNIQUE (project_id, name)
    )"""),
    ('refresh_member', """
    CREATE TABLE refresh_member (
        refresh_set_id  VARCHAR(36) NOT NULL
                        REFERENCES refresh_set(id) ON DELETE CASCADE,
        design_id       VARCHAR(36) NOT NULL,
        version_policy  VARCHAR(10) DEFAULT 'active' NOT NULL
                        CHECK (version_policy IN ('active', 'pinned')),
        pinned_version  INTEGER,
        params_json     BLOB SUB_TYPE TEXT,
        sort_order      INTEGER DEFAULT 0 NOT NULL,
        PRIMARY KEY (refresh_set_id, design_id)
    )"""),
    ('refresh_run', """
    CREATE TABLE refresh_run (
        id              VARCHAR(36) NOT NULL PRIMARY KEY,
        refresh_set_id  VARCHAR(36) NOT NULL
                        REFERENCES refresh_set(id) ON DELETE CASCADE,
        state           VARCHAR(12) NOT NULL
                        CHECK (state IN ('queued', 'running', 'complete',
                                         'partial', 'failed', 'cancelled')),
        started_at      VARCHAR(40) NOT NULL,
        finished_at     VARCHAR(40),
        triggered_by    VARCHAR(40) NOT NULL,
        actor_id        INTEGER,
        error           VARCHAR(2000)
    )"""),
    ('result_set', """
    CREATE TABLE result_set (
        id               VARCHAR(36) NOT NULL PRIMARY KEY,
        design_id        VARCHAR(36) NOT NULL,
        design_version   INTEGER NOT NULL,
        params_sha256    VARCHAR(64) NOT NULL,
        params_json      BLOB SUB_TYPE TEXT,
        engine           VARCHAR(60),
        endpoint_id      VARCHAR(100),
        database_target_id VARCHAR(100),
        columns_json     BLOB SUB_TYPE TEXT,
        total_rows       INTEGER DEFAULT 0 NOT NULL,
        byte_size        BIGINT DEFAULT 0 NOT NULL,
        truncated        SMALLINT DEFAULT 0 NOT NULL,
        state            VARCHAR(10) NOT NULL
                         CHECK (state IN ('running', 'complete', 'failed',
                                          'expired')),
        error            VARCHAR(2000),
        refresh_run_id   VARCHAR(36) REFERENCES refresh_run(id)
                         ON DELETE SET NULL,
        created_by       INTEGER,
        created_at       VARCHAR(40) NOT NULL,
        completed_at     VARCHAR(40),
        expires_at       VARCHAR(40)
    )"""),
    ('result_limit', """
    CREATE TABLE result_limit (
        user_id        INTEGER NOT NULL PRIMARY KEY,
        limit_bytes    BIGINT NOT NULL,
        updated_by     INTEGER NOT NULL,
        updated_at     VARCHAR(40) NOT NULL
    )"""),
    ('result_chunk', """
    CREATE TABLE result_chunk (
        result_set_id  VARCHAR(36) NOT NULL
                       REFERENCES result_set(id) ON DELETE CASCADE,
        chunk_no       INTEGER NOT NULL,
        chunk_rows     INTEGER NOT NULL,
        rows_json      BLOB SUB_TYPE TEXT NOT NULL,
        PRIMARY KEY (result_set_id, chunk_no)
    )"""),
)

INDEXES: tuple[tuple[str, str], ...] = (
    ('idx_result_lookup', 'CREATE INDEX idx_result_lookup ON result_set(design_id, design_version, params_sha256, state)'),
    ('idx_result_expiry', 'CREATE INDEX idx_result_expiry ON result_set(state, expires_at)'),
    ('idx_result_run', 'CREATE INDEX idx_result_run ON result_set(refresh_run_id)'),
    ('idx_refresh_run_set', 'CREATE INDEX idx_refresh_run_set ON refresh_run(refresh_set_id, started_at)'),
)


def default_results_path() -> str:
    """Resolve the default ``bi_results.fdb`` path beside the design store."""
    explicit = os.environ.get('CDEADMIN_RESULT_STORE_PATH')
    if explicit:
        return explicit
    from .service import default_store_path
    return str(Path(default_store_path()).with_name('bi_results.fdb'))


def _apply_schema(conn: Connection) -> None:
    have = table_names(conn)
    for name, ddl in TABLES:
        if name not in have:
            conn.execute(ddl)
    conn.commit()
    existing = {
        str(r[0]).strip().lower()
        for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()
    }
    for name, ddl in INDEXES:
        if name not in existing:
            conn.execute(ddl)
    conn.commit()
    conn.upsert('store_meta', {'meta_key': 'schema_version'},
                {'meta_value': str(SCHEMA_VERSION)})
    conn.commit()


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), default=str)


class ResultStore:
    """Result sets and refresh sets in their own Firebird file."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path is not None else default_results_path()
        self._lock = threading.RLock()
        self._initialized = False

    def _connect(self) -> Connection:
        conn, _created = open_database(self.db_path)
        if not self._initialized:
            try:
                _apply_schema(conn)
            except Exception:
                conn.close()
                raise
            self._initialized = True
        return conn

    # -- result sets -------------------------------------------------------

    def store_result(
        self,
        *,
        design_id: str,
        design_version: int,
        params_sha256: str,
        columns: Sequence[str],
        rows: Iterable[Sequence[Any]],
        params: dict[str, Any] | None = None,
        engine: str | None = None,
        endpoint_id: str | None = None,
        database_target_id: str | None = None,
        created_by: int | None = None,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        max_rows: int = 1_000_000,
        refresh_run_id: str | None = None,
    ) -> dict[str, Any]:
        """Store one complete result set, chunked; older equal ones are expired."""
        from datetime import datetime, timedelta, timezone

        result_id = uuid7()
        now = _utc_now()
        expires = (
            datetime.now(timezone.utc) + timedelta(days=int(retention_days))
        ).isoformat()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    'INSERT INTO result_set (id, design_id, design_version, '
                    'params_sha256, params_json, engine, endpoint_id, '
                    'database_target_id, columns_json, state, refresh_run_id, '
                    'created_by, created_at, expires_at) '
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?, ?)",
                    (result_id, design_id, int(design_version), params_sha256,
                     _json(params or {}), engine, endpoint_id, database_target_id,
                     _json(list(columns)), refresh_run_id, created_by, now, expires),
                )
                total = size = chunk_no = 0
                chunk: list[Any] = []
                truncated = 0
                # The owner's allowance counts their live results; an equal
                # result this one replaces is not counted against them.
                allowance = headroom = None
                if created_by is not None:
                    allowance = self._limit_for(conn, created_by)
                    headroom = allowance - self._used_by(
                        conn, created_by, replacing=(design_id, int(design_version), params_sha256))

                def flush() -> None:
                    nonlocal chunk, chunk_no, size
                    if not chunk:
                        return
                    text = _json(chunk)
                    if headroom is not None and size + len(text.encode('utf-8')) > headroom:
                        raise ResultQuotaExceeded(
                            f'Not enough result space: the allowance is {allowance} bytes. '
                            'Clear some saved results first.')
                    conn.execute(
                        'INSERT INTO result_chunk (result_set_id, chunk_no, '
                        'chunk_rows, rows_json) VALUES (?, ?, ?, ?)',
                        (result_id, chunk_no, len(chunk), text),
                    )
                    size += len(text.encode('utf-8'))
                    chunk_no += 1
                    chunk = []

                for row in rows:
                    if total >= max_rows:
                        truncated = 1
                        break
                    chunk.append(list(row))
                    total += 1
                    if len(chunk) >= CHUNK_ROWS:
                        flush()
                flush()
                conn.execute(
                    "UPDATE result_set SET state = 'complete', total_rows = ?, "
                    'byte_size = ?, truncated = ?, completed_at = ? WHERE id = ?',
                    (total, size, truncated, _utc_now(), result_id),
                )
                # A newer equal result replaces the older ones for the same key.
                conn.execute(
                    "UPDATE result_set SET state = 'expired' WHERE design_id = ? "
                    'AND design_version = ? AND params_sha256 = ? '
                    "AND state = 'complete' AND id <> ?",
                    (design_id, int(design_version), params_sha256, result_id),
                )
                conn.commit()
                return {'id': result_id, 'row_count': total, 'byte_size': size,
                        'truncated': bool(truncated), 'expires_at': expires}
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    # -- per-user allowance ---------------------------------------------------

    @staticmethod
    def _limit_for(conn: Connection, user_id: int) -> int:
        for who in (user_id, DEFAULT_LIMIT_USER):
            row = conn.execute('SELECT limit_bytes FROM result_limit WHERE user_id = ?',
                               (who,)).fetchone()
            if row is not None:
                return int(row['limit_bytes'])
        return DEFAULT_USER_LIMIT

    @staticmethod
    def _used_by(conn: Connection, user_id: int, replacing: tuple | None = None) -> int:
        sql = ("SELECT COALESCE(SUM(byte_size), 0) AS n FROM result_set "
               "WHERE created_by = ? AND state = 'complete'")
        params: list[Any] = [user_id]
        if replacing is not None:
            sql += (' AND NOT (design_id = ? AND design_version = ? AND params_sha256 = ?)')
            params += list(replacing)
        return int(conn.execute(sql, params).fetchone()['n'])

    def usage(self, user_id: int) -> dict[str, Any]:
        """Bytes of saved results a user owns, their allowance and their result count."""
        with self._lock:
            conn = self._connect()
            try:
                count = conn.execute(
                    "SELECT COUNT(*) AS n FROM result_set WHERE created_by = ? "
                    "AND state = 'complete'", (user_id,)).fetchone()['n']
                return {'user_id': user_id, 'used_bytes': self._used_by(conn, user_id),
                        'limit_bytes': self._limit_for(conn, user_id), 'results': int(count)}
            finally:
                conn.close()

    def set_limit(self, *, user_id: int | None, limit_bytes: int | None, actor_id: int) -> dict[str, Any]:
        """Set a user's allowance, or the default when ``user_id`` is None; None removes it."""
        who = DEFAULT_LIMIT_USER if user_id is None else int(user_id)
        if limit_bytes is not None and (isinstance(limit_bytes, bool)
                                        or not isinstance(limit_bytes, int) or limit_bytes < 0):
            raise DesignStoreError('limit_bytes must be a whole number of bytes, 0 or more')
        with self._lock:
            conn = self._connect()
            try:
                if limit_bytes is None:
                    conn.execute('DELETE FROM result_limit WHERE user_id = ?', (who,))
                else:
                    conn.upsert('result_limit', {'user_id': who},
                                {'limit_bytes': limit_bytes, 'updated_by': actor_id,
                                 'updated_at': _utc_now()})
                conn.commit()
                return {'user_id': user_id, 'limit_bytes': self._limit_for(conn, who)}
            finally:
                conn.close()

    def clear_results(self, *, user_id: int) -> dict[str, int]:
        """Delete a user's own saved results (never one still running); returns what was freed."""
        with self._lock:
            conn = self._connect()
            try:
                freed = self._used_by(conn, user_id)
                removed = conn.execute(
                    "DELETE FROM result_set WHERE created_by = ? AND state <> 'running'",
                    (user_id,)).rowcount
                conn.commit()
                return {'removed': int(removed), 'freed_bytes': freed}
            finally:
                conn.close()

    def latest_result(
        self, design_id: str, design_version: int, params_sha256: str
    ) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    'SELECT * FROM result_set WHERE design_id = ? AND '
                    "design_version = ? AND params_sha256 = ? AND state = 'complete' "
                    'ORDER BY created_at DESC ROWS 1',
                    (design_id, int(design_version), params_sha256),
                ).fetchone()
                return None if row is None else self._decode(row)
            finally:
                conn.close()

    @staticmethod
    def _decode(row) -> dict[str, Any]:
        data = dict(row)
        data['row_count'] = data.pop('total_rows')
        for key in ('params_json', 'columns_json'):
            data[key[:-5]] = json.loads(data.pop(key) or 'null')
        return data

    def read_rows(self, result_id: str, *, offset: int = 0, limit: int = 100) -> dict[str, Any]:
        """Page through a stored result without loading every chunk."""
        offset, limit = max(0, int(offset)), max(1, min(int(limit), 10000))
        with self._lock:
            conn = self._connect()
            try:
                meta = conn.execute(
                    'SELECT columns_json, total_rows, state FROM result_set WHERE id = ?',
                    (result_id,),
                ).fetchone()
                if meta is None:
                    raise DesignStoreNotFound(f'Result set {result_id!r} was not found')
                if meta['state'] != 'complete':
                    raise DesignStoreError(f'Result set is {meta["state"]}')
                first = offset // CHUNK_ROWS
                last = (offset + limit - 1) // CHUNK_ROWS
                rows: list[Any] = []
                for chunk in conn.execute(
                    'SELECT chunk_no, rows_json FROM result_chunk WHERE '
                    'result_set_id = ? AND chunk_no BETWEEN ? AND ? ORDER BY chunk_no',
                    (result_id, first, last),
                ).fetchall():
                    rows += json.loads(chunk['rows_json'])
                start = offset - first * CHUNK_ROWS
                return {'columns': json.loads(meta['columns_json']),
                        'rows': rows[start:start + limit],
                        'row_count': meta['total_rows']}
            finally:
                conn.close()

    def purge(self, *, byte_budget: int = DEFAULT_BYTE_BUDGET) -> dict[str, int]:
        """Delete expired results, then the oldest until the budget is met."""
        now = _utc_now()
        removed = 0
        with self._lock:
            conn = self._connect()
            try:
                removed += conn.execute(
                    "DELETE FROM result_set WHERE state = 'expired' "
                    "OR (expires_at IS NOT NULL AND expires_at < ? "
                    "AND state <> 'running')", (now,),
                ).rowcount
                total = conn.execute(
                    "SELECT COALESCE(SUM(byte_size), 0) AS n FROM result_set "
                    "WHERE state = 'complete'"
                ).fetchone()['n']
                if total > byte_budget:
                    for row in conn.execute(
                        "SELECT id, byte_size FROM result_set WHERE state = 'complete' "
                        'ORDER BY created_at'
                    ).fetchall():
                        if total <= byte_budget:
                            break
                        conn.execute('DELETE FROM result_set WHERE id = ?', (row['id'],))
                        total -= row['byte_size']
                        removed += 1
                conn.commit()
                return {'removed': removed, 'bytes_kept': int(total)}
            finally:
                conn.close()

    # -- refresh sets ------------------------------------------------------

    def save_refresh_set(
        self,
        *,
        project_id: str,
        name: str,
        actor_id: int,
        members: Sequence[dict[str, Any]],
        schedule: dict[str, Any] | None = None,
        enabled: bool = False,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        refresh_set_id: str | None = None,
    ) -> dict[str, Any]:
        """Create or replace a refresh set; scheduling stays off until enabled."""
        if not isinstance(name, str) or not name.strip():
            raise DesignStoreError('Refresh set name is required')
        now = _utc_now()
        with self._lock:
            conn = self._connect()
            try:
                set_id = refresh_set_id or uuid7()
                conn.upsert(
                    'refresh_set', {'id': set_id},
                    {'name': name.strip(), 'enabled': 1 if enabled else 0,
                     'schedule_json': _json(schedule or {}),
                     'retention_days': int(retention_days),
                     'updated_by': actor_id, 'updated_at': now},
                    insert_only={'project_id': project_id, 'created_by': actor_id,
                                 'created_at': now},
                )
                conn.execute('DELETE FROM refresh_member WHERE refresh_set_id = ?', (set_id,))
                for order, member in enumerate(members):
                    policy = member.get('version_policy', 'active')
                    pinned = member.get('pinned_version')
                    if policy == 'pinned' and not isinstance(pinned, int):
                        raise DesignStoreError('A pinned member needs a version')
                    conn.execute(
                        'INSERT INTO refresh_member (refresh_set_id, design_id, '
                        'version_policy, pinned_version, params_json, sort_order) '
                        'VALUES (?, ?, ?, ?, ?, ?)',
                        (set_id, member['design_id'], policy, pinned,
                         _json(member.get('params') or {}), order),
                    )
                conn.commit()
                return {'id': set_id, 'members': len(members)}
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def record_run(
        self,
        refresh_set_id: str,
        *,
        state: str,
        triggered_by: str = 'manual',
        actor_id: int | None = None,
        run_id: str | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        if state not in RUN_STATES:
            raise DesignStoreError(f'Unsupported run state: {state}')
        now = _utc_now()
        done = state in ('complete', 'partial', 'failed', 'cancelled')
        with self._lock:
            conn = self._connect()
            try:
                rid = run_id or uuid7()
                conn.upsert(
                    'refresh_run', {'id': rid},
                    {'state': state, 'finished_at': now if done else None,
                     'error': (error or None) and error[:2000]},
                    insert_only={'refresh_set_id': refresh_set_id, 'started_at': now,
                                 'triggered_by': triggered_by, 'actor_id': actor_id},
                )
                conn.commit()
                return {'id': rid, 'state': state}
            finally:
                conn.close()
