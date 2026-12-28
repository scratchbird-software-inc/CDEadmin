##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Planning: tasks, milestones, releases and maintenance windows, with dependencies, a calendar and the roadmap (PM-WI-04, PM-WI-05, PM-SCH-01, PM-D26; owner direction 2026-12-28).

One item has a **kind**:

``task``       a piece of work with a start and an end day, a progress of 0 to 100, an optional parent (a group, which may nest) and an optional assignee and hours a week
``milestone``  one day; ``ends_on`` equals ``starts_on``
``release``    one day (the planned date), a version label, status planned, released or cancelled (PM-D26)
``window``     a maintenance window: a start and an end day, status planned, in_progress, done or cancelled

Days are real calendar days ``YYYY-MM-DD``; times of day belong to the on-call rota, not here. A **dependency** says one item must finish before another starts; it may not
point at itself or close a loop. A parent may not be its own descendant. Items belong to their owner and are shared as the *work_item* kind (``access.py``).

The calendar merges what the person has dated: these items, their open work items with a due date, and the renewal or expiry dates of assets (from the asset registry), so
*what is happening on which day* is one list. Nothing here moves a date for anyone, levels a load or suggests a schedule.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound
from .support import _Scoped

KINDS = ('task', 'milestone', 'release', 'window')
STATUSES = {'task': ('planned', 'in_progress', 'done', 'cancelled'), 'milestone': ('planned', 'reached', 'cancelled'), 'release': ('planned', 'released', 'cancelled'),
            'window': ('planned', 'in_progress', 'done', 'cancelled')}
COLUMNS = ('id', 'owner_id', 'kind', 'title', 'label', 'starts_on', 'ends_on', 'status', 'project', 'parent_id', 'progress', 'assignee', 'hours', 'notes', 'created_at', 'updated_at', 'version')
MAX_ITEMS = 5000
MAX_SPAN_DAYS = 3660


def _now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _day(value, name) -> str:
    try:
        return date.fromisoformat(str(value)).isoformat() if len(str(value)) == 10 else (_ for _ in ()).throw(ValueError())
    except (TypeError, ValueError):
        raise WorkStoreError('%s is a real day like 2026-12-28.' % name) from None


def _text(value, name, limit, *, required=False) -> str:
    text = ' '.join(str(value or '').split())
    if required and not text:
        raise WorkStoreError('%s is needed.' % name)
    if len(text) > limit:
        raise WorkStoreError('%s is at most %d characters.' % (name, limit))
    return text


def present(row) -> dict[str, Any]:
    out = dict(zip(COLUMNS, row))
    out['hours'] = float(out['hours'])
    return out


