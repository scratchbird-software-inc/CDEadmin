"""The Project Manager's people directory (docs/PROJECT_MANAGER.md PM-D17): people, teams, the management tree and sources (a database, a file, an HR export). Real
embedded Firebird stores."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.people import People
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreConflict, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.work_items import WorkItems


@pytest.fixture
def store(tmp_path):
    work = WorkStore(tmp_path / 'work.fdb')
    try:
        work.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    return work


@pytest.fixture
def people(store):
    return People(store)


def test_a_person_has_contact_details_hours_and_a_kind_and_the_same_robin_user_is_not_listed_twice(people):
    ann = people.add_person('Ann Lee', email='ann@example.com', title='DBA', kind='person', robin_user_id=7, capacity_hours=32, timezone_name='America/Toronto')
    assert ann['status'] == 'active' and ann['capacity_hours'] == 32 and ann['version'] == 1 and 'name_key' not in ann
    assert people.find_by_name('  ann   LEE ')['id'] == ann['id'] and people.find_by_user(7)['id'] == ann['id'] and people.find_by_name('nobody') is None
    with pytest.raises(WorkStoreError, match='already in the directory'):
        people.add_person('Ann Again', robin_user_id=7)
    with pytest.raises(WorkStoreError, match='not an email'):
        people.add_person('Bad', email='nope')
    with pytest.raises(WorkStoreError, match='0 to 168'):
        people.add_person('Bad', capacity_hours=500)
    with pytest.raises(WorkStoreError, match='kind is one of'):
        people.add_person('Bad', kind='robot')
    assert people.add_person('Select Smith')['display_name'] == 'Select Smith'                     # a name is a name, never read as SQL
    done = people.update_person(ann['id'], version=1, title='Senior DBA', status='inactive')
    assert done['title'] == 'Senior DBA' and done['status'] == 'inactive' and done['version'] == 2
    with pytest.raises(WorkStoreConflict):
        people.update_person(ann['id'], version=1, title='Stale')
    assert [p['display_name'] for p in people.list_people(status='active')] == ['Select Smith']
    assert [p['display_name'] for p in people.list_people(query='senior')] == ['Ann Lee']
    assert people.update_person(ann['id'], version=2, robin_user_id=None)['robin_user_id'] is None


def test_the_management_tree_has_one_manager_each_no_loops_and_reads_chains_and_reports(people):
    ceo, vp, lead, dev = (people.add_person(n)['id'] for n in ('Cy CEO', 'Vi VP', 'Lee Lead', 'Dev Dee'))
    people.set_manager(vp, ceo)
    people.set_manager(lead, vp)
    people.set_manager(dev, lead)
    assert [p['display_name'] for p in people.chain(dev)] == ['Lee Lead', 'Vi VP', 'Cy CEO']
    assert [p['display_name'] for p in people.reports(ceo)] == ['Vi VP']
    assert sorted(p['display_name'] for p in people.reports(ceo, direct=False)) == ['Dev Dee', 'Lee Lead', 'Vi VP']
    with pytest.raises(WorkStoreError, match='loop'):
        people.set_manager(ceo, dev)
    with pytest.raises(WorkStoreError, match='manage themselves'):
        people.set_manager(ceo, ceo)
    with pytest.raises(WorkStoreNotFound):
        people.set_manager(dev, 'nope')
    tree = people.tree()
    assert [n['display_name'] for n in tree] == ['Cy CEO'] and tree[0]['span'] == 1 and tree[0]['reports'][0]['reports'][0]['reports'][0]['display_name'] == 'Dev Dee'
    assert people.tree(lead)[0]['span'] == 1 and people.tree(include_inactive=True)
    people.update_person(dev, version=2, status='inactive')                                            # inactive people are left out of the tree unless asked for
    assert people.tree(lead)[0]['span'] == 0
    assert people.tree(lead, include_inactive=True)[0]['span'] == 1
    assert people.set_manager(dev, None)['manager_id'] is None
    assert people.get_person(lead)['chain'][0]['display_name'] == 'Vi VP'


def test_teams_nest_have_a_lead_and_members_with_roles_and_cannot_loop(people):
    ann, bob, cy = (people.add_person(n)['id'] for n in ('Ann', 'Bob', 'Cy'))
    eng = people.add_team('Engineering', kind='department')
    db = people.add_team('Database', parent_id=eng['id'], lead_id=ann)
    assert people.members(db['id'])[0]['role'] == 'lead'
    people.add_member(db['id'], bob)
    people.add_member(eng['id'], cy, 'deputy')
    assert sorted(m['display_name'] for m in people.members(eng['id'], include_teams_inside=True)) == ['Ann', 'Bob', 'Cy']
    assert [m['display_name'] for m in people.members(eng['id'])] == ['Cy']
    people.add_member(db['id'], bob, 'lead')                                                          # a new lead replaces the old one
    now = {m['display_name']: m['role'] for m in people.members(db['id'])}
    assert now == {'Ann': 'member', 'Bob': 'lead'} and people.get_team(db['id'])['lead_id'] == bob
    with pytest.raises(WorkStoreError, match='loop'):
        people.update_team(eng['id'], version=1, parent_id=db['id'])
    with pytest.raises(WorkStoreError, match='already a team called database'):
        people.add_team('database', parent_id=eng['id'])
    assert people.add_team('Database')['name'] == 'Database'                                          # the same name elsewhere in the tree is fine
    tree = people.team_tree()
    assert [t['name'] for t in tree] == ['Database', 'Engineering'] and tree[1]['teams'][0]['name'] == 'Database' and tree[1]['teams'][0]['member_count'] == 2
    assert [t['name'] for t in people.teams_of(bob)] == ['Database']
    with pytest.raises(WorkStoreError, match='teams inside it'):
        people.delete_team(eng['id'], version=1)
    people.remove_member(db['id'], bob)
    assert people.get_team(db['id'])['lead_id'] is None
    with pytest.raises(WorkStoreNotFound):
        people.remove_member(db['id'], bob)
    assert people.delete_team(db['id'], version=people.get_team(db['id'])['version'])['deleted'] == db['id']
    assert people.list_people(team_id=eng['id'])[0]['display_name'] == 'Cy'


def test_resources_show_hours_and_the_open_work_given_to_a_person_by_name(people, store):
    ann = people.add_person('Ann Lee', capacity_hours=30)
    people.add_person('Bob')
    items = WorkItems(store)
    items.create(1, 'Rotate keys', assignee='ann lee', due_on='2020-01-01')
    done = items.create(1, 'Old', assignee='Ann Lee')
    items.update(1, done['id'], version=1, status='done')
    items.create(1, 'Plan', assignee='Ann Lee', due_on='2999-01-01')
    rows = {r['display_name']: r for r in people.resources()}
    assert rows['Ann Lee']['capacity_hours'] == 30 and rows['Ann Lee']['open_items'] == 2 and rows['Ann Lee']['overdue_items'] == 1 and rows['Bob']['open_items'] == 0
    assert ann['id']


HR = [
    {'EMP_ID': 'e1', 'FULL_NAME': 'Cy CEO', 'MAIL': 'cy@example.com', 'JOB': 'CEO', 'BOSS': '', 'DEPT': 'Executive', 'ACTIVE': 'Y', 'HOURS': '40'},
    {'EMP_ID': 'e2', 'FULL_NAME': 'Vi VP', 'MAIL': 'vi@example.com', 'JOB': 'VP', 'BOSS': 'e1', 'DEPT': 'Executive;Engineering', 'ACTIVE': 'Y', 'HOURS': '40'},
    {'EMP_ID': 'e3', 'FULL_NAME': 'Lee Lead', 'MAIL': 'lee@example.com', 'JOB': 'Lead', 'BOSS': 'e2', 'DEPT': 'Engineering', 'ACTIVE': 'Y', 'HOURS': '35'},
]
MAP = {'external_id': 'EMP_ID', 'display_name': 'FULL_NAME', 'email': 'MAIL', 'title': 'JOB', 'manager': 'BOSS', 'teams': 'DEPT', 'status': 'ACTIVE', 'capacity_hours': 'HOURS'}


def test_a_source_plans_before_it_changes_anything_then_adds_people_managers_and_teams(people):
    src = people.add_source('HR', 'database', connection_ref='3', object_name='HR.EMPLOYEES', mapping=MAP, full_sync=True)
    plan = people.plan(src['id'], HR)
    assert plan['counts'] == {'add': 3, 'update': 0, 'unchanged': 0, 'error': 0, 'deactivate': 0} and people.list_people() == []        # a plan changes nothing
    done = people.apply(src['id'], plan)
    assert done == {'added': 3, 'updated': 0, 'deactivated': 0, 'skipped': 0}
    lee = people.find_by_name('Lee Lead')
    assert lee['capacity_hours'] == 35 and lee['source_id'] == src['id'] and lee['external_id'] == 'e3'
    assert [p['display_name'] for p in people.chain(lee['id'])] == ['Vi VP', 'Cy CEO']
    assert sorted(t['name'] for t in people.list_teams()) == ['Engineering', 'Executive'] and [m['display_name'] for m in people.members(people.list_teams()[0]['id'])]
    assert people.source(src['id'])['last_result'] == '3 added, 0 updated, 0 deactivated'
    again = people.plan(src['id'], HR)
    assert again['counts']['unchanged'] == 3 and people.apply(src['id'], again)['added'] == 0                     # applying the same rows again changes nothing
    assert len(people.list_teams()) == 2 and len(people.members(people.list_teams()[0]['id'])) in (1, 2)


def test_a_changed_row_is_an_update_a_missing_row_becomes_inactive_never_deleted_and_hand_kept_people_are_left_alone(people):
    src = people.add_source('HR', 'database', connection_ref='3', object_name='HR.EMPLOYEES', mapping=MAP, full_sync=True)
    people.apply(src['id'], people.plan(src['id'], HR))
    hand = people.add_person('Hand Kept')
    changed = [dict(HR[0], JOB='Chair'), dict(HR[1], ACTIVE='N')]                                              # e3 is no longer listed
    plan = people.plan(src['id'], changed)
    assert plan['counts'] == {'add': 0, 'update': 2, 'unchanged': 0, 'error': 0, 'deactivate': 1}
    assert plan['items'][0]['changes'] == {'title': ['CEO', 'Chair']} and plan['missing'][0]['display_name'] == 'Lee Lead'
    assert people.apply(src['id'], plan)['deactivated'] == 1
    assert people.find_by_name('Lee Lead')['status'] == 'inactive' and people.find_by_name('Vi VP')['status'] == 'inactive' and people.find_by_name('Cy CEO')['title'] == 'Chair'
    assert people.find_by_name('Hand Kept')['status'] == 'active' and hand['id']
    assert people.plan(src['id'], changed, full_sync=False)['counts']['deactivate'] == 0                       # not a full sync: nobody is deactivated


def test_a_source_refuses_bad_rows_and_bad_setup_and_a_removed_source_keeps_its_people(people):
    with pytest.raises(WorkStoreError, match='needs a connection'):
        people.add_source('x', 'database', mapping=MAP)
    with pytest.raises(WorkStoreError, match='which column holds the name'):
        people.add_source('x', 'file', mapping={'external_id': 'a'})
    with pytest.raises(WorkStoreError, match='Unknown mapping field'):
        people.add_source('x', 'file', mapping={'external_id': 'a', 'display_name': 'b', 'salary': 'c'})
    src = people.add_source('Sheet', 'file', mapping=MAP)
    bad = [HR[0], dict(HR[0], FULL_NAME='Dup'), dict(HR[1], MAIL='nope'), dict(HR[2], EMP_ID=''), dict(HR[2], FULL_NAME='')]
    plan = people.plan(src['id'], bad)
    assert plan['counts']['add'] == 1 and plan['counts']['error'] == 4
    assert [i['error'] for i in plan['items'] if i['action'] == 'error'][:2] == ['The identifier e1 appears twice in the source.', '"nope" is not an email address.']
    people.apply(src['id'], plan)
    assert people.apply(src['id'], plan)['skipped'] == 4
    with pytest.raises(WorkStoreError, match='another source'):
        people.apply(src['id'], dict(plan, source_id='other'))
    people.remove_source(src['id'])
    assert people.find_by_name('Cy CEO')['source_id'] is None and people.sources() == []
    with pytest.raises(WorkStoreNotFound):
        people.source(src['id'])


def test_a_manager_loop_in_a_source_is_refused_not_applied(people):
    src = people.add_source('HR', 'file', mapping=MAP)
    loop = [dict(HR[0], BOSS='e2'), dict(HR[1], BOSS='e1')]
    people.apply(src['id'], people.plan(src['id'], loop))
    a, b = people.find_by_name('Cy CEO'), people.find_by_name('Vi VP')
    assert sum(1 for p in (a, b) if p['manager_id']) == 1                                                       # one of the two links is kept; never both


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
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    app = Flask('people')
    app._cdeadmin_incidents = Incidents(store)
    routes.init_app(app)
    return types.SimpleNamespace(app=app, client=app.test_client())


def test_the_routes_keep_people_teams_the_tree_and_sync_a_database_source(api):
    c = api.client
    cy = c.post('/cdeadmin/work/people', json={'display_name': 'Cy', 'email': 'cy@example.com'}).get_json()['data']
    vi = c.post('/cdeadmin/work/people', json={'display_name': 'Vi', 'manager_id': cy['id']}).get_json()['data']
    assert c.put('/cdeadmin/work/people/%s/manager' % cy['id'], json={'manager_id': vi['id']}).status_code == 400            # a loop
    assert c.put('/cdeadmin/work/people/%s' % cy['id'], json={'version': 9, 'title': 'x'}).status_code == 409
    assert c.get('/cdeadmin/work/people/%s' % vi['id']).get_json()['data']['chain'][0]['display_name'] == 'Cy'
    tree = c.get('/cdeadmin/work/people/tree').get_json()['data']['tree']
    assert tree[0]['display_name'] == 'Cy' and tree[0]['reports'][0]['display_name'] == 'Vi'
    team = c.post('/cdeadmin/work/teams', json={'name': 'Ops', 'lead_id': cy['id']}).get_json()['data']
    assert c.post('/cdeadmin/work/teams/%s/members' % team['id'], json={'person_id': vi['id']}).status_code == 200
    assert [m['display_name'] for m in c.get('/cdeadmin/work/teams/%s' % team['id']).get_json()['data']['members']] == ['Cy', 'Vi']
    assert c.get('/cdeadmin/work/teams').get_json()['data']['tree'][0]['member_count'] == 2
    assert c.get('/cdeadmin/work/people/resources').get_json()['data']['items'][0]['capacity_hours'] == 40
    src = c.post('/cdeadmin/work/people/sources', json={'name': 'HR', 'kind': 'database', 'connection_ref': '3', 'object_name': 'HR.EMPLOYEES', 'mapping': MAP, 'full_sync': True}).get_json()['data']
    seen = {}
    api.app._cdeadmin_people_reader = lambda uid, server, obj, cols: seen.update(uid=uid, server=server, obj=obj, cols=cols) or HR
    planned = c.post('/cdeadmin/work/people/sources/%s/sync' % src['id'], json={}).get_json()['data']
    assert planned['applied'] is None and planned['plan']['counts']['add'] == 3 and seen == {'uid': 7, 'server': '3', 'obj': 'HR.EMPLOYEES', 'cols': sorted(MAP.values())}
    assert len(c.get('/cdeadmin/work/people').get_json()['data']['items']) == 2
    applied = c.post('/cdeadmin/work/people/sources/%s/sync' % src['id'], json={'apply': True}).get_json()['data']
    assert applied['applied']['added'] == 3 and len(c.get('/cdeadmin/work/people').get_json()['data']['items']) == 5
    api.app._cdeadmin_people_reader = lambda *a: 1 / 0
    failed = c.post('/cdeadmin/work/people/sources/%s/sync' % src['id'], json={})
    assert failed.status_code == 400 and 'could not be read' in failed.get_json()['errormsg']
    sheet = c.post('/cdeadmin/work/people/sources', json={'name': 'File', 'kind': 'file', 'mapping': MAP}).get_json()['data']
    assert c.post('/cdeadmin/work/people/sources/%s/sync' % sheet['id'], json={}).status_code == 400
    assert c.post('/cdeadmin/work/people/sources/%s/apply' % sheet['id'], json={'rows': HR}).get_json()['data']['added'] == 3
    assert c.delete('/cdeadmin/work/people/sources/%s' % sheet['id']).status_code == 200
