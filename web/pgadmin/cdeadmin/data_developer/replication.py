##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read-only replication discovery: what one connected server itself says about its replication.

Nothing here changes a server, and nothing is guessed: a state the server does not report is "unknown", a lag it does not report is left
out, and a reading the account may not make becomes a warning. Peers are those the connected server names; they are not connected to.
Failover, pausing a link and every other command are not built.

:func:`discover` takes ``query(sql) -> list of dicts`` (column names lower-cased) so that the engine's own connection is the caller's concern.
"""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone

SUPPORTED = ('postgresql', 'mysql', 'mariadb', 'firebird')
NOT_VIABLE = {'sqlite': 'SQLite has no replication of its own.', 'duckdb': 'DuckDB has no replication of its own.'}


class QueryRefused(RuntimeError):
    """The server refused one reading (usually a missing privilege). The text is safe to show."""


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def health(state):
    """``healthy`` and ``unhealthy`` only where the server's own state says so. Quorum is not reported by these readings and is left out."""
    if state is None:
        return {'overall': 'unknown', 'dimensions': {}, 'policyAllowsUnknownCritical': False}
    value = 'healthy' if state else 'unhealthy'
    return {'overall': value, 'dimensions': {name: value for name in ('connectivity', 'linkState', 'errors', 'provider')},
            'policyAllowsUnknownCritical': True}


class Found:
    def __init__(self, engine, label):
        self.engine, self.label = engine, label
        self.participants, self.links, self.lag, self.warnings, self.mechanisms = [], [], [], [], []
        self.conflicts = []
        self.limitations = ['Read-only: failover, pausing and other replication commands are not built.',
                            'Only what this server reports is shown; the other servers it names are not connected to.']
        self.version = engine
        self.observed = now()

    def position(self, kind, value):
        if value in (None, ''):
            return None
        return {'provider': self.engine, 'positionType': kind, 'rawValue': str(value), 'comparableWithinScope': True,
                'observedAt': self.observed, 'nativeDetails': {}}

    def server(self, key, name, role, native_role, state, running, position=None, details=None):
        self.participants.append({'id': key, 'name': name, 'normalizedRole': role, 'nativeRole': native_role, 'nativeState': state,
                                  'health': health(running), 'position': position, 'nativeDetails': details or {}})
        return key

    def link(self, key, source, target, mechanism, state, running, *, position=None, checkpoint=None, errors=(), details=None):
        self.links.append({'id': key, 'name': '%s → %s' % (source, target), 'sourceParticipantId': source, 'targetParticipantId': target,
                           'mechanism': mechanism, 'nativeState': state, 'health': health(running), 'position': position,
                           'checkpoint': checkpoint or {}, 'errors': [str(e)[:1000] for e in errors if e], 'nativeDetails': details or {}})
        if mechanism not in self.mechanisms:
            self.mechanisms.append(mechanism)

    def measure(self, link, unit, value, method):
        if value is None:
            return
        self.lag.append({'id': 'lag:%s:%s' % (link, unit), 'linkId': link, 'observedAt': self.observed, 'unit': unit, 'value': float(value),
                         'source': 'provider_calculated', 'calculation': {'method': method}, 'nativeDetails': {}})


def attempt(found, query, statements, what):
    """The first of ``statements`` the server accepts; None, with a warning, when it accepts none."""
    for statement in statements:
        try:
            return query(statement)
        except QueryRefused:
            continue
    found.warnings.append('%s could not be read with this account on this server version.' % what)
    return None


def one(found, query, statements, what):
    rows = attempt(found, query, statements, what)
    return rows[0] if rows else {}


# -- PostgreSQL ----------------------------------------------------------------------------------------------------------------------

