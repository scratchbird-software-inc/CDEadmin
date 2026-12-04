##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The dashboard as the page draws it: the answer to "what does this user see in this mode" (EC-3).

``build_view`` takes the tiles' data (``summary.build_summary``), the user's layout and the mode, and returns the ordered
list of tiles to draw, each already reduced to what its locked setting allows, with its refresh interval, the tray status and
the notifications to raise. The page keeps nothing of its own: no tile ordering, no locked rules, no staleness and no
notification decisions.
"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any, Iterable, Mapping

from . import alerts
from .tiles import CATALOG, DEFAULT_LOCKED, MODES, poll_seconds, tile_view


class LastGood:
    """The last answer each tile gave that was ``ok``, per user, so a source that stops answering shows its last value
    marked stale instead of zero (section 4)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._value: dict[tuple, Mapping[str, Any]] = {}

    def remember(self, user_id, tiles: Mapping[str, Mapping[str, Any]]):
        with self._lock:
            for tile_id, payload in tiles.items():
                if payload.get('status') == 'ok':
                    self._value[(user_id, tile_id)] = payload

    def get(self, user_id, tile_id):
        with self._lock:
            return self._value.get((user_id, tile_id))


def build_view(summary: Mapping[str, Any], *, mode: str, layout: Mapping[str, Any], user_id,
               last_good: LastGood, announced: alerts.AnnouncedItems, now: datetime, notify: bool = False,
               permissions: Iterable[str] = ()) -> dict[str, Any]:
    if mode not in MODES:
        raise ValueError('The mode is open, resting, locked or minimised.')
    payloads = summary['tiles']
    last_good.remember(user_id, payloads)
    by_id = {tile['id']: tile for tile in CATALOG}
    override = layout.get('locked') or {}
    hidden = set(layout.get('hidden') or ())
    tiles = []
    for tile_id in layout['order']:
        if tile_id in hidden or tile_id not in by_id:
            continue
        view = tile_view(by_id[tile_id], payloads.get(tile_id), mode=mode, permissions=permissions,
                         locked_override=override, last_good=last_good.get(user_id, tile_id))
        if view is not None:
            tiles.append(view)
    tray, notifications = None, []
    feed = payloads.get('attention')
    if feed and feed.get('status') == 'ok':
        attention_view = override.get('attention') or DEFAULT_LOCKED['attention'] if mode == 'locked' else 'full'
        data = feed.get('data') or {}
        tray = alerts.tray_status(data.get('summary'), attention_view)
        notifications = announced.plan(user_id, data.get('items') or [], mode=mode, view=attention_view,
                                       alerts=layout.get('alerts'), now=now, notify=notify)
    return {'as_of': summary.get('as_of'), 'mode': mode, 'poll_seconds': poll_seconds(mode), 'tiles': tiles,
            'tray': tray, 'notifications': notifications}
