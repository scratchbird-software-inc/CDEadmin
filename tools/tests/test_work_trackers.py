"""Tracker links (PM-LINK, PM-D3, PM-D30): the provider declarations, what is refused, the snapshot and its staleness, a tracker being down, and the real GET (https only, no redirect, a size cap)."""

from __future__ import annotations

import io
import sys
import types
import urllib.error

import pytest

from pgadmin.cdeadmin.work_store import trackers
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.trackers import TrackerLinks, recognise


def _store(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return store


GITHUB = {'title': 'Crash on save', 'state': 'open', 'assignee': {'login': 'ann'}, 'labels': [{'name': 'bug'}, {'name': 'priority:high'}], 'updated_at': '2026-12-27T09:00:00Z'}
JIRA = {'fields': {'summary': 'Patch the host', 'status': {'name': 'In Progress'}, 'assignee': {'displayName': 'Bo'}, 'priority': {'name': 'High'}, 'updated': '2026-12-26T10:00:00.000+0000'}}
GITLAB = {'title': 'Slow query', 'state': 'opened', 'assignee': {'username': 'cy'}, 'updated_at': '2026-12-25T08:00:00Z'}
AZURE = {'fields': {'System.Title': 'Rotate keys', 'System.State': 'Active', 'System.AssignedTo': {'displayName': 'Di'}, 'Microsoft.VSTS.Common.Priority': 2, 'System.ChangedDate': '2026-12-24T07:00:00Z'}}


def test_each_tracker_is_recognised_from_the_address_and_asked_in_its_own_way():
    cases = [('https://github.com/acme/app/issues/12', 'github', 'acme/app#12', 'https://api.github.com/repos/acme/app/issues/12'),
             ('https://gitlab.com/acme/group/app/-/issues/7', 'gitlab', 'acme/group/app#7', 'https://gitlab.com/api/v4/projects/acme%2Fgroup%2Fapp/issues/7'),
             ('https://acme.atlassian.net/browse/OPS-42', 'jira', 'OPS-42', 'https://acme.atlassian.net/rest/api/3/issue/OPS-42?fields=summary,status,assignee,priority,updated'),
             ('https://dev.azure.com/acme/My%20Proj/_workitems/edit/99', 'azure_devops', 'acme/My Proj#99', 'https://dev.azure.com/acme/_apis/wit/workitems/99?api-version=7.1')]
    for url, tracker, key, api in cases:
        got_tracker, request = recognise(url)
        assert (got_tracker, request['key'], request['api']) == (tracker, key, api), url


def test_an_address_that_is_not_an_issue_on_a_declared_host_is_refused_before_anything_is_read():
    for url, why in (('http://github.com/acme/app/issues/1', 'https'), ('https://github.com/acme/app/pull/1', 'not the address'), ('https://evil.example.com/acme/app/issues/1', 'not the address'),
                     ('https://github.com.evil.example.com/acme/app/issues/1', 'not the address'), ('https://user:pw@github.com/acme/app/issues/1', 'https'), ('https://github.com/acme/app/issues/1?x=1', 'https'),
                     ('https://169.254.169.254/latest/meta-data', 'not the address'), ('', 'https'), ('https://notatlassian.net/browse/OPS-1', 'not the address'),
                     ('https://x.evil.com/acme/app/-/issues/1', 'not the address')):
        with pytest.raises(WorkStoreError, match=why):
            recognise(url)
    assert recognise('https://git.corp.example/acme/app/-/issues/3', extra_hosts=('git.corp.example',))[0] == 'gitlab'      # an operator-declared host


def test_linking_reads_once_keeps_the_snapshot_and_says_when_it_is_stale(tmp_path):
    now = ['2026-12-28T10:00:00Z']
    calls = []

    def fetch(url, headers):
        calls.append((url, dict(headers)))
        return {'https://api.github.com/repos/acme/app/issues/12': GITHUB, 'https://acme.atlassian.net/rest/api/3/issue/OPS-42?fields=summary,status,assignee,priority,updated': JIRA}[url]
    t = TrackerLinks(_store(tmp_path), clock=lambda: now[0], fetch=fetch)
    link = t.link(7, 'https://github.com/acme/app/issues/12', link_kind='incident', link_id='inc-1')
    assert (link['title'], link['status'], link['assignee'], link['priority'], link['issue_key']) == ('Crash on save', 'open', 'ann', 'priority:high', 'acme/app#12')
    assert link['stale'] is False and link['last_error'] == '' and link['tracker_label'] == 'GitHub Issues' and 'Authorization' not in calls[0][1]
    jira = t.link(7, 'https://acme.atlassian.net/browse/OPS-42')
    assert (jira['status'], jira['assignee'], jira['priority']) == ('In Progress', 'Bo', 'High')
    with pytest.raises(WorkStoreError, match='already linked'):
        t.link(7, 'https://github.com/acme/app/issues/12', link_kind='incident', link_id='inc-1')
    with pytest.raises(WorkStoreError, match='both the kind and the id'):
        t.link(7, 'https://github.com/acme/app/issues/13', link_kind='incident')
    assert [l['issue_key'] for l in t.list(7, link_kind='incident', link_id='inc-1')] == ['acme/app#12']
    now[0] = '2026-12-28T10:29:00Z'
    assert all(not l['stale'] for l in t.list(7))                      # 29 minutes, under twice 15
    now[0] = '2026-12-28T10:31:00Z'
    assert all(l['stale'] for l in t.list(7))


def test_a_tracker_that_is_down_keeps_the_last_snapshot_and_says_why_and_does_not_stop_the_rest(tmp_path):
    state = {'down': False}

    def fetch(url, headers):
        if state['down'] and 'github' in url:
            raise WorkStoreError('The tracker could not be reached.')
        return GITHUB if 'github' in url else GITLAB
    t = TrackerLinks(_store(tmp_path), clock=lambda: '2026-12-28T10:00:00Z', fetch=fetch)
    a = t.link(7, 'https://github.com/acme/app/issues/12')
    b = t.link(7, 'https://gitlab.com/acme/app/-/issues/7')
    state['down'] = True
    again = t.refresh(7, a['id'])
    assert again['last_error'] == 'The tracker could not be reached.' and again['title'] == 'Crash on save' and again['snapshot_at'] == a['snapshot_at']
    assert t.refresh_all(7) == {'refreshed': 1, 'failed': 1}
    state['down'] = False
    assert t.refresh(7, a['id'])['last_error'] == '' and t.refresh(7, b['id'])['status'] == 'opened'


def test_a_link_to_an_issue_that_cannot_be_read_is_still_kept(tmp_path):
    def fetch(url, headers):
        raise WorkStoreError('The issue is not readable without signing in.')
    t = TrackerLinks(_store(tmp_path), fetch=fetch)
    link = t.link(7, 'https://github.com/acme/private/issues/1')
    assert link['title'] == '' and link['stale'] is True and 'not readable' in link['last_error'] and link['url'].endswith('/issues/1')
    assert t.unlink(7, link['id']) == {'unlinked': link['id']}
    with pytest.raises(WorkStoreNotFound):
        t.unlink(7, link['id'])


def test_another_person_sees_a_link_only_when_the_work_is_shared(tmp_path):
    from pgadmin.cdeadmin.work_store.access import Access, NoAccess
    store = _store(tmp_path)
    access = Access(store)
    t = TrackerLinks(store, access=access, fetch=lambda u, h: GITHUB)
    link = t.link(7, 'https://github.com/acme/app/issues/12')
    assert t.list(8) == []
    access.share(7, 7, 'work_item', '*', 'user', '8', 'view')
    assert len(t.list(8)) == 1
    with pytest.raises(NoAccess):
        t.unlink(8, link['id'])


class _Resp:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n):
        return self.data[:n]


