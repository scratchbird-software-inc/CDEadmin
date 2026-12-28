"""The incident record's remaining capabilities (docs/PROJECT_MANAGER.md section 8): an acknowledged alert starts an incident, the owner's activity joins its timeline,
follow-up actions and work items, runbooks on alerts, the on-call rota, the handover log, and the dashboard tiles. Real embedded Firebird stores."""

from __future__ import annotations

import sys
import types
from datetime import date, datetime, timedelta, timezone

import pytest

from pgadmin.cdeadmin.design_store.activity_journal import ActivityJournal
from pgadmin.cdeadmin.work_store.incidents import Incidents
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.support import Handover, OnCall, Runbooks, alert_type
from pgadmin.cdeadmin.work_store.work_items import WorkItems


@pytest.fixture
def store(tmp_path):
    work = WorkStore(tmp_path / 'work.fdb')
    try:
        work.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return work


def stamp(moment):
    return moment.strftime('%Y-%m-%dT%H:%M:%SZ')


def test_an_acknowledged_alert_starts_one_incident_and_the_same_alert_is_not_started_twice(store):
    inc = Incidents(store)
    first = inc.from_alert(7, 'health:service:db/disk', 'db/disk is CRITICAL', severity='critical', server_id=3)
    again = inc.from_alert(7, 'health:service:db/disk', 'db/disk is CRITICAL')
    assert first['created'] is True and first['state'] == 'acknowledged' and first['origin'] == 'alert' and first['server_id'] == 3
    assert again['created'] is False and again['id'] == first['id']
    inc.set_state(7, first['id'], 'resolved')
    assert inc.from_alert(7, 'health:service:db/disk', 'db/disk is CRITICAL again')['created'] is True      # a resolved one is closed; a recurrence is new
    assert inc.from_alert(8, 'health:service:db/disk', 'db/disk is CRITICAL')['created'] is True              # incidents are each person's own
    with pytest.raises(WorkStoreError, match='alert reference is needed'):
        inc.from_alert(7, '', 'x')


def test_the_owners_activity_in_the_incident_window_joins_its_timeline_and_an_earlier_start_brings_earlier_activity_in(store, tmp_path):
    journal = ActivityJournal(db_path=str(tmp_path / 'journal.fdb'))
    now = datetime.now(timezone.utc).replace(microsecond=0)
    journal.record(7, 'operation.applied', 'native operations', summary='Added an index', occurred_at=now - timedelta(minutes=50))
    journal.record(7, 'query.run', 'workspace', summary='SELECT', occurred_at=now - timedelta(minutes=5))
    journal.record(7, 'query.run', 'workspace', summary='Elsewhere', occurred_at=now - timedelta(hours=3))
    journal.record(8, 'query.run', 'workspace', summary='Another person', occurred_at=now - timedelta(minutes=5))
    inc = Incidents(store, journal=journal)
    made = inc.start(7, 'Orders slow', started_at=stamp(now - timedelta(minutes=30)))
    activity = inc.get(7, made['id'])['activity']
    assert [a['summary'] for a in activity] == ['SELECT'] and all('statement' not in a for a in activity)         # the owner's, inside the window, no text of a statement
    moved = inc.move_start(7, made['id'], stamp(now - timedelta(minutes=60)))
    assert [a['summary'] for a in moved['activity']][:2] == ['Added an index', 'SELECT'] and moved['started_at'] == stamp(now - timedelta(minutes=60))
    assert any('Start moved earlier' in e['text'] for e in moved['timeline'])
    with pytest.raises(WorkStoreError, match='only be moved earlier'):
        inc.move_start(7, made['id'], stamp(now - timedelta(minutes=10)))
    with pytest.raises(WorkStoreNotFound):
        inc.get(8, made['id'])
    broken = Incidents(store, journal=types.SimpleNamespace(share=lambda *a: 1 / 0, shared_entries=lambda *a: 1 / 0))
    assert broken.get(7, made['id'])['activity'] == [] and broken.add_note(7, made['id'], 'Still works')['timeline'][-1]['text'] == 'Still works'


