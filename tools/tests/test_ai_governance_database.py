##########################################################################
# CDEadmin AI governance, step 4c (second part): the connections the AI may use and the database adapter.
##########################################################################

from __future__ import annotations

import datetime
import decimal
import sys
import threading
import types
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import (  # noqa: E402
    AdapterRegistry, ConnectionAccess, ConnectionAccessError, ConnectorError, ConnectorService, DatabaseAdapter,
    DatabaseAdapterError, language_for,
)
from pgadmin.cdeadmin.user_config_db import UserConfigurationDatabase  # noqa: E402
from pgadmin.cdeadmin.workspace.ai_interface_assets import (  # noqa: E402
    AIInterfaceAssetValidationError, validate_ai_interface_asset,
)
from test_cdeadmin_ai_interface_assets import fixtures  # noqa: E402

CONNECTION = 'connection:orders-limited'
SECRET_ROW = 'SSN-123-45-6789'


@pytest.fixture()
def db(tmp_path):
    return UserConfigurationDatabase(tmp_path / 'user.fdb', kdf_iterations=10_000, auto_test_unlock_key='correct horse')


@pytest.fixture()
def access(db):
    return ConnectionAccess(db)


# -- the list of connections the AI was given -----------------------------------------------------------------------------------
def test_the_user_gives_and_takes_back_connections_and_only_that_users_list_counts(access, db):
    assert access.allowed(1, CONNECTION) is False
    record = access.grant(1, CONNECTION)
    assert record['connection'] == CONNECTION and record['grantedAt'].endswith('Z')
    assert access.allowed(1, CONNECTION) is True and access.allowed(2, CONNECTION) is False
    assert access.allowed(1, 'connection:other') is False
    assert [c['connection'] for c in access.listing(1)] == [CONNECTION] and access.listing(2) == []
    assert access.require(1, CONNECTION) == CONNECTION
    assert access.revoke(1, CONNECTION) is True and access.revoke(1, CONNECTION) is False
    with pytest.raises(ConnectionAccessError, match='was not given'):
        access.require(1, CONNECTION)


def test_a_locked_store_or_a_malformed_reference_answers_no(access, db):
    access.grant(1, CONNECTION)
    db.lock()
    assert access.allowed(1, CONNECTION) is False
    with pytest.raises(ConnectionAccessError, match='was not given'):
        access.require(1, CONNECTION)
    for bad in ('', None, 'has space', 'x' * 161, '../etc', '-leading'):
        assert access.allowed(1, bad) is False
        with pytest.raises(ConnectionAccessError, match='1 to 160'):
            access.require(1, bad)


# -- a broker the tests control ------------------------------------------------------------------------------------------------
class Session:
    def __init__(self, broker, shared=False):
        self.broker, self.shared_with_user = broker, shared
        self.session_id = 's%d' % (len(broker.sessions) + 1)
        self.closed, self.cancelled = 0, threading.Event()

    def execute(self, source, parameters, *, max_rows, timeout_seconds):
        self.broker.executed.append((source, max_rows, timeout_seconds))
        if self.broker.wait_for_cancel:
            self.broker.started.set()
            self.cancelled.wait(5)
            raise RuntimeError('cancelled by request ' + SECRET_ROW)
        if self.broker.error is not None:
            raise self.broker.error
        return self.broker.answer

    def cancel(self):
        self.cancelled.set()

    def close(self):
        self.closed += 1


class Broker:
    def __init__(self):
        self.shared, self.error, self.opened_error = False, None, None
        self.sessions, self.calls, self.executed = [], [], []
        self.wait_for_cancel, self.started = False, threading.Event()
        self.answer = {'columns': [{'name': 'ID', 'type': 'INTEGER'}], 'rows': [[1], [2]], 'truncated': False}

    def open(self, *, user_id, connection_ref, language_profile):
        self.calls.append((user_id, connection_ref, language_profile))
        if self.opened_error is not None:
            raise self.opened_error
        session = Session(self, self.shared)
        self.sessions.append(session)
        return session


