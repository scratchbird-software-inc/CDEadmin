##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read-only change-capture discovery: whether one connected server keeps a change log a capture could read, and whether this account may.

Nothing is created: no replication slot, publication, trigger or consumer, and no change is read. Only a mechanism the server itself
provides is advertised.
"""

from __future__ import annotations

from .replication import QueryRefused, now, reader

NOT_AVAILABLE = {
    'sqlite': 'SQLite keeps no change log a client can read. Capture would need triggers, which is not built.',
    'duckdb': 'DuckDB keeps no change log a client can read.',
    'firebird': 'Firebird writes replication journals on the server; reading changes from a client is not built.'}
NOT_BUILT = 'Only discovery is built: nothing is provisioned, snapshotted, streamed or replayed.'


def _one(query, *statements):
    for statement in statements:
        try:
            rows = query(statement)
        except QueryRefused:
            continue
        return rows[0] if rows else {}
    return None


def _answer(engine, version, mechanisms, *, supported=True, privileged=None, missing=(), position=None, warnings=(), limitations=(),
            details=None):
    return {'engine': engine, 'supportState': 'unsupported' if not supported else 'partial' if warnings else 'supported_via_cdeadmin',
            'providerVersion': version, 'observedAt': now(), 'mechanisms': mechanisms, 'privileged': privileged, 'missing': list(missing),
            'position': position, 'warnings': list(warnings), 'limitations': [NOT_BUILT, *limitations], 'details': details or {}}


def postgresql(query):
    state = _one(query, "SELECT current_setting('server_version') AS version, current_setting('wal_level') AS wal_level, "
                        'pg_is_in_recovery() AS standby')
    if state is None:
        return _answer('postgresql', 'postgresql', [], warnings=['The server settings could not be read.'])
    version, warnings, mechanisms = str(state.get('version')), [], []
    if state.get('wal_level') == 'logical':
        mechanisms = ['logical replication']
    else:
        warnings.append('wal_level is "%s": logical decoding needs "logical", which takes a server restart.' % state.get('wal_level'))
    role = _one(query, 'SELECT rolreplication AS replication, rolsuper AS superuser FROM pg_roles WHERE rolname = current_user') or {}
    privileged = bool(role.get('replication') or role.get('superuser')) if role else None
    position = _one(query, 'SELECT pg_last_wal_replay_lsn()::text AS lsn' if state.get('standby') else 'SELECT pg_current_wal_lsn()::text AS lsn')
    slots = _one(query, "SELECT count(*) AS slots, count(*) FILTER (WHERE NOT active) AS idle FROM pg_replication_slots "
                        "WHERE slot_type = 'logical'") or {}
    if slots.get('idle'):
        warnings.append('%s logical replication slot(s) are not being read and are holding WAL on the server.' % slots['idle'])
    return _answer('postgresql', version, mechanisms, privileged=privileged,
                   missing=() if privileged is not False else ('REPLICATION',),
                   position={'kind': 'lsn', 'value': position['lsn']} if position and position.get('lsn') else None, warnings=warnings,
                   limitations=['A replication slot holds WAL on the server until its consumer reads it.'],
                   details={'walLevel': state.get('wal_level'), 'logicalSlots': slots.get('slots')})


def mysql(query, engine):
    state = _one(query, 'SELECT @@version AS version, @@log_bin AS log_bin, @@binlog_format AS binlog_format, '
                        '@@binlog_row_image AS row_image')
    if state is None:
        return _answer(engine, engine, [], warnings=['The server settings could not be read.'])
    version, warnings, mechanisms = str(state.get('version')), [], []
    if not state.get('log_bin'):
        warnings.append('The binary log is off, so there is nothing to capture from.')
    elif str(state.get('binlog_format')).upper() != 'ROW':
        warnings.append('binlog_format is %s: row-level capture needs ROW.' % state.get('binlog_format'))
    else:
        mechanisms = ['binary log']
        if str(state.get('row_image')).upper() != 'FULL':
            warnings.append('binlog_row_image is %s: changes will not carry every column.' % state.get('row_image'))
    try:
        grants = ' '.join(str(value) for row in query('SHOW GRANTS FOR CURRENT_USER()') for value in row.values()).upper()
    except QueryRefused:
        grants = ''
    needed = ('REPLICATION SLAVE', 'BINLOG MONITOR' if engine == 'mariadb' else 'REPLICATION CLIENT')
    accepted = {'BINLOG MONITOR': ('BINLOG MONITOR', 'REPLICATION CLIENT'), 'REPLICATION SLAVE': ('REPLICATION SLAVE', 'REPLICATION REPLICA')}
    everything = 'ALL PRIVILEGES ON *.*' in grants
    missing = [name for name in needed if not everything and not any(item in grants for item in accepted.get(name, (name,)))]
    log = None
    if state.get('log_bin'):
        log = _one(query, *(['SHOW BINLOG STATUS', 'SHOW MASTER STATUS'] if engine == 'mariadb'
                            else ['SHOW BINARY LOG STATUS', 'SHOW MASTER STATUS']))
    position = {'kind': 'binlog', 'value': '%s:%s' % (log['file'], log['position'])} if log and log.get('file') else None
    return _answer(engine, version, mechanisms, privileged=not missing if grants else None, missing=missing if grants else (),
                   position=position, warnings=warnings,
                   details={'binlogFormat': state.get('binlog_format'), 'rowImage': state.get('row_image')})


def discover(engine, query):
    return postgresql(query) if engine == 'postgresql' else mysql(query, engine)


def discover_side(provider, route, engine):
    if engine in NOT_AVAILABLE:
        return _answer(engine, engine, [], supported=False, limitations=[NOT_AVAILABLE[engine]])
    with reader(provider, route, engine) as query:
        return discover(engine, query)
