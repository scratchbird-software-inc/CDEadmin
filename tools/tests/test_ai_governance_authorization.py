##########################################################################
# CDEadmin AI governance: the command catalog and the authorization decision, on the host.
##########################################################################

from __future__ import annotations

import copy
import sys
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
    AUTHORIZATION_CHECKS, AIAuthorization, AIAuthorizationError, Authorities, Catalog,
    DecisionLedger, default_catalog,
)
from pgadmin.cdeadmin.ai_governance.catalog import PERMISSIONS, exposure_of  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError, no_raw_secrets  # noqa: E402
from test_cdeadmin_ai_interface_assets import fixtures  # noqa: E402

COMMANDS = [
    {'id': 'ai.query.execute_read', 'risk': 'R1', 'task': True},
    {'id': 'ai.query.execute_mutation', 'risk': 'R4', 'task': True},
    {'id': 'ai.session.new', 'risk': 'R0', 'task': False},
    {'id': 'ai.plan.create', 'risk': 'R2', 'task': True},
]
ENFORCED = {'ai.query.execute_read': 'route.read', 'ai.query.execute_mutation': 'route.mutate',
            'ai.plan.create': 'route.plan'}


class Clock:
    def __init__(self):
        self.now = 1_800_000_000.0

    def __call__(self):
        return self.now


def allow_all(*names):
    return {name: (lambda operation, context, **detail: {'allowed': True, 'reason': '', 'evidenceRef': None})
            for name in names}


ALL_AUTHORITIES = ('emergencyState', 'modelHealth', 'connectorHealth', 'delegation', 'connectorPolicy',
                   'environmentPolicy', 'databasePrecheck', 'dataEgress', 'budget', 'planValidation',
                   'approvalValidation', 'backendAuthorization')


def profiles(**override):
    base = copy.deepcopy(fixtures())
    value = {
        'agentProfile': base['AIAgentProfile'], 'modelProfile': base['AIModelProfile'],
        'connectorProfile': {**base['AIConnectorProfile'], 'state': 'ready'},
        'toolPolicy': {**base['AIToolPolicy'], 'moduleIds': [],
                       'commandIds': ['ai.query.execute_read', 'ai.query.execute_mutation', 'ai.plan.create'],
                       'allowBackgroundTasks': True},
        'dataPolicy': base['AIDataPolicy'], 'budgetPolicy': base['AIBudgetPolicy'],
        'approvalPolicy': base['AIApprovalPolicy'],
    }
    value.update(override)
    return value


def operation(**override):
    base = {'operationId': 'op-1', 'commandId': 'ai.query.execute_read', 'operationKind': 'query_read',
            'resourceRefs': ['resource:orders'], 'accessSurfaceRefs': [], 'environment': 'dev',
            'modelVisibleContent': None, 'estimatedBudget': {}, 'normalizedArguments': {'sql': 'select 1'},
            'riskClass': 'R1', 'plan': None, 'approvalEvidence': None, 'phase': 'plan'}
    base.update(override)
    return base


def context(permissions=('ai.use', 'ai.delegate_read', 'ai.delegate_draft', 'ai.delegate_write'), **override):
    return {**profiles(**override), 'user': {'id': 7, 'permissions': list(permissions)}}


def authority(authorities=None, **kwargs):
    clock = kwargs.pop('clock', Clock())
    return AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), clock=clock,
                           authorities=Authorities({**allow_all(*ALL_AUTHORITIES), **(authorities or {})}),
                           new_id=iter('decision-%d' % n for n in range(1, 99)).__next__, **kwargs)


# -- the catalog ----------------------------------------------------------------------------------
def test_the_specification_catalog_loads_and_only_commands_a_host_route_enforces_are_eligible():
    catalog = default_catalog()
    assert len(catalog.ids()) == 52      # the specification's commands, the two result, two column-rule and two Discovery commands
    assert catalog.eligible_ids() == ['ai.discovery.describe', 'ai.discovery.search', 'ai.query.compile', 'ai.query.execute_mutation', 'ai.query.execute_read',
                                      'ai.query.explain', 'ai.result.slice',
                                      'ai.result.statistics']      # what a host route enforces
    command, why = catalog.resolve('ai.query.execute_read')
    assert command['route'].startswith('plans/run') and command['risk'] == 'R1'
    command, why = catalog.resolve('ai.session.ask')
    assert command is None and 'No host route enforces' in why
    assert catalog.resolve('not.a.command')[1] == 'Command is not in the AI command catalog.'


