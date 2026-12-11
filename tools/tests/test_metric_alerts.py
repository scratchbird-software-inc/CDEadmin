"""Metric alerts for every engine (DM-MON-06): each metric is read from what the engine's own collector reports."""
import json
import os
import time
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.workspace.metric_alerts import MetricAlerts, catalog_for, rules
from pgadmin.cdeadmin.workspace.monitoring import MonitoringPolicy

ENGINES = ('mysql', 'mariadb', 'postgresql', 'firebird', 'sqlite', 'duckdb')


def values(engine, sample):
    catalog = catalog_for(engine)
    return {key: catalog.measure(key, sample) for key in catalog.metrics}


def known(found):
    return {key: item['value'] for key, item in found.items() if item['status'] == 'available'}


def test_every_engine_has_a_catalog_and_a_metric_for_a_down_collector():
    for engine in ENGINES:
        assert 'collector_unavailable' in catalog_for(engine).metrics
    assert catalog_for('cockroachdb') is None


def test_an_engine_refuses_a_metric_its_collector_does_not_report():
    policy = MonitoringPolicy(1, 'endpoint', 't', alert_rules=[{'id': 'r', 'metric': 'threads_running'}])
    with pytest.raises(ValueError, match='not measured'):
        MetricAlerts(policy, lambda *_: None, catalog_for('sqlite'))
    MetricAlerts(policy, lambda *_: None, catalog_for('mysql'))
    with pytest.raises(ValueError):
        rules([{'id': 'r', 'metric': 'no_such_metric'}])


@pytest.mark.parametrize('engine', ENGINES)
def test_missing_or_failed_data_is_never_a_zero(engine):
    catalog = catalog_for(engine)
    down = {'status': 'unavailable', 'source_epoch': 'e', 'identity': {}, 'groups': {}, 'transaction_completed': False}
    found = values(engine, down)
    assert known(found) == {'collector_unavailable': '1'}
    empty = {'status': 'available', 'source_epoch': 'e', 'identity': {}, 'groups': {}, 'transaction_completed': True}
    assert all(found[key]['status'] == 'unavailable' for key in catalog.metrics if key != 'collector_unavailable'
               for found in [values(engine, empty)])


def evaluate(engine, metric, sample, threshold='0'):
    policy = MonitoringPolicy(1, 'endpoint', 't', alert_rules=[{'id': 'r', 'metric': metric, 'threshold': threshold}])
    sent = []
    alerts = MetricAlerts(policy, lambda *args: sent.append(args), catalog_for(engine), clock=lambda: 0)
    alerts.observe(sample)
    return alerts.snapshot()['rules'][0]['state']


def test_a_rule_fires_on_a_breach_for_an_engine_other_than_mysql():
    sample = {'status': 'available', 'source_epoch': 'e', 'identity': {'target_id': 't'}, 'transaction_completed': True,
        'groups': {'storage': {'status': 'available', 'rows': [{'freelist_pages': 50, 'page_count': 100, 'file_size_bytes': 4096}]}}}
    assert evaluate('sqlite', 'free_space_percent', sample, '40') == 'firing'
    assert evaluate('sqlite', 'free_space_percent', sample, '60') == 'resolved'
    assert evaluate('sqlite', 'database_bytes', sample, '1000000') == 'resolved'


def test_postgresql_statistics_limited_by_permission_are_not_reported_as_a_value():
    sample = {'status': 'partial', 'source_epoch': 'e', 'transaction_completed': True,
        'identity': {'postmaster_started_at': 'x'}, 'groups': {'activity': {'status': 'available', 'rows': [
            {'visible_backends': 3, 'lock_waiters': 0, 'idle_in_transaction': 0, 'restricted_or_unavailable': 2,
             'oldest_transaction_seconds': None}]}}}
    found = values('postgresql', sample)
    assert found['lock_waiters']['status'] == 'unavailable' and found['lock_waiters']['reason'] == 'statistics-permission-limited'


def test_rates_need_a_baseline_before_they_are_a_value():
    sample = {'status': 'available', 'source_epoch': 'e', 'transaction_completed': True, 'identity': {'server_uid': 's'},
        'groups': {'status': {'status': 'available', 'rows': [{'variable_name': 'Threads_running', 'variable_value': '4'}]}},
        'rates': {'status': 'unavailable', 'reason': 'baseline-unavailable'}}
    found = values('mariadb', sample)
    assert known(found)['threads_running'] == '4' and found['slow_queries_per_second']['reason'] == 'baseline-unavailable'