class Planning(_Scoped):
    kind = 'work_item'

    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None, access=None):
        self.store = store or WorkStore()
        self._clock = clock or _now
        self.access = access

    # -- reading ----------------------------------------------------------------------------------------------------
    def _row(self, conn, user_id, item_id, need='view'):
        found = conn.execute(f'SELECT {", ".join(COLUMNS)} FROM plan_item WHERE id = ?', (str(item_id),)).fetchone()
        if found is None:
            raise WorkStoreNotFound('That plan item was not found.')
        item = present(found)
        if int(item['owner_id']) != int(user_id):
            if self.access is None:
                raise WorkStoreNotFound('That plan item was not found.')
            self.access.require(user_id, 'work_item', '*', item['owner_id'], need)
        return item

    def get(self, user_id, item_id) -> dict[str, Any]:
        return self.store.run(lambda c: self._row(c, user_id, item_id))

    def list(self, user_id, *, kind=None, project=None, since=None, until=None, include_done=True) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        clause, values = [f'owner_id IN ({self._marks(owners)})'], list(owners)
        if kind:
            clause.append('kind = ?')
            values.append(kind)
        if project:
            clause.append('project = ?')
            values.append(project)
        if since:
            clause.append('ends_on >= ?')
            values.append(_day(since, 'The start'))
        if until:
            clause.append('starts_on <= ?')
            values.append(_day(until, 'The end'))
        if not include_done:
            clause.append("status NOT IN ('done', 'released', 'reached', 'cancelled')")
        rows = self.store.run(lambda c: c.execute(f'SELECT {", ".join(COLUMNS)} FROM plan_item WHERE {" AND ".join(clause)} ORDER BY starts_on, ends_on, title', tuple(values)).fetchall())
        return [present(r) for r in rows]

    def dependencies(self, user_id) -> list[dict[str, Any]]:
        owners = self._owners(user_id)
        rows = self.store.run(lambda c: c.execute(f'SELECT id, owner_id, before_id, after_id, created_at FROM plan_dependency WHERE owner_id IN ({self._marks(owners)}) ORDER BY created_at, id',
                                                  tuple(owners)).fetchall())
        return [dict(zip(('id', 'owner_id', 'before_id', 'after_id', 'created_at'), r)) for r in rows]

    # -- writing ----------------------------------------------------------------------------------------------------
    def _check(self, conn, owner, item_id, kind, starts, ends, status, parent_id, progress):
        if kind not in KINDS:
            raise WorkStoreError('A plan item is one of: %s.' % ', '.join(KINDS))
        if status not in STATUSES[kind]:
            raise WorkStoreError('The status of a %s is one of: %s.' % (kind, ', '.join(STATUSES[kind])))
        if kind in ('milestone', 'release') and ends != starts:
            raise WorkStoreError('A %s is one day.' % kind)
        if ends < starts:
            raise WorkStoreError('It ends on or after the day it starts.')
        if (date.fromisoformat(ends) - date.fromisoformat(starts)).days > MAX_SPAN_DAYS:
            raise WorkStoreError('A plan item spans at most %d days.' % MAX_SPAN_DAYS)
        if not 0 <= progress <= 100:
            raise WorkStoreError('Progress is 0 to 100.')
        if parent_id:
            parent = conn.execute('SELECT kind, owner_id FROM plan_item WHERE id = ?', (parent_id,)).fetchone()
            if parent is None or int(parent[1]) != int(owner):
                raise WorkStoreNotFound('The parent was not found.')
            if parent[0] != 'task':
                raise WorkStoreError('Only a task can hold other items.')
            if item_id:
                cursor, seen = parent_id, {item_id}
                while cursor:
                    if cursor in seen:
                        raise WorkStoreError('A task cannot sit inside itself.')
                    seen.add(cursor)
                    up = conn.execute('SELECT parent_id FROM plan_item WHERE id = ?', (cursor,)).fetchone()
                    cursor = up[0] if up else ''

    def add(self, user_id, kind, title, starts_on, ends_on=None, *, label='', status='planned', project='', parent_id='', progress=0, assignee='', hours=0, notes='', owner_id=None) -> dict[str, Any]:
        owner = self._owner_for_write(user_id, owner_id)
        starts = _day(starts_on, 'The start')
        ends = _day(ends_on or starts, 'The end')
        try:
            progress, hours = int(progress), round(float(hours), 2)
        except (TypeError, ValueError):
            raise WorkStoreError('Progress and hours are numbers.') from None
        if hours < 0 or hours > 1000:
            raise WorkStoreError('Hours a week are 0 to 1000.')
        now = self._clock()
        row = (str(uuid7()), owner, kind, _text(title, 'A title', 200, required=True), _text(label, 'The version label', 60), starts, ends, status, _text(project, 'The project', 80),
               str(parent_id or ''), progress, _text(assignee, 'The assignee', 80), hours, _text(notes, 'The notes', 1000), now, now, 1)

        def write(conn):
            if conn.execute('SELECT COUNT(*) FROM plan_item WHERE owner_id = ?', (owner,)).fetchone()[0] >= MAX_ITEMS:
                raise WorkStoreError('A person may keep at most %d plan items.' % MAX_ITEMS)
            self._check(conn, owner, None, kind, starts, ends, status, row[9], progress)
            conn.execute(f'INSERT INTO plan_item ({", ".join(COLUMNS)}) VALUES ({", ".join("?" * len(COLUMNS))})', row)
        self.store.run(write, write=True)
        return present(row)

    def update(self, user_id, item_id, *, version, **changes) -> dict[str, Any]:
        allowed = {'title', 'label', 'starts_on', 'ends_on', 'status', 'project', 'parent_id', 'progress', 'assignee', 'hours', 'notes'}
        unknown = set(changes) - allowed
        if unknown:
            raise WorkStoreError('Cannot change: %s.' % ', '.join(sorted(unknown)))

        def write(conn):
            item = self._row(conn, user_id, item_id, 'edit')
            if version is None or int(version) != item['version']:
                raise WorkStoreConflict('The plan item changed since you read it.')
            new = dict(item)
            for key, value in changes.items():
                if value is None:
                    continue
                new[key] = value
            if new['kind'] in ('milestone', 'release') and 'starts_on' in changes and 'ends_on' not in changes:
                new['ends_on'] = new['starts_on']
            new['starts_on'], new['ends_on'] = _day(new['starts_on'], 'The start'), _day(new['ends_on'], 'The end')
            new['title'] = _text(new['title'], 'A title', 200, required=True)
            new['label'], new['project'], new['assignee'] = _text(new['label'], 'The version label', 60), _text(new['project'], 'The project', 80), _text(new['assignee'], 'The assignee', 80)
            new['notes'] = _text(new['notes'], 'The notes', 1000)
            try:
                new['progress'], new['hours'] = int(new['progress']), round(float(new['hours']), 2)
            except (TypeError, ValueError):
                raise WorkStoreError('Progress and hours are numbers.') from None
            self._check(conn, item['owner_id'], item['id'], new['kind'], new['starts_on'], new['ends_on'], new['status'], str(new['parent_id'] or ''), new['progress'])
            new['updated_at'], new['version'] = self._clock(), item['version'] + 1
            keys = [k for k in COLUMNS if k not in ('id', 'owner_id', 'kind', 'created_at')]
            conn.execute('UPDATE plan_item SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in keys), (*[new[k] for k in keys], item['id']))
            return new
        return self.store.run(write, write=True)

    def delete(self, user_id, item_id, *, version) -> dict[str, Any]:
        def write(conn):
            item = self._row(conn, user_id, item_id, 'manage')
            if version is None or int(version) != item['version']:
                raise WorkStoreConflict('The plan item changed since you read it.')
            if conn.execute('SELECT 1 FROM plan_item WHERE parent_id = ? ROWS 1', (item['id'],)).fetchone():
                raise WorkStoreError('Move or delete what is inside it first.')
            conn.execute('DELETE FROM plan_dependency WHERE before_id = ? OR after_id = ?', (item['id'], item['id']))
            conn.execute('DELETE FROM plan_item WHERE id = ?', (item['id'],))
        self.store.run(write, write=True)
        return {'deleted': str(item_id)}

    def depend(self, user_id, before_id, after_id) -> dict[str, Any]:
        """``before_id`` must finish before ``after_id`` starts. Never to itself, never twice, never closing a loop."""
        if str(before_id) == str(after_id):
            raise WorkStoreError('An item cannot depend on itself.')

        def write(conn):
            a = self._row(conn, user_id, before_id, 'edit')
            b = self._row(conn, user_id, after_id, 'edit')
            if a['owner_id'] != b['owner_id']:
                raise WorkStoreError('Both items must belong to the same person.')
            if conn.execute('SELECT 1 FROM plan_dependency WHERE before_id = ? AND after_id = ?', (a['id'], b['id'])).fetchone():
                raise WorkStoreError('That dependency is already there.')
            edges: dict[str, list[str]] = {}
            for x, y in conn.execute('SELECT before_id, after_id FROM plan_dependency WHERE owner_id = ?', (a['owner_id'],)).fetchall():
                edges.setdefault(x, []).append(y)
            stack, seen = [b['id']], set()
            while stack:                                   # from after_id, can we already reach before_id? then this closes a loop
                node = stack.pop()
                if node == a['id']:
                    raise WorkStoreError('That would make a loop: %s already has to come after %s.' % (a['title'], b['title']))
                if node not in seen:
                    seen.add(node)
                    stack.extend(edges.get(node, []))
            row = (str(uuid7()), a['owner_id'], a['id'], b['id'], self._clock())
            conn.execute('INSERT INTO plan_dependency (id, owner_id, before_id, after_id, created_at) VALUES (?, ?, ?, ?, ?)', row)
            return dict(zip(('id', 'owner_id', 'before_id', 'after_id', 'created_at'), row))
        return self.store.run(write, write=True)

    def undepend(self, user_id, dependency_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT before_id FROM plan_dependency WHERE id = ?', (str(dependency_id),)).fetchone()
            if found is None:
                raise WorkStoreNotFound('That dependency was not found.')
            self._row(conn, user_id, found[0], 'edit')
            conn.execute('DELETE FROM plan_dependency WHERE id = ?', (str(dependency_id),))
        self.store.run(write, write=True)
        return {'removed': str(dependency_id)}

    # -- the calendar -----------------------------------------------------------------------------------------------
    def calendar(self, user_id, start, end, *, work_items=None, assets=None) -> list[dict[str, Any]]:
        """Everything dated from ``start`` to ``end`` (days, both included), by day. ``work_items`` is a list of the person's work items, ``assets`` the registry's due assets: each
        is read by the caller (so this knows nothing of their stores). A multi-day item appears on every day it covers."""
        a, b = date.fromisoformat(_day(start, 'The start')), date.fromisoformat(_day(end, 'The end'))
        if b < a or (b - a).days > 400:
            raise WorkStoreError('The calendar covers at most 400 days, from the first to the last.')
        out: list[dict[str, Any]] = []
        for item in self.list(user_id, since=a.isoformat(), until=b.isoformat()):
            day = max(a, date.fromisoformat(item['starts_on']))
            last = min(b, date.fromisoformat(item['ends_on']))
            while day <= last:
                out.append({'day': day.isoformat(), 'kind': item['kind'], 'title': item['title'], 'status': item['status'], 'id': item['id'], 'source': 'plan'})
                day += timedelta(days=1)
        for w in work_items or []:
            if w.get('due_on') and a.isoformat() <= w['due_on'] <= b.isoformat() and w.get('status') not in ('done', 'cancelled'):
                out.append({'day': w['due_on'], 'kind': 'work_item', 'title': w['title'], 'status': w.get('status', ''), 'id': w['id'], 'source': 'work_item'})
        for asset in assets or []:
            st = asset.get('status') or {}
            if st.get('date') and a.isoformat() <= st['date'] <= b.isoformat():
                out.append({'day': st['date'], 'kind': 'renewal' if st.get('date_role') != 'expiry' else 'expiry', 'title': '%s (%s)' % (asset['name'], asset['type']), 'status': st.get('state', ''),
                            'id': asset['id'], 'source': 'asset'})
        return sorted(out, key=lambda e: (e['day'], e['kind'], e['title']))
