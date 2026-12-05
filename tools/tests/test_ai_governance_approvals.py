##########################################################################
# CDEadmin AI governance: the append-only event log and human approvals, on the host.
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
    AIAuthorization, ApprovalFailure, ApprovalService, Authorities, Catalog, EventStore, StoredDecisionLog,
    plan_hash,
)
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.events import GENESIS, entry_hash  # noqa: E402
from test_ai_governance_authorization import (  # noqa: E402
    COMMANDS, ENFORCED, FakeAssets, IDENTITY, allow_all, context, operation, profiles,
)
from test_cdeadmin_ai_interface_assets import fixtures  # noqa: E402


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


@pytest.fixture()
def store(tmp_path):
    return EventStore(tmp_path / 'ai.fdb')


def plan(**override):
    base = copy.deepcopy(fixtures()['AIPlan'])
    base.update({'risks': ['R4'], 'requiredApprovals': ['req-1'], 'status': 'ready_for_approval'})
    base.update(override)
    return base


def binding(**override):
    base = {'requirementId': 'req-1', 'stepIds': ['step-1'], 'connectorRef': 'connector-main',
            'principalRef': 'cdeadmin-ai', 'resourceRefs': ['resource:orders'], 'environment': 'dev', 'riskClass': 'R4'}
    base.update(override)
    return base


def policy(**rules):
    value = copy.deepcopy(fixtures()['AIApprovalPolicy'])
    value['riskRules'].update(rules)
    return value


def human(user_id=7, *permissions, **extra):
    return {'id': user_id, 'permissions': list(permissions or ('ai.delegate_write', 'ai.approve_high_risk',
                                                              'ai.approve_production', 'ai.delegate_draft')), **extra}


@pytest.fixture()
def clock():
    return Clock()


@pytest.fixture()
def service(store, clock):
    return ApprovalService(store, clock=clock)


def issue(service, *, user=None, method=None, text='', pol=None, pl=None, bind=None):
    return service.issue(plan=pl or plan(), approval_policy=pol or policy(), binding=bind or binding(), method=method,
                         confirmation_text=text, user=user or human())


# -- the event log ----------------------------------------------------------------------------------------------------
def test_events_chain_by_hash_and_the_chain_verifies(store):
    first = store.append('approval.issued', 7, subject_id='p', ref_id='a', payload={'n': 1})
    second = store.append('approval.invalidated', 7, subject_id='p', ref_id='a', payload={'reason': 'why'})
    assert first['prev_hash'] == GENESIS and second['prev_hash'] == first['entry_hash']
    assert [first['seq'], second['seq']] == [1, 2] and store.verify() == (True, None)
    assert [e['id'] for e in store.by_ref('approval.issued', 'a')] == [first['id']]
    assert store.count('approval.invalidated') == 1 and len(store.by_subject('p')) == 2


def test_the_database_itself_refuses_to_change_or_remove_an_event(store):
    store.append('approval.issued', 7, ref_id='a')
    from pgadmin.cdeadmin.design_store.firebird_connection import IntegrityError, open_database
    conn, _ = open_database(store.db_path)
    try:
        for sql in ("UPDATE ai_event SET kind = 'approval.issued'", 'DELETE FROM ai_event'):
            with pytest.raises(IntegrityError, match='append-only'):
                conn.execute(sql)
            conn.rollback()
    finally:
        conn.close()
    assert store.verify() == (True, None)


def test_a_row_written_behind_the_applications_back_breaks_the_chain(store):
    store.append('approval.issued', 7, ref_id='a')
    from pgadmin.cdeadmin.design_store.firebird_connection import open_database
    conn, _ = open_database(store.db_path)
    try:
        conn.execute("INSERT INTO ai_event (id, seq, kind, user_id, subject_id, ref_id, created_at, payload, prev_hash, "
                     "entry_hash) VALUES ('x', 2, 'approval.issued', '9', NULL, 'b', '2026', '{}', ?, ?)",
                     (GENESIS, 'sha256:' + '1' * 64))
        conn.commit()
    finally:
        conn.close()
    assert store.verify() == (False, 2)