# ---- real collectors -----------------------------------------------------------------------------------------

def test_sqlite_and_duckdb_collectors_feed_their_catalogs(tmp_path):
    import duckdb
    import sqlite3
    from pgadmin.cdeadmin.providers.duckdb.monitoring import DuckDBMonitor
    from pgadmin.cdeadmin.providers.sqlite.monitoring import SQLiteMonitor
    lite = str(tmp_path / 'a.sqlite')
    connection = sqlite3.connect(lite)
    connection.execute('CREATE TABLE t(x)')
    connection.executemany('INSERT INTO t VALUES (?)', [(i,) for i in range(2000)])
    connection.commit()
    connection.execute('DELETE FROM t')
    connection.commit()
    connection.close()
    duck = str(tmp_path / 'a.duckdb')
    holder = duckdb.connect(duck)
    holder.execute('CREATE TABLE t AS SELECT range AS x FROM range(100000)')
    holder.execute('CHECKPOINT')
    holder.close()
    for engine, cls, path in (('sqlite', SQLiteMonitor, lite), ('duckdb', DuckDBMonitor, duck)):
        monitor = cls({'database': path, 'filesystem_root': str(tmp_path)}, target_id='t')
        try:
            found = known(values(engine, monitor.sample()))
        finally:
            monitor.close()
        assert set(found) == {'free_space_percent', 'database_bytes', 'collector_unavailable'}
        assert int(found['database_bytes']) > 0
    assert float(known(values('sqlite', SQLiteMonitor({'database': lite, 'filesystem_root': str(tmp_path)}, target_id='t').sample()))['free_space_percent']) > 50


def test_postgresql_collector_feeds_its_catalog():
    settings = json.loads(os.environ.get('CDEADMIN_POSTGRESQL_DROP_TEST') or 'null')
    if settings is None:
        pytest.skip('Owned PostgreSQL fixture required')
    from pgadmin.cdeadmin.providers.postgresql.monitoring import PostgreSQLMonitor
    from pgadmin.cdeadmin.security.secrets import SecretLease
    permissions = SimpleNamespace(acquire_secret=lambda *_: SecretLease(settings['password']))
    route = {'host': settings['host'], 'port': int(settings['port']), 'user': settings['user'], 'database': settings['dbname'],
             'principal_reference': 'p', 'credential_reference_id': 'r'}
    monitor = PostgreSQLMonitor(permissions, route, scope='database')
    try:
        monitor.sample()
        time.sleep(1.1)
        found = values('postgresql', monitor.sample())
    finally:
        monitor.close()
    assert set(known(found)) == set(catalog_for('postgresql').metrics)


def test_mariadb_collector_feeds_its_catalog():
    settings = json.loads(os.environ.get('CDEADMIN_MARIADB_MANAGEMENT_TEST') or 'null')
    if settings is None:
        pytest.skip('Owned MariaDB fixture required')
    from tools.mysql_driver_gate_support import provider_access
    from pgadmin.cdeadmin.providers.mysql_family.mariadb_monitoring import MariaDBMonitor
    route, permissions = provider_access({**settings, 'ssl': False, 'ssl_verify_cert': False})
    monitor = MariaDBMonitor(permissions, route)
    try:
        monitor.sample()
        time.sleep(1.1)
        found = values('mariadb', monitor.sample())
    finally:
        monitor.close()
    available = known(found)
    assert {'threads_running', 'connection_usage_percent', 'collector_unavailable'} <= set(available)
    assert available['collector_unavailable'] == '0' and int(available['threads_running']) >= 1


from test_ui_descriptor_operations_firebird import env, SETTINGS  # noqa: E402,F401  (fixture; skips without a live server)


def test_firebird_collector_feeds_its_catalog(env):
    from pgadmin.cdeadmin.providers.firebird.monitoring import FirebirdMonitor
    from pgadmin.cdeadmin.security.secrets import SecretLease
    route = env.route(env.database('alerts'))
    permissions = SimpleNamespace(acquire_secret=lambda *_: SecretLease(SETTINGS['password']))
    monitor = FirebirdMonitor(permissions, route)
    try:
        monitor.sample()
        time.sleep(1.1)
        sample = monitor.sample()
    finally:
        monitor.close()
    available = known(values('firebird', sample))
    assert {'oldest_active_gap', 'oldest_snapshot_gap', 'oldest_transaction_gap', 'collector_unavailable'} <= set(available)
    assert available['collector_unavailable'] == '0' and int(available['oldest_active_gap']) >= 0