def test_work_items_follow_ups_and_what_is_overdue(store):
    inc, items = Incidents(store), WorkItems(store)
    made = inc.start(7, 'Disk full')
    today = date.today()
    late = items.follow_up(7, made['id'], 'Add disk alerts', assignee='Ann', due_on=(today - timedelta(days=2)).isoformat())
    soon = items.follow_up(7, made['id'], 'Review capacity', due_on=(today + timedelta(days=2)).isoformat())
    items.follow_up(7, made['id'], 'Someday', due_on=(today + timedelta(days=30)).isoformat())
    assert late['kind'] == 'follow_up' and late['link_kind'] == 'incident' and late['overdue'] is True and soon['overdue'] is False
    assert [i['title'] for i in items.list(7, link_kind='incident', link_id=made['id'])][:2] == ['Add disk alerts', 'Review capacity']
    assert items.attention(7)['overdue'] == 1 and items.attention(7)['due_soon'] == 1
    done = items.update(7, late['id'], version=1, status='done')
    assert done['completed_at'] and done['overdue'] is False and items.attention(7)['overdue'] == 0
    with pytest.raises(WorkStoreConflict):
        items.update(7, late['id'], version=1, title='Stale')
    with pytest.raises(WorkStoreNotFound):
        items.follow_up(8, made['id'], 'Not yours')
    with pytest.raises(WorkStoreError, match='both what it is to'):
        items.create(7, 'x', link_kind='incident')
    with pytest.raises(WorkStoreError, match='SQL text or a credential'):
        items.create(7, 'DROP TABLE orders')
    with pytest.raises(WorkStoreError, match='2026-12-31'):
        items.create(7, 'x', due_on='soon')
    assert items.delete(7, soon['id'], version=1) == {'deleted': soon['id']} and len(items.list(7)) == 2


def test_runbooks_are_linked_not_copied_the_first_is_the_default_and_an_incident_finds_them_by_alert_connection_and_asset(store):
    books, inc = Runbooks(store), Incidents(store)
    assert alert_type('health:service:db/disk') == 'health:service' and alert_type('alert') == 'alert'
    a = books.link(7, 'alert_type', 'health:service', 'p1', 'rb-disk', 'Disk full')
    b = books.link(7, 'alert_type', 'health:service', 'p1', 'rb-generic', 'Generic service')
    c = books.link(7, 'connection', '3', 'p1', 'rb-db3', 'Database 3')
    books.link(7, 'asset', 'Other asset', 'p1', 'rb-other', 'Not this one')
    assert a['is_default'] is True and b['is_default'] is False
    with pytest.raises(WorkStoreError, match='already linked'):
        books.link(7, 'alert_type', 'health:service', 'p1', 'rb-disk', 'Disk full')
    made = inc.from_alert(7, 'health:service:db/disk', 'Disk', server_id=3)
    assert [r['title'] for r in books.for_incident(7, made)] == ['Database 3', 'Disk full', 'Generic service']      # each target's default first (by title), then the others
    books.link(7, 'alert_type', 'health:service', 'p1', 'rb-new', 'New default', default=True)
    assert [r['title'] for r in books.for_incident(7, made)][:2] == ['Database 3', 'New default'] and [r['is_default'] for r in books.list(7) if r['target'] == 'health:service'].count(True) == 1
    books.unlink(7, c['id'])
    assert 'Database 3' not in [r['title'] for r in books.for_incident(7, made)]
    assert books.for_incident(8, made) == []
    with pytest.raises(WorkStoreNotFound):
        books.unlink(8, a['id'])
    with pytest.raises(WorkStoreError, match='linked to one of'):
        books.link(7, 'colour', 'x', 'p', 'a', 't')


