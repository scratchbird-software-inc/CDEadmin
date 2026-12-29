"""The report routes end to end through Flask (docs/REPORTING.md phases 3 to 6): standard templates, generating, editing, sign-off, downloads, sending, groups,
schedules; permissions refuse before any work. Real embedded Firebird stores."""
import io
import sys
import types
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for entry in (str(ROOT / 'web'), str(ROOT / 'tools/tests')):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from pgadmin.cdeadmin.report_templates.store import ReportTemplates  # noqa: E402
from pgadmin.cdeadmin.report_templates.sources import ReportSources  # noqa: E402


class FakeSmtp:
    sent = []

    def __init__(self, **a):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, u, p):
        pass

    def send_message(self, message, from_addr=None, to_addrs=None):
        FakeSmtp.sent.append((message, to_addrs))
        return {}


@pytest.fixture()
def api(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    held = {'report.template.edit', 'report.template.approve', 'report.send', 'report.signoff'}
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: name in held, has_role=lambda r: True)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.report_templates import routes
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    from pgadmin.cdeadmin.work_store.store import WorkStore
    FakeSmtp.sent = []
    import smtplib
    monkeypatch.setattr(smtplib, 'SMTP_SSL', FakeSmtp)
    app = Flask('reports')
    app.config.update(CDEADMIN_REPORT_EMAIL_ENABLED=True, CDEADMIN_REPORT_FOLDER_ENABLED=True, CDEADMIN_REPORT_FOLDER_ROOT=str(tmp_path / 'out'),
                      CDEADMIN_REPORT_AUTO_DELIVERY=False,
                      CDEADMIN_REPORT_DELIVERY_PROFILES={'mail': {'kind': 'smtp', 'host': 'h.example.test', 'port': 465, 'username': 'u', 'password': 'p', 'sender': 'r@example.test',
                                                                     'use_ssl': True, 'allowed_domains': ['example.test'], 'allowed_recipients': []}})
    app._cdeadmin_report_templates = ReportTemplates(tmp_path / 'reports.fdb')
    app._cdeadmin_asset_registry = AssetRegistry(WorkStore(tmp_path / 'work.fdb'))
    app._cdeadmin_report_sources = lambda uid: ReportSources(assets=lambda source: (['Name', 'Status'], [['db-1', 'ok'], ['db-2', 'warn']]),
                                                            connections=lambda: [{'name': 'Main', 'engine': 'firebird', 'verification_state': 'verified'}])
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), who=who, held=held, app=app)


def call(api, method, path, **kw):
    r = getattr(api.client, method)('/cdeadmin/reports' + path, **kw)
    return r.status_code, (r.get_json() if r.is_json else r.data)


def test_the_standard_templates_are_listed_and_copied_and_a_copy_needs_the_edit_permission(api):
    status, out = call(api, 'get', '/standard')
    assert status == 200 and [i['key'] for i in out['data']['items']][0] == 'incident' and len(out['data']['items']) == 5
    api.held.discard('report.template.edit')
    assert call(api, 'post', '/standard/incident/copy', json={})[0] == 403
    api.held.add('report.template.edit')
    assert call(api, 'post', '/standard/nope/copy', json={})[0] == 404
    status, out = call(api, 'post', '/standard/asset_register/copy', json={'name': 'Our register'})
    assert status == 200 and out['data']['name'] == 'Our register' and out['data']['template']['copied_from']['version'] == 2 and out['data']['status'] == 'WIP'
    tid = out['data']['id']
    status, plan = call(api, 'get', '/templates/%s/update-plan' % tid)
    assert status == 200 and plan['data']['available'] is False
    status, out = call(api, 'post', '/templates/%s/apply-update' % tid, json={'choices': {}, 'expected_revision': 1})
    assert status == 400 and 'newest' in out['errormsg']


def make_report(api):
    status, out = call(api, 'post', '/standard/estate_summary/copy', json={'name': 'Estate'})
    tid = out['data']['id']
    status, out = call(api, 'post', '/items', json={'template_id': tid, 'parameters': {'period': '2026-11-30 to 2026-12-06'}})
    assert status == 200, out
    return tid, out['data']