def test_the_real_get_is_https_only_never_follows_a_redirect_and_caps_the_answer(monkeypatch):
    class Opener:
        def __init__(self, behave):
            self.behave = behave
            self.seen = None

        def open(self, request, timeout):
            self.seen = (request.get_method(), request.full_url, request.get_header('User-agent'), timeout)
            return self.behave(request)
    opener = Opener(lambda r: _Resp(b'{"a": 1}'))
    monkeypatch.setattr(trackers.urllib.request, 'build_opener', lambda *handlers: opener)
    assert trackers.http_get('https://api.github.com/x', {'Accept': 'x'}) == {'a': 1} and opener.seen[0] == 'GET' and opener.seen[3] == trackers.TIMEOUT
    with pytest.raises(WorkStoreError, match='https'):
        trackers.http_get('http://api.github.com/x', {})
    opener.behave = lambda r: _Resp(b'x' * 20)
    with pytest.raises(WorkStoreError, match='too large'):
        trackers.http_get('https://api.github.com/x', {}, limit=10)
    opener.behave = lambda r: _Resp(b'[1]')
    with pytest.raises(WorkStoreError, match='could not be read'):
        trackers.http_get('https://api.github.com/x', {})

    def fail(code):
        def go(r):
            raise urllib.error.HTTPError(r.full_url, code, 'm', {}, io.BytesIO(b'secret body'))
        return go
    for code, text in ((404, 'not found'), (403, 'signing in'), (302, 'redirected'), (500, '500')):
        opener.behave = fail(code)
        with pytest.raises(WorkStoreError, match=text) as caught:
            trackers.http_get('https://api.github.com/x', {})
        assert 'secret body' not in str(caught.value)
    opener.behave = lambda r: (_ for _ in ()).throw(urllib.error.URLError('dns'))
    with pytest.raises(WorkStoreError, match='could not be reached'):
        trackers.http_get('https://api.github.com/x', {})
    assert trackers._NoRedirect().redirect_request(None, None, 302, 'm', {}, 'https://elsewhere') is None


def test_the_routes_and_the_job(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = _store(tmp_path)
    monkeypatch.setattr(flask_security, 'current_user', types.SimpleNamespace(id=7, username='d', has_permission=lambda n: True), raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda f: f
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    monkeypatch.setattr(trackers, 'http_get', lambda url, headers, **kw: GITHUB)
    from pgadmin.cdeadmin.work_store import routes
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    app = Flask('tracker_app')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = AssetRegistry(store)
    routes.init_app(app)
    c = app.test_client()
    made = c.post('/cdeadmin/work/trackers', json={'url': 'https://github.com/acme/app/issues/12'}).get_json()['data']
    assert made['title'] == 'Crash on save'
    assert c.post('/cdeadmin/work/trackers', json={'url': 'https://example.com/x'}).status_code == 400
    listing = c.get('/cdeadmin/work/trackers').get_json()['data']
    assert len(listing['items']) == 1 and {p['id'] for p in listing['providers']} == {'github', 'gitlab', 'jira', 'azure_devops'}
    assert c.post('/cdeadmin/work/trackers/%s/refresh' % made['id']).status_code == 200
    assert c.post('/cdeadmin/work/trackers/refresh').get_json()['data'] == {'refreshed': 1, 'failed': 0}
    assert 'tracker_refresh' in routes._schedules(app).jobs
    assert c.delete('/cdeadmin/work/trackers/%s' % made['id']).status_code == 200
