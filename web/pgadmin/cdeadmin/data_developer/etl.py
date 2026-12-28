##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""ETL pipelines: the definition, its checks and the transformations (docs/DATA_DEVELOPER.md DD-ETL, DD-D7, DD-D25, section 9.2).

A pipeline reads one table of a connected database, passes the rows through steps and writes the result to a table of a connected database. A definition is a plain
structure (no SQL text and no code), so it can be kept, compared and read back; nothing in it is a credential: a side names a registered server and a database target.

Steps (``op``): ``filter`` (conditions combined with all or any), ``project`` (keep columns), ``map`` (new or replaced columns from an expression), ``sort``, ``aggregate``
(group, then count, sum, min, max, avg), ``join`` (inner or left, on equal columns, with another table: this is also the *lookup*), ``union`` (the rows of another table with the same
columns). An expression is ``{"col": name}``, ``{"const": value}`` or ``{"fn": name, "args": [expressions]}`` with ``concat``, ``upper``, ``lower``, ``trim``, ``coalesce``, ``add``,
``sub``, ``mul``, ``div`` and ``cast`` (``to`` is integer, decimal, text, boolean, date or timestamp).

* **Rows that cannot be transformed are rejected, not guessed:** a value that does not compare, convert or divide rejects its row with the row number, the step and the reason (the
  reason never repeats the value). The definition says whether a run stops at the first rejection (``on_error`` ``stop``, the default) or skips the rejected rows.
* **Bounded:** at most 100,000 rows are read from each table in a run (the figure is fixed from measurement in phase 1, DD-D25) and 20 steps; a table with more is refused, never silently cut.
* **The same input gives the same output:** steps are deterministic; ``sort`` is stable; ``aggregate`` orders its groups by first appearance.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Mapping, Sequence

from .move_import import convert, family

MAX_ROWS = 100_000
MAX_STEPS = 20
SHOWN = 50
OPS = ('filter', 'project', 'map', 'sort', 'aggregate', 'join', 'union')
CMPS = ('=', '!=', '<', '<=', '>', '>=', 'in', 'not_in', 'is_null', 'not_null', 'contains', 'starts_with')
FUNCS = ('concat', 'upper', 'lower', 'trim', 'coalesce', 'add', 'sub', 'mul', 'div', 'cast')
CASTS = ('integer', 'decimal', 'text', 'boolean', 'date', 'timestamp')
MEASURES = ('count', 'sum', 'min', 'max', 'avg')
MODES = ('append', 'replace')
_NAME = re.compile(r'^[^\x00-\x1f]{1,120}$')


class PipelineRefused(ValueError):
    """The definition or the run is refused; the message is written to be shown."""


