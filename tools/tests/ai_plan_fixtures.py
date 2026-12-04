##########################################################################
# Shared fixtures for the AI plan lifecycle tests: one plan with a read, a mutation that depends on it, and a
# failure-only recovery step, plus a step validator that answers the way a connector would.
##########################################################################

from __future__ import annotations

import copy
from datetime import timedelta

from test_cdeadmin_ai_interface_assets import fixtures

CONNECTOR = {'connectorId': 'connector-main', 'revision': 2, 'principalBinding': 'cdeadmin-ai'}
BUDGETS = {
    'modelInputTokens': 100, 'modelOutputTokens': 100, 'toolCallsPerTurn': 2, 'toolCallsPerPlan': 3,
    'databaseQueriesPerTurn': 2, 'databaseRowsPerQuery': 10, 'databaseBytesPerQuery': 1000, 'parallelTools': 1,
    'runMinutes': 5, 'backgroundTasks': 0, 'estimatedCostPerTurn': 0.5, 'estimatedCostPerDay': None,
}


def step(step_id, kind, command, arguments, *, connector='connector-main', resources=('resource:orders',)):
    return {'stepId': step_id, 'kind': kind, 'status': 'pending', 'commandId': command, 'connectorRef': connector,
            'resourceRefs': list(resources), 'assetRefs': [], 'arguments': arguments}


def effect(effect_id, step_id, effect_class, resources=('resource:orders',)):
    return {'effectId': effect_id, 'stepId': step_id, 'effectClass': effect_class, 'description': effect_id,
            'resourceRefs': list(resources), 'reversible': False}


def plan(**override):
    value = {
        'schemaVersion': 1, 'planId': 'plan-main', 'revision': 1, 'baseContextRevision': 'context:7',
        'agentProfileRef': 'agent-main', 'modelProfileSnapshot': {'profileId': 'model-main', 'revision': 3},
        'connectorSnapshots': [copy.deepcopy(CONNECTOR)],
        'steps': [
            step('step-read', 'READ_METADATA', 'metadata.read', {'includeColumns': True}),
            step('step-write', 'EXECUTE_QUERY', 'ai.query.execute_mutation', {'sql': 'update t set a = 1'}),
            step('step-undo', 'VALIDATE', None, {}, connector=None, resources=()),
        ],
        'dependencies': [{'stepId': 'step-write', 'dependsOnStepIds': ['step-read']}],
        'expectedEffects': [effect('effect-read', 'step-read', 'READ_RESULT'),
                            effect('effect-write', 'step-write', 'DATABASE_MUTATION'),
                            effect('effect-undo', 'step-undo', 'CONTROL_ONLY', resources=())],
        'risks': ['R0', 'R4'], 'requiredApprovals': ['req-1'], 'validationChecks': ['check-read', 'check-write', 'check:estimated-budgets'],
        'rollbackOrRecovery': [{'recoveryId': 'undo', 'triggerStepId': 'step-write', 'recoveryStepId': 'step-undo',
                                'mode': 'AUTOMATIC_ON_FAILURE', 'description': 'Check state after failure'}],
        'estimatedBudgets': copy.deepcopy(BUDGETS), 'status': 'draft',
    }
    value.update(override)
    return value


def binding(**override):
    base = {'requirementId': 'req-1', 'stepIds': ['step-write'], 'connectorRef': 'connector-main',
            'principalRef': 'cdeadmin-ai', 'resourceRefs': ['resource:orders'], 'environment': 'dev', 'riskClass': 'R4'}
    base.update(override)
    return base


def prepared(plan_value, step_value, risk, clock, kind, hours=1):
    return {'preparedId': 'prep-' + step_value['stepId'], 'connectorSnapshot': copy.deepcopy(plan_value['connectorSnapshots'][0]),
            'operationKind': kind, 'canonicalResourceRefs': list(step_value['resourceRefs']), 'accessSurfaceRefs': [],
            'normalizedArguments': copy.deepcopy(step_value['arguments']), 'nativeCompiledArtifact': None,
            'riskClass': risk, 'estimatedEffects': [e for e in copy.deepcopy(plan_value['expectedEffects'])
                                                    if e['stepId'] == step_value['stepId']],
            'budgets': {}, 'validation': [], 'expiresAt': (clock() + timedelta(hours=hours)).isoformat()}


class Validator:
    """What a connector's step validation would answer for the plan above; ``tweak`` changes one answer."""

    def __init__(self, clock, tweak=None):
        self.clock, self.tweak, self.calls = clock, tweak or {}, []

    def __call__(self, step_value, plan_value, context):
        self.calls.append(step_value['stepId'])
        sid = step_value['stepId']
        if sid == 'step-read':
            answer = {'valid': True, 'checkId': 'check-read', 'reason': '', 'evidenceRef': 'evidence:read',
                      'riskClass': 'R0', 'approvalRequired': False, 'approvalBinding': None,
                      'preparedOperation': prepared(plan_value, step_value, 'R0', self.clock, 'metadata_read'),
                      'retry': {'kind': 'read', 'providerReadIdempotent': True}}
        elif sid == 'step-write':
            answer = {'valid': True, 'checkId': 'check-write', 'reason': '', 'evidenceRef': 'evidence:write',
                      'riskClass': 'R4', 'approvalRequired': True, 'approvalBinding': binding(),
                      'preparedOperation': prepared(plan_value, step_value, 'R4', self.clock, 'query_mutation'),
                      'retry': {}}
        else:
            answer = {'valid': True, 'checkId': 'check-read', 'reason': '', 'evidenceRef': None, 'riskClass': 'R0',
                      'approvalRequired': False, 'approvalBinding': None, 'preparedOperation': None, 'retry': {}}
        answer.update(self.tweak.get(sid, {}))
        failure = answer.pop('raise', None)
        if failure is not None:
            raise failure
        return answer


def approval_policy(**rules):
    value = copy.deepcopy(fixtures()['AIApprovalPolicy'])
    value['riskRules'].update(rules)
    return value


def budget_policy(**limits):
    value = copy.deepcopy(fixtures()['AIBudgetPolicy'])
    value.update(limits)
    return value
