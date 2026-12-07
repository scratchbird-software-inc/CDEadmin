"""Report schedules and event triggers (docs/REPORTING.md section 9): drafts only, relative periods in the zone, a missed run once and late, events matched by
filters, the automatic-send gate, stale drafts listed and never removed. Real embedded Firebird store."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.report_templates.reports import Reports  # noqa: E402
from pgadmin.cdeadmin.report_templates.schedules import ReportScheduler, Schedules, auto_send, next_run, resolve_period  # noqa: E402
from pgadmin.cdeadmin.report_templates.store import ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportTemplates  # noqa: E402
from test_report_templates import template as raw_template  # noqa: E402

T0 = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)      # a Sunday


class Clock:
    def __init__(self):
        self.now = T0

    def __call__(self):
        return self.now


@pytest.fixture()
def world(tmp_path):
    clock = Clock()
    store = ReportTemplates(tmp_path / 'reports.fdb', clock=clock)
    made = store.create(7, 'Weekly', raw_template())
    return store, made, clock, Reports(store)


def generator(reports, made, calls):
    def generate(owner, template_id, params, name):
        calls.append((owner, template_id, params, name))
        return reports.generate(owner, template_id, dict(params, owner='Ann'), lambda s: None, name=name) if False else {'id': 'r-%d' % len(calls), 'revision': 1}
    return generate


def test_relative_periods_are_worked_out_in_the_zone():
    assert resolve_period('last_week', T0, 'UTC') == '2026-11-23 to 2026-11-29'
    assert resolve_period('yesterday', T0, 'UTC') == '2026-12-05 to 2026-12-05'
    assert resolve_period('last_month', T0, 'UTC') == '2026-11-01 to 2026-11-30'
    assert resolve_period('last_7_days', T0, 'UTC') == '2026-11-29 to 2026-12-05'
    assert resolve_period('last_30_days', T0, 'UTC') == '2026-11-06 to 2026-12-05'
    late_night = datetime(2026, 12, 6, 23, 30, tzinfo=timezone.utc)                       # already Monday in Auckland
    assert resolve_period('yesterday', late_night, 'Pacific/Auckland') == '2026-12-06 to 2026-12-06'
    with pytest.raises(ReportStoreError):
        resolve_period('next_week', T0, 'UTC')
    with pytest.raises(ReportStoreError, match='not a time zone'):
        resolve_period('yesterday', T0, 'Mars/Base')


def test_next_run_follows_the_cron_in_the_zone():
    assert next_run('0 7 * * 1', 'UTC', T0) == datetime(2026, 12, 7, 7, 0, tzinfo=timezone.utc)
    assert next_run('0 7 * * 1', 'Europe/Berlin', T0) == datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


def test_a_schedule_is_validated_and_belongs_to_the_person_who_set_it_up(world):
    store, made, clock, _r = world
    s = Schedules(store)
    good = {'kind': 'schedule', 'cron': '0 7 * * 1', 'time_zone': 'UTC', 'parameters': {'period': {'relative': 'last_week'}}}
    made_s = s.create(7, 'Monday', made['id'], good)
    assert made_s['next_run_at'] == '2026-12-07T07:00:00Z' and made_s['enabled'] and made_s['definition']['mode'] == 'draft'
    for bad, text in ((dict(good, cron='* * * *'), 'five cron'), (dict(good, cron='*/5 * * * *'), 'at most every 15'), (dict(good, mode='send'), 'automatic'),
                      (dict(good, parameters={'nope': 'x'}), 'no such parameter'), (dict(good, parameters={'period': {'relative': 'soon'}}), 'relative period'),
                      (dict(good, kind='other'), 'schedule or an event'), (dict(good, time_zone='Mars/Base'), 'not a time zone'), ('x', 'not valid')):
        with pytest.raises(ReportStoreError, match=text) if not 'automatic' in text else pytest.raises(ReportStoreForbidden, match=text):
            s.create(7, 'Bad', made['id'], bad)
    with pytest.raises(ReportStoreError, match='one line'):
        s.create(7, '', made['id'], good)
    with pytest.raises(ReportStoreForbidden):
        s.update(8, made_s['id'], 1, enabled=False)
    with pytest.raises(ReportStoreConflict):
        s.update(7, made_s['id'], 5, enabled=False)
    off = s.update(7, made_s['id'], 1, enabled=False)
    assert off['enabled'] is False and off['next_run_at'] is None and off['revision'] == 2
    on = s.update(7, made_s['id'], 2, enabled=True)
    assert on['next_run_at'] == '2026-12-07T07:00:00Z'
    with pytest.raises(ReportStoreForbidden):
        s.delete(8, made_s['id'], 3)
    s.delete(7, made_s['id'], 3)
    assert s.list() == []


def test_a_due_schedule_runs_once_as_its_owner_and_the_next_time_is_worked_out_from_now(world):
    store, made, clock, reports = world
    s = Schedules(store)
    sched = s.create(7, 'Monday', made['id'], {'kind': 'schedule', 'cron': '0 7 * * 1', 'time_zone': 'UTC', 'parameters': {'period': {'relative': 'last_week'}, 'owner': 'Ann'}})
    calls = []
    gen = generator(reports, made, calls)
    assert s.tick(gen, T0) == [] and calls == []
    clock.now = datetime(2026, 12, 7, 7, 0, 30, tzinfo=timezone.utc)
    ran = s.tick(gen)
    assert len(ran) == 1 and ran[0]['outcome'] == 'ok' and ran[0]['late'] is False and calls[0][0] == 7
    assert calls[0][2] == {'period': '2026-11-30 to 2026-12-06', 'owner': 'Ann'} and calls[0][3] == 'Weekly, scheduled'
    after = s.get(sched['id'])
    assert after['last_outcome'] == 'ok' and after['next_run_at'] == '2026-12-14T07:00:00Z'
    assert s.tick(gen) == []                                                              # not again until next Monday


def test_a_missed_schedule_runs_once_marked_late_not_once_per_missed_time(world):
    store, made, clock, reports = world
    s = Schedules(store)
    sched = s.create(7, 'Daily', made['id'], {'kind': 'schedule', 'cron': '0 7 * * *', 'time_zone': 'UTC', 'parameters': {'period': {'relative': 'yesterday'}}})
    calls = []
    clock.now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)                        # closed for four days
    ran = s.tick(generator(reports, made, calls))
    assert len(ran) == 1 and ran[0]['late'] is True and calls[0][3] == 'Weekly, scheduled (late)' and calls[0][2]['period'] == '2026-12-09 to 2026-12-09'
    assert s.get(sched['id'])['next_run_at'] == '2026-12-11T07:00:00Z' and s.get(sched['id'])['last_outcome'] == 'ok (late)'


def test_a_failure_is_recorded_by_class_name_and_other_schedules_still_run(world):
    store, made, clock, reports = world
    s = Schedules(store)
    a = s.create(7, 'A', made['id'], {'kind': 'schedule', 'cron': '0 7 * * *', 'time_zone': 'UTC'})
    b = s.create(7, 'B', made['id'], {'kind': 'schedule', 'cron': '0 8 * * *', 'time_zone': 'UTC'})
    clock.now = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)

    def gen(owner, tid, params, name):
        if name.startswith('Weekly') and not hasattr(gen, 'done'):
            gen.done = True
            raise RuntimeError('secret value in message')
        return {'id': 'x', 'revision': 1}
    ran = s.tick(gen)
    assert [r['outcome'] for r in ran] == ['failed: RuntimeError', 'ok'] and 'secret' not in str(s.list())
    assert s.get(a['id'])['next_run_at'] == '2026-12-08T07:00:00Z'


def test_events_match_by_filters_and_go_to_the_incident_owner_else_the_project_owner_else_the_trigger_owner(world):
    store, made, clock, reports = world
    s = Schedules(store)
    trig = s.create(7, 'Resolved', made['id'], {'kind': 'event', 'event': 'incident_resolved', 'filters': {'severity': ['high', 'critical']}, 'parameters': {'period': {'relative': 'last_7_days'}}})
    s.create(7, 'Other', made['id'], {'kind': 'event', 'event': 'incident_resolved', 'filters': {'project': 'p2'}})
    assert trig['next_run_at'] is None and s.due(clock.now + timedelta(days=30)) == []
    calls = []
    gen = generator(reports, made, calls)
    assert s.emit('incident_resolved', {'severity': 'low'}, gen) == []
    out = s.emit('incident_resolved', {'severity': 'high', 'project_owner': 9}, gen)
    assert [o['owner_id'] for o in out] == [9] and calls[0][0] == 9
    out = s.emit('incident_resolved', {'severity': 'critical', 'incident_owner': 11, 'project_owner': 9, 'project': 'p2'}, gen)
    assert sorted(o['owner_id'] for o in out) == [11, 11]
    assert s.emit('incident_resolved', {'severity': 'high'}, gen)[0]['owner_id'] == 7
    with pytest.raises(ReportStoreError):
        s.emit('disk_full', {}, gen)
    with pytest.raises(ReportStoreError, match='filtered by'):
        s.create(7, 'Bad', made['id'], {'kind': 'event', 'event': 'incident_resolved', 'filters': {'colour': 'red'}})


def test_sending_after_signoff_needs_the_template_mark_and_the_server_switch_and_is_otherwise_a_draft(world):
    store, made, clock, reports = world
    delivery = {'channel': 'folder', 'formats': ['pdf'], 'folder': 'weekly'}
    base = {'kind': 'schedule', 'cron': '0 7 * * 1', 'time_zone': 'UTC', 'mode': 'send', 'delivery': delivery}
    off = Schedules(store, auto_delivery=False)
    assert off.options()['send_after_signoff']['available'] is False and 'switched off' in off.options()['send_after_signoff']['reason']
    with pytest.raises(ReportStoreForbidden):
        off.create(7, 'S', made['id'], base)
    on = Schedules(store, auto_delivery=True)
    with pytest.raises(ReportStoreForbidden, match='marked for automatic'):
        on.create(7, 'S', made['id'], base)                                               # the template is not marked
    t = raw_template()
    t['automatic_send'] = True
    marked = store.create(7, 'Marked', t)
    with pytest.raises(ReportStoreError, match='Say how'):
        on.create(7, 'S', marked['id'], dict(base, delivery={}))
    assert on.create(7, 'S', marked['id'], base)['definition']['mode'] == 'send'


def test_auto_send_happens_only_when_everything_is_met_and_goes_through_the_normal_send(world):
    store, made, clock, reports = world
    t = raw_template()
    t['automatic_send'] = True
    for b in t['blocks']:
        if b['type'] == 'sign_off':
            b['approvers'] = [{'name': 'Ann', 'role': 'Head'}]
    marked = store.create(7, 'Marked', t)
    on = Schedules(store, auto_delivery=True)
    on.create(7, 'S', marked['id'], {'kind': 'schedule', 'cron': '0 7 * * 1', 'time_zone': 'UTC', 'mode': 'send', 'delivery': {'channel': 'folder', 'formats': ['md'], 'folder': 'w'}})
    r = reports.generate(7, marked['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s: None)
    sent = []

    class Sender:
        def preview(self, report_id, delivery):
            sent.append(('preview', delivery['channel']))
            return {'ok': True, 'digest': 'd1', 'problems': []}

        def send(self, user, report_id, request, *, can_send, request_key):
            sent.append(('send', user, request['digest'], request_key, can_send))
            return {'outcome': 'delivered'}
    assert auto_send(reports, Sender(), on, r['id']) is None and sent == []             # not approved yet
    d = reports.set_status(7, r['id'], 'DRAFT', r['revision'])
    d = reports.edit_part(7, r['id'], d['revision'], next(p for p in d['parts'] if p['kind'] == 'prompt')['key'], {'text': 'x'})
    p = reports.set_status(7, r['id'], 'PENDING', d['revision'])
    reports.sign(8, r['id'], p['revision'], 'approve', can_sign=True, username='ann')
    assert auto_send(reports, Sender(), Schedules(store, auto_delivery=False), r['id']) is None
    assert auto_send(reports, Sender(), on, r['id']) == {'outcome': 'delivered'} and sent[-1][:3] == ('send', 7, 'd1')
    class Blocked(Sender):
        def preview(self, *a):
            return {'ok': False, 'problems': ['blocked']}
    assert auto_send(reports, Blocked(), on, r['id']) == {'sent': False, 'problems': ['blocked']}


def test_unreviewed_scheduled_drafts_are_listed_after_ninety_days_and_never_removed(world):
    store, made, clock, reports = world
    s = Schedules(store)
    old = store.create(7, 'Old', raw_template())
    r = reports.generate(7, old['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s_: None, name='Old, scheduled')
    keep = reports.generate(7, old['id'], {'period': 'Last week', 'owner': 'Ann'}, lambda s_: None, name='Mine by hand')
    assert s.stale_drafts() == []
    later = clock.now + timedelta(days=91)
    found = s.stale_drafts(later)
    assert [f['id'] for f in found] == [r['id']] and keep['id'] not in [f['id'] for f in found]
    assert reports.get(r['id'])['name'] == 'Old, scheduled'                               # still there


def test_the_runner_thread_runs_what_is_due_and_stops(world):
    import threading
    store, made, clock, reports = world

    class Fake:
        def __init__(self):
            self.ticks = threading.Event()

        def tick(self, generate):
            self.ticks.set()
            raise RuntimeError('boom')
    errors = []
    fake = Fake()
    runner = ReportScheduler(fake, None, tick_seconds=0.01, on_error=errors.append)
    runner.start()
    runner.start()
    assert fake.ticks.wait(2)
    runner.stop()
    assert errors and isinstance(errors[0], RuntimeError)


def test_the_runner_does_its_housekeeping_once_a_day_and_survives_a_failure(world):
    import threading
    store, made, clock, reports = world
    calls, done = [], threading.Event()

    class Idle:
        def tick(self, generate):
            pass

    def housekeeping():
        calls.append(1)
        done.set()
        raise RuntimeError('boom')
    errors = []
    runner = ReportScheduler(Idle(), None, tick_seconds=0.01, on_error=errors.append, housekeeping=housekeeping)
    runner.start()
    assert done.wait(2)
    import time
    time.sleep(0.1)
    runner.stop()
    assert calls == [1] and isinstance(errors[0], RuntimeError)
