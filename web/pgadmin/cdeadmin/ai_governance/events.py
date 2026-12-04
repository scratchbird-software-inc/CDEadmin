##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The AI event log: one append-only, hash-chained table in a local Firebird file, ``ai.fdb``.

*Owner decision, 2026-12-04:* approvals and their invalidations are kept in the local datastore, append only,
for logging. Nothing here is ever updated or deleted: the database refuses it (triggers), and each entry
carries the hash of the one before it, so a change made behind the application's back shows up in
``verify``. The current state of an approval (revoked or not) is derived from the log, never stored as a flag.
It holds no credentials and no prompts; the callers pass evidence, not secrets.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pgadmin.cdeadmin.design_store.firebird_connection import Connection, open_database, table_names
from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .common import GovernanceError, no_raw_secrets, stable_json

SCHEMA_VERSION = 1
GENESIS = 'sha256:' + '0' * 64
KINDS = ('approval.issued', 'approval.invalidated', 'approval.epoch_advanced', 'authorization.decision',
         'plan.validated', 'plan.status', 'plan.run', 'plan.step', 'ai.emergency')

_EVENT_TABLE = """
CREATE TABLE ai_event (
    id          VARCHAR(36) NOT NULL PRIMARY KEY,
    seq         BIGINT NOT NULL UNIQUE,
    kind        VARCHAR(40) NOT NULL,
    user_id     VARCHAR(40) NOT NULL,
    subject_id  VARCHAR(256),
    ref_id      VARCHAR(256),
    created_at  VARCHAR(40) NOT NULL,
    payload     BLOB SUB_TYPE TEXT NOT NULL,
    prev_hash   VARCHAR(80) NOT NULL,
    entry_hash  VARCHAR(80) NOT NULL
)"""
_INDEXES = (
    ('idx_ai_event_ref', 'CREATE INDEX idx_ai_event_ref ON ai_event(kind, ref_id)'),
    ('idx_ai_event_subject', 'CREATE INDEX idx_ai_event_subject ON ai_event(subject_id, seq)'),
)
_EXCEPTION = "CREATE EXCEPTION ai_event_append_only 'The AI event log is append-only.'"
_TRIGGERS = (
    ('ai_event_no_update', 'CREATE TRIGGER ai_event_no_update FOR ai_event ACTIVE BEFORE UPDATE POSITION 0 '
                           'AS BEGIN EXCEPTION ai_event_append_only; END'),
    ('ai_event_no_delete', 'CREATE TRIGGER ai_event_no_delete FOR ai_event ACTIVE BEFORE DELETE POSITION 0 '
                           'AS BEGIN EXCEPTION ai_event_append_only; END'),
)


def default_events_path() -> str:
    explicit = os.environ.get('CDEADMIN_AI_STORE_PATH')
    if explicit:
        return explicit
    from pgadmin.cdeadmin.design_store.service import default_store_path
    return str(Path(default_store_path()).with_name('ai.fdb'))


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def entry_hash(prev_hash: str, record: dict[str, Any]) -> str:
    body = stable_json({key: record[key] for key in ('id', 'seq', 'kind', 'user_id', 'subject_id', 'ref_id',
                                                     'created_at', 'payload')})
    return 'sha256:' + hashlib.sha256((prev_hash + body).encode('utf-8')).hexdigest()


def _apply_schema(conn: Connection) -> None:
    if 'ai_event' not in table_names(conn):
        conn.execute(_EVENT_TABLE)
        conn.commit()
    existing = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$INDEX_NAME FROM RDB$INDICES').fetchall()}
    for name, ddl in _INDEXES:
        if name not in existing:
            conn.execute(ddl)
    conn.commit()
    exceptions = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$EXCEPTION_NAME FROM RDB$EXCEPTIONS').fetchall()}
    if 'ai_event_append_only' not in exceptions:
        conn.execute(_EXCEPTION)
        conn.commit()
    triggers = {str(r[0]).strip().lower() for r in conn.execute('SELECT RDB$TRIGGER_NAME FROM RDB$TRIGGERS').fetchall()}
    for name, ddl in _TRIGGERS:
        if name not in triggers:
            conn.execute(ddl)
    conn.commit()


