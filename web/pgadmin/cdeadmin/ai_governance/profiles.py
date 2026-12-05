##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""Loading the profiles an AI operation is judged against, from the host's stored project assets.

The page names an agent profile and a connector; it never supplies a profile's content."""

from __future__ import annotations

from typing import Any

from .common import GovernanceError, platform_value

_IDENTITY = {
    'cdeadmin.ai_interface.agent_profile.v1': 'profileId',
    'cdeadmin.ai_interface.model_profile.v1': 'profileId',
    'cdeadmin.ai_interface.connector_profile.v1': 'connectorId',
    'cdeadmin.ai_interface.tool_policy.v1': 'policyId',
    'cdeadmin.ai_interface.data_policy.v1': 'policyId',
    'cdeadmin.ai_interface.approval_policy.v1': 'policyId',
    'cdeadmin.ai_interface.budget_policy.v1': 'policyId',
    'cdeadmin.ai_interface.plan.v1': 'planId',
}


def _checked(asset_type: str, content: dict[str, Any]) -> dict[str, Any]:
    """Defence in depth: a stored profile is checked against its contract again when it is read."""
    from pgadmin.cdeadmin.workspace.ai_interface_assets import (
        AIInterfaceAssetValidationError, validate_ai_interface_asset,
    )
    try:
        return validate_ai_interface_asset(asset_type, asset_type, 1, content)
    except AIInterfaceAssetValidationError as error:
        raise GovernanceError('The stored %s is invalid: %s.' % (asset_type.split('.')[-2], error)) from error


class ProfileNotFound(GovernanceError):
    """A named profile is not stored in the project (or the user may not read it)."""


class ProjectProfileSource:
    """Profiles stored as assets of one project, read as the signed-in user, indexed by profile identity."""

    def __init__(self, service, user_id, role_ids, project_key):
        self._service, self._user, self._roles, self._project = service, user_id, role_ids, project_key
        self._index: dict[tuple[str, str], dict[str, Any]] | None = None

    def _build(self):
        state = self._service.project_state(self._user, self._roles, self._project)
        index = {}
        for asset in state.get('assets', []):
            if asset.get('asset_type') not in _IDENTITY:
                continue
            full = self._service.get_asset(self._user, self._roles, self._project, asset['asset_id'])
            identity = full['content'].get(_IDENTITY[asset['asset_type']])
            if isinstance(identity, str):
                index[(asset['asset_type'], identity)] = full['content']
        self._index = index

    def asset_keys(self, asset_type: str) -> list[str]:
        """The keys of the project's assets of one type."""
        state = self._service.project_state(self._user, self._roles, self._project)
        return sorted(asset['asset_id'] for asset in state.get('assets', []) if asset.get('asset_type') == asset_type)

    def asset_content(self, asset_type: str, asset_key: str) -> dict[str, Any]:
        """The content of one stored asset of a given type, by its asset key."""
        found = self._service.get_asset(self._user, self._roles, self._project, asset_key)
        if found.get('asset_type') != asset_type:
            raise ProfileNotFound('The asset %s is not a %s.' % (asset_key, asset_type))
        return found['content']

    def all(self, asset_type: str) -> list[dict[str, Any]]:
        """Every stored profile of one type in this project, as the host would read it for use."""
        if asset_type not in _IDENTITY:
            raise GovernanceError('%s is not an AI profile type.' % asset_type)
        if self._index is None:
            self._build()
        return [_checked(asset_type, content) for (kind, _identity), content in sorted(self._index.items()) if kind == asset_type]

    def get(self, asset_type: str, identity: str) -> dict[str, Any]:
        if asset_type not in _IDENTITY:
            raise GovernanceError('%s is not an AI profile type.' % asset_type)
        if self._index is None:
            self._build()
        content = self._index.get((asset_type, platform_value(identity, 'AI profile identity', 256)))
        if content is None:
            raise ProfileNotFound('The %s %s is not stored in this project.' % (asset_type.split('.')[-2], identity))
        return _checked(asset_type, content)