def _text(value: Any, what: str, limit: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit or not _NAME.match(value):
        raise PipelineRefused('%s must be one line of text up to %d characters.' % (what, limit))
    return value


def _side(spec: Any, what: str, needs_table: bool = True) -> dict:
    if not isinstance(spec, Mapping) or not isinstance(spec.get('side'), Mapping):
        raise PipelineRefused('%s: choose a connected database.' % what)
    out = {'side': {k: spec['side'].get(k) for k in ('sid', 'database_target_id', 'schema')}, 'label': _text(spec.get('label') or '', '%s: the database name' % what)}
    if needs_table:
        out['table'] = _text(spec.get('table'), '%s: the table' % what)
    return out


def _expr(node: Any, depth: int = 0) -> dict:
    if depth > 6 or not isinstance(node, Mapping):
        raise PipelineRefused('An expression is a column, a constant or a function of expressions, nested at most six deep.')
    if 'col' in node:
        return {'col': _text(node['col'], 'An expression column')}
    if 'const' in node:
        value = node['const']
        if value is not None and not isinstance(value, (str, int, float, bool)):
            raise PipelineRefused('A constant is text, a number, a yes or no, or empty.')
        return {'const': value}
    if node.get('fn') in FUNCS:
        args = [_expr(a, depth + 1) for a in (node.get('args') or [])]
        need = {'upper': 1, 'lower': 1, 'trim': 1, 'cast': 1, 'add': 2, 'sub': 2, 'mul': 2, 'div': 2}.get(node['fn'])
        if (need and len(args) != need) or (not need and not args):
            raise PipelineRefused('%s takes %s.' % (node['fn'], '%d argument(s)' % need if need else 'at least one argument'))
        out: dict[str, Any] = {'fn': node['fn'], 'args': args}
        if node['fn'] == 'cast':
            if node.get('to') not in CASTS:
                raise PipelineRefused('cast converts to one of: %s.' % ', '.join(CASTS))
            out['to'] = node['to']
        return out
    raise PipelineRefused('An expression is a column, a constant or one of the functions: %s.' % ', '.join(FUNCS))


def validate(definition: Any) -> dict[str, Any]:
    """The definition checked and normalised (unknown keys dropped), or ``PipelineRefused``."""
    if not isinstance(definition, Mapping):
        raise PipelineRefused('The pipeline is not valid.')
    steps = definition.get('steps') or []
    if not isinstance(steps, list) or len(steps) > MAX_STEPS:
        raise PipelineRefused('A pipeline has at most %d steps.' % MAX_STEPS)
    out_steps = []
    for number, step in enumerate(steps, 1):
        if not isinstance(step, Mapping) or step.get('op') not in OPS:
            raise PipelineRefused('Step %d: the step is one of: %s.' % (number, ', '.join(OPS)))
        op = step['op']
        item: dict[str, Any] = {'op': op}
        if op == 'filter':
            conds = step.get('conditions')
            if not isinstance(conds, list) or not conds or len(conds) > 20:
                raise PipelineRefused('Step %d: a filter needs one to twenty conditions.' % number)
            item['match'] = 'any' if step.get('match') == 'any' else 'all'
            item['conditions'] = []
            for c in conds:
                if not isinstance(c, Mapping) or c.get('cmp') not in CMPS:
                    raise PipelineRefused('Step %d: a condition compares with one of: %s.' % (number, ', '.join(CMPS)))
                cond = {'column': _text(c.get('column'), 'Step %d: the column' % number), 'cmp': c['cmp']}
                if c['cmp'] in ('in', 'not_in'):
                    if not isinstance(c.get('value'), list) or len(c['value']) > 200:
                        raise PipelineRefused('Step %d: in and not in take a list of up to 200 values.' % number)
                    cond['value'] = list(c['value'])
                elif c['cmp'] not in ('is_null', 'not_null'):
                    cond['value'] = c.get('value')
                item['conditions'].append(cond)
        elif op == 'project':
            cols = step.get('columns')
            if not isinstance(cols, list) or not cols or len(set(cols)) != len(cols):
                raise PipelineRefused('Step %d: choose the columns to keep, each once.' % number)
            item['columns'] = [_text(c, 'Step %d: a column' % number) for c in cols]
        elif op == 'map':
            outs = step.get('outputs')
            if not isinstance(outs, list) or not outs or len(outs) > 50:
                raise PipelineRefused('Step %d: a map needs one to fifty outputs.' % number)
            item['outputs'] = [{'name': _text(o.get('name'), 'Step %d: the output name' % number), 'expr': _expr(o.get('expr'))} for o in outs if isinstance(o, Mapping)]
            if len(item['outputs']) != len(outs):
                raise PipelineRefused('Step %d: an output is a name and an expression.' % number)
        elif op == 'sort':
            by = step.get('by')
            if not isinstance(by, list) or not by:
                raise PipelineRefused('Step %d: choose the columns to sort by.' % number)
            item['by'] = [{'column': _text(b.get('column'), 'Step %d: the column' % number), 'desc': b.get('desc') is True} for b in by if isinstance(b, Mapping)]
        elif op == 'aggregate':
            measures = step.get('measures') or []
            group = step.get('group_by') or []
            if not isinstance(group, list) or not isinstance(measures, list) or (not group and not measures):
                raise PipelineRefused('Step %d: group by columns, give measures, or both.' % number)
            item['group_by'] = [_text(g, 'Step %d: a group column' % number) for g in group]
            item['measures'] = []
            for m in measures:
                if not isinstance(m, Mapping) or m.get('fn') not in MEASURES or (m['fn'] != 'count' and not m.get('column')):
                    raise PipelineRefused('Step %d: a measure is count, or sum, min, max or avg of a column.' % number)
                item['measures'].append({'name': _text(m.get('name'), 'Step %d: the measure name' % number), 'fn': m['fn'], **({'column': _text(m['column'], 'Step %d: the column' % number)} if m.get('column') else {})})
        elif op == 'join':
            on = step.get('on')
            if not isinstance(on, list) or not on:
                raise PipelineRefused('Step %d: a join needs at least one pair of columns to match.' % number)
            item.update(kind='left' if step.get('kind') == 'left' else 'inner', with_=_side(step.get('with'), 'Step %d' % number),
                        on=[{'left': _text(p.get('left'), 'Step %d: the column' % number), 'right': _text(p.get('right'), 'Step %d: the column' % number)} for p in on if isinstance(p, Mapping)],
                        take=[_text(t, 'Step %d: a column to take' % number) for t in (step.get('take') or [])])
        else:
            item['with_'] = _side(step.get('with'), 'Step %d' % number)
        out_steps.append(item)
    target = _side(definition.get('target'), 'The target')
    target['mode'] = definition.get('target', {}).get('mode') if definition.get('target', {}).get('mode') in MODES else 'append'
    return {'name': _text(definition.get('name'), 'The pipeline name'), 'source': _side(definition.get('source'), 'The source'), 'steps': out_steps, 'target': target,
            'on_error': 'skip' if definition.get('on_error') == 'skip' else 'stop'}


def idempotent(definition: Mapping[str, Any]) -> bool:
    """A rerun leaves the target as the first run did only when the run replaces the target's rows."""
    return definition['target']['mode'] == 'replace'


# ---- values --------------------------------------------------------------------------------------------------------------------------------------

class RowError(ValueError):
    """A row could not be transformed; the text never holds the value."""


def _num(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise RowError('A yes or no cannot be used as a number.')
    try:
        return value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except InvalidOperation:
        raise RowError('The value is not a number.') from None


def evaluate(node: Mapping[str, Any], row: Mapping[str, Any]) -> Any:
    if 'col' in node:
        if node['col'] not in row:
            raise RowError('There is no column %s.' % node['col'])
        return row[node['col']]
    if 'const' in node:
        return node['const']
    fn, args = node['fn'], [evaluate(a, row) for a in node['args']]
    if fn == 'coalesce':
        return next((a for a in args if a is not None), None)
    if fn == 'concat':
        return None if any(a is None for a in args) else ''.join(str(a) for a in args)
    if fn in ('upper', 'lower', 'trim'):
        return None if args[0] is None else getattr(str(args[0]), {'upper': 'upper', 'lower': 'lower', 'trim': 'strip'}[fn])()
    if fn == 'cast':
        if args[0] is None:
            return None
        got, why = convert(args[0], {'integer': 'integer', 'decimal': 'numeric', 'text': 'text', 'boolean': 'boolean', 'date': 'date', 'timestamp': 'timestamp'}[node['to']], True)
        if why:
            raise RowError(why)
        return got
    if any(a is None for a in args):
        return None
    a, b = _num(args[0]), _num(args[1])
    if fn == 'add':
        return a + b
    if fn == 'sub':
        return a - b
    if fn == 'mul':
        return a * b
    if b == 0:
        raise RowError('Division by zero.')
    return a / b


def _comparable(a: Any, b: Any) -> tuple[Any, Any]:
    if isinstance(a, (int, float, Decimal)) and not isinstance(a, bool) or isinstance(b, (int, float, Decimal)) and not isinstance(b, bool):
        return _num(a), _num(b)
    return (a, b) if type(a) is type(b) else (str(a), str(b))


def _holds(cond: Mapping[str, Any], row: Mapping[str, Any]) -> bool:
    if cond['column'] not in row:
        raise RowError('There is no column %s.' % cond['column'])
    value, how = row[cond['column']], cond['cmp']
    if how == 'is_null':
        return value is None
    if how == 'not_null':
        return value is not None
    if how in ('in', 'not_in'):
        found = value is not None and any((lambda x, y: x == y)(*_comparable(value, v)) for v in cond['value'])
        return found if how == 'in' else not found
    if value is None or cond.get('value') is None:
        return False                                          # a comparison with nothing is not true (as in SQL)
    if how in ('contains', 'starts_with'):
        return (str(cond['value']) in str(value)) if how == 'contains' else str(value).startswith(str(cond['value']))
    a, b = _comparable(value, cond['value'])
    try:
        return {'=': a == b, '!=': a != b, '<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[how]
    except TypeError:
        raise RowError('The values cannot be compared.') from None


def _sort_key(value: Any):
    if value is None:
        return (1, 0, '')
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        return (0, 0, Decimal(str(value)))
    return (0, 1, str(value))


def apply_steps(columns: list, rows: list, steps: Sequence[Mapping[str, Any]], load: Callable[[Mapping[str, Any]], tuple], on_error: str = 'stop') -> dict[str, Any]:
    """``{'columns', 'rows', 'rejected': [{row, step, reason}], 'rejected_count', 'counts': [rows after each step]}``. ``load`` reads the other table of a join or a union."""
    rejected: list[dict[str, Any]] = []
    count = 0
    counts = []
    data = [dict(zip(columns, r)) for r in rows]
    numbers = list(range(1, len(data) + 1))
    cols = list(columns)

    def reject(number: int, step: int, error: Exception) -> None:
        nonlocal count
        count += 1
        if len(rejected) < SHOWN:
            rejected.append({'row': number, 'step': step, 'reason': str(error)})
        if on_error == 'stop':
            raise PipelineRefused('Row %d was rejected at step %d: %s The run stops. Fix the pipeline, or choose to skip rejected rows.' % (number, step, error))
    for index, step in enumerate(steps, 1):
        op = step['op']
        if op == 'filter':
            kept, kept_n = [], []
            for n, row in zip(numbers, data):
                try:
                    results = [_holds(c, row) for c in step['conditions']]
                except RowError as error:
                    reject(n, index, error)
                    continue
                if (all(results) if step['match'] == 'all' else any(results)):
                    kept.append(row)
                    kept_n.append(n)
            data, numbers = kept, kept_n
        elif op == 'project':
            missing = [c for c in step['columns'] if c not in cols]
            if missing:
                raise PipelineRefused('Step %d: there is no column %s.' % (index, missing[0]))
            data = [{c: r[c] for c in step['columns']} for r in data]
            cols = list(step['columns'])
        elif op == 'map':
            kept, kept_n = [], []
            for n, row in zip(numbers, data):
                try:
                    new = dict(row)
                    for out in step['outputs']:
                        new[out['name']] = evaluate(out['expr'], new)
                except RowError as error:
                    reject(n, index, error)
                    continue
                kept.append(new)
                kept_n.append(n)
            data, numbers = kept, kept_n
            cols += [o['name'] for o in step['outputs'] if o['name'] not in cols]
        elif op == 'sort':
            for b in step['by']:
                if b['column'] not in cols:
                    raise PipelineRefused('Step %d: there is no column %s.' % (index, b['column']))
            order = list(range(len(data)))
            for b in reversed(step['by']):                                              # stable sorts from the last key to the first
                order.sort(key=lambda i, c=b['column']: _sort_key(data[i][c]), reverse=b['desc'])
            data, numbers = [data[i] for i in order], [numbers[i] for i in order]
        elif op == 'aggregate':
            for c in step['group_by'] + [m['column'] for m in step['measures'] if m.get('column')]:
                if c not in cols:
                    raise PipelineRefused('Step %d: there is no column %s.' % (index, c))
            groups: dict[tuple, list] = {}
            for row in data:
                groups.setdefault(tuple(row[g] for g in step['group_by']), []).append(row)
            out_rows = []
            for key, members in groups.items():
                row = dict(zip(step['group_by'], key))
                for m in step['measures']:
                    values = [r[m['column']] for r in members if m.get('column') and r[m['column']] is not None]
                    if m['fn'] == 'count':
                        row[m['name']] = len(members) if not m.get('column') else len(values)
                    elif not values:
                        row[m['name']] = None
                    else:
                        try:
                            nums = [_num(v) for v in values] if m['fn'] in ('sum', 'avg') else None
                        except RowError as error:
                            raise PipelineRefused('Step %d: %s' % (index, error)) from None
                        row[m['name']] = (sum(nums) if m['fn'] == 'sum' else sum(nums) / len(nums)) if nums else (min if m['fn'] == 'min' else max)(values, key=_sort_key)
                out_rows.append(row)
            data, numbers = out_rows, list(range(1, len(out_rows) + 1))
            cols = step['group_by'] + [m['name'] for m in step['measures']]
        elif op == 'join':
            o_cols, o_rows = load(step['with_'])
            for pair in step['on']:
                if pair['left'] not in cols or pair['right'] not in o_cols:
                    raise PipelineRefused('Step %d: a column to match does not exist.' % index)
            take = step['take'] or [c for c in o_cols if c not in [p['right'] for p in step['on']]]
            if any(t not in o_cols for t in take):
                raise PipelineRefused('Step %d: the other table has no column %s.' % (index, next(t for t in take if t not in o_cols)))
            lookup: dict[tuple, list] = {}
            for r in o_rows:
                d = dict(zip(o_cols, r))
                lookup.setdefault(tuple(str(d[p['right']]) if d[p['right']] is not None else None for p in step['on']), []).append(d)
            names = [t if t not in cols else t + '_2' for t in take]
            out_rows, out_n = [], []
            for n, row in zip(numbers, data):
                key = tuple(str(row[p['left']]) if row[p['left']] is not None else None for p in step['on'])
                found = [] if None in key else lookup.get(key, [])
                if not found and step['kind'] == 'left':
                    out_rows.append({**row, **{nm: None for nm in names}})
                    out_n.append(n)
                for d in found:
                    out_rows.append({**row, **{nm: d[t] for nm, t in zip(names, take)}})
                    out_n.append(n)
            data, numbers = out_rows, out_n
            cols = cols + names
        else:
            o_cols, o_rows = load(step['with_'])
            if sorted(o_cols) != sorted(cols):
                raise PipelineRefused('Step %d: a union needs the same columns on both sides.' % index)
            base = len(data)
            data = data + [dict(zip(o_cols, r)) for r in o_rows]
            numbers = numbers + list(range(base + 1, base + len(o_rows) + 1))
        if len(data) > MAX_ROWS * 5:
            raise PipelineRefused('Step %d produced more than %d rows. A pipeline is bounded; filter first or join on a key.' % (index, MAX_ROWS * 5))
        counts.append(len(data))
    return {'columns': cols, 'rows': [[r.get(c) for c in cols] for r in data], 'rejected': rejected, 'rejected_count': count, 'counts': counts}


def fit_target(columns: list, rows: list, target_columns: Sequence[Mapping[str, Any]], on_error: str) -> dict[str, Any]:
    """Convert the output to the target table's column types: ``{'columns': [target names], 'rows', 'rejected', 'rejected_count', 'missing_required'}``."""
    by_name = {c['name'].lower(): c for c in target_columns}
    pairs = []
    for c in columns:
        match = by_name.get(c.lower())
        if match is None:
            raise PipelineRefused('The target table has no column %s. Add it to the table, or take it out of the pipeline.' % c)
        if family(match['type'])[0] == 'other':
            raise PipelineRefused('The target column %s holds binary or structured data that a pipeline does not write.' % match['name'])
        pairs.append(match)
    missing = [c['name'] for c in target_columns if c['name'].lower() not in {x.lower() for x in columns} and not c.get('nullable', True)]
    out, rejected, count = [], [], 0
    for number, row in enumerate(rows, 1):
        converted, bad = [], None
        for value, c in zip(row, pairs):
            got, why = convert(value, c['type'], c.get('nullable', True))
            if why:
                bad = (c['name'], why)
                break
            converted.append(got)
        if bad:
            count += 1
            if len(rejected) < SHOWN:
                rejected.append({'row': number, 'step': 0, 'reason': '%s: %s' % bad})
            if on_error == 'stop':
                raise PipelineRefused('Output row %d does not fit the target (%s: %s) The run stops. Fix the pipeline, or choose to skip rejected rows.' % (number, bad[0], bad[1]))
        else:
            out.append(converted)
    return {'columns': [c['name'] for c in pairs], 'rows': out, 'rejected': rejected, 'rejected_count': count, 'missing_required': missing}
