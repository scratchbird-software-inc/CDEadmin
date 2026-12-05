##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The AI authorization decision (docs/AI_HOST_AUTHORITY_DESIGN.md section 2.2).

A port of the page's ``AIAuthorizationService``: the same seventeen checks in the same order, each
recorded in a trace, stopping at the first that denies. Differences, by design:

* The profiles come from the host's stored project assets, never from the page.
* The user's permissions come from the host.
* "The command is registered, visible and enabled" becomes "the command is eligible in the host catalog
  and the user holds its permission".
* The twelve external authorities fail closed until the step that builds each one wires it in.
* An execution decision is held here, bound to the user, the command and its arguments, valid for a short
  time and **usable once**; the route behind a command asks for it with ``assert_execution_decision``.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable

from .catalog import RISKS, Catalog, default_catalog
from .common import GovernanceError, exact, no_raw_secrets, plain_object, platform_value, stable_json

AUTHORIZATION_CHECKS = (
    'emergency_state', 'agent_profile', 'model_profile', 'connector', 'ai_use_permission',
    'delegation', 'tool_exposure', 'tool_policy', 'connector_policy', 'resource_scope',
    'environment_policy', 'database_principal', 'data_egress', 'budget', 'plan', 'approval',
    'backend_authorization',
)
AUTHORITY_NAMES = (
    'emergencyState', 'modelHealth', 'connectorHealth', 'delegation', 'connectorPolicy',
    'environmentPolicy', 'databasePrecheck', 'dataEgress', 'budget', 'planValidation',
    'approvalValidation', 'backendAuthorization',
)
OPERATIONS = ('metadata_read', 'data_read', 'query_compile', 'query_explain', 'query_read',
              'query_mutation', 'project_draft', 'command', 'task')
CLASSIFICATIONS = ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED', 'REGULATED', 'SECRET_REFERENCE_ONLY')
EXPOSURE_LEVELS = ('IDENTITY_ONLY', 'METADATA_SUMMARY', 'SCHEMA', 'STATISTICS', 'SAFE_SAMPLE',
                   'FULL_ALLOWED_CONTENT')
BUDGET_FIELDS = {
    'modelInputTokens': 'maxModelInputTokens', 'modelOutputTokens': 'maxModelOutputTokens',
    'toolCallsPerTurn': 'maxToolCallsPerTurn', 'toolCallsPerPlan': 'maxToolCallsPerPlan',
    'databaseQueriesPerTurn': 'maxDatabaseQueriesPerTurn', 'databaseRowsPerQuery': 'maxDatabaseRowsPerQuery',
    'databaseBytesPerQuery': 'maxDatabaseBytesPerQuery', 'parallelTools': 'maxParallelTools',
    'runMinutes': 'maxRunMinutes', 'backgroundTasks': 'maxBackgroundTasks',
    'estimatedCostPerTurn': 'maxEstimatedCostPerTurn', 'estimatedCostPerDay': 'maxEstimatedCostPerDay',
}
DECISION_SCHEMA = 'cdeadmin.ai-authorization-decision.v1'
DEFAULT_TTL_SECONDS = 30
MAX_TTL_SECONDS = 300
MAX_LOG = 10000
_USABLE_CONNECTOR_STATES = ('ready', 'degraded')
_DATABASE_CLASSES = ('database_provider', 'scratchbird_sbsql', 'scratchbird_compatibility')


class AIAuthorizationError(GovernanceError):
    """An execution decision is missing, stale, used already or does not match."""


def fail_closed_authorities() -> dict[str, Callable]:
    """Every external authority denies until the step that builds it supplies one."""
    def make(name):
        def deny(operation, context, **detail):
            return {'allowed': False, 'reason': 'No %s authority is configured on the host.' % name,
                    'evidenceRef': None}
        return deny
    return {name: make(name) for name in AUTHORITY_NAMES}


