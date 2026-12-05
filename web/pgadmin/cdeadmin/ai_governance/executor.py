##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The host runs the plan (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.5; owner decision 5, 4 December 2026).

The browser used to run each step and report what happened. Now the host does both: it takes a run that the lifecycle's gate
has started, and for each step in dependency order it

1. marks the step running (the lifecycle checks the order),
2. asks the **authorization decision** (seventeen checks) for the execute phase, with the approvals it finds in its own log,
3. consumes the **single-use execution decision** immediately before the connector runs the prepared operation, so a step
   cannot run twice and cannot run without a decision for exactly those arguments,
4. records the step's outcome itself, from what it observed.

A failed step stops the run: later steps are skipped, an *automatic* recovery step runs, a manual one is left for a person. A
cancel, an emergency stop or a lock the run did not choose to survive cancels the current statement and ends the run.

The run is a thread of this process; losing the page does not cancel it. It needs the live connection services, so it works
only while the user's store is unlocked unless a connection's own session survives (see the design note).
"""

from __future__ import annotations

import contextlib
import threading
import time
from typing import Any, Callable

from .common import GovernanceError
from .plan_contract import ordered_plan_step_ids
from .plans import PlanLifecycle

CONTROL_KINDS = ('VALIDATE', 'REQUEST_APPROVAL')
RESULT_SECONDS = 900
MAX_RESULTS = 200


class StepFailed(GovernanceError):
    """A step did not run or did not complete; the message says why and carries no data."""


class RunResults:
    """What a run's steps returned, held in memory for a short time for the person who started the run.

    Interim: the page's result-handle service (slices and statistics for a model) is ported in 4e."""

    def __init__(self, clock: Callable[[], float] = time.monotonic, ttl: float = RESULT_SECONDS):
        self._clock, self._ttl = clock, ttl
        self._items: dict[tuple[str, str], dict[str, Any]] = {}
        self._lock = threading.Lock()

    def put(self, run_id: str, step_id: str, user_id, value: dict[str, Any]) -> None:
        with self._lock:
            now = self._clock()
            for key in [k for k, v in self._items.items() if v['expires'] < now]:
                del self._items[key]
            while len(self._items) >= MAX_RESULTS:
                del self._items[min(self._items, key=lambda k: self._items[k]['expires'])]
            self._items[(run_id, step_id)] = {'user': str(user_id), 'value': value, 'expires': now + self._ttl}

    def get(self, run_id: str, step_id: str, user_id) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get((run_id, step_id))
            if item is None or item['expires'] < self._clock() or item['user'] != str(user_id):
                return None
            return item['value']


