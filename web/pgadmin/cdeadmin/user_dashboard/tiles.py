##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The tile contract and what each tile shows in each mode (docs/USER_DASHBOARD.md sections 3, 4 and 5).

Everything that *decides* lives here, in the host (docs/ENGINEERING_CONSTRAINTS.md EC-3): which tiles exist and in what
order, what each shows while locked or minimised, how often each refreshes, and whether a tile is absent, loading, ok,
stale or unavailable. The page only draws the answer.

A tile declares its ``scope``, ``source``, what it shows while ``locked`` (``full``, ``status`` or ``hidden``), its
refresh ``cost`` and the ``permission`` needed to see it. A tile that does not follow the contract is refused when it is
registered, not when it is drawn.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable, Mapping

MODES = ('open', 'resting', 'locked', 'minimised')
SCOPES = ('local', 'master')
LOCKED_VIEWS = ('full', 'status', 'hidden')
#: Refresh cost: a tile names its open interval; the others are slower (resting and locked) and slowest (minimised).
#: The factors are placeholders until the owner confirms the defaults (docs/SPEC_GAP_REGISTER.md, UD decision 3).
REFRESH_FACTOR = {'open': 1, 'resting': 3, 'locked': 3, 'minimised': 12}
_REQUIRED = ('id', 'scope', 'source', 'locked', 'cost')


class TileError(ValueError):
    """A tile that does not follow the contract."""


def validate_tile(tile: Mapping[str, Any]) -> Mapping[str, Any]:
    for key in _REQUIRED:
        if tile.get(key) is None:
            raise TileError('A tile needs "%s"' % key)
    if not isinstance(tile['id'], str) or not tile['id']:
        raise TileError('A tile needs an id')
    if tile['scope'] not in SCOPES:
        raise TileError('Tile %s: scope is local or master' % tile['id'])
    if tile['locked'] not in LOCKED_VIEWS:
        raise TileError('Tile %s: locked is full, status or hidden' % tile['id'])
    seconds = tile['cost'].get('open_seconds') if isinstance(tile['cost'], Mapping) else None
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not seconds > 0:
        raise TileError('Tile %s: cost needs an open refresh interval' % tile['id'])
    return tile


# -- what a locked "status" view keeps ------------------------------------------------------------------------------
def connections_health(data) -> str:
    """The connections tile's colour word, from the counts and the attention items alone, so it works in the locked view:
    a critical item is ``failed``; a dropped or failed connection, or one needing verification, is ``warning``; nothing
    defined is ``unknown``; all else is ``ok``."""
    defined = data.get('defined') if isinstance(data, Mapping) else None
    if not isinstance(defined, (int, float)) or isinstance(defined, bool):
        return 'unknown'
    if any(item.get('severity') == 'critical' for item in data.get('items') or []):
        return 'failed'
    if (data.get('dropped') or 0) > 0 or (data.get('failed') or 0) > 0 or (data.get('needs_verification') or 0) > 0:
        return 'warning'
    return 'unknown' if defined == 0 else 'ok'


def connections_status_view(data):
    """Counts and a colour: no connection names and no errors (section 3, Locked)."""
    if not data:
        return data
    counts = {key: value for key, value in data.items() if key not in ('items', 'by_engine')}
    return {**counts, 'items': [], 'hidden': True, 'health': connections_health(data)}


def attention_status_view(data):
    """How many items are open and the worst severity, never a message or a name."""
    summary = (data or {}).get('summary') or {}
    return {'items': [], 'hidden': True,
            'summary': {'open': summary.get('open') or 0, 'unread': summary.get('unread') or 0,
                        'worst': summary.get('worst')}}


def database_health_status_view(data):
    """How many collections are in each state, never a connection or database name."""
    if not data:
        return data
    return {'monitored': data.get('monitored'), 'counts': data.get('counts'), 'rows': [], 'hidden': True}


def incidents_status_view(data):
    """How many incidents are open and the worst severity, never a title."""
    if not data:
        return data
    order = ('critical', 'high', 'medium', 'low')
    worst = next((s for s in order if any(i['severity'] == s for i in data.get('items', []))), None)
    follow = data.get('follow_ups') or {}
    return {'open': data.get('open'), 'worst': worst, 'items': [], 'hidden': True, 'follow_ups': {'overdue': follow.get('overdue', 0), 'due_soon': follow.get('due_soon', 0), 'items': []}}


def on_call_status_view(data):
    """Whether someone is on call, never who."""
    if not data:
        return data
    return {'covered': data.get('person') is not None, 'person': None, 'hidden': True}


_STATUS_VIEWS: dict[str, Callable[[Any], Any]] = {
    'incidents': incidents_status_view, 'on_call': on_call_status_view,
    'connections': connections_status_view, 'attention': attention_status_view,
    'database_health': database_health_status_view,
}