def test_an_event_never_carries_a_raw_secret_and_the_kind_must_be_known(store):
    with pytest.raises(GovernanceError, match='Raw credential'):
        store.append('approval.issued', 7, payload={'apiToken': 'x'})
    with pytest.raises(GovernanceError, match='Unknown AI event kind'):
        store.append('something.else', 7)
    assert store.all() == []


def test_concurrent_appends_keep_one_unbroken_chain(store):
    threads = [threading.Thread(target=store.append, args=('approval.issued', n), kwargs={'ref_id': 'r%d' % n})
               for n in range(25)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert store.count('approval.issued') == 25 and store.verify() == (True, None)
    assert sorted(e['seq'] for e in store.all()) == list(range(1, 26))


def test_entry_hash_depends_on_every_field():
    record = {'id': 'i', 'seq': 1, 'kind': 'k', 'user_id': 'u', 'subject_id': None, 'ref_id': None, 'created_at': 't',
              'payload': {}}
    base = entry_hash(GENESIS, record)
    assert entry_hash(GENESIS, {**record, 'payload': {'a': 1}}) != base and entry_hash('x', record) != base


def test_the_decision_log_of_step_one_can_be_kept_in_the_event_log(store):
    log = StoredDecisionLog(store)
    guard = AIAuthorization(catalog=Catalog(COMMANDS, ENFORCED), authorities=Authorities(allow_all(
        'emergencyState', 'modelHealth', 'connectorHealth', 'delegation', 'connectorPolicy', 'environmentPolicy',
        'databasePrecheck', 'dataEgress', 'budget', 'planValidation', 'approvalValidation', 'backendAuthorization')),
        log=log, new_id=lambda: 'd-1')
    guard.evaluate(operation(), context())
    records = log.records()
    assert records[0]['user'] == '7' and records[0]['decision']['decisionId'] == 'd-1' and store.verify()[0]


# -- issuing ----------------------------------------------------------------------------------------------------------
def test_an_approval_is_bound_to_the_plan_step_and_recorded_with_the_signed_in_approver(service, store, clock):
    evidence = issue(service)
    assert evidence['schema'] == 'cdeadmin.ai-approval-evidence.v1' and evidence['approver'] == '7'
    assert evidence['planHash'] == plan_hash(plan()) and evidence['planRevision'] == 1
    assert evidence['confirmationMethod'] == 'confirm_each' and evidence['revoked'] is False
    assert evidence['expiresAt'] == '2026-12-04T12:15:00.000000Z' and evidence['approvalEpoch'] == 0
    events = store.by_ref('approval.issued', evidence['approvalId'])
    assert len(events) == 1 and events[0]['user_id'] == '7' and events[0]['subject_id'] == 'plan-main'
    assert service.get(evidence['approvalId']) == evidence


def test_the_plan_hash_ignores_runtime_status_but_not_reviewed_content():
    base = plan()
    stepped = copy.deepcopy(base)
    stepped['steps'][0]['status'] = 'running'
    stepped['status'] = 'running'
    assert plan_hash(stepped) == plan_hash(base)
    changed = copy.deepcopy(base)
    changed['steps'][0]['arguments'] = {'includeColumns': False}
    assert plan_hash(changed) != plan_hash(base) and plan_hash(plan(revision=2)) != plan_hash(base)


def test_only_a_human_holding_the_risk_classs_permission_can_approve(service):
    with pytest.raises(ApprovalFailure, match='lacks ai.delegate_write') as denied:
        issue(service, user=human(7, 'ai.use'))
    assert denied.value.category == 'AUTHORIZATION_DENIED'
    with pytest.raises(ApprovalFailure, match='AI/model principal'):
        issue(service, user=human(7, isAIPrincipal=True))
    with pytest.raises(ApprovalFailure, match='lacks ai.approve_high_risk'):
        issue(service, pol=policy(R5='typed_confirm'), bind=binding(riskClass='R5'), pl=plan(risks=['R5']),
              method='typed_confirm', text='CONFIRM R5 plan-main REVISION 1', user=human(7, 'ai.delegate_write'))


def test_only_the_current_ready_plan_can_be_approved_and_only_for_what_it_declares(service):
    with pytest.raises(ApprovalFailure, match='ready-for-approval'):
        issue(service, pl=plan(status='draft'))
    for change, text in [({'stepIds': ['step-9']}, 'not declared'), ({'requirementId': 'req-9'}, 'not declared'),
                         ({'riskClass': 'R5'}, 'not declared'), ({'connectorRef': 'other'}, 'not declared'),
                         ({'resourceRefs': ['resource:orders', 'resource:extra']}, 'do not exactly match'),
                         ({'resourceRefs': []}, 'do not exactly match')]:
        with pytest.raises(ApprovalFailure, match=text):
            issue(service, bind=binding(**change))
    with pytest.raises(GovernanceError, match='unsupported field'):
        issue(service, bind={**binding(), 'extra': 1})
    with pytest.raises(GovernanceError, match='risk class is invalid'):
        issue(service, bind=binding(riskClass='R7'))


def test_typed_confirmation_must_quote_the_current_revision_and_is_refused_elsewhere(service):
    typed = policy(R4='typed_confirm') if False else None      # R4 allows confirm_each/dual/forbid only; R5 allows typed
    pol = policy(R5='typed_confirm')
    pl = plan(risks=['R5'])
    bind = binding(riskClass='R5')
    phrase = service.confirmation_phrase(pl, bind)
    assert phrase == 'CONFIRM R5 plan-main REVISION 1'
    with pytest.raises(ApprovalFailure, match='phrase does not match'):
        issue(service, pol=pol, pl=pl, bind=bind, text='confirm r5 plan-main revision 1')
    assert issue(service, pol=pol, pl=pl, bind=bind, text=phrase)['confirmationMethod'] == 'typed_confirm'
    with pytest.raises(GovernanceError, match='only for typed confirmation'):
        issue(service, text='anything')


def test_the_policy_rule_decides_the_method_and_forbid_stops_everything(service):
    with pytest.raises(ApprovalFailure, match='forbids') as denied:
        issue(service, pol=policy(R4='forbid'))
    assert denied.value.category == 'POLICY_DENIED'
    r6 = dict(pol=policy(R6='dual_or_typed'), pl=plan(risks=['R6']), bind=binding(riskClass='R6'))
    with pytest.raises(ApprovalFailure, match='typed confirmation or dual approval'):
        issue(service, **r6)
    assert issue(service, method='dual_approval', **r6)['confirmationMethod'] == 'dual_approval'
    assert issue(service, pol=policy(R4='dual_approval'))['confirmationMethod'] == 'dual_approval'


# -- validating, revoking, expiring ---------------------------------------------------------------------------------
def validate(service, evidence, **kw):
    return service.validate(evidence['approvalId'], plan=kw.get('pl') or plan(), binding=kw.get('bind') or binding(),
                            approval_policy=kw.get('pol') or policy())


def test_a_current_approval_validates_and_anything_that_moved_makes_it_stale(service, clock):
    evidence = issue(service)
    assert validate(service, evidence)['approvalId'] == evidence['approvalId']
    changed = copy.deepcopy(plan())
    changed['steps'][0]['arguments'] = {'includeColumns': False}
    for kw in ({'pl': changed}, {'pl': plan(revision=2)}, {'bind': binding(environment='prod')},
               {'bind': binding(principalRef='someone-else')}):
        with pytest.raises(ApprovalFailure, match='expired, revoked, changed|not declared|do not exactly') as stale:
            validate(service, evidence, **kw)
        assert stale.value.category == 'APPROVAL_STALE'
    clock.now += timedelta(minutes=16)
    with pytest.raises(ApprovalFailure, match='expired'):
        validate(service, evidence)
    with pytest.raises(ApprovalFailure, match='Unknown approval evidence'):
        service.get('nope')


def test_invalidation_is_an_event_not_an_edit_and_revokes_by_plan_or_by_id(service, store):
    first, second = issue(service), issue(service)
    done = service.invalidate(approval_ids=[first['approvalId']], reason='Plan was edited', initiator='system')
    assert done == [first['approvalId']] and service.get(first['approvalId'])['revoked'] is True
    assert service.get(second['approvalId'])['revoked'] is False
    with pytest.raises(ApprovalFailure, match='revoked'):
        validate(service, first)
    assert service.invalidate(approval_ids=[first['approvalId']], reason='again') == []        # not twice
    assert service.invalidate(plan_id='plan-main', reason='Whole plan') == [second['approvalId']]
    assert store.count('approval.invalidated') == 2 and store.verify() == (True, None)
    assert store.by_ref('approval.issued', first['approvalId'])[0]['payload']['evidence']['revoked'] is False   # unchanged
    with pytest.raises(GovernanceError, match='reason is invalid'):
        service.invalidate(plan_id='plan-main', reason='')


def test_advancing_the_epoch_retires_every_earlier_approval_at_once(service):
    old = issue(service)
    assert service.epoch() == 0 and service.advance_epoch(reason='Emergency', initiator='9') == 1
    with pytest.raises(ApprovalFailure, match='expired, revoked'):
        validate(service, old)
    fresh = issue(service)
    assert fresh['approvalEpoch'] == 1 and validate(service, fresh)['approvalId'] == fresh['approvalId']


def test_dual_approval_needs_two_different_approvers_and_one_person_twice_is_not_two(service):
    pol, bind = policy(R4='dual_approval'), binding()
    first = issue(service, pol=pol)
    again = issue(service, pol=pol)                                                          # same approver
    lone = service.coverage(plan=plan(), requirements=[bind], approval_policy=pol)
    assert lone['complete'] is False and lone['requirements'][0]['distinctApprovers'] == 1
    other = issue(service, pol=pol, user=human(8))
    done = service.coverage(plan=plan(), requirements=[bind], approval_policy=pol)
    assert done['complete'] is True and done['requirements'][0]['distinctApprovers'] == 2
    assert {first['approvalId'], again['approvalId'], other['approvalId']} == set(done['requirements'][0]['approvalRefs'])


def test_a_revoked_or_stale_approval_does_not_count_toward_coverage(service):
    pol = policy()
    evidence = issue(service)
    assert service.coverage(plan=plan(), requirements=[binding()], approval_policy=pol)['complete'] is True
    service.invalidate(approval_ids=[evidence['approvalId']], reason='No longer wanted')
    assert service.coverage(plan=plan(), requirements=[binding()], approval_policy=pol)['complete'] is False


# -- the authorization authority ---------------------------------------------------------------------------------------
def ask(service, ids, *, risk='R4', env='dev', step='step-1', plan_ref=None, stored=None, pol=None):
    op = {'riskClass': risk, 'environment': env, 'plan': plan_ref or {'planId': 'plan-main', 'stepId': step},
          'approvalEvidence': ids}
    return service.authority(op, {'storedPlan': stored or plan()}, approvalPolicy=pol or policy(), approvalRule=None,
                             command=None, risk=risk)


def test_the_approval_authority_accepts_stored_approval_ids_for_the_exact_step(service):
    evidence = issue(service)
    allowed = ask(service, [evidence['approvalId']])
    assert allowed == {'allowed': True, 'reason': '', 'evidenceRef': 'ai-approval-coverage:req-1'}
    assert ask(service, evidence['approvalId'])['allowed'] is True                                # a single id too


@pytest.mark.parametrize('kwargs, text', [
    ({'ids': None}, 'does not satisfy'),
    ({'ids': ['nope']}, 'Unknown approval evidence'),
    ({'ids': [{'approvalId': 'x'}]}, 'named by its id'),
    ({'step': 'step-2'}, 'no such step'),
    ({'env': 'prod'}, 'another plan target'),
    ({'risk': 'R5'}, 'another plan target'),
    ({'plan_ref': {'planId': 'other', 'stepId': 'step-1'}}, 'No stored plan matches'),
    ({'plan_ref': 'plan-main'}, 'No stored plan matches'),
])
def test_the_approval_authority_refuses_what_is_not_exactly_approved(service, kwargs, text):
    evidence = issue(service)
    kwargs.setdefault('ids', [evidence['approvalId']])
    result = ask(service, **kwargs)
    assert result['allowed'] is False and text in result['reason']


def test_the_approval_authority_applies_the_rule_and_refuses_a_revoked_or_edited_plan(service):
    pol = policy(R4='dual_approval')
    one = issue(service, pol=pol)
    assert ask(service, [one['approvalId']], pol=pol)['allowed'] is False                     # one approver is not two
    two = issue(service, pol=pol, user=human(8))
    assert ask(service, [one['approvalId'], two['approvalId']], pol=pol)['allowed'] is True
    edited = plan()
    edited['steps'][0]['arguments'] = {'includeColumns': False}
    assert ask(service, [one['approvalId'], two['approvalId']], pol=pol, stored=edited)['allowed'] is False
    service.invalidate(approval_ids=[two['approvalId']], reason='Revoked')
    assert ask(service, [one['approvalId'], two['approvalId']], pol=pol)['allowed'] is False


# -- the routes, end to end -----------------------------------------------------------------------------------------------
@pytest.fixture()
def api(monkeypatch, store, clock):
    import flask_security
    from flask import Flask
    from ai_plan_fixtures import Validator, plan as full_plan
    who = types.SimpleNamespace(id=7, username='dalton', roles=[types.SimpleNamespace(id=1)])
    monkeypatch.setattr(flask_security, 'current_user', who, raising=False)
    fake = types.ModuleType('pgadmin.user_login_check')
    fake.pga_login_required = lambda function: function
    monkeypatch.setitem(sys.modules, 'pgadmin.user_login_check', fake)
    from pgadmin.cdeadmin.ai_governance import PlanLifecycle, routes
    from pgadmin.cdeadmin.workspace import assets
    stored = {kind.lower(): (IDENTITY[kind], value) for kind, value in profiles().items() if kind in IDENTITY}
    stored['plan'] = ('cdeadmin.ai_interface.plan.v1', full_plan())
    service = FakeAssets(stored)
    monkeypatch.setattr(assets, 'service_for_app', lambda app: service)
    state = types.SimpleNamespace(permissions=['ai.use', 'ai.delegate_read', 'ai.delegate_draft', 'ai.delegate_write'])
    monkeypatch.setattr(routes, '_permissions', lambda app, user: list(state.permissions))
    app = Flask('ai')
    app.extensions[routes.EVENTS_KEY] = store
    approvals = app.extensions[routes.APPROVALS_KEY] = ApprovalService(store, clock=clock)
    lifecycle = app.extensions[routes.PLANS_KEY] = PlanLifecycle(
        store, approvals, clock=clock, step_validator=Validator(clock), context_revision=lambda p, c: 'context:7')
    guard = app.extensions[routes.EXTENSION_KEY] = AIAuthorization(
        catalog=Catalog(COMMANDS, ENFORCED), log=StoredDecisionLog(store), clock=lambda: clock().timestamp(),
        authorities=Authorities({**allow_all('emergencyState', 'modelHealth', 'connectorHealth', 'delegation',
                                             'connectorPolicy', 'environmentPolicy', 'databasePrecheck', 'dataEgress',
                                             'budget', 'backendAuthorization'),
                                 'approvalValidation': approvals.authority, 'planValidation': lifecycle.authority}))
    handed = []

    class NoExecutor:                  # the host executor has its own tests (test_ai_governance_executor.py); here the route only hands over
        def start(self, **kwargs):
            handed.append(kwargs)
            thread = threading.Thread(target=lambda: None)
            thread.start()
            return thread
    monkeypatch.setattr(routes, 'executor_for', lambda app: NoExecutor())
    monkeypatch.setattr(routes, 'connectors_for', lambda app: types.SimpleNamespace(
        ensure=lambda profile: None, get=lambda connector_id: {'state': 'ready'}))
    routes.init_app(app)
    return types.SimpleNamespace(client=app.test_client(), state=state, store=store, approvals=approvals, app=app,
                                 lifecycle=lifecycle, guard=guard, handed=handed)


BASE = {'projectKey': 'proj', 'agentProfileId': 'agent-main', 'planId': 'plan-main'}


def call(api, path, **body):
    return api.client.post('/cdeadmin/ai/' + path, json={**BASE, **body})


MUTATION = {'operationId': 'step-write', 'commandId': 'ai.query.execute_mutation', 'riskClass': 'R4',
            'operationKind': 'query_mutation', 'resourceRefs': ['resource:orders'], 'environment': 'dev',
            'normalizedArguments': {'sql': 'update t set a = 1'}, 'phase': 'plan',
            'plan': {'planId': 'plan-main', 'stepId': 'step-write'}}


def authorize(api, **operation):
    body = {'projectKey': 'proj', 'agentProfileId': 'agent-main', 'connectorId': 'connector-main',
            'operation': {**MUTATION, **operation}}
    return api.client.post('/cdeadmin/ai/authorize', json=body).get_json()['data']


def test_the_whole_lifecycle_runs_through_the_routes_and_only_on_the_hosts_own_records(api):
    status = call(api, 'plans/status').get_json()['data']
    assert status['plan']['status'] == 'draft'
    assert authorize(api)['deniedAt'] == 'approval'                          # nothing approved yet
    ready = call(api, 'plans/validate').get_json()['data']
    assert ready['plan']['status'] == 'ready_for_approval'
    approval = call(api, 'plans/approve', requirementId='req-1').get_json()['data']
    assert approval['evidence']['approver'] == '7' and approval['lifecycle']['plan']['status'] == 'approved'
    approval_id = approval['evidence']['approvalId']
    planned = authorize(api, approvalEvidence=[approval_id])
    assert planned['allowed'] is True and planned['completedChecks'][-2]['name'] == 'approval'
    assert authorize(api, approvalEvidence=[approval_id], phase='execute')['deniedAt'] == 'plan'   # not running yet
    run = call(api, 'plans/run').get_json()['data']
    assert run['state'] == 'running' and run['lifecycle']['plan']['status'] == 'running'
    decision = authorize(api, approvalEvidence=[approval_id], phase='execute')
    assert decision['allowed'] is True and decision['completedChecks'][-1]['name'] == 'backend_authorization'
    api.guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_mutation',
                                        {'sql': 'update t set a = 1'})
    from pgadmin.cdeadmin.ai_governance import AIAuthorizationError
    with pytest.raises(AIAuthorizationError):
        api.guard.assert_execution_decision(decision['decisionId'], 7, 'ai.query.execute_mutation',
                                            {'sql': 'update t set a = 1'})        # the decision is used once
    assert len(api.handed) == 1 and api.handed[0]['run_id'] == run['runId']       # the run was handed to the host executor
    assert api.handed[0]['contexts']['connector-main']['connectorProfile']['state'] == 'ready'   # the service's state, not the stored 'unconfigured'
    mine = {'id': 7, 'permissions': []}                                            # the executor's own calls, driven here
    plan_now = api.handed[0]['plan']
    for step_id, status in (('step-read', 'running'), ('step-read', 'succeeded'),
                            ('step-write', 'running'), ('step-write', 'succeeded')):
        api.lifecycle.mark_step(plan_now, run['runId'], step_id, status, user=mine)
    finished = api.lifecycle.finish_run(plan_now, run['runId'], 'succeeded', user=mine)
    assert finished['plan']['status'] == 'succeeded' and api.store.verify() == (True, None)
    state = api.client.get('/cdeadmin/ai/runs/%s' % run['runId']).get_json()['data']
    assert state['steps'] == {'step-read': 'succeeded', 'step-write': 'succeeded'} and state['finished'] is not None