def test_every_catalog_command_has_a_permission_and_the_exposure_follows_risk_and_task():
    catalog = default_catalog()
    assert set(catalog.ids()) == set(PERMISSIONS)
    assert exposure_of('R0', False) == 'hidden'
    assert [exposure_of(r, True) for r in ('R0', 'R1', 'R2', 'R3', 'R4', 'R6', 'R7')] == [
        'read_only', 'read_only', 'draft_only', 'draft_only', 'executable', 'executable', 'hidden']


def test_a_catalog_refuses_a_listing_with_no_permission_or_an_enforced_stray():
    with pytest.raises(GovernanceError, match='no required permission'):
        Catalog([{'id': 'x.y', 'risk': 'R0', 'task': True}])
    with pytest.raises(GovernanceError, match='not in the catalog'):
        Catalog(COMMANDS, {'ai.nothing': 'route'})
    with pytest.raises(GovernanceError, match='invalid risk'):
        Catalog([{'id': 'ai.session.new', 'risk': 'R9', 'task': False}])


# -- the decision ---------------------------------------------------------------------------------
def test_an_allowed_plan_phase_decision_passes_all_seventeen_checks_in_order_and_is_logged():
    guard = authority()
    decision = guard.evaluate(operation(), context())
    assert decision['allowed'] is True and decision['riskClass'] == 'R1'
    assert [c['name'] for c in decision['completedChecks']] == list(AUTHORIZATION_CHECKS)
    assert decision['completedChecks'][-1]['reason'] == 'Deferred until final execution.'
    assert guard.log.records()[0]['decision']['decisionId'] == decision['decisionId']
    assert guard.log.records()[0]['user'] == '7'


def test_a_denial_stops_at_the_first_failed_check_and_is_logged_too():
    guard = authority({'emergencyState': lambda o, c, **d: {'allowed': False, 'reason': 'Writes are off.',
                                                            'evidenceRef': None}})
    decision = guard.evaluate(operation(), context())
    assert decision['allowed'] is False and decision['deniedAt'] == 'emergency_state'
    assert decision['reason'] == 'Writes are off.' and len(decision['completedChecks']) == 1
    assert len(guard.log.records()) == 1


def test_the_authorities_fail_closed_until_the_host_supplies_them():
    guard = AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), new_id=lambda: 'd1')
    decision = guard.evaluate(operation(), context())
    assert decision['allowed'] is False and decision['deniedAt'] == 'emergency_state'
    assert 'No emergencyState authority' in decision['reason']
    with pytest.raises(GovernanceError, match='Unknown AI authority'):
        Authorities({'nothing': lambda *a, **k: {}})


def test_an_authority_must_answer_explicitly_in_the_agreed_shape():
    guard = authority({'budget': lambda o, c, **d: {'allowed': 'yes', 'reason': '', 'evidenceRef': None}})
    with pytest.raises(GovernanceError, match='decide explicitly'):
        guard.evaluate(operation(), context())
    guard = authority({'budget': lambda o, c, **d: {'allowed': True, 'extra': 1}})
    with pytest.raises(GovernanceError, match='unsupported field extra'):
        guard.evaluate(operation(), context())


@pytest.mark.parametrize('change, denied_at, text', [
    ({'agentProfile': {'enabled': False}}, 'agent_profile', 'Agent profile is disabled.'),
    ({'modelProfile': {'enabled': False}}, 'model_profile', 'Model profile is disabled.'),
    ({'connectorProfile': {'enabled': False}}, 'connector', 'unusable'),
    ({'connectorProfile': {'state': 'error'}}, 'connector', 'unusable'),
])
def test_a_disabled_profile_or_unusable_connector_denies(change, denied_at, text):
    ctx = context()
    for key, patch in change.items():
        ctx[key] = {**ctx[key], **patch}
    decision = authority().evaluate(operation(), ctx)
    assert decision['allowed'] is False and decision['deniedAt'] == denied_at and text in decision['reason']


