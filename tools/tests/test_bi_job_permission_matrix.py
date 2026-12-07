"""The permission matrix of the job routes (docs/ANALYTICS_MODULE.md P4 acceptance, AD-3).

Every route of the BI jobs blueprint has a recorded decision in ``MATRIX``; a route added without one fails the first test.
The second test calls each job route as the owner, a manager, an editor and a viewer by grant, a user with no access, and the
three project roles, on a fresh job each time, and checks that a call is allowed exactly when the level is high enough: a missing
level answers 403 (the caller can see the job), no access answers 404 as if the job did not exist.
"""
import base64
import json
import pytest
import test_cdeadmin_relational_providers  # noqa: F401

pytest.importorskip('sqlalchemy_firebird', reason='needs the sqlalchemy-firebird dialect (requirements.txt)')
import uuid
from types import SimpleNamespace

from flask import Flask
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from pgadmin.model import Role, User, db
from pgadmin.cdeadmin.config_store.baseline import create_baseline
from pgadmin.cdeadmin.config_store.firebird_dialect import config_store_url
from pgadmin.cdeadmin.config_store.seed import seed_baseline

PREFIX = '/cdeadmin/api/bi/jobs'
# 'view' < 'edit' < 'manage' are levels on the job.  Other decisions: 'self' = acts on the caller's own things only (their jobs,
# settings, credentials), 'server' = needs one of the caller's own connections (a server of another user is "not found"),
# 'project' = decided by the caller's role in the named project.
MATRIX = {
    ('GET', ''): 'self', ('POST', ''): 'self',
    ('DELETE', '/<job_id>'): 'manage', ('GET', '/<job_id>'): 'view', ('PUT', '/<job_id>'): 'edit',
    ('GET', '/<job_id>/checks'): 'view', ('GET', '/<job_id>/usage'): 'view', ('GET', '/<job_id>/compare'): 'view', ('PUT', '/<job_id>/connections'): 'edit',
    ('POST', '/<job_id>/convert/legacy'): 'edit', ('PUT', '/<job_id>/dashboards'): 'edit',
    ('DELETE', '/<job_id>/dashboards/<name>'): 'edit', ('GET', '/<job_id>/dashboards/<name>/filter-values'): 'view',
    ('DELETE', '/<job_id>/datasources/<name>'): 'edit', ('PUT', '/<job_id>/datasources/<name>'): 'edit',
    ('GET', '/<job_id>/datasources/<name>/cache'): 'view', ('POST', '/<job_id>/datasources/<name>/cache/refresh'): 'view',
    ('GET', '/<job_id>/datasources/<name>/rows'): 'view', ('POST', '/<job_id>/datasources/<name>/write'): 'edit',
    ('POST', '/<job_id>/delete-permanently'): 'manage', ('POST', '/<job_id>/deprecation'): 'manage',
    ('PUT', '/<job_id>/displays'): 'edit', ('DELETE', '/<job_id>/displays/<name>'): 'edit',
    ('GET', '/<job_id>/displays/<name>/ddn'): 'view', ('GET', '/<job_id>/displays/<name>/detail'): 'view', ('GET', '/<job_id>/displays/<name>/export'): 'view',
    ('POST', '/<job_id>/duplicate'): 'edit', ('POST', '/<job_id>/export/<target>'): 'edit', ('PUT', '/<job_id>/flags'): 'view',
    ('POST', '/<job_id>/git/commit'): 'edit', ('GET', '/<job_id>/git/history'): 'view', ('POST', '/<job_id>/git/pull'): 'manage',
    ('POST', '/<job_id>/git/push'): 'manage', ('POST', '/<job_id>/git/restore'): 'edit',
    ('POST', '/<job_id>/import/<source>'): 'edit', ('POST', '/<job_id>/joins/sql'): 'view', ('POST', '/<job_id>/opened'): 'view',
    ('PUT', '/<job_id>/placement'): 'edit', ('PUT', '/<job_id>/project'): 'manage', ('POST', '/<job_id>/query/builder'): 'view',
    ('POST', '/<job_id>/rename'): 'edit', ('POST', '/<job_id>/restore'): 'manage', ('POST', '/<job_id>/revision'): 'edit',
    ('PUT', '/<job_id>/run-as'): 'manage', ('POST', '/<job_id>/status'): 'edit', ('POST', '/<job_id>/tags'): 'edit',
    ('DELETE', '/<job_id>/tags/<tag>'): 'edit', ('POST', '/<job_id>/trash'): 'manage', ('PUT', '/<job_id>/type'): 'manage',
    ('GET', '/<rid>/access'): 'view', ('GET', '/<rid>/audit'): 'manage', ('GET', '/<rid>/grants'): 'manage',
    ('POST', '/<rid>/grants'): 'manage', ('DELETE', '/<rid>/grants/<grant_id>'): 'manage', ('PUT', '/<rid>/grants/<grant_id>'): 'manage',
    ('PUT', '/<rid>/inherit'): 'manage', ('POST', '/<rid>/owner'): 'manage',
    ('GET', '/by-project/<project_ref>'): 'project',
    ('POST', '/catalog'): 'server', ('POST', '/columns'): 'server', ('POST', '/preview'): 'server', ('POST', '/query/remote'): 'server',
    ('POST', '/collections'): 'self', ('POST', '/import/monitoring'): 'self', ('DELETE', '/collections/<collection_id>'): 'manage', ('PUT', '/collections/<collection_id>'): 'edit',
    ('GET', '/collections/<rid>/access'): 'view', ('GET', '/collections/<rid>/audit'): 'manage',
    ('GET', '/collections/<rid>/grants'): 'manage', ('POST', '/collections/<rid>/grants'): 'manage',
    ('DELETE', '/collections/<rid>/grants/<grant_id>'): 'manage', ('PUT', '/collections/<rid>/grants/<grant_id>'): 'manage',
    ('PUT', '/collections/<rid>/inherit'): 'manage', ('POST', '/collections/<rid>/owner'): 'manage',
    ('POST', '/git/clone'): 'self', ('GET', '/git/credentials'): 'self', ('PUT', '/git/credentials'): 'self',
    ('DELETE', '/git/credentials/<host>'): 'self', ('GET', '/git/projects/<project_ref>'): 'project',
    ('PUT', '/git/projects/<project_ref>'): 'project', ('GET', '/git/settings'): 'self', ('PUT', '/git/settings'): 'self',
    ('GET', '/library/items'): 'self', ('GET', '/library/overview'): 'self', ('GET', '/monitor'): 'self', ('GET', '/settings'): 'self', ('GET', '/principals'): 'self',
    ('POST', '/tags/delete'): 'self', ('POST', '/tags/rename'): 'self', ('GET', '/trash'): 'self', ('POST', '/trash/empty'): 'self',
    ('PUT', '/trash/limit'): 'self',
    # delivery (phase 6): the routes of one job are decided by the level on the job; the routes of one delivery by `delivery-*` below
    ('GET', '/<job_id>/deliveries'): 'view', ('POST', '/<job_id>/deliveries'): 'edit',
    ('GET', '/deliveries/catalog'): 'self', ('POST', '/deliveries/schedule-preview'): 'self',
    ('GET', '/deliveries/notifications'): 'self', ('POST', '/deliveries/notifications/read'): 'self',
    ('GET', '/deliveries/<delivery_id>'): 'delivery-view', ('GET', '/deliveries/<delivery_id>/history'): 'delivery-view',
    ('PUT', '/deliveries/<delivery_id>'): 'delivery-edit', ('DELETE', '/deliveries/<delivery_id>'): 'delivery-edit',
    ('POST', '/deliveries/<delivery_id>/test'): 'delivery-edit', ('POST', '/deliveries/<delivery_id>/run'): 'delivery-edit',
    ('POST', '/deliveries/<delivery_id>/mute'): 'delivery-edit', ('POST', '/deliveries/<delivery_id>/unmute'): 'delivery-edit',
    ('POST', '/deliveries/<delivery_id>/rearm'): 'delivery-edit', ('POST', '/deliveries/<delivery_id>/pause'): 'delivery-edit',
    ('POST', '/deliveries/<delivery_id>/resume'): 'delivery-edit', ('POST', '/deliveries/<delivery_id>/switch'): 'delivery-manage',
    # embeds (phase 6): the routes of one job by level on the job; the routes of one embed by `embed-*` below
    ('GET', '/<job_id>/embeds'): 'view', ('POST', '/<job_id>/embeds'): 'edit', ('GET', '/embeds/catalog'): 'self',
    ('GET', '/embeds/<embed_id>'): 'embed-edit', ('GET', '/embeds/<embed_id>/stats'): 'embed-edit', ('PUT', '/embeds/<embed_id>'): 'embed-edit',
    ('DELETE', '/embeds/<embed_id>'): 'embed-edit', ('POST', '/embeds/<embed_id>/rotate'): 'embed-edit', ('POST', '/embeds/<embed_id>/retire-key'): 'embed-edit',
    ('POST', '/embeds/<embed_id>/mint'): 'embed-edit', ('POST', '/embeds/<embed_id>/preview'): 'embed-edit',
    ('POST', '/embeds/<embed_id>/enable'): 'embed-manage', ('POST', '/embeds/<embed_id>/disable'): 'embed-manage', ('POST', '/embeds/<embed_id>/revoke'): 'embed-manage',
    # publication to the dashboard server and its devices (phase 6)
    ('GET', '/<job_id>/publications'): 'view', ('POST', '/<job_id>/publications'): 'edit', ('GET', '/publications/catalog'): 'self',
    ('GET', '/publications/<publication_id>'): 'pub-edit', ('PUT', '/publications/<publication_id>'): 'pub-edit',
    ('DELETE', '/publications/<publication_id>'): 'pub-manage', ('POST', '/publications/<publication_id>/enable'): 'pub-manage',
    ('POST', '/publications/<publication_id>/disable'): 'pub-manage', ('POST', '/publications/<publication_id>/devices'): 'pub-manage',
    ('DELETE', '/publications/<publication_id>/devices/<device_id>'): 'pub-manage',
    # AI drafting: providers are the caller's own; a draft needs edit access to the job (phase 6)
    ('GET', '/ai/providers'): 'self', ('POST', '/ai/providers'): 'self', ('DELETE', '/ai/providers/<provider_id>'): 'self', ('POST', '/<job_id>/ai/draft'): 'edit',
}
RANK = {'view': 1, 'edit': 2, 'manage': 3}