def postgresql(found, query):
    state = one(found, query, ["SELECT current_setting('server_version') AS version, pg_is_in_recovery() AS standby, "
                               "current_setting('wal_level') AS wal_level"], 'The server state')
    found.version = str(state.get('version') or 'postgresql')
    standby = state.get('standby')
    positions = one(found, query, ['SELECT pg_last_wal_replay_lsn()::text AS lsn' if standby else 'SELECT pg_current_wal_lsn()::text AS lsn'],
                    'The WAL position')
    here = found.server('this', found.label, 'read_only_replica' if standby else 'writer_capable', 'standby' if standby else 'primary',
                        'accepting connections', True, found.position('LSN', positions.get('lsn')), {'walLevel': state.get('wal_level')})
    if standby:
        upstream = one(found, query, ['SELECT status, sender_host, sender_port, slot_name, '
                                      'EXTRACT(EPOCH FROM (now() - pg_last_xact_replay_timestamp())) AS seconds '
                                      'FROM pg_stat_wal_receiver'], 'The WAL receiver')
        if upstream:
            host = '%s:%s' % (upstream.get('sender_host') or 'unnamed', upstream.get('sender_port') or '')
            source = found.server('upstream', host, 'unknown', 'upstream sender', 'named by this standby', None)
            status = upstream.get('status')
            found.link('receive', source, here, 'physical streaming', str(status or 'state not visible'),
                       None if status is None else status == 'streaming', checkpoint={'slot': upstream.get('slot_name')})
            found.measure('receive', 'seconds', upstream.get('seconds'), 'now() - pg_last_xact_replay_timestamp()')
        else:
            found.warnings.append('This standby reports no running WAL receiver.')
    senders = attempt(found, query, ['SELECT pid, application_name, host(client_addr) AS address, state, sync_state, '
                                     'replay_lsn::text AS replay_lsn, pg_wal_lsn_diff(%s, replay_lsn) AS behind FROM pg_stat_replication '
                                     'ORDER BY application_name, pid'
                                     % ('pg_last_wal_replay_lsn()' if standby else 'pg_current_wal_lsn()')], 'Connected standbys')
    for index, row in enumerate(senders or []):
        name = row.get('application_name') or row.get('address') or 'receiver %d' % (index + 1)
        key = found.server('standby-%d' % (index + 1), '%s (%s)' % (name, row.get('address') or 'local'), 'unknown', 'WAL receiver',
                           str(row.get('state') or 'state not visible'), None, found.position('LSN', row.get('replay_lsn')))
        running = None if row.get('state') is None else row['state'] == 'streaming'
        found.link('send-%d' % (index + 1), here, key, 'streaming', str(row.get('state') or 'state not visible'), running,
                   details={'syncState': row.get('sync_state')})
        found.measure('send-%d' % (index + 1), 'bytes', row.get('behind'), 'pg_wal_lsn_diff')
        if row.get('state') is None:
            found.warnings.append('Standby details are hidden from this account (pg_monitor is needed).')
    slots = attempt(found, query, ['SELECT slot_name, slot_type, active, restart_lsn::text AS restart_lsn, '
                                   'pg_wal_lsn_diff(%s, restart_lsn) AS retained FROM pg_replication_slots ORDER BY slot_name'
                                   % ('pg_last_wal_replay_lsn()' if standby else 'pg_current_wal_lsn()')], 'Replication slots')
    for row in slots or []:
        if not row.get('active'):
            found.warnings.append('Replication slot "%s" is not in use and holds %s bytes of WAL.'
                                  % (row.get('slot_name'), int(row.get('retained') or 0)))
    conflicts = attempt(found, query, ['SELECT datname, confl_tablespace, confl_lock, confl_snapshot, confl_bufferpin, confl_deadlock FROM pg_stat_database_conflicts '
                                       'WHERE datname = current_database()'], 'Standby query conflicts') if standby else None
    for row in conflicts or []:
        for kind, count in row.items():
            if kind.startswith('confl_') and count:
                found.conflicts.append({'source': 'standby query cancelled', 'kind': kind[6:], 'count': int(count), 'detail': 'Queries on this standby were cancelled because they conflicted with replayed changes.'})
    applied = attempt(found, query, ['SELECT subname, apply_error_count, sync_error_count FROM pg_stat_subscription_stats'], 'Subscription errors')
    for row in applied or []:
        for kind in ('apply_error_count', 'sync_error_count'):
            if row.get(kind):
                found.conflicts.append({'source': 'subscription "%s"' % row.get('subname'), 'kind': kind[:-12], 'count': int(row[kind]), 'detail': 'The subscription reported errors applying changes.'})
    found.slots = [{k: (float(v) if k == 'retained' and v is not None else v) for k, v in row.items()} for row in slots or []]


