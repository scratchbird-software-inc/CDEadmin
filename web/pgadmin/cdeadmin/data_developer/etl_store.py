##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local store of ETL pipelines and their runs, ``pipelines.fdb`` (docs/DATA_DEVELOPER.md DD-ETL, DD-D25).

A Firebird file beside the design store. It holds each person's pipeline definitions (no credential: a side names a registered server) and a record of every run: its state
(queued, running, done, failed, unknown), the rows read, written and rejected, the sources and the target (the lineage), whether a rerun is safe, and the failure by class and
code. A run left *running* by a process that went away is settled as **unknown** and never retried.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from pgadmin.cdeadmin.design_store.firebird_connection import open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

SCHEMA_VERSION = 1
STATES = ('queued', 'running', 'done', 'failed', 'unknown')
STALE_AFTER = 3600.0
TABLES = (
    ('etl_meta', 'CREATE TABLE etl_meta (meta_key VARCHAR(80) NOT NULL PRIMARY KEY, meta_value VARCHAR(400) NOT NULL)'),
    ('etl_pipeline', 'CREATE TABLE etl_pipeline (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, pipeline_name VARCHAR(200) NOT NULL, '
                     'definition_json BLOB SUB_TYPE TEXT NOT NULL, version_no INTEGER NOT NULL, created_at DOUBLE PRECISION NOT NULL, updated_at DOUBLE PRECISION NOT NULL)'),
    ('etl_run', 'CREATE TABLE etl_run (id VARCHAR(36) NOT NULL PRIMARY KEY, owner_id INTEGER NOT NULL, pipeline_id VARCHAR(36) NOT NULL, pipeline_version INTEGER NOT NULL, '
                'run_state VARCHAR(12) NOT NULL, started_at DOUBLE PRECISION NOT NULL, finished_at DOUBLE PRECISION, rows_read INTEGER, rows_written INTEGER, '
                'rows_rejected INTEGER, idempotent SMALLINT NOT NULL, lineage_json BLOB SUB_TYPE TEXT NOT NULL, detail_json BLOB SUB_TYPE TEXT)'),
)
INDEXES = (
    ('idx_etl_pipeline_owner', 'CREATE UNIQUE INDEX idx_etl_pipeline_owner ON etl_pipeline(owner_id, pipeline_name)'),
    ('idx_etl_run_pipeline', 'CREATE INDEX idx_etl_run_pipeline ON etl_run(owner_id, pipeline_id, started_at)'),
)