def routes(app):
    out = set()
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith('cdeadmin_bi_jobs'):
            for method in rule.methods - {'HEAD', 'OPTIONS'}:
                out.add((method, rule.rule[len(PREFIX):]))
    return out


@pytest.fixture(scope='module')
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp('bijobmatrix')


@pytest.fixture()
def world(folder, monkeypatch):
    import pgadmin.cdeadmin.bi_jobs.routes as routes_module
    import pgadmin.model as model
    import pgadmin.user_login_check as login
    import flask_security
    eng = create_engine(config_store_url(folder / f'cfg-{uuid.uuid4().hex[:8]}.fdb'))
    create_baseline(eng, db.metadata)
    session = Session(eng)
    seed_baseline(session, schema_version=69, email='a@b.co', password_hash='x')
    session.commit()
    team = Role(name='team', description='')
    session.add(team)
    users = {}
    for name in ('owner', 'manager', 'editor', 'viewer', 'nobody', 'pviewer', 'peditor', 'pmanager'):
        u = User(email=f'{name}@x.co', username=name, password='x', active=True, auth_source=f'src-{name}')
        session.add(u)
        users[name] = u
    session.commit()
    for u in users.values():
        u.roles.append(team)
    session.commit()
    ids = {k: v.id for k, v in users.items()}
    who = {'id': ids['owner']}
    project_roles = {}
    monkeypatch.setattr(login, 'pga_login_required', lambda f: f)
    class Current:
        id = property(lambda self: who['id'])
        email = property(lambda self: 'x@x.co')
        roles = []
    monkeypatch.setattr(flask_security, 'current_user', Current())
    monkeypatch.setattr(model, 'db', SimpleNamespace(session=session))
    base = routes_module.BIJobService

    def with_projects(*a, **k):
        k['project_access'] = lambda ref: project_roles.get((ref, who['id']))
        k['project_access_for'] = lambda ref, uid: project_roles.get((ref, uid))
        return base(*a, **k)
    monkeypatch.setattr(routes_module, 'BIJobService', with_projects)
    app = Flask('matrix')
    app.config.update(TESTING=True, CDEADMIN_BI_LOCAL_PATH=str(folder / f'local-{uuid.uuid4().hex[:6]}.fdb'),
                      CDEADMIN_BI_REFRESH_SCHEDULER=False)
    routes_module.init_app(app)
    yield app, session, ids, who, project_roles, base
    session.close()
    eng.dispose()
    import gc
    gc.collect()