def test_a_report_is_generated_from_real_sources_edited_and_downloaded_in_every_format(api):
    tid, report = make_report(api)
    assert report['status'] == 'WIP' and report['can_send'] and any(p['kind'] == 'table' for p in report['parts']) and report['name'].startswith('Estate')
    assert call(api, 'post', '/items', json={'template_id': tid, 'parameters': {}})[0] == 400                    # the period is required
    assert call(api, 'get', '/items/nope')[0] == 404
    status, listing = call(api, 'get', '/items')
    assert [i['id'] for i in listing['data']['items']] == [report['id']] and listing['data']['delivery']['email']['enabled'] is True
    prompt = next(p for p in report['parts'] if p['kind'] == 'prompt')
    status, draft = call(api, 'post', '/items/%s/status' % report['id'], json={'to': 'DRAFT', 'expected_revision': report['revision']})
    assert status == 200
    assert call(api, 'post', '/items/%s/parts' % report['id'], json={'action': 'edit', 'key': prompt['key'], 'content': {'text': 'x'}, 'expected_revision': 1})[0] == 409     # a stale revision
    status, out = call(api, 'post', '/items/%s/parts' % report['id'], json={'action': 'edit', 'key': prompt['key'], 'content': {'text': 'Fine.'}, 'expected_revision': draft['data']['revision']})
    assert status == 200 and 'Fine.' in str(out['data']['parts'])
    assert call(api, 'post', '/items/%s/parts' % report['id'], json={'action': 'nope', 'expected_revision': 1})[0] == 400
    for fmt, magic in (('pdf', b'%PDF-'), ('docx', b'PK'), ('odt', b'PK'), ('xlsx', b'PK'), ('csv', b'PK'), ('md', b'> **'), ('html', b'<')):
        r = api.client.get('/cdeadmin/reports/items/%s/download/%s' % (report['id'], fmt))
        assert r.status_code == 200 or fmt in ('pdf',) and r.status_code == 200, (fmt, r.data[:80])
        assert r.data.startswith(magic) or r.data.lstrip().startswith(magic) or fmt == 'html', fmt
        assert 'attachment' in r.headers['Content-Disposition']
    assert api.client.get('/cdeadmin/reports/items/%s/download/exe' % report['id']).status_code == 400


def test_review_sign_off_and_send_through_the_routes_with_the_permissions_checked(api):
    tid, report = make_report(api)
    rid = report['id']
    prompt = [p for p in report['parts'] if p['kind'] == 'prompt']
    rev = report['revision']
    status, out = call(api, 'post', '/items/%s/status' % rid, json={'to': 'DRAFT', 'expected_revision': rev})
    rev = out['data']['revision']
    for p in prompt:
        status, out = call(api, 'post', '/items/%s/parts' % rid, json={'action': 'edit', 'key': p['key'], 'content': {'text': 'Done.'}, 'expected_revision': rev})
        rev = out['data']['revision']
    request = {'channel': 'folder', 'formats': ['md'], 'folder': 'estate'}
    status, review = call(api, 'post', '/items/%s/send/preview' % rid, json=request)
    assert status == 200 and review['data']['ok'] is False and 'names approvers' in review['data']['problems'][0]          # the standard copy names a reviewer
    status, out = call(api, 'post', '/items/%s/status' % rid, json={'to': 'PENDING', 'expected_revision': rev})
    rev = out['data']['revision']
    api.held.discard('report.signoff')
    assert call(api, 'post', '/items/%s/sign' % rid, json={'decision': 'approve', 'expected_revision': rev})[0] == 403
    api.held.add('report.signoff')
    assert call(api, 'post', '/items/%s/sign' % rid, json={'decision': 'approve', 'expected_revision': rev})[0] == 403         # the author does not approve their own report
    api.who.id = 8
    status, out = call(api, 'post', '/items/%s/sign' % rid, json={'decision': 'approve', 'expected_revision': rev})
    api.who.id = 7
    assert status == 200 and out['data']['status'] == 'APPROVED' and out['data']['auto_send'] is None
    status, review = call(api, 'post', '/items/%s/send/preview' % rid, json=request)
    assert review['data']['ok'] is True
    body = dict(request, digest=review['data']['digest'], request_key='route-send-0001')
    api.held.discard('report.send')
    assert call(api, 'post', '/items/%s/send' % rid, json=body)[0] == 403
    api.held.add('report.send')
    status, sent = call(api, 'post', '/items/%s/send' % rid, json=body)
    assert status == 200 and sent['data']['outcome'] == 'delivered' and sent['data']['detail']['folder_files'][0].endswith('.md')
    assert call(api, 'post', '/items/%s/send' % rid, json=body)[1]['data']['replayed'] is True
    status, log = call(api, 'get', '/items/%s/sends' % rid)
    assert len(log['data']['items']) == 1
    assert call(api, 'post', '/sends/%s/confirm' % sent['data']['id'], json={'delivered': True})[0] == 400          # only an unknown outcome is confirmed
    mail = dict(request='x')
    status, review = call(api, 'post', '/items/%s/send/preview' % rid, json={'channel': 'email', 'to': ['ann@example.test'], 'formats': ['pdf']})
    status, sent = call(api, 'post', '/items/%s/send' % rid, json={'channel': 'email', 'to': ['ann@example.test'], 'formats': ['pdf'], 'digest': review['data']['digest'], 'request_key': 'route-mail-0001'})
    assert status == 200 and sent['data']['outcome'] == 'delivered' and FakeSmtp.sent[0][1] == ['ann@example.test']


