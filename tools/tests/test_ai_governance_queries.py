##########################################################################
# CDEadmin AI governance, step 4e (host side): direct queries, result handles, connector update and test.
##########################################################################

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / 'web'
for path in (str(WEB), str(ROOT / 'tools' / 'tests')):
    if path not in sys.path:
        sys.path.insert(0, path)
if 'pgadmin' not in sys.modules:
    package = ModuleType('pgadmin')
    package.__path__ = [str(WEB / 'pgadmin')]
    sys.modules['pgadmin'] = package

from pgadmin.cdeadmin.ai_governance import ConnectorError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.common import GovernanceError  # noqa: E402
from pgadmin.cdeadmin.ai_governance.queries import QueryService, validate_request  # noqa: E402
from pgadmin.cdeadmin.ai_governance.results import ResultHandles  # noqa: E402
from test_ai_governance_connectors import World, connector_profile  # noqa: E402


# -- connector update and test ------------------------------------------------------------------------------------------------------
def test_updating_a_connector_replaces_its_profile_bumps_the_revision_and_enables_it_again():
    world = World()
    world.enable()
    first = world.service.get(world.profile['connectorId'])
    assert first['state'] == 'ready' and first['revision'] == 1
    changed = world.service.update(connector_profile(name='Renamed'))
    assert changed['state'] == 'ready' and changed['revision'] == 2 and changed['profile']['name'] == 'Renamed'
    assert changed['preparedCount'] == 0 and world.adapters_made[0].closed == 1       # the old adapter was closed


def test_updating_to_a_disabled_profile_leaves_it_disabled_and_a_revoked_one_is_not_updated():
    world = World()
    world.enable()
    off = world.service.update(connector_profile(enabled=False))
    assert off['state'] == 'disabled' and off['revision'] == 2
    world.service.revoke(world.profile['connectorId'])
    with pytest.raises(ConnectorError, match='revoked connector cannot be updated'):
        world.service.update(connector_profile())


def test_testing_a_disabled_connector_leaves_it_disabled_and_testing_an_enabled_one_leaves_it_enabled():
    world = World(profile=connector_profile(enabled=False))
    tested = world.service.test(world.profile['connectorId'])
    assert tested['testResult']['state'] == 'ready' and tested['state'] == 'disabled'
    world.enable()
    again = world.service.test(world.profile['connectorId'])
    assert again['state'] == 'ready' and again['testResult']['state'] == 'ready'
    world.script['test'] = {'success': False, 'category': 'x', 'message': 'down'}
    failed = world.service.test(world.profile['connectorId'])
    assert failed['testResult']['state'] == 'unreachable'


# -- result handles ----------------------------------------------------------------------------------------------------------------
class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def tabular(rows=3):
    return {'columns': [{'name': 'a', 'type': ''}, {'name': 'b', 'type': ''}], 'rows': [[i, i * 2.5] for i in range(rows)],
            'truncated': False}


def make_handle(handles, owner=7, rows=3, **override):
    values = dict(result_type='tabular', value=tabular(rows), schema_summary={'columns': [{'name': 'a'}], 'rowCount': rows},
                  classification='CONFIDENTIAL', permitted_operations=['slice', 'statistics', 'summary'],
                  resource_refs=['resource:orders'], owner_id=owner, connector_id='c', authorization_ref='d1')
    values.update(override)
    return handles.create(**values)


def test_a_handle_gives_the_owner_slices_and_statistics_over_named_columns():
    handles = ResultHandles()
    handle = make_handle(handles)
    assert handle['rowCount'] == 3 and handle['permittedOperations'] == ['slice', 'statistics', 'summary']
    assert 'value' not in handles.model_descriptor(handle['handleId'], 7)
    cut = handles.slice(handle['handleId'], 7, offset=1, limit=1)
    assert cut['total'] == 3 and cut['values'] == [{'a': 1, 'b': 2.5}]
    stats = handles.statistics(handle['handleId'], 7, ['a', 'b', 'missing'])
    assert stats['statistics']['a'] == {'count': 3, 'minimum': 0, 'maximum': 2, 'average': 1.0, 'converted': 0, 'notNumeric': 0}
    assert stats['statistics']['missing']['count'] == 0


