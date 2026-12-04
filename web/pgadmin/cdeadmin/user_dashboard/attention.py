##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The attention feed (docs/USER_DASHBOARD.md section 6).

One feed per user receives items from every module. An item says which module raised it, how
severe it is, one plain line, what it is about, when, whether the user has seen it, whether they
have acknowledged it, and where to go. Rules:

* An item is **never removed by being seen**; acknowledging is a separate act and is recorded.
* A condition that ends is **cleared**, and the clear stays in the feed, so "Orders dropped" is
  followed by "Orders reconnected" rather than vanishing.
* One open item per ``key`` (for example ``connection:<id>``): raising it again updates it.
* The tray colour is the worst severity among open, unacknowledged items.

Items are kept in the shell's key-value store, per user, newest first, at most ``MAX_ITEMS``
(cleared and acknowledged items are dropped first).
"""

from __future__ import annotations

import re
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

SCOPE = 'attention_feed'
SEVERITIES = ('info', 'warning', 'critical')
MAX_ITEMS = 200
MAX_MESSAGE = 200

_RANK = {name: index for index, name in enumerate(SEVERITIES)}
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')
_NAME = re.compile(r'^[a-z][a-z0-9_.:-]{0,79}$')


class AttentionError(ValueError):
    """The item or request is not accepted; the message says why."""


def _stamp(moment=None):
    return (moment or datetime.now(timezone.utc)).astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _line(value, label, limit):
    if not isinstance(value, str) or not value.strip():
        raise AttentionError('%s is required.' % label)
    if _CONTROL.search(value):
        raise AttentionError('%s is one line of text.' % label)
    value = value.strip()
    if len(value) > limit:
        raise AttentionError('%s is at most %d characters.' % (label, limit))
    return value


class AttentionFeed:
    """The feed over a store with ``_get_json(scope, key, default)`` and ``_put_json(scope, key, value)``."""

    def __init__(self, store, clock=None):
        self._store = store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.RLock()

    # -- storage --------------------------------------------------------------------------
    def _items(self, user_id) -> list[dict[str, Any]]:
        value = self._store._get_json(SCOPE, str(user_id), [])
        return value if isinstance(value, list) else []

    def _save(self, user_id, items):
        if len(items) > MAX_ITEMS:
            # Drop what no longer needs the user first: cleared, then acknowledged, oldest first.
            def keep_rank(item):
                return (0 if item.get('cleared_at') else 1 if item.get('acknowledged') else 2, item['at'])
            surplus = len(items) - MAX_ITEMS
            doomed = {item['id'] for item in sorted(items, key=keep_rank)[:surplus]}
            items = [item for item in items if item['id'] not in doomed]
        self._store._put_json(SCOPE, str(user_id), items)

    # -- producers ------------------------------------------------------------------------
    def post(self, user_id, *, key, source, severity, message, subject=None, action=None) -> dict[str, Any]:
        """Raise an item, or update the open one with the same ``key``."""
        if not isinstance(key, str) or not _NAME.match(key):
            raise AttentionError('An item key is lower case letters, digits and : . _ -.')
        if not isinstance(source, str) or not _NAME.match(source):
            raise AttentionError('A source is a module name in lower case.')
        if severity not in SEVERITIES:
            raise AttentionError('Severity is info, warning or critical.')
        message = _line(message, 'The message', MAX_MESSAGE)
        now = _stamp(self._clock())
        with self._lock:
            items = self._items(user_id)
            for item in items:
                if item['key'] == key and not item.get('cleared_at'):
                    item.update(severity=severity, message=message, subject=subject, action=action,
                                updated_at=now)
                    self._save(user_id, items)
                    return dict(item)
            item = {
                'id': str(uuid.uuid4()), 'key': key, 'source': source, 'severity': severity,
                'message': message, 'subject': subject, 'action': action, 'at': now, 'updated_at': now,
                'seen': False, 'acknowledged': False, 'acknowledged_at': None, 'cleared_at': None,
                'clear_message': None,
            }
            items.insert(0, item)
            self._save(user_id, items)
            return dict(item)

    def clear(self, user_id, key, message=None):
        """The condition ended. The item stays, marked cleared, with the clearing line."""
        now = _stamp(self._clock())
        with self._lock:
            items = self._items(user_id)
            for item in items:
                if item['key'] == key and not item.get('cleared_at'):
                    item['cleared_at'] = now
                    item['clear_message'] = _line(message, 'The clearing message', MAX_MESSAGE) if message else None
                    self._save(user_id, items)
                    return dict(item)
        return None

    # -- the user's side --------------------------------------------------------------------
    def items(self, user_id, limit=50):
        return [dict(item) for item in self._items(user_id)[:max(1, min(int(limit), MAX_ITEMS))]]

    def mark_seen(self, user_id, ids=None):
        """Seeing an item changes nothing else. ``ids`` None means every item."""
        with self._lock:
            items = self._items(user_id)
            changed = 0
            for item in items:
                if (ids is None or item['id'] in ids) and not item['seen']:
                    item['seen'] = True
                    changed += 1
            if changed:
                self._save(user_id, items)
            return changed

    def acknowledge(self, user_id, item_id, by):
        now = _stamp(self._clock())
        with self._lock:
            items = self._items(user_id)
            for item in items:
                if item['id'] == item_id:
                    item.update(acknowledged=True, acknowledged_at=now, acknowledged_by=str(by), seen=True)
                    self._save(user_id, items)
                    return dict(item)
        raise AttentionError('That item is not in your feed.')

    def summary(self, user_id):
        """What the tray carries: the worst open unacknowledged severity and the unread count."""
        open_items = [item for item in self._items(user_id)
                      if not item.get('cleared_at') and not item.get('acknowledged')]
        worst = max((item['severity'] for item in open_items), key=_RANK.get, default=None)
        return {'open': len(open_items), 'unread': sum(1 for item in open_items if not item['seen']),
                'worst': worst}


def attention_listener(feed):
    """A connection state listener: a dropped or failed connection raises an item, and its recovery
    clears it (docs/USER_DASHBOARD.md section 6, first producer). Changes without a user are skipped."""
    def listen(change):
        attention = getattr(change, 'attention', None)
        if not attention or change.user_id is None:
            return
        item = attention['item']
        key = 'connection:%s' % change.connection_id
        try:
            if attention['action'] == 'clear':
                feed.clear(change.user_id, key, '%s is connected again' % change.name)
            else:
                feed.post(change.user_id, key=key, source='connections', severity=item['severity'],
                          message=item['message'],
                          subject={'kind': 'connection', 'id': change.connection_id, 'engine': change.engine},
                          action={'open': 'connection', 'id': change.connection_id})
        except AttentionError:
            pass
    return listen
