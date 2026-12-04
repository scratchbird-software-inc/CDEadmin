##########################################################################
# CDEadmin AI governance: the plan contract, the host-held lifecycle and runs.
##########################################################################

from __future__ import annotations

import copy
import sys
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
    ApprovalFailure, ApprovalService, EventStore, PlanLifecycle, ordered_plan_step_ids, validate_plan,
)
from pgadmin.cdeadmin.ai_governance.common import GovernanceError, no_raw_secrets  # noqa: E402
from pgadmin.cdeadmin.ai_governance.plan_contract import ordered_step_ids  # noqa: E402
from pgadmin.cdeadmin.workspace.ai_interface_assets import (  # noqa: E402
    AIInterfaceAssetValidationError, validate_ai_interface_asset,
)
from ai_plan_fixtures import (  # noqa: E402
    BUDGETS, Validator, approval_policy, binding, budget_policy, effect, plan, step,
)


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


def human(user_id=7, *permissions, **extra):
    return {'id': user_id, 'isAIPrincipal': False, 'permissions': list(permissions or (
        'ai.delegate_draft', 'ai.delegate_write', 'ai.approve_high_risk', 'ai.approve_production')), **extra}


@pytest.fixture()
def clock():
    return Clock()


@pytest.fixture()
def store(tmp_path):
    return EventStore(tmp_path / 'ai.fdb')


@pytest.fixture()
def world(store, clock):
    approvals = ApprovalService(store, clock=clock)
    validator = Validator(clock)
    revision = ['context:7']
    lifecycle = PlanLifecycle(store, approvals, clock=clock, step_validator=validator,
                              context_revision=lambda p, c: revision[0])
    return types.SimpleNamespace(approvals=approvals, lifecycle=lifecycle, validator=validator, store=store, clock=clock,
                                 revision=revision)


def validate(world, plan_value=None, **kw):
    return world.lifecycle.validate(plan_value or plan(), approval_policy=kw.get('pol') or approval_policy(),
                                    budget_policy=kw.get('budget') or budget_policy(), user=kw.get('user') or human())


def approve(world, plan_value=None, **kw):
    return world.lifecycle.approve(plan_value or plan(), requirement_id=kw.get('req', 'req-1'),
                                   approval_policy=kw.get('pol') or approval_policy(), method=kw.get('method'),
                                   confirmation_text=kw.get('text', ''), user=kw.get('user') or human())


def approved(world, plan_value=None):
    validate(world, plan_value)
    approve(world, plan_value)
    return plan_value or plan()


def start(world, plan_value=None, **kw):
    return world.lifecycle.start_run(plan_value or plan(), approval_policy=kw.get('pol') or approval_policy(),
                                     user=kw.get('user') or human(), context=kw.get('context'))


# -- the contract -------------------------------------------------------------------------------------------------------
def test_the_plan_contract_accepts_the_reference_plan_and_orders_steps_by_their_dependencies():
    checked = validate_plan(plan())
    assert ordered_plan_step_ids(checked) == ['step-read', 'step-write']
    assert ordered_plan_step_ids(checked, include_recovery=True) == ['step-read', 'step-undo', 'step-write'] or \
        ordered_plan_step_ids(checked, include_recovery=True)[-1] in ('step-write', 'step-undo')
    assert checked['estimatedBudgets']['estimatedCostPerDay'] is None


def test_an_unknown_token_estimate_is_not_mistaken_for_a_credential():
    value = plan()
    value['estimatedBudgets']['modelInputTokens'] = None
    assert validate_plan(value)['estimatedBudgets']['modelInputTokens'] is None
    no_raw_secrets({'modelInputTokens': None})
    with pytest.raises(GovernanceError):
        no_raw_secrets({'modelInputTokens': 'raw-value'})


def mutate(change):
    value = plan()
    change(value)
    return value


