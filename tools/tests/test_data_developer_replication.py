"""Replication discovery: what each engine's readings become, and (live, when configured) that the statements are accepted by the server.

The live servers used here are standalone, so a live run proves "this server, no replicas": links and lag are proved only from recorded rows."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.data_developer import cdc, replication as rep  # noqa: E402


def answers(table):
    def query(sql):
        for fragment, rows in table.items():
            if fragment in sql:
                if rows is None:
                    raise rep.QueryRefused('refused')
                return rows
        raise rep.QueryRefused('unexpected statement: ' + sql)
    return query


def test_postgresql_primary_with_a_standby_and_an_idle_slot():
    found = rep.discover('postgresql', 'Main', answers({
        'pg_is_in_recovery': [{'version': '18.3', 'standby': False, 'wal_level': 'replica'}],
        'pg_current_wal_lsn()::text': [{'lsn': '0/5000'}],
        'FROM pg_stat_replication': [{'application_name': 'walreceiver', 'address': '10.0.0.2', 'state': 'streaming', 'sync_state': 'async',
                                      'replay_lsn': '0/4F00', 'behind': 256}],
        'FROM pg_replication_slots': [{'slot_name': 'old', 'active': False, 'retained': 8192}]}))
    assert [p['normalizedRole'] for p in found['participants']] == ['writer_capable', 'unknown']
    assert found['links'][0]['health']['overall'] == 'healthy'
    assert found['lagSamples'][0]['value'] == 256.0 and found['lagSamples'][0]['unit'] == 'bytes'
    assert any('"old"' in w and '8192' in w for w in found['warnings']) and found['supportState'] == 'partial'


def test_a_state_the_account_may_not_see_stays_unknown():
    found = rep.discover('postgresql', 'Main', answers({
        'pg_is_in_recovery': [{'version': '18.3', 'standby': False}], 'pg_current_wal_lsn()::text': None,
        'FROM pg_stat_replication': [{'application_name': 'w', 'state': None, 'replay_lsn': None, 'behind': None}],
        'FROM pg_replication_slots': None}))
    assert found['links'][0]['health']['overall'] == 'unknown' and not found['lagSamples']
    assert found['participants'][0]['position'] is None
    assert any('pg_monitor' in w for w in found['warnings'])


@pytest.mark.parametrize('engine,statement,row', [
    ('mysql', 'SHOW REPLICA STATUS', {'source_host': 'db1', 'source_port': 3306, 'replica_io_running': 'Yes', 'replica_sql_running': 'No',
                                      'last_sql_error': 'duplicate key', 'seconds_behind_source': None}),
    ('mariadb', 'SHOW ALL SLAVES STATUS', {'master_host': 'db1', 'master_port': 3306, 'slave_io_running': 'Yes', 'slave_sql_running': 'No',
                                           'last_sql_error': 'duplicate key', 'seconds_behind_master': None})])
def test_mysql_family_replica_with_a_stopped_applier(engine, statement, row):
    found = rep.discover(engine, 'Copy', answers({
        '@@version AS version': [{'version': '9', 'read_only': 1, 'log_bin': 0, 'server_id': 2}], statement: [row], 'REPLICA': [],
        'SLAVE HOSTS': []}))
    assert found['participants'][0]['normalizedRole'] == 'read_only_replica'
    link = found['links'][0]
    assert link['health']['overall'] == 'unhealthy' and link['errors'] == ['duplicate key']
    assert not found['lagSamples'], 'a stopped applier has no lag figure, so none is made up'


def test_firebird_replica_mode_and_no_peers():
    found = rep.discover('firebird', 'Fb', answers({'FROM MON$DATABASE': [{'version': '5.0.4', 'replica_mode': 1}],
                                                    'FROM RDB$PUBLICATIONS': [], 'RDB$PUBLICATION_TABLES': [{'published': 0}]}))
    assert found['participants'][0]['nativeState'] == 'read-only replica' and not found['links']
    assert any('replication.conf' in text for text in found['limitations'])


def test_embedded_engines_say_why():
    found = rep.discover_side(None, {}, 'sqlite', 'x')
    assert found['supportState'] == 'unsupported' and found['limitations'] == ['SQLite has no replication of its own.']


def live(engine):
    value = os.environ.get('CDEADMIN_POSTGRESQL_DROP_TEST' if engine == 'postgresql' else 'CDEADMIN_ROUNDTRIP_' + engine.upper())
    if not value:
        pytest.skip('no settings for ' + engine)
    return json.loads(value)


@pytest.mark.parametrize('engine', ['mysql', 'mariadb', 'firebird', 'postgresql'])
def test_live_standalone_server_answers_every_statement(engine, request):
    s = live(engine)
    from pgadmin.cdeadmin.security.secrets import SecretLease
    secrets = SimpleNamespace(acquire_secret=lambda *a: SecretLease(s.get('password', '')))
    if engine == 'postgresql':
        import psycopg
        from psycopg.conninfo import make_conninfo
        connection = psycopg.connect(make_conninfo(**s), autocommit=True)
        request.addfinalizer(connection.close)

        def query(sql):
            try:
                return rep._rows(connection.execute(sql))
            except psycopg.Error as error:
                raise rep.QueryRefused('refused') from error
        found = rep.discover(engine, 'live', query)
        capture = cdc.discover(engine, query)
    else:
        if engine == 'firebird':
            pytest.importorskip('firebird.driver')
            from pgadmin.cdeadmin.providers.firebird.provider import _create_client
            client = _create_client(secrets)
            import uuid
            import firebird.driver as driver
            database = '%s/rp_%s.fdb' % (s['database_root'], uuid.uuid4().hex[:8])
            dsn = '%s/%s:%s' % (s['host'], s['port'], database)
            driver.create_database(dsn, user=s['user'], password=s['password']).close()
            request.addfinalizer(lambda: driver.connect(dsn, user=s['user'], password=s['password']).drop_database())
            route = {'database': database}
        else:
            pytest.importorskip('mariadb' if engine == 'mariadb' else 'mysql.connector')
            from pgadmin.cdeadmin.providers.mysql_family import provider as family
            client = family._create_client(family.MARIADB_PROFILE if engine == 'mariadb' else family.MYSQL_PROFILE, secrets,
                                           SimpleNamespace(pool_namespace='replication-test'))
            route = {'database': 'information_schema'}
        route.update(user=s['user'], host=s['host'], port=int(s['port']), credential_reference_id='r', principal_reference='r')
        found = rep.discover_side(SimpleNamespace(client=client), route, engine, 'live')
        capture = cdc.discover_side(SimpleNamespace(client=client), route, engine)
    assert [p['id'] for p in found['participants']] == ['this'], found
    assert not found['links']
    assert not [w for w in found['warnings'] if 'could not be read' in w], found['warnings']
    assert found['participants'][0]['position'] or engine == 'firebird' or any('binary log is off' in w for w in found['warnings']), found
    # Change capture on the same server: it either offers its change log or says why not.
    assert capture['mechanisms'] or capture['warnings'] or capture['supportState'] == 'unsupported', capture
    assert not [w for w in capture['warnings'] if 'could not be read' in w], capture['warnings']


def test_cdc_postgresql_without_logical_wal_says_so_and_advertises_nothing():
    found = cdc.discover('postgresql', answers({
        "current_setting('wal_level')": [{'version': '18.3', 'wal_level': 'replica', 'standby': False}],
        'FROM pg_roles': [{'replication': False, 'superuser': False}], 'pg_current_wal_lsn': [{'lsn': '0/1'}],
        'FROM pg_replication_slots': [{'slots': 1, 'idle': 1}]}))
    assert found['mechanisms'] == [] and found['missing'] == ['REPLICATION']
    assert any('wal_level' in w for w in found['warnings']) and any('holding WAL' in w for w in found['warnings'])


@pytest.mark.parametrize('engine,grants,missing', [
    ('mysql', 'GRANT SELECT, REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO u', []),
    ('mariadb', 'GRANT SELECT ON *.* TO u', ['REPLICATION SLAVE', 'BINLOG MONITOR']),
    ('mysql', 'GRANT ALL PRIVILEGES ON *.* TO u', [])])
def test_cdc_binary_log_and_grants(engine, grants, missing):
    found = cdc.discover(engine, answers({
        '@@binlog_format': [{'version': '9', 'log_bin': 1, 'binlog_format': 'ROW', 'row_image': 'FULL'}], 'SHOW GRANTS': [{'g': grants}],
        'LOG STATUS': [{'file': 'bin.000001', 'position': 4}], 'BINLOG STATUS': [{'file': 'bin.000001', 'position': 4}]}))
    assert found['mechanisms'] == ['binary log'] and found['missing'] == missing
    assert found['position'] == {'kind': 'binlog', 'value': 'bin.000001:4'}


@pytest.mark.parametrize('engine', ['sqlite', 'duckdb', 'firebird'])
def test_cdc_engines_without_a_client_change_log_say_why(engine):
    found = cdc.discover_side(None, {}, engine)
    assert found['supportState'] == 'unsupported' and not found['mechanisms'] and len(found['limitations']) == 2
