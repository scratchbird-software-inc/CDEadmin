##########################################################################
# CDEadmin AI governance, step 4c (first part): statement classification, the connector service and its authorities.
##########################################################################

from __future__ import annotations

import copy
import sys
import threading
import types
from datetime import datetime, timedelta, timezone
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
    AdapterRegistry, AIAuthorization, AIVault, Authorities, Catalog, ConnectorError, ConnectorService, KeyGrants, classify,
)
from pgadmin.cdeadmin.ai_governance.authorities import connector_authorities, small_authorities  # noqa: E402
from pgadmin.cdeadmin.ai_governance.capability import CapabilityAdapter  # noqa: E402
from pgadmin.cdeadmin.ai_governance.connectors import CLASSES, STATES  # noqa: E402
from pgadmin.cdeadmin.user_config_db import UserConfigurationDatabase  # noqa: E402
from test_ai_governance_authorization import COMMANDS, ENFORCED, context, operation  # noqa: E402
from test_cdeadmin_ai_interface_assets import fixtures  # noqa: E402


# -- classification ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('language, source', [
    ('postgresql-sql', 'select * from orders where id = 1'), ('sqlite-sql', 'with a as (select 1) select * from a'),
    ('firebird-sql', 'select * from t where a = 1;'), ('mysql-sql', "select 'a;b' as x from t"),
    ('sqlite-sql', "select 'a;b' as x -- ; drop table t"), ('duckdb-sql', 'select count(*) from t group by a'),
    ('mariadb-sql', 'select a, b from t order by a limit 10'), ('cockroachdb-sql', 'select * from t where id = $1'),
])
def test_one_plain_select_is_read_only_at_the_lowest_risk(language, source):
    result = classify(source, language)
    assert result['classification'] == 'read_only' and result['risk'] == 'R1' and result['statementCount'] == 1


@pytest.mark.parametrize('language, source, verb, risk', [
    ('postgresql-sql', 'update t set a = 1 where id = 2', 'update', 'R4'), ('mysql-sql', 'insert into t values (1)', 'insert', 'R4'),
    ('mysql-sql', 'update t set a = 1', 'update', 'R5'), ('firebird-sql', 'delete from t', 'delete', 'R5'),
    ('postgresql-sql', 'delete from t where id = 1', 'delete', 'R4'), ('duckdb-sql', 'drop table t', 'drop', 'R5'),
    ('sqlite-sql', 'create table t (a int)', 'create', 'R5'), ('postgresql-sql', 'truncate t', 'truncate', 'R5'),
    ('postgresql-sql', 'grant select on t to u', 'grant', 'R5'), ('sqlite-sql', 'pragma writable_schema = 1', 'pragma', 'R4'),
    ('firebird-sql', 'execute procedure p', 'execute', 'R4'), ('postgresql-sql', 'call p()', 'call', 'R4'),
    ('mysql-sql', 'set global x = 1', 'set', 'R4'),
])
def test_a_statement_that_changes_anything_is_a_mutation_and_a_structural_or_every_row_one_is_r5(language, source, verb, risk):
    result = classify(source, language)
    assert result['classification'] == 'mutation' and result['verb'] == verb and result['risk'] == risk


def test_a_script_is_never_a_read_and_its_worst_statement_sets_the_risk():
    assert classify('select 1; select 2', 'postgresql-sql')['classification'] == 'mutation'
    hidden = classify('select 1; drop table t', 'postgresql-sql')
    assert hidden['classification'] == 'mutation' and hidden['risk'] == 'R5' and hidden['statementCount'] == 2


@pytest.mark.parametrize('language, source, text', [
    ('postgresql-sql', 'select * from t for update', 'UPDATE is not allowed'),
    ('postgresql-sql', "select nextval('s')", 'nextval'), ('duckdb-sql', "select * from read_csv('/etc/passwd')", 'read_csv'),
    ('postgresql-sql', "select * from dblink('x', 'select 1') as t(a int)", 'dblink'),
    ('mysql-sql', "select 1 into outfile '/tmp/x'", 'INTO is not allowed'), ('mysql-sql', 'select sleep(10)', 'sleep'),
    ('sqlite-sql', "select load_extension('x')", 'load_extension'),
])
def test_a_select_that_locks_sleeps_reads_files_or_writes_out_is_not_a_read(language, source, text):
    result = classify(source, language)
    assert result['classification'] == 'mutation' and result['risk'] == 'R4' and text in result['reason']


