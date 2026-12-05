##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Direct AI queries on the host (docs/AI_HOST_AUTHORITY_DESIGN.md step 4e; a port of the page's AIQueryAuthority).

A query is **compiled** (prepared by the connector, side-effect free, authorized as ai.query.compile and, if asked,
ai.query.explain), **reviewed**, and then **executed** only after the authorization decision for the execute phase and its
single-use execution decision. Whether it is a read or a mutation is the host's classification, never the caller's.

A direct query has no plan, and the host's plan authority admits a plan-less operation only at R0 and R1, so a direct
**mutation is refused**; mutations run through a reviewed, approved plan (the executor). What the query returns is held as a
result handle for the person who ran it.
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from .common import GovernanceError, no_raw_secrets, plain_object, platform_value
from .profiles import row_limit

CLASSIFICATIONS = ('read_only', 'mutation', 'unknown')
REQUEST_FIELDS = ('queryId', 'connectorId', 'dialectId', 'source', 'requestedResourceRefs', 'accessSurfaceRefs',
                  'requestExplain', 'estimatedBudget', 'environment')
MAX_SOURCE = 1048576
MAX_QUERIES = 200


def _strings(value: Any, label: str) -> list[str]:
    if not isinstance(value, list) or len(value) > 10000:
        raise GovernanceError('%s must be a bounded list.' % label)
    result = [platform_value(item, label + ' value', 2048) for item in value]
    if len(set(result)) != len(result):
        raise GovernanceError('%s contains duplicates.' % label)
    return result


def _expiry(value: Any) -> float:
    try:
        return datetime.fromisoformat(str(value).replace('Z', '+00:00')).timestamp()
    except ValueError as error:
        raise GovernanceError('Prepared query expiry is invalid.') from error


def validate_request(raw: Any) -> dict[str, Any]:
    body = plain_object(raw, 'AI query request')
    unknown = [key for key in body if key not in REQUEST_FIELDS]
    if unknown:
        raise GovernanceError('AI query request contains unsupported field %s.' % unknown[0])
    no_raw_secrets(body, 'AI query request')
    if not isinstance(body.get('requestExplain'), bool):
        raise GovernanceError('AI query explain request must be boolean.')
    return {'queryId': platform_value(body.get('queryId') or 'query-%s' % uuid.uuid4().hex[:12], 'AI query ID', 256),
            'connectorId': platform_value(body.get('connectorId'), 'AI query connector ID', 256),
            'dialectId': platform_value(body.get('dialectId'), 'AI query dialect', 256),
            'source': platform_value(body.get('source'), 'AI query source', MAX_SOURCE),
            'requestedResourceRefs': _strings(body.get('requestedResourceRefs') or [], 'AI requested query resources'),
            'accessSurfaceRefs': _strings(body.get('accessSurfaceRefs') or [], 'AI query access surfaces'),
            'requestExplain': body['requestExplain'],
            'estimatedBudget': dict(plain_object(body.get('estimatedBudget') or {}, 'AI query estimated budget')),
            'environment': platform_value(body.get('environment'), 'AI query environment', 256)}