def test_the_user_needs_ai_use_then_the_delegation_permission_of_the_risk_class():
    assert authority().evaluate(operation(), context(permissions=('ai.delegate_read',)))['deniedAt'] == 'ai_use_permission'
    assert authority().evaluate(operation(), context(permissions=('ai.use',)))['deniedAt'] == 'delegation'
    mutation = operation(commandId='ai.query.execute_mutation', riskClass='R4', operationKind='query_mutation')
    assert authority().evaluate(mutation, context(permissions=('ai.use', 'ai.delegate_read')))['deniedAt'] == 'delegation'
    r5 = operation(commandId='ai.query.execute_mutation', riskClass='R5')
    assert authority().evaluate(r5, context())['deniedAt'] == 'delegation'          # no ai.approve_high_risk
    r7 = operation(riskClass='R7')
    assert authority().evaluate(r7, context(permissions=('ai.use', 'ai.delegate_read', 'ai.delegate_write'))
                                )['reason'] == 'Raw-secret operations cannot be delegated.'


def test_a_command_with_no_host_route_is_refused_whatever_the_page_says():
    guard = AIAuthorization(catalog=Catalog(COMMANDS, {}), authorities=Authorities(allow_all(*ALL_AUTHORITIES)),
                            new_id=lambda: 'd')
    decision = guard.evaluate(operation(), context())
    assert decision['deniedAt'] == 'tool_exposure' and 'No host route enforces' in decision['reason']
    unknown = authority().evaluate(operation(commandId='etl.run'), context())
    assert unknown['deniedAt'] == 'tool_exposure' and 'not in the AI command catalog' in unknown['reason']


def test_the_risk_must_match_the_catalog_and_the_user_must_hold_the_commands_permission():
    wrong = authority().evaluate(operation(riskClass='R2'), context())
    assert wrong['deniedAt'] == 'tool_exposure' and 'covers only R1' in wrong['reason']
    # ai.query.execute_read needs ai.delegate_read: holding only the draft permission is not enough.
    decision = authority().evaluate(operation(), context(permissions=('ai.use', 'ai.delegate_read')))
    assert decision['allowed'] is True
    catalog = Catalog([{'id': 'ai.session.new', 'risk': 'R0', 'task': True}], {'ai.session.new': 'r'})
    guard = AIAuthorization(catalog=catalog, authorities=Authorities(allow_all(*ALL_AUTHORITIES)), new_id=lambda: 'd')
    needs_permission = guard.evaluate(operation(commandId='ai.session.new', riskClass='R0'), context())
    assert needs_permission['deniedAt'] == 'tool_exposure' and 'ai.manage_own_sessions' in needs_permission['reason']


def test_the_tool_policy_can_deny_by_command_module_project_draft_or_background_task():
    deny = lambda **p: authority().evaluate(operation(**p.pop('op', {})), context(**p))  # noqa: E731
    base = profiles()['toolPolicy']
    assert deny(toolPolicy={**base, 'deniedCommandIds': ['ai.query.execute_read']})['deniedAt'] == 'tool_policy'
    assert deny(toolPolicy={**base, 'commandIds': []})['deniedAt'] == 'tool_policy'
    assert deny(toolPolicy={**base, 'commandIds': [], 'moduleIds': ['cdeadmin.ai_interface']})['allowed'] is True
    assert deny(toolPolicy={**base, 'allowBackgroundTasks': False})['deniedAt'] == 'tool_policy'
    assert deny(toolPolicy={**base, 'allowProjectDrafts': False}, op={'operationKind': 'project_draft'}
                )['deniedAt'] == 'tool_policy'


def test_resources_must_be_inside_the_connector_scope_and_cross_surface_needs_native_sbsql():
    assert authority().evaluate(operation(resourceRefs=['resource:other']), context())['deniedAt'] == 'resource_scope'
    two = operation(accessSurfaceRefs=['a', 'b'])
    assert authority().evaluate(two, context())['deniedAt'] == 'resource_scope'