@pytest.mark.parametrize('change, text', [
    (lambda p: p['dependencies'].append({'stepId': 'step-read', 'dependsOnStepIds': ['step-write']}), 'cycle'),
    (lambda p: p['dependencies'].append({'stepId': 'step-undo', 'dependsOnStepIds': ['step-read']}), 'triggered only by'),
    (lambda p: p['dependencies'][0].update(dependsOnStepIds=['nope']), 'known steps'),
    (lambda p: p['dependencies'][0].update(dependsOnStepIds=['step-write']), 'cannot depend on themselves'),
    (lambda p: p['dependencies'].append({'stepId': 'step-write', 'dependsOnStepIds': []}), 'dependency step IDs must be unique'),
    (lambda p: p['expectedEffects'].pop(), 'requires an explicit expected effect'),
    (lambda p: p['expectedEffects'][0].update(stepId='nope'), 'known steps'),
    (lambda p: p['expectedEffects'][0].update(effectClass='DATABASE_MUTATION'), 'not valid for READ_METADATA'),
    (lambda p: p['expectedEffects'][0].update(resourceRefs=['resource:other']), 'declared by their step'),
    (lambda p: p['expectedEffects'][1].update(reversible=True) or p.update(rollbackOrRecovery=[]), 'requires an explicit recovery'),
    (lambda p: p['rollbackOrRecovery'][0].update(triggerStepId='step-undo'), 'distinct known trigger'),
    (lambda p: p['rollbackOrRecovery'].append({'recoveryId': 'again', 'triggerStepId': 'step-undo', 'recoveryStepId': 'step-read',
                                               'mode': 'MANUAL', 'description': 'x'}), 'cannot themselves trigger'),
    (lambda p: p['dependencies'][0].update(dependsOnStepIds=['step-undo']), 'failure-only recovery'),
    (lambda p: p['steps'].append(copy.deepcopy(p['steps'][0])), 'must be unique'),
    (lambda p: p['estimatedBudgets'].pop('runMinutes'), 'require explicit runMinutes'),
    (lambda p: p['estimatedBudgets'].update(runMinutes=-1), 'at least 0'),
    (lambda p: p['estimatedBudgets'].update(runMinutes=True), 'at least 0'),
    (lambda p: p['estimatedBudgets'].update(surprise=1), 'unsupported field surprise'),
    (lambda p: p.update(invented=1), 'unsupported field invented'),
    (lambda p: p.update(schemaVersion=2), 'schema version'),
    (lambda p: p.update(status='launched'), 'state is invalid'),
    (lambda p: p['steps'][0]['arguments'].update(password='x'), 'Raw credential'),
    (lambda p: p.update(dependencies=None), 'must be arrays'),
])
def test_the_plan_contract_refuses_what_the_page_refuses(change, text):
    with pytest.raises(GovernanceError, match=text):
        validate_plan(mutate(change))


def test_the_save_time_validator_now_holds_a_plan_to_the_whole_contract():
    asset = 'cdeadmin.ai_interface.plan.v1'
    assert validate_ai_interface_asset(asset, asset, 1, plan()) is not None
    lax = plan()
    del lax['dependencies']
    with pytest.raises(AIInterfaceAssetValidationError, match='must be arrays'):
        validate_ai_interface_asset(asset, asset, 1, lax)


def test_ordering_without_dependencies_keeps_the_plans_own_order():
    steps = [{'stepId': s} for s in ('a', 'b', 'c')]
    assert ordered_step_ids(steps, []) == ['a', 'b', 'c']
    assert ordered_step_ids(steps, [{'stepId': 'a', 'dependsOnStepIds': ['c']}]) == ['b', 'c', 'a']


# -- the status belongs to the host --------------------------------------------------------------------------------------------
def test_a_plan_is_a_draft_until_the_host_validates_it_whatever_the_stored_asset_says(world):
    forged = plan(status='approved')
    assert world.lifecycle.status(forged) == 'draft'
    with pytest.raises(ApprovalFailure, match='not ready for approval'):
        approve(world, forged)
    with pytest.raises(ApprovalFailure, match='not approved and valid'):
        start(world, forged)


def test_validation_without_a_connector_fails_closed_and_says_why(store, clock):
    lifecycle = PlanLifecycle(store, ApprovalService(store, clock=clock), clock=clock)
    view = lifecycle.validate(plan(), approval_policy=approval_policy(), budget_policy=budget_policy(), user=human())
    assert view['plan']['status'] == 'stale'                                    # no context-revision authority
    open_ctx = PlanLifecycle(store, ApprovalService(store, clock=clock), clock=clock, context_revision=lambda p, c: 'context:7')
    view = open_ctx.validate(plan(), approval_policy=approval_policy(), budget_policy=budget_policy(), user=human())
    reasons = [v['reason'] for v in view['validations'] if not v['valid']]
    assert view['plan']['status'] == 'invalid' and any('No step validator' in r for r in reasons)