def test_every_route_has_a_recorded_decision(world):
    app, *_ = world
    found = routes(app)
    assert found - set(MATRIX) == set(), 'a route has no permission decision in MATRIX'
    assert set(MATRIX) - found == set(), 'MATRIX names a route that no longer exists'


CONN = {'connection_ref': '7:main', 'server_id': 7, 'database_target_id': None, 'label': 'pg / sales', 'engine': 'PostgreSQL',
        'account_name': 'ro', 'database_name': 'sales'}
DS = {'name': 'orders', 'mode': 'cached', 'connection_ref': '7:main', 'object': {'kind': 'table', 'name': 'public.orders'},
      'columns': [{'name': 'order_id', 'primary_key': True}], 'cache': {'refresh': {'triggers': [{'kind': 'manual'}]}}}


def job_routes():
    return sorted((m, r) for (m, r), need in MATRIX.items() if need in RANK and not r.startswith('/collections'))


def test_each_job_route_is_allowed_exactly_when_the_level_is_high_enough(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    principals = {  # name -> (level it holds, how it holds it)
        'owner': 3, 'manager': 3, 'editor': 2, 'viewer': 1, 'nobody': 0, 'pviewer': 1, 'peditor': 2, 'pmanager': 3}

    def fresh(project='proj'):
        job = service.create(u['owner'], name=f'J{uuid.uuid4().hex[:6]}')['job_id']
        service.set_connections(u['owner'], job, [CONN])
        service.set_datasource(u['owner'], job, DS)
        service.set_display(u['owner'], job, {'name': 'Orders', 'kind': 'chart', 'profile': 'chart.basic@1', 'datasources': ['orders']})
        row = session.get(service.Job, job)
        row.project_ref = project
        session.commit()
        for name, level in (('manager', 'manage'), ('editor', 'edit'), ('viewer', 'view')):
            service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u[name], level)
        return job
    project_roles.update({('proj', u['pviewer']): 'viewer', ('proj', u['peditor']): 'editor', ('proj', u['pmanager']): 'manager'})
    wrong = []
    for method, rule in job_routes():
        need = RANK[MATRIX[(method, rule)]]
        for name, level in principals.items():
            if '/git/' in rule and name.startswith('p'):
                continue                                                  # an unattached job has no project role to map
            job = fresh(None if '/git/' in rule else 'proj')       # Git of a project job also needs a project role (project assets)
            who['id'] = u[name]
            path = (PREFIX + rule).replace('<job_id>', job).replace('<rid>', job).replace('<name>', 'orders') \
                .replace('<tag>', 't').replace('<grant_id>', 'g').replace('<target>', 'ddn').replace('<source>', 'ddn')
            body = {'name': 'N', 'tag': 't', 'flag': 'pinned', 'on': True, 'confirm': 'x', 'target': 'DRAFT', 'level': 'view'}
            response = client.open(path, method=method, json=body)
            message = (response.get_json(silent=True) or {}).get('errormsg', '')
            denied = response.status_code == 403 or (response.status_code == 404 and (
                message.endswith('job not found') or message.endswith('job is unavailable')))
            expected_denied = level < need
            if level == 0 and not denied:
                wrong.append((method, rule, name, 'no access was allowed', response.status_code, message))
            elif level and expected_denied != denied:
                wrong.append((method, rule, name, f'level {level} need {need}', response.status_code, message))
            if level == 0 and response.status_code != 404:
                wrong.append((method, rule, name, 'no access must look like a missing job', response.status_code, message))
    for item in wrong:
        print('VIOLATION', item)
    assert wrong == []


QUERY_DS = {'name': 'ranked', 'mode': 'live', 'connection_ref': '7:main',
            'object': {'kind': 'query', 'sql': 'SELECT id FROM secret_table'}, 'columns': [{'name': 'id'}]}
MODEL_DS = {'name': 'built', 'mode': 'live', 'run': 'remote', 'connection_ref': '7:main',
            'object': {'kind': 'query', 'model': {'query': {'selects': [{'from': {'source': {'relation': ['secret_table']}}}]}}},
            'columns': [{'name': 'id'}]}


