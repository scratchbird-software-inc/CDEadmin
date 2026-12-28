"""Runbook authoring (PM-SUP-01, PM-D33): steps that are instructions to a person, publish rules, links to an alert type, Markdown, sharing and the routes."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.runbook_docs import RunbookDocs, references
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.support import Runbooks


def _store(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return store


@pytest.fixture
def docs(tmp_path):
    return RunbookDocs(_store(tmp_path), clock=lambda: '2026-12-28T10:00:00Z')


def test_steps_are_kept_in_order_with_what_to_expect_and_the_references_they_name(docs):
    doc = docs.create(7, 'Disk full', 'What to do when a data disk fills.', [
        {'body': 'Open [[connection:Billing]] and check the size.', 'expect': 'A size over 90 percent'}, 'Clear the oldest archive.\nKeep the last seven days.', {'body': 'Tell the owner of [[asset:Billing server]].'}])
    assert [s['position'] for s in doc['steps']] == [1, 2, 3] and doc['status'] == 'draft' and doc['version'] == 1
    assert doc['steps'][0]['references'] == [{'kind': 'connection', 'name': 'Billing'}] and doc['steps'][1]['body'] == 'Clear the oldest archive.\nKeep the last seven days.'
    assert references('[[a:b]] and [[bad]] and [[design:A model]]') == [{'kind': 'a', 'name': 'b'}, {'kind': 'design', 'name': 'A model'}]
    assert docs.list(7)[0]['steps'] == 3


def test_saving_needs_the_version_and_replaces_the_steps_and_publishing_needs_a_step(docs):
    doc = docs.create(7, 'Restart', steps=[])
    with pytest.raises(WorkStoreError, match='at least one step'):
        docs.save(7, doc['id'], version=1, status='published')
    saved = docs.save(7, doc['id'], version=1, steps=['Stop it', {'body': 'Start it', 'expect': 'Up'}], status='published')
    assert saved['version'] == 2 and saved['status'] == 'published' and [s['body'] for s in saved['steps']] == ['Stop it', 'Start it']
    with pytest.raises(WorkStoreConflict):
        docs.save(7, doc['id'], version=1, title='Stale')
    with pytest.raises(WorkStoreConflict):
        docs.save(7, doc['id'], version=None, title='None')
    with pytest.raises(WorkStoreError, match='status is one of'):
        docs.save(7, doc['id'], version=2, status='live')
    for bad, match in ((['x' * 2001], 'at most 2000'), ([{'body': ' '}], 'needed'), ([3], 'is text'), (['s'] * 201, 'at most 200 steps')):
        with pytest.raises(WorkStoreError, match=match):
            docs.save(7, doc['id'], version=2, steps=bad)
    assert docs.save(7, doc['id'], version=2, title='Restart it')['steps'][0]['body'] == 'Stop it'     # the steps stay when not sent


def test_only_a_published_runbook_links_and_the_link_is_the_existing_one_and_goes_with_the_runbook(docs):
    doc = docs.create(7, 'Disk full', steps=['Clear it'])
    with pytest.raises(WorkStoreError, match='Only a published'):
        docs.link(7, doc['id'], 'alert_type', 'disk_full')
    docs.save(7, doc['id'], version=1, status='published')
    link = docs.link(7, doc['id'], 'alert_type', 'disk_full')
    assert (link['project_id'], link['asset_id'], link['title'], link['is_default']) == ('local', doc['id'], 'Disk full', True)
    assert [l['asset_id'] for l in Runbooks(docs.store).list(7)] == [doc['id']]
    assert docs.delete(7, doc['id'], version=2) == {'deleted': doc['id']}
    assert Runbooks(docs.store).list(7) == []
    with pytest.raises(WorkStoreNotFound):
        docs.get(7, doc['id'])


def test_markdown_numbers_the_steps_and_keeps_continuation_lines(docs):
    doc = docs.create(7, 'Disk full', 'Summary line.', [{'body': 'First\nsecond line', 'expect': 'Ok'}, 'Next'])
    assert docs.markdown(7, doc['id']) == '# Disk full\n\nSummary line.\n\n1. First\n   second line\n   *Expect:* Ok\n2. Next\n'


def test_another_person_needs_a_share_and_a_level_to_read_or_change(tmp_path):
    from pgadmin.cdeadmin.work_store.access import Access, NoAccess
    store = _store(tmp_path)
    access = Access(store)
    mine = RunbookDocs(store, access=access)
    doc = mine.create(7, 'Private', steps=['x'])
    with pytest.raises(WorkStoreNotFound):
        mine.get(8, doc['id'])
    access.share(7, 7, 'runbook', '*', 'user', '8', 'view')
    assert mine.get(8, doc['id'])['title'] == 'Private'
    with pytest.raises(NoAccess):
        mine.save(8, doc['id'], version=1, title='Mine now')


def test_the_routes(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = _store(tmp_path)
    monkeypatch.setattr(flask_security, 'current_user', types.SimpleNamespace(id=7, username='d', has_permission=lambda n: True), raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda f: f
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    app = Flask('runbook_docs_app')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = AssetRegistry(store)
    routes.init_app(app)
    c = app.test_client()
    made = c.post('/cdeadmin/work/runbook-docs', json={'title': 'Disk full', 'steps': ['Clear it', {'body': 'Check', 'expect': 'Free'}]}).get_json()['data']
    assert c.post('/cdeadmin/work/runbook-docs', json={'title': ' '}).status_code == 400
    assert c.post('/cdeadmin/work/runbook-docs/%s/link' % made['id'], json={'target_kind': 'alert_type', 'target': 'disk'}).status_code == 400
    assert c.put('/cdeadmin/work/runbook-docs/%s' % made['id'], json={'version': 1, 'status': 'published'}).get_json()['data']['version'] == 2
    assert c.put('/cdeadmin/work/runbook-docs/%s' % made['id'], json={'version': 1, 'title': 'x'}).status_code == 409
    assert c.post('/cdeadmin/work/runbook-docs/%s/link' % made['id'], json={'target_kind': 'alert_type', 'target': 'disk'}).status_code == 200
    assert c.get('/cdeadmin/work/runbook-docs?status=published').get_json()['data']['items'][0]['steps'] == 2
    assert c.get('/cdeadmin/work/runbook-docs/%s/markdown' % made['id']).get_json()['data']['markdown'].startswith('# Disk full')
    assert c.delete('/cdeadmin/work/runbook-docs/%s' % made['id']).status_code == 409
    assert c.delete('/cdeadmin/work/runbook-docs/%s?version=2' % made['id']).status_code == 200
