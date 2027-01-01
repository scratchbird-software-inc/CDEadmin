##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The bounded coverage analysis of a ``decision.rules@1`` view.

ScratchBird Studio's own implementation of what the SBN reference tools compute for a decision table (``analyzeProfile`` of ``analysis-profile.ts``, its
``analyzeDecision`` partition search and the ``decisionDomains``/``decisionRules``/``decisionOutputErrors`` readers of ``semantic.ts``). It is read-only:
predicates are data, nothing a record holds is ever evaluated as code. The result has the reference's shape (``outcome``, ``tested``, ``overlaps``,
``uncovered``, ``errors``, ``firstHit``), so the table footer and badge are drawn from the same facts.

Differences from the reference:

* A view's selection is read from its appearances, the items its selection rule picks (``selection.py``: a named ``selection.rule`` or the view's own
  ``roles``/``filters``/``from``/``via``), its ``sources``, ``selection.items``, ``selection.include`` and ``projection.inputs``, minus ``selection.exclude``.
* Record references resolve within the one document this renderer receives (the reference resolves within a file of the bundle).
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, selection
from .datascene import finite, js_number

_MISSING = object()          # JavaScript's undefined: a property that is absent, as opposed to one that is null
OPS = ('eq', 'ne', 'lt', 'lte', 'gt', 'gte', 'in', 'interval', 'null', 'missing', 'exists')


# -- JSON helpers ------------------------------------------------------------------------------------------------------------------------------------------
def _utf16(key: str) -> bytes:
    return key.encode('utf-16-be', 'surrogatepass')


def _json_string(text: str) -> str:
    import json
    return json.dumps(text, ensure_ascii=False)


def stable_stringify(value: Any) -> str:
    """``stableStringify``: JSON with object keys in code-unit order and numbers written as JavaScript writes them."""
    if value is _MISSING:
        return 'undefined'
    if isinstance(value, list):
        return '[' + ','.join(stable_stringify(v) for v in value) + ']'
    if isinstance(value, Mapping):
        return '{' + ','.join('%s:%s' % (_json_string(str(k)), stable_stringify(value[k])) for k in sorted(value, key=lambda k: _utf16(str(k)))) + '}'
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return js_number(value) if finite(value) else 'null'
    return _json_string(str(value))


def equal(a: Any, b: Any) -> bool:
    if a is _MISSING or b is _MISSING:
        return a is b
    return stable_stringify(a) == stable_stringify(b)


def _record(value: Any) -> bool:
    return isinstance(value, Mapping)


def _js_string(value: Any) -> str:
    """``String(value)`` for the values an ``op`` may hold."""
    if value is _MISSING:
        return 'undefined'
    if value is None:
        return 'null'
    if isinstance(value, list):
        return ','.join('' if v is None else _js_string(v) for v in value)
    if isinstance(value, Mapping):
        return '[object Object]'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return js_number(value)
    return str(value)


def _get(mapping: Mapping[str, Any], key: str) -> Any:
    return mapping.get(key, _MISSING)


def _keys_sorted(mapping: Mapping[str, Any]) -> list[str]:
    return sorted(mapping, key=_utf16)


# -- predicates --------------------------------------------------------------------------------------------------------------------------------------------
def in_domain(domain: Mapping[str, Any], value: Any) -> Any:
    """Whether a value is one the domain declares (a truthy/falsy result: an undeclared ``values`` list answers false)."""
    if value is _MISSING:
        return bool(domain.get('optional'))
    if value is None:
        return bool(domain.get('nullable'))
    kind = domain['type']
    if kind == 'boolean':
        return isinstance(value, bool)
    if kind == 'number':
        low, high = domain.get('min'), domain.get('max')
        return finite(value) and value >= (-math.inf if low is None else low) and value <= (math.inf if high is None else high)
    return any(equal(candidate, value) for candidate in (domain.get('values') or []))


