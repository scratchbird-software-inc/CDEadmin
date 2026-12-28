##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What Data Developer tells the attention feed (docs/DATA_DEVELOPER.md, status line and attention feed; docs/USER_DASHBOARD.md section 6).

The conditions are *derived from the state of the thing*, so the same call after any change raises what is true and clears what no longer is: a schedule that paused for a reason a person
must act on, a schedule whose runs keep failing, a capture flow that stopped, a delivery with an unknown outcome, a log whose slot holds a lot of WAL. One open item per condition; a
condition that ends is cleared and the clearing stays in the feed. Nothing here is a channel of its own: the feed is the user's, and the tray and the dashboard read it.

A fault writing the feed never stops the work that was being done.
"""

from __future__ import annotations

import logging
from typing import Any

SOURCE = 'data_developer'
LOG = logging.getLogger(__name__)

# the pause reasons that need a person, with how serious each is; a pause the owner asked for (and a revoke) is not an alert
PAUSES = {
    'outcome_unknown': ('critical', 'its last run has an unknown outcome. Look at what it wrote, then resume it.'),
    'repeated_failures': ('critical', 'its runs failed several times in a row.'),
    'delegation_expired': ('warning', 'the authority to run unattended has expired. Authorise it again.'),
    'definition_changed': ('warning', 'it was saved again after it was scheduled. Authorise the new version.'),
    'subject_missing': ('warning', 'what it ran no longer exists.'),
}
NOUNS = {'pipeline': 'pipeline', 'capture': 'capture flow', 'replication': 'replication observation'}


def _feed(app):
    if app is None:
        return None
    from pgadmin.cdeadmin.user_dashboard.routes import _feed as feed
    return feed(app)


def _one_line(text: str) -> str:
    return ' '.join(str(text).split())[:200]


def _post(feed, owner, key, severity, message, subject, action):
    feed.post(owner, key=key, source=SOURCE, severity=severity, message=_one_line(message), subject=subject, action=action)


def sync_schedule(app, owner: int, row: Any, removed: bool = False) -> None:
    """Raise or clear the items of one schedule row (``status``, ``pause_reason``, ``last_state``, ``consecutive_failures``, ``kind``, ``name``, ``id``)."""
    try:
        feed = _feed(app)
        if feed is None:
            return
        noun = NOUNS.get(row.kind, row.kind)
        subject = {'kind': 'dd.schedule', 'id': row.id}
        action = {'open': 'data_developer', 'panel': row.kind, 'id': row.subject_id}
        name = row.name or noun
        paused = f'dd.sched:{row.id}:paused'
        failing = f'dd.sched:{row.id}:failing'
        if removed:
            feed.clear(owner, paused, _one_line(f'The schedule of {noun} {name} was removed'))
            feed.clear(owner, failing, _one_line(f'The schedule of {noun} {name} was removed'))
            return
        if row.status == 'paused' and row.pause_reason in PAUSES:
            severity, why = PAUSES[row.pause_reason]
            _post(feed, owner, paused, severity, f'The schedule of {noun} {name} is paused: {why}', subject, action)
        else:
            feed.clear(owner, paused, _one_line(f'The schedule of {noun} {name} is no longer paused for a fault'))
        if row.status == 'active' and row.last_state not in (None, 'done') and row.consecutive_failures > 0:
            _post(feed, owner, failing, 'warning', f'The last scheduled run of {noun} {name} failed ({row.consecutive_failures} in a row).', subject, action)
        else:
            feed.clear(owner, failing, _one_line(f'The scheduled runs of {noun} {name} are working again'))
    except Exception:  # noqa: BLE001 - a feed that cannot be written must not stop the work
        LOG.debug('The attention feed could not be written for a schedule', exc_info=True)


def sync_flow(app, owner: int, flow: Any, result: Any = None, removed: bool = False, flow_id: str | None = None) -> None:
    """Raise or clear the items of one capture flow from its state and, when a pass just ran, its result."""
    try:
        feed = _feed(app)
        if feed is None:
            return
        fid = (flow or {}).get('id') or flow_id
        stopped, unknown, behind = f'dd.flow:{fid}:stopped', f'dd.flow:{fid}:unknown', f'dd.flow:{fid}:behind'
        if removed or flow is None:
            for key in (stopped, unknown, behind):
                feed.clear(owner, key, 'The capture flow was removed')
            return
        name = flow['definition']['name']
        subject = {'kind': 'dd.flow', 'id': fid}
        action = {'open': 'data_developer', 'panel': 'capture', 'id': fid}
        log = flow['definition'].get('method') == 'log'
        if flow['state'] == 'stopped':
            _post(feed, owner, stopped, 'critical' if log else 'warning', f'Capture flow {name} stopped, so changes are not being captured: {flow.get("note") or "see the flow"}', subject, action)
        else:
            feed.clear(owner, stopped, _one_line(f'Capture flow {name} is running again'))
        if flow['state'] == 'unknown':
            _post(feed, owner, unknown, 'warning', f'Delivery of capture flow {name} has an unknown outcome. Look at the sink and settle it.', subject, action)
        else:
            feed.clear(owner, unknown, _one_line(f'The delivery of capture flow {name} is settled'))
        if isinstance(result, dict) and result.get('state') == 'captured':
            if result.get('warning'):
                _post(feed, owner, behind, 'warning', f'Capture flow {name}: {result["warning"]}', subject, action)
            else:
                feed.clear(owner, behind, _one_line(f'Capture flow {name} has caught up with its log'))
    except Exception:  # noqa: BLE001
        LOG.debug('The attention feed could not be written for a capture flow', exc_info=True)