@pytest.mark.parametrize('language, source', [
    ('mysql-sql', 'select /*! drop table t */ 1'), ('mysql-sql', "select 'a\\'; drop table t; --'"),
    ('postgresql-sql', 'select $$x; drop table t$$'), ('postgresql-sql', 'select $tag$x$tag$'),
    ('firebird-sql', "select q'{a;b}' from rdb$database"), ('mariadb-sql', 'select /*M!100100 x */ 1'),
    ('mysql-sql', 'select /*+ index(t i) */ 1 from t'), ('sqlite-sql', 'select 1\x00 from t'),
])
def test_anything_that_could_make_the_lexers_disagree_is_unknown_not_read_only(language, source):
    result = classify(source, language)
    assert result['classification'] == 'unknown' and result['risk'] == 'R4'


@pytest.mark.parametrize('language, source', [
    ('cypher', 'match (n) return n'), ('clickhouse-sql', 'select 1'), ('postgresql-sql', 'explain select 1'),
    ('mysql-sql', 'show tables'), ('sqlite-sql', ''), ('sqlite-sql', '   '), ('sqlite-sql', None), ('sqlite-sql', 5),
    ('postgresql-sql', 'select ' + 'a,' * 200000 + 'b'),
])
def test_what_cannot_be_read_completely_is_unknown_and_needs_approval(language, source):
    result = classify(source, language)
    assert result['classification'] == 'unknown' and result['risk'] == 'R4'


def test_a_word_inside_a_string_or_comment_is_not_code():
    assert classify("select 'drop table t' as note from t", 'postgresql-sql')['classification'] == 'read_only'
    assert classify('select 1 /* delete from t */', 'sqlite-sql')['classification'] == 'read_only'
    assert classify('select "update" from t', 'postgresql-sql')['classification'] == 'read_only'