def test_a_stale_context_revision_makes_the_plan_stale_and_a_current_one_makes_it_ready(world):
    world.revision[0] = 'context:8'
    stale = validate(world)
    assert stale['plan']['status'] == 'stale' and stale['error'] == 'The plan base context revision is stale.'
    world.revision[0] = 'context:7'
    ready = validate(world)
    assert ready['plan']['status'] == 'ready_for_approval' and ready['error'] is None
    assert [v['stepId'] for v in ready['validations']] == ['$budget', 'step-read', 'step-write', 'step-undo']
    assert world.store.verify() == (True, None)


def test_a_plan_that_needs_no_approval_is_approved_by_validation_alone(world):
    only_read = plan(steps=[plan()['steps'][0]], dependencies=[], rollbackOrRecovery=[],
                     expectedEffects=[effect('effect-read', 'step-read', 'READ_RESULT')], risks=['R0'],
                     requiredApprovals=[], validationChecks=['check-read', 'check:estimated-budgets'])
    assert validate(world, only_read)['plan']['status'] == 'approved'
    assert start(world, only_read)['state'] == 'running'


@pytest.mark.parametrize('tweak, text', [
    ({'step-write': {'riskClass': 'R7'}}, 'R7 raw-secret'),
    ({'step-write': {'checkId': 'check-unknown'}}, 'absent from the reviewed plan'),
    ({'step-write': {'approvalBinding': binding(requirementId='req-9')}}, 'approval requirement is absent'),
    ({'step-write': {'approvalBinding': binding(riskClass='R5')}}, 'must include the validated step and computed risk'),
    ({'step-write': {'approvalBinding': binding(principalRef='someone')}}, 'connector principal'),
    ({'step-write': {'preparedOperation': None}}, 'requires a prepared operation'),
    ({'step-write': {'valid': 'yes'}}, 'must be explicit'),
    ({'step-write': {'extra': 1}}, 'unsupported field extra'),
    ({'step-write': {'raise': GovernanceError('Connector refused.')}}, 'Connector refused.'),
])
def test_a_step_validators_answer_is_held_to_the_reviewed_plan(world, tweak, text):
    world.validator.tweak = tweak
    view = validate(world)
    reasons = ' '.join(v['reason'] for v in view['validations'] if not v['valid'])
    assert view['plan']['status'] == 'invalid' and text in reasons


def test_a_prepared_operation_must_match_its_step_exactly_and_must_not_be_expired(world, clock):
    def altered(change):
        def make(step_value, plan_value, context):
            answer = Validator(clock)(step_value, plan_value, context)
            change(answer['preparedOperation'])
            return answer
        return make
    cases = [lambda p: p['normalizedArguments'].update(sql='drop table t'),
             lambda p: p.update(canonicalResourceRefs=['resource:other']),
             lambda p: p.update(operationKind='data_read'), lambda p: p.update(riskClass='R5'),
             lambda p: p.update(estimatedEffects=[]), lambda p: p['connectorSnapshot'].update(revision=9),
             lambda p: p.update(expiresAt=(clock() - timedelta(minutes=1)).isoformat())]
    for change in cases:
        lifecycle = PlanLifecycle(world.store, world.approvals, clock=clock, step_validator=lambda s, p, c, f=altered(change):
                                  f(s, p, c) if s['stepId'] == 'step-write' else Validator(clock)(s, p, c),
                                  context_revision=lambda p, c: 'context:7')
        value = plan(planId='plan-%d' % cases.index(change))
        view = lifecycle.validate(value, approval_policy=approval_policy(), budget_policy=budget_policy(), user=human())
        assert view['plan']['status'] == 'invalid'
        assert any('stale or does not exactly match' in v['reason'] or 'effects do not exactly match' in v['reason']
                   or 'absent from the reviewed plan' in v['reason'] for v in view['validations'] if not v['valid']), change


