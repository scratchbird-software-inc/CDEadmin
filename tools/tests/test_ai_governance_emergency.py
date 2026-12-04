##########################################################################
# CDEadmin AI governance, step 4a: the emergency record, the run registry, the lock hook and the small authorities.
##########################################################################

from __future__ import annotations

import copy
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
    AIAuthorization, ApprovalFailure, ApprovalService, Authorities, Catalog, DecisionLedger, EventStore,
)
from pgadmin.cdeadmin.ai_governance.authorities import (  # noqa: E402
    budget, connector_policy, data_egress, delegation, environment_policy, model_health, small_authorities,
)
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.emergency import EmergencyControl, RunRegistry  # noqa: E402
from test_ai_governance_authorization import (  # noqa: E402
    COMMANDS, ENFORCED, FakeAssets, IDENTITY, context, operation, profiles,
)
from test_cdeadmin_ai_interface_assets import fixtures  # noqa: E402


def admin(user_id=1, **extra):
    return {'id': user_id, 'permissions': ['ai.admin'], 'isAIPrincipal': False, **extra}


@pytest.fixture()
def store(tmp_path):
    return EventStore(tmp_path / 'ai.fdb')


@pytest.fixture()
def world(store):
    approvals = ApprovalService(store)
    ledger = DecisionLedger()
    registry = RunRegistry()
    control = EmergencyControl(store, approvals, registry, on_reauthorize=ledger.clear)
    return types.SimpleNamespace(store=store, approvals=approvals, ledger=ledger, registry=registry, control=control)


def ops(**override):
    return {'riskClass': 'R1', 'commandId': 'ai.query.execute_read', **override}


def ctx(**override):
    return {'agentProfile': {'profileId': 'agent-main'}, 'modelProfile': {'profileId': 'model-main'},
            'connectorProfile': {'credentialRef': 'cde-secret://ai/db'}, **override}


# -- the record --------------------------------------------------------------------------------------------------------------
def test_nothing_is_disabled_until_an_administrator_says_so(world):
    state = world.control.snapshot()
    assert state['moduleEnabled'] and state['writesEnabled'] and state['standingApprovalsEnabled']
    assert state['approvalRevision'] == 0 and state['reauthorizationRevision'] == 0
    assert world.control.authority(ops(), ctx())['allowed'] is True


def test_only_a_human_administrator_can_act_and_the_reason_and_switches_are_checked(world):
    with pytest.raises(ApprovalFailure, match='lacks ai.admin'):
        world.control.disable_writes(reason='x', user={'id': 5, 'permissions': ['ai.use']})
    with pytest.raises(ApprovalFailure, match='AI/model principal'):
        world.control.disable_writes(reason='x', user=admin(isAIPrincipal=True))
    with pytest.raises(GovernanceError, match='reason is invalid'):
        world.control.disable_writes(reason='', user=admin())
    with pytest.raises(GovernanceError, match='must be boolean'):
        world.control.configure(module_enabled='yes', writes_enabled=True, standing_approvals_enabled=True,
                                reason='x', user=admin())
    with pytest.raises(GovernanceError, match='must be boolean'):
        world.control.set_models_disabled(['m'], 'yes', 'x', admin())
    assert world.store.count('ai.emergency') == 0


def test_disabling_writes_blocks_only_r4_and_above_and_raises_the_approval_epoch(world):
    world.control.disable_writes(reason='Freeze', user=admin())
    state = world.control.snapshot()
    assert state['writesEnabled'] is False and state['approvalRevision'] == 1
    assert world.control.authority(ops(), ctx())['allowed'] is True
    denied = world.control.authority(ops(riskClass='R4', commandId='ai.query.execute_mutation'), ctx())
    assert denied['allowed'] is False and denied['reason'] == 'AI live writes are disabled.'
    assert world.approvals.epoch() == 1                                       # one epoch for approvals and emergency


def test_the_state_is_the_log_so_a_new_process_sees_the_same_emergency(world):
    world.control.disable_all(reason='Incident', user=admin())
    again = EmergencyControl(world.store, ApprovalService(world.store))
    assert again.snapshot()['moduleEnabled'] is False
    refused = again.authority(ops(), ctx())
    assert refused['allowed'] is False and refused['reason'] == 'The AI module is disabled.'
    assert world.store.verify() == (True, None)