# -- the connector service ------------------------------------------------------------------------------------------------------------
class Adapter:
    """A well-behaved adapter whose answers a test can change."""

    def __init__(self, profile, connector_owner, script):
        self.profile, self.owner, self.script = profile, connector_owner, script
        self.closed = self.sequence = 0
        self.saw_credential = None
        self.executed = []

    def describe(self):
        return {'connectorClass': self.profile['connectorClass'], 'implementation': 'fake'}

    def validate_configuration(self, profile):
        return self.script.get('config', {'valid': True, 'errors': []})

    def authenticate_or_resolve_identity(self, *, profile, credential, connector_owner):
        if credential is not None:
            self.saw_credential = bytes(credential)
        return self.script.get('identity', {'principalId': profile['principalBinding'], 'sessionId': connector_owner + ':s1',
                                            'borrowedInteractiveSession': False})

    def discover_capabilities(self):
        return self.script.get('capabilities', {'snapshotRef': 'snap:1'})

    def test(self, destructive=False):
        return self.script.get('test', {'success': True, 'category': 'ok', 'message': ''})

    def prepare(self, operation):
        self.sequence += 1
        base = {'preparedId': 'p%d' % self.sequence, 'sideEffects': False, 'riskClass': 'R1',
                'expiresAt': (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
        base.update(self.script.get('prepared', {}))
        return base

    def execute(self, prepared, approval=None):
        self.executed.append(prepared['preparedId'])
        return {'status': 'success', 'result': {'rows': 1}}

    def cancel(self, reference):
        return {'cancelled': True}

    def health(self):
        dims = {name: 'ready' for name in ('transport', 'authentication', 'authorization', 'capability_discovery',
                                           'version_compatibility', 'task_execution', 'database_session_pool')}
        dims.update(self.script.get('dimensions', {}))
        return {'dimensions': dims}

    def close(self):
        self.closed += 1


def connector_profile(**override):
    base = {**fixtures()['AIConnectorProfile'], 'state': 'unconfigured'}
    base.update(override)
    return base


def mcp_profile(**override):
    base = connector_profile(connectorClass='mcp_generic', mcpEndpointRef='endpoint:mcp', mcpProtocolProfile='mcp-2025',
                             providerId=None, connectionProfileRef=None)
    base.update(override)
    return base


class World:
    def __init__(self, vault=None, script=None, clock=None, profile=None):
        self.script, self.adapters_made = script if script is not None else {}, []
        self.registry = AdapterRegistry()

        def factory(profile, connector_owner):
            adapter = Adapter(profile, connector_owner, self.script)
            self.adapters_made.append(adapter)
            return adapter
        self.registry.register('database_provider', '1.0.0', factory)
        self.registry.register('mcp_generic', '1.0.0', factory)
        self.service = ConnectorService(self.registry, vault, **({'clock': clock} if clock else {}))
        self.profile = profile or connector_profile()
        self.service.ensure(self.profile)

    @property
    def adapter(self):
        return self.adapters_made[-1]

    def enable(self, **kw):
        return self.service.enable(self.profile['connectorId'], **kw)


@pytest.fixture()
def db(tmp_path):
    return UserConfigurationDatabase(tmp_path / 'user.fdb', kdf_iterations=10_000, auto_test_unlock_key='correct horse')


@pytest.fixture()
def world(db):
    vault = AIVault(db, grants=KeyGrants())
    vault.put_secret(1, 'firebird', 'p@ssw0rd-DO-NOT-LEAK')
    return World(vault, profile=mcp_profile(credentialRef='cde-secret://ai/firebird'))


def test_the_state_machine_and_classes_come_from_the_specification():
    assert 'reauthorization_required' in STATES and 'ready' in STATES and len(STATES) == 11
    assert 'database_provider' in CLASSES and 'cdeadmin_capability' in CLASSES


def test_a_record_starts_unconfigured_or_disabled_and_a_profile_that_breaks_its_contract_is_refused():
    w = World()
    assert w.service.get('connector-main')['state'] == 'unconfigured'
    off = World()
    off.service.ensure(connector_profile(connectorId='connector-off', enabled=False))
    assert off.service.get('connector-off')['state'] == 'disabled'
    with pytest.raises(ConnectorError, match='profile is invalid'):
        w.service.ensure({**connector_profile(), 'connectorClass': 'nonsense'})
    with pytest.raises(ConnectorError, match='Unknown AI connector'):
        w.service.get('ghost')
    with pytest.raises(ConnectorError, match='must be an object'):
        w.service.ensure('x')


def test_enabling_authenticates_a_dedicated_principal_checks_health_and_passes_the_credential_only_as_a_lease(world):
    view = world.enable(user_id=1)
    assert view['state'] == 'ready' and view['identity']['principalId'] == 'cdeadmin-ai' and view['health']['ready'] is True
    assert view['descriptor']['adapterVersion'] == '1.0.0' and view['capabilities'] == {'snapshotRef': 'snap:1'}
    assert world.adapter.saw_credential == b'p@ssw0rd-DO-NOT-LEAK'
    assert 'DO-NOT-LEAK' not in repr(view)


@pytest.mark.parametrize('identity', [
    {'principalId': 'someone-else', 'sessionId': 's', 'borrowedInteractiveSession': False},
    {'principalId': 'cdeadmin-ai', 'sessionId': '', 'borrowedInteractiveSession': False},
    {'principalId': 'cdeadmin-ai', 'sessionId': 's', 'borrowedInteractiveSession': True},
    {'principalId': 'cdeadmin-ai', 'sessionId': 'the-users-session', 'borrowedInteractiveSession': False},
])
def test_a_connector_without_its_own_principal_and_session_fails_closed(world, identity):
    world.script['identity'] = identity
    view = world.enable(user_id=1, interactive_session_id='the-users-session')
    assert view['state'] == 'permission_failed' and view['identity'] is None and world.adapter.closed == 1
    with pytest.raises(ConnectorError, match='not usable'):
        world.service.prepare('connector-main', {'x': 1})


@pytest.mark.parametrize('script, state, text', [
    ({'config': {'valid': False, 'errors': ['bad host']}}, 'error', 'bad host'),
    ({'test': {'success': False, 'category': 'version', 'message': 'too old'}}, 'version_incompatible', 'too old'),
    ({'test': {'success': False, 'category': 'transport', 'message': 'no route'}}, 'unreachable', 'no route'),
])
def test_a_configuration_or_test_failure_closes_the_adapter_and_names_the_state(world, script, state, text):
    world.script.update(script)
    view = world.enable(user_id=1)
    assert view['state'] == state and text in ' '.join(view['diagnostics']) and world.adapter.closed == 1


def test_a_degraded_dimension_leaves_the_connector_usable_but_degraded_and_an_adapter_that_raises_fails_closed(world):
    world.script['dimensions'] = {'transport': 'unavailable'}
    view = world.enable(user_id=1)
    assert view['state'] == 'degraded' and view['health']['ready'] is False
    world.script['dimensions'] = {}
    assert world.service.health('connector-main')['ready'] is True and world.service.get('connector-main')['state'] == 'ready'
    world.script['capabilities'] = None
    assert world.enable(user_id=1)['state'] == 'error'                           # an adapter bug is a closed connector, not a crash


def test_the_credential_is_needed_and_a_missing_or_locked_one_stops_enabling(db):
    vault = AIVault(db, grants=KeyGrants())
    w = World(vault, profile=mcp_profile(credentialRef='cde-secret://ai/absent'))
    view = w.enable(user_id=1)
    assert view['state'] == 'error' and 'not available' in ' '.join(view['diagnostics'])
    none = World(None, profile=mcp_profile(connectorId='c2', credentialRef='cde-secret://ai/x'))
    assert none.service.enable('c2', user_id=1)['state'] == 'error'


def test_no_adapter_installed_leaves_the_connector_unconfigured_and_says_so():
    w = World()
    w.service.ensure(connector_profile(connectorId='c-ext', connectorClass='external_service', credentialRef=None,
                                       providerId=None, connectionProfileRef=None))
    view = w.service.enable('c-ext', user_id=1)
    assert view['state'] == 'unconfigured' and 'No external_service adapter is installed.' in view['diagnostics']


def test_a_prepared_operation_runs_once_and_only_if_current_and_unexpired(world):
    world.enable(user_id=1)
    prepared = world.service.prepare('connector-main', {'kind': 'read'})
    assert prepared['connectorId'] == 'connector-main' and prepared['connectorRevision'] == 1
    assert world.service.execute('connector-main', prepared['preparedId'], {'approvalId': 'a'}) == {'status': 'success', 'result': {'rows': 1}}
    with pytest.raises(ConnectorError, match='Unknown prepared operation'):
        world.service.execute('connector-main', prepared['preparedId'])           # never twice
    stale = world.service.prepare('connector-main', {})
    world.service.refresh_capabilities('connector-main')                         # the connector changed: revision 2
    with pytest.raises(ConnectorError, match='Unknown prepared operation'):
        world.service.execute('connector-main', stale['preparedId'])             # the refresh voided it
    world.script['prepared'] = {'expiresAt': (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()}
    old = world.service.prepare('connector-main', {})
    with pytest.raises(ConnectorError, match='has expired'):
        world.service.execute('connector-main', old['preparedId'])
    world.script['prepared'] = {}
    with pytest.raises(ConnectorError, match='Approval evidence is an object'):
        world.service.execute('connector-main', world.service.prepare('connector-main', {})['preparedId'], 'text')


def test_preparation_must_be_identified_side_effect_free_and_secret_free(world):
    world.enable(user_id=1)
    world.script['prepared'] = {'preparedId': ''}
    with pytest.raises(ConnectorError, match='identified and side-effect free'):
        world.service.prepare('connector-main', {})
    world.script['prepared'] = {'sideEffects': True}
    with pytest.raises(ConnectorError, match='identified and side-effect free'):
        world.service.prepare('connector-main', {})
    world.script['prepared'] = {}
    with pytest.raises(GovernanceError_, match='Raw credential'):
        world.service.prepare('connector-main', {'password': 'x'})


GovernanceError_ = __import__('pgadmin.cdeadmin.ai_governance.common', fromlist=['GovernanceError']).GovernanceError


def test_a_prepared_operation_cannot_run_twice_under_a_race(world):
    world.enable(user_id=1)
    prepared = world.service.prepare('connector-main', {})
    outcomes = []

    def run():
        try:
            world.service.execute('connector-main', prepared['preparedId'])
            outcomes.append('ran')
        except ConnectorError:
            outcomes.append('refused')
    threads = [threading.Thread(target=run) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert outcomes.count('ran') == 1 and outcomes.count('refused') == 11 and world.adapter.executed == [prepared['preparedId']]


def test_disable_revoke_and_a_forced_reauthorization_close_everything_and_a_revoked_connector_stays_revoked(world):
    world.enable(user_id=1)
    first = world.service.prepare('connector-main', {})
    assert world.service.require_reauthorization() == ['connector-main']
    view = world.service.get('connector-main')
    assert view['state'] == 'reauthorization_required' and view['identity'] is None and view['preparedCount'] == 0
    with pytest.raises(ConnectorError, match='not usable'):
        world.service.execute('connector-main', first['preparedId'])
    assert world.service.require_reauthorization() == []                         # nothing left to send back
    world.enable(user_id=1)
    assert world.service.disable('connector-main')['state'] == 'disabled'
    world.enable(user_id=1)
    assert world.service.revoke('connector-main')['state'] == 'revoked'
    with pytest.raises(ConnectorError, match='revoked connector cannot be enabled'):
        world.enable(user_id=1)
    world.service.close_all()


def test_the_connector_authorities_follow_the_connectors_current_state(world):
    authorities = connector_authorities(world.service)
    profile = world.profile
    ask = lambda name: authorities[name]({}, {}, connector=profile)  # noqa: E731
    assert ask('connectorHealth')['allowed'] is False and 'unconfigured' in ask('connectorHealth')['reason']
    world.enable(user_id=1)
    assert ask('connectorHealth') == {'allowed': True, 'reason': 'Connector has verified usable state.', 'evidenceRef': 'ai-connector:1'}
    assert ask('databasePrecheck')['allowed'] is True and ask('backendAuthorization')['evidenceRef'] == 'ai-principal:cdeadmin-ai'
    world.service.require_reauthorization()
    assert not any(ask(name)['allowed'] for name in authorities)                  # an emergency stops all three at once
    ghost = authorities['connectorHealth']({}, {}, connector={**profile, 'connectorId': 'ghost'})
    assert ghost['allowed'] is False and 'not known' in ghost['reason']


def test_the_whole_decision_now_passes_for_an_enabled_connector_and_stops_when_it_is_sent_back(world):
    world.enable(user_id=1)
    everyone = {name: (lambda op, ctx, **d: {'allowed': True, 'reason': '', 'evidenceRef': None})
                for name in ('emergencyState', 'delegation', 'connectorPolicy', 'environmentPolicy', 'dataEgress', 'budget',
                             'planValidation', 'approvalValidation', 'modelHealth')}
    guard = AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), authorities=Authorities({
        **everyone, **connector_authorities(world.service)}), new_id=lambda: 'd1')
    ctx = context()
    ctx['connectorProfile'] = {**world.profile, 'state': 'ready'}
    decision = guard.evaluate(operation(phase='execute'), ctx)
    assert decision['allowed'] is True and decision['completedChecks'][-1]['name'] == 'backend_authorization'
    world.service.require_reauthorization()
    again = guard.evaluate(operation(phase='execute'), ctx)
    assert again['allowed'] is False and again['deniedAt'] == 'connector'


# -- the capability connector ------------------------------------------------------------------------------------------------------
def test_the_capability_connector_lists_only_commands_a_host_route_enforces_and_runs_nothing():
    empty = Catalog(COMMANDS, {})
    adapter = CapabilityAdapter(empty, profile={'principalBinding': 'p'}, connector_owner='o')
    assert adapter.discover_capabilities()['commandCount'] == 0 and adapter.prepare({})['catalog'] == []
    listed = CapabilityAdapter(Catalog(COMMANDS, ENFORCED), profile={'principalBinding': 'p'}, connector_owner='o')
    rows = listed.prepare({})['catalog']
    assert {r['id'] for r in rows} == set(ENFORCED) and all(r['riskClass'] for r in rows)
    assert listed.execute({'catalog': rows})['result'] == {'catalog': rows} and listed.cancel('x') == {'cancelled': False}
    assert listed.authenticate_or_resolve_identity(profile={'principalBinding': 'p'}, credential=None, connector_owner='o')[
        'borrowedInteractiveSession'] is False
    listed.close()
    assert listed.test()['success'] is False and listed.health()['dimensions']['transport'] == 'ready'


def test_the_registry_refuses_unknown_classes_duplicates_and_adapters_missing_a_method():
    registry = AdapterRegistry()
    with pytest.raises(ConnectorError, match='Unknown AI connector class'):
        registry.register('nonsense', '1', lambda **kw: None)
    with pytest.raises(ConnectorError, match='factory is required'):
        registry.register('database_provider', '1', 'no')
    remove = registry.register('database_provider', '1', lambda **kw: object())
    with pytest.raises(ConnectorError, match='already registered'):
        registry.register('database_provider', '1', lambda **kw: object())
    with pytest.raises(ConnectorError, match='requires describe'):
        registry.create({'connectorClass': 'database_provider', 'connectorId': 'c'})
    assert registry.has('database_provider') and registry.classes() == ['database_provider']
    remove()
    assert not registry.has('database_provider') and registry.create({'connectorClass': 'database_provider', 'connectorId': 'c'}) is None


# -- the routes ----------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def api(monkeypatch, tmp_path, world):
    import flask_security
    from flask import Flask
    from pgadmin.cdeadmin.ai_governance import EventStore, routes
    from pgadmin.cdeadmin.workspace import assets
    from test_ai_governance_authorization import FakeAssets, IDENTITY
    who = types.SimpleNamespace(id=1, username='dalton', roles=[types.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    stored = {'connector': (IDENTITY['connectorProfile'], world.profile)}
    monkeypatch.setattr(assets, 'service_for_app', lambda app: FakeAssets(stored))
    state = types.SimpleNamespace(permissions=['ai.manage_connectors'])
    monkeypatch.setattr(routes, '_permissions', lambda app, user: list(state.permissions))
    app = Flask('ai')
    app.extensions[routes.EVENTS_KEY] = EventStore(tmp_path / 'ai.fdb')
    app.extensions[routes.CONNECTORS_KEY] = world.service
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), state=state, app=app, routes=routes, world=world)


def test_the_connector_routes_load_the_stored_profile_need_the_manage_permission_and_report_state(api):
    body = {'projectKey': 'proj', 'connectorId': 'connector-main'}
    enabled = api.client.post('/cdeadmin/ai/connectors/enable', json=body).get_json()['data']
    assert enabled['state'] == 'ready' and enabled['profile']['name'] == 'Main connector'
    assert api.client.post('/cdeadmin/ai/connectors/health', json=body).get_json()['data']['ready'] is True
    assert api.client.post('/cdeadmin/ai/connectors/refresh', json=body).get_json()['data']['revision'] == 2
    listed = api.client.get('/cdeadmin/ai/connectors').get_json()['data']
    assert [c['profile']['connectorId'] for c in listed['connectors']] == ['connector-main'] and 'database_provider' in listed['classes']
    assert api.client.post('/cdeadmin/ai/connectors/disable', json=body).get_json()['data']['state'] == 'disabled'
    assert api.client.post('/cdeadmin/ai/connectors/revoke', json=body).get_json()['data']['state'] == 'revoked'
    assert api.client.post('/cdeadmin/ai/connectors/enable', json=body).status_code == 409
    assert api.client.post('/cdeadmin/ai/connectors/view', json={**body, 'connectorId': 'ghost'}).status_code == 404
    api.state.permissions = ['ai.use']
    assert api.client.post('/cdeadmin/ai/connectors/enable', json=body).status_code == 403
    assert api.client.post('/cdeadmin/ai/connectors/enable', data='x', content_type='text/plain').status_code == 400


def test_a_forced_reauthorization_sends_enabled_connectors_back_through_the_route_wiring(api):
    api.client.post('/cdeadmin/ai/connectors/enable', json={'projectKey': 'proj', 'connectorId': 'connector-main'})
    api.routes.reauthorize(api.app)
    assert api.world.service.get('connector-main')['state'] == 'reauthorization_required'