def load_context(source, agent_id: str, connector_id: str) -> dict[str, Any]:
    """The seven profiles an operation is judged against, following the agent profile's references.

    The connector must be one the agent profile lists, so a page cannot pair an agent with another connector."""
    agent = source.get('cdeadmin.ai_interface.agent_profile.v1', agent_id)
    if connector_id not in agent.get('connectorRefs', []):
        raise GovernanceError('The agent profile does not use that connector.')
    return {
        'agentProfile': agent,
        'modelProfile': source.get('cdeadmin.ai_interface.model_profile.v1', agent['modelProfileRef']),
        'connectorProfile': source.get('cdeadmin.ai_interface.connector_profile.v1', connector_id),
        'toolPolicy': source.get('cdeadmin.ai_interface.tool_policy.v1', agent['toolPolicyRef']),
        'dataPolicy': source.get('cdeadmin.ai_interface.data_policy.v1', agent['dataPolicyRef']),
        'budgetPolicy': source.get('cdeadmin.ai_interface.budget_policy.v1', agent['budgetPolicyRef']),
        'approvalPolicy': source.get('cdeadmin.ai_interface.approval_policy.v1', agent['approvalPolicyRef']),
    }


def load_plan(source, agent_id: str, plan_id: str) -> dict[str, Any]:
    """A stored plan and the approval policy of the agent it belongs to.

    The plan must name that agent, so an approval cannot be issued under another agent's (laxer) policy."""
    plan = source.get('cdeadmin.ai_interface.plan.v1', plan_id)
    agent = source.get('cdeadmin.ai_interface.agent_profile.v1', agent_id)
    if plan.get('agentProfileRef') != agent_id:
        raise GovernanceError('The plan does not belong to that agent profile.')
    return {'plan': plan, 'approvalPolicy': source.get('cdeadmin.ai_interface.approval_policy.v1',
                                                       agent['approvalPolicyRef']),
            'budgetPolicy': source.get('cdeadmin.ai_interface.budget_policy.v1', agent['budgetPolicyRef'])}


def load_assistant(source, asset_key: str) -> dict[str, Any]:
    """The stored assistant asset (``cdeadmin.ai.v1``): session policy, saved context scopes, persistence policy.

    Context scopes carry their sensitivity and exposure, so they come from the stored asset and never from the page."""
    from .precursor import create_content
    return create_content(source.asset_content('cdeadmin.ai.v1', platform_value(asset_key, 'AI assistant asset', 256)))


def load_agent(source, agent_id: str) -> dict[str, Any]:
    """An agent profile with the model profile and the policies it names (no connector: a question needs none)."""
    agent = source.get('cdeadmin.ai_interface.agent_profile.v1', agent_id)
    return {
        'agentProfile': agent,
        'modelProfile': source.get('cdeadmin.ai_interface.model_profile.v1', agent['modelProfileRef']),
        'toolPolicy': source.get('cdeadmin.ai_interface.tool_policy.v1', agent['toolPolicyRef']),
        'dataPolicy': source.get('cdeadmin.ai_interface.data_policy.v1', agent['dataPolicyRef']),
        'budgetPolicy': source.get('cdeadmin.ai_interface.budget_policy.v1', agent['budgetPolicyRef']),
    }


def row_limit(budget_policy: dict[str, Any], data_policy: dict[str, Any]) -> int | None:
    """The most rows one query may return: the tighter of the budget policy's and the data policy's limits (None if neither
    sets one). The connector clamps what it returns to this, so the policy limits are enforced and not only estimated."""
    limits = [value for value in (budget_policy.get('maxDatabaseRowsPerQuery'),
                                  (data_policy.get('queryPolicy') or {}).get('maxRows'))
              if isinstance(value, int) and not isinstance(value, bool) and value > 0]
    return min(limits) if limits else None
