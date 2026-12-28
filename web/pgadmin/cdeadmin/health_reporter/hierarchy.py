##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The containment hierarchy and its roll-up (HR-ORG-01 to 04, 07; docs/HEALTH_REPORTER.md 5.9).

Places form a tree whose levels are named by the user (the name of a place's level is the name at its depth). Hosts are placed in places; a host's services belong to
the host's place. Containment is separate from Nagios host groups and parents (HR-ORG-04): nothing here changes what a group or a parent means. A parent shows the
worst state of everything below it with counts, and unknown and stale count as their own thing, never as fine (HR-ORG-02).
"""

from __future__ import annotations

from .status_views import ORDER

UNPLACED = '_unplaced'
GOOD = ('UP', 'OK')


def children_of(places):
    out = {}
    for place in places:
        out.setdefault(place['parent'], []).append(place)
    return out


def descendants(places, ident):
    """The ids of a place and everything below it."""
    kids, found, todo = children_of(places), set(), [ident]
    while todo:
        current = todo.pop()
        if current in found:
            continue
        found.add(current)
        todo.extend(p['id'] for p in kids.get(current, ()))
    return found


def refusal(places, ident, name, parent):
    """Why a place cannot be added, renamed or moved this way, or None."""
    if name is not None and not str(name).strip():
        return 'A place needs a name.'
    by_id = {p['id']: p for p in places}
    if parent is not None and parent not in by_id:
        return 'The place it should go under does not exist.'
    if ident is not None and parent is not None and parent in descendants(places, ident):
        return 'A place cannot be moved into itself or into something below it.'
    siblings = [p for p in places if p['parent'] == parent and p['id'] != ident]
    if name is not None and any(p['name'].casefold() == str(name).strip().casefold() for p in siblings):
        return 'There is already a place with that name here.'
    return None


def _blank():
    return {'objects': 0, 'problems': 0, 'unknown': 0, 'stale': 0, 'unhandled': 0, 'worst': None, 'states': {}}


def _add(total, row):
    total['objects'] += 1
    total['states'][row['state']] = total['states'].get(row['state'], 0) + 1
    if row['problem']:
        total['problems'] += 1
    if row['state'] in ('UNKNOWN', 'PENDING') or row.get('stale') or row.get('checks_off'):
        total['unknown'] += 1
    if row.get('stale'):
        total['stale'] += 1
    if row.get('unhandled'):
        total['unhandled'] += 1
    if total['worst'] is None or ORDER.get(row['state'], 9) < ORDER.get(total['worst'], 9):
        total['worst'] = row['state']


def tree(levels, places, placements, hosts, services):
    """The nested hierarchy with roll-ups. ``hosts`` and ``services`` are the Status rows. Hosts not placed are under a node of their own, listed last."""
    kids = children_of(places)
    by_host = {}
    for row in services:
        by_host.setdefault('host:%s' % row['host'], []).append(row)
    host_rows = {row['key']: row for row in hosts}
    in_place = {}
    for key, place in placements.items():
        if key in host_rows:
            in_place.setdefault(place, []).append(host_rows[key])

    def node(place, depth):
        own = _blank()
        members = []
        for row in sorted(in_place.get(place['id'], ()), key=lambda r: r['host']):
            _add(own, row)
            for service in by_host.get(row['key'], ()):
                _add(own, service)
            members.append({'key': row['key'], 'host': row['host'], 'state': row['state'], 'problem': row['problem'], 'unhandled': row.get('unhandled', False),
                            'services': len(by_host.get(row['key'], ())), 'service_problems': sum(1 for s in by_host.get(row['key'], ()) if s['problem'])})
        below = [node(child, depth + 1) for child in kids.get(place['id'], ())]
        total = _blank()
        for part in [own] + [b['rollup'] for b in below]:
            for field in ('objects', 'problems', 'unknown', 'stale', 'unhandled'):
                total[field] += part[field]
            for state, n in part['states'].items():
                total['states'][state] = total['states'].get(state, 0) + n
            if part['worst'] is not None and (total['worst'] is None or ORDER.get(part['worst'], 9) < ORDER.get(total['worst'], 9)):
                total['worst'] = part['worst']
        return {'id': place['id'], 'name': place['name'], 'depth': depth, 'level': levels[depth] if depth < len(levels) else 'Level %d' % (depth + 1),
                'hosts': members, 'children': below, 'rollup': total}
    top = [node(place, 0) for place in kids.get(None, ())]
    loose = _blank()
    unplaced = []
    placed_keys = set(placements)
    for row in sorted(hosts, key=lambda r: r['host']):
        if row['key'] not in placed_keys:
            _add(loose, row)
            for service in by_host.get(row['key'], ()):
                _add(loose, service)
            unplaced.append({'key': row['key'], 'host': row['host'], 'state': row['state'], 'problem': row['problem'], 'unhandled': row.get('unhandled', False),
                             'services': len(by_host.get(row['key'], ())), 'service_problems': sum(1 for s in by_host.get(row['key'], ()) if s['problem'])})
    return {'levels': levels, 'places': top, 'unplaced': {'hosts': unplaced, 'rollup': loose}}


def keys_under(places, placements, ident, config):
    """The check keys of the hosts placed at or below a place, and their services (HR-ORG-07: scope a report to a place)."""
    inside = descendants(places, ident)
    hosts = {key for key, place in placements.items() if place in inside}
    names = {key.split(':', 1)[1] for key in hosts}
    return {key for key, check in config.checks.items() if check.host in names}