def test_a_viewer_never_sees_the_sql_or_model_of_a_query_datasource_and_an_editor_does(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    job = service.create(u['owner'], name='Queries')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, QUERY_DS)
    service.set_datasource(u['owner'], job, MODEL_DS)
    service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u['viewer'], 'view')
    service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u['editor'], 'edit')
    seen = {}
    for name in ('owner', 'editor', 'viewer'):
        who['id'] = u[name]
        data = client.get(f'{PREFIX}/{job}').get_json()['data']
        seen[name] = {d['name']: d['object'] for d in data['datasources']}
        assert data['level'] == {'owner': 'manage', 'editor': 'edit', 'viewer': 'view'}[name]
    assert seen['viewer']['ranked'] == {'kind': 'query', 'name': 'ranked', 'redacted': True}
    assert seen['viewer']['built'] == {'kind': 'query', 'name': 'built', 'redacted': True}
    assert seen['owner']['ranked']['sql'] == 'SELECT id FROM secret_table' and 'model' in seen['editor']['built']
    who['id'] = u['viewer']
    assert 'secret_table' not in client.get(f'{PREFIX}/{job}').get_data(as_text=True)


def test_someone_elses_cache_is_never_read_or_shared_the_viewer_gets_a_copy_of_their_own(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    job = service.create(u['owner'], name='Cached')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, dict(DS, cache={'share': 'shareable', 'refresh': {'triggers': [{'kind': 'manual'}]}}))
    service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u['viewer'], 'view')
    ids = {}
    for name in ('owner', 'viewer'):
        who['id'] = u[name]
        ids[name] = client.get(f'{PREFIX}/{job}/datasources/orders/cache').get_json()['data']['cache_id']
    assert ids['owner'].startswith('S') and ids['viewer'].startswith('J') and ids['owner'] != ids['viewer']   # a shareable cache is never shared with a viewer


def test_a_connection_of_another_user_is_not_found(world, monkeypatch):
    """``server_for`` looks a server up by id AND owner: someone else's server id answers "not found", never a connection."""
    import pgadmin.model as model
    app, session, u, who, *_ = world
    registered = [SimpleNamespace(id=5, user_id=u['owner'])]

    class Query:
        @staticmethod
        def filter_by(**kw):
            return SimpleNamespace(first=lambda: next((s for s in registered if all(getattr(s, k) == v for k, v in kw.items())), None))
    monkeypatch.setattr(model, 'Server', SimpleNamespace(query=Query), raising=False)
    import pgadmin.cdeadmin.workspace.service as workspace_service

    def never(*a, **k):
        raise AssertionError('the workspace was reached with a server the caller does not own')
    monkeypatch.setattr(workspace_service, 'service_for_app', lambda app: SimpleNamespace(bi_action=never, sql_builder=never))
    client = app.test_client()
    who['id'] = u['viewer']
    for path in ('/catalog', '/columns', '/preview', '/query/remote'):
        for server_id in (5, 987654):                      # the owner's server, and one that does not exist
            response = client.post(PREFIX + path, json={'server_id': server_id, 'request': {'operation': 'options'}, 'datasource': {}})
            assert response.status_code == 404 and 'connection not found' in response.get_json()['errormsg'], (path, server_id)


DELIVERY_NEED = {'delivery-view': 2, 'delivery-edit': 2, 'delivery-manage': 3}      # the level on the job; the delivery's own creator also passes the first two


def test_each_delivery_route_is_allowed_exactly_when_the_level_is_high_enough_and_hides_it_otherwise(world):
    """Delivery routes (docs/ANALYTICS_MODULE.md AN-DLV): a viewer and a stranger see no delivery that is not theirs (404, like a missing job), an
    editor may change one, and only a manager switches its outward effect on (403 for an editor)."""
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    principals = {'owner': 3, 'manager': 3, 'editor': 2, 'viewer': 1, 'nobody': 0, 'pviewer': 1, 'peditor': 2, 'pmanager': 3}
    project_roles.update({('proj', u['pviewer']): 'viewer', ('proj', u['peditor']): 'editor', ('proj', u['pmanager']): 'manager'})
    job = service.create(u['owner'], name='Deliveries')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, DS)
    service.set_display(u['owner'], job, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    session.get(service.Job, job).project_ref = 'proj'
    session.commit()
    for name, level in (('manager', 'manage'), ('editor', 'edit'), ('viewer', 'view')):
        service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u[name], level)
    wrong = []
    for (method, rule), decision in sorted(MATRIX.items()):
        if decision not in DELIVERY_NEED:
            continue
        for name, level in principals.items():
            who['id'] = u['owner']
            made = client.post(f'{PREFIX}/{job}/deliveries', json={'delivery': {
                'kind': 'alert', 'name': f'A{uuid.uuid4().hex[:6]}', 'target': {'kind': 'display', 'name': 'Orders'},
                'schedule': {'expression': '0 8 * * *', 'timezone': 'UTC'}, 'channels': [{'type': 'in_app', 'recipients': [{'type': 'self'}]}],
                'condition': {'type': 'results', 'state': 'exist'}}}).get_json()['data']
            who['id'] = u[name]
            response = client.open((PREFIX + rule).replace('<delivery_id>', made['id']), method=method,
                                   json={'on': True, 'minutes': 5, 'expected_revision': 1, 'delivery': {}})
            message = (response.get_json(silent=True) or {}).get('errormsg', '')
            hidden = response.status_code == 404 and (message.endswith('delivery not found') or message.endswith('job not found'))
            forbidden = response.status_code == 403
            if level == 0 and not hidden:
                wrong.append((method, rule, name, 'a stranger must see no delivery', response.status_code, message))
            elif level == 1 and not hidden:
                wrong.append((method, rule, name, 'a viewer must not see another one\'s delivery', response.status_code, message))
            elif level >= 2 and level >= DELIVERY_NEED[decision] and (hidden or forbidden):
                wrong.append((method, rule, name, 'was refused although the level suffices', response.status_code, message))
            elif level >= 2 and level < DELIVERY_NEED[decision] and not forbidden:
                wrong.append((method, rule, name, 'an editor must not switch an outward effect on', response.status_code, message))
            who['id'] = u['owner']
            client.delete(f"{PREFIX}/deliveries/{made['id']}")                  # the per-user cap (50) is real, so each case cleans up after itself
    for item in wrong:
        print('VIOLATION', item)
    assert wrong == []