def profile(**override):
    base = {**fixtures()['AIConnectorProfile'], 'connectionProfileRef': CONNECTION, 'credentialRef': None,
            'dialectId': 'firebird', 'state': 'unconfigured'}
    base.update(override)
    return base


@pytest.fixture()
def world(db, access):
    access.grant(1, CONNECTION)
    broker = Broker()
    adapter = DatabaseAdapter(profile=profile(), connector_owner='ai-connector:connector-main', user_id=1, broker=broker,
                              access=access)
    return types.SimpleNamespace(adapter=adapter, broker=broker, access=access, db=db)


def prepared_for(world, source, revision=1):
    return world.adapter.prepare({'operationKind': 'query', 'source': source, 'connectorRevision': revision,
                                  'requestedResourceRefs': ['resource:orders'], 'accessSurfaceRefs': []})


def test_the_dialect_is_read_as_an_engine_language_profile():
    assert [language_for(x) for x in ('firebird', 'postgresql-sql', 'sqlite', 'duckdb-sql', 'sbsql', None)] == [
        'firebird-sql', 'postgresql-sql', 'sqlite-sql', 'duckdb-sql', 'sbsql', '']


# -- configuration and identity -------------------------------------------------------------------------------------------------
def test_configuration_needs_a_connection_the_user_gave_no_credential_of_its_own_and_a_dialect(world):
    assert world.adapter.validate_configuration(profile()) == {'valid': True, 'errors': []}
    refused = world.adapter.validate_configuration(profile(connectionProfileRef='connection:full-access'))
    assert refused['valid'] is False and 'was not given' in refused['errors'][0]
    assert 'holds none of its own' in world.adapter.validate_configuration(profile(credentialRef='cde-secret://ai/x'))['errors'][0]
    assert 'names its dialect' in world.adapter.validate_configuration(profile(dialectId=None))['errors'][0]


def test_identity_is_the_binding_of_the_ais_own_session_which_is_opened_and_closed_and_no_login_is_looked_up(world):
    identity = world.adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')
    assert identity == {'principalId': 'cdeadmin-ai', 'sessionId': 'o:s1', 'borrowedInteractiveSession': False}
    assert world.broker.calls == [(1, CONNECTION, 'firebird-sql')] and world.broker.sessions[0].closed == 1
    with pytest.raises(DatabaseAdapterError, match='takes no credential'):
        world.adapter.authenticate_or_resolve_identity(profile=profile(), credential=memoryview(b'x'), connector_owner='o')


def test_a_session_shared_with_the_user_is_refused_and_closed(world):
    world.broker.shared = True
    with pytest.raises(DatabaseAdapterError, match='never the user'):
        world.adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')
    assert world.broker.sessions[0].closed == 1 and world.adapter.health()['dimensions']['database_session_pool'] == 'unavailable'


def test_a_broker_failure_names_only_its_type_and_a_connection_not_given_never_reaches_the_broker(world):
    world.broker.opened_error = ConnectionRefusedError('password for orders_user is wrong')
    with pytest.raises(DatabaseAdapterError, match=r'could not be opened on the connection \(ConnectionRefusedError\)') as failed:
        world.adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')
    assert 'password' not in str(failed.value)
    world.access.revoke(1, CONNECTION)
    world.broker.calls.clear()
    with pytest.raises(ConnectionAccessError):
        world.adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')
    assert world.broker.calls == []


def test_the_connection_test_reports_why_a_session_could_not_open(world):
    assert world.adapter.test() == {'success': True, 'category': 'ok', 'message': 'A session opened on the connection.'}
    world.access.revoke(1, CONNECTION)
    refused = world.adapter.test()
    assert refused['success'] is False and refused['category'] == 'authorization'
    world.access.grant(1, CONNECTION)
    world.broker.opened_error = DatabaseAdapterError('The connection is locked.')
    assert world.adapter.test()['category'] == 'transport'


