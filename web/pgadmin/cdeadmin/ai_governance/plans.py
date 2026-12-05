##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The plan lifecycle on the host (docs/AI_HOST_AUTHORITY_DESIGN.md section 2.4).

A port of the page's ``AIPlanService`` and the gate parts of ``AIPlanExecutionService``. What changes:

* **The host holds a plan's status.** The status inside a stored plan asset is whatever the last save said and
  can be set by anyone who may edit the asset, so it is never read for a decision. A plan's status is derived from
  the host's own events (``plan.validated``, ``plan.status``) for that exact plan *revision and reviewed content*;
  a plan nobody has validated is a draft, whatever its asset says.
* **The approval binding comes from the host's validation**, not from the caller.
* **The step validator and the context-revision authority are injected** and fail closed: preparing an
  operation needs a connector, and connectors are not on the host yet, so until they are every step is invalid.
* **Execution is a run** with an owner. A step may start only when the steps it depends on have succeeded (or,
  for a recovery step, when its trigger step has failed), and a run ends only in a state its steps allow.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from typing import Any, Callable

from .approvals import (
    RISK_IDS, ApprovalFailure, ApprovalService, _binding_of, _complete, normalise_binding, plan_hash,
)
from .common import GovernanceError, exact, no_raw_secrets, plain_object, platform_value, stable_json
from .events import EventStore
from .plan_contract import ordered_plan_step_ids, validate_plan

LIVE_KINDS = frozenset(('READ_METADATA', 'READ_DATA', 'COMPILE_QUERY', 'EXECUTE_QUERY', 'EDIT_ASSET', 'INVOKE_COMMAND',
                        'START_TASK', 'WAIT_TASK'))
COMMAND_KINDS = frozenset(('COMPILE_QUERY', 'EXECUTE_QUERY', 'CREATE_ASSET_DRAFT', 'EDIT_ASSET', 'INVOKE_COMMAND',
                           'START_TASK'))
PREPARED_KINDS = frozenset(('READ_METADATA', 'READ_DATA', 'COMPILE_QUERY', 'EXECUTE_QUERY', 'CREATE_ASSET_DRAFT',
                            'EDIT_ASSET', 'INVOKE_COMMAND', 'START_TASK'))
OPERATION_KINDS = {
    'READ_METADATA': ('metadata_read',), 'READ_DATA': ('data_read', 'query_read'), 'COMPILE_QUERY': ('query_compile',),
    'EXECUTE_QUERY': ('query_read', 'query_mutation'), 'CREATE_ASSET_DRAFT': ('project_draft',),
    'EDIT_ASSET': ('project_draft',), 'INVOKE_COMMAND': ('command',), 'START_TASK': ('task',),
}
ALL_OPERATION_KINDS = ('metadata_read', 'data_read', 'query_compile', 'query_explain', 'query_read', 'query_mutation',
                       'project_draft', 'command', 'task')
BUDGET_POLICY_FIELDS = {
    'modelInputTokens': 'maxModelInputTokens', 'modelOutputTokens': 'maxModelOutputTokens',
    'toolCallsPerTurn': 'maxToolCallsPerTurn', 'toolCallsPerPlan': 'maxToolCallsPerPlan',
    'databaseQueriesPerTurn': 'maxDatabaseQueriesPerTurn', 'databaseRowsPerQuery': 'maxDatabaseRowsPerQuery',
    'databaseBytesPerQuery': 'maxDatabaseBytesPerQuery', 'parallelTools': 'maxParallelTools',
    'runMinutes': 'maxRunMinutes', 'backgroundTasks': 'maxBackgroundTasks',
    'estimatedCostPerTurn': 'maxEstimatedCostPerTurn', 'estimatedCostPerDay': 'maxEstimatedCostPerDay',
}
REVIEWABLE = ('draft', 'invalid', 'stale', 'ready_for_approval')
PLAN_PHASE_STATES = ('draft', 'ready_for_approval', 'approved')
STEP_STATUSES = ('running', 'succeeded', 'failed', 'skipped', 'cancelled')
TERMINAL_STEP = ('succeeded', 'failed', 'skipped', 'cancelled')
RUN_ENDS = ('succeeded', 'failed', 'cancelled')


def _when(text: str) -> datetime:
    return datetime.fromisoformat(str(text).replace('Z', '+00:00')).astimezone(timezone.utc)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