def test_the_route_refuses_without_the_permission_for_the_wrong_agent_and_for_a_bad_body(api):
    api.state.permissions = ['ai.use']
    assert call(api, 'plans/validate').status_code == 403
    api.state.permissions = ['ai.use', 'ai.delegate_draft']
    assert call(api, 'plans/validate').get_json()['data']['plan']['status'] == 'ready_for_approval'
    forged = call(api, 'plans/approve', requirementId='req-1', approver='99', isAIPrincipal=False,
                  binding={'riskClass': 'R0'}, plan={'x': 1})
    assert forged.status_code == 403 and forged.get_json()['category'] == 'AUTHORIZATION_DENIED'   # lacks ai.delegate_write
    api.state.permissions = ['ai.use', 'ai.delegate_draft', 'ai.delegate_write']
    mine = call(api, 'plans/approve', requirementId='req-1', approver='99', binding={'riskClass': 'R0'})
    assert mine.get_json()['data']['evidence']['approver'] == '7'             # the page's claims are never read
    assert call(api, 'plans/validate', agentProfileId='agent-other').status_code == 404
    assert call(api, 'plans/approve', requirementId='req-9').status_code == 409
    assert api.client.post('/cdeadmin/ai/plans/validate', data='x', content_type='text/plain').status_code == 400
    assert api.client.get('/cdeadmin/ai/approvals/missing').status_code == 409