# -- preparing: the host assigns the risk ------------------------------------------------------------------------------------------
def test_a_plain_read_prepares_at_the_lowest_risk_and_opens_no_session(world):
    prepared = prepared_for(world, 'select * from orders where id = 1')
    assert prepared['queryClassification'] == 'read_only' and prepared['riskClass'] == 'R1' and prepared['sideEffects'] is False
    assert prepared['normalizedArguments'] == {'dialectId': 'firebird', 'source': 'select * from orders where id = 1'}
    assert prepared['connectorSnapshot'] == {'connectorId': 'connector-main', 'revision': 1, 'capabilitySnapshotRef': None}
    assert prepared['canonicalResourceRefs'] == ['resource:orders'] and prepared['estimatedEffects'] == []
    assert prepared['validation'][0]['passed'] is True and prepared['expiresAt'] > datetime.datetime.now(
        datetime.timezone.utc).isoformat()
    assert world.broker.sessions == []
    assert prepared['preparedId'] == prepared_for(world, 'select * from orders where id = 1')['preparedId']
    assert prepared['preparedId'] != prepared_for(world, 'select * from orders where id = 2')['preparedId']
    assert prepared['preparedId'] != prepared_for(world, 'select * from orders where id = 1', revision=2)['preparedId']


@pytest.mark.parametrize('source, classification, risk', [
    ('delete from orders', 'mutation', 'R5'), ('update orders set a = 1 where id = 2', 'mutation', 'R4'),
    ('drop table orders', 'mutation', 'R5'), ('select 1; select 2', 'mutation', 'R4'),
    ('show tables', 'unknown', 'R4'), ('select $$a$$', 'unknown', 'R4'),
])
def test_anything_but_a_plain_read_prepares_as_a_statement_that_needs_approval(world, source, classification, risk):
    prepared = prepared_for(world, source)
    assert prepared['queryClassification'] == classification and prepared['riskClass'] == risk
    assert prepared['estimatedEffects'][0]['class'] == 'DATABASE_MUTATION'


def test_an_unclassifiable_dialect_needs_approval_for_everything_and_a_bad_operation_is_refused(db, access):
    other = DatabaseAdapter(profile=profile(dialectId='clickhouse-sql'), connector_owner='o', user_id=1, broker=Broker(), access=access)
    prepared = other.prepare({'operationKind': 'query', 'source': 'select 1'})
    assert prepared['queryClassification'] == 'unknown' and prepared['riskClass'] == 'R4'
    for bad, text in [({'operationKind': 'command', 'source': 'select 1'}, 'prepares queries'),
                      ({'operationKind': 'query', 'source': '  '}, 'has source text'),
                      ({'operationKind': 'query'}, 'has source text')]:
        with pytest.raises(DatabaseAdapterError, match=text):
            other.prepare(bad)


# -- executing -------------------------------------------------------------------------------------------------------------------------
def test_a_plain_read_runs_in_a_session_of_its_own_that_is_closed_and_returns_a_bounded_tabular_result(world):
    world.broker.answer = {
        'columns': [{'name': 'ID', 'type': 'INTEGER'}, {'name': 'NOTE', 'type': 'TEXT'}],
        'rows': [[1, decimal.Decimal('2.50')], [datetime.date(2026, 12, 4), b'\x00\x01\x02'], [None, 'x' * 5000]],
        'truncated': True}
    prepared = prepared_for(world, 'select * from orders')
    result = world.adapter.execute(prepared)
    assert result['kind'] == 'result' and result['resultType'] == 'tabular' and result['classification'] == 'CONFIDENTIAL'
    assert result['value']['rows'] == [[1, '2.50'], ['2026-12-04', '<3 bytes>'], [None, 'x' * 4096]]
    assert result['value']['truncated'] is True and result['schemaSummary']['rowCount'] == 3
    assert result['permittedOperations'] == ['slice', 'statistics', 'summary']
    assert world.broker.executed == [('select * from orders', 1000, 60.0)] and world.broker.sessions[0].closed == 1


