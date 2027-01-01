##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Database assets that know and show their state (owner direction 2026-12-28; PM-AST-13).

An asset (usually a *Database* or *Server*) can be linked to one of the person's Studio connections. Its state is then the connection's live state, read from the Data
Manager's connection state service (``connection_state.tool_connections.ToolConnections``): ``connected``, ``not_connected``, ``dropped``, ``failed`` or
``needs_verification``, or ``unknown`` when the connection is not the person's or has been removed. Nothing is stored about the live state; only the link and the result of
the last check (when, whether it was up, the state, and why not) are kept, so a screen can say "last checked 10:02, not up: the connection does not save its credentials".

* **Check** asks the Data Manager to bring the connection up (its own trial session, opened and closed, only for a connection that can start without the person). It
  answers up or not up and why. It is a real attempt, not a read of the last state.
* **Start several** checks many assets at once and answers each, so a module that needs three databases at the same time asks once and learns which are up. One asset
  failing never stops the others.
* **Stop** is not built: the Data Manager's connection service reports sessions and can open a trial one, but closing a person's session is theirs to do in the Data
  Manager. The state shown follows when they do.

Starting or stopping a database *server process* is not Studio's job and is not offered.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from .store import WorkStore, WorkStoreError, WorkStoreNotFound

_TIME = '%Y-%m-%dT%H:%M:%SZ'
MAX_BATCH = 50


def _now() -> str:
    return datetime.now(timezone.utc).strftime(_TIME)