def input_errors(domains: Sequence[Mapping[str, Any]], values: Mapping[str, Any]) -> list[str]:
    errors = ['Undeclared input: ' + name for name in values if not any(d['name'] == name for d in domains)]
    for domain in domains:
        if not in_domain(domain, values.get(domain['name'], _MISSING)):
            errors.append('Input is missing or outside its declared domain: ' + domain['name'])
    return errors


def match_predicate(value: Any, predicate: Any) -> bool:
    if predicate is _MISSING:
        return True
    if not _record(predicate):
        return equal(value, predicate)
    op = _get(predicate, 'op')
    if op == 'missing':
        return value is _MISSING
    if op == 'null':
        return value is None
    if op == 'eq':
        return equal(value, _get(predicate, 'value'))
    if op == 'ne':
        return not equal(value, _get(predicate, 'value'))
    if op == 'exists':
        wanted = predicate.get('value')
        wanted = True if wanted is None else wanted                # ``value ?? true``
        return isinstance(wanted, bool) and (value is not _MISSING) == wanted
    if op == 'in':
        members = predicate.get('values')
        if members is None:
            members = predicate.get('value')
        return isinstance(members, list) and any(equal(v, value) for v in members)
    low, high = _get(predicate, 'min'), _get(predicate, 'max')
    if op == 'interval':
        return bool(finite(value)
                    and (low is _MISSING or (finite(low) and (value > low if predicate.get('include_min') is False else value >= low)))
                    and (high is _MISSING or (finite(high) and (value < high if predicate.get('include_max') is False else value <= high))))
    bound = _get(predicate, 'value')
    if not finite(value) or not finite(bound):
        return False
    return value < bound if op == 'lt' else value <= bound if op == 'lte' else value > bound if op == 'gt' else value >= bound if op == 'gte' else False


def match_guard(values: Mapping[str, Any], guard: Any) -> bool:
    if guard is _MISSING or guard is True:
        return True
    if guard is False or not _record(guard):
        return False
    if isinstance(guard.get('all'), list):
        return all(match_guard(values, g) for g in guard['all'])
    if isinstance(guard.get('any'), list):
        return any(match_guard(values, g) for g in guard['any'])
    if 'not' in guard:
        return not match_guard(values, guard['not'])
    if isinstance(guard.get('field'), str):
        return match_predicate(values.get(guard['field'], _MISSING), guard)
    return all(match_predicate(values.get(key, _MISSING), predicate) for key, predicate in guard.items())


def _predicate_error(predicate: Any, domain: Mapping[str, Any]) -> str | None:
    if not _record(predicate):
        if not in_domain(domain, predicate):
            return 'Predicate value is outside its input domain'
        return None
    op = _get(predicate, 'op')
    if _js_string(op) not in OPS:
        return 'Unknown predicate'
    low, high = _get(predicate, 'min'), _get(predicate, 'max')
    if op == 'interval' and (domain['type'] != 'number' or (low is not _MISSING and not finite(low)) or (high is not _MISSING and not finite(high))
                             or (finite(low) and finite(high) and low > high)):
        return 'Invalid interval predicate'
    if op == 'in':
        members = predicate.get('values')
        if members is None:
            members = predicate.get('value')
        if not isinstance(members, list) or not all(in_domain(domain, v) for v in members):
            return 'Invalid membership predicate'
    if op == 'eq' and not in_domain(domain, _get(predicate, 'value')):
        return 'Equality value is outside its input domain'
    if (op == 'null' and not domain.get('nullable')) or (op == 'missing' and not domain.get('optional')):
        return 'Predicate asks for an undeclared null/missing state'
    if _js_string(op) in ('lt', 'lte', 'gt', 'gte') and (domain['type'] != 'number' or not finite(_get(predicate, 'value'))):
        return 'Ordered predicates require a numeric domain'
    return None


def _guard_cost(guard: Any, depth: int = 0) -> int:
    if not _record(guard):
        return 1
    if depth > 32:
        return 50001
    cost = 1
    for value in guard.values():
        if isinstance(value, list):
            cost += sum(_guard_cost(g, depth + 1) for g in value)
        elif _record(value):
            cost += _guard_cost(value, depth + 1)
        else:
            cost += 1
    return cost


