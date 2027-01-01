##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the tray and desktop notifications say (docs/USER_DASHBOARD.md sections 6 and 8), decided in the host.

* The tray carries the worst open, unacknowledged severity as a colour and the unread count, in every mode.
* A desktop notification is raised for a warning or critical item only while the window is minimised or the dashboard is
  locked (otherwise the user is looking at it), never twice for the same item, never for a muted source, and not in quiet
  hours, except a critical item, which always notifies (a mute is a mute: it silences critical too).
* While locked, the wording follows the attention tile's locked view: ``full`` names the item, ``status`` says only that
  something needs attention, and ``hidden`` says nothing at all (no notification, a neutral tray) because a locked dashboard
  never shows a value its tile marks hidden, in the window, the tray tooltip or a notification.
* More than three new items in one go become one notification.

The Electron shell only shows what this returns (``runtime/src/js/attentionTray.js``).
"""

from __future__ import annotations

import threading
from datetime import datetime
from typing import Any, Iterable, Mapping

_RANK = {'info': 0, 'warning': 1, 'critical': 2}
NOTIFYING_MODES = ('minimised', 'locked')
BURST = 3
MAX_ANNOUNCED = 1000


def _t(text: str, *args) -> str:
    """The text in the user's language when a request is being served, else as written."""
    try:
        from flask_babel import gettext
        text = gettext(text)
    except Exception:  # noqa: BLE001 - no application context: use the source text
        pass
    return text % args if args else text


def is_open_item(item: Mapping[str, Any]) -> bool:
    return not item.get('cleared_at') and not item.get('acknowledged')


def _minutes(clock: str) -> int:
    hours, minutes = clock.split(':')
    return int(hours) * 60 + int(minutes)


def in_quiet_hours(quiet: Mapping[str, Any] | None, now: datetime) -> bool:
    """Quiet hours may wrap past midnight (22:00 to 07:00); equal times mean none."""
    if not quiet or not quiet.get('enabled'):
        return False
    start, end = _minutes(quiet['start']), _minutes(quiet['end'])
    if start == end:
        return False
    current = now.hour * 60 + now.minute
    return start <= current < end if start < end else current >= start or current < end


def tray_status(summary: Mapping[str, Any] | None, view: str = 'full') -> dict[str, Any]:
    """The tray: ``{worst, unread, tooltip}``. ``view`` is the attention tile's locked view when the dashboard is locked,
    otherwise ``full``; ``hidden`` is a neutral tray that says nothing."""
    if view == 'hidden':
        return {'worst': None, 'unread': 0, 'tooltip': _t('Studio')}
    summary = summary or {}
    opened = summary.get('open') or 0
    tooltip = _t('Studio')
    if opened > 0:
        tooltip = _t('Studio: something needs attention') if view == 'status' else _t('Studio: %s need attention', opened)
    return {'worst': summary.get('worst'), 'unread': summary.get('unread') or 0, 'tooltip': tooltip}


def notification_plan(items: Iterable[Mapping[str, Any]], announced: set, *, mode: str, view: str = 'status',
                      alerts: Mapping[str, Any] | None = None, now: datetime) -> tuple[list[dict[str, str]], set]:
    """The notifications to raise now and the ids already dealt with (a new set; ``announced`` is not changed)."""
    alerts = alerts or {}
    done = set(announced)
    fresh = [item for item in items if is_open_item(item) and item['id'] not in done
             and _RANK.get(item.get('severity'), 0) >= _RANK['warning']]
    if mode not in NOTIFYING_MODES:
        return [], done
    done.update(item['id'] for item in fresh)               # everything seen here is dealt with, sent or not
    quiet = in_quiet_hours(alerts.get('quiet_hours'), now)
    muted = set(alerts.get('muted_sources') or ())
    due = [item for item in fresh if item.get('source') not in muted and (item['severity'] == 'critical' or not quiet)]
    effective = view if mode == 'locked' else 'full'
    if effective == 'hidden' or not due:
        return [], done
    worst = max((item['severity'] for item in due), key=_RANK.get)
    if effective == 'status':
        body = _t('Something needs attention') if len(due) == 1 else _t('%s things need attention', len(due))
        return [{'severity': worst, 'title': _t('Studio'), 'body': body}], done
    if len(due) > BURST:
        return [{'severity': worst, 'title': _t('Studio'), 'body': _t('%s things need attention', len(due))}], done
    return [{'severity': item['severity'], 'title': _t('Studio'), 'body': item['message']} for item in due], done


class AnnouncedItems:
    """Which attention items each user's desktop has already been told about, in this process.

    The first look at a user's feed only records what is already there (what was open when Studio started is not news).
    Real locks, because the host runs on a free-threaded interpreter (EC-4)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._seen: dict[Any, set] = {}

    def plan(self, user_id, items: list, *, mode: str, view: str, alerts, now: datetime, notify: bool):
        with self._lock:
            known = self._seen.get(user_id)
            if known is None:
                self._seen[user_id] = {item['id'] for item in items}
                return []
            if not notify:
                return []
            notifications, known = notification_plan(items, known, mode=mode, view=view, alerts=alerts, now=now)
            if len(known) > MAX_ANNOUNCED:       # forget what has left the feed
                known = {item['id'] for item in items}
            self._seen[user_id] = known
            return notifications

    def forget(self, user_id=None):
        with self._lock:
            if user_id is None:
                self._seen.clear()
            else:
                self._seen.pop(user_id, None)