def test_only_the_owner_or_an_administrator_can_use_a_handle_and_it_can_be_revoked_and_expires():
    clock = Clock()
    handles = ResultHandles(clock=clock, ttl_seconds=10)
    handle = make_handle(handles)
    with pytest.raises(GovernanceError, match='access denied'):
        handles.slice(handle['handleId'], 8)
    assert handles.slice(handle['handleId'], 8, administrator=True)['total'] == 3
    assert handles.revoke(handle['handleId'], 7) is True
    with pytest.raises(GovernanceError, match='Unknown or expired'):
        handles.descriptor(handle['handleId'], 7)
    other = make_handle(handles)
    clock.now += 11
    with pytest.raises(GovernanceError, match='Unknown or expired'):
        handles.descriptor(other['handleId'], 7)
    assert handles.sweep() == 0


@pytest.mark.parametrize('override, text', [
    ({'result_type': 'nonsense'}, 'result type is invalid'), ({'classification': 'TOP'}, 'classification is invalid'),
    ({'permitted_operations': ['delete']}, 'invalid follow-up operation'),
    ({'value': {'password': 'hunter2-hunter2'}}, None),
])
def test_a_handle_refuses_bad_types_classifications_operations_and_secrets(override, text):
    handles = ResultHandles()
    with pytest.raises(GovernanceError, match=text):
        make_handle(handles, **override)


def test_handle_limits_and_slice_bounds_are_enforced():
    handles = ResultHandles(max_rows=2)
    with pytest.raises(GovernanceError, match='storage limits'):
        make_handle(handles, rows=3)
    big = ResultHandles()
    handle = make_handle(big)
    for bad in ({'offset': -1}, {'limit': 0}, {'limit': 1001}, {'offset': 'x'}, {'offset': True}):
        with pytest.raises(GovernanceError, match='slice bounds'):
            big.slice(handle['handleId'], 7, **bad)
    for fields in ([], 'a', ['a', 'a'], ['x'] * 101):
        with pytest.raises(GovernanceError, match='statistic fields'):
            big.statistics(handle['handleId'], 7, fields)
    narrow = make_handle(big, permitted_operations=['summary'])
    with pytest.raises(GovernanceError, match='does not permit slice'):
        big.slice(narrow['handleId'], 7)


def test_the_store_keeps_at_most_its_limit_of_handles_dropping_the_oldest():
    clock = Clock()
    handles = ResultHandles(clock=clock, max_handles=2)
    first = make_handle(handles)
    clock.now += 1
    make_handle(handles)
    clock.now += 1
    make_handle(handles)
    with pytest.raises(GovernanceError):
        handles.descriptor(first['handleId'], 7)


# -- direct queries ---------------------------------------------------------------------------------------------------------------
class Authorization:
    def __init__(self, deny=()):
        self.asked, self.consumed, self.deny = [], [], set(deny)

    def evaluate(self, operation, context):
        self.asked.append(operation)
        key = operation['commandId']
        if key in self.deny:
            return {'allowed': False, 'deniedAt': 'approval', 'reason': 'No approval.', 'decisionId': None}
        return {'allowed': True, 'deniedAt': None, 'reason': '', 'decisionId': 'decision-%d' % len(self.asked)}

    def assert_execution_decision(self, decision_id, user_id, command_id, arguments):
        self.consumed.append((decision_id, user_id, command_id, arguments))


