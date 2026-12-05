##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Temporary result handles (docs/AI_HOST_AUTHORITY_DESIGN.md step 4e; a port of the page's AIResultHandleService).

What a query returns is kept here, bounded and short-lived, for the person who ran it. A model is given a handle and can ask
only for a slice, statistics over named columns, or a summary: never the whole result unless it is within one slice. Only
the owner (or an administrator holding ai.admin) can use a handle.
"""

from __future__ import annotations

import decimal
import itertools
import json
import threading
import time
from typing import Any, Callable

from .common import GovernanceError, no_raw_secrets

RESULT_TYPES = ('tabular', 'document', 'graph', 'key_value', 'time_series', 'vector', 'search', 'scalar', 'native')
OPERATIONS = ('slice', 'statistics', 'summary')
CLASSIFICATIONS = ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED', 'REGULATED', 'SECRET_REFERENCE_ONLY')
SLICE_BYTES = 1048576
MAX_SLICE = 1000


def _number(value: Any):
    """What a value is as a number, or None. Statistics expects numbers: a provider may hand a decimal or float back as text
    (or as a Decimal), so numeric text is converted rather than skipped. Not a number: a bool, an empty or non-numeric
    string, NaN or infinity."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return value if value == value and value not in (float('inf'), float('-inf')) else None
    if isinstance(value, decimal.Decimal):
        return _number(float(value)) if value.is_finite() else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            pass
        try:
            return _number(float(text))
        except ValueError:
            return None
    return None


def _bytes(value: Any) -> int:
    return len(json.dumps(value, default=str).encode('utf-8'))


def _records(value: Any):
    """The records of a result, as dicts: a tabular value's rows are lists with their column names, others are as given."""
    if isinstance(value, list):
        return value
    if not isinstance(value, dict):
        return None
    columns = [c.get('name') if isinstance(c, dict) else c for c in value.get('columns', [])]
    for key in ('rows', 'documents', 'items', 'points', 'matches'):
        found = value.get(key)
        if isinstance(found, list):
            if key == 'rows' and columns:
                return [dict(zip(columns, row)) if isinstance(row, (list, tuple)) else row for row in found]
            return found
    return None