def test_a_run_and_its_results_belong_to_the_person_who_started_it(api):
    call(api, 'plans/validate')
    call(api, 'plans/approve', requirementId='req-1')
    run = call(api, 'plans/run').get_json()['data']
    import flask_security
    flask_security.current_user.id = 8
    other = api.client.get('/cdeadmin/ai/runs/%s' % run['runId'])
    assert other.status_code == 403 and 'Only the person who started' in other.get_json()['errormsg']
    assert api.client.post('/cdeadmin/ai/runs/%s/cancel' % run['runId']).status_code == 403
    assert api.client.get('/cdeadmin/ai/runs/%s/results/step-read' % run['runId']).status_code == 403
    flask_security.current_user.id = 7
    assert api.client.get('/cdeadmin/ai/runs/%s' % run['runId']).status_code == 200
    assert api.client.get('/cdeadmin/ai/runs/%s/results/step-read' % run['runId']).status_code == 400   # nothing held yet


def test_rejecting_through_the_route_retires_the_approvals_and_blocks_the_run(api):
    call(api, 'plans/validate')
    approval = call(api, 'plans/approve', requirementId='req-1').get_json()['data']['evidence']
    rejected = call(api, 'plans/reject', reason='Not today').get_json()['data']
    assert rejected['plan']['status'] == 'cancelled'
    assert api.client.get('/cdeadmin/ai/approvals/%s' % approval['approvalId']).get_json()['data']['revoked'] is True
    assert call(api, 'plans/run').status_code == 409