def test_the_on_call_rota_has_one_answer_for_now_and_the_handover_shows_what_the_incoming_person_needs(store):
    rota, log, inc = OnCall(store), Handover(store), Incidents(store)
    rota.add_shift(7, 'Ann', '2026-12-28T08:00:00Z', '2026-12-28T16:00:00Z')
    rota.add_shift(7, 'Bob', '2026-12-28T16:00:00Z', '2026-12-29T00:00:00Z', 'Night')
    with pytest.raises(WorkStoreError, match='overlaps the shift of Bob'):
        rota.add_shift(7, 'Cy', '2026-12-28T20:00:00Z', '2026-12-28T22:00:00Z')
    with pytest.raises(WorkStoreError, match='end after it'):
        rota.add_shift(7, 'Cy', '2026-12-28T10:00:00Z', '2026-12-28T09:00:00Z')
    mid = rota.now(7, '2026-12-28T17:00:00Z')
    assert mid['person'] == 'Bob' and mid['until'] == '2026-12-29T00:00:00Z' and mid['next'] is None
    assert rota.now(7, '2026-12-28T07:00:00Z')['person'] is None and rota.now(7, '2026-12-28T07:00:00Z')['next']['person'] == 'Ann'      # nobody on call is said, not guessed
    assert rota.now(8, '2026-12-28T17:00:00Z')['person'] is None
    made = inc.start(7, 'Orders down', severity='high')
    log.write(7, 'Ann', 'Disk replaced on db-1', still_open='Orders incident is open', next_person='Do not restart the replica')
    with pytest.raises(WorkStoreError, match='Write what happened'):
        log.write(7, 'Ann', '')
    with pytest.raises(WorkStoreError, match='SQL text or a credential'):
        log.write(7, 'Ann', 'password = hunter2')
    seen = log.for_incoming(7, inc, rota)
    assert seen['entries'][0]['next_person'] == 'Do not restart the replica' and [i['id'] for i in seen['open_incidents']] == [made['id']]
    assert log.for_incoming(8, inc, rota)['entries'] == []
    shifts = rota.shifts(7, since='2026-12-28T17:00:00Z')
    rota.remove_shift(7, shifts[0]['id'])
    with pytest.raises(WorkStoreNotFound):
        rota.remove_shift(7, shifts[0]['id'])


def test_the_dashboard_tiles_show_the_incident_record_and_say_when_there_is_no_rota(store):
    from pgadmin.cdeadmin.user_dashboard.summary import build_summary
    from pgadmin.cdeadmin.user_dashboard.tiles import incidents_status_view, on_call_status_view
    from pgadmin.cdeadmin.work_store import routes
    app = types.SimpleNamespace(_cdeadmin_incidents=Incidents(store))
    inc = app._cdeadmin_incidents
    inc.start(7, 'Minor', severity='low')
    inc.start(7, 'Major', severity='critical')
    WorkItems(store).create(7, 'Overdue', due_on=(date.today() - timedelta(days=1)).isoformat())
    summary = routes.dashboard_summary(app, 7)
    assert summary['incidents']['open'] == 2 and [i['title'] for i in summary['incidents']['items']] == ['Major', 'Minor'] and summary['incidents']['follow_ups']['overdue'] == 1
    assert summary['on_call']['person'] is None
    cs = types.SimpleNamespace(summary=lambda uid: {}, attention_items=lambda uid: [])
    tiles = build_summary(user={'name': 'a'}, user_id=7, connection_state=cs, work=lambda: summary)['tiles']
    assert tiles['incidents']['status'] == 'ok' and tiles['incidents']['data']['open'] == 2
    assert tiles['on_call']['status'] == 'unavailable' and 'No on-call rota' in tiles['on_call']['reason']
    assert build_summary(user={'name': 'a'}, user_id=7, connection_state=cs)['tiles']['incidents']['status'] == 'unavailable'
    assert build_summary(user={'name': 'a'}, user_id=7, connection_state=cs, work=lambda: 1 / 0)['tiles']['incidents']['reason'] == "The Project Manager's record could not be read."
    locked = incidents_status_view(summary['incidents'])
    assert locked['worst'] == 'critical' and locked['items'] == [] and 'Major' not in str(locked)                 # a locked screen never shows a title
    assert on_call_status_view({'person': 'Ann'}) == {'covered': True, 'person': None, 'hidden': True}


@pytest.fixture()
def api(store, monkeypatch):
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: True)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    app = Flask('support')
    app._cdeadmin_incidents = Incidents(store)
    routes.init_app(app)
    return types.SimpleNamespace(app=app, client=app.test_client(), routes=routes)