def test_a_statement_that_is_not_a_plain_read_runs_only_with_an_approval_present_and_returns_a_count(world):
    world.broker.answer = {'columns': [], 'rows': [], 'rowcount': 3}
    prepared = prepared_for(world, 'update orders set a = 1 where id = 2')
    for approval in (None, {}, {'approvalId': ''}, 'text'):
        with pytest.raises(DatabaseAdapterError, match='needs an approval'):
            world.adapter.execute(prepared, approval)
    assert world.broker.sessions == []                                          # nothing was opened for a refused one
    result = world.adapter.execute(prepared, {'approvalId': 'ap-1'})
    assert result['resultType'] == 'scalar' and result['value'] == {'rowcount': 3}


def test_a_prepared_statement_that_no_longer_classifies_as_prepared_is_refused(world):
    prepared = prepared_for(world, 'select * from orders')
    tampered = {**prepared, 'normalizedArguments': {'dialectId': 'firebird', 'source': 'delete from orders'}}
    with pytest.raises(DatabaseAdapterError, match='no longer classifies'):
        world.adapter.execute(tampered)
    assert world.broker.sessions == []


def test_the_access_list_is_asked_again_at_every_execution(world):
    prepared = prepared_for(world, 'select 1')
    world.access.revoke(1, CONNECTION)
    with pytest.raises(ConnectionAccessError, match='was not given'):
        world.adapter.execute(prepared)
    assert world.broker.sessions == []
    world.access.grant(1, CONNECTION)
    world.db.lock()
    with pytest.raises(ConnectionAccessError):
        world.adapter.execute(prepared)                                         # live use needs the store unlocked


def test_a_failure_closes_the_session_and_never_carries_the_rows_or_the_statement(world):
    world.broker.error = RuntimeError('duplicate key for ' + SECRET_ROW)
    with pytest.raises(DatabaseAdapterError, match=r'did not complete \(RuntimeError\)') as failed:
        world.adapter.execute(prepared_for(world, 'select * from orders'))
    assert SECRET_ROW not in str(failed.value) and world.broker.sessions[0].closed == 1


def test_a_running_statement_can_be_cancelled_and_closing_the_adapter_cancels_what_runs(world):
    world.broker.wait_for_cancel = True
    prepared = prepared_for(world, 'select * from orders')
    outcome = []

    def run():
        try:
            world.adapter.execute(prepared)
        except DatabaseAdapterError as error:
            outcome.append(str(error))
    thread = threading.Thread(target=run)
    thread.start()
    assert world.broker.started.wait(5)
    assert world.adapter.cancel(prepared['preparedId']) == {'cancelled': True}
    thread.join(5)
    assert outcome and SECRET_ROW not in outcome[0] and world.broker.sessions[0].closed == 1
    assert world.adapter.cancel('nothing') == {'cancelled': False}
    other = threading.Thread(target=run)
    outcome.clear()
    other.start()
    world.broker.started.clear()
    assert world.broker.started.wait(5)
    world.adapter.close()
    other.join(5)
    assert world.adapter.health()['dimensions']['transport'] == 'unavailable' and outcome


# -- through the connector service -------------------------------------------------------------------------------------------------
def service_for(world, broker=None):
    registry = AdapterRegistry()
    registry.register('database_provider', '1.0.0', lambda profile, connector_owner, user_id: DatabaseAdapter(
        profile=profile, connector_owner=connector_owner, user_id=user_id, broker=broker or world.broker, access=world.access))
    service = ConnectorService(registry)
    service.ensure(profile())
    return service


