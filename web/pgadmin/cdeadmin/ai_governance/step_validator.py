##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The plan's step validator (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.4).

For a database step the validator asks the connector to *prepare* the statement (no session is opened, nothing runs) and turns
the answer into what the plan lifecycle checks: the risk the host assigned, whether an approval is required (R4 and above),
the approval binding, and the prepared operation. A step is invalid, with the reason, if its connector is not enabled or its
kind is not one the host can run.

Conventions a plan must follow (the lifecycle refuses a plan that does not):

* a query step's ``arguments`` are exactly ``{"dialectId": ..., "source": ...}``;
* its validation check id is ``check:query`` (a control step, ``VALIDATE`` or ``REQUEST_APPROVAL``, uses ``check:control``)
  and both are listed in the plan's ``validationChecks`` together with ``check:estimated-budgets``;
* an approval requirement is named in ``requiredApprovals``: the one called ``approve:<stepId>`` if there is one, otherwise the
  only one.
* the approval is bound to the connection's environment tag in the Data Manager (``explicit`` when it has none), so an approval
  given for a development connection is not an approval for a production one.
"""

from __future__ import annotations

from typing import Any, Callable

from .common import GovernanceError

QUERY_KINDS = ('COMPILE_QUERY', 'READ_DATA', 'EXECUTE_QUERY')
CONTROL_KINDS = ('VALIDATE', 'REQUEST_APPROVAL')
QUERY_CHECK = 'check:query'
CONTROL_CHECK = 'check:control'
PREPARED_FIELDS = ('preparedId', 'connectorSnapshot', 'operationKind', 'canonicalResourceRefs', 'accessSurfaceRefs',
                   'normalizedArguments', 'nativeCompiledArtifact', 'riskClass', 'estimatedEffects', 'budgets', 'validation',
                   'expiresAt')


def _refuse(check: str, reason: str, risk: str = 'R0') -> dict[str, Any]:
    return {'valid': False, 'checkId': check, 'reason': reason, 'evidenceRef': None, 'riskClass': risk,
            'approvalRequired': False, 'approvalBinding': None, 'preparedOperation': None, 'retry': {}}


class DatabaseStepValidator:
    """``validator(step, plan, context)``; ``context`` carries ``user_id`` and ``source`` (the host's profile source)."""

    def __init__(self, connectors, tools):
        self._connectors, self._tools = connectors, tools

    def __call__(self, step: dict[str, Any], plan: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        kind = step['kind']
        if kind in CONTROL_KINDS:
            return {'valid': True, 'checkId': CONTROL_CHECK, 'reason': '', 'evidenceRef': None, 'riskClass': 'R0',
                    'approvalRequired': False, 'approvalBinding': None, 'preparedOperation': None, 'retry': {}}
        if kind not in QUERY_KINDS:
            return _refuse(QUERY_CHECK, 'The host cannot run a %s step yet.' % kind)
        arguments = step['arguments']
        if set(arguments) != {'dialectId', 'source'}:
            return _refuse(QUERY_CHECK, 'A query step has exactly the arguments dialectId and source.')
        source, user_id = context['source'], context['user_id']
        profile = source.get('cdeadmin.ai_interface.connector_profile.v1', step['connectorRef'])
        self._connectors.ensure(profile)
        record = self._connectors.get(profile['connectorId'])
        if record['state'] not in ('ready', 'degraded'):
            return _refuse(QUERY_CHECK, 'The connector is %s; enable it first.' % record['state'])
        prepared = self._connectors.prepare(profile['connectorId'], {
            'operationKind': 'query', 'source': arguments['source'], 'dialectId': arguments['dialectId'],
            'requestedResourceRefs': step['resourceRefs'], 'accessSurfaceRefs': [], 'stepId': step['stepId'],
            'maxRows': context.get('rowLimit')})
        if prepared['connectorSnapshot'].get('revision') is None:
            raise GovernanceError('The prepared operation does not name the connector revision.')
        risk = prepared['riskClass']
        approval = int(risk[1:]) >= 4
        binding = None
        if approval:
            requirements = plan['requiredApprovals']
            wanted = 'approve:%s' % step['stepId']
            requirement = wanted if wanted in requirements else (requirements[0] if len(requirements) == 1 else None)
            if requirement is None:
                return _refuse(QUERY_CHECK, 'The plan names no single approval requirement for this step.', risk)
            environment = (self._tools.status(user_id, profile['connectionProfileRef']).get('environmentTag') or 'explicit')
            binding = {'requirementId': requirement, 'stepIds': [step['stepId']], 'connectorRef': profile['connectorId'],
                       'principalRef': profile['principalBinding'], 'resourceRefs': list(step['resourceRefs']),
                       'environment': environment, 'riskClass': risk}
        return {'valid': True, 'checkId': QUERY_CHECK, 'reason': prepared.get('classificationReason', ''),
                'evidenceRef': prepared['preparedId'], 'riskClass': risk, 'approvalRequired': approval,
                'approvalBinding': binding,
                'preparedOperation': {name: prepared[name] for name in PREPARED_FIELDS},
                'retry': {} if approval else {'kind': 'read', 'providerReadIdempotent': True}}
