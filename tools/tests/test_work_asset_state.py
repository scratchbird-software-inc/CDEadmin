"""Database assets that know and show their state (docs/PROJECT_MANAGER.md PM-AST-13): the link to a Studio connection, the live state read from the Data Manager's
connection service, the kept result of a real check, and starting several at once. Real embedded Firebird stores; the Data Manager's connections are a fake that answers
the way ToolConnections does."""

from __future__ import annotations

import sys
import types

import pytest

from pgadmin.cdeadmin.work_store.asset_state import AssetStates
from pgadmin.cdeadmin.work_store.assets import AssetRegistry
from pgadmin.cdeadmin.work_store.store import WorkStore, WorkStoreError, WorkStoreNotFound


class FakeConnections:
    """What ToolConnections answers: list, status, start. ``up`` says which can be started; the rest say why not."""

    def __init__(self):
        self.rows = {
            'c-pg': {'connectionId': 'c-pg', 'name': 'Orders PG', 'engine': 'postgresql', 'state': 'connected', 'environmentTag': 'Production', 'startsWithoutUser': True},
            'c-fb': {'connectionId': 'c-fb', 'name': 'Ledger FB', 'engine': 'firebird', 'state': 'not_connected', 'environmentTag': None, 'startsWithoutUser': True},
            'c-my': {'connectionId': 'c-my', 'name': 'Shop MySQL', 'engine': 'mysql', 'state': 'not_connected', 'environmentTag': None, 'startsWithoutUser': False},
            'c-gone': {'connectionId': 'c-gone', 'name': 'Old', 'engine': 'mariadb', 'state': 'dropped', 'environmentTag': None, 'startsWithoutUser': True},
        }
        self.started = []

    def list(self, user_id):
        return list(self.rows.values())

    def status(self, user_id, connection_id):
        return dict(self.rows.get(connection_id) or {'connectionId': connection_id, 'state': 'unknown', 'name': None, 'engine': None, 'startsWithoutUser': False})

    def start(self, user_id, connection_id):
        row = self.status(user_id, connection_id)
        self.started.append(connection_id)
        if row['state'] == 'connected':
            return {'connectionId': connection_id, 'up': True, 'state': 'connected', 'reason': ''}
        if not row['startsWithoutUser']:
            return {'connectionId': connection_id, 'up': False, 'state': row['state'], 'reason': 'The connection does not save its credentials, so it cannot be started without you.'}
        if connection_id == 'c-gone':
            raise RuntimeError('boom')
        self.rows[connection_id]['state'] = 'connected'
        return {'connectionId': connection_id, 'up': True, 'state': 'connected', 'reason': ''}


