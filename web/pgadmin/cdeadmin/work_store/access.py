##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Who may see and change what in the Project Manager, and sharing with a team (owner direction 2026-12-28; supersedes the "later, through the master" part of PM-D6).

Two layers, both kept in the local store (``work.fdb``):

* **Capabilities** are Studio permissions a role holds (``pm.people.edit``, ``pm.assets.types``, ``pm.oncall.edit``, ``pm.share``). They gate the store-wide things: editing
  the people directory, defining asset types, keeping the on-call rota, and sharing with everyone. An Administrator holds them all. A user object that cannot say what it
  holds holds nothing.
* **Grants** share one owner's record, or all of an owner's records of one kind, with a principal at a level. Every record has an owner (the person who made it); the owner
  always has the level *manage*. A grant names the kind (incident, work_item, runbook, rota, handover), the record (``*`` for all of the owner's records of that
  kind), the principal (a Studio *user*, a *team* of the people directory, or *everyone*) and the level: **view** (read), **edit** (read and change) or **manage** (also share).

A person is in a team when the directory has them (by Studio user) as a member of it or of a team inside it, so a grant to a department reaches the teams below it. The
highest level any grant gives wins. Nothing here removes a record or a permission another module holds. Assets and their types are shared by the whole installation (they have no owner
to share from); who may define a type is the ``pm.assets.types`` capability. Per-asset or per-type restriction is not built.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from pgadmin.cdeadmin.design_store.identifiers import uuid7

from .store import WorkStore, WorkStoreError, WorkStoreNotFound

KINDS = ('incident', 'work_item', 'runbook', 'rota', 'handover')
LEVELS = ('view', 'edit', 'manage')
PRINCIPALS = ('user', 'team', 'everyone')
RANK = {'none': 0, 'view': 1, 'edit': 2, 'manage': 3}
CAPABILITIES = {
    'pm.people.edit': 'Edit the People Directory and Its Sources',
    'pm.assets.types': 'Define Project Manager Asset Types',
    'pm.oncall.edit': 'Keep the On-Call Rota',
    'pm.share': 'Share Project Manager Records with Everyone',
}
_TIME = '%Y-%m-%dT%H:%M:%SZ'


class NoAccess(WorkStoreError):
    """The person may not see or change that. Reads as not found where the record's existence is not theirs to know."""

    code = 'work_store_forbidden'


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


def holds(user, permission: str) -> bool:
    """Whether a Studio user holds a capability. A user that cannot say holds nothing; an Administrator holds all."""
    for name, args in (('has_permission', (permission,)), ):
        check = getattr(user, name, None)
        if callable(check):
            try:
                if check(*args):
                    return True
            except Exception:  # noqa: BLE001 - an unreadable permission is no permission
                pass
    role = getattr(user, 'has_role', None)
    try:
        return bool(role('Administrator')) if callable(role) else False
    except Exception:  # noqa: BLE001
        return False


