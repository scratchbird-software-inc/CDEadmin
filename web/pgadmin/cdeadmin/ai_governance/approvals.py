##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""Human approval evidence, bound exactly to a plan step (docs/AI_HOST_AUTHORITY_DESIGN.md section 2.3).

A port of the page's ``AIApprovalService``. What changes by moving it here:

* The plan and the approval policy are read by the host from the stored project assets. The page names
  a plan; it never supplies one.
* The approver is the signed-in user, who must hold the permission of the risk class and must not be an AI
  principal. An AI never approves (an approval is a human authority action, so no approval command is
  listed as AI-eligible).
* Approvals are events in the append-only log (``events.py``). Whether one is revoked is derived from the
  log: it is revoked when an invalidation event names it, or when the approval epoch has moved since.
"""

from __future__ import annotations

import hashlib
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .common import GovernanceError, exact, no_raw_secrets, plain_object, platform_value, stable_json
from .events import EventStore

EVIDENCE_SCHEMA = 'cdeadmin.ai-approval-evidence.v1'
RISK_IDS = ('R0', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6')
REQUIRED_PERMISSION = {'R4': 'ai.delegate_write', 'R5': 'ai.approve_high_risk', 'R6': 'ai.approve_production'}
DEFAULT_PERMISSION = 'ai.delegate_draft'
FAILURES = ('AUTHORIZATION_DENIED', 'POLICY_DENIED', 'APPROVAL_REQUIRED', 'APPROVAL_STALE')
_BINDING_FIELDS = ('requirementId', 'stepIds', 'connectorRef', 'principalRef', 'resourceRefs', 'environment', 'riskClass')


class ApprovalFailure(GovernanceError):
    """An approval is refused; ``category`` is one of the page's failure categories."""

    def __init__(self, category: str, message: str):
        super().__init__(message)
        self.category = category


def plan_hash(plan: dict[str, Any]) -> str:
    """The reviewed content of a plan: runtime state (its status and each step's) does not revise it."""
    plain_object(plan, 'AI plan')
    no_raw_secrets(plan, 'AI plan')
    content = {key: value for key, value in plan.items() if key != 'status'}
    content['steps'] = [{key: value for key, value in step.items() if key != 'status'}
                        for step in (plan.get('steps') or [])]
    return 'sha256:' + hashlib.sha256(stable_json(content).encode('utf-8')).hexdigest()


