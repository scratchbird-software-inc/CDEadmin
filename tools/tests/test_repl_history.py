"""Replication history, events, conflicts and the failover plan (docs/DATA_DEVELOPER.md DD-REP, DD-D20)."""
from types import SimpleNamespace

import flask_security
import pytest
from flask import Flask

import pgadmin.user_login_check as login
from pgadmin.cdeadmin.data_developer import repl_history as rh, repl_routes, repl_store, replication, routes


def found(role='standby', health='healthy', state='streaming', lag=2.0, idle=0, conflicts=(), errors=(), engine='postgresql', link=True):
    links = [{'id': 'receive', 'name': 'up → this', 'nativeState': state, 'health': {'overall': health}, 'errors': list(errors), 'targetParticipantId': 'this'}] if link else []
    return {'engine': engine, 'participants': [{'id': 'this', 'nativeRole': role, 'nativeState': 'ok', 'position': {'rawValue': '0/5000'}}], 'links': links,
            'lagSamples': [{'linkId': 'receive', 'unit': 'seconds', 'value': lag}] if lag is not None else [], 'slots': [{'slot_name': 's', 'active': False}] * idle,
            'conflicts': list(conflicts), 'warnings': []}


def test_events_come_from_what_changed_since_the_last_observation():
    a = rh.summarise(found())
    assert rh.events_between(None, a) == [] and rh.events_between(a, a) == []                                 # nothing before the first one to differ from
    down = rh.summarise(found(health='unhealthy', state='stopped', lag=90))
    kinds = [(e['kind'], e['level']) for e in rh.events_between(a, down, 60)]
    assert kinds == [('link_down', 'critical'), ('lag_high', 'warning')]
    assert [e['kind'] for e in rh.events_between(down, a, 60)] == ['link_up', 'lag_recovered']
    assert [e['kind'] for e in rh.events_between(a, rh.summarise(found(role='primary')))] == ['role_changed']
    more = rh.summarise(found(idle=2, conflicts=[{'count': 3}], errors=['x'], link=True))
    assert [e['kind'] for e in rh.events_between(a, more)] == ['link_errors', 'slot_idle', 'conflicts_increased']
    assert [e['kind'] for e in rh.events_between(a, rh.summarise(found(link=False)))] == ['link_removed']
    assert [e['kind'] for e in rh.events_between(rh.summarise(found(link=False)), a)] == ['link_added']


def test_the_failover_plan_lists_checks_risks_and_steps_and_runs_nothing():
    plan = rh.plan_failover(found(lag=7), 60)
    assert plan['executed'] is False and plan['candidate'] == {'role': 'standby', 'position': '0/5000'} and 'pg_promote' in plan['steps'][2]['sql']
    assert [c['state'] for c in plan['checks']] == ['passes', 'passes'] and any('7 seconds behind' in r for r in plan['risks']) and any('split brain' in r for r in plan['risks'])
    assert [s['where'] for s in plan['steps']][0] == 'the old primary' and all(s['n'] == i + 1 for i, s in enumerate(plan['steps']))
    bad = rh.plan_failover(found(health='unhealthy', state='stopped', lag=500), 60)
    assert [c['state'] for c in bad['checks']] == ['fails', 'fails'] and any('may never reach' in r for r in bad['risks'])
    unknown = rh.plan_failover(found(lag=None, link=False), 60)
    assert any('lag is not known' in r for r in unknown['risks']) and any('no link' in r for r in unknown['risks'])
    my = rh.plan_failover(found(role='replica', engine='mysql'))
    assert 'RESET REPLICA ALL' in my['steps'][2]['sql'] and 'super_read_only' in my['steps'][3]['sql']
    ma = rh.plan_failover(found(role='replica (read only)', engine='mariadb'))
    assert 'RESET SLAVE ALL' in ma['steps'][2]['sql']
    for engine, why in [('firebird', 'replication.conf'), ('sqlite', 'no replication')]:
        with pytest.raises(rh.PlanRefused, match=why):
            rh.plan_failover(found(engine=engine))
    with pytest.raises(rh.PlanRefused, match='not a replica'):
        rh.plan_failover(found(role='primary'))


