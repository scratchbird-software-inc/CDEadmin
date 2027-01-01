##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The people directory of the Project Manager (docs/PROJECT_MANAGER.md PM-D17, owner direction 2026-12-28): people, teams and groups, and the management tree.

A person is a resource of a project: a name, contact details, a title, a kind (person, contractor or service), a status (active or inactive), the hours a week they can
give, and who manages them. A person may be a Studio user (``robin_user_id``) or only a name; shifts, assignees and incident people refer to the directory by name or id.
A team is a named group of people (kind team, group or department) with an optional parent team (so teams nest), a lead and members with a role (member, deputy or lead).
The management tree is the ``manager_id`` of each person: a person has at most one manager and the tree has no loop; the tree, a chain of command and a person's reports
(direct or all) are read from it.

Where the people come from. The directory lives in ``work.fdb``. A **source** says where rows come from: *local* (typed here), *file* (a spreadsheet or CSV read
by the caller) or *database* (a table or view read through a connection the person already has open; the host action ``pm_people_read`` reads it, so no credential
reaches this module). A source has a column mapping (external id, name, email, title, manager's external id, team names, status, capacity and so on). Reading it makes a
**plan** (add, update, unchanged, error and, for a full sync, the people no longer listed); only applying the plan changes the directory. A person who is no longer
listed becomes **inactive**, never deleted, so history that names them stays whole. A person added or edited by hand is never overwritten by a source that did not
create them. An HR module (commercial or open source) fits the same way: read its table or export and map the columns.

Text holds no credential. Names and titles are free text (a person may be called Select), so only length and line rules apply.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Mapping

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound

PERSON_KINDS = ('person', 'contractor', 'service')
PERSON_STATUS = ('active', 'inactive')
TEAM_KINDS = ('team', 'group', 'department')
MEMBER_ROLES = ('member', 'deputy', 'lead')
SOURCE_KINDS = ('local', 'file', 'database')
MAPPING_FIELDS = ('external_id', 'display_name', 'email', 'title', 'phone', 'kind', 'status', 'manager', 'teams', 'capacity_hours', 'timezone')
MAX_ROWS = 50000
PERSON_COLUMNS = ('id', 'display_name', 'name_key', 'email', 'title', 'phone', 'kind', 'status', 'robin_user_id', 'manager_id', 'source_id', 'external_id', 'capacity_hours',
                  'timezone', 'created_at', 'updated_at', 'version')
TEAM_COLUMNS = ('id', 'name', 'name_key', 'kind', 'description', 'parent_id', 'lead_id', 'source_id', 'created_at', 'updated_at', 'version')
_TIME = '%Y-%m-%dT%H:%M:%SZ'
_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
_CONTROL = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')
_TRUE = ('1', 'true', 'yes', 'y', 'active', 'on')


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def _text(value, name, limit, *, required=False) -> str:
    text = '' if value is None else str(value).strip()
    if required and not text:
        raise WorkStoreError('%s is needed.' % name)
    if len(text) > limit:
        raise WorkStoreError('%s is at most %d characters.' % (name, limit))
    if '\n' in text or _CONTROL.search(text):
        raise WorkStoreError('%s is one line of plain text.' % name)
    return text


def _key(name: str) -> str:
    return ' '.join(name.casefold().split())


def _email(value) -> str:
    text = _text(value, 'An email address', 200)
    if text and not _EMAIL.match(text):
        raise WorkStoreError('"%s" is not an email address.' % text)
    return text


def _hours(value) -> int:
    if value in (None, ''):
        return 40
    try:
        hours = int(float(str(value)))
    except ValueError:
        raise WorkStoreError('Hours a week is a whole number from 0 to 168.') from None
    if not 0 <= hours <= 168:
        raise WorkStoreError('Hours a week is a whole number from 0 to 168.')
    return hours


def _person(row) -> dict[str, Any]:
    out = {name: row[i] for i, name in enumerate(PERSON_COLUMNS)}
    out.pop('name_key')
    return out


def _team(row) -> dict[str, Any]:
    out = {name: row[i] for i, name in enumerate(TEAM_COLUMNS)}
    out.pop('name_key')
    return out


class People:
    def __init__(self, store: WorkStore | None = None, clock: Callable[[], str] | None = None):
        self.store = store or WorkStore()
        self._clock = clock or _now

    # -- people ---------------------------------------------------------------------------------------------------
    def _one(self, conn, person_id):
        row = conn.execute(f'SELECT {", ".join(PERSON_COLUMNS)} FROM person WHERE id = ?', (str(person_id),)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That person was not found.')
        return _person(row)

    def _row(self, conn, person_id):
        return self._one(conn, person_id)

    def add_person(self, display_name, *, email='', title='', phone='', kind='person', robin_user_id=None, manager_id=None, capacity_hours=None, timezone_name='',
                   source_id=None, external_id='') -> dict[str, Any]:
        if kind not in PERSON_KINDS:
            raise WorkStoreError('A kind is one of: %s.' % ', '.join(PERSON_KINDS))
        name = _text(display_name, 'A name', 160, required=True)
        now = self._clock()
        row = {'id': str(uuid7()), 'display_name': name, 'name_key': _key(name), 'email': _email(email), 'title': _text(title, 'A title', 160), 'phone': _text(phone, 'A phone number', 60),
               'kind': kind, 'status': 'active', 'robin_user_id': int(robin_user_id) if robin_user_id not in (None, '') else None, 'manager_id': manager_id or None,
               'source_id': source_id or None, 'external_id': _text(external_id, 'The external id', 200), 'capacity_hours': _hours(capacity_hours),
               'timezone': _text(timezone_name, 'A time zone', 60), 'created_at': now, 'updated_at': now, 'version': 1}

        def write(conn):
            if row['manager_id']:
                self._one(conn, row['manager_id'])
            if row['robin_user_id'] is not None and conn.execute('SELECT 1 FROM person WHERE robin_user_id = ?', (row['robin_user_id'],)).fetchone():
                raise WorkStoreError('That Studio user is already in the directory.')
            conn.execute(f'INSERT INTO person ({", ".join(PERSON_COLUMNS)}) VALUES ({", ".join("?" * len(PERSON_COLUMNS))})', tuple(row[n] for n in PERSON_COLUMNS))
        self.store.run(write, write=True)
        return _person(tuple(row[n] for n in PERSON_COLUMNS))

    def update_person(self, person_id, *, version, display_name=None, email=None, title=None, phone=None, kind=None, status=None, robin_user_id=..., capacity_hours=None,
                      timezone_name=None) -> dict[str, Any]:
        now = self._clock()

        def write(conn):
            row = self._one(conn, person_id)
            if int(version) != row['version']:
                raise WorkStoreConflict('The person changed since you read them.')
            sets: dict[str, Any] = {}
            if display_name is not None:
                sets['display_name'] = _text(display_name, 'A name', 160, required=True)
                sets['name_key'] = _key(sets['display_name'])
            if email is not None:
                sets['email'] = _email(email)
            if title is not None:
                sets['title'] = _text(title, 'A title', 160)
            if phone is not None:
                sets['phone'] = _text(phone, 'A phone number', 60)
            if kind is not None:
                if kind not in PERSON_KINDS:
                    raise WorkStoreError('A kind is one of: %s.' % ', '.join(PERSON_KINDS))
                sets['kind'] = kind
            if status is not None:
                if status not in PERSON_STATUS:
                    raise WorkStoreError('A status is active or inactive.')
                sets['status'] = status
            if capacity_hours is not None:
                sets['capacity_hours'] = _hours(capacity_hours)
            if timezone_name is not None:
                sets['timezone'] = _text(timezone_name, 'A time zone', 60)
            if robin_user_id is not ...:
                value = int(robin_user_id) if robin_user_id not in (None, '') else None
                if value is not None and conn.execute('SELECT 1 FROM person WHERE robin_user_id = ? AND id <> ?', (value, row['id'])).fetchone():
                    raise WorkStoreError('That Studio user is already in the directory.')
                sets['robin_user_id'] = value
            sets.update(updated_at=now, version=row['version'] + 1)
            conn.execute('UPDATE person SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row['id']))
            return self._one(conn, row['id'])
        return self.store.run(write, write=True)

    def get_person(self, person_id) -> dict[str, Any]:
        found = self.store.run(lambda c: self._one(c, person_id))
        found['teams'] = self.teams_of(person_id)
        found['reports'] = len(self.reports(person_id))
        found['chain'] = [{'id': p['id'], 'display_name': p['display_name']} for p in self.chain(person_id)]
        return found

    def find_by_name(self, name) -> dict[str, Any] | None:
        key = _key(str(name or ''))
        if not key:
            return None
        row = self.store.run(lambda c: c.execute(f'SELECT {", ".join(PERSON_COLUMNS)} FROM person WHERE name_key = ? ROWS 1', (key,)).fetchone())
        return _person(row) if row else None

    def find_by_user(self, robin_user_id) -> dict[str, Any] | None:
        row = self.store.run(lambda c: c.execute(f'SELECT {", ".join(PERSON_COLUMNS)} FROM person WHERE robin_user_id = ? ROWS 1', (int(robin_user_id),)).fetchone())
        return _person(row) if row else None

    def list_people(self, *, query='', status=None, team_id=None, kind=None, limit=500) -> list[dict[str, Any]]:
        clause, values = '1 = 1', []
        if status in PERSON_STATUS:
            clause += ' AND status = ?'
            values.append(status)
        if kind in PERSON_KINDS:
            clause += ' AND kind = ?'
            values.append(kind)
        if query:
            clause += ' AND (name_key CONTAINING ? OR LOWER(email) CONTAINING ? OR LOWER(title) CONTAINING ?)'
            values.extend([_key(query)] * 3)
        if team_id:
            clause += ' AND id IN (SELECT person_id FROM team_member WHERE team_id = ?)'
            values.append(str(team_id))
        rows = self.store.run(lambda c: c.execute(f'SELECT {", ".join(PERSON_COLUMNS)} FROM person WHERE {clause} ORDER BY name_key ROWS {int(limit)}', tuple(values)).fetchall())
        return [_person(r) for r in rows]

    # -- the management tree --------------------------------------------------------------------------------------
    def set_manager(self, person_id, manager_id, *, version=None) -> dict[str, Any]:
        now = self._clock()

        def write(conn):
            row = self._one(conn, person_id)
            if version is not None and int(version) != row['version']:
                raise WorkStoreConflict('The person changed since you read them.')
            if manager_id:
                self._one(conn, manager_id)
                if str(manager_id) == row['id']:
                    raise WorkStoreError('A person cannot manage themselves.')
                seen, cursor = set(), str(manager_id)
                while cursor:                                                  # the new manager's chain must not lead back to this person
                    if cursor == row['id']:
                        raise WorkStoreError('That would make a loop: %s already manages (directly or not) the person chosen.' % row['display_name'])
                    if cursor in seen:
                        break
                    seen.add(cursor)
                    found = conn.execute('SELECT manager_id FROM person WHERE id = ?', (cursor,)).fetchone()
                    cursor = found[0] if found else None
            conn.execute('UPDATE person SET manager_id = ?, updated_at = ?, version = version + 1 WHERE id = ?', (str(manager_id) if manager_id else None, now, row['id']))
            return self._one(conn, row['id'])
        return self.store.run(write, write=True)

    def _managers(self) -> dict[str, str | None]:
        rows = self.store.run(lambda c: c.execute('SELECT id, manager_id FROM person').fetchall())
        return {r[0]: r[1] for r in rows}

    def chain(self, person_id) -> list[dict[str, Any]]:
        """The chain of command, nearest manager first."""
        managers = self._managers()
        out, seen, cursor = [], {str(person_id)}, managers.get(str(person_id))
        while cursor and cursor not in seen:
            seen.add(cursor)
            out.append(cursor)
            cursor = managers.get(cursor)
        return [self.store.run(lambda c, i=i: self._one(c, i)) for i in out]

    def reports(self, person_id, *, direct=True) -> list[dict[str, Any]]:
        managers = self._managers()
        found, frontier = [], [str(person_id)]
        seen = set(frontier)
        while frontier:
            frontier = [p for p, m in managers.items() if m in frontier and p not in seen]
            seen.update(frontier)
            found.extend(frontier)
            if direct:
                break
        if not found:
            return []
        people = {p['id']: p for p in self.list_people(limit=100000)}
        return [people[i] for i in found if i in people]

    def tree(self, root_id=None, *, include_inactive=False) -> list[dict[str, Any]]:
        """The management tree as nested nodes (``reports`` inside each). With no root: everyone with no manager (or whose manager is not shown), as the roots."""
        people = {p['id']: p for p in self.list_people(limit=100000) if include_inactive or p['status'] == 'active'}
        children: dict[str | None, list[str]] = {}
        for p in people.values():
            parent = p['manager_id'] if p['manager_id'] in people else None
            children.setdefault(parent, []).append(p['id'])

        def node(pid, seen):
            p = people[pid]
            kids = [] if pid in seen else [node(c, seen | {pid}) for c in sorted(children.get(pid, []), key=lambda i: people[i]['display_name'].casefold())]
            return {'id': pid, 'display_name': p['display_name'], 'title': p['title'], 'status': p['status'], 'kind': p['kind'], 'capacity_hours': p['capacity_hours'],
                    'span': len(kids), 'reports': kids}
        if root_id:
            if str(root_id) not in people:
                raise WorkStoreNotFound('That person was not found.')
            return [node(str(root_id), set())]
        return [node(r, set()) for r in sorted(children.get(None, []), key=lambda i: people[i]['display_name'].casefold())]

    # -- teams ----------------------------------------------------------------------------------------------------
    def _team_one(self, conn, team_id):
        row = conn.execute(f'SELECT {", ".join(TEAM_COLUMNS)} FROM team WHERE id = ?', (str(team_id),)).fetchone()
        if row is None:
            raise WorkStoreNotFound('That team was not found.')
        return _team(row)

    def add_team(self, name, *, kind='team', description='', parent_id=None, lead_id=None, source_id=None) -> dict[str, Any]:
        if kind not in TEAM_KINDS:
            raise WorkStoreError('A kind is one of: %s.' % ', '.join(TEAM_KINDS))
        clean = _text(name, 'A name', 120, required=True)
        now = self._clock()
        row = {'id': str(uuid7()), 'name': clean, 'name_key': _key(clean), 'kind': kind, 'description': _text(description, 'A description', 400), 'parent_id': parent_id or None,
               'lead_id': lead_id or None, 'source_id': source_id or None, 'created_at': now, 'updated_at': now, 'version': 1}

        def write(conn):
            if conn.execute('SELECT 1 FROM team WHERE name_key = ? AND COALESCE(parent_id, \'\') = ?', (row['name_key'], row['parent_id'] or '')).fetchone():
                raise WorkStoreError('There is already a %s called %s here.' % (kind, clean))
            if row['parent_id']:
                self._team_one(conn, row['parent_id'])
            if row['lead_id']:
                self._one(conn, row['lead_id'])
            conn.execute(f'INSERT INTO team ({", ".join(TEAM_COLUMNS)}) VALUES ({", ".join("?" * len(TEAM_COLUMNS))})', tuple(row[n] for n in TEAM_COLUMNS))
            if row['lead_id']:
                conn.execute('INSERT INTO team_member (team_id, person_id, role, added_at) VALUES (?, ?, ?, ?)', (row['id'], row['lead_id'], 'lead', now))
        self.store.run(write, write=True)
        return _team(tuple(row[n] for n in TEAM_COLUMNS))

    def update_team(self, team_id, *, version, name=None, description=None, kind=None, parent_id=..., lead_id=...) -> dict[str, Any]:
        now = self._clock()

        def write(conn):
            row = self._team_one(conn, team_id)
            if int(version) != row['version']:
                raise WorkStoreConflict('The team changed since you read it.')
            sets: dict[str, Any] = {}
            if name is not None:
                sets['name'] = _text(name, 'A name', 120, required=True)
                sets['name_key'] = _key(sets['name'])
            if description is not None:
                sets['description'] = _text(description, 'A description', 400)
            if kind is not None:
                if kind not in TEAM_KINDS:
                    raise WorkStoreError('A kind is one of: %s.' % ', '.join(TEAM_KINDS))
                sets['kind'] = kind
            if parent_id is not ...:
                new_parent = str(parent_id) if parent_id else None
                if new_parent:
                    self._team_one(conn, new_parent)
                    cursor, seen = new_parent, set()
                    while cursor:
                        if cursor == row['id']:
                            raise WorkStoreError('That would make a loop: a team cannot sit inside itself or one of its own teams.')
                        if cursor in seen:
                            break
                        seen.add(cursor)
                        found = conn.execute('SELECT parent_id FROM team WHERE id = ?', (cursor,)).fetchone()
                        cursor = found[0] if found else None
                sets['parent_id'] = new_parent
            if lead_id is not ...:
                new_lead = str(lead_id) if lead_id else None
                if new_lead:
                    self._one(conn, new_lead)
                    conn.execute('UPDATE team_member SET role = ? WHERE team_id = ? AND role = ?', ('member', row['id'], 'lead'))
                    if conn.execute('SELECT 1 FROM team_member WHERE team_id = ? AND person_id = ?', (row['id'], new_lead)).fetchone():
                        conn.execute('UPDATE team_member SET role = ? WHERE team_id = ? AND person_id = ?', ('lead', row['id'], new_lead))
                    else:
                        conn.execute('INSERT INTO team_member (team_id, person_id, role, added_at) VALUES (?, ?, ?, ?)', (row['id'], new_lead, 'lead', now))
                sets['lead_id'] = new_lead
            sets.update(updated_at=now, version=row['version'] + 1)
            conn.execute('UPDATE team SET %s WHERE id = ?' % ', '.join('%s = ?' % k for k in sets), (*sets.values(), row['id']))
            return self._team_one(conn, row['id'])
        return self.store.run(write, write=True)

    def delete_team(self, team_id, *, version) -> dict[str, Any]:
        def write(conn):
            row = self._team_one(conn, team_id)
            if int(version) != row['version']:
                raise WorkStoreConflict('The team changed since you read it.')
            if conn.execute('SELECT 1 FROM team WHERE parent_id = ?', (row['id'],)).fetchone():
                raise WorkStoreError('This team has teams inside it. Move or delete them first.')
            conn.execute('DELETE FROM team_member WHERE team_id = ?', (row['id'],))
            conn.execute('DELETE FROM team WHERE id = ?', (row['id'],))
        self.store.run(write, write=True)
        return {'deleted': str(team_id)}

    def get_team(self, team_id) -> dict[str, Any]:
        team = self.store.run(lambda c: self._team_one(c, team_id))
        team['members'] = self.members(team_id)
        return team

    def list_teams(self) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join(TEAM_COLUMNS)}, (SELECT COUNT(*) FROM team_member m WHERE m.team_id = team.id) FROM team ORDER BY name_key').fetchall())
        return [{**_team(r[:len(TEAM_COLUMNS)]), 'member_count': r[len(TEAM_COLUMNS)]} for r in rows]

    def team_tree(self) -> list[dict[str, Any]]:
        teams = {t['id']: t for t in self.list_teams()}
        kids: dict[str | None, list[str]] = {}
        for t in teams.values():
            kids.setdefault(t['parent_id'] if t['parent_id'] in teams else None, []).append(t['id'])

        def node(i, seen):
            t = teams[i]
            return {'id': i, 'name': t['name'], 'kind': t['kind'], 'lead_id': t['lead_id'], 'member_count': t['member_count'],
                    'teams': [] if i in seen else [node(c, seen | {i}) for c in sorted(kids.get(i, []), key=lambda k: teams[k]['name'].casefold())]}
        return [node(r, set()) for r in sorted(kids.get(None, []), key=lambda k: teams[k]['name'].casefold())]

    def add_member(self, team_id, person_id, role='member') -> dict[str, Any]:
        if role not in MEMBER_ROLES:
            raise WorkStoreError('A role is one of: %s.' % ', '.join(MEMBER_ROLES))
        now = self._clock()

        def write(conn):
            self._team_one(conn, team_id)
            self._one(conn, person_id)
            if conn.execute('SELECT 1 FROM team_member WHERE team_id = ? AND person_id = ?', (str(team_id), str(person_id))).fetchone():
                conn.execute('UPDATE team_member SET role = ? WHERE team_id = ? AND person_id = ?', (role, str(team_id), str(person_id)))
            else:
                conn.execute('INSERT INTO team_member (team_id, person_id, role, added_at) VALUES (?, ?, ?, ?)', (str(team_id), str(person_id), role, now))
            if role == 'lead':
                conn.execute('UPDATE team_member SET role = ? WHERE team_id = ? AND role = ? AND person_id <> ?', ('member', str(team_id), 'lead', str(person_id)))
                conn.execute('UPDATE team SET lead_id = ?, updated_at = ?, version = version + 1 WHERE id = ?', (str(person_id), now, str(team_id)))
        self.store.run(write, write=True)
        return {'team_id': str(team_id), 'person_id': str(person_id), 'role': role}

    def remove_member(self, team_id, person_id) -> dict[str, Any]:
        def write(conn):
            if conn.execute('SELECT 1 FROM team_member WHERE team_id = ? AND person_id = ?', (str(team_id), str(person_id))).fetchone() is None:
                raise WorkStoreNotFound('That person is not in this team.')
            conn.execute('DELETE FROM team_member WHERE team_id = ? AND person_id = ?', (str(team_id), str(person_id)))
            conn.execute('UPDATE team SET lead_id = NULL WHERE id = ? AND lead_id = ?', (str(team_id), str(person_id)))
        self.store.run(write, write=True)
        return {'removed': str(person_id)}

    def members(self, team_id, *, include_teams_inside=False) -> list[dict[str, Any]]:
        ids = [str(team_id)]
        if include_teams_inside:
            teams = {t['id']: t['parent_id'] for t in self.list_teams()}
            grew = True
            while grew:
                grew = False
                for t, parent in teams.items():
                    if parent in ids and t not in ids:
                        ids.append(t)
                        grew = True
        marks = ', '.join('?' * len(ids))
        rows = self.store.run(lambda c: c.execute(
            f'SELECT {", ".join("p." + n for n in PERSON_COLUMNS)}, m.role, m.team_id FROM team_member m JOIN person p ON p.id = m.person_id WHERE m.team_id IN ({marks}) ORDER BY p.name_key',
            tuple(ids)).fetchall())
        out = {}
        for r in rows:
            person = _person(r[:len(PERSON_COLUMNS)])
            if person['id'] not in out or r[len(PERSON_COLUMNS)] == 'lead':
                out[person['id']] = {**person, 'role': r[len(PERSON_COLUMNS)], 'team_id': r[len(PERSON_COLUMNS) + 1]}
        return list(out.values())

    def teams_of(self, person_id) -> list[dict[str, Any]]:
        rows = self.store.run(lambda c: c.execute('SELECT t.id, t.name, t.kind, m.role FROM team_member m JOIN team t ON t.id = m.team_id WHERE m.person_id = ? ORDER BY t.name_key',
                                                  (str(person_id),)).fetchall())
        return [{'id': r[0], 'name': r[1], 'kind': r[2], 'role': r[3]} for r in rows]

    # -- resources: what a person can give and what they have been given ------------------------------------------
    def resources(self, *, team_id=None) -> list[dict[str, Any]]:
        """Each active person with their weekly hours and the open work items assigned to them by name (items are tied to people by the name written in the item)."""
        people = self.list_people(status='active', team_id=team_id, limit=100000)
        counts = self.store.run(lambda c: c.execute("SELECT LOWER(TRIM(assignee)), COUNT(*), SUM(CASE WHEN due_on < ? THEN 1 ELSE 0 END) FROM work_item "
                                                    "WHERE status <> 'done' AND assignee <> '' GROUP BY LOWER(TRIM(assignee))", (self._clock()[:10],)).fetchall())
        by_name = {r[0]: (r[1], r[2] or 0) for r in counts}
        out = []
        for p in people:
            open_items, overdue = by_name.get(' '.join(p['display_name'].casefold().split()), (0, 0))
            out.append({'id': p['id'], 'display_name': p['display_name'], 'title': p['title'], 'kind': p['kind'], 'capacity_hours': p['capacity_hours'],
                        'open_items': open_items, 'overdue_items': overdue, 'manager_id': p['manager_id']})
        return out

    # -- sources (a database, a file, the HR system) --------------------------------------------------------------
    def add_source(self, name, kind, *, connection_ref='', object_name='', mapping=None, full_sync=False) -> dict[str, Any]:
        if kind not in SOURCE_KINDS:
            raise WorkStoreError('A source is one of: %s.' % ', '.join(SOURCE_KINDS))
        clean = _text(name, 'A name', 120, required=True)
        mapping = self._mapping(mapping or {})
        if kind == 'database' and not (connection_ref and object_name):
            raise WorkStoreError('A database source needs a connection and the table or view to read.')
        if kind != 'local' and not mapping.get('display_name'):
            raise WorkStoreError('Say which column holds the name.')
        if kind != 'local' and not mapping.get('external_id'):
            raise WorkStoreError('Say which column holds the identifier the source keeps for each person.')
        row = {'id': str(uuid7()), 'name': clean, 'kind': kind, 'connection_ref': _text(connection_ref, 'The connection', 200), 'object_name': _text(object_name, 'The table or view', 300),
               'mapping_json': json.dumps(mapping, sort_keys=True), 'full_sync': 1 if full_sync else 0, 'last_sync_at': None, 'last_result': '', 'created_at': self._clock()}
        cols = tuple(row)
        self.store.run(lambda c: c.execute(f'INSERT INTO people_source ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})', tuple(row[k] for k in cols)), write=True)
        return self._source_view(row)

    @staticmethod
    def _mapping(raw: Mapping) -> dict[str, str]:
        bad = [k for k in raw if k not in MAPPING_FIELDS]
        if bad:
            raise WorkStoreError('Unknown mapping field %s. The fields are: %s.' % (bad[0], ', '.join(MAPPING_FIELDS)))
        return {k: _text(v, 'A column name', 200) for k, v in raw.items() if v not in (None, '')}

    @staticmethod
    def _source_view(row) -> dict[str, Any]:
        return {'id': row['id'], 'name': row['name'], 'kind': row['kind'], 'connection_ref': row['connection_ref'], 'object_name': row['object_name'],
                'mapping': json.loads(row['mapping_json'] or '{}'), 'full_sync': bool(row['full_sync']), 'last_sync_at': row['last_sync_at'], 'last_result': row['last_result'],
                'created_at': row['created_at']}

    def sources(self) -> list[dict[str, Any]]:
        cols = ('id', 'name', 'kind', 'connection_ref', 'object_name', 'mapping_json', 'full_sync', 'last_sync_at', 'last_result', 'created_at')
        rows = self.store.run(lambda c: c.execute(f'SELECT {", ".join(cols)} FROM people_source ORDER BY name').fetchall())
        return [self._source_view(dict(zip(cols, r))) for r in rows]

    def source(self, source_id) -> dict[str, Any]:
        for s in self.sources():
            if s['id'] == str(source_id):
                return s
        raise WorkStoreNotFound('That source was not found.')

    def remove_source(self, source_id) -> dict[str, Any]:
        """Remove a source. Its people stay in the directory as they are (now hand-kept); nothing is deleted."""
        def write(conn):
            self.source(source_id)
            conn.execute('UPDATE person SET source_id = NULL WHERE source_id = ?', (str(source_id),))
            conn.execute('UPDATE team SET source_id = NULL WHERE source_id = ?', (str(source_id),))
            conn.execute('DELETE FROM people_source WHERE id = ?', (str(source_id),))
        self.store.run(write, write=True)
        return {'removed': str(source_id)}

    def plan(self, source_id, rows: Iterable[Mapping], *, full_sync: bool | None = None) -> dict[str, Any]:
        """Read rows against a source's mapping and say what applying them would do. Changes nothing."""
        source = self.source(source_id)
        full = source['full_sync'] if full_sync is None else bool(full_sync)
        mapping = source['mapping']
        rows = list(rows)
        if len(rows) > MAX_ROWS:
            raise WorkStoreError('A source gives at most %d people at a time.' % MAX_ROWS)
        existing = {p['external_id']: p for p in self.list_people(limit=100000) if p['source_id'] == source['id'] and p['external_id']}
        by_name = {p['name_key'] if 'name_key' in p else _key(p['display_name']): p for p in self.list_people(limit=100000)}
        items, seen, errors = [], set(), 0

        def cell(row, field):
            column = mapping.get(field)
            return None if not column else row.get(column)
        for number, row in enumerate(rows, 1):
            ext = _text(cell(row, 'external_id'), 'The identifier', 200)
            try:
                if not ext:
                    raise WorkStoreError('The identifier is empty.')
                if ext in seen:
                    raise WorkStoreError('The identifier %s appears twice in the source.' % ext)
                seen.add(ext)
                fields = {'display_name': _text(cell(row, 'display_name'), 'The name', 160, required=True), 'email': _email(cell(row, 'email')),
                          'title': _text(cell(row, 'title'), 'The title', 160), 'phone': _text(cell(row, 'phone'), 'The phone number', 60),
                          'kind': (str(cell(row, 'kind') or 'person').strip().lower() or 'person'), 'capacity_hours': _hours(cell(row, 'capacity_hours')),
                          'timezone': _text(cell(row, 'timezone'), 'The time zone', 60)}
                if fields['kind'] not in PERSON_KINDS:
                    raise WorkStoreError('The kind %s is not one of: %s.' % (fields['kind'], ', '.join(PERSON_KINDS)))
                raw_status = cell(row, 'status')
                fields['status'] = 'active' if raw_status in (None, '') or str(raw_status).strip().lower() in _TRUE else 'inactive'
                teams = [t.strip() for t in re.split(r'[;|]', str(cell(row, 'teams') or '')) if t.strip()]
                manager = _text(cell(row, 'manager'), 'The manager', 200)
            except WorkStoreError as error:
                errors += 1
                items.append({'row': number, 'external_id': ext, 'action': 'error', 'error': str(error)})
                continue
            current = existing.get(ext)
            clash = by_name.get(_key(fields['display_name']))
            if current is None:
                action, changes = 'add', {}                                    # a hand-kept person of the same name stays: this is a second person, flagged below
            else:
                changes = {k: [current[k], v] for k, v in fields.items() if current.get(k) != v}
                action = 'update' if changes else 'unchanged'
            items.append({'row': number, 'external_id': ext, 'action': action, 'fields': fields, 'teams': teams, 'manager': manager, 'changes': changes,
                          'same_name_as': clash['id'] if clash and (current is None or clash['id'] != current['id']) else None})
        missing = [{'id': p['id'], 'display_name': p['display_name'], 'external_id': ext} for ext, p in existing.items() if ext not in seen and p['status'] == 'active'] if full else []
        counts = {a: sum(1 for i in items if i['action'] == a) for a in ('add', 'update', 'unchanged', 'error')}
        counts['deactivate'] = len(missing)
        return {'source_id': source['id'], 'full_sync': full, 'counts': counts, 'items': items, 'missing': missing}

    def apply(self, source_id, plan: Mapping) -> dict[str, Any]:
        """Apply a plan made by ``plan``. A row with an error is skipped; people no longer listed (full sync) become inactive; managers and teams are resolved after everyone is in."""
        source = self.source(source_id)
        if plan.get('source_id') != source['id']:
            raise WorkStoreError('That plan is for another source.')
        now = self._clock()
        added = updated = deactivated = 0

        def write(conn):
            nonlocal added, updated, deactivated
            ids: dict[str, str] = {}
            for row in conn.execute('SELECT external_id, id FROM person WHERE source_id = ? AND external_id <> \'\'', (source['id'],)).fetchall():
                ids[row[0]] = row[1]
            for item in plan['items']:
                if item['action'] not in ('add', 'update'):
                    continue
                f = item['fields']
                if item['action'] == 'add':
                    pid = str(uuid7())
                    conn.execute(f'INSERT INTO person ({", ".join(PERSON_COLUMNS)}) VALUES ({", ".join("?" * len(PERSON_COLUMNS))})',
                                 (pid, f['display_name'], _key(f['display_name']), f['email'], f['title'], f['phone'], f['kind'], f['status'], None, None, source['id'],
                                  item['external_id'], f['capacity_hours'], f['timezone'], now, now, 1))
                    ids[item['external_id']] = pid
                    added += 1
                else:
                    pid = ids[item['external_id']]
                    conn.execute('UPDATE person SET display_name = ?, name_key = ?, email = ?, title = ?, phone = ?, kind = ?, status = ?, capacity_hours = ?, timezone = ?, '
                                 'updated_at = ?, version = version + 1 WHERE id = ?',
                                 (f['display_name'], _key(f['display_name']), f['email'], f['title'], f['phone'], f['kind'], f['status'], f['capacity_hours'], f['timezone'], now, pid))
                    updated += 1
            for item in plan['items']:                                                    # managers: by the source's identifier, never a loop
                if item['action'] not in ('add', 'update', 'unchanged') or item['external_id'] not in ids:
                    continue
                pid, manager = ids[item['external_id']], ids.get(item.get('manager') or '')
                if manager and manager != pid and not self._leads_back(conn, manager, pid):
                    conn.execute('UPDATE person SET manager_id = ? WHERE id = ? AND COALESCE(manager_id, \'\') <> ?', (manager, pid, manager))
                elif item.get('manager') == '' and item['action'] != 'unchanged':
                    conn.execute('UPDATE person SET manager_id = NULL WHERE id = ?', (pid,))
            for item in plan['items']:                                                    # teams the source names (created once, marked as the source's)
                if item['action'] not in ('add', 'update', 'unchanged') or item['external_id'] not in ids:
                    continue
                for team_name in item.get('teams', []):
                    found = conn.execute('SELECT id FROM team WHERE name_key = ? AND parent_id IS NULL', (_key(team_name),)).fetchone()
                    tid = found[0] if found else str(uuid7())
                    if not found:
                        conn.execute(f'INSERT INTO team ({", ".join(TEAM_COLUMNS)}) VALUES ({", ".join("?" * len(TEAM_COLUMNS))})',
                                     (tid, team_name, _key(team_name), 'team', '', None, None, source['id'], now, now, 1))
                    if not conn.execute('SELECT 1 FROM team_member WHERE team_id = ? AND person_id = ?', (tid, ids[item['external_id']])).fetchone():
                        conn.execute('INSERT INTO team_member (team_id, person_id, role, added_at) VALUES (?, ?, ?, ?)', (tid, ids[item['external_id']], 'member', now))
            for gone in plan.get('missing', []):
                conn.execute("UPDATE person SET status = 'inactive', updated_at = ?, version = version + 1 WHERE id = ? AND source_id = ?", (now, gone['id'], source['id']))
                deactivated += 1
            summary = '%d added, %d updated, %d deactivated' % (added, updated, deactivated)
            conn.execute('UPDATE people_source SET last_sync_at = ?, last_result = ? WHERE id = ?', (now, summary, source['id']))
        self.store.run(write, write=True)
        return {'added': added, 'updated': updated, 'deactivated': deactivated, 'skipped': plan['counts'].get('error', 0)}

    @staticmethod
    def _leads_back(conn, manager_id, person_id) -> bool:
        cursor, seen = manager_id, set()
        while cursor and cursor not in seen:
            if cursor == person_id:
                return True
            seen.add(cursor)
            found = conn.execute('SELECT manager_id FROM person WHERE id = ?', (cursor,)).fetchone()
            cursor = found[0] if found else None
        return False
