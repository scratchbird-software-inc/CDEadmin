##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the Status surface shows (docs/HEALTH_REPORTER.md 5.6, HR-NAG-VIEW-01 to 05, HR-D24), computed from the configuration and the saved states.

Nothing here runs a check or changes a state. Acknowledgement and downtime are not built (5.5), so no problem is ever *handled* yet; a problem is
"unhandled" under HR-D24 only because nothing can handle it, and the answer says so in ``handling_built``.
"""

from __future__ import annotations

import time

BAD_HOST, BAD_SERVICE = ('DOWN', 'UNREACHABLE'), ('WARNING', 'CRITICAL', 'UNKNOWN')
ORDER = {'DOWN': 0, 'CRITICAL': 0, 'UNREACHABLE': 1, 'UNKNOWN': 2, 'WARNING': 3, 'PENDING': 4, 'UP': 5, 'OK': 5}
HOST_STATES, SERVICE_STATES = ('UP', 'DOWN', 'UNREACHABLE'), ('OK', 'WARNING', 'CRITICAL', 'UNKNOWN')


def _row(check, state, now):
    name = state.state if state and state.state else 'PENDING'
    return {
        'key': check.key, 'kind': check.kind, 'host': check.host, 'description': check.description or check.host,
        'address': check.address, 'alias': check.alias, 'state': name, 'state_type': (state.state_type if state else 'HARD'),
        'attempt': state.attempt if state else 1, 'max_attempts': check.max_attempts, 'flapping': bool(state and state.flapping),
        'output': (state.output if state else '') or '', 'note': (state.note if state else '') or '',
        'last_check': state.last_check if state else None, 'last_change': state.last_change if state else None,
        'duration': None if not (state and state.last_change) else max(0, int(now - state.last_change)),
        'stale': bool(state and state.note == 'stale'), 'checks_off': bool(state and state.note == 'checks off'),
        'problem': name in (BAD_HOST if check.kind == 'host' else BAD_SERVICE), 'parents': list(check.parents),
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


def build(config, saved, resolved=None, now=None):
    """The whole Status answer: tactical totals, host and service rows, groups and outages."""
    now = time.time() if now is None else now
    rows = [_row(check, saved.get(key), now) for key, check in config.checks.items()]
    host_state = {row['host']: row['state'] for row in rows if row['kind'] == 'host'}
    for row in rows:
        row['unhandled'] = row['problem'] and (row['kind'] == 'host' or host_state.get(row['host']) in (None, 'UP'))
        row['host_state'] = host_state.get(row['host'])
    rows.sort(key=lambda r: (ORDER.get(r['state'], 9), r['host'], r['kind'] != 'host', r['description']))
    hosts = [r for r in rows if r['kind'] == 'host']
    services = [r for r in rows if r['kind'] == 'service']

    def count(items, names):
        return {name: sum(1 for r in items if r['state'] == name) for name in names}

    tactical = {
        'hosts': count(hosts, HOST_STATES + ('PENDING',)), 'services': count(services, SERVICE_STATES + ('PENDING',)),
        'unhandled_hosts': sum(1 for r in hosts if r['unhandled']), 'unhandled_services': sum(1 for r in services if r['unhandled']),
        'flapping': sum(1 for r in rows if r['flapping']), 'stale': sum(1 for r in rows if r['stale']), 'soft': sum(1 for r in rows if r['problem'] and r['state_type'] == 'SOFT'),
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
            'handling_built': False, 'findings': len(config.findings)}


def detail(config, saved, store, key, now=None):
    """One host or service: its row, how it is checked, and its recent results and events (HR-NAG-VIEW-02)."""
    check = config.checks.get(key)
    if check is None:
        return None
    now = time.time() if now is None else now
    row = _row(check, saved.get(key), now)
    command_line, defined = config.commands.get(check.command, ('', ''))
    return {
        'row': row,
        'check': {'command': check.command, 'interval_minutes': check.interval / 60.0, 'retry_minutes': check.retry / 60.0, 'max_attempts': check.max_attempts,
                  'period': check.period, 'active': check.active, 'flap_detection': check.flap_detection, 'defined_in': check.defined_in,
                  'command_defined_in': defined},
        'results': [{'at': r['happened_at'], 'state': r['state_name'], 'state_type': r['state_type'], 'output': r['output_text'], 'seconds': r['duration']}
                    for r in store.results(key, 50)],
        'events': [{'at': e['happened_at'], 'kind': e['event_kind'], 'detail': e['detail']} for e in store.events(key, 50)],
    }
