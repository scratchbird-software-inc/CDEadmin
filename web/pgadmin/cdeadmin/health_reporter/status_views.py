##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the Status surface shows (docs/HEALTH_REPORTER.md 5.6, HR-NAG-VIEW-01 to 05, HR-D24), computed from the configuration and the saved states.

Nothing here runs a check or changes a state. A problem is *handled* when it is acknowledged or in scheduled downtime (HR-NAG-CTL-01, CTL-02); it is
"unhandled" under HR-D24 when it is in a problem state, not handled and, for a service, its host is UP.
"""

from __future__ import annotations

import time

BAD_HOST, BAD_SERVICE = ('DOWN', 'UNREACHABLE'), ('WARNING', 'CRITICAL', 'UNKNOWN')
ORDER = {'DOWN': 0, 'CRITICAL': 0, 'UNREACHABLE': 1, 'UNKNOWN': 2, 'WARNING': 3, 'PENDING': 4, 'UP': 5, 'OK': 5}
HOST_STATES, SERVICE_STATES = ('UP', 'DOWN', 'UNREACHABLE'), ('OK', 'WARNING', 'CRITICAL', 'UNKNOWN')


def _row(check, state, now, switches=None):
    name = state.state if state and state.state else 'PENDING'
    return {
        'key': check.key, 'kind': check.kind, 'host': check.host, 'description': check.description or check.host,
        'address': check.address, 'alias': check.alias, 'state': name, 'state_type': (state.state_type if state else 'HARD'),
        'attempt': state.attempt if state else 1, 'max_attempts': check.max_attempts, 'flapping': bool(state and state.flapping),
        'output': (state.output if state else '') or '', 'note': (state.note if state else '') or '',
        'last_check': state.last_check if state else None, 'last_change': state.last_change if state else None,
        'duration': None if not (state and state.last_change) else max(0, int(now - state.last_change)),
        'stale': bool(state and state.note == 'stale'), 'checks_off': bool(state and state.note == 'checks off'),
        'problem': name in (BAD_HOST if check.kind == 'host' else BAD_SERVICE), 'parents': list(check.parents), 'switches': dict((switches or {}).get(check.key, {})),
    }


def groups_of(resolved):
    """``{'host': {group: [hosts]}, 'service': {group: [(host, description)]}}`` from group members and from each object's own group list."""
    hosts, services = {}, {}
    if resolved is None:
        return {'host': hosts, 'service': services}

    def names(text):
        return [part.strip() for part in str(text or '').split(',') if part.strip()]

    for obj in resolved.of_type('hostgroup'):
        hosts.setdefault(obj.name, set()).update(names(obj.attrs.get('members')))
    for obj in resolved.of_type('host'):
        for group in names(obj.attrs.get('hostgroups')):
            hosts.setdefault(group, set()).add(obj.name)
    for obj in resolved.of_type('service'):
        for group in names(obj.attrs.get('servicegroups')):
            services.setdefault(group, set()).add((obj.attrs.get('host_name') or '', obj.attrs.get('service_description') or ''))
    return {'host': {k: sorted(v) for k, v in hosts.items()}, 'service': {k: sorted(v) for k, v in services.items()}}


def outages(rows):
    """Hosts that are DOWN and have an UNREACHABLE child, with the children they hide (HR-NAG-VIEW-05)."""
    hosts = {row['host']: row for row in rows if row['kind'] == 'host'}
    found = []
    for name, row in hosts.items():
        if row['state'] != 'DOWN':
            continue
        hidden = sorted(child for child, other in hosts.items() if name in other['parents'] and other['state'] == 'UNREACHABLE')
        if hidden:
            found.append({'host': name, 'hidden': hidden})
    return sorted(found, key=lambda item: -len(item['hidden']))