def test_model_visible_content_is_held_to_the_data_policy():
    ok = {'classification': 'INTERNAL', 'exposureLevel': 'METADATA_SUMMARY', 'remote': True,
          'containsSamples': False, 'containsSource': False, 'sampleRows': 5, 'textCharacters': 100}
    assert authority().evaluate(operation(modelVisibleContent=ok), context())['allowed'] is True
    for change in ({'classification': 'CONFIDENTIAL'}, {'exposureLevel': 'SAFE_SAMPLE'},
                   {'containsSamples': True}, {'containsSource': True}, {'sampleRows': 21},
                   {'textCharacters': 2001}, {'sampleRows': -1}, {'sampleRows': True}):
        decision = authority().evaluate(operation(modelVisibleContent={**ok, **change}), context())
        assert decision['deniedAt'] == 'data_egress', change
    with pytest.raises(GovernanceError, match='unsupported field'):
        authority().evaluate(operation(modelVisibleContent={**ok, 'extra': 1}), context())


def test_the_estimated_budget_is_held_to_the_budget_policy_and_unknown_fields_are_refused():
    assert authority().evaluate(operation(estimatedBudget={'toolCallsPerTurn': 20}), context())['allowed'] is True
    assert authority().evaluate(operation(estimatedBudget={'toolCallsPerTurn': 21}), context())['deniedAt'] == 'budget'
    assert authority().evaluate(operation(estimatedBudget={'runMinutes': -1}), context())['deniedAt'] == 'budget'
    with pytest.raises(GovernanceError, match='unsupported field'):
        authority().evaluate(operation(estimatedBudget={'surprise': 1}), context())


def test_only_a_low_risk_read_under_an_auto_rule_is_approved_without_evidence():
    allowed = authority().evaluate(operation(), context())
    assert allowed['completedChecks'][-2]['reason'].startswith('Automatic approval')
    mutation = operation(commandId='ai.query.execute_mutation', riskClass='R4', operationKind='query_mutation')
    needs = authority().evaluate(mutation, context())
    assert needs['deniedAt'] == 'approval' and 'Approval is required by R4' in needs['reason']
    with_evidence = authority().evaluate({**mutation, 'approvalEvidence': {'approvalId': 'a1'}}, context())
    assert with_evidence['allowed'] is True
    review = {**profiles()['approvalPolicy']['riskRules'], 'R1': 'review'}
    policy = {**profiles()['approvalPolicy'], 'riskRules': review}
    assert authority().evaluate(operation(), context(approvalPolicy=policy))['deniedAt'] == 'approval'


def test_raw_secrets_and_malformed_operations_are_refused_before_any_check():
    with pytest.raises(GovernanceError, match='Raw credential field'):
        authority().evaluate(operation(normalizedArguments={'password': 'x'}), context())
    with pytest.raises(GovernanceError, match='unsupported field'):
        authority().evaluate({**operation(), 'extra': 1}, context())
    with pytest.raises(GovernanceError, match='operation kind is invalid'):
        authority().evaluate(operation(operationKind='launch'), context())
    with pytest.raises(GovernanceError, match='phase is invalid'):
        authority().evaluate(operation(phase='later'), context())
    with pytest.raises(GovernanceError, match='risk class is invalid'):
        authority().evaluate(operation(riskClass='R9'), context())
    with pytest.raises(GovernanceError, match='contains duplicates'):
        authority().evaluate(operation(resourceRefs=['a', 'a']), context())


def test_a_profile_that_breaks_its_contract_is_refused_by_the_same_validators_used_on_save():
    broken = {**profiles()['agentProfile'], 'autonomyMode': 'ANYTHING'}
    with pytest.raises(GovernanceError, match='agentProfile is invalid'):
        authority().evaluate(operation(), context(agentProfile=broken))
    with pytest.raises(GovernanceError, match='must be an object'):
        authority().evaluate(operation(), {**context(), 'toolPolicy': None})


def test_secret_keys_are_refused_but_references_and_token_counts_are_not():
    no_raw_secrets({'credentialRef': 'keyring:x', 'inputTokens': 5, 'nested': [{'ok': 1}]})
    with pytest.raises(GovernanceError):
        no_raw_secrets({'a': [{'apiToken': 'x'}]})
    with pytest.raises(GovernanceError):
        no_raw_secrets({'tokens': 'many'})


# -- the execution decision ------------------------------------------------------------------------
def execute_phase():
    return operation(phase='execute')


def test_an_execute_phase_decision_is_held_for_one_use_by_the_same_user_command_and_arguments():
    guard = authority()
    decision = guard.evaluate(execute_phase(), context())
    assert decision['allowed'] is True and len(decision['completedChecks']) == len(AUTHORIZATION_CHECKS)
    assert decision['completedChecks'][-1]['name'] == 'backend_authorization'
    args = {'sql': 'select 1'}
    assert guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_read', args) is True
    with pytest.raises(AIAuthorizationError, match='used already'):
        guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_read', args)


