##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local store of replication observations and events, ``replication.fdb`` (docs/DATA_DEVELOPER.md DD-REP). One reading is one observation; events come from comparing it with the last."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

SCHEMA_VERSION = 1
KEEP_OBSERVATIONS = 2000
KEEP_EVENTS = 5000
TABLES = (
    ('repl_meta', 'CREATE TABLE repl_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)'),
    ('repl_observation', 'CREATE TABLE repl_observation (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, server_key VARCHAR(120) NOT NULL, label VARCHAR(200) NOT NULL, '
                         'observed_at DOUBLE PRECISION NOT NULL, summary_json BLOB SUB_TYPE TEXT NOT NULL)'),
    ('repl_event', 'CREATE TABLE repl_event (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, server_key VARCHAR(120) NOT NULL, label VARCHAR(200) NOT NULL, '
                   'observed_at DOUBLE PRECISION NOT NULL, kind VARCHAR(30) NOT NULL, level_name VARCHAR(10) NOT NULL, detail VARCHAR(600) NOT NULL)'),
    ('repl_setting', 'CREATE TABLE repl_setting (owner_id INTEGER NOT NULL, server_key VARCHAR(120) NOT NULL, lag_seconds DOUBLE PRECISION NOT NULL, PRIMARY KEY (owner_id, server_key))'),
)
INDEXES = (
    ('idx_repl_obs', 'CREATE INDEX idx_repl_obs ON repl_observation(owner_id, server_key, observed_at)'),
    ('idx_repl_event', 'CREATE INDEX idx_repl_event ON repl_event(owner_id, server_key, observed_at)'),
)


def default_path() -> str:
    explicit = os.environ.get('CDEADMIN_REPLICATION_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('replication.fdb'))


def _text(v):
    return v.read() if hasattr(v, 'read') else v


class ReplicationStore:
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
                present = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
                for name, ddl in INDEXES:
                    if name not in present:
                        conn.execute(ddl)
                conn.commit()
                conn.upsert('repl_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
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

    def last(self, owner: int, key: str):
        def work(c):
            r = c.execute('SELECT FIRST 1 summary_json FROM repl_observation WHERE owner_id = ? AND server_key = ? ORDER BY observed_at DESC', (owner, key)).fetchone()
            return json.loads(_text(r[0])) if r else None
        return self._run(work)

    def lag_seconds(self, owner: int, key: str, default: float) -> float:
        def work(c):
            r = c.execute('SELECT lag_seconds FROM repl_setting WHERE owner_id = ? AND server_key = ?', (owner, key)).fetchone()
            return float(r[0]) if r else default
        return self._run(work)

    def clear_lag_seconds(self, owner: int, key: str) -> None:
        self._run(lambda c: c.execute('DELETE FROM repl_setting WHERE owner_id = ? AND server_key = ?', (owner, key)))

    def set_lag_seconds(self, owner: int, key: str, value: float) -> None:
        self._run(lambda c: c.upsert('repl_setting', {'owner_id': owner, 'server_key': key}, {'lag_seconds': float(value)}))

    def record(self, owner: int, key: str, label: str, summary: dict, events: list, now: float | None = None) -> None:
        at = now if now is not None else time.time()

        def work(c):
            c.execute('INSERT INTO repl_observation (id, owner_id, server_key, label, observed_at, summary_json) VALUES (?, ?, ?, ?, ?, ?)', (uuid7(), owner, key, label, at, json.dumps(summary)))
            for e in events:
                c.execute('INSERT INTO repl_event (id, owner_id, server_key, label, observed_at, kind, level_name, detail) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                          (uuid7(), owner, key, label, at, e['kind'], e['level'], e['detail'][:600]))
            old = c.execute('SELECT FIRST 1 SKIP %d observed_at FROM repl_observation WHERE owner_id = ? AND server_key = ? ORDER BY observed_at DESC' % KEEP_OBSERVATIONS, (owner, key)).fetchone()
            if old:
                c.execute('DELETE FROM repl_observation WHERE owner_id = ? AND server_key = ? AND observed_at <= ?', (owner, key, float(old[0])))
            old = c.execute('SELECT FIRST 1 SKIP %d observed_at FROM repl_event WHERE owner_id = ? AND server_key = ? ORDER BY observed_at DESC' % KEEP_EVENTS, (owner, key)).fetchone()
            if old:
                c.execute('DELETE FROM repl_event WHERE owner_id = ? AND server_key = ? AND observed_at <= ?', (owner, key, float(old[0])))
        self._run(work)

    def history(self, owner: int, key: str, limit: int = 60) -> dict:
        n = max(1, min(int(limit), 500))

        def work(c):
            obs = c.execute('SELECT FIRST %d observed_at, summary_json FROM repl_observation WHERE owner_id = ? AND server_key = ? ORDER BY observed_at DESC' % n, (owner, key)).fetchall()
            ev = c.execute('SELECT FIRST %d observed_at, kind, level_name, detail FROM repl_event WHERE owner_id = ? AND server_key = ? ORDER BY observed_at DESC' % n, (owner, key)).fetchall()
            return {'observations': [{'observed_at': float(r[0]), **json.loads(_text(r[1]))} for r in obs],
                    'events': [{'observed_at': float(r[0]), 'kind': str(r[1]), 'level': str(r[2]), 'detail': str(r[3])} for r in ev]}
        return self._run(work)


_shared: ReplicationStore | None = None


def shared_store() -> ReplicationStore:
    global _shared
    path = default_path()
    if _shared is None or _shared.db_path != path:
        _shared = ReplicationStore(path)
    return _shared