def test_groups_and_schedules_are_managed_through_the_routes_and_need_the_send_permission(api):
    api.held.discard('report.send')
    assert call(api, 'post', '/groups', json={'name': 'Mgmt', 'addresses': ['a@example.test']})[0] == 403
    api.held.add('report.send')
    status, out = call(api, 'post', '/groups', json={'name': 'Mgmt', 'addresses': ['a@example.test']})
    assert status == 200 and out['data']['addresses'] == ['a@example.test']
    status, out = call(api, 'get', '/delivery')
    assert [g['name'] for g in out['data']['groups']] == ['Mgmt'] and out['data']['folder']['enabled'] and out['data']['schedules']['send_after_signoff']['available'] is False
    assert call(api, 'delete', '/groups/Mgmt')[0] == 200 and call(api, 'delete', '/groups/Mgmt')[0] == 404
    status, out = call(api, 'post', '/standard/estate_summary/copy', json={'name': 'Sched'})
    tid = out['data']['id']
    definition = {'kind': 'schedule', 'cron': '0 7 * * 1', 'time_zone': 'UTC', 'parameters': {'period': {'relative': 'last_week'}}}
    status, made = call(api, 'post', '/schedules', json={'name': 'Monday', 'template_id': tid, 'definition': definition})
    assert status == 200 and made['data']['enabled']
    status, listing = call(api, 'get', '/schedules')
    assert [s['name'] for s in listing['data']['items']] == ['Monday'] and listing['data']['stale'] == []
    status, ran = call(api, 'post', '/schedules/%s/run' % made['data']['id'])
    assert status == 200 and ran['data']['outcome'] == 'ok' and ran['data']['report_id']
    status, items = call(api, 'get', '/items')
    assert items['data']['items'][0]['name'].endswith('scheduled') and items['data']['items'][0]['status'] == 'WIP'          # a draft only: nothing was sent
    assert FakeSmtp.sent == []
    status, upd = call(api, 'put', '/schedules/%s' % made['data']['id'], json={'enabled': False, 'expected_revision': 99})
    assert status == 409
    status, upd = call(api, 'put', '/schedules/%s' % made['data']['id'], json={'enabled': False, 'expected_revision': ran['data'] and 2})
    assert status == 200 and upd['data']['enabled'] is False
    assert call(api, 'delete', '/schedules/%s?expected_revision=3' % made['data']['id'])[0] == 200
    api.held.discard('report.send')
    assert call(api, 'post', '/schedules', json={'name': 'x', 'template_id': tid, 'definition': definition})[0] == 403


def test_templates_go_to_git_and_back_and_recipients_are_approved_only_with_the_permission(api, tmp_path):
    import shutil
    api.app._cdeadmin_report_git_root = tmp_path / 'git'
    status, out = call(api, 'post', '/standard/asset_register/copy', json={'name': 'Register'})
    tid = out['data']['id']
    if shutil.which('git'):
        status, saved = call(api, 'post', '/templates/%s/git' % tid, json={})
        assert status == 200 and saved['data']['state'] == 'committed'
        status, hist = call(api, 'get', '/templates/%s/git' % tid)
        assert len(hist['data']['items']) == 1
        status, loaded = call(api, 'post', '/templates/%s/git/load' % tid, json={'commit': hist['data']['items'][0]['commit'], 'name': 'From Git'})
        assert status == 200 and loaded['data']['name'] == 'From Git' and loaded['data']['status'] == 'WIP'
        api.held.discard('report.template.edit')
        assert call(api, 'post', '/templates/%s/git' % tid, json={})[0] == 403
        api.held.add('report.template.edit')
    assert call(api, 'post', '/recipients', json={'kind': 'domain', 'value': 'partner.test'})[0] == 403
    api.held.add('report.recipients.approve')
    status, out = call(api, 'post', '/recipients', json={'kind': 'domain', 'value': 'partner.test'})
    assert status == 200 and out['data']['domains'] == ['partner.test']
    assert call(api, 'post', '/recipients', json={'kind': 'domain', 'value': 'bad'})[0] == 400
    status, out = call(api, 'get', '/recipients')
    assert out['data']['can_approve'] is True and out['data']['domains'] == ['partner.test']
    assert call(api, 'delete', '/recipients?kind=domain&value=partner.test')[0] == 200
    assert call(api, 'delete', '/recipients?kind=domain&value=partner.test')[0] == 404
    api.held.discard('report.recipients.approve')
    assert call(api, 'delete', '/recipients?kind=domain&value=x.test')[0] == 403