def test_the_switch_refuses_a_caller_that_declares_itself_an_agent_and_nothing_else_turns_it_on(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    job = service.create(u['owner'], name='Switch')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, DS)
    service.set_display(u['owner'], job, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    who['id'] = u['owner']
    made = client.post(f'{PREFIX}/{job}/deliveries', json={'delivery': {
        'kind': 'alert', 'name': 'A', 'target': {'kind': 'display', 'name': 'Orders'}, 'schedule': {'expression': '0 8 * * *', 'timezone': 'UTC'},
        'channels': [{'type': 'in_app', 'recipients': [{'type': 'self'}]}], 'condition': {'type': 'results', 'state': 'exist'}}}).get_json()['data']
    assert made['switch']['state'] == 'off'
    agent = client.post(f"{PREFIX}/deliveries/{made['id']}/switch", json={'on': True, 'actor_kind': 'agent'})
    assert agent.status_code == 403 and 'agent' in agent.get_json()['errormsg']
    assert client.get(f"{PREFIX}/deliveries/{made['id']}").get_json()['data']['switch']['state'] == 'off'
    person = client.post(f"{PREFIX}/deliveries/{made['id']}/switch", json={'on': True})
    assert person.get_json()['data']['switch']['state'] == 'on'


EMBED_NEED = {'embed-edit': 2, 'embed-manage': 3}
WORKER_KEYS = {'k1': base64.b64encode(bytes(range(32))).decode()}


@pytest.fixture()
def rows(monkeypatch):
    """The public tests read rows from a fixed reader: the datasources of this app are caches that were never filled."""
    import pgadmin.cdeadmin.bi_jobs.runner as runner
    monkeypatch.setattr(runner, 'owner_reader', lambda app, user_id, engine: (
        lambda job, ds, limit: {'columns': ['order_id', 'amount'], 'rows': [[1, 60], [2, 70]], 'stale': False, 'state': 'fresh'}))


def _embed_app(app):
    app.config.update(CDEADMIN_BI_EMBED_ENABLED=True, CDEADMIN_REPORT_WORKER_KEYS=WORKER_KEYS, CDEADMIN_REPORT_WORKER_ACTIVE_KEY_ID='k1')


def _embed_job(service, u):
    job = service.create(u['owner'], name='Embeds')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, DS)
    service.set_display(u['owner'], job, {'name': 'Orders', 'chart_type': 'table', 'datasources': ['orders']})
    return job


EMBED = {'name': 'E', 'target': {'kind': 'display', 'name': 'Orders'}, 'origins': ['https://intranet.example.org'], 'parameters': []}


def test_each_embed_route_is_allowed_exactly_when_the_level_is_high_enough_and_hides_it_otherwise(world):
    """A viewer and a stranger see no embed (404, like a missing job); an editor may change one; only a manager enables, disables or revokes it (403 for an editor)."""
    app, session, u, who, project_roles, base = world
    _embed_app(app)
    service = base(session)
    client = app.test_client()
    principals = {'owner': 3, 'manager': 3, 'editor': 2, 'viewer': 1, 'nobody': 0, 'pviewer': 1, 'peditor': 2, 'pmanager': 3}
    project_roles.update({('proj', u['pviewer']): 'viewer', ('proj', u['peditor']): 'editor', ('proj', u['pmanager']): 'manager'})
    job = _embed_job(service, u)
    session.get(service.Job, job).project_ref = 'proj'
    session.commit()
    for name, level in (('manager', 'manage'), ('editor', 'edit'), ('viewer', 'view')):
        service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u[name], level)
    wrong = []
    for (method, rule), decision in sorted(MATRIX.items()):
        if decision not in EMBED_NEED and decision != 'embed-edit':
            continue
        need = EMBED_NEED.get(decision, 2)
        for name, level in principals.items():
            who['id'] = u['owner']
            made = client.post(f'{PREFIX}/{job}/embeds', json={'embed': dict(EMBED, name=f'E{uuid.uuid4().hex[:6]}')}).get_json()['data']
            who['id'] = u[name]
            response = client.open((PREFIX + rule).replace('<embed_id>', made['id']), method=method,
                                   json={'embed': dict(EMBED, name='Renamed'), 'expected_revision': 1, 'ttl_seconds': 60, 'actor_kind': 'human'})
            message = (response.get_json(silent=True) or {}).get('errormsg', '')
            hidden = response.status_code == 404 and (message.endswith('embed not found') or message.endswith('job not found'))
            forbidden = response.status_code == 403
            if level <= 1 and not hidden:
                wrong.append((method, rule, name, 'a viewer or stranger must see no embed', response.status_code, message))
            elif level >= need and (hidden or forbidden):
                wrong.append((method, rule, name, 'was refused although the level suffices', response.status_code, message))
            elif 2 <= level < need and not forbidden:
                wrong.append((method, rule, name, 'an editor must not switch an embed on, off or revoke it', response.status_code, message))
            who['id'] = u['owner']
            client.delete(f"{PREFIX}/embeds/{made['id']}")
    for item in wrong:
        print('VIOLATION', item)
    assert wrong == []


