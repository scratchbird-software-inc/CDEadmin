##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Local work items (docs/PROJECT_MANAGER.md PM-WI-01, 02) and an incident's follow-up actions (PM-SUP-04), kept in ``work.fdb``.

A simple list, no boards or sprints (PM-D10): title, description, kind, status (open, in progress, done), an assignee written as a name (the store is local, PM-D6),
a due date, labels and one link to what it is about (an incident, an asset, a connection, a design, a job, an alert or a release). A link is kept as a reference,
never as a copy. A follow-up action is a work item of kind ``follow_up`` linked to its incident; it is tracked until done and is listed as due or overdue.
Text holds no SQL text and no credential (8.2).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .incidents import _line
from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound

KINDS = ('task', 'follow_up', 'change')
STATUSES = ('open', 'in_progress', 'done')
LINK_KINDS = ('', 'incident', 'asset', 'connection', 'design', 'job', 'alert', 'release')
COLUMNS = ('id', 'owner_id', 'title', 'description', 'kind', 'status', 'assignee', 'due_on', 'labels', 'link_kind', 'link_id', 'created_at', 'updated_at', 'completed_at', 'version')
_TIME = '%Y-%m-%dT%H:%M:%SZ'


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def _due(value):
    if value in (None, ''):
        return None
    try:
        return date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise WorkStoreError('A due date is written as 2026-12-31.') from None


def present(row, today: date | None = None) -> dict[str, Any]:
    out = {name: row[name] for name in COLUMNS}
    day = (today or datetime.now(timezone.utc).date()).isoformat()
    out['overdue'] = bool(out['due_on']) and out['status'] != 'done' and out['due_on'] < day
    return out