def test_resolving_an_incident_over_the_routes_makes_a_draft_incident_report_for_each_matching_trigger(api, tmp_path):
    from pgadmin.cdeadmin.report_templates.sources import incidents_adapter
    from pgadmin.cdeadmin.work_store import routes as work_routes
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    from pgadmin.cdeadmin.work_store.store import WorkStore

    app = api.app
    app._cdeadmin_incidents = Incidents(WorkStore(tmp_path / 'incidents.fdb'), on_resolved=lambda i: app._cdeadmin_incident_resolved(i))
    app._cdeadmin_report_sources = lambda uid: ReportSources(incidents=incidents_adapter(app._cdeadmin_incidents, uid))
    work_routes.init_app(app)
    status, out = call(api, 'post', '/standard/incident/copy', json={'name': 'Post-incident'})
    tid = out['data']['id']
    for name, severity in (('High ones', ['high']), ('Low ones', ['low'])):
        status, made = call(api, 'post', '/schedules', json={'name': name, 'template_id': tid, 'definition': {'kind': 'event', 'event': 'incident_resolved', 'filters': {'severity': severity}, 'parameters': {}}})
        assert status == 200, made
    work = app.test_client()
    started = work.post('/cdeadmin/work/incidents', json={'title': 'Orders down', 'severity': 'high', 'project': 'p1'}).get_json()['data']
    assert work.post('/cdeadmin/work/incidents/%s/notes' % started['id'], json={'text': 'Disk replaced'}).status_code == 200
    assert work.post('/cdeadmin/work/incidents/%s/notes' % started['id'], json={'text': 'DELETE FROM orders'}).status_code == 400
    mitigated = work.post('/cdeadmin/work/incidents/%s/state' % started['id'], json={'state': 'mitigated', 'version': started['version']})
    assert mitigated.status_code == 409                                                               # the note changed it since it was read
    resolved = work.post('/cdeadmin/work/incidents/%s/state' % started['id'], json={'state': 'resolved'}).get_json()['data']
    assert resolved['state'] == 'resolved' and [t['outcome'] for t in resolved['triggers']] == ['ok']       # only the trigger for high severity ran
    status, items = call(api, 'get', '/items')
    assert [i['name'] for i in items['data']['items']] == ['Post-incident, scheduled']
    status, report = call(api, 'get', '/items/%s' % items['data']['items'][0]['id'])
    text = str(report['data']['parts'])
    assert started['id'] in str(report['data']) and 'Disk replaced' in text and 'Incident record' in text
    assert work.get('/cdeadmin/work/incidents?state=open').get_json()['data']['items'] == []


def test_a_workbook_sheet_is_read_for_the_designer_only_with_the_edit_permission_and_nothing_is_stored(api):
    import base64

    from pgadmin.cdeadmin.results.renderers import export_xlsx
    book = export_xlsx({'schema': {'columns': [{'name': 'Server'}, {'name': 'Owner'}]}}, [{'Server': 'alpha', 'Owner': 'Ann'}])
    body = {'workbook': base64.b64encode(book).decode(), 'filename': 'estate.xlsx', 'taken': ['sheet1']}
    status, out = call(api, 'post', '/templates/import-workbook', json=body)
    assert status == 200 and out['data']['imported']['rows'] == [['alpha', 'Ann']] and out['data']['sheets']
    assert call(api, 'post', '/templates/import-workbook', json=dict(body, workbook='!!!'))[0] == 400
    assert call(api, 'post', '/templates/import-workbook', json=dict(body, sheet='Nope'))[0] == 400
    api.held.discard('report.template.edit')
    assert call(api, 'post', '/templates/import-workbook', json=body)[0] == 403
    assert call(api, 'get', '/templates')[1]['data']['items'] == []