def test_configure_re_enables_and_only_a_restriction_raises_the_epoch(world):
    world.control.configure(module_enabled=False, writes_enabled=False, standing_approvals_enabled=False,
                            reason='Lock down', user=admin())
    assert world.approvals.epoch() == 1
    state = world.control.configure(module_enabled=True, writes_enabled=True, standing_approvals_enabled=True,
                                    reason='All clear', user=admin())
    assert state['moduleEnabled'] and state['writesEnabled'] and state['approvalRevision'] == 1   # relaxing: no new epoch
    again = world.control.configure(module_enabled=True, writes_enabled=True, standing_approvals_enabled=True,
                                    reason='Nothing changed', user=admin())
    assert again['approvalRevision'] == 1


@pytest.mark.parametrize('method, refs, key, operation_change, context_change, text', [
    ('set_models_disabled', ['model-main'], 'disabledModelRefs', {}, {}, 'The model profile is disabled.'),
    ('set_agents_revoked', ['agent-main'], 'revokedAgentRefs', {}, {}, 'The agent profile is revoked.'),
    ('set_credentials_revoked', ['cde-secret://ai/db'], 'revokedCredentialRefs', {}, {}, 'connector credential is revoked'),
    ('set_commands_disabled', ['ai.query.execute_read'], 'disabledCommandIds', {}, {}, 'command is disabled for AI'),
])
def test_a_scoped_switch_denies_exactly_what_it_names_and_can_be_turned_off(world, method, refs, key,
                                                                          operation_change, context_change, text):
    getattr(world.control, method)(refs, True, 'Incident', admin())
    assert world.control.snapshot()[key] == sorted(refs)
    assert text in world.control.authority(ops(**operation_change), ctx(**context_change))['reason']
    other = ctx(agentProfile={'profileId': 'other'}, modelProfile={'profileId': 'other'},
                connectorProfile={'credentialRef': 'cde-secret://ai/other'})
    assert world.control.authority(ops(commandId='ai.other'), other)['allowed'] is True
    getattr(world.control, method)(refs, False, 'Resolved', admin())
    assert world.control.snapshot()[key] == []
    assert world.control.authority(ops(), ctx())['allowed'] is True


def test_revoking_a_credential_voids_held_decisions_but_turning_one_off_does_not(world):
    world.ledger.hold('d1', 7, 'c', {}, 17, 60)
    world.control.set_credentials_revoked(['cde-secret://ai/db'], False, 'Restored', admin())
    assert world.ledger._held                                                  # un-revoking voids nothing
    world.control.set_credentials_revoked(['cde-secret://ai/db'], True, 'Leaked', admin())
    assert world.ledger._held == {} and world.control.snapshot()['reauthorizationRevision'] == 1


def test_disable_all_stops_every_run_voids_decisions_and_forces_reauthorization(world):
    cancelled = []
    world.registry.register('run-1', cancelled.append, ['plan-a'])
    world.registry.register('run-2', cancelled.append, ['plan-b'], continue_while_locked=True)
    world.ledger.hold('d1', 7, 'c', {}, 17, 60)
    state = world.control.disable_all(reason='Incident', user=admin())
    assert sorted(cancelled) == ['Incident', 'Incident'] and world.registry.ids() == []
    assert state['moduleEnabled'] is False and state['approvalRevision'] == 1 and state['reauthorizationRevision'] == 1
    assert world.ledger._held == {}
    assert world.store.verify() == (True, None)


def test_killing_runs_by_scope_and_the_forced_reauthorization_action(world):
    seen = []
    world.registry.register('run-1', lambda why: seen.append(('1', why)), ['plan-a', 'conn-1'])
    world.registry.register('run-2', lambda why: seen.append(('2', why)), ['plan-b'])
    assert world.control.kill_runs(reason='Stop plan a', user=admin(), scope=['plan-a']) == ['run-1']
    assert seen == [('1', 'Stop plan a')] and world.registry.ids() == ['run-2']
    world.ledger.hold('d1', 7, 'c', {}, 17, 60)
    state = world.control.force_reauthorization('Keys rotated', admin())
    assert state['reauthorizationRevision'] == 1 and state['approvalRevision'] == 1 and world.ledger._held == {}
    assert world.control.kill_runs(reason='All', user=admin()) == ['run-2']


