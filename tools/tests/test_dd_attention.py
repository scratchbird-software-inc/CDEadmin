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
