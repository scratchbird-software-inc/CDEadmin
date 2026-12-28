"""Who may see and change what in the Project Manager, and sharing with a person, a team or everyone (docs/PROJECT_MANAGER.md PM-D6 as superseded 2026-12-28). Real
embedded Firebird stores."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.access import Access, NoAccess, holds
from pgadmin.cdeadmin.work_store.incidents import Incidents
from pgadmin.cdeadmin.work_store.people import People
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError, WorkStoreNotFound
from pgadmin.cdeadmin.work_store.support import Handover, OnCall, Runbooks
from pgadmin.cdeadmin.work_store.work_items import WorkItems


@pytest.fixture
def world(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    people = People(store)
    access = Access(store, people)
    return types.SimpleNamespace(store=store, people=people, access=access, incidents=Incidents(store, access=access), items=WorkItems(store, access=access),
                                 rota=OnCall(store, access=access), books=Runbooks(store, access=access), handover=Handover(store, access=access))


def test_capabilities_come_from_the_user_and_an_unreadable_one_is_none():
    assert holds(types.SimpleNamespace(has_permission=lambda p: p == 'pm.share'), 'pm.share') is True
    assert holds(types.SimpleNamespace(has_permission=lambda p: False), 'pm.share') is False
    assert holds(types.SimpleNamespace(has_permission=lambda p: 1 / 0), 'pm.share') is False
    assert holds(types.SimpleNamespace(), 'pm.share') is False
    assert holds(types.SimpleNamespace(has_role=lambda r: r == 'Administrator'), 'pm.share') is True


def test_a_record_is_its_owners_until_shared_and_a_stranger_cannot_tell_it_exists(world):
    inc = world.incidents.start(7, 'Outage')
    with pytest.raises(WorkStoreNotFound):
        world.incidents.get(8, inc['id'])
    assert world.incidents.list(8) == []
    with pytest.raises(WorkStoreNotFound):
        world.access.share(8, 7, 'incident', inc['id'], 'user', '9', 'view')              # not yours to share, and not yours to know of


def test_sharing_with_a_user_gives_view_edit_or_manage_and_each_level_gates_what_the_person_may_do(world):
    inc = world.incidents.start(7, 'Outage')
    world.access.share(7, 7, 'incident', inc['id'], 'user', '8', 'view')
    assert world.incidents.get(8, inc['id'])['title'] == 'Outage' and [i['id'] for i in world.incidents.list(8)] == [inc['id']]
    with pytest.raises(NoAccess, match='only view'):
        world.incidents.add_note(8, inc['id'], 'a note')
    world.access.share(7, 7, 'incident', inc['id'], 'user', '8', 'edit')                      # the same grant is raised, not duplicated
    assert len(world.access.grants_on(7, 'incident', inc['id'], 7)) == 1
    assert world.incidents.add_note(8, inc['id'], 'seen it')['timeline'][-1]['text'] == 'seen it'
    with pytest.raises(NoAccess, match='manage'):
        world.access.share(8, 7, 'incident', inc['id'], 'user', '9', 'view')
    world.access.share(7, 7, 'incident', inc['id'], 'user', '8', 'manage')
    world.access.share(8, 7, 'incident', inc['id'], 'user', '9', 'view')                      # a manager may share onward
    assert world.incidents.get(9, inc['id'])['id'] == inc['id']
    grant = world.access.grants_on(7, 'incident', inc['id'], 7)[0]
    world.access.revoke(7, grant['id'])
    with pytest.raises(WorkStoreNotFound):
        world.incidents.get(8, inc['id'])


def test_a_team_grant_reaches_its_members_and_the_teams_inside_it_but_not_others(world):
    dept = world.people.add_team('Operations', kind='department')
    team = world.people.add_team('Database', parent_id=dept['id'])
    ann = world.people.add_person('Ann', robin_user_id=8)
    bob = world.people.add_person('Bob', robin_user_id=9)
    world.people.add_member(team['id'], ann['id'])
    inc = world.incidents.start(7, 'Outage')
    world.access.share(7, 7, 'incident', inc['id'], 'team', dept['id'], 'view')
    assert world.incidents.get(8, inc['id'])['id'] == inc['id']                               # Ann is in a team inside the department
    with pytest.raises(WorkStoreNotFound):
        world.incidents.get(9, inc['id'])                                                     # Bob is in none
    world.people.add_member(dept['id'], bob['id'])
    assert world.incidents.get(9, inc['id'])['id'] == inc['id']
    assert world.access.team_ids(8) == {team['id'], dept['id']}
    with pytest.raises(WorkStoreError):
        world.access.share(7, 7, 'incident', inc['id'], 'team', 'no-such-team', 'view')


def test_all_of_an_owners_records_of_a_kind_can_be_shared_at_once_and_everyone_needs_the_permission(world):
    a, b = world.incidents.start(7, 'A')['id'], world.incidents.start(7, 'B')['id']
    world.access.share(7, 7, 'incident', '*', 'user', '8', 'view')
    assert sorted(i['id'] for i in world.incidents.list(8)) == sorted([a, b])
    with pytest.raises(NoAccess, match='pm.share'):
        world.access.share(7, 7, 'incident', a, 'everyone', '', 'view', actor_user=types.SimpleNamespace(has_permission=lambda p: False))
    world.access.share(7, 7, 'incident', a, 'everyone', '', 'view', actor_user=types.SimpleNamespace(has_permission=lambda p: True))
    assert world.incidents.get(99, a)['id'] == a
    with pytest.raises(WorkStoreNotFound):
        world.incidents.get(99, b)
    assert {s['kind'] for s in world.access.shared_with(8)} == {'incident'} and world.access.shared_with(7) == []


def test_work_items_follow_the_same_levels_and_only_a_manager_deletes(world):
    item = world.items.create(7, 'Patch the host')
    world.access.share(7, 7, 'work_item', item['id'], 'user', '8', 'edit')
    assert world.items.update(8, item['id'], version=item['version'], status='done')['status'] == 'done'
    with pytest.raises(NoAccess):
        world.items.delete(8, item['id'], version=2)
    assert [i['id'] for i in world.items.list(8)] == [item['id']]


def test_a_rota_runbooks_and_handover_can_be_shared_for_reading_and_for_writing(world):
    world.rota.add_shift(7, 'Ann', '2026-12-28T08:00:00Z', '2026-12-28T20:00:00Z')
    world.books.link(7, 'asset', 'a1', 'p1', 'rb1', 'Restart the gateway')
    world.handover.write(7, 'Dalton', 'Quiet night')
    assert world.rota.shifts(8, since='2026-12-01T00:00:00Z') == [] and world.books.list(8) == [] and world.handover.entries(8) == []
    world.access.share(7, 7, 'rota', '*', 'user', '8', 'view')
    world.access.share(7, 7, 'runbook', '*', 'user', '8', 'edit')
    world.access.share(7, 7, 'handover', '*', 'user', '8', 'edit')
    assert [s['person'] for s in world.rota.shifts(8, since='2026-12-01T00:00:00Z')] == ['Ann'] and world.books.list(8)[0]['title'] == 'Restart the gateway'
    with pytest.raises(NoAccess):
        world.rota.add_shift(8, 'Bob', '2026-12-29T08:00:00Z', '2026-12-29T20:00:00Z', owner_id=7)       # view only
    made = world.handover.write(8, 'Ann', 'Handed over', owner_id=7)
    assert made['owner_id'] == 7 and [h['author'] for h in world.handover.entries(7)][0] == 'Ann'


def test_the_routes_gate_the_store_wide_edits_by_capability(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    held = {'pm.people.edit'}
    who = types.SimpleNamespace(id=7, username='dalton', has_permission=lambda name: name in held)
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.work_store import routes
    app = Flask('gates')
    app._cdeadmin_incidents = Incidents(store)
    from pgadmin.cdeadmin.work_store.assets import AssetRegistry
    app._cdeadmin_asset_registry = AssetRegistry(store)                  # never the application's own store
    routes.init_app(app)
    c = app.test_client()
    assert c.post('/cdeadmin/work/people', json={'display_name': 'Ann'}).status_code == 200
    denied = c.post('/cdeadmin/work/asset_types', json={'name': 'Hosts', 'fields': [{'key': 'u', 'label': 'Units', 'type': 'number'}]})
    assert denied.status_code == 403 and 'pm.assets.types' in denied.get_json()['errormsg']
    assert c.post('/cdeadmin/work/on-call/shifts', json={'person': 'Ann', 'starts_at': '2026-12-28T08:00:00Z', 'ends_at': '2026-12-28T20:00:00Z'}).status_code == 403
    assert c.get('/cdeadmin/work/people').status_code == 200                                    # reading needs no capability
    held.add('pm.assets.types')
    made = c.post('/cdeadmin/work/asset_types', json={'name': 'Hosts', 'fields': [{'key': 'u', 'label': 'Units', 'type': 'number'}]})
    assert made.status_code == 200, made.get_json()


def test_the_share_routes_find_the_owner_share_list_and_revoke(tmp_path, monkeypatch):
    import flask_security
    from flask import Flask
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
    app = Flask('share')
    app._cdeadmin_incidents = Incidents(store)
    routes.init_app(app)
    c = app.test_client()
    inc = c.post('/cdeadmin/work/incidents', json={'title': 'Outage'}).get_json()['data']
    shared = c.post('/cdeadmin/work/access/grants', json={'kind': 'incident', 'id': inc['id'], 'principal_kind': 'user', 'principal_id': '8', 'level': 'edit'}).get_json()['data']
    assert shared['items'][0]['level'] == 'edit' and shared['items'][0]['principal_kind'] == 'user'
    assert c.get('/cdeadmin/work/access/grants?kind=incident&id=%s' % inc['id']).get_json()['data']['items'][0]['principal_id'] == '8'
    assert c.post('/cdeadmin/work/access/grants', json={'kind': 'incident', 'id': 'nope', 'principal_kind': 'user', 'principal_id': '8', 'level': 'view'}).status_code == 404
    assert c.post('/cdeadmin/work/access/grants', json={'kind': 'bogus', 'principal_kind': 'user', 'principal_id': '8', 'level': 'view'}).status_code == 400
    me = c.get('/cdeadmin/work/access/me').get_json()['data']
    assert me['capabilities']['pm.people.edit'] is True and me['shared_with_me'] == []
    assert c.delete('/cdeadmin/work/access/grants/%s' % shared['grant']['id']).status_code == 200
    assert c.get('/cdeadmin/work/access/grants?kind=incident&id=%s' % inc['id']).get_json()['data']['items'] == []