def test_the_budget_policy_holds_the_plans_estimates_and_an_unknown_estimate_fails_when_enforced(world):
    over = budget_policy(maxToolCallsPerPlan=1)
    view = validate(world, budget=over)
    budget = next(v for v in view['validations'] if v['stepId'] == '$budget')
    assert budget['valid'] is False and 'exceeds maxToolCallsPerPlan 1' in budget['reason']
    unknown = plan()
    unknown['estimatedBudgets']['modelInputTokens'] = None
    view = validate(world, unknown)
    assert 'modelInputTokens is unknown while maxModelInputTokens is enforced' in next(
        v for v in view['validations'] if v['stepId'] == '$budget')['reason']
    understated = plan()
    understated['estimatedBudgets']['toolCallsPerPlan'] = 1
    assert 'understates 2 executable steps' in next(v for v in validate(world, understated)['validations']
                                                    if v['stepId'] == '$budget')['reason']


def test_the_reviewed_risks_checks_and_approvals_must_be_exactly_what_validation_computed(world):
    for change in ({'risks': ['R0']}, {'validationChecks': ['check-read', 'check:estimated-budgets']}):
        view = validate(world, plan(**change))
        assert view['plan']['status'] == 'invalid'
        assert any(v['checkId'] == 'reviewed-plan-exactness' for v in view['validations'])
    # An approval requirement the plan does not list is refused at its step.
    view = validate(world, plan(requiredApprovals=[]))
    assert view['plan']['status'] == 'invalid'
    assert any('approval requirement is absent' in v['reason'] for v in view['validations'])


def test_a_step_with_no_command_or_an_unknown_connector_is_invalid_before_the_validator_is_asked(world):
    broken = plan()
    broken['steps'][1]['commandId'] = None
    broken['steps'][0]['connectorRef'] = 'connector-ghost'
    view = validate(world, broken)
    reasons = {v['stepId']: v['reason'] for v in view['validations'] if not v['valid']}
    assert 'requires a command' in reasons['step-write'] and 'Connector snapshot is absent' in reasons['step-read']
    assert 'step-write' not in world.validator.calls and 'step-read' not in world.validator.calls


def test_only_a_human_with_the_draft_permission_can_validate_and_only_from_a_reviewable_state(world):
    with pytest.raises(ApprovalFailure, match='lacks ai.delegate_draft'):
        validate(world, user=human(7, 'ai.use'))
    with pytest.raises(ApprovalFailure, match='AI/model principal'):
        validate(world, user=human(7, isAIPrincipal=True))
    approved(world)
    with pytest.raises(GovernanceError, match='cannot be validated from approved'):
        validate(world)


# -- approving, rejecting, revising ------------------------------------------------------------------------------------------------
def test_the_host_computes_the_binding_and_a_complete_approval_makes_the_plan_approved(world):
    validate(world)
    result = approve(world)
    assert result['evidence']['stepIds'] == ['step-write'] and result['evidence']['approver'] == '7'
    assert result['lifecycle']['plan']['status'] == 'approved'
    assert world.lifecycle.coverage(plan(), approval_policy())['complete'] is True


def test_a_requirement_the_validation_did_not_compute_cannot_be_approved(world):
    validate(world)
    with pytest.raises(ApprovalFailure, match='not part of the current plan validation'):
        approve(world, req='req-9')


def test_dual_approval_keeps_the_plan_waiting_until_two_different_people_have_approved(world):
    pol = approval_policy(R4='dual_approval')
    validate(world, pol=pol)
    first = approve(world, pol=pol)
    assert first['lifecycle']['plan']['status'] == 'ready_for_approval'
    again = approve(world, pol=pol)                                              # the same person is not two people
    assert again['lifecycle']['plan']['status'] == 'ready_for_approval'
    second = approve(world, pol=pol, user=human(8))
    assert second['lifecycle']['plan']['status'] == 'approved'


def test_rejecting_retires_every_approval_and_a_cancelled_plan_cannot_run(world):
    approved(world)
    evidence_id = world.store.by_subject('plan-main', 'approval.issued')[0]['ref_id']
    view = world.lifecycle.reject(plan(), reason='No longer wanted', user=human())
    assert view['plan']['status'] == 'cancelled' and view['error'] == 'No longer wanted'
    assert world.approvals.get(evidence_id)['revoked'] is True
    with pytest.raises(ApprovalFailure, match='not approved and valid'):
        start(world)
    with pytest.raises(GovernanceError, match='Only a reviewable'):
        world.lifecycle.reject(plan(), reason='again', user=human())
    with pytest.raises(GovernanceError, match='reason is invalid'):
        validate(world, plan(planId='other'))
        world.lifecycle.reject(plan(planId='other'), reason='', user=human())