class WorkItems:
    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None, access=None):
        self.store = store or WorkStore()
        self._clock = clock or _now
        self.access = access                      # who else may see and change an item (access.py); none: only its owner

    def _row(self, conn, user_id, item_id, need='view'):
        row = conn.execute(f'SELECT {", ".join(COLUMNS)} FROM work_item WHERE id = ?', (str(item_id),)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That work item was not found.')
        found = {name: row[i] for i, name in enumerate(COLUMNS)}
        if int(found['owner_id']) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That work item was not found.')
            self.access.require(user_id, 'work_item', found['id'], found['owner_id'], need)
        return found

    def create(self, user_id, title, *, kind='task', description='', assignee='', due_on=None, labels='', link_kind='', link_id='') -> dict[str, Any]:
        if kind not in KINDS:
            raise WorkStoreError('A kind is one of: %s.' % ', '.join(KINDS))
        if link_kind not in LINK_KINDS:
            raise WorkStoreError('A link is to one of: %s.' % ', '.join(k for k in LINK_KINDS if k))
        if bool(link_kind) != bool(link_id):
            raise WorkStoreError('A link needs both what it is to and which one.')
        now = self._clock()
        row = {'id': str(uuid7()), 'owner_id': int(user_id), 'title': _line(title, 'A title', 200, required=True), 'description': _line(description, 'A description', 2000, multiline=True),
               'kind': kind, 'status': 'open', 'assignee': _line(assignee, 'An assignee', 80), 'due_on': _due(due_on), 'labels': _line(labels, 'Labels', 200),
               'link_kind': link_kind, 'link_id': _line(link_id, 'The link', 200), 'created_at': now, 'updated_at': now, 'completed_at': None, 'version': 1}
        self.store.run(lambda c: c.execute(f'INSERT INTO work_item ({", ".join(COLUMNS)}) VALUES ({", ".join("?" * len(COLUMNS))})', tuple(row[n] for n in COLUMNS)), write=True)
        return present(row)

    def update(self, user_id, item_id, *, version, title=None, description=None, status=None, assignee=None, due_on=None, labels=None) -> dict[str, Any]:
        if status is not None and status not in STATUSES:
            raise WorkStoreError('A status is one of: %s.' % ', '.join(STATUSES))
        now = self._clock()

        def write(conn):
            row = self._row(conn, user_id, item_id, 'edit')
            if int(version) != row['version']:
                raise WorkStoreConflict('The work item changed since you read it.')
            sets: dict[str, Any] = {}
            if title is not None:
                sets['title'] = _line(title, 'A title', 200, required=True)
            if description is not None:
                sets['description'] = _line(description, 'A description', 2000, multiline=True)
            if assignee is not None:
                sets['assignee'] = _line(assignee, 'An assignee', 80)
            if due_on is not None:
                sets['due_on'] = _due(due_on)
            if labels is not None:
                sets['labels'] = _line(labels, 'Labels', 200)
            if status is not None and status != row['status']:
                sets['status'] = status
                sets['completed_at'] = now if status == 'done' else None
            sets.update(updated_at=now, version=row['version'] + 1)
            conn.execute('UPDATE work_item SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row['id']))
            return {**row, **sets}
        return present(self.store.run(write, write=True))

    def delete(self, user_id, item_id, *, version) -> dict[str, Any]:
        def write(conn):
            row = self._row(conn, user_id, item_id, 'manage')
            if int(version) != row['version']:
                raise WorkStoreConflict('The work item changed since you read it.')
            conn.execute('DELETE FROM work_item WHERE id = ?', (row['id'],))
        self.store.run(write, write=True)
        return {'deleted': str(item_id)}

    def list(self, user_id, *, status=None, link_kind=None, link_id=None, limit=500) -> list[dict[str, Any]]:
        clause, values = 'owner_id = ?', [int(user_id)]
        if self.access is not None:
            wide = self.access.owners_visible(user_id, 'work_item')
            single = self.access.granted_ids(user_id, 'work_item')
            clause = '(%s)' % ' OR '.join(['owner_id = ?'] + ['owner_id = ?' for _ in wide] + ['id = ?' for _ in single])
            values = [int(user_id), *wide, *[rid for _o, rid in single]]
        if status == 'open':
            clause += " AND status <> 'done'"
        elif status in STATUSES:
            clause += ' AND status = ?'
            values.append(status)
        if link_kind:
            clause += ' AND link_kind = ? AND link_id = ?'
            values.extend([link_kind, str(link_id or '')])
        found = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join(COLUMNS)} FROM work_item WHERE {clause} ORDER BY due_on NULLS LAST, created_at DESC ROWS {int(limit)}', tuple(values)).fetchall())
        return [present({n: r[i] for i, n in enumerate(COLUMNS)}) for r in found]

    def follow_up(self, user_id, incident_id, title, *, assignee='', due_on=None, description='') -> dict[str, Any]:
        """An action out of an incident (PM-SUP-04): a work item of kind follow_up linked to it. The incident must be the person's own."""
        from .incidents import Incidents
        incidents = Incidents(self.store, access=self.access)
        incidents.store.run(lambda c: incidents._row(c, user_id, incident_id, 'edit'))     # a follow-up is added by someone who may change the incident
        return self.create(user_id, title, kind='follow_up', description=description, assignee=assignee, due_on=due_on, link_kind='incident', link_id=incident_id)

    def attention(self, user_id, today: date | None = None) -> dict[str, Any]:
        """What is overdue or due within three days, for the dashboard and reminders: counts and the first few items."""
        day = today or datetime.now(timezone.utc).date()
        soon = (day.toordinal() + 3)
        items = [i for i in self.list(user_id, status='open') if i['due_on'] and int(i['owner_id']) == int(user_id)]       # what the person owns; others' items are on their own lists
        due = [i for i in items if i['overdue'] or date.fromisoformat(i['due_on']).toordinal() <= soon]
        return {'overdue': sum(1 for i in due if i['overdue']), 'due_soon': sum(1 for i in due if not i['overdue']), 'items': due[:5]}
