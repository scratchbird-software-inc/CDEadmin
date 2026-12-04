##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The small authorities of the authorization decision (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.7).

Each answers ``{allowed, reason, evidenceRef}`` from the loaded profiles and the operation alone, with no outside
connection. Ports of the page's rules, with the data-egress rule made as strict as its design note asks.

Not here: connector health, database precheck and backend authorization, which need a connector (step 4c) and
fail closed until then.
"""

from __future__ import annotations

from typing import Any

from .authorization import CLASSIFICATIONS


def _answer(allowed: bool, reason: str, evidence: str | None = None) -> dict[str, Any]:
    return {'allowed': allowed, 'reason': reason, 'evidenceRef': evidence if allowed else None}


def model_health(operation, context, *, model, **detail):
    """The model profile is enabled. (Its endpoint's health joins this with the model gateway, step 4b.)"""
    if model.get('enabled') is True:
        return _answer(True, 'Model profile is enabled.', 'ai-model:%s' % model['profileId'])
    return _answer(False, 'Model profile is disabled.')


def delegation(operation, context, *, agent, connector, risk, **detail):
    """The agent profile names this connector."""
    if connector['connectorId'] in agent.get('connectorRefs', []):
        return _answer(True, 'Agent explicitly binds the connector.', 'ai-agent:%s' % agent['profileId'])
    return _answer(False, 'Agent does not bind this connector.')


def connector_policy(operation, context, *, connector, command, risk, **detail):
    """The connector's policy reference is the data policy in force."""
    if connector['policyRef'] == context['dataPolicy']['policyId']:
        return _answer(True, 'Connector data policy matches.', 'ai-policy:%s' % connector['policyRef'])
    return _answer(False, 'Connector data policy does not match.')


def environment_policy(operation, context, *, connector, command, risk, **detail):
    """The target environment is named."""
    if operation.get('environment'):
        return _answer(True, 'Target environment is explicit.', 'environment:%s' % operation['environment'])
    return _answer(False, 'Target environment is not explicit.')


def data_egress(operation, context, *, model, dataPolicy, **detail):
    """The model may see this: admitted by the data policy, approved for the classification, local when required."""
    allowed_models = dataPolicy.get('allowedModelProfileRefs') or []
    if allowed_models and model['profileId'] not in allowed_models:
        return _answer(False, 'Model is not admitted by data policy.')
    content = operation.get('modelVisibleContent')
    if content is not None:
        classification = content.get('classification')
        if classification not in CLASSIFICATIONS:
            return _answer(False, 'Model-visible content has an unknown classification.')
        level = CLASSIFICATIONS.index(classification)
        if level > CLASSIFICATIONS.index(model['approvedClassificationMax']):
            return _answer(False, 'Model is not approved for this classification of data.')
        if (dataPolicy.get('requireLocalForRestricted') and level >= CLASSIFICATIONS.index('RESTRICTED')
                and model['runtimeClass'] == 'remote'):
            return _answer(False, 'Restricted data may be sent only to a local or self-hosted model.')
    return _answer(True, 'Model is admitted by data policy.', 'ai-data-policy:%s' % dataPolicy['policyId'])


def budget(operation, context, *, budgetPolicy, **detail):
    """The estimate was checked against the budget policy by the decision itself; nothing further is tracked yet."""
    return _answer(True, 'Explicit budget values passed deterministic validation.', 'ai-budget:deterministic')


def small_authorities() -> dict[str, Any]:
    return {'modelHealth': model_health, 'delegation': delegation, 'connectorPolicy': connector_policy,
            'environmentPolicy': environment_policy, 'dataEgress': data_egress, 'budget': budget}


def connector_authorities(service) -> dict[str, Any]:
    """The three authorities that need a connector: its health, its dedicated principal and the backend's acceptance.

    Each looks at the connector's *current* record, so a connector that was disabled, revoked or sent back to
    reauthorization by an emergency stops answering yes at once."""
    def record(connector):
        try:
            return service.get(connector['connectorId'])
        except Exception:  # noqa: BLE001 - an unknown connector is a no
            return None

    def connector_health(operation, context, *, connector, **detail):
        found = record(connector)
        if found is None:
            return _answer(False, 'The connector is not known to the host.')
        if found['state'] in ('ready', 'degraded'):
            return _answer(True, 'Connector has verified usable state.', 'ai-connector:%s' % found['revision'])
        return _answer(False, 'Connector is %s.' % found['state'])

    def bound(label):
        def check(operation, context, *, connector, **detail):
            found = record(connector)
            if found is not None and found['state'] in ('ready', 'degraded') and (found['identity'] or {}).get(
                    'principalId') == connector['principalBinding']:
                return _answer(True, label, 'ai-principal:%s' % connector['principalBinding'])
            return _answer(False, 'The dedicated database principal is not authenticated.' if label.startswith('Dedicated')
                           else 'The backend principal binding is no longer current.')
        return check
    return {'connectorHealth': connector_health,
            'databasePrecheck': bound('Dedicated database principal is authenticated.'),
            'backendAuthorization': bound('Backend principal remains bound.')}