def test_the_service_enables_the_connector_on_the_ais_own_session_and_runs_a_read_once(world):
    service = service_for(world)
    view = service.enable('connector-main', user_id=1)
    assert view['state'] == 'ready' and view['identity']['principalId'] == 'cdeadmin-ai' and view['health']['ready'] is True   # the binding
    assert view['capabilities']['accessBoundary'] == 'account' and view['capabilities']['language'] == 'firebird-sql'
    prepared = service.prepare('connector-main', {'operationKind': 'query', 'source': 'select * from orders'})
    assert prepared['connectorSnapshot']['revision'] == 1
    assert service.execute('connector-main', prepared['preparedId'])['resultType'] == 'tabular'
    with pytest.raises(ConnectorError, match='Unknown prepared operation'):
        service.execute('connector-main', prepared['preparedId'])


def test_the_service_refuses_a_session_shared_with_the_user_or_a_connection_not_given(world):
    shared = Broker()
    shared.shared = True
    view = service_for(world, shared).enable('connector-main', user_id=1)
    assert view['state'] == 'error' and 'never the user' in ' '.join(view['diagnostics'])
    world.access.revoke(1, CONNECTION)
    view = service_for(world).enable('connector-main', user_id=1)
    assert view['state'] == 'error' and 'was not given' in ' '.join(view['diagnostics'])


def test_taking_the_connection_away_stops_an_enabled_connector_at_its_next_use(world):
    service = service_for(world)
    service.enable('connector-main', user_id=1)
    prepared = service.prepare('connector-main', {'operationKind': 'query', 'source': 'select 1'})
    world.access.revoke(1, CONNECTION)
    with pytest.raises(ConnectionAccessError):
        service.execute('connector-main', prepared['preparedId'])


# -- the contract: a database connector holds no credential -----------------------------------------------------------------------
def test_the_saved_profile_of_a_database_connector_refuses_a_credential_and_needs_provider_and_connection():
    asset = 'cdeadmin.ai_interface.connector_profile.v1'
    assert validate_ai_interface_asset(asset, asset, 1, profile()) is not None
    with pytest.raises(AIInterfaceAssetValidationError, match='holds none of its own'):
        validate_ai_interface_asset(asset, asset, 1, profile(credentialRef='cde-secret://ai/x'))
    with pytest.raises(AIInterfaceAssetValidationError, match='references are incomplete'):
        validate_ai_interface_asset(asset, asset, 1, profile(connectionProfileRef=None))
    external = profile(connectorClass='mcp_generic', providerId=None, connectionProfileRef=None, mcpEndpointRef='e',
                       mcpProtocolProfile='p', credentialRef='cde-secret://ai/api-key')
    assert validate_ai_interface_asset(asset, asset, 1, external) is not None        # an API key is still allowed here


# -- the routes -------------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(monkeypatch, tmp_path, access):
    import flask_security
    from flask import Flask
    from pgadmin.cdeadmin.ai_governance import EventStore, routes
    who = types.SimpleNamespace(id=1, username='dalton', roles=[types.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    state = types.SimpleNamespace(permissions=['ai.manage_connectors'])
    monkeypatch.setattr(routes, '_permissions', lambda app, user: list(state.permissions))
    app = Flask('ai')
    app.extensions[routes.EVENTS_KEY] = EventStore(tmp_path / 'ai.fdb')
    app.extensions[routes.ACCESS_KEY] = access
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), state=state, app=app, routes=routes, access=access)


