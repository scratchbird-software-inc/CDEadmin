##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The record of backups, restores and restore tests (DM-OPS-06, DM-D20), kept in ``work.fdb``.

Studio writes a row when an operation declared with ``records`` in a descriptor is applied. A person can add one for a backup or a restore
test made elsewhere; it is marked ``outside`` and is not verified. A result that is not known stays ``unknown``.
"""

from __future__ import annotations

from datetime import datetime, timezone

from pgadmin.cdeadmin.design_store.identifiers import uuid7
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError

KINDS = ('backup', 'restore', 'restore_test')
RESULTS = ('passed', 'failed', 'unknown')
SOURCES = ('robin', 'outside')
COLUMNS = ('id', 'user_id', 'server_id', 'database_name', 'kind', 'result', 'source', 'happened_at', 'detail')


class BackupRecords:
    def __init__(self, store: WorkStore | None = None):
        self.store = store or WorkStore()

    def add(self, user_id, server_id, kind, result, *, database=None, source='robin', detail='', happened_at=None) -> dict:
        if kind not in KINDS or result not in RESULTS or source not in SOURCES:
            raise WorkStoreError('A record needs a known kind, result and source.')
        moment = happened_at or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        try:
            datetime.strptime(moment, '%Y-%m-%dT%H:%M:%SZ')
        except (TypeError, ValueError):
            raise WorkStoreError('The time is written as 2026-12-11T10:00:00Z.') from None
        row = (str(uuid7()), int(user_id), int(server_id), str(database or '')[:200], kind, result, source, moment,
               str(detail or '')[:400])
        self.store.run(lambda c: c.execute(
            f'INSERT INTO backup_record ({", ".join(COLUMNS)}) VALUES ({", ".join("?" * len(COLUMNS))})', row), write=True)
        return dict(zip(COLUMNS, row))

    def list(self, user_id, server_id=None, limit=200) -> list[dict]:
        clause, values = 'user_id = ?', [int(user_id)]
        if server_id is not None:
            clause += ' AND server_id = ?'
            values.append(int(server_id))
        found = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join(COLUMNS)} FROM backup_record WHERE {clause} ORDER BY happened_at DESC, id DESC ROWS {int(limit)}',
            tuple(values)).fetchall())
        return [{name: row[index] for index, name in enumerate(COLUMNS)} for row in found]

    def latest(self, user_id) -> dict:
        """The newest row of each kind for each server: ``{server_id: {kind: row}}``."""
        newest: dict = {}
        for row in self.list(user_id, limit=5000):
            newest.setdefault(row['server_id'], {}).setdefault(row['kind'], row)
        return newest


def outcome_of(result: dict | None = None, error=None) -> tuple[str, str]:
    """What can honestly be recorded for an applied operation: ``(result, detail)``."""
    if error is not None:
        operation = getattr(error, 'operation', None) or {}
        if operation.get('unknown_outcome') is False:
            return 'failed', 'The server refused the operation.'
        return 'unknown', 'The response was lost; the outcome is not known.'
    if (result or {}).get('long_running'):
        return 'unknown', 'Started. The end of this job is not recorded here.'
    # A test restore completes whether or not the copy matched: the comparison is the result.
    observed = ((result or {}).get('provider_result') or {}).get('driver_observation') or {}
    if observed.get('matched') is False:
        return 'failed', '%d differences: %s' % (observed.get('difference_count', 0), '; '.join(observed.get('differences', [])[:3]))
    return 'passed', ''