class PlanExecutor:
    def __init__(self, *, lifecycle: PlanLifecycle, approvals, authorization, connectors, registry, results: RunResults,
                 clock: Callable[[], float] = time.monotonic, app_context: Callable[[], Any] | None = None):
        self._lifecycle, self._approvals, self._authorization = lifecycle, approvals, authorization
        self._connectors, self._registry, self._results, self._clock = connectors, registry, results, clock
        self._app_context = app_context or contextlib.nullcontext

    def start(self, *, plan: dict[str, Any], run_id: str, user: dict[str, Any], contexts: dict[str, dict[str, Any]],
              approval_policy: dict[str, Any], budget_policy: dict[str, Any],
              continue_while_locked: bool = False) -> threading.Thread:
        """Run the plan's steps in a thread of this process. ``contexts`` maps a connector id to the profiles and the user
        its authorization decision needs, loaded by the host before the thread starts (it reads no store of its own)."""
        cancel = threading.Event()
        current: dict[str, Any] = {'connector': None, 'prepared': None}
        lock = threading.Lock()

        def cancel_run(reason: str) -> None:
            cancel.set()
            with lock:
                connector, prepared = current['connector'], current['prepared']
            if connector and prepared:
                try:
                    self._connectors.cancel(connector, prepared)
                except Exception:  # noqa: BLE001 - the run still ends; the statement may already be over
                    pass

        scope = [plan['planId'], *sorted({s['connectorRef'] for s in plan['steps'] if s.get('connectorRef')})]
        unregister = self._registry.register(run_id, cancel_run, scope, continue_while_locked=continue_while_locked)

        def body() -> None:
            try:
                with self._app_context():
                    self._run(plan, run_id, user, contexts, approval_policy, budget_policy, cancel, current, lock)
            finally:
                unregister()
        thread = threading.Thread(target=body, name='ai-run-%s' % run_id[:8], daemon=True)
        thread.start()
        return thread

    # -- the run ------------------------------------------------------------------------------------------------------------
    def _mark(self, plan, run_id, step_id, status, user, outcome=None):
        try:
            self._lifecycle.mark_step(plan, run_id, step_id, status, user=user, outcome=outcome)
        except GovernanceError:
            pass                                                   # a step state the lifecycle will not allow is left as it was

    def _run(self, plan, run_id, user, contexts, approval_policy, budget_policy, cancel, current, lock) -> None:
        validations = {v['stepId']: v for v in (self._lifecycle._validated_payload(plan) or {}).get('validations', [])}
        order = ordered_plan_step_ids(plan)
        recovery = {m['recoveryStepId']: m for m in plan['rollbackOrRecovery']}
        by_id = {s['stepId']: s for s in plan['steps']}
        started, calls = self._clock(), 0
        limit_calls = budget_policy.get('maxToolCallsPerPlan')
        limit_minutes = budget_policy.get('maxRunMinutes')
        failure: tuple[str, str] | None = None
        status, error = 'succeeded', None
        for position, step_id in enumerate(order):
            if cancel.is_set() or failure is not None:
                self._mark(plan, run_id, step_id, 'skipped', user)
                continue
            step = by_id[step_id]
            try:
                self._lifecycle.mark_step(plan, run_id, step_id, 'running', user=user)         # the lifecycle checks the order
                if limit_minutes is not None and (self._clock() - started) > limit_minutes * 60:
                    raise StepFailed('The run passed its time limit.')
                if step['kind'] not in CONTROL_KINDS:
                    if limit_calls is not None and calls + 1 > limit_calls:
                        raise StepFailed('The run reached its tool-call limit.')
                    calls += 1
                outcome = self._step(plan, run_id, step, validations.get(step_id), user, contexts, approval_policy, current, lock)
                self._mark(plan, run_id, step_id, 'succeeded', user, outcome)
            except Exception as problem:  # noqa: BLE001 - whatever stopped the step, record it and stop the run
                text = str(problem) if isinstance(problem, GovernanceError) else type(problem).__name__
                self._mark(plan, run_id, step_id, 'cancelled' if cancel.is_set() else 'failed', user, {'error': text})
                if not cancel.is_set():
                    failure = (step_id, text)
            finally:
                with lock:
                    current['connector'] = current['prepared'] = None
        if failure is not None:
            status, error = 'failed', failure[1]
            for mapping in plan['rollbackOrRecovery']:
                if mapping['triggerStepId'] != failure[0]:
                    continue
                recovery_step = by_id[mapping['recoveryStepId']]
                if mapping['mode'] == 'MANUAL' or cancel.is_set():
                    self._mark(plan, run_id, recovery_step['stepId'], 'skipped', user)
                    continue
                try:
                    self._lifecycle.mark_step(plan, run_id, recovery_step['stepId'], 'running', user=user)
                    outcome = self._step(plan, run_id, recovery_step, validations.get(recovery_step['stepId']), user, contexts,
                                         approval_policy, current, lock)
                    self._mark(plan, run_id, recovery_step['stepId'], 'succeeded', user, outcome)
                except Exception as problem:  # noqa: BLE001
                    self._mark(plan, run_id, recovery_step['stepId'], 'failed', user,
                               {'error': str(problem) if isinstance(problem, GovernanceError) else type(problem).__name__})
        elif cancel.is_set():
            status, error = 'cancelled', 'The run was cancelled.'
        for step_id in recovery:                                   # recovery steps nothing triggered did not run
            if step_id not in self._lifecycle.step_states(run_id):
                self._mark(plan, run_id, step_id, 'skipped', user)
        try:
            self._lifecycle.finish_run(plan, run_id, status, user=user, error=error)
        except GovernanceError:
            pass

    def _step(self, plan, run_id, step, validation, user, contexts, approval_policy, current, lock) -> dict[str, Any]:
        if step['kind'] in CONTROL_KINDS:
            return {'control': True}
        if not validation or not validation['valid'] or validation.get('preparedOperation') is None:
            raise StepFailed('The step has no current successful validation.')
        connector_id = step['connectorRef']
        context = contexts.get(connector_id)
        if context is None:
            raise StepFailed('The step has no authorization context for its connector.')
        prepared = validation['preparedOperation']
        binding = validation['approvalBinding']
        approval_ids: list[str] = []
        if validation['approvalRequired']:
            approval_ids = self._approvals.valid_ids(plan={**plan, 'status': 'approved'}, binding=binding,
                                                     approval_policy=approval_policy)
        operation = {
            'operationId': step['stepId'], 'commandId': step['commandId'], 'operationKind': prepared['operationKind'],
            'resourceRefs': list(step['resourceRefs']), 'accessSurfaceRefs': [],
            'environment': binding['environment'] if binding else 'explicit', 'modelVisibleContent': None,
            'estimatedBudget': {}, 'normalizedArguments': step['arguments'], 'riskClass': prepared['riskClass'],
            'plan': {'planId': plan['planId'], 'stepId': step['stepId']}, 'approvalEvidence': approval_ids or None,
            'phase': 'execute'}
        decision = self._authorization.evaluate(operation, context)
        if not decision['allowed']:
            raise StepFailed('Not authorized (%s): %s' % (decision['deniedAt'], decision['reason']))
        # Consumed immediately before the connector runs it: one decision, one execution, for exactly these arguments.
        self._authorization.assert_execution_decision(decision['decisionId'], user['id'], step['commandId'], step['arguments'])
        with lock:
            current['connector'], current['prepared'] = connector_id, prepared['preparedId']
        result = self._connectors.execute(connector_id, prepared['preparedId'], {'approvalId': approval_ids[0]} if approval_ids else None)
        self._results.put(run_id, step['stepId'], user['id'], result)
        value = result.get('value') or {}
        return {'decisionId': decision['decisionId'], 'resultType': result.get('resultType'),
                'rows': len(value.get('rows', [])) if isinstance(value, dict) else None,
                'rowcount': value.get('rowcount') if isinstance(value, dict) else None,
                'truncated': bool(value.get('truncated')) if isinstance(value, dict) else False}
