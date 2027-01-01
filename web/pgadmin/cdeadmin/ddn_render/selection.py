##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""View selection rules (``selection.rule``, or a view's own ``roles``/``filters``/``from``/``via``).

ScratchBird Studio's own implementation of the evaluation the SBN reference performs in ``ruleItems`` of ``selection.ts``. A rule picks items by role, by ``eq``/``in``
conditions on their own properties and by bounded traversal of connectors; it says which items a view shows and is evaluated each time the view is read. Rules
are data: nothing a record holds is run as code. Only the items matter to the data views (a table of decision rules reads the rule rows a rule selects); the
reference's verifier diagnostics (``SBN-SELECTION-*``) are returned for callers that want them.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Callable, Mapping, Sequence

from . import parse
from .datascene import finite, js_number

MAX_DEPTH, MAX_ITEMS = 8, 10000
RULE_FIELDS = ('roles', 'filters', 'from', 'via', 'depth', 'direction')
# The properties a definition may declare (the reference codex, owner ``definition``); any other key is SBN-SELECTION-KEY.
DEFINITION_PATHS = frozenset(['acceptance', 'acceptance_history', 'access.policy', 'arguments', 'background.color', 'background.texture', 'category', 'column_visibility', 'constraints', 'content', 'core_type', 'data', 'decorations', 'defaults', 'defaults.body', 'description', 'design.state', 'document', 'domain', 'draft.format', 'draft.source_revision', 'draft.text', 'endpoints', 'extensions', 'facets', 'id', 'incomplete', 'members', 'metadata', 'model.level', 'name', 'notes', 'qualifiers', 'revision', 'role', 'semantic_digest', 'shadow', 'stroke.color', 'stroke.corners', 'stroke.dash', 'stroke.weight', 'style.classes', 'style.font', 'style.font_size', 'style.hachure', 'style.look', 'style.paper', 'style.roughness', 'style.seed', 'style.sheets', 'style.theme', 'symbol.image', 'symbol.label', 'symbol.label_gap', 'symbol.like', 'symbol.mode', 'symbol.shape', 'table.header', 'table.max_lines', 'table.measurement', 'table.min_chars', 'table.overflow', 'table.unfit', 'table.wrap', 'tags', 'template', 'text.align', 'text.color', 'text.decoration', 'text.fit', 'text.font_pin', 'text.format', 'text.italic', 'text.line_height', 'text.max_height', 'text.max_width', 'text.metrics', 'text.min_font', 'text.roles', 'text.variant', 'text.weight', 'title', 'values'])
_FREE_PREFIX = re.compile(r'^(content|properties|metadata|qualifiers|model)\.')
_MISSING = object()


def known_key(key: str) -> bool:
    return bool(_FREE_PREFIX.match(key)) or key in DEFINITION_PATHS


def _items(value: Any) -> list[Any]:
    """A property list as a Python list (``item`` children, a plain list, or none)."""
    if isinstance(value, Mapping):
        value = value.get('items') if 'items' in value else None
        if isinstance(value, Mapping):
            return _items(value)
    return list(value) if isinstance(value, list) else []


def _strings(value: Any) -> list[str]:
    return [v for v in _items(value) if isinstance(v, str)]


def _json(value: Any) -> str:
    """``JSON.stringify`` of a value (key order kept, numbers as JavaScript writes them)."""
    import json
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if value is None:
        return 'null'
    if isinstance(value, (int, float)):
        return js_number(value) if finite(value) else 'null'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (list, tuple)):
        return '[' + ','.join(_json(v) for v in value) + ']'
    if isinstance(value, Mapping):
        return '{' + ','.join('%s:%s' % (json.dumps(str(k), ensure_ascii=False), _json(v)) for k, v in value.items()) + '}'
    return json.dumps(str(value))


def _same(a: Any, b: Any) -> bool:
    return a is not _MISSING and b is not _MISSING and _json(a) == _json(b)


def _path(record: Mapping[str, Any], key: str) -> Any:
    value: Any = record
    for part in key.split('.'):
        if not isinstance(value, Mapping) or part not in value:
            return _MISSING
        value = value[part]
    return value


def record_view(record: parse.Record) -> dict[str, Any]:
    """The record as the selection reads it: its properties with the category and role of the definition."""
    return {**record.props, 'id': record.props.get('id') if isinstance(record.props.get('id'), str) and record.props.get('id') else record.id,
            'name': record.props['name'] if isinstance(record.props.get('name'), str) else record.id,
            'category': 'relation' if record.kind == 'relation' else 'element', 'role': record.role}


def _is_definition(record: parse.Record | None) -> bool:
    return record is not None and record.kind in ('element', 'relation')