# -- MySQL and MariaDB ---------------------------------------------------------------------------------------------------------------

def _first(row, *names):
    for name in names:
        if row.get(name) not in (None, ''):
            return row[name]
    return None


def mysql(found, query):
    state = one(found, query, ['SELECT @@version AS version, @@read_only AS read_only, @@log_bin AS log_bin, @@server_id AS server_id'],
                'The server state')
    found.version = str(state.get('version') or found.engine)
    maria = found.engine == 'mariadb'
    status = attempt(found, query, ['SHOW ALL SLAVES STATUS', 'SHOW SLAVE STATUS'] if maria else ['SHOW REPLICA STATUS'], 'Replica status')
    replicas = attempt(found, query, ['SHOW REPLICA HOSTS', 'SHOW SLAVE HOSTS'] if maria else ['SHOW REPLICAS'], 'Registered replicas')
    log = one(found, query, ['SHOW BINLOG STATUS', 'SHOW MASTER STATUS'] if maria else ['SHOW BINARY LOG STATUS', 'SHOW MASTER STATUS'],
              'The binary log position') if state.get('log_bin') else {}
    if not state.get('log_bin'):
        found.warnings.append('The binary log is off, so this server cannot be a replication source.')
    gtid = one(found, query, ['SELECT @@gtid_current_pos AS gtid'], 'The GTID position').get('gtid') if maria else log.get('executed_gtid_set')
    position = found.position('GTID', gtid) or found.position('binary log', '%s:%s' % (log['file'], log['position']) if log.get('file') else None)
    read_only = bool(state.get('read_only'))
    here = found.server('this', found.label, 'read_only_replica' if read_only else 'writer_capable',
                        ('replica' if status else 'server') + (' (read only)' if read_only else ''), 'accepting connections', True, position,
                        {'serverId': state.get('server_id'), 'binaryLog': bool(state.get('log_bin'))})
    for index, row in enumerate(status or []):
        host = '%s:%s' % (_first(row, 'source_host', 'master_host') or 'unnamed', _first(row, 'source_port', 'master_port') or '')
        source = found.server('source-%d' % (index + 1), host, 'writer_capable', 'source', 'named by this replica', None)
        io, sql = _first(row, 'replica_io_running', 'slave_io_running'), _first(row, 'replica_sql_running', 'slave_sql_running')
        key = 'receive-%d' % (index + 1)
        found.link(key, source, here, 'binary log replication', 'I/O %s, SQL %s' % (io or 'unknown', sql or 'unknown'),
                   None if io is None or sql is None else (str(io), str(sql)) == ('Yes', 'Yes'),
                   errors=(_first(row, 'last_io_error'), _first(row, 'last_sql_error', 'last_error')),
                   details={'channel': _first(row, 'channel_name', 'connection_name')})
        found.measure(key, 'seconds', _first(row, 'seconds_behind_source', 'seconds_behind_master'), 'Seconds_Behind_Source')
    if not maria:
        workers = attempt(found, query, ["SELECT channel_name, last_error_number AS number, last_error_message AS message FROM performance_schema.replication_applier_status_by_worker "
                                         'WHERE last_error_number <> 0'], 'Applier errors')
        for row in workers or []:
            found.conflicts.append({'source': 'applier %s' % (row.get('channel_name') or 'default'), 'kind': 'error %s' % row.get('number'), 'count': 1, 'detail': str(row.get('message') or '')[:400]})
    for index, row in enumerate(replicas or []):
        host = '%s:%s' % (_first(row, 'host') or 'server %s' % row.get('server_id'), _first(row, 'port') or '')
        key = found.server('replica-%d' % (index + 1), host, 'read_only_replica', 'registered replica', 'registered with this server', None,
                           details={'serverId': row.get('server_id')})
        found.link('send-%d' % (index + 1), here, key, 'binary log replication', 'registered', None)


# -- Firebird ------------------------------------------------------------------------------------------------------------------------

