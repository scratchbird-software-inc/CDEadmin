"""What Data Developer tells the attention feed (docs/DATA_DEVELOPER.md): a condition is raised from the state of the schedule or the flow and cleared when it ends."""
import json
from datetime import datetime
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.data_developer import cdc_routes, dd_attention as da, etl_schedule as es
from pgadmin.cdeadmin.user_dashboard.attention import AttentionFeed


class Store:
    def __init__(self):
        self.data = {}

    def _get_json(self, scope, key, default):
        return self.data.get((scope, key), default)

    def _put_json(self, scope, key, value):
        self.data[(scope, key)] = value


@pytest.fixture
def app():
    return SimpleNamespace(_cdeadmin_attention_feed=AttentionFeed(Store()))


def open_items(app, user=7):
    return {i['key']: i for i in app._cdeadmin_attention_feed.items(user) if not i.get('cleared_at')}


def row(**kw):
    base = dict(id='s1', kind='pipeline', subject_id='p1', name='nightly', status='active', pause_reason=None, last_state='done', consecutive_failures=0, user_id=7)
    return SimpleNamespace(**{**base, **kw})


def test_a_schedule_paused_for_a_fault_is_raised_with_its_reason_and_cleared_when_it_runs_again(app):
    da.sync_schedule(app, 7, row(status='paused', pause_reason='outcome_unknown'))
    item = open_items(app)['dd.sched:s1:paused']
    assert item['severity'] == 'critical' and 'unknown outcome' in item['message'] and item['source'] == 'data_developer' and 'nightly' in item['message']
    da.sync_schedule(app, 7, row(status='paused', pause_reason='delegation_expired'))
    assert open_items(app)['dd.sched:s1:paused']['severity'] == 'warning' and len(open_items(app)) == 1       # one open item per condition
    da.sync_schedule(app, 7, row())
    assert open_items(app) == {} and any(i.get('cleared_at') for i in app._cdeadmin_attention_feed.items(7))  # the clearing stays in the feed


def test_a_pause_the_owner_asked_for_and_a_revoke_are_not_alerts(app):
    da.sync_schedule(app, 7, row(status='paused', pause_reason='paused_by_owner'))
    da.sync_schedule(app, 7, row(status='paused', pause_reason='revoked'))
    assert open_items(app) == {}


def test_runs_that_keep_failing_are_a_warning_until_one_works_and_removing_the_schedule_clears_everything(app):
    da.sync_schedule(app, 7, row(last_state='failed', consecutive_failures=2, kind='capture'))
    assert 'capture flow nightly' in open_items(app)['dd.sched:s1:failing']['message'] and '2 in a row' in open_items(app)['dd.sched:s1:failing']['message']
    da.sync_schedule(app, 7, row(status='paused', pause_reason='repeated_failures', last_state='failed', consecutive_failures=3))
    assert set(open_items(app)) == {'dd.sched:s1:paused'}                                                     # paused: the failing line gives way to the pause
    da.sync_schedule(app, 7, row(), removed=True)
    assert open_items(app) == {}


def flow(state='ready', method='compare', note=None):
    return {'id': 'f1', 'state': state, 'note': note, 'definition': {'name': 'people', 'method': method}}


def test_a_stopped_flow_an_unknown_delivery_and_a_log_falling_behind_are_raised_and_cleared(app):
    da.sync_flow(app, 7, flow('stopped', 'log', 'The table was truncated.'))
    stopped = open_items(app)['dd.flow:f1:stopped']
    assert stopped['severity'] == 'critical' and 'truncated' in stopped['message']
    da.sync_flow(app, 7, flow('stopped', 'compare', 'columns changed'))
    assert open_items(app)['dd.flow:f1:stopped']['severity'] == 'warning'
    da.sync_flow(app, 7, flow('unknown'))
    assert set(open_items(app)) == {'dd.flow:f1:unknown'} and 'settle' in open_items(app)['dd.flow:f1:unknown']['message']
    da.sync_flow(app, 7, flow('ready', 'log'), {'state': 'captured', 'warning': 'The slot is 2000 MiB behind.'})
    assert set(open_items(app)) == {'dd.flow:f1:behind'}
    da.sync_flow(app, 7, flow('ready', 'log'), {'state': 'captured'})
    assert open_items(app) == {}
    da.sync_flow(app, 7, flow('unknown'))
    da.sync_flow(app, 7, None, flow_id='f1', removed=True)
    assert open_items(app) == {}


def test_a_feed_that_cannot_be_written_never_stops_the_work(monkeypatch):
    broken = SimpleNamespace(_cdeadmin_attention_feed=SimpleNamespace(post=lambda *a, **k: (_ for _ in ()).throw(RuntimeError('no')), clear=lambda *a, **k: None))
    da.sync_flow(broken, 7, flow('stopped'))
    da.sync_schedule(broken, 7, row(status='paused', pause_reason='outcome_unknown'))
    da.sync_flow(None, 7, flow('stopped'))                                                                    # no application: nothing to tell