def _tile(tile_id, locked, seconds, source, *, scope='local', attention=False, action=None, permission=None):
    return validate_tile({
        'id': tile_id, 'scope': scope, 'source': source, 'locked': locked, 'permission': permission,
        'cost': {'open_seconds': seconds}, 'attention': attention, 'action': action,
    })


#: The standard dashboard, in its default order (section 5), with each tile's default locked view.
CATALOG: tuple[Mapping[str, Any], ...] = (
    _tile('session', 'hidden', 60, 'session service'),
    _tile('connections', 'status', 10, 'connection state service', attention=True, action='open_data_explorer'),
    _tile('attention', 'status', 10, 'attention feed', attention=True, action='open_attention_item'),
    _tile('running_now', 'status', 60, 'run state of Analytics, ETL, CDC and quality runs (to follow)'),
    _tile('database_health', 'status', 60, 'monitoring collectors'),
    _tile('machines', 'status', 60, 'Health Reporter (not built)'),
    _tile('my_work', 'hidden', 60, 'Activity journal (connections), favourites; SQL history, project store and job '
                                   'library to follow', action='open_recent'),
    _tile('on_call', 'status', 60, 'Project Manager on-call rota', action='open_project_manager'),
    _tile('incidents', 'status', 60, 'Project Manager incident record', attention=True, action='open_project_manager'),
    # A tile's permission is the existing view permission of the module it reads (docs/USER_DASHBOARD.md decision 10). Only this one
    # names a permission the product enforces today (Schema Comparison, ``tools_schema_diff``). The tiles of Analytics runs, the
    # monitoring collectors, Health Reporter and Project Manager name none: those modules have no view permission in code yet
    # (docs/PERMISSION_REGISTER.md lists the proposed keys), and a tile that read a module the user may not open would be
    # hidden by its permission as soon as one is named here.
    _tile('change_in_flight', 'hidden', 60, 'open comparison and diagram plans (to follow)', permission='tools_schema_diff'),
    _tile('quick_starts', 'hidden', 600, 'shell commands', action='quick_start'),
    _tile('organisation', 'status', 300, 'master (none registered)', scope='master'),
)
TILES_BY_ID = {tile['id']: tile for tile in CATALOG}
TILE_IDS = tuple(tile['id'] for tile in CATALOG)
DEFAULT_LOCKED = {tile['id']: tile['locked'] for tile in CATALOG}


def refresh_seconds(tile: Mapping[str, Any], mode: str):
    """How often this tile refreshes in this mode, or ``None`` for a mode that is not one."""
    if mode not in REFRESH_FACTOR:
        return None
    return tile['cost']['open_seconds'] * REFRESH_FACTOR[mode]


def poll_seconds(mode: str):
    """The fastest interval any tile asks for in this mode: how often the page asks again."""
    intervals = [refresh_seconds(tile, mode) for tile in CATALOG]
    intervals = [value for value in intervals if value]
    return min(intervals) if intervals else 60


def tile_view(tile: Mapping[str, Any], payload: Mapping[str, Any] | None, *, mode: str = 'open',
              permissions: Iterable[str] = (), locked_override: Mapping[str, str] | None = None,
              last_good: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """What one tile shows now, or ``None`` when it is absent (not permitted, or hidden while locked): never a blank card.

    ``state`` is ``loading`` (nothing read yet), ``ok``, ``stale`` (the source cannot be read: the last value is kept and
    marked stale, never shown as zero) or ``unavailable`` (it cannot be read and there is no earlier value)."""
    if mode not in MODES:
        raise TileError('Unknown mode %s' % mode)
    if tile.get('permission') and tile['permission'] not in set(permissions):
        return None
    # Minimised shows status only (decision 9), by the same per-tile setting as locked.
    rule = (locked_override or {}).get(tile['id']) or tile['locked'] if mode in ('locked', 'minimised') else 'full'
    if rule == 'hidden':
        return None
    if not payload:
        view: dict[str, Any] = {'state': 'loading'}
    elif payload.get('status') == 'unavailable':
        if last_good and last_good.get('data') is not None:
            view = {'state': 'stale', 'data': last_good['data'], 'as_of': last_good.get('as_of'),
                    'reason': payload.get('reason')}
        else:
            view = {'state': 'unavailable', 'reason': payload.get('reason'), 'as_of': payload.get('as_of')}
    else:
        view = {'state': 'ok', 'data': payload.get('data'), 'as_of': payload.get('as_of')}
    if rule == 'status' and 'data' in view:
        reduce = _STATUS_VIEWS.get(tile['id'])
        view['data'] = reduce(view['data']) if reduce else {}
    elif tile['id'] == 'connections' and view.get('data') is not None:
        view['data'] = {**view['data'], 'health': connections_health(view['data'])}      # the colour word is the host's
    view.update(id=tile['id'], locked=rule == 'status', refresh_seconds=refresh_seconds(tile, mode))
    return view