def firebird(found, query):
    row = one(found, query, ["SELECT RDB$GET_CONTEXT('SYSTEM', 'ENGINE_VERSION') AS version, MON$REPLICA_MODE AS replica_mode "
                             'FROM MON$DATABASE'], 'The database state')
    found.version = str(row.get('version') or 'firebird')
    mode = int(row.get('replica_mode') or 0)
    publication = one(found, query, ['SELECT RDB$ACTIVE_FLAG AS active, RDB$AUTO_ENABLE AS auto_enable FROM RDB$PUBLICATIONS '
                                     "WHERE TRIM(RDB$PUBLICATION_NAME) = 'RDB$DEFAULT'"], 'The publication')
    tables = one(found, query, ['SELECT COUNT(*) AS published FROM RDB$PUBLICATION_TABLES'], 'Published tables')
    publishing = bool(publication.get('active'))
    role = 'replica' if mode else 'publisher' if publishing else 'standalone'
    found.server('this', found.label, 'read_only_replica' if mode == 1 else 'unknown' if mode else 'writer_capable', role,
                 {0: 'not a replica', 1: 'read-only replica', 2: 'read-write replica'}.get(mode, str(mode)), True,
                 details={'publicationActive': publishing, 'publishedTables': tables.get('published'), 'autoEnable': bool(publication.get('auto_enable'))})
    found.mechanisms.append('logical replication (journal segments or synchronous)')
    found.limitations.append('Firebird does not tell a client which other databases it replicates with: that is in replication.conf on the '
                             'server, so no links or lag are shown.')


DISCOVER = {'postgresql': postgresql, 'mysql': mysql, 'mariadb': mysql, 'firebird': firebird}


def discover(engine, label, query):
    found = Found(engine, str(label)[:200])
    found.slots = []
    DISCOVER[engine](found, query)
    state = 'partial' if found.warnings else 'supported_via_cdeadmin'
    return {'engine': engine, 'supportState': state, 'providerVersion': found.version, 'observedAt': found.observed,
            'warnings': list(dict.fromkeys(found.warnings)), 'limitations': found.limitations, 'mechanisms': found.mechanisms,
            'participants': found.participants, 'links': found.links, 'lagSamples': found.lag, 'slots': found.slots, 'conflicts': found.conflicts}


def _rows(cursor):
    names = [str(column[0]).strip().lower() for column in cursor.description or []]

    def plain(value):
        if isinstance(value, (bytes, bytearray)):
            return value.decode('utf-8', 'replace')
        return value.strip() if isinstance(value, str) else value
    return [dict(zip(names, (plain(value) for value in row))) for row in cursor.fetchall()] if names else []


@contextmanager
def reader(provider, route, engine):
    """``query(sql)`` over the engine's own connection; one refused statement does not end the others."""
    if engine == 'postgresql':
        from ..workspace.native_data_import import connection
        with connection(provider, route, engine) as native:
            def query(sql):
                try:
                    native.execute('SAVEPOINT replication_read')
                    found = _rows(native.execute(sql))
                    native.execute('RELEASE SAVEPOINT replication_read')
                    return found
                except Exception as error:  # noqa: BLE001
                    native.execute('ROLLBACK TO SAVEPOINT replication_read')
                    raise QueryRefused('refused') from error
            yield query
        return
    native = provider.client._connect({'route': dict(route)})
    try:
        def query(sql):
            cursor = native.cursor()
            try:
                cursor.execute(sql)
                return _rows(cursor)
            except Exception as error:  # noqa: BLE001
                raise QueryRefused('refused') from error
            finally:
                cursor.close()
        yield query
    finally:
        provider.client._forget_and_close(native)


def discover_side(provider, route, engine, label):
    """:func:`discover` for one connected database, or the reason the engine has no replication to show."""
    if engine in NOT_VIABLE:
        return {'engine': engine, 'supportState': 'unsupported', 'providerVersion': engine, 'observedAt': now(), 'warnings': [],
                'limitations': [NOT_VIABLE[engine]], 'mechanisms': [], 'participants': [], 'links': [], 'lagSamples': [], 'slots': []}
    with reader(provider, route, engine) as query:
        return discover(engine, label, query)
