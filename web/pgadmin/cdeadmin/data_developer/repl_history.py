##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Replication history, events and the failover plan (docs/DATA_DEVELOPER.md DD-REP, DD-D20, section 9.1).

An *observation* is one reading of one server (``replication.discover``) reduced to what is worth keeping over time: its role and position, each link's state, the lag measured and the
conflicts the engine reports. Comparing an observation with the one before it gives *events*. Studio observes when a person asks; nothing watches in the background yet, so a gap in the
history is a gap in observing, not proof that nothing happened.

The **failover plan** is a plan only: it lists checks and steps, with the statements and where each runs, and Studio runs none of them. It does not know the other servers of the topology
beyond what this server reports, and it says so.
"""

from __future__ import annotations

from typing import Any, Mapping

DEFAULT_LAG_SECONDS = 60.0


class PlanRefused(ValueError):
    """The plan cannot be made; the message says why."""


def summarise(found: Mapping[str, Any]) -> dict[str, Any]:
    this = next((p for p in found.get('participants', []) if p.get('id') == 'this'), {})
    return {'engine': found.get('engine'), 'role': this.get('nativeRole'), 'state': this.get('nativeState'), 'position': (this.get('position') or {}).get('rawValue'),
            'links': [{'id': l['id'], 'name': l['name'], 'state': l.get('nativeState'), 'health': (l.get('health') or {}).get('overall', 'unknown'), 'errors': len(l.get('errors') or [])} for l in found.get('links', [])],
            'lag': [{'link': s['linkId'], 'unit': s['unit'], 'value': s['value']} for s in found.get('lagSamples', [])],
            'idle_slots': sum(1 for s in found.get('slots', []) if not s.get('active')), 'conflicts': sum(int(c.get('count') or 0) for c in found.get('conflicts', [])),
            'warnings': len(found.get('warnings', []))}


def events_between(prev: Mapping[str, Any] | None, cur: Mapping[str, Any], lag_seconds: float = DEFAULT_LAG_SECONDS) -> list[dict[str, str]]:
    """``[{kind, level, detail}]`` for what changed since ``prev``. The first observation has no events: there is nothing before it to differ from."""
    if prev is None:
        return []
    out: list[dict[str, str]] = []
    add = lambda kind, level, detail: out.append({'kind': kind, 'level': level, 'detail': detail})  # noqa: E731
    if prev.get('role') != cur.get('role'):
        add('role_changed', 'critical', 'The role changed from %s to %s.' % (prev.get('role'), cur.get('role')))
    before, after = {l['id']: l for l in prev.get('links', [])}, {l['id']: l for l in cur.get('links', [])}
    for k in sorted(after.keys() - before.keys()):
        add('link_added', 'info', 'A link appeared: %s.' % after[k]['name'])
    for k in sorted(before.keys() - after.keys()):
        add('link_removed', 'warning', 'A link is no longer reported: %s.' % before[k]['name'])
    for k in sorted(before.keys() & after.keys()):
        a, b = before[k]['health'], after[k]['health']
        if a != b:
            add('link_down' if b == 'unhealthy' else 'link_up' if b == 'healthy' else 'link_unknown', 'critical' if b == 'unhealthy' else 'info',
                '%s: %s (was %s).' % (after[k]['name'], after[k]['state'], before[k]['state']))
        elif after[k]['errors'] > before[k]['errors']:
            add('link_errors', 'warning', '%s reports new errors.' % after[k]['name'])
    lag_before = {s['link']: s['value'] for s in prev.get('lag', []) if s['unit'] == 'seconds'}
    for s in cur.get('lag', []):
        if s['unit'] != 'seconds':
            continue
        was = lag_before.get(s['link'])
        if s['value'] > lag_seconds and (was is None or was <= lag_seconds):
            add('lag_high', 'warning', 'Lag on %s is %.0f seconds, above %.0f.' % (s['link'], s['value'], lag_seconds))
        elif s['value'] <= lag_seconds and was is not None and was > lag_seconds:
            add('lag_recovered', 'info', 'Lag on %s is back to %.0f seconds.' % (s['link'], s['value']))
    if cur.get('idle_slots', 0) > prev.get('idle_slots', 0):
        add('slot_idle', 'warning', '%d replication slot(s) are not being read and hold changes on the server.' % cur['idle_slots'])
    if cur.get('conflicts', 0) > prev.get('conflicts', 0):
        add('conflicts_increased', 'warning', 'The engine reports %d more conflict(s) or applier error(s).' % (cur['conflicts'] - prev.get('conflicts', 0)))
    return out


def plan_failover(found: Mapping[str, Any], lag_seconds: float = DEFAULT_LAG_SECONDS) -> dict[str, Any]:
    """The plan to promote the server ``found`` describes (a replica) to take writes. A plan only."""
    engine = found.get('engine')
    this = next((p for p in found.get('participants', []) if p.get('id') == 'this'), {})
    if engine not in ('postgresql', 'mysql', 'mariadb'):
        raise PlanRefused('A failover plan is made for PostgreSQL, MySQL and MariaDB. %s' % ('Firebird promotes a replica through its own replica mode and replication.conf, which a client cannot read; it is not planned here.' if engine == 'firebird' else 'This engine has no replication to fail over.'))
    if this.get('nativeRole') not in ('standby', 'replica', 'replica (read only)'):
        raise PlanRefused('This server is not a replica (it reports "%s"). A failover promotes a replica; choose the replica to promote.' % this.get('nativeRole'))
    incoming = [l for l in found.get('links', []) if l.get('targetParticipantId') == 'this']
    lag = [s for s in found.get('lagSamples', []) if s['unit'] == 'seconds']
    risks: list[str] = []
    checks: list[dict[str, Any]] = []
    if not incoming:
        risks.append('This replica reports no link to a source, so it cannot be compared with the old primary.')
    for l in incoming:
        ok = (l.get('health') or {}).get('overall') == 'healthy'
        checks.append({'check': 'Link %s is running' % l['name'], 'state': 'passes' if ok else 'fails' if (l.get('health') or {}).get('overall') == 'unhealthy' else 'unknown', 'detail': str(l.get('nativeState'))})
        if not ok:
            risks.append('The link to the source is not running (%s): changes the old primary holds may never reach this replica.' % l.get('nativeState'))
    if lag:
        worst = max(s['value'] for s in lag)
        checks.append({'check': 'Lag is within %.0f seconds' % lag_seconds, 'state': 'passes' if worst <= lag_seconds else 'fails', 'detail': '%.0f seconds' % worst})
        if worst > 0:
            risks.append('The replica is about %.0f seconds behind. Changes of that time on the old primary are lost if you promote before it catches up.' % worst)
    else:
        checks.append({'check': 'Lag is known', 'state': 'unknown', 'detail': 'This server reports no lag figure.'})
        risks.append('The lag is not known, so how much would be lost cannot be said.')
    if found.get('conflicts'):
        risks.append('The engine reports conflicts or applier errors on this replica; it may not hold everything it received.')
    risks.append('Replication is asynchronous unless set up otherwise: only the old primary knows what it committed last. Make sure it can no longer take writes before promoting, or two servers will accept writes (split brain).')
    pos = (this.get('position') or {}).get('rawValue')
    steps: list[dict[str, Any]] = [{'n': 1, 'where': 'the old primary', 'what': 'Stop it taking writes: stop the service, close its client port or make it read only. Note its last position if you can still read it.', 'sql': None}]
    if engine == 'postgresql':
        steps += [
            {'n': 2, 'where': 'this replica', 'what': 'Wait until it has replayed everything it received%s.' % (' (now at %s)' % pos if pos else ''), 'sql': 'SELECT pg_last_wal_receive_lsn() = pg_last_wal_replay_lsn() AS caught_up;'},
            {'n': 3, 'where': 'this replica', 'what': 'Promote it. It leaves recovery and accepts writes.', 'sql': 'SELECT pg_promote(wait => true);'},
            {'n': 4, 'where': 'this replica', 'what': 'Confirm it is no longer a standby.', 'sql': 'SELECT pg_is_in_recovery();'},
            {'n': 5, 'where': 'the other replicas', 'what': 'Point each at this server (primary_conninfo, or the managed replication setting) and restart or reload it. A replica ahead of this one has to be rebuilt.', 'sql': None},
            {'n': 6, 'where': 'the old primary', 'what': 'Do not bring it back as a primary. Rebuild it as a replica of this server (pg_rewind or a new base backup).', 'sql': None}]
    else:
        stop, reset, change = ('STOP REPLICA;', 'RESET REPLICA ALL;', 'CHANGE REPLICATION SOURCE TO SOURCE_HOST = ?, SOURCE_USER = ?, SOURCE_AUTO_POSITION = 1;') if engine == 'mysql' else (
            'STOP SLAVE;', 'RESET SLAVE ALL;', 'CHANGE MASTER TO MASTER_HOST = ?, MASTER_USER = ?, MASTER_USE_GTID = slave_pos;')
        steps += [
            {'n': 2, 'where': 'this replica', 'what': 'Let it apply everything it received: wait until the applier reports no lag and no error.', 'sql': 'SHOW REPLICA STATUS;' if engine == 'mysql' else 'SHOW ALL SLAVES STATUS;'},
            {'n': 3, 'where': 'this replica', 'what': 'Stop replicating and forget the old source.', 'sql': stop + '\n' + reset},
            {'n': 4, 'where': 'this replica', 'what': 'Allow writes.', 'sql': 'SET GLOBAL super_read_only = OFF;\nSET GLOBAL read_only = OFF;' if engine == 'mysql' else 'SET GLOBAL read_only = OFF;'},
            {'n': 5, 'where': 'the other replicas', 'what': 'Point each at this server (fill in the host and user), then start it again.', 'sql': change + '\n' + ('START REPLICA;' if engine == 'mysql' else 'START SLAVE;')},
            {'n': 6, 'where': 'the old primary', 'what': 'Do not bring it back as a primary. Rebuild it as a replica of this server; it may hold changes this server never received.', 'sql': None}]
    return {'engine': engine, 'candidate': {'role': this.get('nativeRole'), 'position': pos}, 'checks': checks, 'risks': risks, 'steps': steps, 'executed': False,
            'note': 'This is a plan. Studio runs none of it and never fails over by itself. It knows only what this server reports, not the other servers of the topology.'}
