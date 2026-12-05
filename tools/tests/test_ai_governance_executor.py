"""The host's plan executor, the database step validator and the context revision (step 4d)."""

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
for path in (str(WEB), str(ROOT / 'tools' / 'tests')):
    if path not in sys.path:
        sys.path.insert(0, path)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import ApprovalService, EventStore, PlanLifecycle  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.context_revision import ContextRevisions, plan_connection_ids  # noqa: E402
from pgadmin.cdeadmin.ai_governance.emergency import RunRegistry  # noqa: E402
from pgadmin.cdeadmin.ai_governance.executor import PlanExecutor, RunResults  # noqa: E402
from pgadmin.cdeadmin.ai_governance.step_validator import DatabaseStepValidator  # noqa: E402
from ai_plan_fixtures import Validator, approval_policy, budget_policy, plan, step  # noqa: E402


def human(user_id=7):
    return {'id': user_id, 'isAIPrincipal': False, 'permissions': [
        'ai.delegate_draft', 'ai.delegate_write', 'ai.approve_high_risk', 'ai.approve_production']}


@pytest.fixture()
def clock():
    state = {'now': datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)}

    def now():
        return state['now']
    now.state = state
    return now


@pytest.fixture()
def world(tmp_path, clock):
    store = EventStore(tmp_path / 'ai.fdb')
    approvals = ApprovalService(store, clock=clock)
    lifecycle = PlanLifecycle(store, approvals, clock=clock, step_validator=Validator(clock),
                              context_revision=lambda p, c: 'context:7')
    registry = RunRegistry()
    return types.SimpleNamespace(store=store, approvals=approvals, lifecycle=lifecycle, registry=registry, clock=clock,
                                 results=RunResults())


class Authorization:
    """Records what the executor asks, and allows or denies by step."""

    def __init__(self, deny=()):
        self.asked, self.consumed, self.deny = [], [], set(deny)

    def evaluate(self, operation, context):
        self.asked.append(operation)
        if operation['operationId'] in self.deny:
            return {'allowed': False, 'deniedAt': 'approval', 'reason': 'No approval.', 'decisionId': None}
        return {'allowed': True, 'deniedAt': None, 'reason': '', 'decisionId': 'decision-%d' % len(self.asked)}

    def assert_execution_decision(self, decision_id, user_id, command_id, arguments):
        self.consumed.append((decision_id, user_id, command_id, arguments))


class Connectors:
    def __init__(self, fail=(), block=None):
        self.executed, self.cancelled, self.fail, self.block = [], [], set(fail), block

    def execute(self, connector_id, prepared_id, approval):
        self.executed.append((connector_id, prepared_id, approval))
        if self.block:
            self.block['started'].set()
            self.block['release'].wait(5)
        if prepared_id in self.fail:
            raise GovernanceError('The statement failed.')
        return {'resultType': 'rows', 'value': {'rows': [[1], [2]], 'rowcount': 2, 'truncated': False}}

    def cancel(self, connector_id, prepared_id):
        self.cancelled.append((connector_id, prepared_id))
        if self.block:
            self.block['release'].set()


def approved_run(world, **override):
    value = plan(**override)
    user = human()
    world.lifecycle.validate(value, approval_policy=approval_policy(), budget_policy=budget_policy(), user=user)
    world.lifecycle.approve(value, requirement_id='req-1', approval_policy=approval_policy(), method=None,
                            confirmation_text='', user=user)
    run = world.lifecycle.start_run(value, approval_policy=approval_policy(), user=user)
    return value, run, user


def run_it(world, authorization, connectors, **kw):
    value, run, user = approved_run(world)
    executor = PlanExecutor(lifecycle=world.lifecycle, approvals=world.approvals, authorization=authorization,
                            connectors=connectors, registry=world.registry, results=world.results, clock=world.clock and (lambda: 0.0))
    contexts = {'connector-main': {'storedPlan': value}}
    thread = executor.start(plan=value, run_id=run['runId'], user=user, contexts=contexts, approval_policy=approval_policy(),
                            budget_policy=kw.get('budget') or budget_policy())
    thread.join(10)
    return value, run, thread