def test_invalidation_through_the_route_needs_ai_admin_and_can_retire_all_approvals(api):
    call(api, 'plans/validate')
    approval = call(api, 'plans/approve', requirementId='req-1').get_json()['data']['evidence']
    body = {'approvalIds': [approval['approvalId']], 'reason': 'Edited'}
    assert api.client.post('/cdeadmin/ai/approvals/invalidate', json=body).status_code == 403
    api.state.permissions = ['ai.admin']
    assert api.client.post('/cdeadmin/ai/approvals/invalidate', json=body).get_json()['data'] == {
        'invalidated': [approval['approvalId']]}
    assert api.client.get('/cdeadmin/ai/approvals/%s' % approval['approvalId']).get_json()['data']['revoked'] is True
    assert api.client.post('/cdeadmin/ai/approvals/invalidate', json={'all': True, 'reason': 'Emergency'}
                           ).get_json()['data'] == {'epoch': 1}
    assert api.client.post('/cdeadmin/ai/approvals/invalidate', json={'all': True}).status_code == 400


def test_a_forged_approval_object_is_never_read_only_stored_ids_count(api):
    call(api, 'plans/validate')
    approval = call(api, 'plans/approve', requirementId='req-1').get_json()['data']['evidence']
    forged = authorize(api, approvalEvidence=[{**approval}])
    assert forged['allowed'] is False and 'named by its id' in forged['reason']
    api.approvals.advance_epoch(reason='Emergency', initiator='9')
    after = authorize(api, approvalEvidence=[approval['approvalId']])
    assert after['allowed'] is False and after['deniedAt'] == 'approval'