def _human(user, permission: str) -> str:
    """The signed-in human, holding the permission; an AI principal is refused."""
    plain_object(user, 'AI actor')
    identity = platform_value(user.get('id'), 'AI actor identity')
    if permission not in (user.get('permissions') or []):
        raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % permission)
    if user.get('isAIPrincipal') is True:
        raise ApprovalFailure('AUTHORIZATION_DENIED', 'An AI/model principal cannot perform this human authority action.')
    return identity


def retry_contract(value=None) -> dict[str, Any]:
    value = {} if value is None else value
    exact(value, ('kind', 'providerReadIdempotent', 'explicitlyIdempotent', 'backendIdempotencyRef'),
          'AI plan retry contract')
    kind = value.get('kind') or 'mutation'
    if kind not in ('model', 'read', 'mutation'):
        raise GovernanceError('AI plan retry kind is invalid.')
    for field in ('providerReadIdempotent', 'explicitlyIdempotent'):
        if not isinstance(value.get(field, False), bool):
            raise GovernanceError('AI plan retry %s must be boolean.' % field)
    reference = value.get('backendIdempotencyRef')
    return {'kind': kind, 'providerReadIdempotent': value.get('providerReadIdempotent') is True,
            'explicitlyIdempotent': value.get('explicitlyIdempotent') is True,
            'backendIdempotencyRef': None if reference is None else platform_value(
                reference, 'AI plan backend idempotency reference')}


def validate_prepared_operation(value) -> dict[str, Any]:
    plain_object(value, 'AI prepared operation')
    no_raw_secrets(value, 'AI prepared operation')
    exact(value, ('preparedId', 'connectorSnapshot', 'operationKind', 'canonicalResourceRefs', 'accessSurfaceRefs',
                  'normalizedArguments', 'nativeCompiledArtifact', 'riskClass', 'estimatedEffects', 'budgets',
                  'validation', 'expiresAt'), 'AI prepared operation')
    kind = platform_value(value.get('operationKind'), 'AI prepared operation kind')
    if kind not in ALL_OPERATION_KINDS:
        raise GovernanceError('AI prepared operation kind is invalid.')
    risk = platform_value(value.get('riskClass'), 'AI prepared operation risk')
    if risk not in RISK_IDS + ('R7',):
        raise GovernanceError('AI prepared operation risk is invalid.')
    if not isinstance(value.get('estimatedEffects'), list) or not isinstance(value.get('validation'), list):
        raise GovernanceError('AI prepared effects and validation must be arrays.')
    expires = platform_value(value.get('expiresAt'), 'AI prepared operation expiry')
    try:
        _when(expires)
    except ValueError as error:
        raise GovernanceError('AI prepared operation expiry must be a timestamp.') from error
    artifact = value.get('nativeCompiledArtifact')
    return {
        'preparedId': platform_value(value.get('preparedId'), 'AI prepared operation ID'),
        'connectorSnapshot': dict(plain_object(value.get('connectorSnapshot'), 'AI prepared connector snapshot')),
        'operationKind': kind,
        'canonicalResourceRefs': _strings(value.get('canonicalResourceRefs'), 'AI prepared canonical resources'),
        'accessSurfaceRefs': _strings(value.get('accessSurfaceRefs'), 'AI prepared access surfaces'),
        'normalizedArguments': dict(plain_object(value.get('normalizedArguments'), 'AI prepared normalized arguments')),
        'nativeCompiledArtifact': None if artifact is None else dict(plain_object(artifact, 'AI prepared artifact')),
        'riskClass': risk, 'estimatedEffects': [dict(plain_object(item, 'AI prepared effect'))
                                                for item in value['estimatedEffects']],
        'budgets': dict(plain_object(value.get('budgets'), 'AI prepared budgets')),
        'validation': [dict(plain_object(item, 'AI prepared validation')) for item in value['validation']],
        'expiresAt': expires,
    }


