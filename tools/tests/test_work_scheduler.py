"""The Project Manager's scheduler (docs/PROJECT_MANAGER.md PM-SCH-03): schedules of the chores that used to run only on a click, run by a clock the test sets. Real embedded
Firebird stores."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.scheduler import Schedules
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError, WorkStoreNotFound


@pytest.fixture
def world(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    calls = []

    def ok(uid, target):
        calls.append((uid, target))
        return 'did it'

    def boom(uid, target):
        calls.append((uid, target))
        raise RuntimeError('secret detail')

    clock = {'now': '2026-12-28T10:00:00Z'}
    jobs = {'asset_reminders': ok, 'asset_checks': boom, 'people_sync': ok}
    return types.SimpleNamespace(store=store, calls=calls, clock=clock, schedules=Schedules(store, jobs, clock=lambda: clock['now']))


def test_a_schedule_is_a_job_every_n_minutes_with_limits_and_no_duplicates(world):
    s = world.schedules
    made = s.add(7, 'asset_reminders', 60)
    assert made['next_run_at'] == '2026-12-28T11:00:00Z' and made['enabled'] is True
    for bad, match in (({'job': 'x', 'every_minutes': 60}, 'job is one of'), ({'job': 'asset_checks', 'every_minutes': 5}, '15 minutes'), ({'job': 'asset_checks', 'every_minutes': 'soon'}, 'in minutes'),
                       ({'job': 'people_sync', 'every_minutes': 60}, 'Choose the people source')):
        with pytest.raises(WorkStoreError, match=match):
            s.add(7, bad['job'], bad['every_minutes'])
    with pytest.raises(WorkStoreError, match='already scheduled'):
        s.add(7, 'asset_reminders', 120)
    assert s.add(8, 'asset_reminders', 120)['owner_id'] == 8 and [x['job'] for x in s.list(7)] == ['asset_reminders'] and s.list(9) == []


def test_due_schedules_run_as_their_owner_and_the_next_time_counts_from_now(world):
    s = world.schedules
    s.add(7, 'asset_reminders', 60)
    s.add(8, 'people_sync', 30, target='src-1')
    assert s.run_due() == []                                                     # nothing is due yet
    world.clock['now'] = '2026-12-28T10:30:00Z'
    ran = s.run_due()
    assert [(r['job'], r['owner_id'], r['ok'], r['late']) for r in ran] == [('people_sync', 8, True, False)] and world.calls == [(8, 'src-1')]
    assert ran[0]['next_run_at'] == '2026-12-28T11:00:00Z' and ran[0]['result'] == 'did it'
    world.clock['now'] = '2026-12-28T11:00:00Z'
    assert sorted(r['job'] for r in s.run_due()) == ['asset_reminders', 'people_sync']


def test_a_missed_schedule_runs_once_marked_late_never_once_per_missed_time(world):
    s = world.schedules
    s.add(7, 'asset_reminders', 60)
    world.clock['now'] = '2026-12-30T10:00:00Z'                                  # the application was closed for two days
    ran = s.run_due()
    assert len(ran) == 1 and ran[0]['late'] is True and ran[0]['next_run_at'] == '2026-12-30T11:00:00Z'
    assert s.run_due() == [] and len(world.calls) == 1
    assert s.list(7)[0]['late'] is True


def test_a_failing_job_keeps_its_kind_of_failure_not_its_detail_and_is_tried_again_while_others_run(world):
    s = world.schedules
    s.add(7, 'asset_checks', 60)
    s.add(7, 'asset_reminders', 60)
    world.clock['now'] = '2026-12-28T11:00:00Z'
    ran = {r['job']: r for r in s.run_due()}
    assert ran['asset_checks']['ok'] is False and ran['asset_checks']['result'] == 'The job failed: RuntimeError' and 'secret' not in str(ran)
    assert ran['asset_reminders']['ok'] is True
    row = next(x for x in s.list(7) if x['job'] == 'asset_checks')
    assert row['enabled'] is True and row['last_ok'] is False and row['next_run_at'] == '2026-12-28T12:00:00Z'
    gone = Schedules(world.store, {}, clock=lambda: '2026-12-28T12:00:00Z')
    again = gone.run_due()
    assert {r['job']: r['result'] for r in again}['asset_checks'] == 'The Project Manager cannot run asset_checks here.'


def test_switching_off_and_on_run_now_and_remove_belong_to_the_owner(world):
    s = world.schedules
    made = s.add(7, 'asset_reminders', 60)
    assert s.update(7, made['id'], enabled=False)['enabled'] is False
    world.clock['now'] = '2026-12-28T12:00:00Z'
    assert s.run_due() == []
    back = s.update(7, made['id'], enabled=True)
    assert back['next_run_at'] == '2026-12-28T13:00:00Z'                          # from now, not for the time it was off
    assert s.update(7, made['id'], every_minutes=30)['next_run_at'] == '2026-12-28T12:30:00Z'
    with pytest.raises(WorkStoreNotFound):
        s.update(8, made['id'], enabled=False)
    with pytest.raises(WorkStoreNotFound):
        s.run_now(8, made['id'])
    assert s.run_now(7, made['id'])['ran_at'] == '2026-12-28T12:00:00Z'
    with pytest.raises(WorkStoreNotFound):
        s.remove(8, made['id'])
    assert s.remove(7, made['id']) == {'removed': made['id']} and s.list(7) == []


def test_a_schedule_that_is_running_is_not_started_twice(world):
    s = world.schedules
    made = s.add(7, 'asset_reminders', 60)
    s._running.add(made['id'])
    world.clock['now'] = '2026-12-28T11:00:00Z'
    assert s.run_due() == [] and world.calls == []


def test_the_routes_keep_schedules_and_the_default_jobs_run_the_real_chores(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: True)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    posted = []

    class Feed:
        def post(self, *a, **k):
            posted.append(k['key'])

        def items(self, *a):
            return []

        def clear(self, *a):
            pass
    from pgadmin.cdeadmin.user_dashboard import routes as dash
    monkeypatch.setattr(dash, '_feed', lambda app: Feed())
    registry = AssetRegistry(store, clock=lambda: __import__('datetime').datetime(2026, 12, 28, 10, 0, 0, tzinfo=__import__('datetime').timezone.utc))
    licence = next(t for t in registry.list_types() if t['name'] == 'Licence')
    field = next(f['key'] for f in licence['fields'] if f['type'] == 'date')
    registry.create_asset(7, licence['id'], 'Acme seats', {field: '2026-12-31'})
    app = Flask('sched')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = registry
    routes.init_app(app)
    c = app.test_client()
    made = c.post('/cdeadmin/work/schedules', json={'job': 'asset_reminders', 'every_minutes': 60}).get_json()['data']
    assert c.post('/cdeadmin/work/schedules', json={'job': 'asset_reminders', 'every_minutes': 60}).status_code == 400
    ran = c.post('/cdeadmin/work/schedules/%s/run' % made['id']).get_json()['data']
    assert ran['ok'] is True and ran['result'] == '1 posted, 0 cleared' and len(posted) == 1                # the real reminder chore, not a stub
    listing = c.get('/cdeadmin/work/schedules').get_json()['data']
    assert listing['items'][0]['last_result'] == '1 posted, 0 cleared' and 'people_sync' in listing['jobs']
    assert c.put('/cdeadmin/work/schedules/%s' % made['id'], json={'enabled': False}).get_json()['data']['enabled'] is False
    assert c.delete('/cdeadmin/work/schedules/%s' % made['id']).status_code == 200