def test_only_the_signed_in_person_with_the_manage_permission_decides_which_connections_the_ai_has(api):
    gave = api.client.put('/cdeadmin/ai/connection-access/' + CONNECTION)
    assert gave.status_code == 200 and gave.get_json()['data']['connection'] == CONNECTION
    assert api.access.allowed(1, CONNECTION) is True
    listed = api.client.get('/cdeadmin/ai/connection-access').get_json()['data']
    assert [c['connection'] for c in listed['connections']] == [CONNECTION]
    api.state.permissions = ['ai.use']
    assert api.client.put('/cdeadmin/ai/connection-access/connection:other').status_code == 403
    assert api.client.delete('/cdeadmin/ai/connection-access/' + CONNECTION).status_code == 403
    assert api.access.allowed(1, CONNECTION) is True                             # a refused removal changed nothing
    api.state.permissions = ['ai.manage_connectors']
    assert api.client.delete('/cdeadmin/ai/connection-access/' + CONNECTION).get_json()['data'] == {'removed': True}
    assert api.client.put('/cdeadmin/ai/connection-access/has space').status_code == 403   # a malformed reference is refused


def test_the_database_adapter_exists_only_where_the_data_managers_broker_is_installed(api):
    assert 'database_provider' not in api.routes.connectors_for(api.app).adapters.classes()
    api.app.extensions.pop(api.routes.CONNECTORS_KEY)
    api.app.extensions[api.routes.BROKER_KEY] = Broker()
    classes = api.routes.connectors_for(api.app).adapters.classes()
    assert 'database_provider' in classes and 'cdeadmin_capability' in classes


# -- the Data Manager's session broker, on the real result service and a real SQLite ---------------------------------------------
import copy as _copy  # noqa: E402

from bi_live_harness import Stack  # noqa: E402
from pgadmin.cdeadmin.ai_governance.studio_broker import (  # noqa: E402
    BrokerError, Runtime, StudioSessionBroker, server_runtime_resolver,
)


def live_broker(stack):
    runtime = Runtime(provider=stack.provider, context=stack.ctx, endpoint=stack.endpoint)
    return StudioSessionBroker(lambda user_id, ref: runtime, stack.studio, stack.results, sleeper=lambda s: None)


@pytest.fixture()
def live(db, access):
    access.grant(1, CONNECTION)
    stack = Stack('sqlite', label='ai')
    broker = live_broker(stack)
    adapter = DatabaseAdapter(profile=profile(dialectId='sqlite'), connector_owner='ai-connector:connector-main', user_id=1,
                              broker=broker, access=access, max_rows=3)
    return types.SimpleNamespace(stack=stack, broker=broker, adapter=adapter, access=access)


def test_a_plain_read_runs_through_studio_and_the_typed_result_service_and_the_session_closes(live):
    prepared = live.adapter.prepare({'operationKind': 'query', 'connectorRevision': 1,
                                     'source': 'select region, amount from sales order by amount desc'})
    assert prepared['queryClassification'] == 'read_only'
    result = live.adapter.execute(prepared)
    assert result['resultType'] == 'tabular' and [c['name'] for c in result['value']['columns']] == ['region', 'amount']
    assert len(result['value']['rows']) == 3 and result['value']['truncated'] is True          # capped at max_rows, more exist
    assert result['value']['rows'][0][1] >= result['value']['rows'][1][1]                       # the database's own ordering
    assert live.stack.studio.closed and live.stack.studio.calls[0]['source'].startswith('select region')
    assert live.stack.results._descriptors == {}                                                # the admitted result was released


def test_the_session_is_the_ais_own_and_no_login_is_asked_for(live):
    identity = live.adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')
    assert identity['principalId'] == 'cdeadmin-ai' and identity['borrowedInteractiveSession'] is False
    assert live.stack.studio.closed                                                             # opened for the check, then closed