class Authorities:
    """The twelve external authorities: ``authority(operation, context, **detail)`` -> ``{allowed, reason, evidenceRef}``."""

    def __init__(self, supplied: dict[str, Callable] | None = None):
        table = fail_closed_authorities()
        for name, function in (supplied or {}).items():
            if name not in table:
                raise GovernanceError('Unknown AI authority %s.' % name)
            if not callable(function):
                raise GovernanceError('AI authority %s must be callable.' % name)
            table[name] = function
        self._table = table

    def ask(self, name: str, operation, context, **detail) -> dict[str, Any]:
        result = plain_object(self._table[name](operation, context, **detail), 'AI %s authority result' % name)
        exact(result, ('allowed', 'reason', 'evidenceRef'), 'AI %s authority result' % name)
        if not isinstance(result.get('allowed'), bool):
            raise GovernanceError('AI %s authority must decide explicitly.' % name)
        evidence = result.get('evidenceRef')
        return {'allowed': result['allowed'], 'reason': str(result.get('reason') or ''),
                'evidenceRef': None if evidence is None else platform_value(evidence, 'AI evidence reference', 2048)}


class DecisionLog:
    """Every decision, allowed or denied, appended and never changed.

    Interim: held in memory and bounded. The append-only local datastore of owner decision 2 replaces it
    in the approvals step; the ``append`` contract does not change."""

    def __init__(self, limit: int = MAX_LOG):
        self._records: deque = deque(maxlen=limit)
        self._lock = threading.Lock()

    def append(self, record: dict[str, Any]) -> None:
        with self._lock:
            self._records.append(record)

    def records(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._records)


class DecisionLedger:
    """Execution decisions awaiting their one use (shared state, so every access holds the lock)."""

    def __init__(self, clock: Callable[[], float] = time.time):
        self._clock = clock
        self._held: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def hold(self, decision_id, user_id, command_id, arguments, checks, ttl_seconds):
        now = self._clock()
        with self._lock:
            for key in [k for k, v in self._held.items() if v['expires'] < now]:
                del self._held[key]
            self._held[decision_id] = {
                'user': str(user_id), 'command': command_id, 'arguments': stable_json(arguments),
                'checks': checks, 'expires': now + ttl_seconds,
            }

    def clear(self) -> int:
        """Void every decision held (an emergency stop or a forced reauthorization)."""
        with self._lock:
            count = len(self._held)
            self._held.clear()
            return count

    def take(self, decision_id, user_id, command_id, arguments):
        """Consume the decision, or say why it cannot be used. A decision is used at most once."""
        with self._lock:
            held = self._held.pop(str(decision_id), None)
        problem = None
        if held is None:
            problem = 'unknown, expired or used already'
        elif held['expires'] < self._clock():
            problem = 'expired'
        elif held['user'] != str(user_id):
            problem = 'issued to another user'
        elif held['command'] != command_id:
            problem = 'issued for another command'
        elif held['arguments'] != stable_json(arguments):
            problem = 'issued for other arguments'
        elif held['checks'] != len(AUTHORIZATION_CHECKS):
            problem = 'not a complete final decision'
        if problem:
            raise AIAuthorizationError('A current final AI execution authorization is required (%s).' % problem)
        return True


def _risk_index(risk: str) -> int:
    if risk not in RISKS:
        raise GovernanceError('AI operation risk class is invalid.')
    return RISKS.index(risk)


def _permissions_for_risk(risk: str) -> list[str]:
    if risk in ('R0', 'R1'):
        return ['ai.delegate_read']
    if risk in ('R2', 'R3'):
        return ['ai.delegate_draft']
    if risk == 'R4':
        return ['ai.delegate_write']
    if risk == 'R5':
        return ['ai.delegate_write', 'ai.approve_high_risk']
    if risk == 'R6':
        return ['ai.delegate_write', 'ai.approve_production']
    return []