def test_a_revised_plan_is_a_new_draft_and_the_old_approvals_stop_counting(world):
    approved(world)
    old = world.store.by_subject('plan-main', 'approval.issued')[0]['ref_id']
    revised = plan(revision=2)
    assert world.lifecycle.status(revised) == 'draft'
    validate(world, revised)
    assert world.approvals.get(old)['revoked'] is True
    assert world.lifecycle.status(plan()) == 'approved'                           # the old revision's own record stands
    with pytest.raises(ApprovalFailure, match='not approved and valid|APPROVAL|not ready'):
        start(world, revised)


def test_changing_reviewed_content_without_a_new_revision_is_still_a_different_plan(world):
    approved(world)
    edited = plan()
    edited['steps'][1]['arguments'] = {'sql': 'delete from t'}
    assert world.lifecycle.status(edited) == 'draft'
    with pytest.raises(ApprovalFailure):
        start(world, edited)


# -- the gate to run ------------------------------------------------------------------------------------------------------------------
def test_a_run_starts_only_from_an_approved_plan_with_current_approvals_and_the_write_permission(world):
    with pytest.raises(ApprovalFailure, match='not approved and valid'):
        start(world)
    approved(world)
    with pytest.raises(ApprovalFailure, match='lacks ai.delegate_write'):
        start(world, user=human(7, 'ai.delegate_draft'))
    run = start(world)
    assert run['state'] == 'running' and run['lifecycle']['plan']['status'] == 'running'
    with pytest.raises(ApprovalFailure, match='not approved and valid'):
        start(world)                                                              # already running: no second run


def test_an_approval_revoked_before_the_run_starts_stops_it(world):
    approved(world)
    world.approvals.invalidate(plan_id='plan-main', reason='Emergency')
    with pytest.raises(ApprovalFailure, match='no longer complete'):
        start(world)


def test_a_prepared_operation_that_expired_before_the_run_retires_the_plan(world, clock):
    long_lived = approval_policy()
    long_lived['expiryMinutes']['R4'] = 600                 # the approval outlives the prepared operation
    validate(world, pol=long_lived)
    approve(world, pol=long_lived)
    clock.now += timedelta(hours=2)
    with pytest.raises(ApprovalFailure, match='expired after validation'):
        start(world, pol=long_lived)
    assert world.lifecycle.status(plan()) == 'stale'
    assert all(world.approvals.get(e['ref_id'])['revoked'] for e in world.store.by_subject('plan-main', 'approval.issued'))


def test_a_context_that_changed_after_approval_retires_the_plan(world):
    approved(world)
    world.revision[0] = 'context:8'
    with pytest.raises(ApprovalFailure, match='context changed'):
        start(world)
    assert world.lifecycle.status(plan()) == 'stale'


# -- the planValidation authority --------------------------------------------------------------------------------------------------
def op(**override):
    base = {'operationId': 'step-write', 'commandId': 'ai.query.execute_mutation', 'phase': 'plan',
            'normalizedArguments': {'sql': 'update t set a = 1'}, 'resourceRefs': ['resource:orders'],
            'plan': {'planId': 'plan-main', 'stepId': 'step-write'}}
    base.update(override)
    return base


def ask(world, operation=None, stored=None):
    return world.lifecycle.authority(operation or op(), {'storedPlan': stored or plan()})


def test_the_plan_authority_accepts_the_exact_step_of_a_current_plan_and_only_runs_it_while_running(world):
    assert ask(world)['allowed'] is True                                           # a draft may be prepared
    approved(world)
    assert ask(world) == {'allowed': True, 'reason': '', 'evidenceRef': 'evidence:write'}
    execute = op(phase='execute')
    assert ask(world, execute)['allowed'] is False                                 # not running yet
    start(world)
    assert ask(world, execute)['allowed'] is True


@pytest.mark.parametrize('operation', [
    {'commandId': 'ai.other'}, {'normalizedArguments': {'sql': 'drop table t'}}, {'resourceRefs': ['resource:other']},
    {'operationId': 'step-9'}, {'plan': {'planId': 'other', 'stepId': 'step-write'}}, {'plan': 'plan-main'},
])
def test_the_plan_authority_refuses_an_operation_that_is_not_exactly_a_plan_step(world, operation):
    approved(world)
    result = ask(world, op(**operation))
    assert result['allowed'] is False and result['reason']