def test_a_statement_that_never_finishes_is_cancelled_and_reported_without_its_text(live, monkeypatch):
    class Stuck:
        def __init__(self, inner):
            self.inner, self.cancelled = inner, []

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def poll(self, context, occurrence_id):
            return {'operation': {'terminal': False}, 'result': None}

        def request_cancel(self, context, occurrence_id):
            self.cancelled.append(occurrence_id)
            return {}
    stuck = Stuck(live.stack.studio)
    broker = StudioSessionBroker(lambda u, r: Runtime(live.stack.provider, live.stack.ctx, live.stack.endpoint),
                                 stuck, live.stack.results, sleeper=lambda s: None, max_polls=5)
    adapter = DatabaseAdapter(profile=profile(dialectId='sqlite'), connector_owner='o', user_id=1, broker=broker,
                              access=live.access)
    prepared = adapter.prepare({'operationKind': 'query', 'source': 'select * from sales', 'connectorRevision': 1})
    with pytest.raises(DatabaseAdapterError, match=r'did not complete \(TimeoutError\)') as failed:
        adapter.execute(prepared)
    assert 'sales' not in str(failed.value) and len(stuck.cancelled) == 1


def test_a_result_the_provider_never_produced_is_an_error_not_an_empty_answer(live):
    class Empty:
        def __init__(self, inner):
            self.inner = inner

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def poll(self, context, occurrence_id):
            return {'operation': {'terminal': True}, 'result': None}
    broker = StudioSessionBroker(lambda u, r: Runtime(live.stack.provider, live.stack.ctx, live.stack.endpoint),
                                 Empty(live.stack.studio), live.stack.results, sleeper=lambda s: None)
    session = broker.open(user_id=1, connection_ref=CONNECTION, language_profile='sqlite-sql')
    with pytest.raises(BrokerError, match='without a result'):
        session.execute('select 1', (), max_rows=3, timeout_seconds=5)
    session.close()
    session.close()                                                                             # closing twice is harmless


def test_cancelling_when_nothing_runs_does_nothing_and_a_runtime_that_cannot_be_built_stops_the_open(live):
    session = live.broker.open(user_id=1, connection_ref=CONNECTION, language_profile='sqlite-sql')
    session.cancel()
    session.close()
    failing = StudioSessionBroker(lambda u, r: (_ for _ in ()).throw(BrokerError('The connection is not one of this user\'s.')),
                                  live.stack.studio, live.stack.results)
    adapter = DatabaseAdapter(profile=profile(dialectId='sqlite'), connector_owner='o', user_id=1, broker=failing,
                              access=live.access)
    with pytest.raises(BrokerError, match='not one of this user'):
        adapter.authenticate_or_resolve_identity(profile=profile(), credential=None, connector_owner='o')


class _Query:
    def __init__(self, server):
        self.server = server

    def filter_by(self, **kw):
        return types.SimpleNamespace(first=lambda: self.server if kw.get('id') == 7 and kw.get('user_id') == 1 else None)


def test_the_servers_runtime_is_the_users_own_saved_credential_connection_and_nothing_else(monkeypatch):
    import pgadmin.model as model
    server = types.SimpleNamespace(save_password=1, username='ai_limited')
    monkeypatch.setattr(model, 'Server', types.SimpleNamespace(query=_Query(server)), raising=False)
    built = []
    registry = types.SimpleNamespace(resolve=lambda context: types.SimpleNamespace(instance='provider'))
    service = types.SimpleNamespace(provider_registry=registry,
                                    workspace=lambda s: built.append(s) or ('context', {'route': {}}, 'root'))
    runtime_for = server_runtime_resolver(service)
    runtime = runtime_for(1, 'server:7')
    assert (runtime.provider, runtime.context) == ('provider', 'context') and built == [server]
    for ref, text in [('server:8', 'not one of this user'), ('connection:7', 'referenced as server'), ('server:x', 'referenced as server'),
                      (None, 'referenced as server')]:
        with pytest.raises(BrokerError, match=text):
            runtime_for(1, ref)
    with pytest.raises(BrokerError, match='not one of this user'):
        runtime_for(2, 'server:7')                                                              # another user's server
    server.save_password = 0
    with pytest.raises(BrokerError, match='does not save its credentials'):
        runtime_for(1, 'server:7')
    assert built == [server]                                                                    # a refused one built nothing