# -- the partition search ----------------------------------------------------------------------------------------------------------------------------------
def analyze_decision(domains: Sequence[Mapping[str, Any]], rules: Sequence[Mapping[str, Any]], hit_policy: str = '', coverage: str = '',
                     budget: Any = 4096) -> dict[str, Any]:
    """``analyzeDecision``: every combination of the boundary and interior points of the declared inputs, matched against the rules."""
    errors: list[str] = []
    overlaps: list[list[str]] = []
    uncovered: list[dict[str, Any]] = []
    first_unknown = {'outcome': 'unknown' if hit_policy == 'first' else 'not-applicable', 'shadowed': None}
    matched: set[str] = set()
    first_selected: set[str] = set()
    if not (isinstance(budget, (int, float)) and not isinstance(budget, bool) and math.isfinite(budget) and float(budget).is_integer() and 1 <= budget <= 50000):
        errors.append('Analysis budget must be an integer from 1 through 50000')
    names = [d['name'] for d in domains]
    if not domains or len(domains) > 8 or len(set(names)) != len(names):
        errors.append('Decision requires 1..8 uniquely named input domains')
    cells: list[list[Any]] = []
    for domain in domains:
        kind = domain['type']
        if kind == 'boolean':
            values: list[Any] = [False, True]
        elif kind == 'enum':
            values = list(domain.get('values') or [])
            if (not values or len(values) > 30 or any(v is None or isinstance(v, (list, Mapping)) for v in values)
                    or len({stable_stringify(v) for v in values}) != len(values)):
                errors.append('Enum domains require 1..30 unique nonnull scalar values')
        else:
            low, high = domain.get('min'), domain.get('max')
            if not finite(low) or not finite(high) or low > high:
                errors.append('Numeric domains require a finite closed increasing interval')
                cells.append([])
                continue
            boundaries: list[Any] = [low, high]
            for rule in rules:
                found: list[Any] = []

                def predicate_values(predicate: Any) -> None:
                    if not _record(predicate):
                        if predicate is not _MISSING:
                            found.append(predicate)
                        return
                    members = predicate.get('values')
                    for candidate in (_get(predicate, 'value'), _get(predicate, 'min'), _get(predicate, 'max'), *(members if isinstance(members, list) else [])):
                        if candidate is not _MISSING:
                            found.extend(candidate if isinstance(candidate, list) else [candidate])

                def collect(guard: Any, depth: int = 0) -> None:
                    if not _record(guard) or depth > 32:
                        return
                    if guard.get('field') == domain['name'] and 'field' in guard:
                        predicate_values(guard)
                    elif 'field' not in guard and domain['name'] in guard:
                        predicate_values(guard[domain['name']])
                    for child in [*(guard['all'] if isinstance(guard.get('all'), list) else []), *(guard['any'] if isinstance(guard.get('any'), list) else []),
                                  *([guard['not']] if 'not' in guard else [])]:
                        collect(child, depth + 1)
                predicate_values(rule['inputs'].get(domain['name'], _MISSING))
                collect(rule.get('guard', _MISSING))
                for value in found:
                    if finite(value) and low <= value <= high:
                        boundaries.append(value)
            points = sorted(set(boundaries))
            values = []
            for i, v in enumerate(points):
                values.append(v)
                if i + 1 < len(points):
                    values.append(v / 2 + points[i + 1] / 2)
        if domain.get('nullable'):
            values.append(None)
        if domain.get('optional'):
            values.append(_MISSING)
        cells.append(values)
    output_names: list[str] | None = None
    for rule in rules:
        keys = _keys_sorted(rule['outputs'])
        if (not keys or len(keys) > 20
                or any(v is not None and (isinstance(v, (list, Mapping)) or (isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isfinite(v)))
                       for v in rule['outputs'].values())):
            errors.append('Rules require 1..20 finite scalar outputs')
        if output_names is not None and not equal(keys, output_names):
            errors.append('Every rule must supply the same output keys')
        output_names = keys

        def check_guard(guard: Any, depth: int = 0) -> None:
            if guard is _MISSING or isinstance(guard, bool):
                return
            if depth > 32 or not _record(guard):
                errors.append('Guard must use bounded typed predicates')
                return
            if isinstance(guard.get('all'), list) or isinstance(guard.get('any'), list) or 'not' in guard:
                for g in [*(guard['all'] if isinstance(guard.get('all'), list) else []), *(guard['any'] if isinstance(guard.get('any'), list) else []),
                          *([guard['not']] if 'not' in guard else [])]:
                    check_guard(g, depth + 1)
                return
            if isinstance(guard.get('field'), str):
                domain = next((d for d in domains if d['name'] == guard['field']), None)
                if domain is None:
                    errors.append('Guard names undeclared input')
                else:
                    error = _predicate_error(guard, domain)
                    if error:
                        errors.append(error)
            else:
                for name, predicate in guard.items():
                    domain = next((d for d in domains if d['name'] == name), None)
                    if domain is None:
                        errors.append('Guard names undeclared input')
                    else:
                        error = _predicate_error(predicate, domain)
                        if error:
                            errors.append(error)
        check_guard(rule.get('guard', _MISSING))
        for name, predicate in rule['inputs'].items():
            domain = next((d for d in domains if d['name'] == name), None)
            if domain is None:
                errors.append('Predicate names undeclared input ' + name)
            else:
                error = _predicate_error(predicate, domain)
                if error:
                    errors.append(error + ' on ' + name)
    if errors:
        return {'outcome': 'invalid', 'tested': 0, 'overlaps': overlaps, 'uncovered': uncovered, 'errors': errors, 'firstHit': first_unknown}
    if coverage == 'none' and hit_policy != 'unique':
        return {'outcome': 'valid', 'tested': 0, 'overlaps': overlaps, 'uncovered': uncovered, 'errors': errors, 'firstHit': first_unknown}
    cell_cost = max(1, sum(len(rule['inputs']) + _guard_cost(rule.get('guard', _MISSING)) for rule in rules))
    state = {'tested': 0, 'work': 0, 'exhausted': False}

    def walk(i: int, row: dict[str, Any]) -> None:
        if state['exhausted']:
            return
        if i < len(domains):
            name = domains[i]['name']
            for value in cells[i]:
                if value is _MISSING:
                    row.pop(name, None)
                else:
                    row[name] = value
                walk(i + 1, row)
                if state['exhausted']:
                    break
            return
        if state['work'] + cell_cost > budget:
            state['exhausted'] = True
            return
        state['tested'] += 1
        state['work'] += cell_cost
        matches = [rule for rule in rules if all(match_predicate(row.get(n, _MISSING), p) for n, p in rule['inputs'].items())
                   and match_guard(row, rule.get('guard', _MISSING))]
        if hit_policy == 'first':
            for rule in matches:
                matched.add(rule['id'])
            if matches:
                first_selected.add(matches[0]['id'])
        if not matches and len(uncovered) < 100:
            uncovered.append(dict(row))
        if len(matches) > 1 and len(overlaps) < 100:
            overlaps.append([rule['id'] for rule in matches])
    walk(0, {})
    exhausted = state['exhausted']
    if hit_policy == 'first' and not exhausted:
        first_hit = {'outcome': 'complete', 'shadowed': [rule['id'] for rule in rules if rule['id'] in matched and rule['id'] not in first_selected]}
    else:
        first_hit = first_unknown
    if exhausted:
        outcome = 'budget_exceeded'
    elif (hit_policy == 'unique' and overlaps) or (coverage in ('error', 'complete') and uncovered):
        outcome = 'invalid'
    else:
        outcome = 'valid'
    return {'outcome': outcome, 'tested': state['tested'], 'overlaps': overlaps, 'uncovered': uncovered, 'errors': errors, 'firstHit': first_hit}