def acknowledged(ack, state, state_name):
    """Is an acknowledgement still in force? A plain one ends when the state changes, a sticky one when the object is well again (CTL-02)."""
    if not ack:
        return False
    if ack['sticky']:
        return state_name not in ('UP', 'OK', 'PENDING')
    return state_name == ack['state']


def in_downtime(rows_by_key, downtimes, key, host, parents_of):
    """Downtime in force (``downtimes`` is already limited to now) on the object, on its host, or on an ancestor host that includes its children."""
    names = {key, 'host:%s' % host}
    for item in downtimes:
        if item['key'] in names:
            return True
        if item['children'] and item['key'].startswith('host:'):
            seen, todo = set(), [host]
            while todo:
                current = todo.pop()
                if current in seen:
                    continue
                seen.add(current)
                if 'host:%s' % current == item['key']:
                    return True
                todo.extend(parents_of.get(current, ()))
    return False


def build(config, saved, resolved=None, now=None, control=None):
    """The whole Status answer: tactical totals, host and service rows, groups and outages."""
    now = time.time() if now is None else now
    control = control or {}
    rows = [_row(check, saved.get(key), now, (control or {}).get('switches')) for key, check in config.checks.items()]
    host_state = {row['host']: row['state'] for row in rows if row['kind'] == 'host'}
    parents_of = {row['host']: row['parents'] for row in rows if row['kind'] == 'host'}
    counts, due = control.get('comment_counts', {}), control.get('downtimes', [])
    for row in rows:
        row['acknowledged'] = acknowledged(control.get('acks', {}).get(row['key']), row['state'], row['state'])
        row['in_downtime'] = in_downtime(None, due, row['key'], row['host'], parents_of)
        row['comments'] = counts.get(row['key'], 0)
        row['handled'] = row['acknowledged'] or row['in_downtime']
        row['unhandled'] = row['problem'] and not row['handled'] and (row['kind'] == 'host' or host_state.get(row['host']) in (None, 'UP'))
        row['host_state'] = host_state.get(row['host'])
    rows.sort(key=lambda r: (ORDER.get(r['state'], 9), r['host'], r['kind'] != 'host', r['description']))
    hosts = [r for r in rows if r['kind'] == 'host']
    services = [r for r in rows if r['kind'] == 'service']

    def count(items, names):
        return {name: sum(1 for r in items if r['state'] == name) for name in names}

    tactical = {
        'hosts': count(hosts, HOST_STATES + ('PENDING',)), 'services': count(services, SERVICE_STATES + ('PENDING',)),
        'unhandled_hosts': sum(1 for r in hosts if r['unhandled']), 'unhandled_services': sum(1 for r in services if r['unhandled']),
        'handled': sum(1 for r in rows if r['problem'] and r['handled']), 'flapping': sum(1 for r in rows if r['flapping']), 'stale': sum(1 for r in rows if r['stale']), 'soft': sum(1 for r in rows if r['problem'] and r['state_type'] == 'SOFT'),
    }
    grouped = groups_of(resolved)
    by_key = {r['key']: r for r in rows}

    def worst(states):
        return min(states, key=lambda s: ORDER.get(s, 9)) if states else 'PENDING'

    group_rows = [{'kind': 'host', 'name': name, 'members': len(members),
                   'hosts': count([by_key['host:%s' % m] for m in members if 'host:%s' % m in by_key], HOST_STATES + ('PENDING',)),
                   'worst': worst([by_key['host:%s' % m]['state'] for m in members if 'host:%s' % m in by_key]),
                   'services_worst': worst([r['state'] for r in services if r['host'] in members])}
                  for name, members in sorted(grouped['host'].items())]
    group_rows += [{'kind': 'service', 'name': name, 'members': len(members),
                    'worst': worst([by_key['service:%s/%s' % m]['state'] for m in members if 'service:%s/%s' % m in by_key])}
                   for name, members in sorted(grouped['service'].items())]
    return {'tactical': tactical, 'hosts': hosts, 'services': services, 'groups': group_rows, 'outages': outages(rows), 'checked_at': now,
            'handling_built': True, 'findings': len(config.findings)}