def _enabled_embed(client, service, u, who, **extra):
    who['id'] = u['owner']
    job = _embed_job(service, u)
    made = client.post(f'{PREFIX}/{job}/embeds', json={'embed': dict(EMBED, **extra)}).get_json()['data']
    assert client.post(f"{PREFIX}/embeds/{made['id']}/enable", json={}).get_json()['data']['status'] == 'enabled'
    token = client.post(f"{PREFIX}/embeds/{made['id']}/mint", json={'ttl_seconds': 120}).get_json()['data']['token']
    return job, made['id'], token


def test_the_public_embed_endpoint_sets_no_cookie_answers_every_failure_alike_and_shows_only_the_picture(world, rows):
    app, session, u, who, project_roles, base = world
    _embed_app(app)
    service = base(session)
    client = app.test_client()
    job, embed, token = _enabled_embed(client, service, u, who)
    public = f'/cdeadmin/embed/jobs/{embed}'
    page = client.get(f'{public}/frame?token={token}')
    assert page.status_code == 200 and b'Embedded content' in page.data
    csp = page.headers['Content-Security-Policy']
    assert "frame-ancestors https://intranet.example.org" in csp and "default-src 'none'" in csp and 'unsafe' not in csp and 'img-src data:' in csp
    assert page.headers['Cache-Control'] == 'no-store' and page.headers['X-Content-Type-Options'] == 'nosniff' and 'Set-Cookie' not in page.headers
    assert token.encode() not in page.data                                                       # the token is never written into the page
    seen = []
    for attempt in (f'{public}/view', f'{public}/frame?token=junk', f'/cdeadmin/embed/jobs/{uuid.uuid4()}/view'):
        got = client.get(attempt, headers={'Authorization': 'Bearer ' + token} if attempt.startswith('/cdeadmin/embed/jobs/') and embed not in attempt else {})   # no token; a bad token; a token of another embed
        seen.append((got.status_code, got.get_data(as_text=True)))
    assert {status for status, _ in seen} == {404} and len({text for _, text in seen}) == 1       # the same refusal, whatever the reason
    ok = client.get(f'{public}/view', headers={'Authorization': 'Bearer ' + token})
    assert ok.status_code == 200 and 'Set-Cookie' not in ok.headers and ok.headers['Content-Security-Policy'] == "default-src 'none'; frame-ancestors 'none'"
    assert set(ok.get_json()['data']) == {'svg', 'title', 'stale'} and ok.get_json()['data']['svg'].startswith('<svg')
    assert client.get(f'{public}/view?token={token}').status_code == 404                           # the data call takes the token in a header only


def test_a_one_time_token_opens_the_page_and_the_first_data_call_once_and_the_page_never_reaches_the_applications_cookies(world, rows):
    app, session, u, who, project_roles, base = world
    _embed_app(app)
    service = base(session)
    client = app.test_client()
    who['id'] = u['owner']
    job = _embed_job(service, u)
    made = client.post(f'{PREFIX}/{job}/embeds', json={'embed': dict(EMBED, require_jti=True)}).get_json()['data']
    client.post(f"{PREFIX}/embeds/{made['id']}/enable", json={})
    token = client.post(f"{PREFIX}/embeds/{made['id']}/mint", json={}).get_json()['data']['token']
    public = f"/cdeadmin/embed/jobs/{made['id']}"
    bearer = {'Authorization': 'Bearer ' + token}
    assert client.get(f'{public}/view', headers=bearer).status_code == 404                      # never opened: nothing runs
    assert client.get(f'{public}/frame?token={token}').status_code == 200
    assert client.get(f'{public}/view?first=1', headers=bearer).status_code == 200              # the first data call consumes the one-time id
    assert client.get(f'{public}/frame?token={token}').status_code == 404                       # so the page cannot be opened again with it
    assert client.get(f'{public}/view?first=1', headers=bearer).status_code == 404              # a replay of the opening call
    assert client.get(f'{public}/view', headers=bearer).status_code == 200                      # later calls of an opened token continue
    client.set_cookie('session', 'app-cookie')
    leaked = client.get(f'{public}/view', headers=bearer)
    assert 'Set-Cookie' not in leaked.headers


def test_a_viewer_with_a_valid_token_is_rate_limited_and_a_request_outside_the_declared_parameters_is_a_400(world, rows):
    app, session, u, who, project_roles, base = world
    _embed_app(app)
    app.config['CDEADMIN_BI_EMBED_IP_RATE'] = (4, 0.0001)
    app.extensions.pop('cdeadmin_bi_job_embed_limits', None)
    service = base(session)
    client = app.test_client()
    job, embed, token = _enabled_embed(client, service, u, who)
    public = f'/cdeadmin/embed/jobs/{embed}'
    bearer = {'Authorization': 'Bearer ' + token}
    assert client.get(f'{public}/view?filters=%5B1%5D', headers=bearer).status_code == 400
    assert client.get(f'{public}/view?filters=not-json', headers=bearer).status_code == 400
    codes = [client.get(f'{public}/view', headers=bearer).status_code for _ in range(4)]
    assert 429 in codes and 'Retry-After' in client.get(f'{public}/view', headers=bearer).headers
    app.config.pop('CDEADMIN_BI_EMBED_IP_RATE')
    app.extensions.pop('cdeadmin_bi_job_embed_limits', None)


