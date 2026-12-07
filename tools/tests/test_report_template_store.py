"""The report template store (RP-TPL-11, RP-TPL-13, RP-D13, RP-D19) on a real embedded Firebird file. Run with the Firebird runtime selected."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.report_templates.model import TemplateError  # noqa: E402
from pgadmin.cdeadmin.report_templates.store import (ReportStoreConflict, ReportStoreError, ReportStoreForbidden, ReportStoreNotFound,  # noqa: E402
                                                     ReportTemplates)

BLOCKS = [{'type': 'heading', 'level': 1, 'text': [{'field': 'meta:title'}]}, {'type': 'text', 'content': 'Body'}]


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        self.now += timedelta(seconds=1)
        return self.now


@pytest.fixture()
def store(tmp_path):
    return ReportTemplates(tmp_path / 'reports.fdb', clock=Clock())


def content(name='Incident report', **over):
    return {'name': name, 'blocks': BLOCKS, **over}


def test_a_new_template_is_wip_version_one_owned_by_the_caller_and_named_once(store):
    made = store.create(7, 'Incident report')
    assert (made['status'], made['version'], made['revision'], made['owner_id']) == ('WIP', 1, 1, 7)
    assert made['template']['blocks'][0]['type'] == 'heading' and made['versions'] == []
    with pytest.raises(ReportStoreConflict, match='already exists'):
        store.create(8, 'incident REPORT')
    assert [t['name'] for t in store.list()] == ['Incident report']
    with pytest.raises(ReportStoreNotFound):
        store.get('11111111-1111-4111-8111-111111111111')
    with pytest.raises(ReportStoreError):
        store.create(True, 'x')


def test_saving_changes_the_revision_and_a_stale_save_is_refused_with_the_current_one(store):
    made = store.create(7, 'T')
    saved = store.update(7, made['id'], content('T', description='first'), made['revision'])
    assert saved['revision'] == 2 and saved['template']['description'] == 'first' and saved['version'] == 1
    with pytest.raises(ReportStoreConflict, match='now revision 2'):
        store.update(8, made['id'], content('T', description='second'), made['revision'])
    again = store.update(7, made['id'], saved['template'], saved['revision'])
    assert again['revision'] == 2                                                         # no change, no new revision
    with pytest.raises(TemplateError):
        store.update(7, made['id'], {'name': ''}, again['revision'])
    renamed = store.update(7, made['id'], content('Renamed'), again['revision'])
    assert renamed['name'] == 'Renamed'
    other = store.create(7, 'Taken')
    with pytest.raises(ReportStoreConflict, match='already exists'):
        store.update(7, other['id'], content('renamed'), other['revision'])


def test_status_moves_one_step_and_only_approval_needs_the_permission_and_a_second_person(store):
    t = store.create(7, 'T')
    with pytest.raises(ReportStoreError, match='cannot go from WIP to APPROVED'):
        store.set_status(7, t['id'], 'APPROVED', t['revision'], can_approve=True)
    t = store.set_status(7, t['id'], 'DRAFT', t['revision'])
    t = store.set_status(7, t['id'], 'PENDING', t['revision'])
    with pytest.raises(ReportStoreForbidden, match='permission'):
        store.set_status(8, t['id'], 'APPROVED', t['revision'], can_approve=False)
    with pytest.raises(ReportStoreForbidden, match='last changed'):
        store.set_status(7, t['id'], 'APPROVED', t['revision'], can_approve=True)             # the same person cannot approve their own change
    approved = store.set_status(8, t['id'], 'APPROVED', t['revision'], can_approve=True)
    assert approved['status'] == 'APPROVED' and approved['version'] == 1 and [v['version'] for v in approved['versions']] == [1]
    with pytest.raises(ReportStoreError, match='one of'):
        store.set_status(8, t['id'], 'DONE', approved['revision'])
    with pytest.raises(ReportStoreConflict):
        store.set_status(8, t['id'], 'WIP', t['revision'])


def test_a_template_in_review_is_not_edited_and_an_approved_one_starts_the_next_version_keeping_the_approved_content(store):
    t = store.create(7, 'T')
    t = store.update(7, t['id'], content('T', description='as approved'), t['revision'])
    t = store.set_status(7, t['id'], 'DRAFT', t['revision'])
    t = store.set_status(7, t['id'], 'PENDING', t['revision'])
    with pytest.raises(ReportStoreForbidden, match='in review'):
        store.update(7, t['id'], content('T', description='sneaky'), t['revision'])
    t = store.set_status(8, t['id'], 'APPROVED', t['revision'], can_approve=True)
    edited = store.update(7, t['id'], content('T', description='next'), t['revision'])
    assert (edited['status'], edited['version']) == ('WIP', 2) and edited['template']['description'] == 'next'
    frozen = store.get_version(t['id'], 1)
    assert frozen['template']['description'] == 'as approved' and frozen['approved_by'] == 8
    with pytest.raises(ReportStoreNotFound, match='not approved'):
        store.get_version(t['id'], 2)
    # a version is approved again at the next version number, and the one before it is untouched
    s = store.set_status(7, t['id'], 'DRAFT', edited['revision'])
    s = store.set_status(7, t['id'], 'PENDING', s['revision'])
    s = store.set_status(8, t['id'], 'APPROVED', s['revision'], can_approve=True)
    assert [v['version'] for v in s['versions']] == [2, 1] and store.get_version(t['id'], 1)['template']['description'] == 'as approved'
    new = store.set_status(7, t['id'], 'WIP', s['revision'])                                 # a new version without a content change
    assert (new['status'], new['version']) == ('WIP', 3)
    assert [e['action'] for e in store.events(t['id'])][:2] == ['status', 'status'] and store.events(t['id'])[-1]['action'] == 'create'


def test_a_copy_has_its_own_life_and_delete_is_refused_for_approved_and_pending_templates(store):
    t = store.create(7, 'Original')
    t = store.update(7, t['id'], content('Original', description='d'), t['revision'])
    copy = store.duplicate(8, t['id'], 'Copy of original')
    assert (copy['status'], copy['version'], copy['owner_id']) == ('WIP', 1, 8) and copy['template']['description'] == 'd' and copy['id'] != t['id']
    with pytest.raises(ReportStoreConflict):
        store.duplicate(8, t['id'], 'Copy of original')
    d = store.set_status(7, t['id'], 'DRAFT', t['revision'])
    p = store.set_status(7, t['id'], 'PENDING', d['revision'])
    with pytest.raises(ReportStoreForbidden, match='approved or in review'):
        store.delete(7, t['id'], p['revision'])
    back = store.set_status(8, t['id'], 'DRAFT', p['revision'])
    assert store.delete(7, t['id'], back['revision']) == {'deleted': t['id']}
    assert [x['name'] for x in store.list()] == ['Copy of original']
    assert store.create(7, 'Original')['name'] == 'Original'                              # the name is free again
    with pytest.raises(ReportStoreNotFound):
        store.get(t['id'])


def test_a_template_is_exported_as_a_file_and_imported_checked_as_a_new_wip_template(store):
    t = store.create(7, 'Access review: Q4 / 2026', )
    t = store.update(7, t['id'], content('Access review: Q4 / 2026', samples={'p': {'columns': ['a'], 'rows': [['1']]}}), t['revision'])
    name, text = store.export(t['id'])
    assert name == 'Access_review__Q4___2026.report-template.json' and json.loads(text)['name'] == 'Access review: Q4 / 2026'
    assert 'password' not in text.lower() and '"schema": "cdeadmin.report-template.v1"' in text
    imported = store.import_text(9, text, 'Imported review')
    assert (imported['status'], imported['owner_id'], imported['name']) == ('WIP', 9, 'Imported review')
    assert imported['template']['samples'] == json.loads(text)['samples']
    for bad in ('not json', json.dumps({'name': 'x', 'blocks': [{'type': 'script'}]}), json.dumps(['list']), 'x' * (2 * 1024 * 1024 + 1)):
        with pytest.raises((TemplateError, ReportStoreError)):
            store.import_text(9, bad, 'Bad one')
    with pytest.raises(ReportStoreNotFound):
        store.export(t['id'], 5)


def test_the_store_persists_between_opens(tmp_path):
    first = ReportTemplates(tmp_path / 'r.fdb')
    made = first.create(7, 'Kept')
    again = ReportTemplates(tmp_path / 'r.fdb')
    assert again.get(made['id'])['name'] == 'Kept'


# -- the routes -------------------------------------------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(tmp_path, monkeypatch):
    import types
    import flask_security
    from flask import Flask
    held = {'report.template.edit', 'report.template.approve'}
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: name in held)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.report_templates import routes
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    from pgadmin.cdeadmin.work_store.store import WorkStore
    app = Flask('reports')
    app._cdeadmin_report_templates = ReportTemplates(tmp_path / 'reports.fdb')
    app._cdeadmin_asset_registry = AssetRegistry(WorkStore(tmp_path / 'work.fdb'))
    routes.init_app(app)
    routes.init_app(app)                                                                               # idempotent
    return types.SimpleNamespace(client=app.test_client(), who=who, held=held, app=app, registry=app._cdeadmin_asset_registry)


def test_the_routes_create_save_move_through_the_statuses_and_refuse_without_the_permission(api):
    c = api.client
    made = c.post('/cdeadmin/reports/templates', json={'name': 'Asset register'})
    assert made.status_code == 200 and made.get_json()['data']['status'] == 'WIP'
    tid, rev = made.get_json()['data']['id'], made.get_json()['data']['revision']
    listed = c.get('/cdeadmin/reports/templates').get_json()['data']
    assert [t['name'] for t in listed['items']] == ['Asset register'] and listed['can_edit'] and listed['can_approve']
    body = made.get_json()['data']['template']
    body['description'] = 'All assets'
    saved = c.put('/cdeadmin/reports/templates/' + tid, json={'template': body, 'expected_revision': rev})
    assert saved.get_json()['data']['revision'] == rev + 1
    stale = c.put('/cdeadmin/reports/templates/' + tid, json={'template': body, 'expected_revision': rev})
    assert stale.status_code == 409 and 'changed since you read it' in stale.get_json()['errormsg']
    assert c.put('/cdeadmin/reports/templates/' + tid, json={'template': body}).status_code == 400                   # the revision read is required
    invalid = c.put('/cdeadmin/reports/templates/' + tid, json={'template': {'name': 'x', 'blocks': [{'type': 'script'}]}, 'expected_revision': rev + 1})
    assert invalid.status_code == 400 and invalid.get_json()['path'] == 'blocks[0].type' and invalid.get_json()['code'] == 'template_invalid'
    rev = saved.get_json()['data']['revision']
    for to in ('DRAFT', 'PENDING'):
        rev = c.post('/cdeadmin/reports/templates/%s/status' % tid, json={'to': to, 'expected_revision': rev}).get_json()['data']['revision']
    api.who.id = 8                                                                                               # a second person approves
    approved = c.post('/cdeadmin/reports/templates/%s/status' % tid, json={'to': 'APPROVED', 'expected_revision': rev})
    assert approved.status_code == 200 and approved.get_json()['data']['versions'][0]['version'] == 1
    api.held.discard('report.template.approve')
    again = c.post('/cdeadmin/reports/templates/%s/status' % tid, json={'to': 'WIP', 'expected_revision': approved.get_json()['data']['revision']})
    assert again.status_code == 200                                                                              # reopening needs edit, not approval
    api.held.clear()
    for method, url, kw in (('post', '/cdeadmin/reports/templates', {'json': {'name': 'Another'}}),
                            ('put', '/cdeadmin/reports/templates/' + tid, {'json': {'template': body, 'expected_revision': 1}}),
                            ('post', '/cdeadmin/reports/templates/%s/duplicate' % tid, {'json': {'name': 'Copy'}}),
                            ('post', '/cdeadmin/reports/templates/import', {'json': {'text': '{}'}}),
                            ('delete', '/cdeadmin/reports/templates/%s?expected_revision=1' % tid, {}),
                            ('post', '/cdeadmin/reports/templates/%s/status' % tid, {'json': {'to': 'DRAFT', 'expected_revision': 1}})):
        answer = getattr(c, method)(url, **kw)
        assert answer.status_code == 403, (method, url)
        assert 'report.template.' in answer.get_json()['errormsg']
    assert c.get('/cdeadmin/reports/templates/' + tid).status_code == 200                                        # reading needs only the sign-in


def test_approval_needs_its_own_permission_and_a_person_other_than_the_last_editor(api):
    c = api.client
    t = c.post('/cdeadmin/reports/templates', json={'name': 'Needs approval'}).get_json()['data']
    rev = t['revision']
    for to in ('DRAFT', 'PENDING'):
        rev = c.post('/cdeadmin/reports/templates/%s/status' % t['id'], json={'to': to, 'expected_revision': rev}).get_json()['data']['revision']
    same = c.post('/cdeadmin/reports/templates/%s/status' % t['id'], json={'to': 'APPROVED', 'expected_revision': rev})
    assert same.status_code == 403 and 'last changed' in same.get_json()['errormsg']
    api.who.id = 9
    api.held.discard('report.template.approve')
    assert c.post('/cdeadmin/reports/templates/%s/status' % t['id'], json={'to': 'APPROVED', 'expected_revision': rev}).status_code == 403
    api.held.add('report.template.approve')
    assert c.post('/cdeadmin/reports/templates/%s/status' % t['id'], json={'to': 'APPROVED', 'expected_revision': rev}).status_code == 200


def test_export_import_duplicate_delete_versions_and_events_over_http(api):
    c = api.client
    t = c.post('/cdeadmin/reports/templates', json={'name': 'Portable'}).get_json()['data']
    exported = c.get('/cdeadmin/reports/templates/%s/export' % t['id'])
    assert exported.status_code == 200 and 'attachment; filename="Portable.report-template.json"' in exported.headers['Content-Disposition']
    imported = c.post('/cdeadmin/reports/templates/import', json={'text': exported.get_data(as_text=True), 'name': 'Portable imported'})
    assert imported.get_json()['data']['name'] == 'Portable imported'
    assert c.post('/cdeadmin/reports/templates/import', json={'text': 'nope'}).status_code == 400
    copy = c.post('/cdeadmin/reports/templates/%s/duplicate' % t['id'], json={'name': 'Portable copy'}).get_json()['data']
    assert copy['status'] == 'WIP' and copy['id'] != t['id']
    assert c.get('/cdeadmin/reports/templates/%s/export?version=3' % t['id']).status_code == 404
    assert c.get('/cdeadmin/reports/templates/%s/export?version=x' % t['id']).status_code == 400
    assert c.get('/cdeadmin/reports/templates/%s/versions/1' % t['id']).status_code == 404
    assert [e['action'] for e in c.get('/cdeadmin/reports/templates/%s/events' % t['id']).get_json()['data']['items']] == ['create']
    gone = c.delete('/cdeadmin/reports/templates/%s?expected_revision=%d' % (copy['id'], copy['revision']))
    assert gone.get_json()['data'] == {'deleted': copy['id']}
    assert c.get('/cdeadmin/reports/templates/' + copy['id']).status_code == 404
    assert c.get('/cdeadmin/reports/templates/11111111-1111-4111-8111-111111111111').status_code == 404


def test_the_catalog_and_the_preview_use_real_asset_data_only_in_data_mode_and_write_nothing(api):
    c = api.client
    types_ = api.registry.list_types()
    server = next(t for t in types_ if t['name'] == 'Server')
    api.registry.create_asset(7, server['id'], 'db-host-1', {'owner': 'Ann'})
    api.registry.create_asset(7, server['id'], 'db-host-2', {})
    cat = c.get('/cdeadmin/reports/catalog').get_json()['data']
    assert 'table' in cat['block_types'] and 'Confidential' in cat['classifications'] and any(t['name'] == 'Server' and 'Owner' in t['fields'] for t in cat['asset_types'])
    template = {'name': 'Register', 'samples': {'s': {'columns': ['Name'], 'rows': [['sample-host']]}}, 'blocks': [
        {'type': 'table', 'source': {'kind': 'assets', 'asset_type': 'Server'}, 'columns': [{'field': 'Name'}, {'field': 'Owner'}]},
        {'type': 'table', 'source': {'kind': 'sample', 'name': 's'}, 'columns': [{'field': 'Name'}], 'sensitive': True},
        {'type': 'prompt', 'label': 'Cause', 'guidance': 'What happened?', 'needed_to_send': True}]}
    sample = c.post('/cdeadmin/reports/templates/preview', json={'template': template, 'mode': 'sample'}).get_json()['data']
    assert 'sample-host' not in sample['markdown'] and 'db-host-1' not in sample['markdown'] and sample['found']['gaps'] == 1
    real = c.post('/cdeadmin/reports/templates/preview', json={'template': template, 'mode': 'data'}).get_json()['data']
    assert 'db-host-1' in real['markdown'] and 'Ann' in real['markdown'] and 'db-host-2' in real['markdown'] and 'sample-host' not in real['markdown']
    assert [s['type'] for s in real['sensitive']] == ['table'] and len(real['needed_prompts']) == 1
    shown = c.post('/cdeadmin/reports/templates/preview', json={'template': template, 'mode': 'data', 'include_sensitive': True}).get_json()['data']
    assert 'sample-host' in shown['markdown']
    missing = {**template, 'blocks': [{'type': 'table', 'source': {'kind': 'assets', 'asset_type': 'Nope'}, 'columns': [{'field': 'Name'}]}]}
    gap = c.post('/cdeadmin/reports/templates/preview', json={'template': missing, 'mode': 'data'}).get_json()['data']
    assert 'there is no asset type named Nope' in gap['html']
    assert c.post('/cdeadmin/reports/templates/preview', json={}).status_code == 400
    assert c.post('/cdeadmin/reports/templates/preview', json={'template': template, 'mode': 'live'}).status_code == 400
    assert c.get('/cdeadmin/reports/templates').get_json()['data']['items'] == []                          # nothing was saved by previewing