def test_the_engines_conflicts_are_read_from_what_the_server_reports():
    def pg(sql):
        if 'server_version' in sql:
            return [{'version': '16.1', 'standby': True, 'wal_level': 'replica'}]
        if 'pg_stat_database_conflicts' in sql:
            return [{'datname': 'd', 'confl_tablespace': 0, 'confl_lock': 2, 'confl_snapshot': 5, 'confl_bufferpin': 0, 'confl_deadlock': 0}]
        if 'pg_stat_subscription_stats' in sql:
            return [{'subname': 'sub', 'apply_error_count': 4, 'sync_error_count': 0}]
        raise replication.QueryRefused('refused')
    got = replication.discover('postgresql', 'pg', pg)
    assert sorted((c['source'], c['kind'], c['count']) for c in got['conflicts']) == [('standby query cancelled', 'lock', 2), ('standby query cancelled', 'snapshot', 5), ('subscription "sub"', 'apply', 4)]

    def my(sql):
        if '@@version' in sql:
            return [{'version': '8.4', 'read_only': 1, 'log_bin': 1, 'server_id': 2}]
        if 'replication_applier_status_by_worker' in sql:
            return [{'channel_name': '', 'number': 1062, 'message': 'Duplicate entry'}]
        raise replication.QueryRefused('refused')
    c = replication.discover('mysql', 'my', my)['conflicts']
    assert c == [{'source': 'applier default', 'kind': 'error 1062', 'count': 1, 'detail': 'Duplicate entry'}]
    assert replication.discover('mariadb', 'ma', lambda sql: (_ for _ in ()).throw(replication.QueryRefused('x')))['conflicts'] == []


def test_the_store_keeps_history_per_server_and_prunes(tmp_path, monkeypatch):
    s = repl_store.ReplicationStore(tmp_path / 'r.fdb')
    assert s.last(1, '1:') is None and s.lag_seconds(1, '1:', 60) == 60
    s.set_lag_seconds(1, '1:', 5)
    s.record(1, '1:', 'pg', {'role': 'standby'}, [{'kind': 'link_down', 'level': 'critical', 'detail': 'x'}], now=100.0)
    s.record(1, '1:', 'pg', {'role': 'primary'}, [], now=200.0)
    s.record(2, '1:', 'other', {'role': 'x'}, [], now=300.0)
    assert s.last(1, '1:') == {'role': 'primary'} and s.lag_seconds(1, '1:', 60) == 5
    h = s.history(1, '1:')
    assert [o['observed_at'] for o in h['observations']] == [200.0, 100.0] and h['events'][0]['kind'] == 'link_down' and s.history(2, '2:')['observations'] == []
    monkeypatch.setattr(repl_store, 'KEEP_OBSERVATIONS', 2)
    s.record(1, '1:', 'pg', {'role': 'c'}, [], now=400.0)
    assert [o['observed_at'] for o in s.history(1, '1:')['observations']] == [400.0, 200.0]
    s.close()


def test_routes_observe_compare_with_the_last_reading_and_plan_without_running(tmp_path, monkeypatch):
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=1))
    monkeypatch.setenv('CDEADMIN_REPLICATION_STORE_PATH', str(tmp_path / 'r.fdb'))
    repl_store._shared = None
    now = {'f': found()}
    monkeypatch.setattr(routes, '_discover', lambda app, uid, side, what: now['f'])
    app = Flask('t')
    repl_routes.init_app(app)
    c = app.test_client()
    post = lambda a, **b: c.post('/cdeadmin/data_developer/replication/' + a, json=b).get_json()  # noqa: E731
    side = {'sid': 3, 'label': 'replica one'}
    first = post('observe', side=side)['data']
    assert first['events'] == [] and first['lag_seconds'] == 60
    now['f'] = found(health='unhealthy', state='stopped', lag=120)
    second = post('observe', side=side, lag_seconds=30)['data']
    assert [e['kind'] for e in second['events']] == ['link_down', 'lag_high'] and second['lag_seconds'] == 30
    assert 'lag limit' in post('observe', side=side, lag_seconds=0)['errormsg'] and 'Choose a connected server' in post('observe')['errormsg']
    h = post('history', side=side)['data']
    assert len(h['observations']) == 2 and sorted(e['kind'] for e in h['events']) == ['lag_high', 'link_down']
    plan = post('plan', side=side)['data']
    assert plan['executed'] is False and plan['checks'][0]['state'] == 'fails'
    now['f'] = found(role='primary')
    assert 'not a replica' in post('plan', side=side)['errormsg']
    repl_store._shared.close()
    repl_store._shared = None
