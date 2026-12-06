"""The remaining producers of the activity journal (PM-D12): report sends, attachment events, runs the page reports, the daily purge
and the retention setting. Real embedded Firebird journal and design store, like the other journal tests."""
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.design_store import ActivityJournal, DesignStore  # noqa: E402
from pgadmin.cdeadmin.design_store.attachments import AttachmentService  # noqa: E402
from pgadmin.cdeadmin.workspace import activity_hooks  # noqa: E402


@pytest.fixture()
def journal(tmp_path, monkeypatch):
    found = ActivityJournal(db_path=tmp_path / 'activity_journal.fdb')
    monkeypatch.setattr(activity_hooks, '_journal', lambda: found)
    return found


def kinds(journal, user=7):
    return [(row['kind'], row['outcome']) for row in journal.entries(user, newest_first=False)]


# -- report sends ----------------------------------------------------------------------------------------------------
def test_a_report_send_is_recorded_with_its_outcome_and_without_recipients(journal):
    for state in ('delivered', 'failed', 'outcome_unknown'):
        activity_hooks.report_delivered(7, {'state': state, 'channel': 'smtp', 'format': 'csv', 'occurrence_id': 'o-' + state,
                                            'target_summary': {'recipients': ['someone@example.test']}})
    assert kinds(journal) == [('report.send', 'ok'), ('report.send', 'failed'), ('report.send', 'unknown')]
    assert 'someone@example.test' not in repr(journal.entries(7))
    assert {row['attrs']['channel'] for row in journal.entries(7)} == {'smtp'}


def test_a_replayed_or_unfinished_delivery_and_an_unknown_user_write_nothing(journal):
    activity_hooks.report_delivered(7, {'state': 'delivered', 'replayed_request': True, 'channel': 'smtp'})
    activity_hooks.report_delivered(7, {'state': 'delivering', 'channel': 'smtp'})
    activity_hooks.report_delivered(None, {'state': 'delivered', 'channel': 'smtp'})
    activity_hooks.report_delivered(7, 'nonsense')
    assert journal.entries(7) == []


def test_the_delivery_service_notes_each_new_attempt_once(journal):
    from test_cdeadmin_report_delivery import (ENDPOINT_ID, FailingAdapter, MemoryRepository, ReportDeliveryService, SuccessfulAdapter,
                                               request, smtp_profile)
    import copy
    service = ReportDeliveryService({'mail': smtp_profile()}, MemoryRepository(), {'smtp': SuccessfulAdapter()})
    value = request()
    service.deliver(7, ENDPOINT_ID, value)
    service.deliver(7, ENDPOINT_ID, copy.deepcopy(value))                      # a replay is not a second send
    assert kinds(journal) == [('report.send', 'ok')]
    unknown = ReportDeliveryService({'mail': smtp_profile()}, MemoryRepository(), {'smtp': FailingAdapter(True)})
    unknown.deliver(7, ENDPOINT_ID, request())
    assert kinds(journal)[-1] == ('report.send', 'unknown')


# -- attachments -------------------------------------------------------------------------------------------------------
def test_attachment_changes_are_recorded_after_commit_without_title_or_file_name(journal, tmp_path):
    service = AttachmentService(DesignStore(db_path=tmp_path / 'designs.fdb'))
    png = b'\x89PNG\r\n\x1a\n' + b'\x00' * 32
    made = service.add_file('hr.host', 'h1', 'secret-rack-name.png', png, user_id=7, title='Private title')
    service.set_sensitive(made['id'], True, user_id=7)
    service.remove(made['id'], user_id=7)
    link = service.add_link('hr.host', 'h1', 'https://example.test/x', 'A link title', user_id=7)
    service.record_link_check(link['id'], 'reachable', user_id=7)
    assert [kind for kind, _ in kinds(journal)] == ['attachment.added', 'attachment.marked_sensitive', 'attachment.removed',
                                                    'attachment.added', 'attachment.link_checked']
    text = repr(journal.entries(7))
    assert 'secret-rack-name' not in text and 'Private title' not in text and 'example.test' not in text
    assert journal.entries(7)[0]['attrs']['owner_kind'] == 'hr.host'