class AssetStates:
    def __init__(self, store: WorkStore | None = None, connections=None, clock: Callable[[], str] | None = None, access=None):
        """``connections`` is a ``ToolConnections`` (or anything with ``list``, ``status`` and ``start``), or a callable that makes one."""
        self.store = store or WorkStore()
        self._connections = connections
        self._clock = clock or _now
        self.access = access

    def _tools(self):
        tools = self._connections() if callable(self._connections) else self._connections
        if tools is None:
            raise WorkStoreError('The Data Manager\'s connections are not available here.')
        return tools

    def _asset(self, conn, asset_id):
        row = conn.execute('SELECT id, name, deleted_at FROM asset WHERE id = ?', (str(asset_id),)).fetchone()
        if row is None or row[2]:
            raise WorkStoreNotFound('That asset does not exist.')
        return {'id': row[0], 'name': row[1]}

    # -- links ------------------------------------------------------------------------------------------------------
    def link(self, user_id, asset_id, connection_id) -> dict[str, Any]:
        """Tie an asset to one of the person's connections. One connection per asset; the person who linked it re-links to replace it (forgetting the last check); another person's link is never replaced."""
        connection_id = str(connection_id or '').strip()
        if not connection_id:
            raise WorkStoreError('Choose a connection.')
        known = [c for c in self._tools().list(user_id) if c['connectionId'] == connection_id]
        if not known:
            raise WorkStoreError('That is not one of your connections.')
        now = self._clock()

        def write(conn):
            self._asset(conn, asset_id)
            held = conn.execute('SELECT owner_id FROM asset_connection WHERE asset_id = ?', (str(asset_id),)).fetchone()
            if held is not None and int(held[0]) != int(user_id):                           # one link per asset: another person's is not replaced silently
                raise WorkStoreError('That asset is already linked to another person\'s connection. They unlink it before you link yours.')
            conn.execute('DELETE FROM asset_connection WHERE asset_id = ?', (str(asset_id),))
            conn.execute('INSERT INTO asset_connection (asset_id, owner_id, connection_id, linked_at) VALUES (?, ?, ?, ?)', (str(asset_id), int(user_id), connection_id, now))
        self.store.run(write, write=True)
        return self.state(user_id, asset_id)

    def unlink(self, user_id, asset_id) -> dict[str, Any]:
        def write(conn):
            found = conn.execute('SELECT owner_id FROM asset_connection WHERE asset_id = ?', (str(asset_id),)).fetchone()
            if found is None:
                raise WorkStoreNotFound('That asset is not linked to a connection.')
            if int(found[0]) != int(user_id):
                raise WorkStoreNotFound('That asset is not linked to a connection.')      # another person's link is not yours to see
            conn.execute('DELETE FROM asset_connection WHERE asset_id = ?', (str(asset_id),))
        self.store.run(write, write=True)
        return {'unlinked': str(asset_id)}

    def _link_row(self, user_id, asset_id):
        row = self.store.run(lambda c: c.execute(
            'SELECT asset_id, owner_id, connection_id, linked_at, checked_at, check_up, check_state, check_message FROM asset_connection WHERE asset_id = ? AND owner_id = ?',
            (str(asset_id), int(user_id))).fetchone())
        return None if row is None else dict(zip(('asset_id', 'owner_id', 'connection_id', 'linked_at', 'checked_at', 'check_up', 'check_state', 'check_message'), row))

    # -- state ------------------------------------------------------------------------------------------------------
    def _view(self, link, live, name='') -> dict[str, Any]:
        return {'asset_id': link['asset_id'], 'asset_name': name, 'linked': True, 'connection_id': link['connection_id'],
                'connection_name': (live or {}).get('name') or '', 'engine': (live or {}).get('engine') or '', 'state': (live or {}).get('state', 'unknown'),
                'environment': (live or {}).get('environmentTag') or '', 'starts_without_user': bool((live or {}).get('startsWithoutUser')),
                'last_check': {'at': link['checked_at'], 'up': bool(link['check_up']), 'state': link['check_state'], 'message': link['check_message']} if link['checked_at'] else None}

    def state(self, user_id, asset_id) -> dict[str, Any]:
        link = self._link_row(user_id, asset_id)
        if link is None:
            return {'asset_id': str(asset_id), 'linked': False, 'state': 'unlinked', 'connection_id': '', 'last_check': None}
        live = self._tools().status(user_id, link['connection_id'])
        name = self.store.run(lambda c: self._asset(c, asset_id)['name'])
        return self._view(link, live if live.get('state') != 'unknown' else {'state': 'unknown'}, name)

    def states(self, user_id, asset_ids=None) -> list[dict[str, Any]]:
        """The state of every linked asset of the person (or of those asked for), with one read of the connections."""
        wanted = [str(a) for a in asset_ids] if asset_ids else None
        rows = self.store.run(lambda c: c.execute(
            'SELECT l.asset_id, l.owner_id, l.connection_id, l.linked_at, l.checked_at, l.check_up, l.check_state, l.check_message, a.name '
            'FROM asset_connection l JOIN asset a ON a.id = l.asset_id WHERE l.owner_id = ? AND a.deleted_at IS NULL ORDER BY a.name', (int(user_id),)).fetchall())
        live = {c['connectionId']: c for c in self._tools().list(user_id)}
        out = []
        for r in rows:
            if wanted is not None and r[0] not in wanted:
                continue
            link = dict(zip(('asset_id', 'owner_id', 'connection_id', 'linked_at', 'checked_at', 'check_up', 'check_state', 'check_message'), r[:8]))
            out.append(self._view(link, live.get(r[2], {'state': 'unknown'}), r[8]))
        return out

    # -- checks -----------------------------------------------------------------------------------------------------
    def check(self, user_id, asset_id) -> dict[str, Any]:
        """A real attempt to bring the asset's connection up, with the answer kept. Not linked, or not yours, is refused."""
        link = self._link_row(user_id, asset_id)
        if link is None:
            raise WorkStoreNotFound('That asset is not linked to a connection.')
        answer = self._tools().start(user_id, link['connection_id'])
        up = bool(answer.get('up'))
        message = '' if up else str(answer.get('reason') or 'The connection is not up.')[:500]
        now = self._clock()
        self.store.run(lambda c: c.execute('UPDATE asset_connection SET checked_at = ?, check_up = ?, check_state = ?, check_message = ? WHERE asset_id = ?',
                                          (now, 1 if up else 0, str(answer.get('state') or '')[:30], message, str(asset_id))), write=True)
        return self.state(user_id, asset_id)

    def start_many(self, user_id, asset_ids) -> list[dict[str, Any]]:
        """Check several at once (up to 50). Each answer stands on its own: one that fails or is not linked says so and the rest go on."""
        ids = [str(a) for a in (asset_ids or [])]
        if not ids:
            raise WorkStoreError('Choose at least one asset.')
        if len(ids) > MAX_BATCH:
            raise WorkStoreError('Start at most %d at a time.' % MAX_BATCH)
        out = []
        for asset_id in dict.fromkeys(ids):
            try:
                out.append({**self.check(user_id, asset_id), 'error': ''})
            except WorkStoreError as error:
                out.append({'asset_id': asset_id, 'linked': False, 'state': 'unlinked', 'connection_id': '', 'last_check': None, 'error': str(error)})
            except Exception as error:  # noqa: BLE001 - one connection's failure never hides the others
                out.append({'asset_id': asset_id, 'linked': True, 'state': 'failed', 'connection_id': '', 'last_check': None, 'error': type(error).__name__})
        return out

    def connections(self, user_id) -> list[dict[str, Any]]:
        """The person's connections to choose from, with live state."""
        return self._tools().list(user_id)

    def dashboard_items(self, user_id) -> list[dict[str, Any]]:
        """Linked assets whose connection is not up, for an attention line: dropped, failed or needing verification (not a connection simply not opened)."""
        return [s for s in self.states(user_id) if s['state'] in ('dropped', 'failed', 'needs_verification')]
