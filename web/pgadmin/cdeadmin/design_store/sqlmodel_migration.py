##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Reading the earlier query forms as `sqlmodel@2`
(docs/ANALYTICS_MODULE.md SQ-22).

``sbsql@1`` (the BI designer's structured query), the SQL Editor's builder
model (model A, no marker) and raw SQL are read through here and are no
longer written. A structured query is converted and then converted back; if
that does not give the same query the difference is a *loss* in the report
and the caller keeps the original (nothing is rewritten on a guess). An
approved (frozen) job is never rewritten: a new revision carries the
migrated form.
"""
from __future__ import annotations

from typing import Any, Mapping

from .bi_ddn import (
    DesignStoreError, _OPERATOR_SQL, normalize_sbsql_query,
    sbsql_to_sql_builder_model, sql_builder_model_to_sbsql)

MODEL = 'sqlmodel@2'


def migrate_query(raw: Mapping[str, Any]) -> dict[str, Any]:
    """``{'model': 'sqlmodel@2', 'kind': 'structured'|'sql', ...}`` and a
    ``loss`` list (empty when nothing is lost)."""
    if not isinstance(raw, Mapping):
        raise DesignStoreError('A query to migrate must be an object.')
    if raw.get('kind') == 'sql' or 'sql' in raw or 'raw_sql' in raw:
        text = str(raw.get('sql') or raw.get('raw_sql') or '')
        return {'model': MODEL, 'kind': 'sql', 'sql': text, 'loss': []}
    if isinstance(raw.get('query'), Mapping) and \
            isinstance(raw['query'].get('selects'), list):
        model = {k: v for k, v in raw.items() if k != 'model'}
        return {'model': MODEL, 'kind': 'structured',
                'sqlmodel': {'model': MODEL, **model}, 'loss': []}
    sbsql = normalize_sbsql_query(raw.get('sbsql') or raw)
    projected = sbsql_to_sql_builder_model(sbsql)
    loss = []
    try:
        back = sql_builder_model_to_sbsql(projected)
    except DesignStoreError as exc:
        back = None
        loss.append(f'The converted query cannot be read back: {exc}')
    if back is not None and _canonical(normalize_sbsql_query(back)) != \
            _canonical(sbsql):
        loss.append('The converted query does not read back as the same '
                    'query (a part of it has no place in sqlmodel@2).')
    return {'model': MODEL, 'kind': 'structured',
            'sqlmodel': {'model': MODEL, **projected}, 'loss': loss}


def _canonical(sbsql: Mapping[str, Any]) -> dict[str, Any]:
    """A query with its comparison operators spelled one way (eq and =), and ``between`` written as the two comparisons it means (``>=`` and ``<=``), which is how it reads back."""
    filters: list[dict[str, Any]] = []
    for item in sbsql['filters']:
        operator = _OPERATOR_SQL.get(item['operator'], item['operator'])
        value = item.get('value')
        if str(operator).lower() == 'between' and isinstance(value, (list, tuple)) and len(value) == 2:
            filters += [{**item, 'operator': '>=', 'value': value[0]}, {**item, 'operator': '<=', 'value': value[1]}]
        else:
            filters.append({**item, 'operator': operator})
    return {**sbsql, 'filters': filters}