def test_tool_catalogs_are_cleared_through_the_callback_and_counted(world):
    cleared = []
    state = world.control.clear_tool_catalogs('Rebuild', admin(), clear=lambda: cleared.append(1))
    assert cleared == [1] and state['toolCatalogRevision'] == 1


def test_the_emergency_authority_names_the_revisions_it_judged_on(world):
    world.control.force_reauthorization('Rotate', admin())
    assert world.control.authority(ops(), ctx())['evidenceRef'] == 'ai-emergency-state:1:1'


# -- the run registry and the lock hook -----------------------------------------------------------------------------------------
def test_a_run_is_registered_once_and_can_leave_on_its_own():
    registry = RunRegistry()
    leave = registry.register('run-1', lambda why: None)
    with pytest.raises(GovernanceError, match='already registered'):
        registry.register('run-1', lambda why: None)
    with pytest.raises(GovernanceError, match='cancel callback'):
        registry.register('run-2', 'not callable')
    leave()
    leave()                                                                 # leaving twice is harmless
    assert registry.ids() == []


def test_locking_stops_the_runs_that_did_not_choose_to_continue_and_only_those():
    registry, cancelled = RunRegistry(), []
    registry.register('stops', cancelled.append)
    registry.register('continues', cancelled.append, continue_while_locked=True)
    assert registry.on_lock() == ['stops']
    assert cancelled == ['The user locked the session.'] and registry.ids() == ['continues']
    assert registry.on_lock() == []                                         # a second lock finds nothing more to stop


def test_a_run_whose_cancel_raises_is_still_removed_from_the_registry():
    registry = RunRegistry()
    def boom(why):
        raise RuntimeError('cancel failed')
    registry.register('run-1', boom)
    with pytest.raises(RuntimeError):
        registry.kill([], 'Stop')
    assert registry.ids() == []