class Connectors:
    def __init__(self, classification='read_only', risk='R1', revision=3, expires=None, **prepared_override):
        self.classification, self.risk, self.revision = classification, risk, revision
        self.expires = expires or (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()
        self.prepared_override, self.prepared_with, self.executed, self.cancelled = prepared_override, [], [], []

    def get(self, connector_id):
        return {'profile': {'connectorId': connector_id, 'dialectId': 'sqlite-sql'}, 'revision': self.revision}

    def prepare(self, connector_id, operation):
        self.prepared_with.append(operation)
        value = {'preparedId': 'q-1', 'sideEffects': False, 'connectorSnapshot': {'connectorId': connector_id, 'revision': self.revision},
                 'operationKind': 'query_read', 'canonicalResourceRefs': operation['requestedResourceRefs'],
                 'accessSurfaceRefs': [], 'normalizedArguments': {'dialectId': operation['dialectId'], 'source': operation['source']},
                 'nativeCompiledArtifact': None, 'riskClass': self.risk, 'estimatedEffects': [], 'budgets': {}, 'validation': [],
                 'expiresAt': self.expires, 'queryClassification': self.classification, 'explain': None,
                 'connectorId': connector_id, 'connectorRevision': self.revision}
        value.update(self.prepared_override)
        return value

    def execute(self, connector_id, prepared_id, approval):
        self.executed.append((connector_id, prepared_id, approval))
        return {'kind': 'result', 'resultType': 'tabular', 'value': tabular(), 'schemaSummary': {'rowCount': 3},
                'classification': 'CONFIDENTIAL', 'permittedOperations': ['slice', 'statistics']}

    def cancel(self, connector_id, prepared_id):
        self.cancelled.append((connector_id, prepared_id))
        return {'cancelled': True}


REQUEST = {'queryId': 'q1', 'connectorId': 'conn', 'dialectId': 'sqlite-sql', 'source': 'select 1',
           'requestedResourceRefs': ['resource:orders'], 'accessSurfaceRefs': [], 'requestExplain': False,
           'estimatedBudget': {}, 'environment': 'dev'}
CONTEXT = {'user': {'id': 7, 'permissions': ['ai.use']}}


def service(connectors=None, authorization=None, clock=None):
    handles = ResultHandles()
    return QueryService(connectors=connectors or Connectors(), authorization=authorization or Authorization(), handles=handles,
                        **({'clock': clock} if clock else {})), handles


def test_a_read_is_compiled_reviewed_and_executed_into_a_result_handle_after_two_decisions():
    authorization, connectors = Authorization(), Connectors()
    queries, handles = service(connectors, authorization)
    review = queries.compile(REQUEST, CONTEXT)
    assert review['queryClassification'] == 'read_only' and review['riskClass'] == 'R1' and 'preparedAtEpoch' not in review
    assert queries.review(7, 'q1')['preparedId'] == 'q-1'
    done = queries.execute(7, 'q1', CONTEXT, None)
    assert done['kind'] == 'result_handle' and done['decisionId'] == 'decision-2'
    assert [a['commandId'] for a in authorization.asked] == ['ai.query.compile', 'ai.query.execute_read']
    assert authorization.asked[1]['phase'] == 'execute' and authorization.asked[1]['plan'] is None
    assert authorization.consumed[0][2:] == ('ai.query.execute_read', {'dialectId': 'sqlite-sql', 'source': 'select 1'})
    assert connectors.executed == [('conn', 'q-1', None)]
    assert handles.slice(done['resultHandle']['handleId'], 7)['total'] == 3
    with pytest.raises(GovernanceError, match='Unknown AI query'):
        queries.review(7, 'q1')                                                      # one execution per query


def test_explain_is_authorized_separately_and_a_denied_compile_prepares_nothing():
    authorization = Authorization(deny={'ai.query.explain'})
    queries, _ = service(authorization=authorization)
    with pytest.raises(GovernanceError, match='explain denied at approval'):
        queries.compile({**REQUEST, 'requestExplain': True}, CONTEXT)
    connectors = Connectors()
    queries, _ = service(connectors, Authorization(deny={'ai.query.compile'}))
    with pytest.raises(GovernanceError, match='compilation denied at approval: No approval'):
        queries.compile(REQUEST, CONTEXT)
    assert connectors.prepared_with == []


def test_a_mutation_is_sent_for_execution_with_its_approval_and_a_denied_one_never_reaches_the_connector():
    connectors = Connectors('mutation', 'R4', operationKind='query_mutation')
    authorization = Authorization()
    queries, _ = service(connectors, authorization)
    queries.compile(REQUEST, CONTEXT)
    queries.execute(7, 'q1', CONTEXT, ['approval-1'])
    assert authorization.asked[-1]['commandId'] == 'ai.query.execute_mutation'
    assert authorization.asked[-1]['approvalEvidence'] == ['approval-1']
    assert connectors.executed == [('conn', 'q-1', {'approvalId': 'approval-1'})]
    connectors = Connectors('mutation', 'R4')
    queries, _ = service(connectors, Authorization(deny={'ai.query.execute_mutation'}))
    queries.compile(REQUEST, CONTEXT)
    with pytest.raises(GovernanceError, match='execution denied at approval'):
        queries.execute(7, 'q1', CONTEXT, None)
    assert connectors.executed == []


@pytest.mark.parametrize('connectors, text', [
    (Connectors('read_only', 'R4'), 'disagree'), (Connectors('mutation', 'R1'), 'disagree'),
    (Connectors('unknown', 'R7'), 'invalid'), (Connectors(sideEffects=True), 'side-effect free'),
    (Connectors(connectorSnapshot={'connectorId': 'conn', 'revision': 99}), 'stale or mismatched'),
    (Connectors(validation=[{'passed': False}]), 'did not pass every provider validation'),
    (Connectors(expires=(datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()), 'already stale'),
    (Connectors(password='hunter2-hunter2'), None),
])
def test_a_preparation_that_is_not_what_a_connector_may_return_is_refused(connectors, text):
    queries, _ = service(connectors)
    with pytest.raises(GovernanceError, match=text):
        queries.compile(REQUEST, CONTEXT)


def test_a_query_belongs_to_the_person_who_compiled_it_and_cannot_be_compiled_twice():
    queries, _ = service()
    queries.compile(REQUEST, CONTEXT)
    with pytest.raises(GovernanceError, match='already exists'):
        queries.compile(REQUEST, CONTEXT)
    with pytest.raises(GovernanceError, match='Unknown AI query'):
        queries.execute(8, 'q1', CONTEXT, None)
    assert queries.cancel(7, 'q1')['requested'] is True
    with pytest.raises(GovernanceError, match='Unknown AI query'):
        queries.cancel(7, 'q1')


def test_an_expired_query_is_dropped_and_a_dialect_mismatch_is_refused():
    clock = Clock()
    connectors = Connectors(expires=datetime.fromtimestamp(1000.0 + 60, timezone.utc).isoformat())
    queries, _ = service(connectors, clock=clock)
    queries.compile(REQUEST, CONTEXT)
    clock.now += 61
    with pytest.raises(GovernanceError, match='has expired'):
        queries.execute(7, 'q1', CONTEXT, None)
    with pytest.raises(GovernanceError, match='dialect does not match'):
        service()[0].compile({**REQUEST, 'dialectId': 'postgresql-sql'}, CONTEXT)


@pytest.mark.parametrize('change, text', [
    ({'extra': 1}, 'unsupported field'), ({'requestExplain': 'yes'}, 'must be boolean'), ({'requestedResourceRefs': ['a', 'a']}, 'duplicates'),
    ({'source': ''}, None), ({'connectorId': None}, None),
])
def test_a_query_request_is_checked_exactly(change, text):
    with pytest.raises(GovernanceError, match=text):
        validate_request({**REQUEST, **change})
    assert validate_request({**REQUEST, 'queryId': None})['queryId'].startswith('query-')


# -- the policies' row limit is enforced, not only estimated -------------------------------------------------------------------------
def test_the_row_limit_is_the_tighter_of_the_budget_and_data_policy_limits():
    from pgadmin.cdeadmin.ai_governance.profiles import row_limit
    assert row_limit({'maxDatabaseRowsPerQuery': 250}, {'queryPolicy': {'maxRows': 100}}) == 100
    assert row_limit({'maxDatabaseRowsPerQuery': 250}, {'queryPolicy': {'maxRows': None}}) == 250
    assert row_limit({'maxDatabaseRowsPerQuery': None}, {'queryPolicy': {}}) is None
    assert row_limit({'maxDatabaseRowsPerQuery': True}, {'queryPolicy': {'maxRows': 0}}) is None


def test_a_direct_query_asks_the_connector_to_clamp_to_the_policies_limit():
    connectors = Connectors()
    queries, _ = service(connectors)
    context = {**CONTEXT, 'budgetPolicy': {'maxDatabaseRowsPerQuery': 250}, 'dataPolicy': {'queryPolicy': {'maxRows': 100}}}
    queries.compile(REQUEST, context)
    assert connectors.prepared_with[0]['maxRows'] == 100


def test_a_plan_step_is_prepared_under_the_row_limit_the_route_computed():
    from test_ai_governance_executor import FakeConnectors, FakeSource, query_plan
    from pgadmin.cdeadmin.ai_governance.step_validator import DatabaseStepValidator
    connectors = FakeConnectors('R1')
    checker = DatabaseStepValidator(connectors, types_namespace())
    chosen = next(s for s in query_plan()['steps'] if s['stepId'] == 'step-write')
    checker(chosen, query_plan(), {'source': FakeSource(), 'user_id': 7, 'rowLimit': 250})
    assert connectors.prepared_with[0]['maxRows'] == 250


def types_namespace():
    import types
    return types.SimpleNamespace(status=lambda user, ref: {'environmentTag': 'dev'})


def test_statistics_converts_numbers_a_provider_handed_back_as_text_and_reports_what_it_could_not():
    handles = ResultHandles()
    value = {'columns': [{'name': 'score'}, {'name': 'mixed'}],
             'rows': [['1.5', 'x'], ['2.5', '3'], [' 4 ', None], [None, True], ['', 'inf'], [3, 'nan']], 'truncated': False}
    handle = make_handle(handles, value=value, rows=6)
    stats = handles.statistics(handle['handleId'], 7, ['score', 'mixed'])['statistics']
    assert stats['score'] == {'count': 4, 'minimum': 1.5, 'maximum': 4, 'average': 2.75, 'converted': 3, 'notNumeric': 1}
    assert stats['mixed'] == {'count': 1, 'minimum': 3, 'maximum': 3, 'average': 3.0, 'converted': 1, 'notNumeric': 4}