class QueryService:
    def __init__(self, *, connectors, authorization, handles, clock: Callable[[], float] = time.time):
        self._connectors, self._authorization, self._handles, self._clock = connectors, authorization, handles, clock
        self._queries: dict[tuple[str, str], dict[str, Any]] = {}
        self._lock = threading.Lock()

    def _record(self, user_id, query_id: str) -> dict[str, Any]:
        with self._lock:
            record = self._queries.get((str(user_id), str(query_id)))
        if record is None:
            raise GovernanceError('Unknown AI query: %s' % query_id)
        return record

    def _drop(self, user_id, query_id: str) -> None:
        with self._lock:
            self._queries.pop((str(user_id), str(query_id)), None)

    def _decide(self, operation: dict[str, Any], context: dict[str, Any], what: str) -> dict[str, Any]:
        decision = self._authorization.evaluate(operation, context)
        if not decision['allowed']:
            raise GovernanceError('AI query %s denied at %s: %s' % (what, decision['deniedAt'], decision['reason']))
        return decision

    def compile(self, raw_request: Any, context: dict[str, Any]) -> dict[str, Any]:
        request, user_id = validate_request(raw_request), context['user']['id']
        with self._lock:
            if (str(user_id), request['queryId']) in self._queries:
                raise GovernanceError('AI query already exists: %s' % request['queryId'])
            if len(self._queries) >= MAX_QUERIES:
                oldest = min(self._queries, key=lambda k: self._queries[k]['review']['preparedAtEpoch'])
                del self._queries[oldest]
        connector = self._connectors.get(request['connectorId'])
        dialect = connector['profile'].get('dialectId')
        if dialect and dialect != request['dialectId']:
            raise GovernanceError('AI query dialect does not match the connector.')
        for command, kind, suffix, what in (
                ('ai.query.compile', 'query_compile', 'compile', 'compilation'),
                *((('ai.query.explain', 'query_explain', 'explain', 'explain'),) if request['requestExplain'] else ())):
            self._decide({'operationId': '%s:%s' % (request['queryId'], suffix), 'commandId': command, 'operationKind': kind,
                          'resourceRefs': request['requestedResourceRefs'], 'accessSurfaceRefs': request['accessSurfaceRefs'],
                          'environment': request['environment'], 'modelVisibleContent': None,
                          'estimatedBudget': request['estimatedBudget'], 'normalizedArguments': {'queryId': request['queryId']},
                          'riskClass': 'R0', 'plan': None, 'approvalEvidence': None, 'phase': 'plan'}, context, what)
        prepared = self._connectors.prepare(request['connectorId'], {
            'operationKind': 'query', 'dialectId': request['dialectId'], 'source': request['source'],
            'requestedResourceRefs': request['requestedResourceRefs'], 'accessSurfaceRefs': request['accessSurfaceRefs'],
            'requestExplain': request['requestExplain'],
            'maxRows': row_limit(context.get('budgetPolicy') or {}, context.get('dataPolicy') or {})})
        self._check_prepared(prepared, connector)
        now = self._clock()
        review = {'schema': 'cdeadmin.ai-query-review.v1', 'queryId': request['queryId'], 'connectorId': request['connectorId'],
                  'connectorRevision': connector['revision'], 'dialectId': request['dialectId'], 'source': request['source'],
                  'queryClassification': prepared['queryClassification'], 'riskClass': prepared['riskClass'],
                  'canonicalResourceRefs': prepared['canonicalResourceRefs'], 'accessSurfaceRefs': prepared['accessSurfaceRefs'],
                  'estimatedEffects': prepared['estimatedEffects'], 'budgets': prepared['budgets'],
                  'validation': prepared['validation'], 'explain': prepared.get('explain'), 'preparedId': prepared['preparedId'],
                  'expiresAt': prepared['expiresAt'], 'environment': request['environment'], 'preparedAtEpoch': now}
        with self._lock:
            self._queries[(str(user_id), request['queryId'])] = {'request': request, 'prepared': prepared, 'review': review}
        return {k: v for k, v in review.items() if k != 'preparedAtEpoch'}

    def _check_prepared(self, prepared: dict[str, Any], connector: dict[str, Any]) -> None:
        no_raw_secrets(prepared, 'Prepared AI query')
        if prepared.get('sideEffects') is not False or prepared.get('operationKind') not in ('query', 'query_read', 'query_mutation'):
            raise GovernanceError('Provider query preparation must be side-effect free and typed as a query.')
        snapshot = prepared['connectorSnapshot']
        if (snapshot.get('connectorId') != connector['profile']['connectorId'] or snapshot.get('revision') != connector['revision']
                or prepared.get('connectorRevision') != connector['revision']):
            raise GovernanceError('Prepared query connector snapshot is stale or mismatched.')
        classification, risk = prepared.get('queryClassification'), prepared.get('riskClass')
        if classification not in CLASSIFICATIONS or not isinstance(risk, str) or risk[:1] != 'R' or risk == 'R7':
            raise GovernanceError('Provider query classification or risk class is invalid.')
        level = int(risk[1:])
        if (classification == 'read_only' and level > 1) or (classification != 'read_only' and level < 4):
            raise GovernanceError('Provider query classification and risk class disagree.')
        if any(item.get('passed') is not True for item in prepared.get('validation', [])):
            raise GovernanceError('Prepared query did not pass every provider validation check.')
        if _expiry(prepared['expiresAt']) <= self._clock():
            raise GovernanceError('Prepared AI query is already stale.')

    def review(self, user_id, query_id: str) -> dict[str, Any]:
        return {k: v for k, v in self._record(user_id, query_id)['review'].items() if k != 'preparedAtEpoch'}

    def execute(self, user_id, query_id: str, context: dict[str, Any], approval_ids: list[str] | None = None) -> dict[str, Any]:
        record = self._record(user_id, query_id)
        prepared, review = record['prepared'], record['review']
        if _expiry(prepared['expiresAt']) <= self._clock():
            self._drop(user_id, query_id)
            raise GovernanceError('Prepared AI query has expired.')
        read = prepared['queryClassification'] == 'read_only'
        command = 'ai.query.execute_read' if read else 'ai.query.execute_mutation'
        decision = self._decide({
            'operationId': '%s:execute' % query_id, 'commandId': command, 'operationKind': 'query_read' if read else 'query_mutation',
            'resourceRefs': prepared['canonicalResourceRefs'], 'accessSurfaceRefs': prepared['accessSurfaceRefs'],
            'environment': review['environment'], 'modelVisibleContent': None, 'estimatedBudget': prepared['budgets'],
            'normalizedArguments': prepared['normalizedArguments'], 'riskClass': prepared['riskClass'], 'plan': None,
            'approvalEvidence': list(approval_ids) if approval_ids else None, 'phase': 'execute'}, context, 'execution')
        self._authorization.assert_execution_decision(decision['decisionId'], user_id, command, prepared['normalizedArguments'])
        try:
            result = self._connectors.execute(review['connectorId'], prepared['preparedId'],
                                              {'approvalId': approval_ids[0]} if approval_ids else None)
        finally:
            self._drop(user_id, query_id)
        no_raw_secrets(result, 'AI query result')
        if result.get('kind') == 'task':
            return {'schema': 'cdeadmin.ai-query-execution.v1', 'queryId': query_id, 'kind': 'task',
                    'taskRef': platform_value(result.get('taskRef'), 'AI query task reference'),
                    'decisionId': decision['decisionId']}
        if result.get('kind') != 'result':
            raise GovernanceError('AI query result kind is invalid.')
        handle = self._handles.create(
            result_type=result['resultType'], value=result['value'], schema_summary=result['schemaSummary'],
            classification=result['classification'], permitted_operations=result.get('permittedOperations'),
            resource_refs=prepared['canonicalResourceRefs'], owner_id=user_id, connector_id=review['connectorId'],
            authorization_ref=decision['decisionId'])
        return {'schema': 'cdeadmin.ai-query-execution.v1', 'queryId': query_id, 'kind': 'result_handle',
                'resultHandle': handle, 'decisionId': decision['decisionId']}

    def cancel(self, user_id, query_id: str) -> dict[str, Any]:
        record = self._record(user_id, query_id)
        result = self._connectors.cancel(record['review']['connectorId'], record['prepared']['preparedId'])
        self._drop(user_id, query_id)
        return {'schema': 'cdeadmin.ai-query-cancellation.v1', 'queryId': query_id, 'requested': True, 'providerResult': result}