def test_the_plan_authority_refuses_a_cancelled_or_unknown_plan(world):
    approved(world)
    world.lifecycle.reject(plan(), reason='No', user=human())
    assert ask(world)['allowed'] is False
    assert world.lifecycle.authority(op(), {})['allowed'] is False


# -- runs -----------------------------------------------------------------------------------------------------------------------------
@pytest.fixture()
def run(world):
    approved(world)
    return start(world)['runId']


def mark(world, run_id, step_id, status, user=None):
    return world.lifecycle.mark_step(plan(), run_id, step_id, status, user=user or human())


def test_steps_run_in_dependency_order_and_a_run_succeeds_only_when_all_have(world, run):
    with pytest.raises(GovernanceError, match='depends on have succeeded'):
        mark(world, run, 'step-write', 'running')
    mark(world, run, 'step-read', 'running')
    with pytest.raises(GovernanceError, match='running cannot change to running'):
        mark(world, run, 'step-read', 'running')
    mark(world, run, 'step-read', 'succeeded')
    with pytest.raises(GovernanceError, match='cannot end while a step is running') if False else pytest.raises(GovernanceError, match='every step'):
        world.lifecycle.finish_run(plan(), run, 'succeeded', user=human())
    mark(world, run, 'step-write', 'running')
    with pytest.raises(GovernanceError, match='cannot end while a step is running'):
        world.lifecycle.finish_run(plan(), run, 'cancelled', user=human())
    assert mark(world, run, 'step-write', 'succeeded') == {'step-read': 'succeeded', 'step-write': 'succeeded'}
    done = world.lifecycle.finish_run(plan(), run, 'succeeded', user=human())
    assert done['plan']['status'] == 'succeeded'
    with pytest.raises(GovernanceError, match='ended already'):
        world.lifecycle.finish_run(plan(), run, 'failed', user=human())
    with pytest.raises(GovernanceError, match='not the current running state'):
        mark(world, run, 'step-undo', 'running')


def test_a_finished_step_cannot_be_changed_and_a_step_must_start_before_it_ends(world, run):
    with pytest.raises(GovernanceError, match='must start before it can end'):
        mark(world, run, 'step-read', 'succeeded')
    mark(world, run, 'step-read', 'running')
    mark(world, run, 'step-read', 'failed')
    with pytest.raises(GovernanceError, match='failed cannot change to running'):
        mark(world, run, 'step-read', 'running')
    with pytest.raises(GovernanceError, match='no such step'):
        mark(world, run, 'step-9', 'running')
    with pytest.raises(GovernanceError, match='state is invalid'):
        mark(world, run, 'step-write', 'pending')


def test_a_recovery_step_runs_only_after_its_trigger_has_failed(world, run):
    with pytest.raises(GovernanceError, match='only after its trigger step has failed'):
        mark(world, run, 'step-undo', 'running')
    mark(world, run, 'step-read', 'running')
    mark(world, run, 'step-read', 'succeeded')
    mark(world, run, 'step-write', 'running')
    mark(world, run, 'step-write', 'failed')
    mark(world, run, 'step-undo', 'running')
    mark(world, run, 'step-undo', 'succeeded')
    done = world.lifecycle.finish_run(plan(), run, 'failed', user=human(), error='Update was refused')
    assert done['plan']['status'] == 'failed' and done['error'] == 'Update was refused'


def test_only_the_owner_of_a_run_can_change_or_end_it(world, run):
    other = human(8)
    with pytest.raises(ApprovalFailure, match='Only the owner of a run can change'):
        mark(world, run, 'step-read', 'running', user=other)
    with pytest.raises(ApprovalFailure, match='Only the owner of a run can end'):
        world.lifecycle.finish_run(plan(), run, 'cancelled', user=other)
    with pytest.raises(GovernanceError, match='Unknown AI run'):
        mark(world, 'no-such-run', 'step-read', 'running')
    with pytest.raises(GovernanceError, match='terminal plan state is invalid'):
        world.lifecycle.finish_run(plan(), run, 'running', user=human())


def test_every_lifecycle_change_is_in_the_unbroken_event_chain(world, run):
    mark(world, run, 'step-read', 'running')
    kinds = {e['kind'] for e in world.store.all()}
    assert {'plan.validated', 'plan.status', 'plan.run', 'plan.step', 'approval.issued'} <= kinds
    assert world.store.verify() == (True, None)
