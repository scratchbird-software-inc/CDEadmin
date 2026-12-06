##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The commands an AI may run (docs/AI_HOST_AUTHORITY_DESIGN.md sections 2.1 and 5).

*Owner decision, 4 December 2026:* the host keeps the list, and a command that changes only browser
state is not listed. A command is **eligible** only when it is in the specification's command catalog
**and** a host route enforces its effect (``ENFORCED_BY``). Nothing is eligible because the browser
says so. Another module's command is never eligible unless it is added to ``ENFORCED_BY`` after its
route has been checked to enforce an authorization decision.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .common import GovernanceError

MODULE_ID = 'cdeadmin.ai_interface'
RISKS = ('R0', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7')
EXPOSURES = ('hidden', 'read_only', 'draft_only', 'executable')

_SPEC = (Path(__file__).resolve().parents[2] / 'static' / 'js' / 'cdeadmin_ui' / 'specifications'
         / 'ai_discovery_zero_grey' / 'machine' / 'operations' / 'ai-command-catalog.json')

#: The permission each AI Interface command needs (the specification's mapping).
PERMISSIONS = {
    'ai.session.new': 'ai.manage_own_sessions', 'ai.session.archive': 'ai.manage_own_sessions',
    'ai.session.ask': 'ai.use', 'ai.session.cancel': 'ai.use',
    'ai.context.add': 'ai.use', 'ai.context.remove': 'ai.use', 'ai.context.set_exposure': 'ai.use',
    'ai.plan.create': 'ai.delegate_draft', 'ai.plan.validate': 'ai.delegate_draft',
    'ai.plan.approve': 'ai.delegate_write', 'ai.plan.reject': 'ai.delegate_draft',
    'ai.plan.execute': 'ai.delegate_write',
    'ai.connector.create': 'ai.manage_connectors', 'ai.connector.update': 'ai.manage_connectors',
    'ai.connector.test': 'ai.manage_connectors', 'ai.connector.enable': 'ai.manage_connectors',
    'ai.connector.disable': 'ai.manage_connectors', 'ai.connector.revoke': 'ai.manage_connectors',
    'ai.connector.refresh_capabilities': 'ai.manage_connectors',
    'ai.agent_profile.create': 'ai.manage_agent_profiles', 'ai.agent_profile.update': 'ai.manage_agent_profiles',
    'ai.agent_profile.clone': 'ai.manage_agent_profiles', 'ai.agent_profile.enable': 'ai.manage_agent_profiles',
    'ai.agent_profile.disable': 'ai.manage_agent_profiles',
    'ai.model_profile.create': 'ai.manage_model_profiles', 'ai.model_profile.update': 'ai.manage_model_profiles',
    'ai.model_profile.test': 'ai.manage_model_profiles', 'ai.model_profile.disable': 'ai.manage_model_profiles',
    'ai.tool_policy.update': 'ai.admin', 'ai.data_policy.update': 'ai.admin',
    'ai.approval_policy.update': 'ai.admin', 'ai.budget_policy.update': 'ai.admin',
    'ai.retention_policy.update': 'ai.admin',
    'ai.query.compile': 'ai.delegate_read', 'ai.query.explain': 'ai.delegate_read',
    'ai.query.execute_read': 'ai.delegate_read', 'ai.query.execute_mutation': 'ai.delegate_write',
    'ai.result.slice': 'ai.delegate_read', 'ai.result.statistics': 'ai.delegate_read',
    'ai.cdeadmin.command.propose': 'ai.delegate_draft', 'ai.cdeadmin.command.execute': 'ai.delegate_write',
    'ai.mcp.tools.refresh': 'ai.manage_connectors', 'ai.mcp.tool.invoke': 'ai.delegate_read',
    'ai.audit.export': 'ai.export_audit', 'ai.run.cancel': 'ai.use',
    'ai.emergency.disable_writes': 'ai.admin', 'ai.emergency.disable_all': 'ai.admin',
    'ai.emergency.invalidate_approvals': 'ai.admin',
}

#: Command id -> the host route that enforces its effect. A command with no entry is not eligible.
#: The database query commands are enforced by the host executor; each later step adds the commands whose route it builds
#: (the model call, compile, explain), with a test that checks the route refuses without an authorization decision.
ENFORCED_BY: dict[str, str] = {
    # The host's plan executor runs a database statement only after the authorization decision (seventeen checks) and its
    # single-use execution decision; a read at the lowest risk, anything else only with a current approval.
    'ai.query.compile': 'queries/compile',
    'ai.query.explain': 'queries/compile',
    'ai.query.execute_read': 'plans/run (host executor)',
    'ai.query.execute_mutation': 'plans/run (host executor)',
    # read inside a question by the host's tool loop, after the row-egress rule (row_egress.py)
    'ai.result.slice': 'ask (host tool loop)',
    'ai.result.statistics': 'ask (host tool loop)',
}


def exposure_of(risk: str, task: bool) -> str:
    """How far a command is exposed to a model, from its risk and whether it starts a task."""
    if not task:
        return 'hidden'
    number = int(str(risk)[1:])
    if number <= 1:
        return 'read_only'
    if number <= 3:
        return 'draft_only'
    return 'hidden' if risk == 'R7' else 'executable'


class Catalog:
    """The specification's commands with the host's eligibility rule applied."""

    def __init__(self, commands, enforced_by=None, permissions=None):
        self._enforced = dict(ENFORCED_BY if enforced_by is None else enforced_by)
        perms = PERMISSIONS if permissions is None else permissions
        self._entries: dict[str, dict[str, Any]] = {}
        for item in commands:
            command_id, risk = item['id'], item['risk']
            if risk not in RISKS:
                raise GovernanceError('Catalog command %s has an invalid risk class.' % command_id)
            if command_id in self._entries:
                raise GovernanceError('Catalog command %s is listed twice.' % command_id)
            if command_id not in perms:
                raise GovernanceError('Catalog command %s has no required permission.' % command_id)
            task = bool(item.get('task'))
            self._entries[command_id] = {
                'id': command_id, 'risk': risk, 'task': task, 'moduleId': MODULE_ID,
                'permission': perms[command_id], 'exposure': exposure_of(risk, task),
                'createsTask': task,
            }
        stray = [key for key in self._enforced if key not in self._entries]
        if stray:
            raise GovernanceError('Enforced command %s is not in the catalog.' % stray[0])

    def ids(self):
        return sorted(self._entries)

    def eligible_ids(self):
        return sorted(key for key in self._entries if key in self._enforced)

    def entry(self, command_id: str):
        return self._entries.get(command_id)

    def resolve(self, command_id: str):
        """The command an AI may run, or ``(None, reason)``. A command is never eligible without a route."""
        entry = self._entries.get(command_id)
        if entry is None:
            return None, 'Command is not in the AI command catalog.'
        if command_id not in self._enforced:
            return None, 'No host route enforces this command for an AI.'
        return {**entry, 'route': self._enforced[command_id]}, ''


#: Commands only the host's tool loop carries. They are not in the specification package (which is pinned byte for byte and
#: registers exactly its own commands in the page), so they are added here until the specification is amended: reading
#: rows or statistics of a result the same question made, under the data policy (row_egress.py). A task, like the queries.
HOST_ONLY_COMMANDS = (
    {'id': 'ai.result.slice', 'risk': 'R1', 'task': True},
    {'id': 'ai.result.statistics', 'risk': 'R1', 'task': True},
)

_DEFAULT = None


def default_catalog() -> Catalog:
    global _DEFAULT
    if _DEFAULT is None:
        document = json.loads(_SPEC.read_text(encoding='utf-8'))
        if document.get('schema') != 'cdeadmin-ai-command-catalog@1':
            raise GovernanceError('The AI command catalog has an unexpected schema.')
        _DEFAULT = Catalog([*document['commands'], *HOST_ONLY_COMMANDS])
    return _DEFAULT