def test_the_incident_screens_report_button_makes_one_draft_from_the_standard_template_and_needs_the_edit_permission_for_the_first_copy(api, tmp_path):
    from pgadmin.cdeadmin.report_templates.sources import incidents_adapter
    from pgadmin.cdeadmin.work_store import routes as work_routes
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    from pgadmin.cdeadmin.work_store.store import WorkStore

    app = api.app
    app._cdeadmin_incidents = Incidents(WorkStore(tmp_path / 'incidents.fdb'))
    app._cdeadmin_report_sources = lambda uid: ReportSources(incidents=incidents_adapter(app._cdeadmin_incidents, uid))
    work_routes.init_app(app)
    work = app.test_client()
    started = work.post('/cdeadmin/work/incidents', json={'title': 'Orders down', 'severity': 'high'}).get_json()['data']
    work.post('/cdeadmin/work/incidents/%s/notes' % started['id'], json={'text': 'Disk replaced'})
    api.held.discard('report.template.edit')
    assert work.post('/cdeadmin/work/incidents/%s/report' % started['id']).status_code == 403       # no template yet and no right to copy one
    api.held.add('report.template.edit')
    first = work.post('/cdeadmin/work/incidents/%s/report' % started['id'])
    assert first.status_code == 200 and first.get_json()['data']['report_id']
    again = work.post('/cdeadmin/work/incidents/%s/report' % started['id'])
    assert again.status_code == 200
    status, templates = call(api, 'get', '/templates')
    assert [t['name'] for t in templates['data']['items']] == ['Incident report']                    # copied once, then reused
    status, report = call(api, 'get', '/items/%s' % first.get_json()['data']['report_id'])
    assert 'Disk replaced' in str(report['data']['parts'])


def test_another_persons_report_is_not_listed_opened_changed_or_downloaded_but_an_approver_and_an_administrator_can_read_it(api):
    """Audit 2026-12-28 (rp-reports-not-owner-scoped): a report belongs to the person who generated it, plus the people named to sign it and Administrators."""
    tid, report = make_report(api)
    rid = report['id']
    api.who.has_role = lambda role: False                                   # an ordinary person from here on
    api.who.id, api.who.username = 8, 'someone_else'
    assert call(api, 'get', '/items')[1]['data']['items'] == []
    for method, path, kw in (('get', '/items/%s' % rid, {}), ('get', '/items/%s/events' % rid, {}), ('get', '/items/%s/sends' % rid, {}),
                             ('post', '/items/%s/send/preview' % rid, {'json': {}}), ('post', '/items/%s/rename' % rid, {'json': {'name': 'x', 'expected_revision': 1}}),
                             ('post', '/items/%s/status' % rid, {'json': {'to': 'DRAFT', 'expected_revision': 1}}), ('post', '/items/%s/regenerate' % rid, {'json': {'expected_revision': 1}}),
                             ('post', '/items/%s/parts' % rid, {'json': {'action': 'edit', 'key': 'k', 'expected_revision': 1}}), ('delete', '/items/%s' % rid, {})):
        assert call(api, method, path, **kw)[0] == 404, (method, path)       # not revealed
    assert api.client.get('/cdeadmin/reports/items/%s/download/md' % rid).status_code == 404
    api.who.id, api.who.username = 7, 'dalton'                                # the owner
    assert call(api, 'get', '/items/%s' % rid)[0] == 200 and len(call(api, 'get', '/items')[1]['data']['items']) == 1
    api.who.has_role = lambda role: True                                      # an Administrator
    api.who.id, api.who.username = 9, 'admin'
    assert call(api, 'get', '/items/%s' % rid)[0] == 200


def test_the_report_sources_import_the_analytics_cache_engine_that_exists():
    """The Analytics display source imported ``bi_jobs.cache``, which does not exist, and the failure was swallowed (audit rp-analytics-source-import-wrong-module)."""
    import importlib
    assert importlib.import_module('pgadmin.cdeadmin.bi_jobs.cache_engine').CacheEngine
    assert 'bi_jobs.cache import' not in (ROOT / 'web/pgadmin/cdeadmin/report_templates/report_routes.py').read_text(encoding='utf-8')
