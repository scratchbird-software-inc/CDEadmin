##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What each tile of the user dashboard shows (docs/USER_DASHBOARD.md section 4).

Every tile answers with the same shape, so the page can follow the tile contract
without knowing the tile:

``status``  ``ok``, or ``unavailable`` when its source cannot be read; an
            unavailable tile says why and is never shown as zero
``as_of``   when the data was read (every tile shows "as of")
``data``    what the tile shows (empty when unavailable)
``reason``  why it is unavailable

A tile reads only the stores and services that already exist; it never runs a
query against a user's database (section 4, ``source``).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from .layout import TILE_IDS  # noqa: E402  (the standard dashboard's tiles, in order)

#: Tiles whose source does not exist yet say so, with what they wait on; they are never shown as zero.
WAITING = {
    'running_now': 'No run source reports to the dashboard yet (Analytics refreshes, ETL, CDC and quality runs '
                   'each keep their own record).',
    'machines': 'Monitoring machines and processes belongs to the Health Reporter, which is not built yet.',
    'change_in_flight': 'No list of open schema comparison or diagram plans reports to the dashboard yet.',
}

#: The actions the Quick starts tile offers (docs/USER_DASHBOARD.md section 5).
QUICK_STARTS = (
    {'id': 'new_query', 'title': 'New query', 'detail': 'In any connection'},
    {'id': 'new_job', 'title': 'New job', 'detail': 'In Analytics'},
    {'id': 'connect', 'title': 'Connect', 'detail': 'To a database'},
    {'id': 'open_last_project', 'title': 'Open last project',
     'detail': 'Where you left off'},
)


def _stamp(moment):
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _tile(now, data=None, *, reason=None):
    if reason is not None:
        return {'status': 'unavailable', 'as_of': _stamp(now), 'data': {},
                'reason': reason}
    return {'status': 'ok', 'as_of': _stamp(now), 'data': data or {},
            'reason': None}


def _session(now, user):
    signed_in = user.get('signed_in_at')
    length = None
    if isinstance(signed_in, datetime):
        length = max(0, int((now - signed_in).total_seconds()))
    return _tile(now, {
        'name': user.get('name') or '',
        'signed_in_at': _stamp(signed_in) if isinstance(signed_in, datetime)
        else None,
        'session_seconds': length,
        'last_sign_in': _stamp(user['last_sign_in'])
        if isinstance(user.get('last_sign_in'), datetime) else None,
    })


def _connections(now, connection_state, user_id):
    try:
        summary = connection_state.summary(user_id)
        items = connection_state.attention_items(user_id)
    except Exception:  # noqa: BLE001 - the source is down: say so, never zero
        return _tile(now, reason='The connection state could not be read.')
    return _tile(now, {**summary, 'items': items})


def _attention(now, feed, user_id):
    if feed is None or user_id is None:
        return _tile(now, reason='The attention feed could not be read.')
    try:
        return _tile(now, {'items': feed.items(user_id, 20), 'summary': feed.summary(user_id)})
    except Exception:  # noqa: BLE001 - say so; never an empty list that looks like "all clear"
        return _tile(now, reason='The attention feed could not be read.')


def _database_health(now, health):
    if health is None:
        return _tile(now, reason='The monitoring collectors are not connected to this dashboard.')
    try:
        data = health()
    except Exception:  # noqa: BLE001 - say so; never an empty list that looks like "all well"
        return _tile(now, reason='The monitoring collectors could not be read.')
    if not data['monitored']:
        return _tile(now, reason='No monitoring collection is switched on. Switch it on from a connection\'s menu, under '
                                 'monitoring configuration.')
    return _tile(now, data)


def _work(now, work, key):
    """The Project Manager's tiles (incidents, on call): its own record, read as the user. A store that cannot be read is said so, never zero."""
    if work is None:
        return _tile(now, reason='The Project Manager is not connected to this dashboard.')
    try:
        data = work()[key]
    except Exception:  # noqa: BLE001
        return _tile(now, reason='The Project Manager\'s record could not be read.')
    if key == 'on_call' and data.get('person') is None and not data.get('next'):
        return _tile(now, reason='No on-call rota is set up. Add shifts in the Project Manager.')
    return _tile(now, data)


def build_summary(*, user: dict, user_id: int | None, connection_state,
                  now: datetime | None = None,
                  recent_work: Callable[[], Any] | None = None,
                  attention_feed=None,
                  health: Callable[[], Any] | None = None,
                  work: Callable[[], Any] | None = None) -> dict[str, Any]:
    """The tiles' data for one user.

    ``user`` has ``name`` and, if known, ``signed_in_at`` and ``last_sign_in``
    (aware datetimes). ``connection_state`` is the connection state service.
    ``recent_work`` returns the user's recent SQL, jobs, diagrams and projects;
    when it is not given or fails the My work tile says it is not available
    (nothing reads those stores yet, so it is never shown as an empty list).
    """
    now = now or datetime.now(timezone.utc)
    if recent_work is None:
        my_work = _tile(now, reason='Recent work is not connected to this '
                                    'dashboard yet.')
    else:
        try:
            my_work = _tile(now, {'recent': recent_work()})
        except Exception:  # noqa: BLE001
            my_work = _tile(now, reason='Recent work could not be read.')
    tiles = {
        'session': _session(now, user),
        'connections': _connections(now, connection_state, user_id),
        'attention': _attention(now, attention_feed, user_id),
        'database_health': _database_health(now, health),
        'incidents': _work(now, work, 'incidents'),
        'on_call': _work(now, work, 'on_call'),
        'quick_starts': _tile(now, {'actions': list(QUICK_STARTS)}),
        'my_work': my_work,
        # Decision 5: until an administrator registers a master the tile says so and how; it is not an error.
        'organisation': _tile(now, {
            'registered': False,
            'how': 'An administrator registers this Studio with a master. Nothing here needs one.'}),
    }
    for tile_id, reason in WAITING.items():
        tiles[tile_id] = _tile(now, reason=reason)
    return {'as_of': _stamp(now), 'tiles': {tile_id: tiles[tile_id] for tile_id in TILE_IDS}}
