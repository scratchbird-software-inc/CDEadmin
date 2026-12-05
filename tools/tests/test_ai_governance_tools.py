##########################################################################
# CDEadmin AI governance, step 4e (host side): the tools a model is offered and how a tool call is carried out.
##########################################################################

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
if str(WEB) not in sys.path:
    sys.path.insert(0, str(WEB))
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance.catalog import default_catalog  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.tools import TOOL_SPECS, ToolCatalog, tool_name, validate_arguments  # noqa: E402

ALL = ['ai.use', 'ai.delegate_read', 'ai.delegate_draft', 'ai.delegate_write']
APPROVAL = {'riskRules': {'R0': 'auto', 'R1': 'auto', 'R2': 'review_diff', 'R3': 'review', 'R4': 'confirm_each',
                          'R5': 'typed_confirm', 'R6': 'dual_or_typed'}}


def policy(**override):
    base = {'moduleIds': ['cdeadmin.ai_interface'], 'commandIds': [], 'deniedCommandIds': [], 'maxAutomaticRisk': 'R1',
            'allowProjectDrafts': True, 'allowBackgroundTasks': True}
    base.update(override)
    return base


def state(**override):
    base = {'moduleEnabled': True, 'writesEnabled': True, 'disabledCommandIds': []}
    base.update(override)
    return base


class Emergency:
    def __init__(self, **override):
        self.value = state(**override)

    def snapshot(self):
        return self.value


class Queries:
    def __init__(self, classification='read_only'):
        self.calls, self.classification = [], classification

    def compile(self, request, context):
        self.calls.append(('compile', request, context))
        return {'queryId': request.get('queryId', 'q')}

    def review(self, user_id, query_id):
        return {'queryClassification': self.classification, 'connectorId': 'conn'}

    def execute(self, user_id, query_id, context, approval_ids):
        self.calls.append(('execute', user_id, query_id, context, approval_ids))
        return {'kind': 'result_handle'}


def make(queries=None, **emergency):
    return ToolCatalog(catalog=default_catalog(), queries=queries or Queries(), emergency=Emergency(**emergency))


def published(tools, **override):
    args = {'user_permissions': ALL, 'tool_policy': policy(), 'approval_policy': APPROVAL}
    args.update(override)
    return tools.publish(**args)


def test_only_the_commands_a_host_route_carries_are_offered_with_a_name_a_schema_and_an_approval_rule():
    names = [t['commandId'] for t in published(make())]
    assert names == sorted(default_catalog().eligible_ids()) and 'ai.cdeadmin.command.execute' not in names
    by_id = {t['commandId']: t for t in published(make())}
    assert by_id['ai.query.compile']['toolName'] == 'cdeadmin__ai__query__compile'
    assert by_id['ai.query.compile']['approvalRule'] == 'auto' and by_id['ai.query.execute_mutation']['approvalRule'] == 'confirm_each'
    assert by_id['ai.query.execute_read']['inputSchema']['required'] == ['queryId']
    assert by_id['ai.query.execute_mutation']['exposure'] == 'executable' and by_id['ai.query.execute_read']['createsTask'] is True
    assert tool_name('ai.query.compile') == 'cdeadmin__ai__query__compile'


def test_every_command_a_host_route_carries_has_a_tool_specification():
    assert set(default_catalog().eligible_ids()) <= set(TOOL_SPECS)


def test_a_tool_is_not_offered_that_the_authorization_decision_would_always_refuse():
    commands = lambda tools: [t['commandId'] for t in tools]  # noqa: E731
    no_write = commands(published(make(), user_permissions=['ai.use', 'ai.delegate_read']))
    assert 'ai.query.execute_mutation' not in no_write and 'ai.query.execute_read' in no_write
    only = commands(published(make(), tool_policy=policy(moduleIds=[], commandIds=['ai.query.compile'])))
    assert only == ['ai.query.compile']
    denied = commands(published(make(), tool_policy=policy(deniedCommandIds=['ai.query.compile'])))
    assert 'ai.query.compile' not in denied and 'ai.query.explain' in denied
    assert commands(published(make(), tool_policy=policy(allowBackgroundTasks=False))) == [
        'ai.query.compile', 'ai.query.explain'] or commands(published(make(), tool_policy=policy(allowBackgroundTasks=False))) == []


def test_the_emergency_state_narrows_what_is_offered():
    assert published(make(moduleEnabled=False)) == []
    assert 'ai.query.execute_mutation' not in [t['commandId'] for t in published(make(writesEnabled=False))]
    off = [t['commandId'] for t in published(make(disabledCommandIds=['ai.query.execute_read']))]
    assert 'ai.query.execute_read' not in off and 'ai.query.compile' in off