class ResultHandles:
    def __init__(self, *, clock: Callable[[], float] = time.time, ttl_seconds: int = 900, max_bytes: int = 52428800,
                 max_rows: int = 100000, max_handles: int = 500):
        self._clock, self._ttl, self._max_bytes, self._max_rows = clock, ttl_seconds, max_bytes, max_rows
        self._max_handles = max_handles
        self._handles: dict[str, dict[str, Any]] = {}
        self._count = itertools.count(1)
        self._lock = threading.Lock()

    def create(self, *, result_type, value, schema_summary, classification, permitted_operations, resource_refs, owner_id,
               connector_id, authorization_ref) -> dict[str, Any]:
        if result_type not in RESULT_TYPES:
            raise GovernanceError('AI result type is invalid.')
        if classification not in CLASSIFICATIONS:
            raise GovernanceError('AI result classification is invalid.')
        no_raw_secrets(value, 'AI result handle')
        size, rows = _bytes(value), _records(value)
        if size > self._max_bytes or (rows is not None and len(rows) > self._max_rows):
            raise GovernanceError('AI result exceeds temporary handle storage limits.')
        permitted = sorted({'summary', *(permitted_operations or ('slice', 'statistics'))})
        if any(item not in OPERATIONS for item in permitted):
            raise GovernanceError('AI result handle contains an invalid follow-up operation.')
        with self._lock:
            self._sweep_locked()
            while len(self._handles) >= self._max_handles:
                del self._handles[min(self._handles, key=lambda k: self._handles[k]['descriptor']['expiry'])]
            handle_id = 'result-handle-%d' % next(self._count)
            descriptor = {'schema': 'cdeadmin.ai-result-handle.v1', 'handleId': handle_id, 'resultType': result_type,
                          'rowCount': None if rows is None else len(rows), 'byteCount': size,
                          'schemaSummary': dict(schema_summary or {}), 'classification': classification,
                          'expiry': self._clock() + self._ttl, 'permittedOperations': permitted,
                          'resourceRefs': sorted(set(resource_refs or ())), 'ownerId': str(owner_id),
                          'connectorId': str(connector_id), 'authorizationRef': str(authorization_ref)}
            self._handles[handle_id] = {'descriptor': descriptor, 'value': value}
        return self._shown(descriptor)

    @staticmethod
    def _shown(descriptor: dict[str, Any]) -> dict[str, Any]:
        return {**descriptor, 'expiry': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(descriptor['expiry']))}

    def _sweep_locked(self) -> int:
        now = self._clock()
        gone = [k for k, v in self._handles.items() if v['descriptor']['expiry'] <= now]
        for key in gone:
            del self._handles[key]
        return len(gone)

    def sweep(self) -> int:
        with self._lock:
            return self._sweep_locked()

    def _authorized(self, handle_id: str, operation: str, user_id, administrator: bool) -> dict[str, Any]:
        with self._lock:
            record = self._handles.get(str(handle_id))
            if record is None or record['descriptor']['expiry'] <= self._clock():
                self._handles.pop(str(handle_id), None)
                raise GovernanceError('Unknown or expired AI result handle.')
        if operation not in record['descriptor']['permittedOperations']:
            raise GovernanceError('AI result handle does not permit %s.' % operation)
        if str(user_id) != record['descriptor']['ownerId'] and not administrator:
            raise GovernanceError('AI result handle access denied.')
        return record

    def descriptor(self, handle_id: str, user_id, administrator: bool = False) -> dict[str, Any]:
        return self._shown(self._authorized(handle_id, 'summary', user_id, administrator)['descriptor'])

    def model_descriptor(self, handle_id: str, user_id, administrator: bool = False) -> dict[str, Any]:
        value = self.descriptor(handle_id, user_id, administrator)
        return {name: value[name] for name in ('handleId', 'resultType', 'rowCount', 'byteCount', 'schemaSummary', 'classification',
                                               'expiry', 'permittedOperations')}

    def slice(self, handle_id: str, user_id, *, offset=0, limit=100, administrator: bool = False) -> dict[str, Any]:
        record = self._authorized(handle_id, 'slice', user_id, administrator)
        values = _records(record['value'])
        if values is None:
            raise GovernanceError('AI result does not support record slicing.')
        for number in (offset, limit):
            if isinstance(number, bool) or not isinstance(number, int):
                raise GovernanceError('AI result slice bounds are invalid.')
        if offset < 0 or limit < 1 or limit > MAX_SLICE:
            raise GovernanceError('AI result slice bounds are invalid.')
        result = {'schema': 'cdeadmin.ai-result-slice.v1', 'handleId': record['descriptor']['handleId'], 'offset': offset,
                  'limit': limit, 'total': len(values), 'values': values[offset:offset + limit]}
        if _bytes(result) > SLICE_BYTES:
            raise GovernanceError('AI result slice exceeds the one-MiB model boundary.')
        return result

    def statistics(self, handle_id: str, user_id, fields, administrator: bool = False) -> dict[str, Any]:
        record = self._authorized(handle_id, 'statistics', user_id, administrator)
        values = _records(record['value'])
        if values is None:
            raise GovernanceError('AI result does not support statistics.')
        if not isinstance(fields, list) or not 1 <= len(fields) <= 100 or len(set(map(str, fields))) != len(fields):
            raise GovernanceError('AI result statistic fields must be 1 to 100 distinct names.')
        statistics = {}
        for field in map(str, fields):
            numbers, converted, other = [], 0, 0
            for item in values:
                raw = item.get(field) if isinstance(item, dict) else None
                if raw is None:
                    continue
                number = _number(raw)
                if number is None:
                    other += 1
                    continue
                converted += 0 if isinstance(raw, (int, float)) and not isinstance(raw, bool) else 1
                numbers.append(number)
            statistics[field] = ({'count': len(numbers), 'minimum': min(numbers), 'maximum': max(numbers),
                                  'average': sum(numbers) / len(numbers), 'converted': converted, 'notNumeric': other}
                                 if numbers else {'count': 0, 'minimum': None, 'maximum': None, 'average': None,
                                                  'converted': 0, 'notNumeric': other})
        return {'schema': 'cdeadmin.ai-result-statistics.v1', 'handleId': record['descriptor']['handleId'],
                'rowCount': len(values), 'statistics': statistics}

    def revoke(self, handle_id: str, user_id, administrator: bool = False) -> bool:
        record = self._authorized(handle_id, 'summary', user_id, administrator)
        with self._lock:
            self._handles.pop(record['descriptor']['handleId'], None)
        return True
