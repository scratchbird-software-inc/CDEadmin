##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The user's own dashboard layout (docs/USER_DASHBOARD.md sections 5 and 10, items 8, 11, 12).

A layout holds only what the user may change: the order of the tiles, which are hidden, the
per-tile "what shows while locked" setting, and the alert settings (quiet hours, muted sources).
It holds no data and no credentials. It is kept per user in the shell's own key-value store, so a
reset is deleting the entry. No tile can be resized (decision 11).
"""

from __future__ import annotations

import re
from typing import Any

LOCKED_VIEWS = ('full', 'status', 'hidden')
SCOPE = 'dashboard_layout'

#: The standard dashboard, in its default order, with each tile's default locked view (section 5).
STANDARD_TILES = (
    ('session', 'hidden'),
    ('connections', 'status'),
    ('attention', 'status'),
    ('running_now', 'status'),
    ('database_health', 'status'),
    ('machines', 'status'),
    ('my_work', 'hidden'),
    ('on_call', 'hidden'),
    ('incidents', 'hidden'),
    ('change_in_flight', 'hidden'),
    ('quick_starts', 'hidden'),
    ('organisation', 'status'),
)
TILE_IDS = tuple(tile for tile, _ in STANDARD_TILES)
DEFAULT_LOCKED = dict(STANDARD_TILES)

_CLOCK = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')
_SOURCE = re.compile(r'^[a-z][a-z0-9_]{0,59}$')


class LayoutError(ValueError):
    """The layout is not accepted; the message says why."""


def default_layout() -> dict[str, Any]:
    return {
        'order': list(TILE_IDS),
        'hidden': [],
        'locked': {},
        'alerts': {'quiet_hours': {'enabled': False, 'start': '22:00', 'end': '07:00'}, 'muted_sources': []},
    }


def _ids(value, label):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise LayoutError('%s is a list of tile ids.' % label)
    unknown = [item for item in value if item not in TILE_IDS]
    if unknown:
        raise LayoutError('%s names a tile that does not exist: %s.' % (label, unknown[0]))
    if len(set(value)) != len(value):
        raise LayoutError('%s names a tile twice.' % label)
    return value


def validate_layout(raw) -> dict[str, Any]:
    """The layout, complete and checked. A tile missing from ``order`` is appended in its default place."""
    if not isinstance(raw, dict):
        raise LayoutError('A layout is an object.')
    base = default_layout()
    order = _ids(raw.get('order', base['order']), 'order')
    order = order + [tile for tile in TILE_IDS if tile not in order]
    hidden = _ids(raw.get('hidden', []), 'hidden')
    locked = raw.get('locked', {})
    if not isinstance(locked, dict):
        raise LayoutError('locked maps a tile id to full, status or hidden.')
    for tile, view in locked.items():
        if tile not in TILE_IDS:
            raise LayoutError('locked names a tile that does not exist: %s.' % tile)
        if view not in LOCKED_VIEWS:
            raise LayoutError('The locked view of %s is full, status or hidden.' % tile)
    alerts = raw.get('alerts', base['alerts'])
    if not isinstance(alerts, dict):
        raise LayoutError('alerts is an object.')
    quiet = alerts.get('quiet_hours', base['alerts']['quiet_hours'])
    if (not isinstance(quiet, dict) or not isinstance(quiet.get('enabled'), bool)
            or not _CLOCK.match(str(quiet.get('start', ''))) or not _CLOCK.match(str(quiet.get('end', '')))):
        raise LayoutError('Quiet hours need on or off and start and end times as HH:MM.')
    muted = alerts.get('muted_sources', [])
    if (not isinstance(muted, list) or len(muted) > 50
            or any(not isinstance(item, str) or not _SOURCE.match(item) for item in muted)):
        raise LayoutError('muted_sources is a list of source names.')
    return {
        'order': order, 'hidden': hidden, 'locked': dict(locked),
        'alerts': {'quiet_hours': {'enabled': quiet['enabled'], 'start': quiet['start'], 'end': quiet['end']},
                   'muted_sources': sorted(set(muted))},
    }


def get_layout(store, user_key: str) -> dict[str, Any]:
    """The stored layout, or the default when none is stored or the stored one no longer validates."""
    stored = store._get_json(SCOPE, str(user_key), None)
    if stored is None:
        return default_layout()
    try:
        return validate_layout(stored)
    except LayoutError:
        return default_layout()


def put_layout(store, user_key: str, raw) -> dict[str, Any]:
    layout = validate_layout(raw)
    store._put_json(SCOPE, str(user_key), layout)
    return layout


def reset_layout(store, user_key: str) -> dict[str, Any]:
    store._put_json(SCOPE, str(user_key), None)
    return default_layout()
