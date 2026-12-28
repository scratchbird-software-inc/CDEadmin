##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Reports from what the engine kept (HR-NAG-REP-01, 04, 06; docs/HEALTH_REPORTER.md 5.7).

Availability is worked out from **hard** state changes (a soft state is not an outage, as in Nagios): each object's time between two hard changes is in the state the
first one entered. Time before anything is known is **undetermined**, never counted as up. Time inside scheduled downtime is reported separately and left out of the
percentages' "bad" side, as Nagios does when asked to count downtime as its own state. The charts and dashboards of these reports belong to Analytics (HR-D12); this module
only produces the numbers and lists, and does not draw them.
"""

from __future__ import annotations

import re

HARD_KINDS = ('hard', 'recovery')
GOOD = ('UP', 'OK')
_TO = re.compile(r' to (\S+)\s*$')


def to_state(detail):
    """The state a hard-change event entered: ``'UP to DOWN'`` is DOWN."""
    found = _TO.search(detail or '')
    return found.group(1) if found else None


def from_state(detail):
    first = (detail or '').split(' to ')[0].strip()
    return None if not first or first.startswith('not yet') else first


def windows_for(check, downtimes, parents_of):
    """Downtime windows that apply to this object: its own, its host's, and an ancestor host's that includes children."""
    names = {check.key, 'host:%s' % check.host}
    out = []
    for item in downtimes:
        applies = item['key'] in names
        if not applies and item['children'] and item['key'].startswith('host:'):
            seen, todo = set(), [check.host]
            while todo and not applies:
                current = todo.pop()
                if current in seen:
                    continue
                seen.add(current)
                applies = 'host:%s' % current == item['key']
                todo.extend(parents_of.get(current, ()))
        if applies:
            out.append((item['start'], item['end']))
    return sorted(out)


def _minus(span, windows):
    """``(outside seconds, inside seconds)`` of a span ``(a, b)`` with respect to downtime windows."""
    a, b = span
    inside = 0.0
    last = a
    for start, end in windows:
        lo, hi = max(start, last), min(end, b)
        if hi > lo:
            inside += hi - lo
            last = hi
    return (b - a) - inside, inside


def availability(store, config, start, end, kind=None, downtimes=None):
    """One row per object: seconds in each state, scheduled downtime, undetermined time, and the percentages of the determined, non-downtime time."""
    downtimes = store.downtimes() if downtimes is None else downtimes
    parents_of = {c.host: c.parents for c in config.checks.values() if c.kind == 'host'}
    rows = []
    for key, check in sorted(config.checks.items()):
        if kind and check.kind != kind:
            continue
        events = store.events_between(start, end, HARD_KINDS, key)
        before = store.last_event_before(key, start, HARD_KINDS)
        timeline = []                       # (at, state)
        if before and to_state(before['detail']):
            timeline.append((start, to_state(before['detail'])))
        elif events and from_state(events[0]['detail']):
            timeline.append((start, from_state(events[0]['detail'])))
        for event in events:
            state = to_state(event['detail'])
            if state:
                timeline.append((event['at'], state))
        windows = windows_for(check, downtimes, parents_of)
        seconds, down = {}, 0.0
        undetermined = (timeline[0][0] - start) if timeline else (end - start)
        for index, (at, state) in enumerate(timeline):
            stop = timeline[index + 1][0] if index + 1 < len(timeline) else end
            outside, inside = _minus((at, stop), windows)
            seconds[state] = seconds.get(state, 0.0) + outside
            down += inside
        known = sum(seconds.values())
        good = sum(v for s, v in seconds.items() if s in GOOD)
        rows.append({'key': key, 'kind': check.kind, 'host': check.host, 'description': check.description or check.host, 'seconds': {s: round(v) for s, v in seconds.items()},
                     'downtime': round(down), 'undetermined': round(max(0.0, undetermined)), 'known': round(known),
                     'available': None if known <= 0 else round(100.0 * good / known, 3), 'period': round(end - start)})
    return rows


def alerts(store, start, end, key=None, limit=1000):
    """Hard state changes and flapping in the period, newest first."""
    out = []
    for event in reversed(store.events_between(start, end, HARD_KINDS + ('flapping-start', 'flapping-stop'), key, limit)):
        out.append({**event, 'state': to_state(event['detail']) if event['kind'] in HARD_KINDS else None})
    return out


def summary(items, top=25):
    """Alert counts by state and by object, from :func:`alerts`; problems only."""
    by_state, by_object = {}, {}
    for item in items:
        if item['kind'] == 'hard' and item['state'] and item['state'] not in GOOD:
            by_state[item['state']] = by_state.get(item['state'], 0) + 1
            by_object[item['key']] = by_object.get(item['key'], 0) + 1
    ranked = sorted(by_object.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    return {'by_state': by_state, 'top': [{'key': k, 'alerts': n} for k, n in ranked], 'total': sum(by_state.values())}