@pytest.fixture
def world(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    registry = AssetRegistry(store)
    dbt = next(t for t in registry.list_types() if t['name'] == 'Database')
    assets = [registry.create_asset(7, dbt['id'], n, {})['id'] for n in ('orders', 'ledger', 'shop', 'old')]
    tools = FakeConnections()
    return types.SimpleNamespace(store=store, registry=registry, assets=assets, tools=tools, states=AssetStates(store, connections=tools, clock=lambda: '2026-12-28T10:00:00Z'))


def test_an_asset_shows_the_live_state_of_its_connection_and_an_unlinked_one_says_so(world):
    orders, ledger = world.assets[:2]
    assert world.states.state(7, orders) == {'asset_id': orders, 'linked': False, 'state': 'unlinked', 'connection_id': '', 'last_check': None}
    shown = world.states.link(7, orders, 'c-pg')
    assert shown['state'] == 'connected' and shown['connection_name'] == 'Orders PG' and shown['engine'] == 'postgresql' and shown['environment'] == 'Production'
    world.tools.rows['c-pg']['state'] = 'dropped'                                                  # it follows the connection; nothing is stored
    assert world.states.state(7, orders)['state'] == 'dropped'
    world.states.link(7, ledger, 'c-fb')
    assert [s['asset_name'] for s in world.states.states(7)] == ['ledger', 'orders'] and world.states.states(7, [orders])[0]['asset_name'] == 'orders'
    assert [s['asset_name'] for s in world.states.dashboard_items(7)] == ['orders']              # dropped is attention; not opened is not


def test_a_link_must_be_the_persons_own_connection_and_a_live_asset(world):
    with pytest.raises(WorkStoreError, match='not one of your connections'):
        world.states.link(7, world.assets[0], 'c-else')
    with pytest.raises(WorkStoreError, match='Choose a connection'):
        world.states.link(7, world.assets[0], ' ')
    with pytest.raises(WorkStoreNotFound):
        world.states.link(7, '00000000-0000-4000-8000-000000000000', 'c-pg')
    world.states.link(7, world.assets[0], 'c-pg')
    assert world.states.link(7, world.assets[0], 'c-fb')['connection_id'] == 'c-fb'              # re-linking replaces
    assert world.states.states(8) == []                                                          # another person sees none of it
    with pytest.raises(WorkStoreNotFound):
        world.states.unlink(8, world.assets[0])
    assert world.states.unlink(7, world.assets[0]) == {'unlinked': world.assets[0]} and world.states.states(7) == []


def test_a_check_is_a_real_attempt_and_keeps_when_it_was_and_why_it_failed(world):
    orders, ledger, shop = world.assets[:3]
    world.states.link(7, ledger, 'c-fb')
    world.states.link(7, shop, 'c-my')
    up = world.states.check(7, ledger)
    assert up['state'] == 'connected' and up['last_check'] == {'at': '2026-12-28T10:00:00Z', 'up': True, 'state': 'connected', 'message': ''} and world.tools.started == ['c-fb']
    down = world.states.check(7, shop)
    assert down['state'] == 'not_connected' and down['last_check']['up'] is False and 'does not save its credentials' in down['last_check']['message']
    with pytest.raises(WorkStoreNotFound, match='not linked'):
        world.states.check(7, orders)


def test_several_can_be_started_at_once_and_one_failing_never_stops_the_others(world):
    orders, ledger, shop, old = world.assets
    for asset, conn in ((orders, 'c-pg'), (ledger, 'c-fb'), (shop, 'c-my'), (old, 'c-gone')):
        world.states.link(7, asset, conn)
    unlinked = world.registry.create_asset(7, next(t for t in world.registry.list_types() if t['name'] == 'Server')['id'], 'lone', {})['id']
    result = {r['asset_id']: r for r in world.states.start_many(7, [orders, ledger, shop, old, unlinked, orders])}
    assert len(result) == 5                                                                       # a repeated asset is asked once
    assert result[orders]['state'] == 'connected' and result[ledger]['state'] == 'connected'
    assert result[shop]['last_check']['up'] is False and result[shop]['error'] == ''
    assert result[old]['error'] == 'RuntimeError' and result[old]['state'] == 'failed'
    assert result[unlinked]['linked'] is False and 'not linked' in result[unlinked]['error']
    with pytest.raises(WorkStoreError, match='at least one'):
        world.states.start_many(7, [])
    with pytest.raises(WorkStoreError, match='at most 50'):
        world.states.start_many(7, [str(i) for i in range(51)])


def test_without_the_data_managers_connections_it_says_so(tmp_path):
    store = WorkStore(tmp_path / 'work.fdb')
    try:
        store.meta('schema_version')
    except Exception as error:  # noqa: BLE001
        pytest.skip('no embedded Firebird: %s' % type(error).__name__)
    with pytest.raises(WorkStoreError, match='not available'):
        AssetStates(store).connections(7)


def test_the_routes_link_show_check_and_start(tmp_path, monkeypatch):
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
    from pgadmin.cdeadmin.work_store.incidents import Incidents
    registry = AssetRegistry(store)
    dbt = next(t for t in registry.list_types() if t['name'] == 'Database')
    asset = registry.create_asset(7, dbt['id'], 'orders', {})['id']
    app = Flask('states')
    app._cdeadmin_incidents = Incidents(store)
    app._cdeadmin_asset_registry = registry
    app._cdeadmin_asset_states = AssetStates(store, connections=FakeConnections(), clock=lambda: '2026-12-28T10:00:00Z')
    routes.init_app(app)
    c = app.test_client()
    assert [x['connectionId'] for x in c.get('/cdeadmin/work/asset-state/connections').get_json()['data']['items']][:2] == ['c-pg', 'c-fb']
    assert c.put('/cdeadmin/work/assets/%s/connection' % asset, json={'connection_id': 'c-fb'}).get_json()['data']['state'] == 'not_connected'
    assert c.put('/cdeadmin/work/assets/%s/connection' % asset, json={'connection_id': 'nope'}).status_code == 400
    started = c.post('/cdeadmin/work/asset-state/start', json={'asset_ids': [asset]}).get_json()['data']['items']
    assert started[0]['state'] == 'connected' and started[0]['last_check']['up'] is True
    assert c.get('/cdeadmin/work/assets/%s/state' % asset).get_json()['data']['last_check']['at'] == '2026-12-28T10:00:00Z'
    assert c.post('/cdeadmin/work/assets/%s/check' % asset).get_json()['data']['state'] == 'connected'
    assert c.delete('/cdeadmin/work/assets/%s/connection' % asset).status_code == 200 and c.get('/cdeadmin/work/asset-state').get_json()['data']['items'] == []


def test_linking_an_asset_never_replaces_another_persons_link(world):
    """Audit 2026-12-28 (pm-asset-link-overwrites-other-owner): a second person linking a shared asset used to delete the first person's link and its check."""
    asset = world.assets[0]
    world.states.link(7, asset, 'c-pg')
    world.tools.rows['c-pg2'] = dict(world.tools.rows['c-pg'], connectionId='c-pg2')
    with pytest.raises(WorkStoreError):
        world.states.link(8, asset, 'c-pg2')
    assert world.states.state(7, asset)['connection_id'] == 'c-pg'                  # the first person's link is untouched
    world.states.link(7, asset, 'c-pg2')                                       # the owner of the link may replace it
