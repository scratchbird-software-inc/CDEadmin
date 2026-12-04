##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The AI plan contract (a port of ``validateAIPlan`` in the page's ``AIAssetContracts.js``).

The host's save-time validator (``workspace/ai_interface_assets.py``) checked less than the page did: no
dependencies, expected effects, recovery mapping or estimated budgets. A plan is the thing an approval and an
execution are judged against, so the host's contract is now the page's, rule for rule.
"""

from __future__ import annotations

from typing import Any

from .common import GovernanceError, exact, no_raw_secrets, plain_object, platform_value

PLAN_STATES = ('draft', 'validating', 'invalid', 'ready_for_approval', 'approved', 'running', 'succeeded', 'failed',
               'cancelled', 'stale')
STEP_KINDS = ('READ_METADATA', 'READ_DATA', 'COMPILE_QUERY', 'EXECUTE_QUERY', 'CREATE_ASSET_DRAFT', 'EDIT_ASSET',
              'INVOKE_COMMAND', 'START_TASK', 'WAIT_TASK', 'VALIDATE', 'REQUEST_APPROVAL')
STEP_STATES = ('pending', 'validated', 'approval_required', 'running', 'succeeded', 'failed', 'skipped', 'cancelled')
EFFECT_CLASSES = ('READ_RESULT', 'QUERY_ARTIFACT', 'PROJECT_DRAFT', 'DATABASE_MUTATION', 'BACKGROUND_TASK',
                  'CONTROL_ONLY', 'EXTERNAL_SIDE_EFFECT')
RECOVERY_MODES = ('MANUAL', 'AUTOMATIC_ON_FAILURE')
BUDGET_FIELDS = ('modelInputTokens', 'modelOutputTokens', 'toolCallsPerTurn', 'toolCallsPerPlan',
                 'databaseQueriesPerTurn', 'databaseRowsPerQuery', 'databaseBytesPerQuery', 'parallelTools',
                 'runMinutes', 'backgroundTasks', 'estimatedCostPerTurn', 'estimatedCostPerDay')
STEP_EFFECT_CLASSES = {
    'READ_METADATA': ('READ_RESULT',), 'READ_DATA': ('READ_RESULT',), 'COMPILE_QUERY': ('QUERY_ARTIFACT',),
    'EXECUTE_QUERY': ('READ_RESULT', 'DATABASE_MUTATION', 'EXTERNAL_SIDE_EFFECT'),
    'CREATE_ASSET_DRAFT': ('PROJECT_DRAFT',), 'EDIT_ASSET': ('PROJECT_DRAFT',),
    'INVOKE_COMMAND': ('READ_RESULT', 'PROJECT_DRAFT', 'DATABASE_MUTATION', 'BACKGROUND_TASK', 'CONTROL_ONLY',
                       'EXTERNAL_SIDE_EFFECT'),
    'START_TASK': ('BACKGROUND_TASK',), 'WAIT_TASK': ('BACKGROUND_TASK',), 'VALIDATE': ('CONTROL_ONLY',),
    'REQUEST_APPROVAL': ('CONTROL_ONLY',),
}


def _strings(value, label):
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded array.' % label)
    result = [platform_value(item, '%s value' % label, 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


def _object(value, label):
    plain_object(value, label)
    no_raw_secrets(value, label)
    return value


def _optional_text(value, label, maximum=256):
    return None if value in (None, '') else platform_value(value, label, maximum)


def _whole(value, label, minimum=0, optional=False):
    if optional and value is None:
        return None
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise GovernanceError('%s must be an integer of at least %d.' % (label, minimum))
    return value


def _number(value, label, optional=False):
    if optional and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value < 0:
        raise GovernanceError('%s must be a finite number of at least 0.' % label)
    return value


def _choice(value, choices, label):
    if value not in choices:
        raise GovernanceError('%s is invalid.' % label)
    return value


def _step(value) -> dict[str, Any]:
    _object(value, 'AI plan step')
    exact(value, ('stepId', 'kind', 'status', 'commandId', 'connectorRef', 'resourceRefs', 'assetRefs', 'arguments'),
          'AI plan step')
    return {
        'stepId': platform_value(value.get('stepId'), 'AI plan step ID', 256),
        'kind': _choice(value.get('kind'), STEP_KINDS, 'AI plan step kind'),
        'status': _choice(value.get('status'), STEP_STATES, 'AI plan step state'),
        'commandId': _optional_text(value.get('commandId'), 'AI plan command ID'),
        'connectorRef': _optional_text(value.get('connectorRef'), 'AI plan connector reference'),
        'resourceRefs': _strings(value.get('resourceRefs') or [], 'AI plan resource references'),
        'assetRefs': _strings(value.get('assetRefs') or [], 'AI plan asset references'),
        'arguments': dict(_object(value.get('arguments') or {}, 'AI plan arguments')),
    }


def _dependency(value) -> dict[str, Any]:
    _object(value, 'AI plan dependency')
    exact(value, ('stepId', 'dependsOnStepIds'), 'AI plan dependency')
    return {'stepId': platform_value(value.get('stepId'), 'AI plan dependency step ID', 256),
            'dependsOnStepIds': _strings(value.get('dependsOnStepIds'), 'AI plan dependency prerequisites')}


def _effect(value) -> dict[str, Any]:
    _object(value, 'AI plan expected effect')
    exact(value, ('effectId', 'stepId', 'effectClass', 'description', 'resourceRefs', 'reversible'),
          'AI plan expected effect')
    if not isinstance(value.get('reversible'), bool):
        raise GovernanceError('AI plan effect reversibility must be boolean.')
    return {'effectId': platform_value(value.get('effectId'), 'AI plan effect ID', 256),
            'stepId': platform_value(value.get('stepId'), 'AI plan effect step ID', 256),
            'effectClass': _choice(value.get('effectClass'), EFFECT_CLASSES, 'AI plan effect class'),
            'description': platform_value(value.get('description'), 'AI plan effect description', 4000),
            'resourceRefs': _strings(value.get('resourceRefs'), 'AI plan effect resources'),
            'reversible': value['reversible']}


def _recovery(value) -> dict[str, Any]:
    _object(value, 'AI plan recovery')
    exact(value, ('recoveryId', 'triggerStepId', 'recoveryStepId', 'mode', 'description'), 'AI plan recovery')
    return {'recoveryId': platform_value(value.get('recoveryId'), 'AI plan recovery ID', 256),
            'triggerStepId': platform_value(value.get('triggerStepId'), 'AI plan recovery trigger step ID', 256),
            'recoveryStepId': platform_value(value.get('recoveryStepId'), 'AI plan recovery step ID', 256),
            'mode': _choice(value.get('mode'), RECOVERY_MODES, 'AI plan recovery mode'),
            'description': platform_value(value.get('description'), 'AI plan recovery description', 4000)}


def _budgets(value) -> dict[str, Any]:
    _object(value, 'AI plan estimated budgets')
    exact(value, BUDGET_FIELDS, 'AI plan estimated budgets')
    missing = next((field for field in BUDGET_FIELDS if field not in value), None)
    if missing:
        raise GovernanceError('AI plan estimated budgets require explicit %s.' % missing)
    return {field: (_number(value[field], 'AI plan estimated budget %s' % field, optional=True)
                    if field.startswith('estimatedCost')
                    else _whole(value[field], 'AI plan estimated budget %s' % field, 0, optional=True))
            for field in BUDGET_FIELDS}


def ordered_step_ids(steps, dependencies, excluded=frozenset()) -> list[str]:
    """Steps in an order that respects their prerequisites; a cycle is refused."""
    included = [step['stepId'] for step in steps if step['stepId'] not in excluded]
    present = set(included)
    needs = {step_id: set() for step_id in included}
    for item in dependencies:
        if item['stepId'] in present:
            needs[item['stepId']].update(dep for dep in item['dependsOnStepIds'] if dep in present)
    ordered: list[str] = []
    remaining = set(included)
    while remaining:
        ready = [step_id for step_id in included if step_id in remaining and not (needs[step_id] & remaining)]
        if not ready:
            raise GovernanceError('AI plan dependencies contain a cycle.')
        for step_id in ready:
            ordered.append(step_id)
            remaining.discard(step_id)
    return ordered


def ordered_plan_step_ids(plan, include_recovery=False) -> list[str]:
    skip = frozenset() if include_recovery else frozenset(item['recoveryStepId'] for item in plan['rollbackOrRecovery'])
    return ordered_step_ids(plan['steps'], plan['dependencies'], skip)


_FIELDS = ('schemaVersion', 'planId', 'revision', 'baseContextRevision', 'agentProfileRef', 'modelProfileSnapshot',
           'connectorSnapshots', 'steps', 'dependencies', 'expectedEffects', 'risks', 'requiredApprovals',
           'validationChecks', 'rollbackOrRecovery', 'estimatedBudgets', 'status')


def validate_plan(value) -> dict[str, Any]:
    """The plan, checked and normalised, or a refusal that says which rule it breaks."""
    _object(value, 'AI plan')
    exact(value, _FIELDS, 'AI plan')
    if value.get('schemaVersion') != 1:
        raise GovernanceError('AI plan schema version is invalid.')
    for field in ('steps', 'connectorSnapshots', 'dependencies', 'expectedEffects', 'rollbackOrRecovery'):
        if not isinstance(value.get(field), list):
            raise GovernanceError('AI plan snapshots, dependencies, effects, and recovery must be arrays.')
    steps = [_step(item) for item in value['steps']]
    if len({item['stepId'] for item in steps}) != len(steps):
        raise GovernanceError('AI plan step IDs must be unique.')
    step_ids = {item['stepId'] for item in steps}
    dependencies = [_dependency(item) for item in value['dependencies']]
    if len({item['stepId'] for item in dependencies}) != len(dependencies):
        raise GovernanceError('AI plan dependency step IDs must be unique.')
    for item in dependencies:
        if item['stepId'] not in step_ids or any(dep not in step_ids for dep in item['dependsOnStepIds']):
            raise GovernanceError('AI plan dependencies must reference known steps.')
        if item['stepId'] in item['dependsOnStepIds']:
            raise GovernanceError('AI plan steps cannot depend on themselves.')
    ordered_step_ids(steps, dependencies)
    effects = [_effect(item) for item in value['expectedEffects']]
    if len({item['effectId'] for item in effects}) != len(effects):
        raise GovernanceError('AI plan effect IDs must be unique.')
    by_id = {item['stepId']: item for item in steps}
    for effect in effects:
        step = by_id.get(effect['stepId'])
        if step is None:
            raise GovernanceError('AI plan effects must reference known steps.')
        if any(ref not in step['resourceRefs'] for ref in effect['resourceRefs']):
            raise GovernanceError('AI plan effect resources must be declared by their step.')
    if any(step['stepId'] not in {effect['stepId'] for effect in effects} for step in steps):
        raise GovernanceError('Every AI plan step requires an explicit expected effect.')
    recovery = [_recovery(item) for item in value['rollbackOrRecovery']]
    if (len({item['recoveryId'] for item in recovery}) != len(recovery)
            or len({item['recoveryStepId'] for item in recovery}) != len(recovery)):
        raise GovernanceError('AI plan recovery and recovery-step IDs must be unique.')
    recovery_steps = {item['recoveryStepId'] for item in recovery}
    for item in recovery:
        if (item['triggerStepId'] not in step_ids or item['recoveryStepId'] not in step_ids
                or item['triggerStepId'] == item['recoveryStepId']):
            raise GovernanceError('AI plan recovery must reference distinct known trigger and recovery steps.')
        if item['triggerStepId'] in recovery_steps:
            raise GovernanceError('AI plan recovery steps cannot themselves trigger recovery.')
    for effect in effects:
        step = by_id[effect['stepId']]
        if effect['effectClass'] not in STEP_EFFECT_CLASSES[step['kind']]:
            raise GovernanceError('AI plan effect class %s is not valid for %s.' % (effect['effectClass'], step['kind']))
        if (effect['reversible'] and effect['effectClass'] in ('DATABASE_MUTATION', 'EXTERNAL_SIDE_EFFECT')
                and not any(item['triggerStepId'] == step['stepId'] for item in recovery)):
            raise GovernanceError('A reversible AI plan mutation requires an explicit recovery step.')
    for item in dependencies:
        if item['stepId'] not in recovery_steps and any(dep in recovery_steps for dep in item['dependsOnStepIds']):
            raise GovernanceError('Normal AI plan steps cannot depend on failure-only recovery steps.')
        if item['stepId'] in recovery_steps and item['dependsOnStepIds']:
            raise GovernanceError('Failure-only AI recovery steps are triggered only by their recovery mapping.')
    return {
        'schemaVersion': 1, 'planId': platform_value(value.get('planId'), 'AI plan ID', 256),
        'revision': _whole(value.get('revision'), 'AI plan revision', 1),
        'baseContextRevision': platform_value(value.get('baseContextRevision'), 'AI plan base-context revision', 2048),
        'agentProfileRef': platform_value(value.get('agentProfileRef'), 'AI plan agent profile reference', 256),
        'modelProfileSnapshot': dict(_object(value.get('modelProfileSnapshot'), 'AI model profile snapshot')),
        'connectorSnapshots': [dict(_object(item, 'AI connector snapshot')) for item in value['connectorSnapshots']],
        'steps': steps, 'dependencies': dependencies, 'expectedEffects': effects,
        'risks': _strings(value.get('risks'), 'AI plan risks'),
        'requiredApprovals': _strings(value.get('requiredApprovals'), 'AI plan required approvals'),
        'validationChecks': _strings(value.get('validationChecks'), 'AI plan validation checks'),
        'rollbackOrRecovery': recovery, 'estimatedBudgets': _budgets(value.get('estimatedBudgets')),
        'status': _choice(value.get('status'), PLAN_STATES, 'AI plan state'),
    }