@pytest.mark.parametrize('user, command, arguments, text', [
    (8, 'ai.query.execute_read', {'sql': 'select 1'}, 'another user'),
    (7, 'ai.query.execute_mutation', {'sql': 'select 1'}, 'another command'),
    (7, 'ai.query.execute_read', {'sql': 'drop table x'}, 'other arguments'),
])
def test_a_decision_cannot_be_used_by_another_user_for_another_command_or_other_arguments(user, command, arguments, text):
    guard = authority()
    decision = guard.evaluate(execute_phase(), context())
    with pytest.raises(AIAuthorizationError, match=text):
        guard.assert_execution_decision(decision['decisionId'], user, command, arguments)
    with pytest.raises(AIAuthorizationError):          # and a failed attempt still spends it
        guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_read', {'sql': 'select 1'})


def test_argument_key_order_does_not_matter_but_a_decision_expires():
    clock = Clock()
    guard = authority(clock=clock, ttl_seconds=30)
    decision = guard.evaluate(operation(phase='execute', normalizedArguments={'b': 1, 'a': {'y': 2, 'x': 1}}), context())
    assert guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_read',
                                           {'a': {'x': 1, 'y': 2}, 'b': 1}) is True
    again = guard.evaluate(execute_phase(), context())
    clock.now += 31
    with pytest.raises(AIAuthorizationError, match='expired'):
        guard.assert_execution_decision(again['decisionId'], 7, 'ai.query.execute_read', {'sql': 'select 1'})


def test_a_plan_phase_decision_cannot_be_used_to_execute_and_the_ttl_is_bounded():
    guard = authority()
    decision = guard.evaluate(operation(), context())
    with pytest.raises(AIAuthorizationError):
        guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_read', {'sql': 'select 1'})
    for bad in (0, 301, True, '30'):
        with pytest.raises(GovernanceError, match='TTL'):
            AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), ttl_seconds=bad)


def test_the_backend_authorization_runs_only_in_the_execute_phase():
    seen = []
    def backend(o, c, **d):
        seen.append(o['phase'])
        return {'allowed': False, 'reason': 'Principal lacks rights.', 'evidenceRef': None}
    guard = authority({'backendAuthorization': backend})
    assert guard.evaluate(operation(), context())['allowed'] is True and seen == []
    denied = guard.evaluate(execute_phase(), context())
    assert denied['deniedAt'] == 'backend_authorization' and seen == ['execute']
    assert guard.ledger._held == {}                  # a denied decision is never held for use


