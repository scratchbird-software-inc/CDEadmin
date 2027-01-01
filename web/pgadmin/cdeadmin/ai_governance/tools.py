##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The tools a model is offered, and how a tool call is carried out (docs/AI_HOST_AUTHORITY_DESIGN.md step 4e; the host's
replacement for the page's AIToolCatalog).

**A tool is published only if a host route carries it out.** The page's catalog published every ScratchBird Studio command that
declared itself AI-eligible and ran it in the browser; the owner rule is that browser-only commands are not AI-eligible, so
the host publishes only the commands the host catalog has a route for (and that have a tool specification here, so a command
enforced by a new route is not offered until its schema is written). What is offered to one agent is then narrowed exactly as
the authorization decision will narrow it (hidden, R7, the user's permission, the agent's tool policy, background-task
permission, the emergency state), so a tool is never offered that the decision would always refuse.

Carrying out a tool call goes through the same host services as the routes (the query service), whose own decisions still apply.
"""

from __future__ import annotations

from typing import Any, Callable

from .common import GovernanceError, no_raw_secrets

OBJECT = 'object'
_REQUEST_PROPERTIES = {
    'queryId': {'type': 'string'}, 'connectorId': {'type': 'string'}, 'dialectId': {'type': 'string'},
    'source': {'type': 'string'}, 'requestedResourceRefs': {'type': 'array', 'items': {'type': 'string'}},
    'accessSurfaceRefs': {'type': 'array', 'items': {'type': 'string'}}, 'estimatedBudget': {'type': 'object'},
    'environment': {'type': 'string'}}
_COMPILE_INPUT = {'type': OBJECT, 'properties': _REQUEST_PROPERTIES, 'additionalProperties': False,
                  'required': ['connectorId', 'dialectId', 'source', 'environment']}
_EXECUTE_INPUT = {'type': OBJECT, 'properties': {'queryId': {'type': 'string'},
                                                 'approvalIds': {'type': 'array', 'items': {'type': 'string'}}},
                  'additionalProperties': False, 'required': ['queryId']}
_SLICE_INPUT = {'type': OBJECT, 'properties': {'handleId': {'type': 'string'}, 'offset': {'type': 'integer'},
                                               'limit': {'type': 'integer'}},
                'additionalProperties': False, 'required': ['handleId']}
_STATISTICS_INPUT = {'type': OBJECT, 'properties': {'handleId': {'type': 'string'},
                                                    'fields': {'type': 'array', 'items': {'type': 'string'}}},
                     'additionalProperties': False, 'required': ['handleId', 'fields']}
_SEARCH_INPUT = {'type': OBJECT, 'properties': {'text': {'type': 'string'}, 'limit': {'type': 'integer'}},
                 'additionalProperties': False, 'required': ['text']}
_DESCRIBE_INPUT = {'type': OBJECT, 'properties': {'connectorId': {'type': 'string'}, 'name': {'type': 'string'},
                                                  'schema': {'type': 'string'}},
                   'additionalProperties': False, 'required': ['connectorId', 'name']}
_ANY_OBJECT = {'type': OBJECT}

#: What a model is told about each command a host route carries. A command with no entry is not offered.
TOOL_SPECS: dict[str, dict[str, Any]] = {
    'ai.query.compile': {'description': 'Prepare and classify a database query without running it; returns its review '
                                        '(read or mutation, risk, what it touches).',
                         'inputSchema': _COMPILE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 400},
    'ai.query.explain': {'description': 'Prepare a database query and ask for its plan, without running it.',
                         'inputSchema': _COMPILE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 600},
    'ai.query.execute_read': {'description': 'Run a compiled read-only query; returns a result handle, not the rows.',
                              'inputSchema': _EXECUTE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 200},
    'ai.query.execute_mutation': {'description': 'Run a compiled query that changes data; needs a current approval and '
                                                 'a reviewed plan.',
                                  'inputSchema': _EXECUTE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 200},
    'ai.result.slice': {'description': 'Read some rows of a result this question made, when the data policy allows rows '
                                       'to be shown. Refused otherwise, with the reason.',
                        'inputSchema': _SLICE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 1500},
    'ai.result.statistics': {'description': 'Read the count, minimum, maximum and average of named columns of a result '
                                           'this question made, when the data policy allows it.',
                            'inputSchema': _STATISTICS_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 400},
    'ai.discovery.search': {'description': 'Search the names of tables and columns the connectors you may use have, by words. '
                                           'Gives names and column names only, never data.',
                            'inputSchema': _SEARCH_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 800},
    'ai.discovery.describe': {'description': 'List the columns and types of one indexed table of a connector.',
                              'inputSchema': _DESCRIBE_INPUT, 'outputSchema': _ANY_OBJECT, 'contextCostHint': 800},
}
_TYPES = {'string': str, 'object': dict, 'array': list, 'boolean': bool, 'integer': int}


def tool_name(command_id: str) -> str:
    return 'cdeadmin__' + ''.join(c if c.isalnum() or c == '_' else '__' for c in command_id)


def validate_arguments(schema: dict[str, Any], value: Any, path: str = 'arguments') -> None:
    """Check a value against the small JSON Schema subset the tool specifications use: type, properties, required,
    additionalProperties, items."""
    kind = schema.get('type')
    expected = _TYPES.get(kind)
    if expected is not None and (not isinstance(value, expected) or (kind != 'boolean' and isinstance(value, bool))):
        raise GovernanceError('AI tool %s must be of type %s.' % (path, kind))
    if kind == 'object' and 'properties' in schema:
        for name in schema.get('required', ()):
            if name not in value:
                raise GovernanceError('AI tool %s is missing %s.' % (path, name))
        for name, item in value.items():
            if name not in schema['properties']:
                if schema.get('additionalProperties') is False:
                    raise GovernanceError('AI tool %s contains unsupported field %s.' % (path, name))
                continue
            validate_arguments(schema['properties'][name], item, '%s.%s' % (path, name))
    if kind == 'array' and 'items' in schema:
        for index, item in enumerate(value):
            validate_arguments(schema['items'], item, '%s[%d]' % (path, index))


def _approval_rule(risk: str, tool_policy: dict[str, Any], approval_policy: dict[str, Any]) -> str:
    configured = approval_policy['riskRules'][risk]
    if configured == 'auto' and int(risk[1:]) > int(tool_policy['maxAutomaticRisk'][1:]):
        return 'review'
    return configured


class ToolCatalog:
    def __init__(self, *, catalog, queries, emergency):
        self._catalog, self._queries, self._emergency = catalog, queries, emergency

    def _allowed(self, command_id: str, user_permissions, tool_policy: dict[str, Any], state: dict[str, Any]):
        command, _why = self._catalog.resolve(command_id)
        if command is None or command_id not in TOOL_SPECS:
            return None
        risk = command['risk']
        if (command['exposure'] == 'hidden' or risk == 'R7' or command['permission'] not in user_permissions
                or command_id in tool_policy['deniedCommandIds']
                or not (command_id in tool_policy['commandIds'] or command['moduleId'] in tool_policy['moduleIds'])
                or (command['createsTask'] and not tool_policy['allowBackgroundTasks'])
                or not state['moduleEnabled'] or command_id in state['disabledCommandIds']
                or (not state['writesEnabled'] and int(risk[1:]) >= 4)):
            return None
        return command

    def publish(self, *, user_permissions, tool_policy, approval_policy) -> list[dict[str, Any]]:
        """The tools offered to one agent for one person, sorted by name."""
        state = self._emergency.snapshot()
        found = []
        for command_id in self._catalog.eligible_ids():
            command = self._allowed(command_id, user_permissions, tool_policy, state)
            if command is None:
                continue
            spec = TOOL_SPECS[command_id]
            found.append({'schema': 'cdeadmin.ai-tool-descriptor.v1', 'toolName': tool_name(command_id),
                          'kind': 'cdeadmin_command', 'commandId': command_id, 'description': spec['description'],
                          'inputSchema': spec['inputSchema'], 'outputSchema': spec['outputSchema'],
                          'exposure': command['exposure'], 'riskClass': command['risk'],
                          'requiredPermissions': [command['permission']], 'createsTask': command['createsTask'],
                          'taskType': '%s.task' % command_id if command['createsTask'] else None,
                          'approvalRule': _approval_rule(command['risk'], tool_policy, approval_policy),
                          'contextCostHint': spec['contextCostHint']})
        return sorted(found, key=lambda item: item['toolName'])

    def invoke(self, command_id: str, arguments: Any, *, user_id, user_permissions, tool_policy: dict[str, Any],
               context_for: Callable[[str], dict[str, Any]],
               read_result: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
               discover: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None) -> dict[str, Any]:
        """Carry out one tool call. It must be a tool this person is offered now; its arguments must fit its schema; and the
        service that carries it out takes its own authorization decision."""
        if self._allowed(command_id, user_permissions, tool_policy, self._emergency.snapshot()) is None:
            raise GovernanceError('AI tool %s is not available.' % command_id)
        spec = TOOL_SPECS[command_id]
        if not isinstance(arguments, dict):
            raise GovernanceError('AI tool arguments must be an object.')
        no_raw_secrets(arguments, 'AI tool arguments')
        validate_arguments(spec['inputSchema'], arguments)
        if command_id in ('ai.discovery.search', 'ai.discovery.describe'):
            if discover is None:
                raise GovernanceError('AI tool %s can be used only inside a question.' % command_id)
            return discover(command_id, arguments)
        if command_id in ('ai.result.slice', 'ai.result.statistics'):
            if read_result is None:
                raise GovernanceError('AI tool %s can be used only inside a question.' % command_id)
            return read_result(command_id, arguments)
        if command_id in ('ai.query.compile', 'ai.query.explain'):
            request = {**arguments, 'requestExplain': command_id == 'ai.query.explain'}
            return self._queries.compile(request, context_for(arguments['connectorId']))
        review = self._queries.review(user_id, arguments['queryId'])
        read = review['queryClassification'] == 'read_only'
        if read != (command_id == 'ai.query.execute_read'):
            raise GovernanceError('AI query classification is %s, not %s.' % (
                review['queryClassification'], 'read_only' if command_id == 'ai.query.execute_read' else 'mutation'))
        return self._queries.execute(user_id, arguments['queryId'], context_for(review['connectorId']),
                                     arguments.get('approvalIds'))