def test_the_host_runs_every_step_in_order_and_records_what_it_observed(world):
    authorization, connectors = Authorization(), Connectors()
    value, run, thread = run_it(world, authorization, connectors)
    assert not thread.is_alive()
    assert world.lifecycle.step_states(run['runId']) == {'step-read': 'succeeded', 'step-write': 'succeeded',
                                                         'step-undo': 'skipped'}
    assert [op['operationId'] for op in authorization.asked] == ['step-read', 'step-write']
    assert [c[1] for c in connectors.executed] == ['prep-step-read', 'prep-step-write']
    assert connectors.executed[1][2]['approvalId']                       # the write ran with the approval the host found itself
    assert connectors.executed[0][2] is None                             # the read needed none
    assert authorization.asked[1]['approvalEvidence'] and authorization.asked[1]['phase'] == 'execute'
    assert [c[0] for c in authorization.consumed] == ['decision-1', 'decision-2']      # one single-use decision per step
    finished = world.lifecycle._run(run['runId'])['finished']
    assert finished['status'] == 'succeeded'
    assert world.results.get(run['runId'], 'step-write', 7)['value']['rowcount'] == 2
    assert world.results.get(run['runId'], 'step-write', 8) is None      # another person's results are not theirs
    assert world.registry.ids() == []                                    # the run is no longer registered


def test_a_denied_step_stops_the_run_and_nothing_runs(world):
    authorization, connectors = Authorization(deny={'step-write'}), Connectors()
    value, run, thread = run_it(world, authorization, connectors)
    states = world.lifecycle.step_states(run['runId'])
    assert states['step-read'] == 'succeeded' and states['step-write'] == 'failed'
    assert [c[1] for c in connectors.executed] == ['prep-step-read']      # the denied statement was never sent
    finished = world.lifecycle._run(run['runId'])['finished']
    assert finished['status'] == 'failed' and 'Not authorized (approval)' in finished['error']


def test_a_failed_statement_runs_the_automatic_recovery_step_and_fails_the_run(world):
    authorization, connectors = Authorization(), Connectors(fail={'prep-step-write'})
    value, run, thread = run_it(world, authorization, connectors)
    states = world.lifecycle.step_states(run['runId'])
    assert states['step-write'] == 'failed' and states['step-undo'] == 'succeeded'
    assert world.lifecycle._run(run['runId'])['finished']['status'] == 'failed'


def test_a_step_with_no_authorization_context_does_not_run(world):
    value, run, user = approved_run(world)
    executor = PlanExecutor(lifecycle=world.lifecycle, approvals=world.approvals, authorization=Authorization(),
                            connectors=Connectors(), registry=world.registry, results=world.results)
    executor.start(plan=value, run_id=run['runId'], user=user, contexts={}, approval_policy=approval_policy(),
                   budget_policy=budget_policy()).join(10)
    assert world.lifecycle.step_states(run['runId'])['step-read'] == 'failed'


def test_the_tool_call_limit_ends_the_run_at_the_step_that_would_pass_it(world):
    authorization, connectors = Authorization(), Connectors()
    value, run, thread = run_it(world, authorization, connectors, budget=budget_policy(maxToolCallsPerPlan=1))
    states = world.lifecycle.step_states(run['runId'])
    assert states['step-read'] == 'succeeded' and states['step-write'] == 'failed'
    assert len(connectors.executed) == 1


def test_cancelling_a_run_cancels_the_statement_in_flight_and_ends_the_run(world):
    block = {'started': threading.Event(), 'release': threading.Event()}
    authorization, connectors = Authorization(), Connectors(block=block)
    value, run, user = approved_run(world)
    executor = PlanExecutor(lifecycle=world.lifecycle, approvals=world.approvals, authorization=authorization,
                            connectors=connectors, registry=world.registry, results=world.results)
    thread = executor.start(plan=value, run_id=run['runId'], user=user, contexts={'connector-main': {}},
                            approval_policy=approval_policy(), budget_policy=budget_policy())
    assert block['started'].wait(5)
    assert world.registry.cancel_run(run['runId'], 'Stopped by the person.') is True
    thread.join(10)
    assert connectors.cancelled == [('connector-main', 'prep-step-read')]
    states = world.lifecycle.step_states(run['runId'])
    assert states['step-read'] == 'succeeded' or states['step-read'] == 'cancelled'
    assert states['step-write'] == 'skipped'
    assert world.lifecycle._run(run['runId'])['finished']['status'] == 'cancelled'
    assert world.registry.cancel_run(run['runId'], 'again') is False


# -- the context revision ----------------------------------------------------------------------------------------------
def test_the_context_revision_follows_the_connections_verification_generation():
    generations = {'a': 'g1', 'b': 'g2'}
    revisions = ContextRevisions(lambda user, cid: generations[cid])
    first = revisions.revision(7, ['a', 'b', 'a'])
    assert first == revisions.revision(7, ['b', 'a']) and first.startswith('context:')
    generations['b'] = 'g3'                                              # a connection was re-registered
    assert revisions.revision(7, ['a', 'b']) != first
    assert revisions.revision(7, ['a']) == revisions.revision(7, ['a'])
    with pytest.raises(GovernanceError):
        revisions.revision(7, [])