def rule_items(view: parse.Record, records: Sequence[parse.Record], resolve: Callable[[Any], parse.Record | None],
               rules: Mapping[str, parse.Record], known: Callable[[str], bool] = known_key) -> tuple[bool, list[parse.Record], list[dict[str, str]]]:
    """``ruleItems``: (``ruled``, the items the view's rule picks in model order, diagnostics ``{code, severity}``)."""
    diagnostics: list[dict[str, str]] = []

    def issue(code: str, severity: str = 'error') -> None:
        diagnostics.append({'code': code, 'severity': severity})

    def failed() -> bool:
        return any(d['severity'] == 'error' for d in diagnostics)
    selection = view.props.get('selection') if isinstance(view.props.get('selection'), Mapping) else {}
    if 'rule' in selection:
        named = selection['rule']
        rule = rules.get(named) if isinstance(named, str) else (rules.get(named.get('id')) or rules.get(named.get('name'))) if isinstance(named, Mapping) else None
        if rule is None:
            issue('SBN-SELECTION-RULE')
            return True, [], diagnostics
        if any(f in selection for f in RULE_FIELDS):
            issue('SBN-SELECTION-RULE')
        spec: Mapping[str, Any] = rule.props
    else:
        spec = selection
    roles, filters, seeds, via = _strings(spec.get('roles')), [f for f in _items(spec.get('filters')) if isinstance(f, Mapping)], _items(spec.get('from')), _strings(spec.get('via'))
    if not roles and not filters and not seeds and not via:
        if 'depth' in spec or 'direction' in spec:
            issue('SBN-SELECTION-RULE')
        return bool(diagnostics), [], diagnostics
    if seeds and not via:
        issue('SBN-SELECTION-RULE')
    if via and not seeds:
        issue('SBN-SELECTION-RULE')
    if not seeds and ('depth' in spec or 'direction' in spec):
        issue('SBN-SELECTION-RULE')
    for flt in filters:
        if not isinstance(flt.get('key'), str) or not known(flt['key']):
            issue('SBN-SELECTION-KEY')
    if failed():
        return True, [], diagnostics
    definitions = [r for r in records if _is_definition(r)]
    order = {id(r): i for i, r in enumerate(definitions)}
    if seeds:
        depth_value = spec.get('depth')
        depth = max(0, min(MAX_DEPTH, int(depth_value))) if isinstance(depth_value, (int, float)) and not isinstance(depth_value, bool) and finite(depth_value) else 1
        direction = spec.get('direction') if spec.get('direction') in ('out', 'in') else 'both'
        visited: dict[int, parse.Record] = {}
        frontier: list[parse.Record] = []
        for seed in seeds:
            item = resolve(seed)
            if not _is_definition(item) or item.kind == 'relation':
                issue('SBN-SELECTION-SEED')
            elif id(item) not in visited:
                visited[id(item)] = item
                frontier.append(item)
        steps: dict[int, list[parse.Record]] = {}
        for relation in definitions:
            if relation.kind != 'relation' or relation.role not in via:
                continue
            if len(relation.endpoints) != 2:
                issue('SBN-SELECTION-ENDS', 'warning')
                continue
            a, b = resolve(relation.endpoints[0]), resolve(relation.endpoints[1])
            if a is None or b is None:
                continue
            if direction != 'in':
                steps.setdefault(id(a), []).append(b)
            if direction != 'out':
                steps.setdefault(id(b), []).append(a)
        for _ in range(depth):
            if not frontier:
                break
            following: list[parse.Record] = []
            for item in frontier:
                for neighbour in steps.get(id(item), []):
                    if id(neighbour) in visited:
                        continue
                    visited[id(neighbour)] = neighbour
                    following.append(neighbour)
                    if len(visited) > MAX_ITEMS:
                        issue('SBN-SELECTION-LIMIT')
                        return True, [], diagnostics
            frontier = following
        candidates = sorted(visited.values(), key=lambda r: order.get(id(r), 0))
    else:
        candidates = [r for r in definitions if r.kind != 'relation']
    items = []
    for item in candidates:
        if roles and item.role not in roles:
            continue
        values = record_view(item)
        for flt in filters:
            value = _path(values, str(flt['key']))
            if value is _MISSING:
                break
            if flt.get('op') == 'in':
                if not any(_same(v, value) for v in _items(flt.get('value'))):
                    break
            elif not _same(flt.get('value', _MISSING), value):
                break
        else:
            items.append(item)
    if len(items) > MAX_ITEMS:
        issue('SBN-SELECTION-LIMIT')
        return True, [], diagnostics
    if not items:
        issue('SBN-SELECTION-EMPTY', 'warning')
    return True, items, diagnostics


def explicit(view: parse.Record, records: Sequence[parse.Record]) -> tuple[parse.Record, list[dict[str, Any]]]:
    """The view with everything it shows listed in ``selection.include`` (language reference, "Selection rules"), and what is wrong with its rule.

    It shows the items it uses, those its rule picks and those it includes, less those it excludes; then the connectors whose ends are all shown, unless
    ``selection.relations`` says otherwise. A view that names nothing at all shows the whole document, and is returned as it is."""
    spec = view.props.get('selection') if isinstance(view.props.get('selection'), Mapping) else {}
    named = {r.id: r for r in records if _is_definition(r)}
    ruled, picked, found = rule_items(view, records, lambda ref: named.get(_identity(ref)), {r.id: r for r in records if r.kind == 'selection'})
    used = [u['target'] for u in view.uses if u['target'] in named]
    if not ruled and not used and not isinstance(spec.get('include'), Mapping):
        return view, []
    order: dict[str, None] = dict.fromkeys(_identity(i) for i in _items(spec.get('include')))
    order.update(dict.fromkeys(r.id for r in picked))
    order.update(dict.fromkeys(used))
    left_out = {_identity(i) for i in _items(spec.get('exclude'))}
    shown = [i for i in order if i not in left_out]
    have, mode = set(shown), spec.get('relations') or 'between_selected'
    if mode == 'none':
        shown = [i for i in shown if i not in named or named[i].kind != 'relation']
    elif mode == 'between_selected':
        owner = {_identity(m): r.id for r in records if r.kind == 'element' for m in _items(r.props.get('members'))}
        for r in records:
            if r.kind == 'relation' and r.id not in have and r.id not in left_out and r.role != 'binds' and len(r.endpoints) > 1 \
                    and all(e in have or owner.get(e) in have for e in r.endpoints):
                shown.append(r.id)
    props = {**view.props, 'selection': {**spec, 'include': {'items': [{'id': i} for i in shown]}}}
    return replace(view, props=props), [{**d, 'target': view.id} for d in found]


def _identity(ref: Any) -> str:
    return str(ref.get('id') if isinstance(ref, Mapping) else ref)