def _present(row) -> dict[str, Any]:
    return {'id': row[0], 'seq': int(row[1]), 'kind': row[2], 'user_id': row[3], 'subject_id': row[4],
            'ref_id': row[5], 'created_at': row[6], 'payload': json.loads(row[7]), 'prev_hash': row[8],
            'entry_hash': row[9]}


_COLUMNS = 'id, seq, kind, user_id, subject_id, ref_id, created_at, payload, prev_hash, entry_hash'


class EventStore:
    """The file and its one write path. One writer at a time per process (shared state, so a real lock)."""

    def __init__(self, db_path: str | Path | None = None):
        self.db_path = str(db_path) if db_path is not None else default_events_path()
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

    def append(self, kind: str, user_id, *, subject_id: str | None = None, ref_id: str | None = None,
               payload: dict[str, Any] | None = None) -> dict[str, Any]:
        if kind not in KINDS:
            raise GovernanceError('Unknown AI event kind %s.' % kind)
        payload = payload or {}
        no_raw_secrets(payload, 'AI event payload')
        with self._lock:
            conn = self._connect()
            try:
                last = conn.execute('SELECT seq, entry_hash FROM ai_event ORDER BY seq DESC ROWS 1').fetchone()
                seq, prev = (int(last[0]) + 1, last[1]) if last else (1, GENESIS)
                record = {'id': uuid7(), 'seq': seq, 'kind': kind, 'user_id': str(user_id), 'subject_id': subject_id,
                          'ref_id': ref_id, 'created_at': _stamp(), 'payload': payload}
                record['prev_hash'] = prev
                record['entry_hash'] = entry_hash(prev, record)
                conn.execute('INSERT INTO ai_event (%s) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)' % _COLUMNS,
                             (record['id'], seq, kind, record['user_id'], subject_id, ref_id, record['created_at'],
                              stable_json(payload), prev, record['entry_hash']))
                conn.commit()
                return record
            except Exception:
                try:
                    conn.rollback()
                except Exception:  # noqa: BLE001
                    pass
                raise
            finally:
                conn.close()

    def _read(self, sql: str, params=()) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                return [_present(row) for row in conn.execute(sql, params).fetchall()]
            finally:
                conn.close()

    def by_ref(self, kind: str, ref_id: str) -> list[dict[str, Any]]:
        return self._read('SELECT %s FROM ai_event WHERE kind = ? AND ref_id = ? ORDER BY seq' % _COLUMNS,
                          (kind, ref_id))

    def by_subject(self, subject_id: str, kind: str | None = None) -> list[dict[str, Any]]:
        if kind is None:
            return self._read('SELECT %s FROM ai_event WHERE subject_id = ? ORDER BY seq' % _COLUMNS, (subject_id,))
        return self._read('SELECT %s FROM ai_event WHERE subject_id = ? AND kind = ? ORDER BY seq' % _COLUMNS,
                          (subject_id, kind))

    def count(self, kind: str) -> int:
        with self._lock:
            conn = self._connect()
            try:
                return int(conn.execute('SELECT COUNT(*) FROM ai_event WHERE kind = ?', (kind,)).fetchone()[0])
            finally:
                conn.close()

    def all(self) -> list[dict[str, Any]]:
        return self._read('SELECT %s FROM ai_event ORDER BY seq' % _COLUMNS)

    def verify(self) -> tuple[bool, int | None]:
        """Whether the chain is intact, and the sequence number of the first entry that is not."""
        prev, expected = GENESIS, 1
        for record in self.all():
            if record['seq'] != expected or record['prev_hash'] != prev or record['entry_hash'] != entry_hash(prev, record):
                return False, record['seq']
            prev, expected = record['entry_hash'], expected + 1
        return True, None


class StoredDecisionLog:
    """The authorization decision log of step 1, kept in the event store (same ``append`` contract)."""

    def __init__(self, store: EventStore):
        self._store = store

    def append(self, record: dict[str, Any]) -> None:
        decision = record['decision']
        self._store.append('authorization.decision', record['user'], subject_id=decision.get('operationId'),
                           ref_id=decision.get('decisionId'), payload=decision)

    def records(self) -> list[dict[str, Any]]:
        return [{'user': item['user_id'], 'decision': item['payload']}
                for item in self._store._read('SELECT %s FROM ai_event WHERE kind = ? ORDER BY seq' % _COLUMNS,
                                              ('authorization.decision',))]