def default_path() -> str:
    explicit = os.environ.get('CDEADMIN_ETL_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('pipelines.fdb'))


class StoreRefused(ValueError):
    pass


class PipelineStore:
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
                conn.upsert('etl_meta', {'meta_key': 'schema_version'}, {'meta_value': str(SCHEMA_VERSION)})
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

    # -- pipelines --------------------------------------------------------------------------------------------------------------------------------
    def save(self, owner: int, definition: dict, pipeline_id: str | None = None) -> dict:
        now = time.time()
        text = json.dumps(definition, sort_keys=True)

        def work(conn):
            clash = conn.execute('SELECT id FROM etl_pipeline WHERE owner_id = ? AND pipeline_name = ?', (owner, definition['name'])).fetchone()
            if pipeline_id:
                row = conn.execute('SELECT version_no FROM etl_pipeline WHERE id = ? AND owner_id = ?', (pipeline_id, owner)).fetchone()
                if row is None:
                    raise StoreRefused('That pipeline was not found.')
                if clash and str(clash[0]) != pipeline_id:
                    raise StoreRefused('You already have a pipeline with that name.')
                conn.execute('UPDATE etl_pipeline SET pipeline_name = ?, definition_json = ?, version_no = ?, updated_at = ? WHERE id = ? AND owner_id = ?',
                             (definition['name'], text, int(row[0]) + 1, now, pipeline_id, owner))
                return {'id': pipeline_id, 'version': int(row[0]) + 1}
            if clash:
                raise StoreRefused('You already have a pipeline with that name.')
            new = uuid7()
            conn.execute('INSERT INTO etl_pipeline (id, owner_id, pipeline_name, definition_json, version_no, created_at, updated_at) VALUES (?, ?, ?, ?, 1, ?, ?)',
                         (new, owner, definition['name'], text, now, now))
            return {'id': new, 'version': 1}
        return self._run(work)

    def pipelines(self, owner: int) -> list:
        def work(conn):
            rows = conn.execute('SELECT id, pipeline_name, version_no, updated_at FROM etl_pipeline WHERE owner_id = ? ORDER BY pipeline_name', (owner,)).fetchall()
            out = []
            for r in rows:
                last = conn.execute('SELECT FIRST 1 run_state, started_at FROM etl_run WHERE owner_id = ? AND pipeline_id = ? ORDER BY started_at DESC', (owner, str(r[0]))).fetchone()
                out.append({'id': str(r[0]), 'name': str(r[1]), 'version': int(r[2]), 'updated_at': float(r[3]), 'last_state': str(last[0]) if last else None, 'last_run_at': float(last[1]) if last else None})
            return out
        return self._run(work)

    def pipeline(self, owner: int, pipeline_id: str) -> dict | None:
        def work(conn):
            r = conn.execute('SELECT id, definition_json, version_no FROM etl_pipeline WHERE id = ? AND owner_id = ?', (pipeline_id, owner)).fetchone()
            if r is None:
                return None
            text = r[1].read() if hasattr(r[1], 'read') else r[1]
            return {'id': str(r[0]), 'version': int(r[2]), 'definition': json.loads(text)}
        return self._run(work)

    def delete(self, owner: int, pipeline_id: str) -> bool:
        def work(conn):
            if conn.execute('SELECT 1 FROM etl_run WHERE owner_id = ? AND pipeline_id = ? AND run_state IN (?, ?)', (owner, pipeline_id, 'running', 'unknown')).fetchone():
                raise StoreRefused('A pipeline with a run that is still going or whose outcome is unknown cannot be deleted. Settle the run first.')
            conn.execute('DELETE FROM etl_run WHERE owner_id = ? AND pipeline_id = ?', (owner, pipeline_id))
            return conn.execute('DELETE FROM etl_pipeline WHERE id = ? AND owner_id = ?', (pipeline_id, owner)).rowcount > 0
        return self._run(work)

    # -- runs -------------------------------------------------------------------------------------------------------------------------------------
    def start_run(self, owner: int, pipeline_id: str, version: int, idempotent: bool, lineage: dict) -> str:
        def work(conn):
            if conn.execute('SELECT 1 FROM etl_run WHERE owner_id = ? AND pipeline_id = ? AND run_state = ?', (owner, pipeline_id, 'running')).fetchone():
                raise StoreRefused('This pipeline already has a run going. Wait for it to end.')
            if conn.execute('SELECT 1 FROM etl_run WHERE owner_id = ? AND pipeline_id = ? AND run_state = ?', (owner, pipeline_id, 'unknown')).fetchone():
                raise StoreRefused('A run of this pipeline ended with an unknown outcome. Look at the target, then settle that run before running again.')
            new = uuid7()
            conn.execute('INSERT INTO etl_run (id, owner_id, pipeline_id, pipeline_version, run_state, started_at, idempotent, lineage_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (new, owner, pipeline_id, version, 'running', time.time(), 1 if idempotent else 0, json.dumps(lineage, sort_keys=True)))
            return new
        return self._run(work)

    def finish_run(self, owner: int, run_id: str, state: str, read: int | None, written: int | None, rejected: int | None, detail: dict) -> None:
        if state not in STATES:
            raise StoreRefused('The run state is not valid.')
        self._run(lambda conn: conn.execute('UPDATE etl_run SET run_state = ?, finished_at = ?, rows_read = ?, rows_written = ?, rows_rejected = ?, detail_json = ? WHERE id = ? AND owner_id = ?',
                                            (state, time.time(), read, written, rejected, json.dumps(detail, sort_keys=True), run_id, owner)))

    def settle_stale(self, owner: int, now: float | None = None) -> int:
        """A run left *running* by a process that went away has an unknown outcome."""
        limit = (now if now is not None else time.time()) - STALE_AFTER
        return self._run(lambda conn: conn.execute('UPDATE etl_run SET run_state = ?, finished_at = ?, detail_json = ? WHERE owner_id = ? AND run_state = ? AND started_at < ?',
                                                   ('unknown', time.time(), json.dumps({'note': 'The process that ran this went away before it recorded an end.'}), owner, 'running', limit)).rowcount)

    def pipeline_of_run(self, owner: int, run_id: str) -> str | None:
        r = self._run(lambda conn: conn.execute('SELECT pipeline_id FROM etl_run WHERE id = ? AND owner_id = ?', (run_id, owner)).fetchone())
        return str(r[0]) if r else None

    def acknowledge_unknown(self, owner: int, run_id: str, person: str) -> bool:
        """A person has looked at the target; the run stays *unknown* in the history but no longer blocks the next run."""
        def work(conn):
            r = conn.execute('SELECT detail_json FROM etl_run WHERE id = ? AND owner_id = ? AND run_state = ?', (run_id, owner, 'unknown')).fetchone()
            if r is None:
                return False
            text = (r[0].read() if hasattr(r[0], 'read') else r[0]) or '{}'
            detail = {**json.loads(text), 'settled_by': person, 'settled_at': time.time()}
            return conn.execute('UPDATE etl_run SET run_state = ?, detail_json = ? WHERE id = ? AND owner_id = ?', ('failed', json.dumps(detail, sort_keys=True), run_id, owner)).rowcount > 0
        return self._run(work)

    def runs(self, owner: int, pipeline_id: str, limit: int = 50) -> list:
        def work(conn):
            rows = conn.execute('SELECT FIRST %d id, pipeline_version, run_state, started_at, finished_at, rows_read, rows_written, rows_rejected, idempotent, lineage_json, detail_json '
                                'FROM etl_run WHERE owner_id = ? AND pipeline_id = ? ORDER BY started_at DESC' % max(1, min(int(limit), 200)), (owner, pipeline_id)).fetchall()
            out = []
            for r in rows:
                lin = r[9].read() if hasattr(r[9], 'read') else r[9]
                det = (r[10].read() if hasattr(r[10], 'read') else r[10]) or '{}'
                out.append({'id': str(r[0]), 'version': int(r[1]), 'state': str(r[2]), 'started_at': float(r[3]), 'finished_at': float(r[4]) if r[4] is not None else None,
                            'rows_read': r[5], 'rows_written': r[6], 'rows_rejected': r[7], 'idempotent': bool(r[8]), 'lineage': json.loads(lin), 'detail': json.loads(det)})
            return out
        return self._run(work)


_shared: PipelineStore | None = None


def shared_store() -> PipelineStore:
    global _shared
    path = default_path()
    if _shared is None or _shared.db_path != path:
        _shared = PipelineStore(path)
    return _shared