def test_the_registry_is_safe_under_concurrent_use():
    registry, cancelled = RunRegistry(), []
    lock = threading.Lock()
    def cancel(why):
        with lock:
            cancelled.append(why)
    threads = [threading.Thread(target=registry.register, args=('r%d' % n, cancel, ['s'])) for n in range(60)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    killers = [threading.Thread(target=registry.kill, args=([], 'stop')) for _ in range(4)]
    [t.start() for t in killers]
    [t.join() for t in killers]
    assert len(cancelled) == 60 and registry.ids() == []                    # each run was cancelled exactly once


def test_the_stores_lock_calls_the_listeners_once_and_a_failing_listener_cannot_keep_it_unlocked(tmp_path):
    from pgadmin.cdeadmin.user_config_db import UserConfigurationDatabase
    database = UserConfigurationDatabase(tmp_path / 'user.fdb', kdf_iterations=10_000, auto_test_unlock_key='key-1')
    calls = []
    database.add_lock_listener(lambda: calls.append('first'))
    def failing():
        raise RuntimeError('listener broke')
    database.add_lock_listener(failing)
    database.add_lock_listener(lambda: calls.append('last'))
    assert database.is_unlocked()
    database.lock()
    assert calls == ['first', 'last'] and not database.is_unlocked()
    database.lock()                                                          # already locked: nothing to announce
    assert calls == ['first', 'last']
    with pytest.raises(TypeError, match='callable'):
        database.add_lock_listener('nope')


# -- the small authorities ---------------------------------------------------------------------------------------------------------
def test_model_delegation_policy_and_environment_authorities():
    p = profiles()
    assert model_health({}, {}, model=p['modelProfile'])['allowed'] is True
    assert model_health({}, {}, model={**p['modelProfile'], 'enabled': False})['reason'] == 'Model profile is disabled.'
    assert delegation({}, {}, agent=p['agentProfile'], connector=p['connectorProfile'], risk='R1')['allowed'] is True
    other = {**p['connectorProfile'], 'connectorId': 'connector-other'}
    assert delegation({}, {}, agent=p['agentProfile'], connector=other, risk='R1')['reason'] == 'Agent does not bind this connector.'
    assert connector_policy({}, {'dataPolicy': p['dataPolicy']}, connector=p['connectorProfile'], command=None,
                            risk='R1')['allowed'] is True
    wrong = {**p['connectorProfile'], 'policyRef': 'other-policy'}
    assert connector_policy({}, {'dataPolicy': p['dataPolicy']}, connector=wrong, command=None, risk='R1')['allowed'] is False
    assert environment_policy({'environment': 'dev'}, {}, connector=None, command=None, risk='R1')['evidenceRef'] == 'environment:dev'
    assert environment_policy({'environment': ''}, {}, connector=None, command=None, risk='R1')['allowed'] is False
    assert budget({}, {}, budgetPolicy={})['allowed'] is True


@pytest.mark.parametrize('model_change, policy_change, content, allowed, text', [
    ({}, {}, None, True, ''),
    ({}, {'allowedModelProfileRefs': ['model-other']}, None, False, 'not admitted by data policy'),
    ({}, {'allowedModelProfileRefs': []}, None, True, ''),
    ({'approvedClassificationMax': 'PUBLIC'}, {}, {'classification': 'INTERNAL'}, False, 'not approved for this classification'),
    ({'approvedClassificationMax': 'REGULATED'}, {}, {'classification': 'RESTRICTED'}, False, 'local or self-hosted'),
    ({'approvedClassificationMax': 'REGULATED', 'runtimeClass': 'local'}, {}, {'classification': 'RESTRICTED'}, True, ''),
    ({'approvedClassificationMax': 'REGULATED'}, {'requireLocalForRestricted': False}, {'classification': 'RESTRICTED'}, True, ''),
    ({}, {}, {'classification': 'MYSTERY'}, False, 'unknown classification'),
])
def test_data_egress_holds_the_model_to_its_approval_and_the_policys_locality_rule(model_change, policy_change, content,
                                                                                 allowed, text):
    p = profiles()
    model, policy = {**p['modelProfile'], **model_change}, {**p['dataPolicy'], **policy_change}
    result = data_egress({'modelVisibleContent': content}, {}, model=model, dataPolicy=policy)
    assert result['allowed'] is allowed and text in result['reason']


def test_a_bounded_direct_read_needs_no_plan_but_a_direct_write_still_does(store):
    from pgadmin.cdeadmin.ai_governance import PlanLifecycle
    lifecycle = PlanLifecycle(store, ApprovalService(store))
    assert lifecycle.authority({'riskClass': 'R1', 'plan': None}, {})['evidenceRef'] == 'ai-plan:bounded-direct'
    assert lifecycle.authority({'riskClass': 'R4', 'plan': None}, {})['allowed'] is False


# -- the routes and the production wiring ---------------------------------------------------------------------------------------
@pytest.fixture()
def api(monkeypatch, store):
    import flask_security
    from flask import Flask
    who = types.SimpleNamespace(id=1, username='dalton', roles=[types.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.ai_governance import routes
    from pgadmin.cdeadmin.workspace import assets
    stored = {kind.lower(): (IDENTITY[kind], value) for kind, value in profiles().items() if kind in IDENTITY}
    monkeypatch.setattr(assets, 'service_for_app', lambda app: FakeAssets(stored))
    state = types.SimpleNamespace(permissions=['ai.use', 'ai.delegate_read', 'ai.admin'])
    monkeypatch.setattr(routes, '_permissions', lambda app, user: list(state.permissions))
    app = Flask('ai')
    app.extensions[routes.EVENTS_KEY] = store
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), state=state, app=app, routes=routes, store=store)


def test_the_emergency_routes_need_the_admin_permission_and_change_what_the_authority_says(api):
    assert api.client.get('/cdeadmin/ai/emergency').get_json()['data']['moduleEnabled'] is True
    api.state.permissions = ['ai.use']
    denied = api.client.post('/cdeadmin/ai/emergency', json={'action': 'disable_writes', 'reason': 'x'})
    assert denied.status_code == 403
    api.state.permissions = ['ai.admin']
    ok = api.client.post('/cdeadmin/ai/emergency', json={'action': 'disable_writes', 'reason': 'Freeze'})
    assert ok.get_json()['data']['writesEnabled'] is False
    assert api.client.post('/cdeadmin/ai/emergency', json={'action': 'commands_disabled', 'refs': ['a'], 'on': True,
                                                           'reason': 'x'}).get_json()['data']['disabledCommandIds'] == ['a']
    assert api.client.post('/cdeadmin/ai/emergency', json={'action': 'kill_runs', 'reason': 'x'}).get_json()['data'] == {'killed': []}
    assert api.client.post('/cdeadmin/ai/emergency', json={'action': 'bogus', 'reason': 'x'}).status_code == 400
    assert api.client.post('/cdeadmin/ai/emergency', data='x', content_type='text/plain').status_code == 400
    assert api.client.post('/cdeadmin/ai/approvals/invalidate', json={'all': True, 'reason': 'Emergency'}
                           ).get_json()['data']['epoch'] == api.routes.approvals_for(api.app).epoch()


def test_a_run_started_to_continue_while_locked_records_the_choice(api, monkeypatch):
    from ai_plan_fixtures import Validator, plan as full_plan
    from pgadmin.cdeadmin.ai_governance import PlanLifecycle
    from pgadmin.cdeadmin.workspace import assets
    from datetime import datetime, timezone
    stored = {kind.lower(): (IDENTITY[kind], value) for kind, value in profiles().items() if kind in IDENTITY}
    stored['plan'] = ('cdeadmin.ai_interface.plan.v1', full_plan())
    monkeypatch.setattr(assets, 'service_for_app', lambda app: FakeAssets(stored))
    clock = lambda: datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)  # noqa: E731
    approvals = api.routes.approvals_for(api.app)
    api.app.extensions[api.routes.PLANS_KEY] = PlanLifecycle(api.store, approvals, clock=clock, step_validator=Validator(clock),
                                                             context_revision=lambda p, c: 'context:7')
    api.state.permissions = ['ai.use', 'ai.delegate_draft', 'ai.delegate_write']
    base = {'projectKey': 'proj', 'agentProfileId': 'agent-main', 'planId': 'plan-main'}
    api.client.post('/cdeadmin/ai/plans/validate', json=base)
    api.client.post('/cdeadmin/ai/plans/approve', json={**base, 'requirementId': 'req-1'})
    bad = api.client.post('/cdeadmin/ai/plans/run', json={**base, 'continueWhileLocked': 'yes'})
    assert bad.status_code == 400 and 'must be boolean' in bad.get_json()['errormsg']
    run = api.client.post('/cdeadmin/ai/plans/run', json={**base, 'continueWhileLocked': True}).get_json()['data']
    assert run['continueWhileLocked'] is True
    started = api.store.by_ref('plan.run', run['runId'])[0]['payload']
    assert started['continueWhileLocked'] is True


def test_the_production_wiring_makes_the_small_authorities_real_and_leaves_the_connector_ones_closed(api):
    guard = AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), authorities=api.routes.authorization_for(api.app).authorities)
    decision = guard.evaluate(operation(), context())
    names = [c['name'] for c in decision['completedChecks']]
    assert decision['allowed'] is False and decision['deniedAt'] == 'connector'
    assert 'No connectorHealth authority' in decision['reason']
    assert names[:3] == ['emergency_state', 'agent_profile', 'model_profile']
    assert all(c['allowed'] for c in decision['completedChecks'][:-1])      # emergency and model health really passed
    api.client.post('/cdeadmin/ai/emergency', json={'action': 'disable_all', 'reason': 'Stop'})
    stopped = guard.evaluate(operation(), context())
    assert stopped['deniedAt'] == 'emergency_state' and stopped['reason'] == 'The AI module is disabled.'