# -- reading the view --------------------------------------------------------------------------------------------------------------------------------------
def _rid(record: parse.Record) -> str:
    value = record.props.get('id')
    return value if isinstance(value, str) and value else record.id


def _name(record: parse.Record) -> str:
    value = record.props.get('name')
    return value if isinstance(value, str) else ''


def _path(value: Any, dotted: str) -> Any:
    node = value
    for part in dotted.split('.'):
        if not isinstance(node, Mapping) or part not in node:
            return _MISSING
        node = node[part]
    return node


def _object(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def listify(value: Any) -> list[Any]:
    """A property list as a Python list (the same reading as ``data_surfaces.listify``: ``item`` children, a plain list, or ``empty list``)."""
    if isinstance(value, Mapping):
        value = value.get('items') if 'items' in value else None
        if isinstance(value, Mapping):
            return listify(value)
    if value is None or value == ['empty', 'list']:
        return []
    return list(value) if isinstance(value, list) else []


class _View:
    """The records of the document and the view that is analysed."""

    def __init__(self, scene: Any) -> None:
        self.records: list[parse.Record] = list(scene.records.values())
        self.options = scene.settings
        self.view: parse.Record = scene.view
        self.rules: Mapping[str, parse.Record] = getattr(scene, 'selections', None) or {}
        self.listify = listify

    def resolve(self, ref: Any) -> parse.Record | None:
        """``resolve`` of ``profileSelection``: a string names a record by name or identity; a reference needs a unique match."""
        if isinstance(ref, str):
            return next((r for r in self.records if _name(r) == ref or _rid(r) == ref or r.id == ref), None)
        if not _record(ref):
            return None
        ident, name = ref.get('id'), ref.get('name')
        if not isinstance(ident, str) and not isinstance(name, str):
            return None
        found = [r for r in self.records if (not isinstance(ident, str) or ident == _rid(r)) and (not isinstance(name, str) or name == (_name(r) or r.id))]
        return found[0] if len(found) == 1 else None

    def selected_nodes(self) -> list[parse.Record]:
        """The definitions the view selects (relations are not nodes), in selection order."""
        chosen: dict[str, parse.Record] = {}

        def add(record: parse.Record | None) -> None:
            if record is not None and record.kind in ('element', 'relation'):
                chosen[_rid(record)] = record
        for use in self.view.uses:
            add(self.resolve({'id': use.get('target')}) if isinstance(use.get('target'), str) else None)
        props = self.view.props
        for record in selection.rule_items(self.view, self.records, self.resolve, self.rules)[1]:
            add(record)
        for dotted in ('sources', 'selection.items', 'selection.include', 'projection.inputs'):
            refs = _path(props, dotted)
            if isinstance(refs, (list, Mapping)):
                for ref in self.listify(refs):
                    add(self.resolve(ref))
        for ref in self.listify(_path(props, 'selection.exclude')):
            item = self.resolve(ref)
            if item is not None:
                chosen.pop(_rid(item), None)
        return [r for r in chosen.values() if r.kind != 'relation']


def domains_of(view: _View) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for index, ref in enumerate(view.listify(view.options.get('inputs'))):
        target = view.resolve(ref)
        raw = _path(target.props, 'content.allowed_values') if target is not None else _MISSING
        name = ref if isinstance(ref, str) else (_name(target) or _rid(target)) if target is not None else ''
        if not name or raw is _MISSING:
            result.append({'name': name or 'input%d' % index, 'type': 'enum', 'values': []})
        elif listify(raw):
            result.append({'name': name, 'type': 'enum', 'values': listify(raw)})
        else:
            spec = _object(raw)
            if spec.get('type') not in ('enum', 'boolean', 'number'):
                result.append({'name': name, 'type': 'enum', 'values': []})
                continue
            domain: dict[str, Any] = {'name': name, 'type': spec['type']}
            if listify(spec.get('values')):
                domain['values'] = listify(spec['values'])
            if finite(spec.get('min')):
                domain['min'] = spec['min']
            if finite(spec.get('max')):
                domain['max'] = spec['max']
            domain['nullable'] = spec.get('nullable') is True
            domain['optional'] = spec.get('optional') is True
            result.append(domain)
    return result


def _same(a: Any, b: Any) -> bool:
    return equal(a, b)


def rules_of(view: _View) -> list[dict[str, Any]]:
    options = view.options
    if 'records' in options:
        refs = options['records'] if isinstance(options['records'], list) else [options['records']]
        rows: list[tuple[parse.Record, Mapping[str, Any]]] = []
        for ref in refs:
            source = view.resolve(ref)
            if source is None:
                continue
            data = source.props if source.kind == 'data' else (_object(source.props['data']) if 'data' in source.props else None)
            if data is not None:
                columns = [text if isinstance(text := _object(c).get('id'), str) else '' for c in _list(data.get('columns'))]
                for row in _list(data.get('rows')):
                    if isinstance(row, list):
                        rows.append((source, {name: (row[i] if i < len(row) and row[i] is not None else None) for i, name in enumerate(columns)}))
                    else:
                        rows.append((source, _object(row)))
            else:
                rows.append((source, {**source.props, **_object(_path(source.props, 'metadata.x_record'))}))
        filters = view.listify(options.get('filter'))

        def keep(values: Mapping[str, Any]) -> bool:
            for flt in filters:
                f = _object(flt)
                key = f.get('key') if isinstance(f.get('key'), str) else ''
                value = _path(values, key)
                if f.get('op') == 'in':
                    if not any(_same(value, v) for v in _list(f.get('value'))):
                        return False
                elif not _same(value, f.get('value', _MISSING)):
                    return False
            return True
        result = []
        for index, (source, values) in enumerate(r for r in rows if keep(r[1])):
            declared = values if source.kind == 'data' or 'data' in source.props else _object(_path(source.props, 'metadata.x_rule'))
            result.append({'id': '%s#%d' % (_rid(source), index), 'inputs': _object(declared.get('inputs')), 'outputs': _object(declared.get('outputs'))})
        return result
    return [{'id': _rid(n), 'inputs': _object(_object(_path(n.props, 'metadata.x_rule')).get('inputs')),
             'outputs': _object(_object(_path(n.props, 'metadata.x_rule')).get('outputs'))} for n in view.selected_nodes() if n.role == 'rule.row']


def output_errors(view: _View, rules: Sequence[Mapping[str, Any]]) -> list[str]:
    if 'outputs' not in view.options:
        return []
    names = []
    for ref in view.listify(view.options.get('outputs')):
        target = None if isinstance(ref, str) else view.resolve(ref)
        names.append(ref if isinstance(ref, str) else ((_name(target) or _rid(target)) if target is not None else ''))
    if not names or len(names) > 20 or any(not n for n in names) or len(set(names)) != len(names):
        return ['Output declarations require 1..20 unique names or resolved references']
    if any(len(rule['outputs']) != len(names) or any(n not in rule['outputs'] for n in names) for rule in rules):
        return ['Every rule must supply exactly the declared output keys']
    return []


def analyze_view(scene: Any) -> dict[str, Any]:
    """``analyzeProfile`` for a ``decision.rules@1`` view drawn by ``scene`` (a :class:`data_surfaces.SurfaceScene`)."""
    view = _View(scene)
    options = view.options
    hit_policy = options.get('hit_policy') if isinstance(options.get('hit_policy'), str) and options.get('hit_policy') else 'unique'
    coverage = options.get('coverage') if isinstance(options.get('coverage'), str) and options.get('coverage') else 'report'
    budget = options['analysis_budget'] if isinstance(options.get('analysis_budget'), (int, float)) and not isinstance(options.get('analysis_budget'), bool) else 4096
    domains, rules = domains_of(view), rules_of(view)
    result = analyze_decision(domains, rules, hit_policy, coverage, budget)
    problems = output_errors(view, rules)
    if problems:
        result['outcome'] = 'invalid'
        result['errors'] = [*result['errors'], *problems]
    return result