def _strings(value, label):
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded array.' % label)
    result = [platform_value(item, '%s value' % label, 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


def normalise_binding(value) -> dict[str, Any]:
    exact(value, _BINDING_FIELDS, 'AI approval binding')
    no_raw_secrets(value, 'AI approval binding')
    risk = platform_value(value.get('riskClass'), 'AI approval risk class')
    if risk not in RISK_IDS:
        raise GovernanceError('AI approval risk class is invalid.')
    return {
        'requirementId': platform_value(value.get('requirementId'), 'AI approval requirement ID'),
        'stepIds': _strings(value.get('stepIds'), 'AI approval step IDs'),
        'connectorRef': platform_value(value.get('connectorRef'), 'AI approval connector reference'),
        'principalRef': platform_value(value.get('principalRef'), 'AI approval principal reference'),
        'resourceRefs': _strings(value.get('resourceRefs'), 'AI approval resource references'),
        'environment': platform_value(value.get('environment'), 'AI approval environment'),
        'riskClass': risk,
    }


def required_method(rule: str, provided: str | None) -> str:
    """The confirmation method a policy rule demands."""
    if rule == 'forbid':
        raise ApprovalFailure('POLICY_DENIED', 'The approval policy forbids this operation.')
    if rule in ('auto', 'review_diff', 'review'):
        return 'review'
    if rule in ('confirm_each', 'typed_confirm', 'dual_approval'):
        return rule
    if rule == 'dual_or_typed':
        if provided not in ('typed_confirm', 'dual_approval'):
            raise ApprovalFailure('APPROVAL_REQUIRED', 'R6 approval requires typed confirmation or dual approval.')
        return provided
    raise GovernanceError('Unknown AI approval policy rule.')


def assert_plan_binding(plan: dict[str, Any], target: dict[str, Any]) -> None:
    """The approval names steps the current plan declares, with exactly their resources."""
    steps_by_id = {step['stepId']: step for step in plan['steps']}
    steps = [steps_by_id.get(step_id) for step_id in target['stepIds']]
    if (any(step is None for step in steps) or target['requirementId'] not in plan['requiredApprovals']
            or target['riskClass'] not in plan['risks']
            or any(step['connectorRef'] != target['connectorRef'] for step in steps)):
        raise ApprovalFailure('APPROVAL_STALE', 'Approval target is not declared by the current plan.')
    resources = sorted({ref for step in steps for ref in step['resourceRefs']})
    if resources != sorted(target['resourceRefs']):
        raise ApprovalFailure('APPROVAL_STALE', 'Approval resources do not exactly match the selected plan steps.')


def _rule(policy: dict[str, Any], risk: str) -> str:
    return policy['riskRules'][risk]


def _binding_of(evidence: dict[str, Any]) -> dict[str, Any]:
    return {key: evidence[key] for key in _BINDING_FIELDS}


def _complete(rule: str, valid: list[dict[str, Any]]) -> bool:
    approvers = {item['approver'] for item in valid}
    if rule == 'dual_approval':
        return len(approvers) >= 2
    if rule == 'dual_or_typed':
        return any(item['confirmationMethod'] == 'typed_confirm' for item in valid) or len(approvers) >= 2
    return len(valid) >= 1


class ApprovalService:
    """Issue, read, validate and invalidate approvals. Every change is an event; nothing is edited."""

    def __init__(self, store: EventStore, *, clock: Callable[[], datetime] | None = None):
        self._store = store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.RLock()                # an issue reads the epoch and appends: do both together

    # -- the approval epoch and revocation, both derived from the log --------------------------------------------------
    def epoch(self) -> int:
        return self._store.count('approval.epoch_advanced')

    def _revoked(self, approval_id: str) -> bool:
        return bool(self._store.by_ref('approval.invalidated', approval_id))

    @staticmethod
    def _stamp(moment: datetime) -> str:
        return moment.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')

    @staticmethod
    def confirmation_phrase(plan: dict[str, Any], binding: dict[str, Any]) -> str:
        return 'CONFIRM %s %s REVISION %s' % (normalise_binding(binding)['riskClass'], plan['planId'], plan['revision'])

    @staticmethod
    def _actor(user: dict[str, Any], permission: str) -> str:
        plain_object(user, 'AI approver')
        identity = platform_value(user.get('id'), 'AI approver identity')
        if permission not in (user.get('permissions') or []):
            raise ApprovalFailure('AUTHORIZATION_DENIED', 'The current user lacks %s.' % permission)
        if user.get('isAIPrincipal') is True:
            raise ApprovalFailure('AUTHORIZATION_DENIED',
                                  'An AI/model principal cannot perform this human authority action.')
        return identity

    # -- issue -----------------------------------------------------------------------------------------------------------
    def issue(self, *, plan, approval_policy, binding, method, confirmation_text, user) -> dict[str, Any]:
        if plan['status'] != 'ready_for_approval':
            raise ApprovalFailure('APPROVAL_STALE', 'Only the current ready-for-approval plan may be approved.')
        target = normalise_binding(binding)
        rule = _rule(approval_policy, target['riskClass'])
        assert_plan_binding(plan, target)
        confirmation = required_method(rule, method)
        approver = self._actor(user, REQUIRED_PERMISSION.get(target['riskClass'], DEFAULT_PERMISSION))
        if confirmation == 'typed_confirm' and confirmation_text != self.confirmation_phrase(plan, target):
            raise ApprovalFailure('APPROVAL_REQUIRED',
                                  'The typed confirmation phrase does not match the current plan revision.')
        if confirmation != 'typed_confirm' and confirmation_text:
            raise GovernanceError('Typed confirmation text is accepted only for typed confirmation.')
        created = self._clock()
        minutes = approval_policy['expiryMinutes'].get(target['riskClass'], 30)
        with self._lock:
            from pgadmin.cdeadmin.design_store.identifiers import uuid7
            evidence = {
                'schema': EVIDENCE_SCHEMA, 'approvalId': uuid7(), 'approver': approver, 'planId': plan['planId'],
                'planRevision': plan['revision'], 'planHash': plan_hash(plan), **target,
                'createdAt': self._stamp(created), 'expiresAt': self._stamp(created + timedelta(minutes=minutes)),
                'confirmationMethod': confirmation, 'approvalEpoch': self.epoch(), 'revoked': False,
            }
            self._store.append('approval.issued', approver, subject_id=plan['planId'], ref_id=evidence['approvalId'],
                               payload={'evidence': evidence, 'rule': rule})
        return evidence

    # -- read and validate ----------------------------------------------------------------------------------------------
    def get(self, approval_id: str) -> dict[str, Any]:
        events = self._store.by_ref('approval.issued', str(approval_id))
        if not events:
            raise ApprovalFailure('APPROVAL_STALE', 'Unknown approval evidence: %s' % approval_id)
        return {**events[0]['payload']['evidence'], 'revoked': self._revoked(str(approval_id))}

    def validate(self, approval_id, *, plan, binding, approval_policy) -> dict[str, Any]:
        stored = self.get(approval_id)
        target = normalise_binding(binding)
        rule = _rule(approval_policy, target['riskClass'])
        assert_plan_binding(plan, target)
        current = (not stored['revoked'] and stored['approvalEpoch'] == self.epoch()
                   and stored['expiresAt'] >= self._stamp(self._clock())
                   and stored['planId'] == plan['planId'] and stored['planRevision'] == plan['revision']
                   and stored['planHash'] == plan_hash(plan)
                   and stable_json(target) == stable_json(_binding_of(stored)))
        if not current:
            raise ApprovalFailure('APPROVAL_STALE',
                                  'Approval evidence is expired, revoked, changed, or bound to another plan target.')
        required_method(rule, stored['confirmationMethod'])
        return stored

    def coverage(self, *, plan, requirements, approval_policy) -> dict[str, Any]:
        """Whether each requirement of the plan has enough valid approvals for its rule."""
        details = []
        for item in requirements:
            target = normalise_binding(item)
            rule = _rule(approval_policy, target['riskClass'])
            valid = []
            for event in self._store.by_subject(plan['planId'], 'approval.issued'):
                try:
                    valid.append(self.validate(event['ref_id'], plan=plan, binding=target, approval_policy=approval_policy))
                except GovernanceError:
                    continue
            details.append({'requirementId': target['requirementId'], 'rule': rule,
                            'approvalRefs': [v['approvalId'] for v in valid],
                            'distinctApprovers': len({v['approver'] for v in valid}), 'complete': _complete(rule, valid)})
        return {'complete': all(item['complete'] for item in details), 'requirements': details}

    def valid_ids(self, *, plan, binding, approval_policy) -> list[str]:
        """The ids of the approvals that are current for this binding, in the order they were given."""
        found = []
        target = normalise_binding(binding)
        for event in self._store.by_subject(plan['planId'], 'approval.issued'):
            try:
                self.validate(event['ref_id'], plan=plan, binding=target, approval_policy=approval_policy)
            except GovernanceError:
                continue
            found.append(event['ref_id'])
        return found

    # -- the authorization authority ------------------------------------------------------------------------------------
    def authority(self, operation, context, **detail) -> dict[str, Any]:
        """The ``approvalValidation`` authority of the authorization decision.

        ``operation['plan']`` is ``{'planId', 'stepId'}`` and ``operation['approvalEvidence']`` approval ids. The plan
        is the host's stored plan (``context['storedPlan']``), never one the page described; each id is looked up in the
        log, and the page's idea of what an approval says is not read at all."""
        try:
            stored_plan, policy = context.get('storedPlan'), detail['approvalPolicy']
            reference = operation.get('plan')
            if not stored_plan or not isinstance(reference, dict) or reference.get('planId') != stored_plan['planId']:
                raise ApprovalFailure('APPROVAL_STALE', 'No stored plan matches the authorization operation.')
            step = reference.get('stepId')
            if step not in {item['stepId'] for item in stored_plan['steps']}:
                raise ApprovalFailure('APPROVAL_STALE', 'The plan has no such step.')
            supplied = operation.get('approvalEvidence')
            ids = [] if supplied is None else supplied if isinstance(supplied, list) else [supplied]
            valid = []
            for approval_id in ids:
                if not isinstance(approval_id, str):
                    raise ApprovalFailure('APPROVAL_STALE', 'Approval evidence is named by its id.')
                stored = self.get(approval_id)
                if step not in stored['stepIds'] or stored['riskClass'] != operation['riskClass'] \
                        or stored['environment'] != operation['environment']:
                    raise ApprovalFailure('APPROVAL_STALE', 'Approval evidence is bound to another plan target.')
                valid.append(self.validate(approval_id, plan=stored_plan, binding=_binding_of(stored),
                                           approval_policy=policy))
            rule = _rule(policy, operation['riskClass'])
            required_method(rule, valid[0]['confirmationMethod'] if valid else None)
            if not _complete(rule, valid):
                raise ApprovalFailure('APPROVAL_REQUIRED', 'The supplied approval evidence does not satisfy this exact plan step.')
            return {'allowed': True, 'reason': '', 'evidenceRef': 'ai-approval-coverage:%s' % valid[0]['requirementId']}
        except (GovernanceError, KeyError) as error:
            return {'allowed': False, 'reason': str(error), 'evidenceRef': None}

    # -- invalidate ----------------------------------------------------------------------------------------------------
    def invalidate(self, *, plan_id=None, approval_ids=None, reason, initiator='system') -> list[str]:
        message = platform_value(reason, 'AI approval invalidation reason', 2000)
        selected = None if approval_ids is None else set(_strings(list(approval_ids), 'AI approval invalidation IDs'))
        done = []
        with self._lock:
            candidates = (self._store.by_subject(plan_id, 'approval.issued') if plan_id
                          else self._store._read('SELECT id, seq, kind, user_id, subject_id, ref_id, created_at, payload, '
                                                 'prev_hash, entry_hash FROM ai_event WHERE kind = ? ORDER BY seq',
                                                 ('approval.issued',)))
            for event in candidates:
                approval_id = event['ref_id']
                if (selected is not None and approval_id not in selected) or self._revoked(approval_id):
                    continue
                self._store.append('approval.invalidated', initiator, subject_id=event['subject_id'], ref_id=approval_id,
                                   payload={'reason': message})
                done.append(approval_id)
        return done

    def advance_epoch(self, *, reason, initiator) -> int:
        """Every approval issued before now stops being current (the emergency invalidation)."""
        message = platform_value(reason, 'AI approval epoch reason', 2000)
        with self._lock:
            self._store.append('approval.epoch_advanced', initiator, payload={'reason': message})
            return self.epoch()