def test_an_automatic_rule_is_narrowed_to_review_above_the_agents_automatic_risk_ceiling():
    tools = {t['commandId']: t for t in published(make(), tool_policy=policy(maxAutomaticRisk='R0'))}
    assert tools['ai.query.compile']['approvalRule'] == 'auto' and tools['ai.query.execute_read']['approvalRule'] == 'review'


@pytest.mark.parametrize('schema, value, ok', [
    ({'type': 'string'}, 'x', True), ({'type': 'string'}, 5, False), ({'type': 'boolean'}, 1, False), ({'type': 'boolean'}, True, True),
    ({'type': 'array', 'items': {'type': 'string'}}, ['a', 'b'], True), ({'type': 'array', 'items': {'type': 'string'}}, ['a', 2], False),
    ({'type': 'object', 'properties': {'a': {'type': 'string'}}, 'required': ['a'], 'additionalProperties': False}, {'a': 'x'}, True),
    ({'type': 'object', 'properties': {'a': {'type': 'string'}}, 'required': ['a'], 'additionalProperties': False}, {}, False),
    ({'type': 'object', 'properties': {'a': {'type': 'string'}}, 'additionalProperties': False}, {'b': 1}, False),
    ({'type': 'object', 'properties': {'a': {'type': 'string'}}}, {'b': 1}, True), ({'type': 'object'}, [], False),
])
def test_arguments_are_checked_against_the_schema_subset(schema, value, ok):
    if ok:
        validate_arguments(schema, value)
    else:
        with pytest.raises(GovernanceError):
            validate_arguments(schema, value)


def call(tools, command, arguments, **override):
    args = {'user_id': 7, 'user_permissions': ALL, 'tool_policy': policy(), 'context_for': lambda connector: {'for': connector}}
    args.update(override)
    return tools.invoke(command, arguments, **args)


def test_compile_and_explain_calls_go_to_the_query_service_with_the_right_explain_flag_and_connector_context():
    queries = Queries()
    tools = make(queries)
    request = {'connectorId': 'conn', 'dialectId': 'sqlite-sql', 'source': 'select 1', 'environment': 'dev'}
    call(tools, 'ai.query.compile', request)
    call(tools, 'ai.query.explain', request)
    assert [c[1]['requestExplain'] for c in queries.calls] == [False, True] and queries.calls[0][2] == {'for': 'conn'}


def test_an_execute_call_must_match_the_classification_and_passes_only_the_approval_ids():
    queries = Queries('read_only')
    tools = make(queries)
    assert call(tools, 'ai.query.execute_read', {'queryId': 'q', 'approvalIds': ['a-1']})['kind'] == 'result_handle'
    assert queries.calls[0][1:] == (7, 'q', {'for': 'conn'}, ['a-1'])
    with pytest.raises(GovernanceError, match='classification is read_only, not mutation'):
        call(tools, 'ai.query.execute_mutation', {'queryId': 'q'})
    mutating = make(Queries('mutation'))
    with pytest.raises(GovernanceError, match='classification is mutation, not read_only'):
        call(mutating, 'ai.query.execute_read', {'queryId': 'q'})


@pytest.mark.parametrize('command, arguments, text', [
    ('ai.query.execute_read', {'queryId': 5}, 'type string'), ('ai.query.execute_read', {}, 'missing queryId'),
    ('ai.query.execute_read', {'queryId': 'q', 'extra': 1}, 'unsupported field'), ('ai.query.execute_read', 'q', 'must be an object'),
    ('ai.query.compile', {'connectorId': 'c'}, 'missing'), ('ai.cdeadmin.command.execute', {}, 'not available'),
    ('nope', {}, 'not available'),
])
def test_a_call_that_is_not_offered_or_does_not_fit_its_schema_is_refused_before_anything_runs(command, arguments, text):
    queries = Queries()
    with pytest.raises(GovernanceError, match=text):
        call(make(queries), command, arguments)
    assert queries.calls == []


def test_a_tool_not_offered_to_this_person_now_cannot_be_called_and_secrets_in_arguments_are_refused():
    queries = Queries()
    with pytest.raises(GovernanceError, match='not available'):
        call(make(queries, moduleEnabled=False), 'ai.query.compile', {})
    with pytest.raises(GovernanceError, match='not available'):
        call(make(queries), 'ai.query.execute_mutation', {'queryId': 'q'}, user_permissions=['ai.use', 'ai.delegate_read'])
    with pytest.raises(GovernanceError):
        call(make(queries), 'ai.query.compile', {'connectorId': 'c', 'dialectId': 'd', 'source': 's', 'environment': 'e',
                                                 'estimatedBudget': {'password': 'hunter2-hunter2'}})
    assert queries.calls == []