class Access:
    def __init__(self, store: WorkStore | None = None, people=None, clock: Callable[[], str] | None = None):
        self.store = store or WorkStore()
        self._people = people
        self._clock = clock or _now

    @property
    def people(self):
        if self._people is None:
            from .people import People
            self._people = People(self.store)
        return self._people

    # -- who someone is ---------------------------------------------------------------------------------------------
    def team_ids(self, user_id) -> set[str]:
        """The teams a Studio user is in, and the teams those sit inside."""
        person = self.people.find_by_user(user_id)
        if person is None:
            return set()
        teams = {t['id']: t['parent_id'] for t in self.people.list_teams()}
        direct = {t['id'] for t in self.people.teams_of(person['id'])}
        out = set(direct)
        for team in direct:
            cursor, seen = teams.get(team), set()
            while cursor and cursor not in seen:
                seen.add(cursor)
                out.add(cursor)
                cursor = teams.get(cursor)
        return out

    def _principals(self, user_id) -> list[tuple[str, str]]:
        return [('user', str(int(user_id))), ('everyone', '*'), *[('team', t) for t in sorted(self.team_ids(user_id))]]

    # -- levels -----------------------------------------------------------------------------------------------------
    def level(self, user_id, kind: str, resource_id: str, owner_id) -> str:
        """The level the person has on one record: *manage* for its owner, else the highest grant that reaches them, else none."""
        if owner_id is not None and int(owner_id) == int(user_id):
            return 'manage'
        principals = self._principals(user_id)
        marks = ' OR '.join('(principal_kind = ? AND principal_id = ?)' for _ in principals)
        flat = [x for pair in principals for x in pair]
        rows = self.store.run(lambda c: c.execute(
            f'SELECT level FROM share_grant WHERE owner_id = ? AND kind = ? AND resource_id IN (?, \'*\') AND ({marks})',
            (int(owner_id), kind, str(resource_id), *flat)).fetchall()) if owner_id is not None else []
        best = max((RANK[r[0]] for r in rows), default=0)
        return next(name for name, rank in RANK.items() if rank == best)

    def require(self, user_id, kind: str, resource_id: str, owner_id, need: str = 'view') -> str:
        got = self.level(user_id, kind, resource_id, owner_id)
        if got == 'none':
            raise WorkStoreNotFound('That %s was not found.' % kind.replace('_', ' '))             # a record shared with nobody you are is not yours to know of
        if RANK[got] < RANK[need]:
            raise NoAccess('You may only %s that %s; this needs the level %s.' % (got, kind.replace('_', ' '), need))
        return got

    def owners_visible(self, user_id, kind: str, need: str = 'view') -> list[int]:
        """The owners whose records of this kind the person may see in general (a grant of ``*``), besides themselves. Used to widen a list."""
        principals = self._principals(user_id)
        marks = ' OR '.join('(principal_kind = ? AND principal_id = ?)' for _ in principals)
        flat = [x for pair in principals for x in pair]
        rows = self.store.run(lambda c: c.execute(f"SELECT DISTINCT owner_id, level FROM share_grant WHERE kind = ? AND resource_id = '*' AND ({marks})", (kind, *flat)).fetchall())
        best: dict[int, int] = {}
        for owner, level in rows:
            best[owner] = max(best.get(owner, 0), RANK[level])
        return sorted(o for o, rank in best.items() if rank >= RANK[need] and o != int(user_id))

    def granted_ids(self, user_id, kind: str, need: str = 'view') -> list[tuple[int, str]]:
        """Records of one kind shared one by one with the person: ``(owner, id)`` pairs."""
        principals = self._principals(user_id)
        marks = ' OR '.join('(principal_kind = ? AND principal_id = ?)' for _ in principals)
        flat = [x for pair in principals for x in pair]
        rows = self.store.run(lambda c: c.execute(f"SELECT owner_id, resource_id, level FROM share_grant WHERE kind = ? AND resource_id <> '*' AND ({marks})", (kind, *flat)).fetchall())
        best: dict[tuple[int, str], int] = {}
        for owner, rid, level in rows:
            best[(owner, rid)] = max(best.get((owner, rid), 0), RANK[level])
        return sorted(k for k, rank in best.items() if rank >= RANK[need] and k[0] != int(user_id))

    _TABLES = {'incident': 'incident', 'work_item': 'work_item', 'runbook': 'runbook_link', 'rota': 'oncall_shift', 'handover': 'handover_entry'}

    def owner_of(self, actor_id, kind, resource_id) -> int:
        """Whose a record is. ``*`` means all the actor's own of that kind. An unknown record reads as not found."""
        if kind not in KINDS:
            raise WorkStoreError('A record to share is one of: %s.' % ', '.join(KINDS))
        if resource_id in (None, '', '*') or kind not in self._TABLES:
            return int(actor_id)
        found = self.store.run(lambda c: c.execute(f'SELECT owner_id FROM {self._TABLES[kind]} WHERE id = ?', (str(resource_id),)).fetchone())
        if found is None:
            raise WorkStoreNotFound('That %s was not found.' % kind.replace('_', ' '))
        return int(found[0])

    # -- grants -----------------------------------------------------------------------------------------------------
    def share(self, actor_id, owner_id, kind, resource_id, principal_kind, principal_id, level, *, actor_user=None) -> dict[str, Any]:
        """Share one record (or ``*``: all the owner's of that kind) with a principal. The actor needs *manage* on it; sharing with everyone also needs ``pm.share``."""
        if kind not in KINDS:
            raise WorkStoreError('A record to share is one of: %s.' % ', '.join(KINDS))
        if level not in LEVELS:
            raise WorkStoreError('A level is one of: %s.' % ', '.join(LEVELS))
        if principal_kind not in PRINCIPALS:
            raise WorkStoreError('Share with a user, a team or everyone.')
        resource_id = str(resource_id or '').strip() or '*'
        self.require(actor_id, kind, resource_id, owner_id, 'manage')
        if principal_kind == 'everyone':
            principal_id = '*'
            if actor_user is not None and not holds(actor_user, 'pm.share'):
                raise NoAccess('Sharing with everyone needs the permission %s.' % 'pm.share')
        else:
            principal_id = str(principal_id or '').strip()
            if not principal_id:
                raise WorkStoreError('Say who to share with.')
            if principal_kind == 'team':
                self.people.get_team(principal_id)
            elif principal_kind == 'user' and not principal_id.isdigit():
                raise WorkStoreError('A user is the number of a Studio user.')
        if principal_kind == 'user' and int(principal_id) == int(owner_id):
            raise WorkStoreError('A record is always its owner\'s; there is nothing to share with the owner.')
        row = {'id': str(uuid7()), 'owner_id': int(owner_id), 'kind': kind, 'resource_id': resource_id, 'principal_kind': principal_kind, 'principal_id': principal_id,
               'level': level, 'created_by': int(actor_id), 'created_at': self._clock()}

        def write(conn):
            found = conn.execute('SELECT id FROM share_grant WHERE owner_id = ? AND kind = ? AND resource_id = ? AND principal_kind = ? AND principal_id = ?',
                                 (row['owner_id'], kind, resource_id, principal_kind, principal_id)).fetchone()
            if found:
                conn.execute('UPDATE share_grant SET level = ?, created_by = ?, created_at = ? WHERE id = ?', (level, row['created_by'], row['created_at'], found[0]))
                row['id'] = found[0]
            else:
                cols = tuple(row)
                conn.execute(f'INSERT INTO share_grant ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})', tuple(row[k] for k in cols))
        self.store.run(write, write=True)
        return row

    def revoke(self, actor_id, grant_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT owner_id, kind, resource_id FROM share_grant WHERE id = ?', (str(grant_id),)).fetchone()
            if found is None:
                raise WorkStoreNotFound('That share was not found.')
            self.require(actor_id, found[1], found[2], found[0], 'manage')
            conn.execute('DELETE FROM share_grant WHERE id = ?', (str(grant_id),))
        self.store.run(write, write=True)
        return {'revoked': str(grant_id)}

    def grants_on(self, actor_id, kind, resource_id, owner_id) -> list[dict[str, Any]]:
        """Who a record is shared with (including shares of all the owner's of that kind). Needs *manage*."""
        self.require(actor_id, kind, resource_id, owner_id, 'manage')
        rows = self.store.run(lambda c: c.execute(
            "SELECT id, resource_id, principal_kind, principal_id, level, created_by, created_at FROM share_grant WHERE owner_id = ? AND kind = ? AND resource_id IN (?, '*') ORDER BY created_at",
            (int(owner_id), kind, str(resource_id))).fetchall())
        return [self._named(dict(zip(('id', 'resource_id', 'principal_kind', 'principal_id', 'level', 'created_by', 'created_at'), r))) for r in rows]

    def _named(self, grant: dict) -> dict:
        name = '' if grant['principal_kind'] == 'everyone' else grant['principal_id']
        try:
            if grant['principal_kind'] == 'team':
                name = self.people.get_team(grant['principal_id'])['name']
            elif grant['principal_kind'] == 'user':
                person = self.people.find_by_user(int(grant['principal_id']))
                name = person['display_name'] if person else 'user %s' % grant['principal_id']
        except WorkStoreError:
            name = '(removed)'
        return {**grant, 'principal_name': name or 'everyone', 'whole_kind': grant['resource_id'] == '*'}

    def shared_with(self, user_id) -> list[dict[str, Any]]:
        """Everything shared with the person: each grant that reaches them, with the owner's name where the directory has it."""
        principals = self._principals(user_id)
        marks = ' OR '.join('(principal_kind = ? AND principal_id = ?)' for _ in principals)
        flat = [x for pair in principals for x in pair]
        rows = self.store.run(lambda c: c.execute(
            f'SELECT id, owner_id, kind, resource_id, level, created_at FROM share_grant WHERE owner_id <> ? AND ({marks}) ORDER BY created_at DESC', (int(user_id), *flat)).fetchall())
        out = []
        for r in rows:
            owner = self.people.find_by_user(r[1])
            out.append({'id': r[0], 'owner_id': r[1], 'owner_name': owner['display_name'] if owner else 'user %s' % r[1], 'kind': r[2], 'resource_id': r[3], 'level': r[4], 'created_at': r[5],
                        'whole_kind': r[3] == '*'})
        return out

    def has_grants(self, kind: str, resource_id: str, owner_id=None) -> bool:
        clause, values = "kind = ? AND resource_id IN (?, '*')", [kind, str(resource_id)]
        if owner_id is not None:
            clause += ' AND owner_id = ?'
            values.append(int(owner_id))
        return bool(self.store.run(lambda c: c.execute(f'SELECT 1 FROM share_grant WHERE {clause} ROWS 1', tuple(values)).fetchone()))
