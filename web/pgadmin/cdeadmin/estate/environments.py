##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The promotion path: the ordered environments a change moves through (DM-ENV-01, DM-D18).

The path is the user's own ordered list of environment tags, kept in ``work.fdb``. The default is Development, Staging, Production.
Personal and Analysis sit outside the path and cannot be put on it. Any other tag, including one the user typed, may be on the path
or off it. The page changes the order only: it never changes a connection's tag, and the position of an environment does not decide
which connections ask for a production confirmation (that follows the Production tag, DM-D16).
"""

from __future__ import annotations

from pgadmin.cdeadmin.endpoints.environment_tags import (
    STANDARD_TAGS, normalise_tag, offered_tags,
)
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError

DEFAULT_PATH = ('Development', 'Staging', 'Production')
OUTSIDE_THE_PATH = ('Personal', 'Analysis')
MAX_STEPS = 8


def check_path(names) -> list[str]:
    """The path to store for ``names``, or ``WorkStoreError`` saying what is wrong."""
    if not isinstance(names, (list, tuple)) or not all(isinstance(name, str) for name in names):
        raise WorkStoreError('The path is a list of environment names.')
    path, seen = [], set()
    for name in names:
        try:
            label = normalise_tag(name)
        except ValueError as error:
            raise WorkStoreError(str(error)) from None
        if label is None:
            raise WorkStoreError('An environment on the path needs a name.')
        if label in OUTSIDE_THE_PATH:
            raise WorkStoreError('%s sits outside the path.' % label)
        if label.casefold() in seen:
            raise WorkStoreError('%s is on the path twice.' % label)
        seen.add(label.casefold())
        path.append(label)
    if not path:
        raise WorkStoreError('The path needs at least one environment.')
    if len(path) > MAX_STEPS:
        raise WorkStoreError('The path has at most %d environments.' % MAX_STEPS)
    return path


class EnvironmentPath:
    def __init__(self, store: WorkStore | None = None):
        self.store = store or WorkStore()

    def get(self, user_id) -> dict:
        """``{'path': [...], 'is_default': bool}``."""
        rows = self.store.run(lambda c: c.execute(
            'SELECT name FROM environment_path WHERE user_id = ? ORDER BY step_no', (int(user_id),)).fetchall())
        if not rows:
            return {'path': list(DEFAULT_PATH), 'is_default': True}
        return {'path': [row[0] for row in rows], 'is_default': False}

    def set(self, user_id, names) -> dict:
        path = check_path(names)

        def write(conn):
            conn.execute('DELETE FROM environment_path WHERE user_id = ?', (int(user_id),))
            for step, name in enumerate(path):
                conn.execute('INSERT INTO environment_path (user_id, step_no, name) VALUES (?, ?, ?)',
                             (int(user_id), step, name))
        self.store.run(write, write=True)
        return self.get(user_id)

    def reset(self, user_id) -> dict:
        self.store.run(lambda c: c.execute('DELETE FROM environment_path WHERE user_id = ?', (int(user_id),)), write=True)
        return self.get(user_id)


def describe(stored: dict, tagged: list[tuple[int, str, str | None]]) -> dict:
    """What the page shows. ``tagged`` is ``(server_id, name, tag)`` for each of the user's connections.

    Every environment in use or offered appears once, in the path or outside it, with its connections. A connection with no tag
    is listed apart, not placed in any environment.
    """
    in_use = [tag for _sid, _name, tag in tagged if tag]
    known = {label.casefold(): label for label in offered_tags(in_use)}
    for name in stored['path']:
        known.setdefault(name.casefold(), name)
    by_tag: dict[str, list[dict]] = {}
    untagged = []
    for sid, name, tag in tagged:
        entry = {'server_id': sid, 'name': name}
        if tag:
            by_tag.setdefault(tag.casefold(), []).append(entry)
        else:
            untagged.append(entry)

    def environment(label):
        found = sorted(by_tag.get(label.casefold(), []), key=lambda item: item['name'].casefold())
        return {'name': label, 'standard': label in STANDARD_TAGS, 'connections': found}
    path = [environment(known.get(name.casefold(), name)) for name in stored['path']]
    on_path = {item['name'].casefold() for item in path}
    outside = [environment(label) for key, label in known.items() if key not in on_path]
    outside.sort(key=lambda item: (OUTSIDE_THE_PATH.index(item['name']) if item['name'] in OUTSIDE_THE_PATH else len(OUTSIDE_THE_PATH),
                                   item['name'].casefold()))
    return {'path': path, 'outside': outside, 'untagged': sorted(untagged, key=lambda item: item['name'].casefold()),
            'is_default': stored['is_default'], 'fixed_outside': list(OUTSIDE_THE_PATH)}