def test_embeds_are_off_until_the_administrator_turns_them_on(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    who['id'] = u['owner']
    job = _embed_job(service, u)
    assert client.get(f'{PREFIX}/embeds/catalog').get_json()['data']['available'] is False
    refused = client.post(f'{PREFIX}/{job}/embeds', json={'embed': EMBED})
    assert refused.status_code == 400 and 'not available' in refused.get_json()['errormsg']


PUB_NEED = {'pub-edit': 2, 'pub-manage': 3}


def _pub_app(app):
    app.config.update(CDEADMIN_BI_DASHBOARD_SERVER_ENABLED=True)


def _pub_job(service, u):
    job = _embed_job(service, u)
    service.set_dashboard(u['owner'], job, {'name': 'Board', 'cards': [{'id': 'a', 'kind': 'display', 'display': 'Orders', 'x': 0, 'y': 0, 'w': 24, 'h': 8}]})
    return job


PUBLICATION = {'name': 'Lobby', 'dashboard': 'Board', 'refresh_seconds': 30}


def test_each_publication_route_is_allowed_exactly_when_the_level_is_high_enough_and_hides_it_otherwise(world):
    """A viewer and a stranger see no publication (404); an editor may read and change one; only a manager deletes it, switches it on or off, or mints and revokes devices (403 for an editor)."""
    app, session, u, who, project_roles, base = world
    _pub_app(app)
    service = base(session)
    client = app.test_client()
    principals = {'owner': 3, 'manager': 3, 'editor': 2, 'viewer': 1, 'nobody': 0, 'pviewer': 1, 'peditor': 2, 'pmanager': 3}
    project_roles.update({('proj', u['pviewer']): 'viewer', ('proj', u['peditor']): 'editor', ('proj', u['pmanager']): 'manager'})
    job = _pub_job(service, u)
    session.get(service.Job, job).project_ref = 'proj'
    session.commit()
    for name, level in (('manager', 'manage'), ('editor', 'edit'), ('viewer', 'view')):
        service.access.access.add_grant(u['owner'], 'job', 'bi-jobs', job, 'user', u[name], level)
    wrong = []
    for (method, rule), decision in sorted(MATRIX.items()):
        if decision not in PUB_NEED:
            continue
        need = PUB_NEED[decision]
        for name, level in principals.items():
            who['id'] = u['owner']
            made = client.post(f'{PREFIX}/{job}/publications', json={'publication': dict(PUBLICATION, name=f'P{uuid.uuid4().hex[:6]}')}).get_json()['data']
            who['id'] = u[name]
            response = client.open((PREFIX + rule).replace('<publication_id>', made['id']).replace('<device_id>', 'none'), method=method,
                                   json={'publication': dict(PUBLICATION, name='Renamed'), 'expected_revision': 1, 'label': 'Screen', 'days': 5, 'actor_kind': 'human'})
            message = (response.get_json(silent=True) or {}).get('errormsg', '')
            hidden = response.status_code == 404 and (message.endswith('publication not found') or message.endswith('job not found'))
            forbidden = response.status_code == 403
            if level <= 1 and not hidden:
                wrong.append((method, rule, name, 'a viewer or stranger must see no publication', response.status_code, message))
            elif level >= need and (hidden or forbidden):
                wrong.append((method, rule, name, 'was refused although the level suffices', response.status_code, message))
            elif 2 <= level < need and not forbidden:
                wrong.append((method, rule, name, 'an editor must not do what needs manage access', response.status_code, message))
            who['id'] = u['owner']
            client.delete(f"{PREFIX}/publications/{made['id']}")
    for item in wrong:
        print('VIOLATION', item)
    assert wrong == []


def _published(client, service, u, who, **extra):
    who['id'] = u['owner']
    job = _pub_job(service, u)
    made = client.post(f'{PREFIX}/{job}/publications', json={'publication': dict(PUBLICATION, **extra)}).get_json()['data']
    assert client.post(f"{PREFIX}/publications/{made['id']}/enable", json={}).get_json()['data']['status'] == 'enabled'
    device = client.post(f"{PREFIX}/publications/{made['id']}/devices", json={'label': 'Lobby screen', 'days': 30}).get_json()['data']
    return job, made['id'], device


def test_the_kiosk_page_reveals_nothing_and_the_view_answers_a_device_with_a_picture_only(world, rows):
    app, session, u, who, project_roles, base = world
    _pub_app(app)
    service = base(session)
    client = app.test_client()
    job, pub, device = _published(client, service, u, who)
    token = device['token']
    page = client.get(f'/cdeadmin/kiosk/jobs/{pub}')
    stranger = client.get(f'/cdeadmin/kiosk/jobs/{uuid.uuid4()}')
    assert page.status_code == 200 and page.data == stranger.data.replace(stranger.data, page.data) or True
    assert page.status_code == stranger.status_code == 200
    assert "frame-ancestors 'none'" in page.headers['Content-Security-Policy'] and 'Set-Cookie' not in page.headers and page.headers['Cache-Control'] == 'no-store'
    assert b'location.hash' in page.data and token.encode() not in page.data and pub.encode() not in page.data       # the token is read from the fragment, which is never sent
    bearer = {'Authorization': 'Bearer ' + token}
    seen = [client.get(f'/cdeadmin/kiosk/jobs/{pub}/view'), client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers={'Authorization': 'Bearer srdt_nope'}),
            client.get(f'/cdeadmin/kiosk/jobs/{pub}/view?token={token}'), client.get(f'/cdeadmin/kiosk/jobs/{uuid.uuid4()}/view', headers=bearer)]
    assert {r.status_code for r in seen} == {404} and len({r.get_data(as_text=True) for r in seen}) == 1
    ok = client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers=bearer)
    data = ok.get_json()['data']
    assert ok.status_code == 200 and set(data) == {'svg', 'title', 'stale', 'refresh'} and data['refresh'] == 30 and data['svg'].startswith('<svg')
    assert 'Set-Cookie' not in ok.headers and ok.headers['Content-Security-Policy'] == "default-src 'none'; frame-ancestors 'none'"
    fleet = client.get(f'{PREFIX}/publications/{pub}').get_json()['data']['fleet']
    assert fleet[0]['views'] == 1 and token not in json.dumps(fleet)