# -- runs the page reports -----------------------------------------------------------------------------------------------------
def test_only_etl_and_cdc_runs_with_a_known_outcome_are_written(journal):
    assert activity_hooks.reported_run(7, 'etl', 'run-1', 'ok', duration_ms=1200)
    assert activity_hooks.reported_run(7, 'cdc', 'run-2', 'failed')
    for kind, run, outcome in (('sql', 'r', 'ok'), ('etl', '', 'ok'), ('etl', 'r', 'great'), ('etl', 5, 'ok'), (None, 'r', 'ok')):
        assert not activity_hooks.reported_run(7, kind, run, outcome)
    assert not activity_hooks.reported_run(None, 'etl', 'r', 'ok')
    assert kinds(journal) == [('job.etl', 'ok'), ('job.cdc', 'failed')]
    assert journal.entries(7, newest_first=False)[0]['duration_ms'] == 1200


# -- purge and retention ---------------------------------------------------------------------------------------------------------
def test_the_purge_runs_at_most_once_a_day_and_removes_what_is_older_than_the_users_retention(tmp_path):
    from datetime import datetime, timedelta, timezone
    found = ActivityJournal(db_path=tmp_path / 'j.fdb')
    old = datetime.now(timezone.utc) - timedelta(days=40)
    found.record(7, 'query.run', 'sql_editor', occurred_at=old)
    found.record(7, 'query.run', 'sql_editor')
    found.set_retention(7, 30)
    activity_hooks._purge_state['last'] = None
    assert activity_hooks.purge_if_due(found, now=1000.0) == 1
    assert len(found.entries(7)) == 1
    found.record(7, 'query.run', 'sql_editor', occurred_at=old)
    assert activity_hooks.purge_if_due(found, now=1000.0 + 3600) == 0              # an hour later: not due
    assert len(found.entries(7)) == 2
    assert activity_hooks.purge_if_due(found, now=1000.0 + 25 * 3600) == 1         # a day later: due again


def test_a_purge_that_fails_never_raises():
    class Broken:
        def purge(self):
            raise RuntimeError('journal unavailable')
    activity_hooks._purge_state['last'] = None
    assert activity_hooks.purge_if_due(Broken(), now=5.0) == 0


@pytest.fixture()
def api(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=7, username='dalton')
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.design_store import activity_routes
    found = ActivityJournal(db_path=tmp_path / 'activity_journal.fdb')
    monkeypatch.setattr(activity_routes, 'shared_journal', found, raising=False)
    import pgadmin.cdeadmin.design_store.activity_journal as module
    monkeypatch.setattr(module, 'shared_journal', lambda: found)
    monkeypatch.setattr(activity_hooks, '_journal', lambda: found)
    app = Flask('activity')
    activity_routes.init_app(app)
    activity_routes.init_app(app)                                                    # idempotent
    return types.SimpleNamespace(client=app.test_client(), journal=found, user=who)


def test_the_retention_setting_is_the_signed_in_users_own_and_bounded(api):
    c = api.client
    assert c.get('/cdeadmin/activity/retention').get_json()['data'] == {'days': 90, 'maximum': 365}
    assert c.put('/cdeadmin/activity/retention', json={'days': 30}).get_json()['data']['days'] == 30
    for bad in (0, 366, 'x', None, True):
        answer = c.put('/cdeadmin/activity/retention', json={'days': bad})
        assert answer.status_code == 400 and answer.get_json()['success'] == 0
    api.user.id = 8
    assert c.get('/cdeadmin/activity/retention').get_json()['data']['days'] == 90       # another user's is untouched


def test_the_runs_route_writes_only_the_signed_in_users_journal_and_refuses_the_rest(api):
    c = api.client
    assert c.post('/cdeadmin/activity/runs', json={'kind': 'etl', 'run_id': 'r1', 'outcome': 'ok', 'duration_ms': 50}).status_code == 200
    assert c.post('/cdeadmin/activity/runs', json={'kind': 'sql', 'run_id': 'r1', 'outcome': 'ok'}).status_code == 400
    assert c.post('/cdeadmin/activity/runs', json={'kind': 'etl', 'run_id': 'r1', 'outcome': 'bogus'}).status_code == 400
    assert [r['kind'] for r in api.journal.entries(7)] == ['job.etl'] and api.journal.entries(8) == []