def test_the_schedule_service_tells_the_feed_when_it_pauses_resumes_and_removes(app):
    saved = []
    repository = SimpleNamespace(get=lambda *a: current, save=lambda r: saved.append(r), delete=lambda r: None, occurrences=lambda *a, **k: [])
    current = row(schedule=json.dumps({}), acknowledged='{}', servers='{}', last_run_at=None, paused_at=None, schedule_anchor=None, updated_at=None)
    scheduler = SimpleNamespace(delegations_of=lambda i: [], revoke_schedule=lambda i: None)
    service = es.ScheduleService(scheduler, repository, SimpleNamespace(name='pipeline', noun='pipeline', lookup=lambda o, s: {'version': 1}), lambda r: None, clock=lambda: datetime(2026, 12, 28))
    service.on_change = lambda r, removed=False: da.sync_schedule(app, r.user_id, r, removed)
    service._pause(current, 'outcome_unknown')
    assert 'dd.sched:s1:paused' in open_items(app)
    service.remove(7, 'p1')
    assert open_items(app) == {}


def test_a_pass_tells_the_feed_what_is_true_of_the_flow_afterwards(app, monkeypatch):
    state = {'flow': flow('ready', 'log')}
    store = SimpleNamespace(flow=lambda owner, fid: state['flow'])
    monkeypatch.setattr(cdc_routes, '_capture_pass', lambda *a: {'state': 'captured', 'warning': 'The slot is 3000 MiB behind.'})
    cdc_routes.capture_pass(app, 7, store, state['flow'])
    assert 'dd.flow:f1:behind' in open_items(app)

    def stops(*a):
        state['flow'] = flow('stopped', 'log', 'The table was truncated.')
        raise RuntimeError('boom')
    monkeypatch.setattr(cdc_routes, '_capture_pass', stops)
    with pytest.raises(RuntimeError):
        cdc_routes.capture_pass(app, 7, store, state['flow'])
    assert 'dd.flow:f1:stopped' in open_items(app)


def observed(health='healthy', lag=5.0, idle=0):
    return {'links': [{'id': 'l1', 'name': 'to-replica', 'state': 'running', 'health': health, 'errors': 0}], 'lag': [{'link': 'l1', 'unit': 'seconds', 'value': lag}], 'idle_slots': idle}


def test_replication_lag_above_the_users_limit_a_down_link_and_idle_slots_are_raised_and_cleared(app):
    da.sync_replication(app, 7, '1:', 'orders', observed(lag=90), 60.0)
    got = open_items(app)
    assert len(got) == 1 and 'is 90 seconds, above your limit of 60' in next(iter(got.values()))['message']
    da.sync_replication(app, 7, '1:', 'orders', observed(lag=90), 120.0)                                      # the user raised the limit: the same lag is within it
    assert open_items(app) == {}
    da.sync_replication(app, 7, '1:', 'orders', observed(health='unhealthy', lag=1, idle=2), 60.0)
    severities = sorted(i['severity'] for i in open_items(app).values())
    assert severities == ['critical', 'warning']
    da.sync_replication(app, 7, '1:', 'orders', observed(), 60.0)
    assert open_items(app) == {}
    da.sync_replication(app, 7, '2:', 'other', observed(lag=70), 60.0)
    da.sync_replication(app, 8, '2:', 'other', observed(lag=70), 60.0)
    assert len(open_items(app, 7)) == 1 and len(open_items(app, 8)) == 1                                       # each user's own feed


def test_an_observation_tells_the_feed_with_the_limit_stored_for_that_user_and_server(app, monkeypatch):
    from pgadmin.cdeadmin.data_developer import repl_routes
    kept = {}
    store = SimpleNamespace(lag_seconds=lambda o, k, d: kept.get(k, d), set_lag_seconds=lambda o, k, v: kept.__setitem__(k, v), last=lambda o, k: None, record=lambda *a: None)
    import pgadmin.cdeadmin.data_developer.routes as routes
    monkeypatch.setattr(routes, '_discover', lambda app_, owner, side, what: {'engine': 'postgresql', 'participants': [{'id': 'this'}], 'links': [{'id': 'l1', 'name': 'r', 'nativeState': 'streaming', 'health': {'overall': 'healthy'}}],
                                                                              'lagSamples': [{'linkId': 'l1', 'unit': 'seconds', 'value': 75}]})
    repl_routes.observe_side(app, 7, {'sid': 3, 'label': 'orders'}, store)
    assert 'above your limit of 60' in next(iter(open_items(app).values()))['message']
    repl_routes.observe_side(app, 7, {'sid': 3, 'label': 'orders'}, store, 100)                                 # the limit is the user's, set per server
    assert open_items(app) == {}


def test_a_change_of_role_stays_open_until_a_person_acknowledges_it(app):
    event = {'kind': 'role_changed', 'level': 'critical', 'detail': 'The role changed from replica to primary.'}
    da.sync_replication(app, 7, '1:', 'orders', observed(), 60.0, [event])
    item = next(i for i in open_items(app).values() if i['key'].endswith(':role'))
    assert item['severity'] == 'critical' and 'replica to primary' in item['message']
    da.sync_replication(app, 7, '1:', 'orders', observed(), 60.0, [])                                         # a later quiet observation does not clear it
    assert any(k.endswith(':role') for k in open_items(app))
    app._cdeadmin_attention_feed.acknowledge(7, item['id'], 'ann')
    assert next(i for i in app._cdeadmin_attention_feed.items(7) if i['id'] == item['id'])['acknowledged'] is True