def _strings(value, label):
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded array.' % label)
    result = [platform_value(item, '%s value' % label, 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


_ASSET_FOR = {
    'agentProfile': 'cdeadmin.ai_interface.agent_profile.v1',
    'modelProfile': 'cdeadmin.ai_interface.model_profile.v1',
    'connectorProfile': 'cdeadmin.ai_interface.connector_profile.v1',
    'toolPolicy': 'cdeadmin.ai_interface.tool_policy.v1',
    'dataPolicy': 'cdeadmin.ai_interface.data_policy.v1',
    'budgetPolicy': 'cdeadmin.ai_interface.budget_policy.v1',
    'approvalPolicy': 'cdeadmin.ai_interface.approval_policy.v1',
}


def _validated(kind: str, value) -> dict[str, Any]:
    """A profile checked against its contract by the host's asset validators (the same ones used on save)."""
    from pgadmin.cdeadmin.workspace.ai_interface_assets import (
        AIInterfaceAssetValidationError, validate_ai_interface_asset,
    )
    plain_object(value, 'AI %s' % kind)
    try:
        asset = _ASSET_FOR[kind]
        return validate_ai_interface_asset(asset, asset, 1, value)
    except AIInterfaceAssetValidationError as error:
        raise GovernanceError('AI %s is invalid: %s.' % (kind, error)) from error


def normalise_operation(value) -> dict[str, Any]:
    fields = ('operationId', 'commandId', 'operationKind', 'resourceRefs', 'accessSurfaceRefs', 'environment',
              'modelVisibleContent', 'estimatedBudget', 'normalizedArguments', 'riskClass', 'plan',
              'approvalEvidence', 'phase')
    exact(value, fields, 'AI authorization operation')
    no_raw_secrets(value, 'AI authorization operation')
    kind = platform_value(value.get('operationKind'), 'AI operation kind')
    if kind not in OPERATIONS:
        raise GovernanceError('AI operation kind is invalid.')
    if value.get('phase') not in ('plan', 'execute'):
        raise GovernanceError('AI authorization phase is invalid.')
    risk = platform_value(value.get('riskClass'), 'AI operation risk class')
    _risk_index(risk)
    return {
        'operationId': platform_value(value.get('operationId'), 'AI operation ID'),
        'commandId': platform_value(value.get('commandId'), 'AI command ID'),
        'operationKind': kind,
        'resourceRefs': _strings(value.get('resourceRefs') or [], 'AI operation resources'),
        'accessSurfaceRefs': _strings(value.get('accessSurfaceRefs') or [], 'AI operation access surfaces'),
        'environment': platform_value(value.get('environment'), 'AI operation environment'),
        'modelVisibleContent': value.get('modelVisibleContent'),
        'estimatedBudget': dict(plain_object(value.get('estimatedBudget') or {}, 'AI estimated budget')),
        'normalizedArguments': dict(plain_object(value.get('normalizedArguments'), 'AI normalized arguments')),
        'riskClass': risk, 'plan': value.get('plan'), 'approvalEvidence': value.get('approvalEvidence'),
        'phase': value['phase'],
    }


def _content_allowed(content, policy) -> bool:
    if content is None:
        return True
    exact(content, ('classification', 'exposureLevel', 'remote', 'containsSamples', 'containsSource',
                    'sampleRows', 'textCharacters'), 'AI model-visible content')
    classification = platform_value(content.get('classification'), 'AI content classification')
    exposure = platform_value(content.get('exposureLevel'), 'AI content exposure')
    if classification not in CLASSIFICATIONS or exposure not in EXPOSURE_LEVELS:
        return False
    if CLASSIFICATIONS.index(classification) > CLASSIFICATIONS.index(policy['maxClassification']):
        return False
    if EXPOSURE_LEVELS.index(exposure) > EXPOSURE_LEVELS.index(policy['defaultExposureLevel']):
        return False
    if content.get('remote') is True and content.get('containsSamples') is True and not policy['allowRemoteSamples']:
        return False
    if content.get('remote') is True and content.get('containsSource') is True and not policy['allowRemoteSource']:
        return False
    rows, characters = content.get('sampleRows'), content.get('textCharacters')
    if not _whole(rows) or rows < 0 or rows > policy['maxSampleRows']:
        return False
    return _whole(characters) and 0 <= characters <= policy['maxTextCharacters']


def _whole(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _budget_allowed(usage, policy) -> bool:
    unknown = [key for key in usage if key not in BUDGET_FIELDS]
    if unknown:
        raise GovernanceError('AI estimated budget contains unsupported field %s.' % unknown[0])
    for usage_field, policy_field in BUDGET_FIELDS.items():
        limit, amount = policy.get(policy_field), usage.get(usage_field, 0)
        if isinstance(amount, bool) or not isinstance(amount, (int, float)) or amount != amount or amount < 0:
            return False
        if limit is not None and amount > limit:
            return False
    return True


def _now_text(clock) -> str:
    return datetime.fromtimestamp(clock(), timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')


class AIAuthorization:
    """Decides one AI operation. ``context`` carries ``user`` (``id``, ``permissions``) and the seven loaded profiles."""

    PROFILE_KINDS = ('agentProfile', 'modelProfile', 'connectorProfile', 'toolPolicy', 'dataPolicy',
                     'budgetPolicy', 'approvalPolicy')

    def __init__(self, *, catalog: Catalog | None = None, authorities: Authorities | None = None,
                 ledger: DecisionLedger | None = None, log: DecisionLog | None = None,
                 clock: Callable[[], float] = time.time, ttl_seconds: int = DEFAULT_TTL_SECONDS,
                 new_id: Callable[[], str] | None = None):
        if not isinstance(ttl_seconds, int) or isinstance(ttl_seconds, bool) or not 1 <= ttl_seconds <= MAX_TTL_SECONDS:
            raise GovernanceError('AI execution-decision TTL must be from 1 to %d seconds.' % MAX_TTL_SECONDS)
        if new_id is None:
            from pgadmin.cdeadmin.design_store.identifiers import uuid7
            new_id = uuid7
        self.catalog = catalog or default_catalog()
        self.authorities = authorities or Authorities()
        self.ledger = ledger or DecisionLedger(clock)
        self.log = log or DecisionLog()
        self._clock, self._ttl, self._new_id = clock, ttl_seconds, new_id

    def evaluate(self, operation_input, context) -> dict[str, Any]:
        operation = normalise_operation(operation_input)
        user = plain_object(context.get('user'), 'AI authorization user')
        permissions = set(user.get('permissions') or [])
        profiles = {name: _validated(name, context.get(name)) for name in self.PROFILE_KINDS}
        agent, model, connector = profiles['agentProfile'], profiles['modelProfile'], profiles['connectorProfile']
        tool_policy, data_policy = profiles['toolPolicy'], profiles['dataPolicy']
        budget_policy, approval_policy = profiles['budgetPolicy'], profiles['approvalPolicy']
        trace: list[dict[str, Any]] = []

        def decide(name, allowed, reason='', evidence=None):
            trace.append({'name': name, 'allowed': bool(allowed), 'reason': reason, 'evidenceRef': evidence})
            return bool(allowed)

        def external(name, authority, **detail):
            result = self.authorities.ask(authority, operation, context, **detail)
            return decide(name, result['allowed'], result['reason'], result['evidenceRef'])

        def finish(allowed, risk=None):
            decision = {'schema': DECISION_SCHEMA, 'decisionId': self._new_id(),
                        'operationId': operation['operationId'], 'commandId': operation['commandId'],
                        'phase': operation['phase'], 'allowed': allowed, 'completedChecks': list(trace),
                        'deniedAt': None if allowed else trace[-1]['name'],
                        'reason': '' if allowed else trace[-1]['reason'], 'decidedAt': _now_text(self._clock)}
            if allowed:
                decision['riskClass'] = risk
                if operation['phase'] == 'execute':
                    self.ledger.hold(decision['decisionId'], user.get('id'), operation['commandId'],
                                     operation['normalizedArguments'], len(trace), self._ttl)
            self.log.append({'user': str(user.get('id')), 'decision': dict(decision)})
            return decision

        deny = lambda: finish(False)  # noqa: E731
        risk = operation['riskClass']

        if not external('emergency_state', 'emergencyState'):
            return deny()
        if not decide('agent_profile', agent['enabled'], '' if agent['enabled'] else 'Agent profile is disabled.'):
            return deny()
        if not model['enabled']:
            decide('model_profile', False, 'Model profile is disabled.')
            return deny()
        if not external('model_profile', 'modelHealth', model=model):
            return deny()
        usable = connector['enabled'] and connector['state'] in _USABLE_CONNECTOR_STATES
        if not usable:
            decide('connector', False, 'Connector is disabled or unusable.')
            return deny()
        if not external('connector', 'connectorHealth', connector=connector):
            return deny()
        if not decide('ai_use_permission', 'ai.use' in permissions, 'The user lacks ai.use.'):
            return deny()
        needed = _permissions_for_risk(risk)
        if risk == 'R7' or not all(item in permissions for item in needed):
            decide('delegation', False, 'Raw-secret operations cannot be delegated.' if risk == 'R7'
                   else 'Delegation permission is absent.')
            return deny()
        if not external('delegation', 'delegation', agent=agent, connector=connector, risk=risk):
            return deny()

        command, why = self.catalog.resolve(operation['commandId'])
        if command is None:
            decide('tool_exposure', False, 'Command is not available to an AI: %s' % why)
            return deny()
        has_permission = command['permission'] in permissions
        valid_exposure = (has_permission and command['exposure'] != 'hidden' and command['risk'] == risk
                          and risk != 'R7'
                          and not (command['exposure'] == 'read_only' and _risk_index(risk) > 1)
                          and not (command['exposure'] == 'draft_only' and _risk_index(risk) > 2))
        if not has_permission:
            why_not = 'The user lacks %s.' % command['permission']
        elif command['risk'] != risk:
            why_not = ('The operation is risk %s, but %s covers only %s and no AI command covers a higher risk.'
                       % (risk, command['id'], command['risk']))
        else:
            why_not = 'Command is not safely AI-exposed.'
        if not decide('tool_exposure', valid_exposure, why_not):
            return deny()
        tool_allowed = (command['id'] not in tool_policy['deniedCommandIds']
                        and (command['id'] in tool_policy['commandIds'] or command['moduleId'] in tool_policy['moduleIds'])
                        and (operation['operationKind'] != 'project_draft' or tool_policy['allowProjectDrafts'])
                        and (not command['createsTask'] or tool_policy['allowBackgroundTasks']))
        if not decide('tool_policy', tool_allowed, 'Agent tool policy denies this command.'):
            return deny()
        if not external('connector_policy', 'connectorPolicy', connector=connector, command=command, risk=risk):
            return deny()
        in_scope = all(item in connector['resourceScopeRefs'] for item in operation['resourceRefs'])
        cross_safe = (len(operation['accessSurfaceRefs']) < 2
                      or (connector['connectorClass'] == 'scratchbird_sbsql'
                          and data_policy['queryPolicy']['allowCrossSurface']))
        if not decide('resource_scope', in_scope and cross_safe,
                      'Cross-surface access is not authorized through native SBsql.' if in_scope
                      else 'A target resource is outside connector scope.'):
            return deny()
        if not external('environment_policy', 'environmentPolicy', connector=connector, command=command, risk=risk):
            return deny()
        if not external('database_principal', 'databasePrecheck', connector=connector, command=command, risk=risk):
            return deny()
        if not _content_allowed(operation['modelVisibleContent'], data_policy):
            decide('data_egress', False, 'Model-visible content exceeds the data policy.')
            return deny()
        if not external('data_egress', 'dataEgress', model=model, dataPolicy=data_policy):
            return deny()
        if not _budget_allowed(operation['estimatedBudget'], budget_policy):
            decide('budget', False, 'Operation exceeds its configured budget.')
            return deny()
        if not external('budget', 'budget', budgetPolicy=budget_policy):
            return deny()
        if not external('plan', 'planValidation', plan=operation['plan'], command=command, risk=risk):
            return deny()
        rule = approval_policy['riskRules'].get(risk)
        automatic = (risk in ('R0', 'R1') and rule == 'auto'
                     and _risk_index(risk) <= _risk_index(tool_policy['maxAutomaticRisk']))
        if not automatic and operation['approvalEvidence'] is None:
            decide('approval', False, 'Approval is required by %s policy.' % risk)
            return deny()
        if not automatic and not external('approval', 'approvalValidation', approvalPolicy=approval_policy,
                                          approvalRule=rule, command=command, risk=risk):
            return deny()
        if automatic:
            decide('approval', True, 'Automatic approval is allowed by bounded low-risk policy.')
        if operation['phase'] == 'execute':
            if not external('backend_authorization', 'backendAuthorization', connector=connector,
                            command=command, risk=risk):
                return deny()
        else:
            decide('backend_authorization', True, 'Deferred until final execution.')
        return finish(True, risk)

    def assert_execution_decision(self, decision_id, user_id, command_id, normalized_arguments) -> bool:
        """Called by the route that runs a command: consumes the decision or refuses."""
        return self.ledger.take(decision_id, user_id, command_id, normalized_arguments)