def _strings(value, label):
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded array.' % label)
    result = [platform_value(item, '%s value' % label, 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


def budget_assessment(plan: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any]:
    violations, checks = [], []
    for estimate_field, policy_field in BUDGET_POLICY_FIELDS.items():
        estimate, limit = plan['estimatedBudgets'][estimate_field], policy.get(policy_field)
        valid, reason = True, ''
        if limit is not None and estimate is None:
            valid, reason = False, '%s is unknown while %s is enforced.' % (estimate_field, policy_field)
        elif limit is not None and estimate > limit:
            valid, reason = False, '%s estimate %s exceeds %s %s.' % (estimate_field, estimate, policy_field, limit)
        if not valid:
            violations.append(reason)
        checks.append({'estimateField': estimate_field, 'policyField': policy_field, 'estimate': estimate,
                       'limit': limit, 'valid': valid, 'reason': reason})
    executable = sum(1 for step in plan['steps'] if step['kind'] in PREPARED_KINDS)
    calls = plan['estimatedBudgets']['toolCallsPerPlan']
    if calls is not None and calls < executable:
        violations.append('toolCallsPerPlan estimate %s understates %d executable steps.' % (calls, executable))
    return {'valid': not violations, 'checks': checks, 'violations': violations}


def _plain_result(step_id, valid, check_id, reason, risk='R0', *, evidence=None, approval=False, binding=None,
                  prepared=None, retry=None) -> dict[str, Any]:
    return {'stepId': step_id, 'valid': valid, 'checkId': check_id, 'reason': reason, 'evidenceRef': evidence,
            'riskClass': risk, 'approvalRequired': approval, 'approvalBinding': binding, 'preparedOperation': prepared,
            'retry': retry or retry_contract()}


def validation_result(raw, step, plan, now: datetime) -> dict[str, Any]:
    """A step validator's answer, checked against the reviewed plan (the page's ``validationResult``)."""
    plain_object(raw, 'AI plan validation result')
    no_raw_secrets(raw, 'AI plan validation result')
    exact(raw, ('valid', 'checkId', 'reason', 'evidenceRef', 'riskClass', 'approvalRequired', 'approvalBinding',
                'preparedOperation', 'retry'), 'AI plan validation result')
    if not isinstance(raw.get('valid'), bool) or not isinstance(raw.get('approvalRequired'), bool):
        raise GovernanceError('AI plan validation and approval decisions must be explicit.')
    check = platform_value(raw.get('checkId'), 'AI plan validation check ID')
    risk = platform_value(raw.get('riskClass'), 'AI plan validation risk class')
    if risk not in RISK_IDS + ('R7',):
        raise GovernanceError('AI plan validation risk is invalid.')
    retry = retry_contract(raw.get('retry'))
    sid = step['stepId']
    if risk == 'R7':
        return _plain_result(sid, False, check, 'R7 raw-secret disclosure/export is forbidden to the AI model.', risk,
                             retry=retry)
    if check not in plan['validationChecks'] or risk not in plan['risks']:
        return _plain_result(sid, False, check, 'Computed validation/risk is absent from the reviewed plan.', risk,
                             retry=retry)
    target = None
    if raw['approvalRequired']:
        target = normalise_binding(raw.get('approvalBinding'))
        if target['riskClass'] != risk or step['stepId'] not in target['stepIds']:
            raise GovernanceError('AI plan approval binding must include the validated step and computed risk.')
        if target['requirementId'] not in plan['requiredApprovals']:
            return _plain_result(sid, False, check, 'Computed approval requirement is absent from the reviewed plan.',
                                 risk, retry=retry)
    if raw['valid'] and step['kind'] in PREPARED_KINDS and raw.get('preparedOperation') is None:
        raise GovernanceError('%s requires a prepared operation.' % step['kind'])
    prepared = None if raw.get('preparedOperation') is None else validate_prepared_operation(raw['preparedOperation'])
    if prepared:
        snapshot = next((item for item in plan['connectorSnapshots'] if str(
            item.get('connectorId') or item.get('connectorRef') or item.get('id') or '') == step['connectorRef']), None)
        # The connector is named and versioned the same way in the plan and in the preparation; the rest of a snapshot is the
        # plan author's own description and is not compared (the host's adapter does not know it).
        def named(item):
            return (str(item.get('connectorId') or item.get('connectorRef') or item.get('id') or ''), item.get('revision'))
        if (snapshot is None or named(prepared['connectorSnapshot']) != named(snapshot)
                or prepared['riskClass'] != risk
                or prepared['operationKind'] not in OPERATION_KINDS.get(step['kind'], ())
                or stable_json(prepared['normalizedArguments']) != stable_json(step['arguments'])
                or stable_json(sorted(prepared['canonicalResourceRefs'])) != stable_json(sorted(step['resourceRefs']))
                or _when(prepared['expiresAt']) < now):
            raise GovernanceError('AI prepared operation is stale or does not exactly match its reviewed plan step.')
        # What the plan author reviewed and what the host computed must agree on what kind of effect each is and what it touches;
        # ids and wording are the author's.
        def effect_key(item):
            return (item.get('effectClass'), tuple(sorted(item.get('resourceRefs') or ())))
        reviewed = sorted(effect_key(e) for e in plan['expectedEffects'] if e['stepId'] == step['stepId'])
        computed = sorted(effect_key(e) for e in prepared['estimatedEffects'])
        if computed != reviewed:
            raise GovernanceError('AI prepared effects do not exactly match the reviewed plan effects.')
        if target and (target['connectorRef'] != step['connectorRef']
                       or (snapshot.get('principalBinding') and target['principalRef'] != snapshot['principalBinding'])):
            raise GovernanceError('AI approval binding does not match the prepared connector principal.')
    evidence = raw.get('evidenceRef')
    return _plain_result(sid, raw['valid'], check, str(raw.get('reason') or ''), risk,
                         evidence=None if evidence is None else platform_value(evidence, 'AI plan validation evidence'),
                         approval=raw['approvalRequired'], binding=target, prepared=prepared, retry=retry)


def _no_step_validator(step, plan, context):
    raise GovernanceError('No step validator is configured on the host.')


def _no_context_revision(plan, context):
    return None


class PlanLifecycle:
    """Validate, approve, reject, run. Every change is an event; the plan asset's own status is never read."""

    def __init__(self, store: EventStore, approvals: ApprovalService, *, clock: Callable[[], datetime] | None = None,
                 step_validator: Callable | None = None, context_revision: Callable | None = None):
        self._store, self._approvals = store, approvals
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._validate_step = step_validator or _no_step_validator
        self._context_revision = context_revision or _no_context_revision
        self._lock = threading.RLock()

    # -- state, derived from the log ------------------------------------------------------------------------------------
    @staticmethod
    def key(plan) -> str:
        return '%s:%s:%s' % (plan['planId'], plan['revision'], plan_hash(plan))

    def _latest(self, plan):
        events = [e for e in self._store.by_subject(plan['planId'])
                  if e['kind'] in ('plan.validated', 'plan.status') and e['ref_id'] == self.key(plan)]
        return events[-1] if events else None

    def status(self, plan) -> str:
        latest = self._latest(plan)
        return 'draft' if latest is None else latest['payload']['status']

    def _validated_payload(self, plan):
        for event in reversed([e for e in self._store.by_subject(plan['planId'], 'plan.validated')
                               if e['ref_id'] == self.key(plan)]):
            return event['payload']
        return None

    def view(self, plan) -> dict[str, Any]:
        payload = self._validated_payload(plan) or {}
        latest = self._latest(plan)
        return {'schema': 'cdeadmin.ai-plan-lifecycle.v1', 'plan': {**plan, 'status': self.status(plan)},
                'planHash': plan_hash(plan), 'validations': payload.get('validations', []),
                'budgetAssessment': payload.get('budgetAssessment'),
                'error': (latest or {}).get('payload', {}).get('error')}

    def _record(self, plan, kind, status, user_id, **extra):
        return self._store.append(kind, user_id, subject_id=plan['planId'], ref_id=self.key(plan),
                                  payload={'planHash': plan_hash(plan), 'revision': plan['revision'], 'status': status,
                                           **extra})

    def _drop_stale_approvals(self, plan, initiator) -> None:
        """Approvals given to another revision or other reviewed content of this plan are retired."""
        current = plan_hash(plan)
        ids = [e['ref_id'] for e in self._store.by_subject(plan['planId'], 'approval.issued')
               if e['payload']['evidence']['planHash'] != current]
        if ids:
            self._approvals.invalidate(approval_ids=ids, reason='Plan content was revised.', initiator=initiator)

    # -- validate -------------------------------------------------------------------------------------------------------
    def validate(self, plan, *, approval_policy, budget_policy, user, context=None) -> dict[str, Any]:
        plan = validate_plan(plan)
        actor = _human(user, 'ai.delegate_draft')
        context = context or {}
        with self._lock:
            state = self.status(plan)
            if state not in REVIEWABLE:
                raise GovernanceError('AI plan cannot be validated from %s.' % state)
            self._drop_stale_approvals(plan, actor)
            revision = self._context_revision(plan, context)
            if revision != plan['baseContextRevision']:
                self._record(plan, 'plan.validated', 'stale', actor, validations=[], budgetAssessment=None,
                             error='The plan base context revision is stale.')
                return self.view(plan)
            now = self._clock()
            assessment = budget_assessment(plan, budget_policy)
            results = [_plain_result('$budget', assessment['valid'], 'check:estimated-budgets',
                                     ' '.join(assessment['violations']))]
            connector_ids = {str(item.get('connectorId') or item.get('connectorRef') or item.get('id') or '')
                             for item in plan['connectorSnapshots']}
            for step in plan['steps']:
                problem = None
                if step['kind'] in COMMAND_KINDS and not step['commandId']:
                    problem = '%s requires a command.' % step['kind']
                if step['kind'] in LIVE_KINDS and step['connectorRef'] and step['connectorRef'] not in connector_ids:
                    problem = 'Connector snapshot is absent for %s.' % step['connectorRef']
                if problem:
                    results.append(_plain_result(step['stepId'], False, 'structure', problem))
                    continue
                try:
                    results.append(validation_result(self._validate_step(step, plan, context), step, plan, now))
                except GovernanceError as error:
                    results.append(_plain_result(step['stepId'], False, 'validator', str(error)))
            steps_only = [r for r in results if r['stepId'] != '$budget']
            same = lambda left, right: sorted(set(left)) == sorted(set(right))  # noqa: E731
            if (not same([r['riskClass'] for r in steps_only], plan['risks'])
                    or not same([r['checkId'] for r in results if r['checkId'] not in ('structure', 'validator')],
                                plan['validationChecks'])
                    or not same([r['approvalBinding']['requirementId'] for r in results if r['approvalRequired']],
                                plan['requiredApprovals'])):
                results.append(_plain_result('$plan', False, 'reviewed-plan-exactness',
                                             'Reviewed risks, validation checks, or approval requirements are not exact.'))
            if all(r['valid'] for r in results):
                status = 'ready_for_approval' if any(r['approvalRequired'] for r in results) else 'approved'
            else:
                status = 'invalid'
            self._record(plan, 'plan.validated', status, actor, validations=results, budgetAssessment=assessment)
            return self.view(plan)

    # -- approve --------------------------------------------------------------------------------------------------------
    def requirement_binding(self, plan, requirement_id: str) -> dict[str, Any]:
        """The binding the host's own validation computed for a requirement; the caller never supplies one."""
        if self.status(plan) != 'ready_for_approval':
            raise ApprovalFailure('APPROVAL_STALE', 'AI plan is not ready for approval.')
        for item in (self._validated_payload(plan) or {}).get('validations', []):
            if item['approvalRequired'] and item['approvalBinding']['requirementId'] == requirement_id:
                return item['approvalBinding']
        raise ApprovalFailure('APPROVAL_STALE', 'The approval requirement is not part of the current plan validation.')

    def approve(self, plan, *, requirement_id, approval_policy, method, confirmation_text, user):
        plan = validate_plan(plan)
        with self._lock:
            binding = self.requirement_binding(plan, requirement_id)
            evidence = self._approvals.issue(plan={**plan, 'status': 'ready_for_approval'},
                                             approval_policy=approval_policy, binding=binding, method=method,
                                             confirmation_text=confirmation_text, user=user)
            if self.coverage(plan, approval_policy)['complete']:
                self._record(plan, 'plan.status', 'approved', evidence['approver'])
            return {'evidence': evidence, 'lifecycle': self.view(plan)}

    def coverage(self, plan, approval_policy) -> dict[str, Any]:
        bindings = [item['approvalBinding'] for item in (self._validated_payload(plan) or {}).get('validations', [])
                    if item['approvalRequired']]
        return self._approvals.coverage(plan={**plan, 'status': 'ready_for_approval'}, requirements=bindings,
                                        approval_policy=approval_policy)

    def reject(self, plan, *, reason, user) -> dict[str, Any]:
        plan = validate_plan(plan)
        actor = _human(user, 'ai.delegate_draft')
        message = platform_value(reason, 'AI plan rejection reason', 2000)
        with self._lock:
            if self.status(plan) not in ('ready_for_approval', 'approved'):
                raise GovernanceError('Only a reviewable AI plan can be rejected.')
            self._approvals.invalidate(plan_id=plan['planId'], reason=message, initiator=actor)
            self._record(plan, 'plan.status', 'cancelled', actor, error=message)
            return self.view(plan)

    # -- the gate to run ------------------------------------------------------------------------------------------------
    def execution_snapshot(self, plan, *, approval_policy, user, context=None) -> dict[str, Any]:
        """Everything that must still be true at the moment a run starts."""
        plan = validate_plan(plan)
        actor = _human(user, 'ai.delegate_write')
        context = context or {}
        with self._lock:
            payload = self._validated_payload(plan) or {}
            validations = payload.get('validations', [])
            if self.status(plan) != 'approved' or not validations or not all(v['valid'] for v in validations):
                raise ApprovalFailure('APPROVAL_REQUIRED', 'AI plan is not approved and valid.')
            if any(v['approvalRequired'] for v in validations) and not self.coverage(plan, approval_policy)['complete']:
                raise ApprovalFailure('APPROVAL_STALE', 'AI plan approval evidence is no longer complete.')
            now = self._clock()
            if any(v['preparedOperation'] and _when(v['preparedOperation']['expiresAt']) < now for v in validations):
                self._approvals.invalidate(plan_id=plan['planId'], reason='Prepared operation expired before execution.',
                                           initiator=actor)
                self._record(plan, 'plan.status', 'stale', actor)
                raise ApprovalFailure('APPROVAL_STALE', 'An AI prepared operation expired after validation.')
            if self._context_revision(plan, context) != plan['baseContextRevision']:
                self._approvals.invalidate(plan_id=plan['planId'], reason='Plan context changed before execution.',
                                           initiator=actor)
                self._record(plan, 'plan.status', 'stale', actor)
                raise ApprovalFailure('APPROVAL_STALE', 'AI plan context changed after validation and approval.')
            return self.view(plan)

    def authority(self, operation, context, **detail) -> dict[str, Any]:
        """The ``planValidation`` authority: the operation is exactly a current step of the host's plan."""
        try:
            if operation.get('plan') is None and operation.get('riskClass') in ('R0', 'R1'):
                return {'allowed': True, 'reason': '', 'evidenceRef': 'ai-plan:bounded-direct'}   # a bounded direct read
            stored = context.get('storedPlan')
            reference = operation.get('plan')
            if not stored or not isinstance(reference, dict) or reference.get('planId') != stored['planId']:
                raise ApprovalFailure('POLICY_DENIED', 'No stored plan matches the authorization operation.')
            stored = validate_plan(stored)
            state = self.status(stored)
            step = next((s for s in stored['steps'] if s['stepId'] == operation['operationId']), None)
            validation = next((v for v in (self._validated_payload(stored) or {}).get('validations', [])
                               if v['stepId'] == operation['operationId']), None)
            acceptable = state == 'running' if operation['phase'] == 'execute' else state in PLAN_PHASE_STATES
            exact_step = (step is not None and step['commandId'] == operation['commandId']
                          and stable_json(step['arguments']) == stable_json(operation['normalizedArguments'])
                          and stable_json(step['resourceRefs']) == stable_json(operation['resourceRefs']))
            if not acceptable or not exact_step or (operation['phase'] == 'execute'
                                                    and not (validation and validation['valid'])):
                raise ApprovalFailure('POLICY_DENIED', 'The operation does not match a current validated plan step.')
            evidence = (validation or {}).get('evidenceRef') or 'ai-plan:%s:%s' % (stored['planId'], stored['revision'])
            return {'allowed': True, 'reason': '', 'evidenceRef': evidence}
        except (GovernanceError, KeyError) as error:
            return {'allowed': False, 'reason': str(error), 'evidenceRef': None}

    # -- runs ------------------------------------------------------------------------------------------------------------
    def start_run(self, plan, *, approval_policy, user, context=None, continue_while_locked=False) -> dict[str, Any]:
        if not isinstance(continue_while_locked, bool):
            raise GovernanceError('continueWhileLocked must be boolean.')
        plan = validate_plan(plan)
        with self._lock:
            lifecycle = self.execution_snapshot(plan, approval_policy=approval_policy, user=user, context=context)
            from pgadmin.cdeadmin.design_store.identifiers import uuid7
            run_id, actor = uuid7(), str(user['id'])
            self._store.append('plan.run', actor, subject_id=plan['planId'], ref_id=run_id,
                               payload={'state': 'started', 'planKey': self.key(plan), 'owner': actor,
                                        'continueWhileLocked': continue_while_locked,
                                        'startedAt': _stamp(self._clock()),
                                        'order': ordered_plan_step_ids(plan)})
            self._record(plan, 'plan.status', 'running', actor, runId=run_id)
            return {'schema': 'cdeadmin.ai-run-ref.v1', 'runId': run_id, 'planId': plan['planId'],
                    'planRevision': plan['revision'], 'state': 'running',
                    'continueWhileLocked': continue_while_locked, 'lifecycle': self.view(plan)}

    def _run(self, run_id: str) -> dict[str, Any]:
        events = self._store.by_ref('plan.run', str(run_id))
        if not events:
            raise GovernanceError('Unknown AI run.')
        started = events[0]['payload']
        return {'started': started, 'subject': events[0]['subject_id'],
                'finished': next((e['payload'] for e in events[1:] if e['payload'].get('state') == 'finished'), None)}

    def step_states(self, run_id: str) -> dict[str, str]:
        states: dict[str, str] = {}
        for event in self._store.by_ref('plan.step', str(run_id)):
            states[event['payload']['stepId']] = event['payload']['status']
        return states

    def mark_step(self, plan, run_id: str, step_id: str, status: str, *, user, outcome=None) -> dict[str, str]:
        plan = validate_plan(plan)
        if status not in STEP_STATUSES:
            raise GovernanceError('AI execution step state is invalid.')
        with self._lock:
            run = self._run(run_id)
            actor = str(user.get('id'))
            if run['started']['owner'] != actor:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'Only the owner of a run can change its steps.')
            if run['finished'] is not None or self.status(plan) != 'running' or run['started']['planKey'] != self.key(plan):
                raise GovernanceError('The run is not the current running state of this plan.')
            step = next((s for s in plan['steps'] if s['stepId'] == step_id), None)
            if step is None:
                raise GovernanceError('The plan has no such step.')
            states = self.step_states(run_id)
            current = states.get(step_id)
            if current in TERMINAL_STEP or (current == 'running' and status == 'running'):
                raise GovernanceError('A step in state %s cannot change to %s.' % (current, status))
            if current is None and status in ('succeeded', 'failed'):
                raise GovernanceError('A step must start before it can end.')
            if status == 'running':
                recovery = {r['recoveryStepId']: r for r in plan['rollbackOrRecovery']}
                if step_id in recovery:
                    if states.get(recovery[step_id]['triggerStepId']) != 'failed':
                        raise GovernanceError('A recovery step runs only after its trigger step has failed.')
                else:
                    needs = next((d['dependsOnStepIds'] for d in plan['dependencies'] if d['stepId'] == step_id), [])
                    if any(states.get(dep) != 'succeeded' for dep in needs):
                        raise GovernanceError('A step runs only after the steps it depends on have succeeded.')
            self._store.append('plan.step', actor, subject_id=plan['planId'], ref_id=str(run_id),
                               payload={'stepId': step_id, 'status': status, **({'outcome': outcome} if outcome else {})})
            return self.step_states(run_id)

    def finish_run(self, plan, run_id: str, status: str, *, user, error=None) -> dict[str, Any]:
        plan = validate_plan(plan)
        if status not in RUN_ENDS:
            raise GovernanceError('AI terminal plan state is invalid.')
        with self._lock:
            run = self._run(run_id)
            actor = str(user.get('id'))
            if run['started']['owner'] != actor:
                raise ApprovalFailure('AUTHORIZATION_DENIED', 'Only the owner of a run can end it.')
            if run['finished'] is not None or self.status(plan) != 'running':
                raise GovernanceError('The run has ended already.')
            states = self.step_states(run_id)
            if status == 'succeeded' and any(states.get(step_id) != 'succeeded' for step_id in run['started']['order']):
                raise GovernanceError('A run succeeds only when every step of the plan has succeeded.')
            if any(state == 'running' for state in states.values()):
                raise GovernanceError('A run cannot end while a step is running.')
            self._store.append('plan.run', actor, subject_id=plan['planId'], ref_id=str(run_id),
                               payload={'state': 'finished', 'status': status, 'finishedAt': _stamp(self._clock()),
                                        **({'error': str(error)} if error else {})})
            self._record(plan, 'plan.status', status, actor, runId=run_id,
                         error=None if error is None else str(error))
            return self.view(plan)