def detail(config, saved, store, key, now=None, control=None):
    """One host or service: its row, how it is checked, and its recent results and events (HR-NAG-VIEW-02)."""
    check = config.checks.get(key)
    if check is None:
        return None
    now = time.time() if now is None else now
    row = _row(check, saved.get(key), now, (control or {}).get('switches'))
    control = control or {}
    row['acknowledged'] = acknowledged(control.get('acks', {}).get(key), row['state'], row['state'])
    command_line, defined = config.commands.get(check.command, ('', ''))
    return {
        'row': row,
        'check': {'command': check.command, 'interval_minutes': check.interval / 60.0, 'retry_minutes': check.retry / 60.0, 'max_attempts': check.max_attempts,
                  'period': check.period, 'active': check.active, 'flap_detection': check.flap_detection, 'defined_in': check.defined_in,
                  'command_defined_in': defined},
        'results': [{'at': r['happened_at'], 'state': r['state_name'], 'state_type': r['state_type'], 'output': r['output_text'], 'seconds': r['duration']}
                    for r in store.results(key, 50)],
        'acknowledgement': control.get('acks', {}).get(key) if row['acknowledged'] else None,
        'comments': store.comments(key, 50),
        'downtimes': [d for d in control.get('all_downtimes', []) if d['key'] == key or d['key'] == 'host:%s' % check.host],
        'events': [{'at': e['happened_at'], 'kind': e['event_kind'], 'detail': e['detail']} for e in store.events(key, 50)],
    }


RECENT = 300.0          # seconds of results counted for the check rate
RUNNING_WITHIN = 120.0  # an engine that took in a result this recently is called running
QUEUE_LIMIT = 300


def engine_info(config, saved, store, now, switches=None):
    """What the engine is doing (HR-NAG-VIEW-06): is it running, how much it checks, and what is due next.

    The queue is the **expected** next check, worked out from each object's last check and its interval (the engine's own queue is in its memory and is not kept).
    A check with no result yet is due now; one that is overdue by more than its interval is flagged, which also shows an engine that is not running.
    """
    switches = switches or {}
    count, latest = store.results_since(now - RECENT)
    off_all = switches.get('*', {}).get('active_checks') is False
    queue, checked, never, off = [], 0, 0, 0
    for key, check in config.checks.items():
        state = saved.get(key)
        is_off = off_all or switches.get(key, {}).get('active_checks') is False or (switches.get(key, {}).get('active_checks') is None and not check.active)
        if is_off:
            off += 1
            continue
        if state is None or state.last_check is None:
            never += 1
            due = None
        else:
            checked += 1
            soft = state.state_type == 'SOFT' and state.state not in ('OK', 'UP', None)
            due = state.last_check + (check.retry if soft else check.interval)
        queue.append({'key': key, 'kind': check.kind, 'command': check.command, 'interval': check.interval, 'last_check': state.last_check if state else None,
                      'due': due, 'overdue': due is None or due < now - max(check.interval, 60.0), 'soft': bool(state and state.state_type == 'SOFT' and state.state not in ('OK', 'UP', None))})
    queue.sort(key=lambda item: (item['due'] is not None, item['due'] or 0, item['key']))
    running = latest is not None and now - latest <= RUNNING_WITHIN
    return {'running': running, 'latest_result': latest, 'results_recent': count, 'recent_seconds': int(RECENT),
            'rate_per_minute': round(count * 60.0 / RECENT, 1), 'checks': len(config.checks), 'checked': checked, 'never_checked': never, 'checks_off': off,
            'overdue': sum(1 for item in queue if item['overdue']), 'queue': queue[:QUEUE_LIMIT], 'queue_total': len(queue),
            'queue_note': 'The queue is the expected next check from each last check and interval; the engine keeps its own queue in memory.'}