def test_the_routes_start_from_an_alert_link_runbooks_make_follow_ups_and_keep_the_rota(api):
    c = api.client
    started = c.post('/cdeadmin/work/incidents/from-alert', json={'alert': 'health:host:gw', 'title': 'gw is DOWN', 'severity': 'critical'}).get_json()['data']
    assert started['created'] is True and c.post('/cdeadmin/work/incidents/from-alert', json={'alert': 'health:host:gw', 'title': 'gw'}).get_json()['data']['created'] is False
    assert c.post('/cdeadmin/work/runbooks', json={'target_kind': 'alert_type', 'target': 'health:host', 'project_id': 'p1', 'asset_id': 'rb', 'title': 'Host down'}).status_code == 200
    item = c.post('/cdeadmin/work/incidents/%s/follow-ups' % started['id'], json={'title': 'Add a second gateway', 'assignee': 'Ann', 'due_on': '2026-12-31'}).get_json()['data']
    detail = c.get('/cdeadmin/work/incidents/%s' % started['id']).get_json()['data']
    assert [r['title'] for r in detail['runbooks']] == ['Host down'] and [f['id'] for f in detail['follow_ups']] == [item['id']] and detail['activity'] == []
    assert c.put('/cdeadmin/work/items/%s' % item['id'], json={'version': 1, 'status': 'done'}).get_json()['data']['status'] == 'done'
    assert c.put('/cdeadmin/work/items/%s' % item['id'], json={'version': 1, 'status': 'open'}).status_code == 409
    assert c.get('/cdeadmin/work/items?status=open').get_json()['data']['items'] == []
    assert c.post('/cdeadmin/work/incidents/%s/start' % started['id'], json={'started_at': '2099-01-01T00:00:00Z'}).status_code == 400
    assert c.post('/cdeadmin/work/on-call/shifts', json={'person': 'Ann', 'starts_at': '2026-12-28T08:00:00Z', 'ends_at': '2026-12-28T16:00:00Z'}).status_code == 200
    assert c.post('/cdeadmin/work/on-call/shifts', json={'person': 'Bob', 'starts_at': '2026-12-28T10:00:00Z', 'ends_at': '2026-12-28T12:00:00Z'}).status_code == 400
    assert c.get('/cdeadmin/work/on-call').get_json()['data']['shifts'] is not None
    assert c.post('/cdeadmin/work/handover', json={'author': 'Ann', 'happened': 'Quiet shift'}).status_code == 200
    assert [e['author'] for e in c.get('/cdeadmin/work/handover').get_json()['data']['entries']] == ['Ann']
    assert c.post('/cdeadmin/work/incidents/%s/report' % started['id']).status_code == 400                            # Reporting is not in this application
    assert api.routes.incident_alert_acknowledged(api.app, 7, 'health:host:gw', 'gw')['created'] is False
    broken = types.SimpleNamespace(logger=types.SimpleNamespace(warning=lambda *a: None), _cdeadmin_incidents=types.SimpleNamespace(from_alert=lambda *a, **k: 1 / 0))
    assert api.routes.incident_alert_acknowledged(broken, 7, 'x:y', 't') is None            # never raises into an alert source


def test_assets_incidents_and_work_items_can_carry_attachments_but_only_your_own(api, store):
    from pgadmin.cdeadmin import attachments_api
    for kind in ('pm.asset', 'pm.incident', 'pm.work_item'):
        assert kind in attachments_api.OWNERS
    c = api.client
    mine = c.post('/cdeadmin/work/incidents', json={'title': 'Disk full'}).get_json()['data']
    item = c.post('/cdeadmin/work/items', json={'title': 'Replace the disk'}).get_json()['data']
    import flask_security
    assert attachments_api.OWNERS['pm.incident']['exists'](mine['id']) is True
    assert attachments_api.OWNERS['pm.work_item']['exists'](item['id']) is True
    assert attachments_api.OWNERS['pm.incident']['exists']('nope') is False
    flask_security.current_user.id = 8                                                     # another person: it reads as absent
    assert attachments_api.OWNERS['pm.incident']['exists'](mine['id']) is False
    assert attachments_api.OWNERS['pm.work_item']['exists'](item['id']) is False
