##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The local query of a query datasource (docs/ANALYTICS_MODULE.md SQ-17, SQ-18).

A query that runs locally reads the cached copies of the job's datasources in the local BI database, which is Firebird (CTEs,
window functions).  The text is written by the one generator (``sdk/sql_builder.py``) with the Firebird dialect; this module only
changes what a table name means: a one-part relation names a datasource of the job, and is replaced by that datasource's local
table.  Nothing else is spliced; values are bound parameters.
"""

from __future__ import annotations

import copy
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Mapping

from ..sdk import sql_dialects
from ..sdk.sql_builder import SqlBuilderError, build_with_params, resolve_options
from .errors import BIJobError
from .local_store import quote

DESCRIPTOR = Path(__file__).resolve().parents[1] / 'ui_descriptors' / 'firebird' / 'capabilities.json'
DEFAULT_ROW_CAP = 5000


@lru_cache(maxsize=1)
def _declared() -> dict:
    return json.loads(DESCRIPTOR.read_text(encoding='utf-8'))['sql_builder']


def relations_of(model: Any) -> list[str]:
    """The datasource names a structured query reads (every one-part relation, once, in order)."""
    found: list[str] = []

    def walk(node):
        if isinstance(node, Mapping):
            relation = node.get('relation')
            if isinstance(relation, list) and len(relation) == 1 and isinstance(relation[0], str) \
                    and relation[0] not in found:
                found.append(relation[0])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(model)
    return found


def _retarget(node: Any, table_of: Callable[[str], str], inputs: set[str]) -> Any:
    if isinstance(node, Mapping):
        out = {}
        for key, value in node.items():
            if key == 'relation' and isinstance(value, list):
                if len(value) != 1 or value[0] not in inputs:
                    raise BIJobError('a local query reads the cached datasources of its job by name: '
                                     f'{".".join(map(str, value))} is not one of its inputs')
                out[key] = [table_of(value[0])]
            else:
                out[key] = _retarget(value, table_of, inputs)
        return out
    if isinstance(node, list):
        return [_retarget(item, table_of, inputs) for item in node]
    return node


def build_local_query(model: Mapping, inputs: list[str], table_of: Callable[[str], str], *, values: Mapping | None = None,
                      limit: int | None = DEFAULT_ROW_CAP) -> tuple[str, list]:
    """The FirebirdSQL of a structured query over the local tables of its inputs: (sql, bound parameters).

    ``limit`` caps the rows (SQ-19): the query's own limit is kept when it is smaller.
    """
    declared = {name for name in inputs}
    used = relations_of(model)
    unknown = [name for name in used if name not in declared]
    if unknown:
        raise BIJobError(f'the query reads {unknown[0]}, which is not one of its inputs')
    body = _retarget(copy.deepcopy(dict(model)), table_of, declared)
    query = body.get('query')
    if limit and isinstance(query, dict):
        own = query.get('limit')
        query['limit'] = min(own, limit) if isinstance(own, int) and own >= 0 else limit
    options = resolve_options(_declared(), None)
    try:
        return build_with_params(body, quote, options, sql_dialects.FIREBIRD, dict(values or {}))
    except SqlBuilderError as exc:
        raise BIJobError(str(exc)) from None


def stage_model(model: Mapping, stage: str | None) -> dict:
    """The model that reads one stage: the final query (``stage`` None) or a WITH item and the ones before it."""
    if stage is None or stage == '__query__':
        return dict(model)
    items = list(model.get('with') or [])
    for index, item in enumerate(items):
        if item.get('name') == stage:
            out = {'with': items[:index + 1], 'query': {'selects': [{'from': {'source': {'cte': stage}}}]}}
            if model.get('recursive'):
                out['recursive'] = True
            return out
    raise BIJobError(f'No CTE named {stage} is in WITH.')


def options_for_job(datasources: list[Mapping]) -> dict:
    """What the builder offers for a local query: Firebird's options and the job's cached or local datasources as tables."""
    options = resolve_options(_declared(), None)
    relations = [{'path': [d['name']], 'kind': 'table', 'name': d['name'],
                  'columns': [c['name'] for c in d.get('columns') or [] if not c.get('hidden') and not c.get('redacted')]}
                 for d in datasources if d.get('mode') in ('cached', 'local')]
    return {'runtime_version': 'local BI database (Firebird)', 'options': options, 'relations': relations}


def readable_source(model: Mapping, inputs: list[str]) -> str:
    """The FirebirdSQL as the builder shows it: the datasource names stand for their local tables."""
    return build_local_query(model, inputs, lambda name: name, limit=None)[0]