def test_a_connection_without_a_generation_gives_no_revision():
    def none(user, cid):
        raise GovernanceError('The connection is not verified.')
    with pytest.raises(GovernanceError):
        ContextRevisions(none).revision(7, ['a'])


def test_the_plan_names_its_connections_through_its_connector_profiles():
    value = plan()
    profiles = {'connector-main': {'connectionProfileRef': 'conn-1'}}
    assert plan_connection_ids(value, lambda connector: profiles[connector]) == ['conn-1']


# -- the database step validator ---------------------------------------------------------------------------------------
class FakeConnectors:
    def __init__(self, risk='R1', state='ready'):
        self.risk, self.state, self.prepared_with = risk, state, []

    def ensure(self, profile):
        pass

    def get(self, connector_id):
        return {'state': self.state}

    def prepare(self, connector_id, operation):
        self.prepared_with.append(operation)
        read = self.risk == 'R1'
        return {'preparedId': 'q-1', 'connectorSnapshot': {'connectorId': connector_id, 'revision': 3},
                'operationKind': 'query_read' if read else 'query_mutation', 'canonicalResourceRefs': operation['requestedResourceRefs'],
                'accessSurfaceRefs': [], 'normalizedArguments': {'dialectId': operation['dialectId'], 'source': operation['source']},
                'nativeCompiledArtifact': None, 'riskClass': self.risk, 'estimatedEffects': [], 'budgets': {}, 'validation': [],
                'expiresAt': '2027-01-01T00:00:00+00:00', 'classificationReason': 'why'}


class FakeSource:
    def get(self, kind, ref):
        return {'connectorId': ref, 'connectionProfileRef': 'conn-1', 'principalBinding': 'principal-1'}


def query_plan(**arguments):
    value = plan()
    value['steps'][1]['arguments'] = arguments or {'dialectId': 'sqlite-sql', 'source': 'update t set a = 1'}
    return value


def validator(risk='R1', state='ready', environment='dev'):
    connectors = FakeConnectors(risk, state)
    tools = types.SimpleNamespace(status=lambda user, ref: {'environmentTag': environment})
    return DatabaseStepValidator(connectors, tools), connectors


def run_validator(checker, value, step_id='step-write'):
    chosen = next(s for s in value['steps'] if s['stepId'] == step_id)
    return checker(chosen, value, {'source': FakeSource(), 'user_id': 7})


def test_a_read_validates_with_no_approval_and_a_mutation_needs_one_bound_to_the_connections_environment():
    checker, connectors = validator('R1')
    answer = run_validator(checker, query_plan())
    assert answer['valid'] and answer['approvalRequired'] is False and answer['riskClass'] == 'R1'
    assert answer['preparedOperation']['operationKind'] == 'query_read' and answer['checkId'] == 'check:query'
    checker, connectors = validator('R4', environment='production')
    answer = run_validator(checker, query_plan())
    assert answer['approvalRequired'] is True
    assert answer['approvalBinding'] == {
        'requirementId': 'req-1', 'stepIds': ['step-write'], 'connectorRef': 'connector-main', 'principalRef': 'principal-1',
        'resourceRefs': ['resource:orders'], 'environment': 'production', 'riskClass': 'R4'}


def test_the_validator_refuses_a_wrong_argument_shape_a_connector_that_is_not_ready_and_unknown_kinds():
    checker, _ = validator('R1')
    assert not run_validator(checker, query_plan(sql='x'))['valid']
    checker, _ = validator('R1', state='disabled')
    answer = run_validator(checker, query_plan())
    assert answer['valid'] is False and 'disabled' in answer['reason']
    checker, _ = validator('R1')
    other = query_plan()
    other['steps'][1]['kind'] = 'WRITE_FILE'
    assert 'cannot run a WRITE_FILE' in run_validator(checker, other)['reason']
    control = run_validator(checker, plan(), 'step-undo')
    assert control['valid'] and control['checkId'] == 'check:control' and control['preparedOperation'] is None


def test_an_approval_with_no_single_requirement_is_refused_rather_than_guessed():
    checker, _ = validator('R4')
    value = query_plan()
    value['requiredApprovals'] = ['req-1', 'req-2']
    answer = run_validator(checker, value)
    assert answer['valid'] is False and 'no single approval requirement' in answer['reason']