def test_a_pipeline_run_that_fails_or_has_an_unknown_outcome_is_raised_and_a_good_or_settled_run_clears_it(app):
    da.sync_pipeline_run(app, 7, 'p1', 'nightly', 'failed')
    assert open_items(app)['dd.pipe:p1:run']['severity'] == 'warning' and 'failed' in open_items(app)['dd.pipe:p1:run']['message']
    da.sync_pipeline_run(app, 7, 'p1', 'nightly', 'unknown')
    assert open_items(app)['dd.pipe:p1:run']['severity'] == 'critical' and len(open_items(app)) == 1
    da.sync_pipeline_run(app, 7, 'p1', None, 'settled')
    assert open_items(app) == {}
    da.sync_pipeline_run(app, 7, 'p1', 'nightly', 'failed')
    da.sync_pipeline_run(app, 7, 'p1', 'nightly', 'done')
    assert open_items(app) == {}


def test_a_schedule_has_a_lag_limit_of_its_own_that_the_scheduled_observation_and_the_alerts_use(app, monkeypatch):
    from pgadmin.cdeadmin.data_developer import repl_routes
    import pgadmin.cdeadmin.data_developer.routes as routes
    kept = {}
    store = SimpleNamespace(lag_seconds=lambda o, k, d: kept.get(k, d), set_lag_seconds=lambda o, k, v: kept.__setitem__(k, v), last=lambda o, k: None, record=lambda *a: None)
    monkeypatch.setattr(routes, '_discover', lambda app_, owner, side, what: {'engine': 'postgresql', 'participants': [{'id': 'this'}], 'links': [{'id': 'l1', 'name': 'r', 'nativeState': 'streaming', 'health': {'overall': 'healthy'}}],
                                                                              'lagSamples': [{'linkId': 'l1', 'unit': 'seconds', 'value': 75}]})
    side = {'sid': 3, 'label': 'orders'}
    repl_routes.observe_side(app, 7, side, store)
    assert 'above your limit of 60' in next(iter(open_items(app).values()))['message']                          # no schedule limit: the server's (60)
    kept[repl_routes.schedule_key(3)] = 120.0
    repl_routes.observe_side(app, 7, side, store, None, True)
    assert open_items(app) == {}                                                                                # the schedule's own limit is 120: 75 seconds is fine
    kept[repl_routes.schedule_key(3)] = 30.0
    repl_routes.observe_side(app, 7, side, store)                                                               # even a manual observation alerts by the schedule's limit
    assert 'above your limit of 30' in next(iter(open_items(app).values()))['message']
    assert repl_routes.check_limit('45') == 45.0
    with pytest.raises(Exception, match='lag limit'):
        repl_routes.check_limit(0)


def test_the_replication_schedule_routes_set_show_and_clear_the_schedules_own_lag_limit(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    import pgadmin.user_login_check as login
    from pgadmin.cdeadmin.data_developer import etl_schedule_routes, repl_store
    monkeypatch.setenv('CDEADMIN_REPLICATION_STORE_PATH', str(tmp_path / 'r.fdb'))
    repl_store._shared = None
    held = {'dd.repl.schedule'}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    monkeypatch.setattr(flask_security, 'current_user', SimpleNamespace(username='ann', id=7, has_permission=lambda p: p in held))
    scheduled = {'3': True}
    removed = []
    service = SimpleNamespace(get=lambda owner, sid: {'id': 's'} if scheduled.get(sid) else None, remove=lambda owner, sid: removed.append(sid) or {'removed': True})
    app = Flask('t')
    etl_schedule_routes.init_app(app, services={'replication': service})
    client = app.test_client()
    post = lambda action, **body: client.post('/cdeadmin/data_developer/replication/schedule/' + action, json=body).get_json()  # noqa: E731
    try:
        assert post('get', id='3')['data']['lag'] == {'schedule': None, 'server': 60.0}
        assert 'no schedule' in post('limit', id='9', lag_seconds=30)['errormsg']
        assert 'lag limit' in post('limit', id='3', lag_seconds=0)['errormsg']
        assert post('limit', id='3', lag_seconds=30)['data']['lag']['schedule'] == 30.0 and post('get', id='3')['data']['lag']['schedule'] == 30.0
        assert post('limit', id='3', lag_seconds=None)['data']['lag']['schedule'] is None
        post('limit', id='3', lag_seconds=45)
        assert post('remove', id='3')['data']['removed'] is True and post('get', id='3')['data']['lag']['schedule'] is None   # removed with the schedule
        held.clear()
        assert 'permission' in post('limit', id='3', lag_seconds=30)['errormsg']
    finally:
        repl_store._shared and repl_store._shared.close()
        repl_store._shared = None
