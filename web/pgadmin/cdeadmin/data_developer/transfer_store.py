##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local store of resumable transfers, ``transfers.fdb`` (docs/DATA_DEVELOPER.md DD-IO-04). One row is one transfer: what was asked (connections by reference, never a secret),
and its checkpoint. A job is the person's own; another person's job is not found."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

SCHEMA_VERSION = 1
BUSY_SECONDS = 120
TABLES = (
    ('xfer_meta', 'CREATE TABLE xfer_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)'),
    ('xfer_job', 'CREATE TABLE xfer_job (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, label VARCHAR(200) NOT NULL, status VARCHAR(20) NOT NULL, '
                 'created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL, busy_until DOUBLE PRECISION NOT NULL, '
                 'spec_json BLOB SUB_TYPE TEXT NOT NULL, state_json BLOB SUB_TYPE TEXT NOT NULL)'),
)


class Busy(RuntimeError):
    """Another call is working on this transfer."""


def default_path() -> str:
    explicit = os.environ.get('CDEADMIN_TRANSFER_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('transfers.fdb'))


def _text(v):
    return v.read() if hasattr(v, 'read') else v


class TransferStore:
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
                conn.upsert('xfer_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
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

    def create(self, owner: int, label: str, spec: dict, state: dict) -> str:
        job, now = uuid7(), time.time()
        self._run(lambda c: c.execute('INSERT INTO xfer_job (id, owner_id, label, status, created_at, updated_at, busy_until, spec_json, state_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                                      (job, owner, label[:200], 'in_progress', now, now, 0.0, json.dumps(spec), json.dumps(state))))
        return job

    def get(self, owner: int, job: str):
        def work(c):
            r = c.execute('SELECT id, label, status, created_at, updated_at, busy_until, spec_json, state_json FROM xfer_job WHERE id = ? AND owner_id = ?', (job, owner)).fetchone()
            return None if not r else {'id': str(r[0]), 'label': str(r[1]), 'status': str(r[2]), 'created_at': float(r[3]), 'updated_at': float(r[4]), 'busy_until': float(r[5]),
                                       'spec': json.loads(_text(r[6])), 'state': json.loads(_text(r[7]))}
        return self._run(work)

    def jobs(self, owner: int, limit: int = 50) -> list:
        n = max(1, min(int(limit), 200))

        def work(c):
            return [{'id': str(r[0]), 'label': str(r[1]), 'status': str(r[2]), 'created_at': float(r[3]), 'updated_at': float(r[4]), 'busy': float(r[5]) > time.time()}
                    for r in c.execute('SELECT FIRST %d id, label, status, created_at, updated_at, busy_until FROM xfer_job WHERE owner_id = ? ORDER BY created_at DESC' % n, (owner,)).fetchall()]
        return self._run(work)

    def claim(self, owner: int, job: str, seconds: float = BUSY_SECONDS) -> None:
        """Mark the transfer as being worked on, or raise ``Busy`` if a call is already doing so."""
        def work(c):
            r = c.execute('SELECT busy_until FROM xfer_job WHERE id = ? AND owner_id = ?', (job, owner)).fetchone()
            if r is None:
                raise KeyError(job)
            if float(r[0]) > time.time():
                raise Busy(job)
            c.execute('UPDATE xfer_job SET busy_until = ? WHERE id = ? AND owner_id = ?', (time.time() + seconds, job, owner))
        self._run(work)

    def save(self, owner: int, job: str, state: dict, status: str, release: bool = False) -> None:
        def work(c):
            c.execute('UPDATE xfer_job SET state_json = ?, status = ?, updated_at = ?%s WHERE id = ? AND owner_id = ?' % (', busy_until = 0' if release else ''),
                      (json.dumps(state), status, time.time(), job, owner))
        self._run(work)

    def set_status(self, owner: int, job: str, status: str) -> None:
        self._run(lambda c: c.execute('UPDATE xfer_job SET status = ?, updated_at = ?, busy_until = 0 WHERE id = ? AND owner_id = ?', (status, time.time(), job, owner)))


_shared: TransferStore | None = None


def shared_store() -> TransferStore:
    global _shared
    path = default_path()
    if _shared is None or _shared.db_path != path:
        _shared = TransferStore(path)
    return _shared