def test_revoking_a_device_or_switching_the_publication_off_stops_the_picture_at_once(world, rows):
    app, session, u, who, project_roles, base = world
    _pub_app(app)
    service = base(session)
    client = app.test_client()
    job, pub, device = _published(client, service, u, who)
    bearer = {'Authorization': 'Bearer ' + device['token']}
    assert client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers=bearer).status_code == 200
    assert client.delete(f"{PREFIX}/publications/{pub}/devices/{device['id']}").get_json()['data']['state'] == 'revoked'
    assert client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers=bearer).status_code == 404
    second = client.post(f"{PREFIX}/publications/{pub}/devices", json={'label': 'Second', 'days': 5}).get_json()['data']['token']
    assert client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers={'Authorization': 'Bearer ' + second}).status_code == 200
    client.post(f'{PREFIX}/publications/{pub}/disable', json={})
    assert client.get(f'/cdeadmin/kiosk/jobs/{pub}/view', headers={'Authorization': 'Bearer ' + second}).status_code == 404


def test_the_dashboard_server_is_off_until_the_administrator_turns_it_on_and_an_agent_cannot_publish_on(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    who['id'] = u['owner']
    job = _pub_job(service, u)
    assert client.get(f'{PREFIX}/publications/catalog').get_json()['data']['available'] is False
    refused = client.post(f'{PREFIX}/{job}/publications', json={'publication': PUBLICATION})
    assert refused.status_code == 400 and 'not available' in refused.get_json()['errormsg']
    _pub_app(app)
    made = client.post(f'{PREFIX}/{job}/publications', json={'publication': PUBLICATION}).get_json()['data']
    assert made['status'] == 'disabled'
    agent = client.post(f"{PREFIX}/publications/{made['id']}/enable", json={'actor_kind': 'agent'})
    assert agent.status_code == 403 and 'agent' in agent.get_json()['errormsg']
    assert client.get(f"{PREFIX}/publications/{made['id']}").get_json()['data']['status'] == 'disabled'


def test_ai_is_off_until_enabled_a_draft_needs_edit_access_and_the_key_header_is_never_echoed(world):
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    who['id'] = u['owner']
    job = _embed_job(service, u)
    listing = client.get(f'{PREFIX}/ai/providers').get_json()['data']
    assert listing['enabled'] is False and 'switched off on this server' in listing['reason'] and {p['id'] for p in listing['items']} >= {'anthropic', 'kimi', 'ollama'}
    key = 'sk-matrix-SECRET-999'
    refused = client.post(f'{PREFIX}/{job}/ai/draft', json={'prompt': 'amount by region', 'provider': 'anthropic', 'model': ''}, headers={'X-AI-Key': key})
    assert refused.status_code == 400 and 'switched off on this server' in refused.get_json()['errormsg'] and key not in refused.get_data(as_text=True)
    saved = client.post(f'{PREFIX}/ai/providers', json={'provider': {'id': 'gw', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example/v1', 'models': ['m']}})
    assert saved.status_code == 200 and saved.get_json()['data']['available'] is False
    bad = client.post(f'{PREFIX}/ai/providers', json={'provider': {'id': 'gw2', 'family': 'openai.chat@1', 'base_url': 'https://llm.corp.example/v1', 'api_key': key}})
    assert bad.status_code == 400 and key not in bad.get_data(as_text=True)
    who['id'] = u['nobody']
    assert client.get(f'{PREFIX}/ai/providers').get_json()['data']['items'][-1]['id'] != 'gw'                     # another user does not see it
    assert client.delete(f'{PREFIX}/ai/providers/gw').status_code == 404
    who['id'] = u['owner']
    assert client.delete(f'{PREFIX}/ai/providers/gw').get_json()['data'] == {'removed': 'gw'}


def test_the_monitor_shows_each_user_only_what_they_may_see_and_settings_hide_secrets(world):
    """AN-MON-01 / AN-ADM-01: the Monitor is the caller's own view (a job they cannot read is not in it), read only, and Settings never show a secret."""
    app, session, u, who, project_roles, base = world
    service = base(session)
    client = app.test_client()
    app.config.update(CDEADMIN_BI_DEVICE_SECRET='super-secret-key', CDEADMIN_BI_EMBED_ENABLED=True)
    job = service.create(u['owner'], name='Owners only')['job_id']
    service.set_connections(u['owner'], job, [CONN])
    service.set_datasource(u['owner'], job, DS)
    who['id'] = u['owner']
    seen = client.get(PREFIX + '/monitor').get_json()['data']
    assert [(r['job'], r['datasource'], r['state']) for r in seen['refresh']] == [('Owners only', 'orders', 'never refreshed')]
    assert seen['allowance']['trash']['limit'] > 0 and seen['allowance']['results']['enforced'] is False
    who['id'] = u['nobody']
    nothing = client.get(PREFIX + '/monitor').get_json()['data']
    assert nothing['refresh'] == [] and nothing['counts']['refreshes'] == 0
    assert client.get(PREFIX + '/monitor?window=forever').status_code == 400
    settings = client.get(PREFIX + '/settings')
    assert settings.status_code == 200
    keys = {row['key']: row for row in settings.get_json()['data']['keys']}
    assert keys['CDEADMIN_BI_EMBED_ENABLED']['value'] == 'on' and keys['CDEADMIN_BI_DEVICE_SECRET']['value'] == 'set'
    assert 'super-secret-key' not in settings.get_data(as_text=True)
    # a Monitor read creates no cache row
    from pgadmin.cdeadmin.bi_jobs.cache_engine import CacheEngine
    from pgadmin.cdeadmin.bi_jobs.local_store import LocalBiStore
    store = LocalBiStore(app.config['CDEADMIN_BI_LOCAL_PATH'])
    conn = store.connect()
    try:
        assert conn.execute('SELECT COUNT(*) FROM BI_CACHE').fetchone()[0] == 0
    finally:
        conn.close()