def test_ledger_is_safe_under_concurrent_use():
    import threading
    ledger = DecisionLedger()
    for n in range(200):
        ledger.hold('d%d' % n, 1, 'c', {}, len(AUTHORIZATION_CHECKS), 60)
    results = []
    def take(n):
        try:
            results.append(ledger.take('d%d' % (n % 200), 1, 'c', {}))
        except AIAuthorizationError:
            results.append(False)
    threads = [threading.Thread(target=take, args=(n,)) for n in range(400)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count(True) == 200 and results.count(False) == 200      # each decision used exactly once


# -- the route and the profile source ---------------------------------------------------------------------------------------
IDENTITY = {'agentProfile': 'cdeadmin.ai_interface.agent_profile.v1', 'modelProfile': 'cdeadmin.ai_interface.model_profile.v1',
            'connectorProfile': 'cdeadmin.ai_interface.connector_profile.v1',
            'toolPolicy': 'cdeadmin.ai_interface.tool_policy.v1', 'dataPolicy': 'cdeadmin.ai_interface.data_policy.v1',
            'budgetPolicy': 'cdeadmin.ai_interface.budget_policy.v1',
            'approvalPolicy': 'cdeadmin.ai_interface.approval_policy.v1'}


class FakeAssets:
    """Just enough of the project asset service: a project's AI profiles as stored assets."""

    def __init__(self, stored):
        self.stored, self.reads = stored, []

    def project_state(self, user_id, role_ids, project_key):
        if project_key != 'proj':
            raise KeyError(project_key)
        return {'assets': [{'asset_id': key, 'asset_type': asset_type} for key, (asset_type, _c) in self.stored.items()]
                + [{'asset_id': 'note', 'asset_type': 'text.note'}]}

    def get_asset(self, user_id, role_ids, project_key, asset_key):
        self.reads.append(asset_key)
        return {'content': self.stored[asset_key][1]}


def stored_profiles(**override):
    value = profiles(**override)
    return {kind.lower(): (IDENTITY[kind], value[kind]) for kind in IDENTITY}


@pytest.fixture()
def api(monkeypatch):
    import types as t
    import flask_security
    from flask import Flask
    who = t.SimpleNamespace(id=7, username='dalton', roles=[t.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = t.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.ai_governance import routes
    from pgadmin.cdeadmin.workspace import assets
    service = FakeAssets(stored_profiles())
    monkeypatch.setattr(assets, 'service_for_app', lambda app: service)
    monkeypatch.setattr(routes, '_permissions', lambda app, user: ['ai.use', 'ai.delegate_read'])
    monkeypatch.setattr(routes, 'connectors_for', lambda app: types.SimpleNamespace(      # the connector service's live state
        ensure=lambda profile: None, get=lambda connector_id: {'state': 'ready'}))
    app = Flask('ai')
    app.extensions[routes.EXTENSION_KEY] = authority()
    routes.init_app(app)
    return t.SimpleNamespace(client=app.test_client(), service=service, app=app, routes=routes)


def post(api, **body):
    payload = {'projectKey': 'proj', 'agentProfileId': 'agent-main', 'connectorId': 'connector-main',
               'operation': operation()}
    payload.update(body)
    return api.client.post('/cdeadmin/ai/authorize', json=payload)


def test_the_route_loads_the_profiles_itself_and_uses_the_hosts_view_of_the_users_permissions(api):
    answer = post(api)
    assert answer.status_code == 200 and answer.get_json()['data']['allowed'] is True
    assert sorted(api.service.reads) == sorted(['agentprofile', 'modelprofile', 'connectorprofile', 'toolpolicy',
                                                'datapolicy', 'budgetpolicy', 'approvalpolicy'])   # each read once
    api.routes._permissions = lambda app, user: ['ai.use']                      # now lacking delegation
    denied = post(api).get_json()['data']
    assert denied['allowed'] is False and denied['deniedAt'] == 'delegation'


def test_a_profile_supplied_by_the_page_is_ignored_and_a_foreign_connector_is_refused(api):
    forged = post(api, agentProfile={'enabled': True}, toolPolicy={'commandIds': ['*']})
    assert forged.status_code == 200 and forged.get_json()['data']['allowed'] is True    # judged on stored profiles only
    other = post(api, connectorId='connector-other')
    assert other.status_code == 400 and 'does not use that connector' in other.get_json()['errormsg']


def test_a_missing_profile_is_a_404_and_a_bad_body_a_400(api):
    assert post(api, agentProfileId='nobody').status_code == 404
    assert api.client.post('/cdeadmin/ai/authorize', data='nope', content_type='text/plain').status_code == 400
    assert post(api, operation={'commandId': 'x'}).status_code == 400
    assert post(api, operation=None).status_code == 400


def test_the_routes_default_authorities_fail_closed(api):
    from pgadmin.cdeadmin.ai_governance.routes import EXTENSION_KEY
    api.app.extensions[EXTENSION_KEY] = AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED))
    decision = post(api).get_json()['data']
    assert decision['allowed'] is False and decision['deniedAt'] == 'emergency_state'


def test_the_default_authorization_of_the_process_is_one_shared_object(api):
    from pgadmin.cdeadmin.ai_governance.routes import EXTENSION_KEY, authorization_for
    api.app.extensions.pop(EXTENSION_KEY)
    first = authorization_for(api.app)
    assert authorization_for(api.app) is first
    assert first.catalog.eligible_ids() == ['ai.discovery.describe', 'ai.discovery.search', 'ai.query.compile', 'ai.query.execute_mutation', 'ai.query.execute_read',
                                            'ai.query.explain', 'ai.result.slice', 'ai.result.statistics']


# -- the permissions the host asks of the signed-in user ---------------------------------------------------------------------------
def test_the_ai_permissions_are_asked_of_the_user_by_role_not_read_from_a_list_the_shell_never_gives():
    from pgadmin.cdeadmin.ai_governance import routes

    class User:
        def __init__(self, held):
            self.held = set(held)

        def has_permission(self, name):
            return name in self.held
    catalog = routes._catalog_permissions()
    assert 'ai.use' in catalog and 'ai.admin' in catalog and 'ai.use_sensitive_data' in catalog and len(catalog) == len(set(catalog))
    assert routes._permissions(None, User(['ai.use', 'ai.admin', 'tools_query_tool'])) == ['ai.use', 'ai.admin']   # AI names only
    assert routes._permissions(None, User(catalog)) == list(catalog)                  # an Administrator holds everything
    assert routes._permissions(None, User([])) == []
    assert routes._permissions(None, object()) == [] and routes._permissions(None, None) == []

    class Broken:
        def has_permission(self, name):
            raise RuntimeError('cannot decide')
    assert routes._permissions(None, Broken()) == []                                  # undecidable means not held


def test_every_permission_the_ai_host_asks_for_is_registered_so_a_role_can_hold_it():
    """A permission that is not in the role registry can never be granted, so every AI route that asks for it would refuse everyone.
    (The host once asked for the AI Interface's names while the registry held only the assistant's; the demo showed it.)"""
    from pgadmin.cdeadmin.ai_governance import routes
    from pgadmin.tools.user_management.PgAdminPermissions import AllPermissionTypes
    registered = set(AllPermissionTypes.list())
    missing = [name for name in routes._catalog_permissions() if name not in registered]
    assert missing == []


# -- step 4e: direct queries, results and connector sync through the routes -------------------------------------------------------
def test_the_query_routes_compile_review_execute_and_hand_back_a_result_handle(api, monkeypatch):
    from test_ai_governance_queries import Authorization as QueryAuthorization, Connectors as QueryConnectors, REQUEST
    from pgadmin.cdeadmin.ai_governance.queries import QueryService
    from pgadmin.cdeadmin.ai_governance.results import ResultHandles
    handles = ResultHandles()
    queries = QueryService(connectors=QueryConnectors(), authorization=QueryAuthorization(), handles=handles)
    monkeypatch.setattr(api.routes, 'queries_for', lambda app: queries)
    monkeypatch.setattr(api.routes, 'handles_for', lambda app: handles)
    scope = {'projectKey': 'proj', 'agentProfileId': 'agent-main'}
    request_body = {**REQUEST, 'connectorId': 'connector-main'}
    compiled = api.client.post('/cdeadmin/ai/queries/compile', json={**scope, 'request': request_body})
    assert compiled.status_code == 200 and compiled.get_json()['data']['queryClassification'] == 'read_only'
    assert api.client.get('/cdeadmin/ai/queries/q1').get_json()['data']['preparedId'] == 'q-1'
    bad = api.client.post('/cdeadmin/ai/queries/q1/execute', json={**scope, 'approvalIds': 'x'})
    assert bad.status_code == 400
    done = api.client.post('/cdeadmin/ai/queries/q1/execute', json=scope).get_json()['data']
    handle = done['resultHandle']['handleId']
    assert api.client.get('/cdeadmin/ai/results/%s' % handle).get_json()['data']['rowCount'] == 3
    cut = api.client.post('/cdeadmin/ai/results/%s/slice' % handle, json={'offset': 1, 'limit': 1}).get_json()['data']
    assert cut['values'] == [{'a': 1, 'b': 2.5}]
    stats = api.client.post('/cdeadmin/ai/results/%s/statistics' % handle, json={'fields': ['a']}).get_json()['data']
    assert stats['statistics']['a']['maximum'] == 2
    import flask_security
    flask_security.current_user.id = 8
    assert api.client.get('/cdeadmin/ai/results/%s' % handle).status_code == 400            # not the owner
    flask_security.current_user.id = 7
    assert api.client.delete('/cdeadmin/ai/results/%s' % handle).get_json()['data'] == {'revoked': True}
    assert api.client.get('/cdeadmin/ai/results/%s' % handle).status_code == 400


def test_a_query_for_a_connector_the_agent_does_not_use_is_refused_before_anything_is_prepared(api, monkeypatch):
    from test_ai_governance_queries import Authorization as QueryAuthorization, Connectors as QueryConnectors, REQUEST
    from pgadmin.cdeadmin.ai_governance.queries import QueryService
    from pgadmin.cdeadmin.ai_governance.results import ResultHandles
    connectors = QueryConnectors()
    queries = QueryService(connectors=connectors, authorization=QueryAuthorization(), handles=ResultHandles())
    monkeypatch.setattr(api.routes, 'queries_for', lambda app: queries)
    answer = api.client.post('/cdeadmin/ai/queries/compile', json={
        'projectKey': 'proj', 'agentProfileId': 'agent-main', 'request': {**REQUEST, 'connectorId': 'connector-other'}})
    assert answer.status_code == 400 and 'does not use that connector' in answer.get_json()['errormsg']
    assert connectors.prepared_with == []


def test_sync_makes_every_stored_connector_profile_known_to_the_host(api, monkeypatch):
    seen = []
    service = types.SimpleNamespace(ensure=lambda profile: seen.append(profile['connectorId']),
                                    get=lambda connector_id: {'state': 'ready'}, list=lambda: [{'profile': {}}],
                                    adapters=types.SimpleNamespace(classes=lambda: ['database_provider']))
    monkeypatch.setattr(api.routes, 'connectors_for', lambda app: service)
    answer = api.client.post('/cdeadmin/ai/connectors/sync', json={'projectKey': 'proj'})
    assert answer.status_code == 200 and answer.get_json()['data']['classes'] == ['database_provider']
    assert seen == ['connector-main']


def test_the_tool_routes_offer_what_the_host_carries_and_carry_out_a_compile_call(api, monkeypatch):
    from test_ai_governance_queries import Authorization as QueryAuthorization, Connectors as QueryConnectors
    from pgadmin.cdeadmin.ai_governance.queries import QueryService
    from pgadmin.cdeadmin.ai_governance.results import ResultHandles
    monkeypatch.setattr(api.routes, '_permissions', lambda app, user: ['ai.use', 'ai.delegate_read'])
    queries = QueryService(connectors=QueryConnectors(), authorization=QueryAuthorization(), handles=ResultHandles())
    monkeypatch.setattr(api.routes, 'queries_for', lambda app: queries)
    from pgadmin.cdeadmin.ai_governance.catalog import default_catalog
    from pgadmin.cdeadmin.ai_governance.tools import ToolCatalog
    emergency = types.SimpleNamespace(snapshot=lambda: {'moduleEnabled': True, 'writesEnabled': True, 'disabledCommandIds': []})
    monkeypatch.setattr(api.routes, 'tool_catalog_for',
                        lambda app: ToolCatalog(catalog=default_catalog(), queries=queries, emergency=emergency))
    scope = {'projectKey': 'proj', 'agentProfileId': 'agent-main'}
    first = api.client.post('/cdeadmin/ai/tools', json=scope).get_json()['data']['tools']
    assert [t['commandId'] for t in first] == ['ai.query.execute_read']                        # what the stored policy names
    api.service.stored['toolpolicy'][1].update(moduleIds=['cdeadmin.ai_interface'])
    tools = api.client.post('/cdeadmin/ai/tools', json=scope).get_json()['data']['tools']
    assert [t['commandId'] for t in tools] == ['ai.discovery.describe', 'ai.discovery.search', 'ai.query.compile', 'ai.query.execute_read',
                                                   'ai.query.explain',
                                                    'ai.result.slice', 'ai.result.statistics']
    assert 'ai.query.execute_mutation' not in [t['commandId'] for t in tools]               # no write delegation
    request = {'connectorId': 'connector-main', 'dialectId': 'sqlite-sql', 'source': 'select 1', 'environment': 'dev',
               'queryId': 'tq1', 'requestedResourceRefs': ['resource:orders']}
    called = api.client.post('/cdeadmin/ai/tools/invoke', json={**scope, 'commandId': 'ai.query.compile', 'arguments': request})
    assert called.status_code == 200 and called.get_json()['data']['queryId'] == 'tq1'
    refused = api.client.post('/cdeadmin/ai/tools/invoke', json={**scope, 'commandId': 'ai.query.execute_mutation',
                                                                  'arguments': {'queryId': 'tq1'}})
    assert refused.status_code == 400 and 'not available' in refused.get_json()['errormsg']
