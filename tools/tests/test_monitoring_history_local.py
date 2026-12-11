"""The default monitoring history is a real local Firebird file: write, roll up, read, page and prune."""
from datetime import datetime, timezone

import pytest

from pgadmin.cdeadmin.workspace.monitoring import MonitoringPolicy
from pgadmin.cdeadmin.workspace.monitoring_history import MonitoringHistory, configured_history
from pgadmin.cdeadmin.workspace.monitoring_history_local import connector, translate

NOW = 1791993600


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def sample(identity, age=0, used='9007199254740993'):
    return {'sample_id': identity, 'source_epoch': 'source', 'ended_at': iso(NOW - age), 'status': 'available',
            'coverage': {'scope': 'database'}, 'groups': {'memory': {'values': {'used': used, 'password': 'never'}}}}


@pytest.fixture
def store(tmp_path):
    return MonitoringHistory(connector(str(tmp_path / 'history.fdb')), namespace='local', destination='local',
                             clock=lambda: NOW)


def policy(owner=1):
    return MonitoringPolicy(owner, 'endpoint', 'target')


def test_named_parameters_and_limit_become_what_firebird_accepts():
    sql, values = translate('SELECT a FROM t WHERE x=:x AND y=:y LIMIT :limit', {'x': 1, 'y': 2, 'limit': 5})
    assert sql == 'SELECT a FROM t WHERE x=? AND y=? ROWS ?' and values == (1, 2, 5)


def test_a_sample_is_written_rolled_up_read_back_and_secrets_never_reach_the_file(store):
    for index in range(3):
        store.write(policy(), 'firebird', 'rev', 'route', sample(f's{index}', age=60 * (3 - index), used=str(100 + index)))
    store.write(policy(), 'firebird', 'rev', 'route', sample('s0', age=180, used='100'))  # the same sample again changes nothing
    raw = store.query(policy(), 'firebird', start=iso(NOW - 86400), end=iso(NOW + 1))
    assert raw['history'] == 'local' and len(raw['samples']) == 3
    assert raw['samples'][0]['groups']['memory']['values']['used'] == '100'
    assert 'password' not in str(raw)
    rollup = store.query(policy(), 'firebird', start=iso(NOW - 86400), end=iso(NOW + 1), tier='rollup')
    measure = rollup['samples'][0]['history_provenance']['aggregation']
    assert measure['count'] == 3 and measure['measures']['groups/memory/values/used']['min'] == '100'
    assert measure['measures']['groups/memory/values/used']['max'] == '102'


def test_another_owner_reads_nothing_and_pages_are_stable(store):
    for index in range(40):
        store.write(policy(), 'firebird', 'rev', 'route', sample(f's{index}', age=600 - index))
    assert store.query(policy(2), 'firebird', start=iso(NOW - 86400), end=iso(NOW + 1))['samples'] == []
    seen, after = [], None
    while True:
        page = store.query(policy(), 'firebird', start=iso(NOW - 86400), end=iso(NOW + 1), after=after, limit=720)
        seen += [item['sample_id'] for item in page['samples']]
        after = page['next']
        if after is None:
            break
    assert len(seen) == 40 and len(set(seen)) == 40


def test_old_samples_are_pruned_by_retention(store):
    store.write(policy(), 'firebird', 'rev', 'route', sample('old', age=2 * 86400))
    store.write(policy(), 'firebird', 'rev', 'route', sample('new', age=60))
    later = MonitoringHistory(store.connect, namespace='local', destination='local', raw_days=1, rollup_days=90,
                              clock=lambda: NOW)
    later.maintain()
    kept = later.query(policy(), 'firebird', start=iso(NOW - 3 * 86400), end=iso(NOW + 1))
    assert [item['sample_id'] for item in kept['samples']] == ['new']


def test_the_history_survives_a_restart_because_it_is_a_file(tmp_path):
    path = str(tmp_path / 'history.fdb')
    first = MonitoringHistory(connector(path), namespace='local', destination='local', clock=lambda: NOW)
    first.write(policy(), 'firebird', 'rev', 'route', sample('kept', age=30))
    second = MonitoringHistory(connector(path), namespace='local', destination='local', clock=lambda: NOW)
    found = second.query(policy(), 'firebird', start=iso(NOW - 86400), end=iso(NOW + 1))
    assert [item['sample_id'] for item in found['samples']] == ['kept']


def test_local_is_the_default_destination_and_scratchbird_stays_available(tmp_path):
    app = type('App', (), {'config': {'CDEADMIN_MONITORING_HISTORY': {'enabled': True, 'path': str(tmp_path / 'h.fdb')}}})()
    assert configured_history(app).destination == 'local'
    app.config['CDEADMIN_MONITORING_HISTORY'] = {'enabled': False}
    assert configured_history(app) is None
    app.config['CDEADMIN_MONITORING_HISTORY'] = {'enabled': True, 'connection': {'host': 'h'}, 'password_env': 'X', 'namespace': 'n'}
    assert configured_history(app).destination == 'scratchbird'
    app.config['CDEADMIN_MONITORING_HISTORY'] = {'enabled': True, 'destination': 'cloud'}
    with pytest.raises(ValueError):
        configured_history(app)
