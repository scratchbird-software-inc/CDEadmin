##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Displays of a job (docs/BI_JOB_MODEL.md section 5 and 10 of the DDN change request).

A display is a configured DDN surface over one or more datasources of the job.  This first slice binds one datasource to a
chart, table or KPI view with a column mapping; the server turns the datasource's rows into a DDN document (a ``data`` block
and a view in the profile of the chosen chart) that the shared DDN viewer draws.  The full Metabase and Superset option set is
added as typed properties on these views, family by family.  A display never holds a credential or a connection detail.
"""

from __future__ import annotations

import datetime
import decimal
import re
from typing import Any, Mapping, Sequence

from pgadmin.cdeadmin.design_store.bi_ddn import (
    CHART_PROFILE_MAP, DEFAULT_DIALECT, _chart_projection_options, _emit_chart_view, _emit_data_block, default_question_model,
    question_to_ddn,
)

from .datasource import reject_credentials
from .errors import BIJobError

CHART_TYPES = tuple(CHART_PROFILE_MAP)
#: What a click on a mark of a display does on a dashboard: filter the other cards, only emphasise the mark, or nothing.
CLICK_MODES = ('cross_filter', 'highlight', 'none')
SORTS = ('none', 'value_desc', 'value_asc', 'label_asc', 'label_desc')
MAX_TOP_N = 500
MAX_RULES = 20
MAX_SERIES = 8
MAX_CATEGORIES = 12
STACKS = ('stacked', 'grouped', 'percent')
MAX_TITLE = 80
RULE_OPERATORS = ('>', '>=', '<', '<=', '=', '!=', 'between', 'contains', 'starts_with', 'ends_with', 'is_empty', 'not_empty')
_NUMERIC_OPS = ('>', '>=', '<', '<=', 'between')
_TEXT_OPS = ('contains', 'starts_with', 'ends_with')
_COLOR = re.compile(r'^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$')
MAX_ROWS = 2000
_NAME = re.compile(r'^[A-Za-z_][A-Za-z0-9_ .-]{0,119}$')


def normalize_display(raw: Mapping, datasource_names: Sequence[str]) -> dict:
    """Validate a display against the job's datasources and return its normalised form."""
    if not isinstance(raw, Mapping):
        raise BIJobError('a display must be an object', path='display')
    reject_credentials(raw, 'display')
    name = str(raw.get('name') or '').strip()
    if not _NAME.match(name):
        raise BIJobError('a display needs a name (letters, digits, space, dot, dash or underscore)', path='display.name')
    chart = str(raw.get('chart_type') or 'table')
    if chart not in CHART_PROFILE_MAP:
        raise BIJobError(f'chart type must be one of {", ".join(CHART_TYPES)}', path='display.chart_type')
    sources = [str(s) for s in (raw.get('datasources') or [])]
    if len(sources) != 1:
        raise BIJobError('a display uses one datasource in this version', path='display.datasources')
    if sources[0] not in datasource_names:
        raise BIJobError(f'unknown datasource {sources[0]}', path='display.datasources')
    mapping = dict(raw.get('mapping') or {})
    aggregate = _normalize_aggregate(raw.get('aggregate'))
    options = normalize_options(raw.get('options'))
    click = str(raw.get('click') or 'cross_filter')
    if click not in CLICK_MODES:
        raise BIJobError(f'click behaviour must be one of {", ".join(CLICK_MODES)}', path='display.click')
    out = {
        'id': str(raw.get('id') or ''), 'name': name, 'kind': 'chart' if chart not in ('table', 'pivot') else 'table',
        'chart_type': chart, 'datasources': sources,
        'mapping': {k: str(mapping[k]) for k in ('x', 'y') if mapping.get(k)},
        'title': str(raw.get('title') or name)[:200], 'description': str(raw.get('description') or '')[:2000],
        'row_limit': min(int(raw.get('row_limit') or MAX_ROWS), MAX_ROWS),
    }
    if aggregate:
        out['aggregate'] = aggregate
    if click != 'cross_filter':
        out['click'] = click
    if options:
        out['options'] = options
    return out


AGGREGATES = ('count', 'sum', 'avg', 'min', 'max')


def normalize_options(raw: Any) -> dict:
    """The typed presentation options of a display; only what differs from the defaults is kept.

    ``sort`` and ``top_n`` arrange the categories; ``number_format`` (decimals, prefix, suffix, compact, percent), ``show_values`` and a single ``color``
    change how the chart card draws.  Anything else is refused: options are typed, never free text.
    """
    if not raw:
        return {}
    if not isinstance(raw, Mapping):
        raise BIJobError('options must be an object', path='display.options')
    reject_credentials(raw, 'display.options')
    unknown = sorted(set(raw) - {'sort', 'top_n', 'number_format', 'show_values', 'color', 'conditional_formatting', 'x_title', 'y_title', 'y_min', 'y_max', 'goal', 'stack', 'legend'})
    if unknown:
        raise BIJobError(f'unknown display option: {", ".join(unknown)}', path='display.options')
    out: dict[str, Any] = {}
    sort = str(raw.get('sort') or 'none')
    if sort not in SORTS:
        raise BIJobError(f'sort must be one of {", ".join(SORTS)}', path='display.options.sort')
    if sort != 'none':
        out['sort'] = sort
    top = raw.get('top_n')
    if top not in (None, ''):
        if isinstance(top, bool) or not isinstance(top, (int, float)) or int(top) != top or not 1 <= int(top) <= MAX_TOP_N:
            raise BIJobError(f'top_n must be a whole number from 1 to {MAX_TOP_N}', path='display.options.top_n')
        out['top_n'] = int(top)
    if 'show_values' in raw:
        if not isinstance(raw['show_values'], bool):
            raise BIJobError('show_values must be true or false', path='display.options.show_values')
        if raw['show_values'] is False:
            out['show_values'] = False
    color = str(raw.get('color') or '').strip()
    if color:
        if not _COLOR.match(color):
            raise BIJobError('color must be a hex colour such as #2563eb', path='display.options.color')
        if len(color) == 4:
            color = '#' + ''.join(c * 2 for c in color[1:])
        out['color'] = color.lower()
    for key in ('x_title', 'y_title'):
        if raw.get(key) is not None:
            title = str(raw[key]).strip()
            if len(title) > MAX_TITLE or any(ord(c) < 32 for c in title):
                raise BIJobError(f'{key} is a line of text of up to {MAX_TITLE} characters', path=f'display.options.{key}')
            if title:
                out[key] = title
    if raw.get('stack') not in (None, '', 'stacked'):
        if raw['stack'] not in STACKS:
            raise BIJobError(f'stack must be one of {", ".join(STACKS)}', path='display.options.stack')
        out['stack'] = raw['stack']                             # stacked is the default and is not stored
    if 'legend' in raw:
        if not isinstance(raw['legend'], bool):
            raise BIJobError('legend must be true or false', path='display.options.legend')
        if raw['legend'] is False:
            out['legend'] = False
    for key in ('y_min', 'y_max'):
        if raw.get(key) is not None and raw.get(key) != '':
            number = _number_or_none(raw[key])
            if number is None:
                raise BIJobError(f'{key} is a number', path=f'display.options.{key}')
            out[key] = int(number) if number == int(number) else number
    if 'y_min' in out and 'y_max' in out and out['y_min'] >= out['y_max']:
        raise BIJobError('the lowest value must be below the highest', path='display.options.y_min')
    goal = raw.get('goal')
    if goal:
        if not isinstance(goal, Mapping) or set(goal) - {'value', 'label'}:
            raise BIJobError('a goal takes a value and a label', path='display.options.goal')
        value = _number_or_none(goal.get('value'))
        label = str(goal.get('label') or '').strip()
        if value is None or len(label) > MAX_TITLE or any(ord(c) < 32 for c in label):
            raise BIJobError(f'a goal needs a number and may have a label of up to {MAX_TITLE} characters', path='display.options.goal')
        out['goal'] = {'value': int(value) if value == int(value) else value, **({'label': label} if label else {})}
    nf = raw.get('number_format')
    if nf:
        if not isinstance(nf, Mapping) or set(nf) - {'decimals', 'prefix', 'suffix', 'compact', 'percent'}:
            raise BIJobError('number_format takes decimals, prefix, suffix, compact and percent', path='display.options.number_format')
        fmt: dict[str, Any] = {}
        decimals = nf.get('decimals')
        if decimals not in (None, ''):
            if isinstance(decimals, bool) or not isinstance(decimals, (int, float)) or int(decimals) != decimals or not 0 <= int(decimals) <= 6:
                raise BIJobError('decimals must be a whole number from 0 to 6', path='display.options.number_format.decimals')
            fmt['decimals'] = int(decimals)
        for key, limit in (('prefix', 8), ('suffix', 12)):
            text = str(nf.get(key) or '')
            if len(text) > limit or any(ord(c) < 32 or ord(c) == 127 for c in text):
                raise BIJobError(f'{key} is at most {limit} characters', path=f'display.options.number_format.{key}')
            if text:
                fmt[key] = text
        for key in ('compact', 'percent'):
            if key in nf and not isinstance(nf[key], bool):
                raise BIJobError(f'{key} must be true or false', path=f'display.options.number_format.{key}')
            if nf.get(key):
                fmt[key] = True
        if fmt:
            out['number_format'] = fmt
    rules = normalize_rules(raw.get('conditional_formatting'))
    if rules:
        out['conditional_formatting'] = rules
    return out


def _number_or_none(value: Any) -> float | None:
    if isinstance(value, bool) or value is None or value == '':
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float('inf') else None


def normalize_rules(raw: Any) -> list[dict]:
    """Conditional formatting rules of a table: each colours the cells of one column (or, with ``row``, the whole row) when its test holds.

    A rule is ``{column, operator, value, value2, color, row}``; the first rule that holds for a cell decides its colour.  Numbers are compared
    as numbers, text as text; a rule whose column is not in the table is simply never applied.
    """
    if not raw:
        return []
    if not isinstance(raw, (list, tuple)) or len(raw) > MAX_RULES:
        raise BIJobError(f'conditional formatting is a list of at most {MAX_RULES} rules', path='display.options.conditional_formatting')
    out = []
    for i, rule in enumerate(raw):
        path = f'display.options.conditional_formatting[{i}]'
        if not isinstance(rule, Mapping) or set(rule) - {'column', 'operator', 'value', 'value2', 'color', 'row'}:
            raise BIJobError('a rule takes column, operator, value, value2, color and row', path=path)
        column = str(rule.get('column') or '').strip()
        if not column or len(column) > 128 or any(ord(c) < 32 for c in column):
            raise BIJobError('a rule needs the column it colours', path=f'{path}.column')
        operator = str(rule.get('operator') or '')
        if operator not in RULE_OPERATORS:
            raise BIJobError(f'the operator must be one of {", ".join(RULE_OPERATORS)}', path=f'{path}.operator')
        color = str(rule.get('color') or '').strip()
        if not _COLOR.match(color):
            raise BIJobError('a rule needs a hex colour such as #fde68a', path=f'{path}.color')
        if len(color) == 4:
            color = '#' + ''.join(c * 2 for c in color[1:])
        entry: dict[str, Any] = {'column': column, 'operator': operator, 'color': color.lower()}
        if operator in _NUMERIC_OPS:
            value = _number_or_none(rule.get('value'))
            if value is None:
                raise BIJobError('this operator compares with a number', path=f'{path}.value')
            entry['value'] = int(value) if value == int(value) else value
            if operator == 'between':
                high = _number_or_none(rule.get('value2'))
                if high is None:
                    raise BIJobError('between needs two numbers', path=f'{path}.value2')
                entry['value2'] = int(high) if high == int(high) else high
        elif operator in ('=', '!=') or operator in _TEXT_OPS:
            text = rule.get('value')
            if text is None or isinstance(text, bool) or str(text) == '' or len(str(text)) > 200:
                raise BIJobError('this operator compares with a value of up to 200 characters', path=f'{path}.value')
            number = _number_or_none(text)
            entry['value'] = (int(number) if number == int(number) else number) if number is not None and operator in ('=', '!=') else str(text)
        if rule.get('row'):
            if not isinstance(rule['row'], bool):
                raise BIJobError('row must be true or false', path=f'{path}.row')
            entry['row'] = True
        out.append(entry)
    return out


def _holds(rule: Mapping, cell: Any) -> bool:
    op, want = rule['operator'], rule.get('value')
    if op == 'is_empty':
        return cell is None or str(cell) == ''
    if op == 'not_empty':
        return not (cell is None or str(cell) == '')
    if op in _TEXT_OPS:
        text, needle = str('' if cell is None else cell).lower(), str(want).lower()
        return needle in text if op == 'contains' else text.startswith(needle) if op == 'starts_with' else text.endswith(needle)
    have = _number_or_none(cell)
    if op in ('=', '!='):
        same = have is not None and isinstance(want, (int, float)) and have == float(want) if isinstance(want, (int, float)) \
            else str('' if cell is None else cell).lower() == str(want).lower()
        return same if op == '=' else not same
    if have is None:
        return False
    if op == 'between':
        low, high = sorted((float(want), float(rule['value2'])))
        return low <= have <= high
    want = float(want)
    return {'>': have > want, '>=': have >= want, '<': have < want, '<=': have <= want}[op]


def cell_fills(rules: Sequence[Mapping], headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[list[str | None]] | None:
    """The fill colour of every cell of the rows, from the first rule that holds for it; ``None`` when no cell is coloured."""
    if not rules:
        return None
    index = {h: i for i, h in enumerate(headers)}
    fills: list[list[str | None]] = []
    painted = False
    for row in rows:
        line: list[str | None] = []
        for header in headers:
            color = None
            for rule in rules:                                  # in order: the first rule that holds for this cell decides
                column = index.get(rule['column'])
                if column is None or (not rule.get('row') and rule['column'] != header):
                    continue
                if _holds(rule, row[column] if column < len(row) else None):
                    color = rule['color']
                    break
            line.append(color)
        painted = painted or any(line)
        fills.append(line)
    return fills if painted else None


def _normalize_aggregate(raw: Any) -> dict:
    """``{group_by?, function, value?}``: reduce a column with a function, per group when ``group_by`` is given (empty when absent)."""
    if not raw:
        return {}
    if not isinstance(raw, Mapping):
        raise BIJobError('aggregate must be an object', path='display.aggregate')
    group = str(raw.get('group_by') or '').strip()
    function = str(raw.get('function') or 'count').lower()
    value = str(raw.get('value') or '').strip()
    if function not in AGGREGATES:
        raise BIJobError(f'aggregate function must be one of {", ".join(AGGREGATES)}', path='display.aggregate.function')
    if function != 'count' and not value:
        raise BIJobError(f'{function} needs a value column', path='display.aggregate.value')
    series = str(raw.get('series_by') or '').strip()
    if series and (not group or series == group):
        raise BIJobError('a series column needs a different grouping column', path='display.aggregate.series_by')
    return {**({'group_by': group} if group else {}), **({'series_by': series} if series else {}), 'function': function, **({'value': value} if value else {})}


def _reduce(function: str, values: Sequence[Any], counting_rows: bool) -> Any:
    if function == 'count':
        return len(values) if counting_rows else sum(1 for v in values if v is not None)
    numbers = [float(v) for v in values if _is_number(v)]
    if not numbers:
        return None
    result = {'sum': sum(numbers), 'avg': sum(numbers) / len(numbers), 'min': min(numbers), 'max': max(numbers)}[function]
    return int(result) if float(result).is_integer() else result


def aggregate_rows(aggregate: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> tuple[list[str], list[list[Any]]]:
    """Reduce ``value`` with ``function``, per ``group_by`` group; without a group column the whole datasource gives one row."""
    if not aggregate:
        return list(columns), [list(r) for r in rows]
    names = list(columns)
    group, function, value = aggregate.get('group_by'), aggregate['function'], aggregate.get('value')
    series = aggregate.get('series_by')
    for key, column in (('group_by', group), ('series_by', series), ('value', value)):
        if column and column not in names:
            raise BIJobError(f'column {column} is not in the datasource', path=f'display.aggregate.{key}')
    vi = names.index(value) if value else None
    measure = f'{function}_{value}' if value and function != 'count' else 'count'
    if not group:
        return [measure], [[_reduce(function, [r[vi] if vi is not None else 1 for r in rows], vi is None)]]
    gi = names.index(group)
    if series:
        si = names.index(series)
        cells: dict[tuple, list[Any]] = {}
        for row in rows:
            cells.setdefault((row[gi], row[si]), []).append(row[vi] if vi is not None else 1)
        triples = [[g, sr, _reduce(function, values, vi is None)] for (g, sr), values in cells.items()]
        triples.sort(key=lambda r: (r[0] is None, str(r[0]), r[1] is None, str(r[1])))
        return [group, series, measure], triples
    groups: dict[Any, list[Any]] = {}
    for row in rows:
        groups.setdefault(row[gi], []).append(row[vi] if vi is not None else 1)
    out = [[key, _reduce(function, values, vi is None)] for key, values in groups.items()]
    out.sort(key=lambda r: (r[0] is None, str(r[0])))
    return [group, measure], out


def _is_number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, (int, float, decimal.Decimal)):
        return True
    if isinstance(value, str):
        try:
            float(value)
            return value.strip() != ''
        except ValueError:
            return False
    return False


def column_types(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[str]:
    """``number`` when every present value is numeric, otherwise ``text``."""
    out = []
    for index in range(len(columns)):
        values = [r[index] for r in rows if index < len(r) and r[index] is not None]
        out.append('number' if values and all(_is_number(v) for v in values) else 'text')
    return out


def _cell(value: Any, kind: str) -> Any:
    if value is None:
        return 0 if kind == 'number' else ''
    if kind == 'number':
        number = float(value)
        return int(number) if number.is_integer() else number
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    return str(value)


def display_ddn(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    """The DDN document of a display: a ``data`` block of the rows and a view in the chart's profile."""
    shown = [c for c in columns if not str(c).startswith('_')]
    keep = [i for i, c in enumerate(columns) if c in shown]
    data_rows = [[r[i] for i in keep] for r in rows[:display.get('row_limit', MAX_ROWS)]]
    types = column_types(shown, data_rows)
    cols = [{'id': name, 'type': kind} for name, kind in zip(shown, types)]
    body = [[f'r_{n + 1}', *[_cell(v, types[i]) for i, v in enumerate(row)]] for n, row in enumerate(data_rows)]
    data_columns = [{'id': 'row_id', 'type': 'text'}, *cols]
    mapping = display.get('mapping') or {}
    for key in ('x', 'y'):
        if mapping.get(key) and mapping[key] not in shown:
            raise BIJobError(f'column {mapping[key]} is not in the datasource', path=f'display.mapping.{key}')
    profile, options = _chart_projection_options(display['chart_type'], data_columns, mapping)
    lines = [f'version {DEFAULT_DIALECT}', f'// ScratchRobin BI job display: {display["name"]}', '']
    lines.extend(_emit_data_block('display_data', data_columns, body))
    lines.extend(_emit_chart_view('display_view', display.get('title') or display['name'], profile, 'display_data', options))
    return '\n'.join(lines).rstrip() + '\n'


#: The viewer draws a chart card for a BI question document; it shows at most this many rows of it.
VIEWER_ROWS = 24


def _category_totals(function: str, triples: Sequence[Sequence[Any]]) -> list[list[Any]]:
    """One row per category: the sum of its series for count and sum, the largest of them for avg, min and max (which do not add up)."""
    totals: dict[Any, list[float]] = {}
    for category, _series, value in triples:
        totals.setdefault(category, []).append(_number(value))
    out = []
    for category, values in totals.items():
        total = sum(values) if function in ('count', 'sum') else max(values)
        out.append([category, int(total) if float(total).is_integer() else total])
    return out


def _series_of(triples: Sequence[Sequence[Any]], categories: Sequence[Any], aggregate: Mapping) -> dict | None:
    """The series of a split display for the categories the card shows: ``{names, categories, values[series][category], cut}``."""
    shown = [str(c) for c in list(categories)[:MAX_CATEGORIES]]
    by_series: dict[str, dict[str, float]] = {}
    for category, name, value in triples:
        by_series.setdefault('' if name is None else str(name), {})[('' if category is None else str(category))] = _number(value)
    ranked = sorted(by_series, key=lambda n: (-sum(by_series[n].get(c, 0.0) for c in shown), n))
    kept = ranked[:MAX_SERIES]
    if not kept or not shown:
        return None
    clean = lambda v: int(v) if float(v).is_integer() else v      # noqa: E731
    return {'names': kept, 'categories': shown, 'values': [[clean(by_series[n].get(c, 0.0)) for c in shown] for n in kept], 'cut': len(ranked) - len(kept),
            'additive': aggregate['function'] in ('count', 'sum')}


def _layout(display: Mapping, shown: Sequence[str], types: Sequence[str]) -> tuple[list[int], list[int], list[int]]:
    """Which columns are dimensions and measures in a display's chart, and in what order the card reads them.

    The card reads the first dimension as the category and the last measure as the value, so the mapping decides the order:
    X leads (a dimension, even when numeric), Y closes the measures.
    """
    mapping = display.get('mapping') or {}
    for key in ('x', 'y'):
        if mapping.get(key) and mapping[key] not in shown:
            raise BIJobError(f'column {mapping[key]} is not in the datasource', path=f'display.mapping.{key}')
    x = shown.index(mapping['x']) if mapping.get('x') else None
    y = shown.index(mapping['y']) if mapping.get('y') else None
    dim_ix = ([x] if x is not None else []) + [i for i, t in enumerate(types) if t == 'text' and i != x]
    meas_ix = [i for i, t in enumerate(types) if t == 'number' and i != x and i != y]
    if y is not None and y not in dim_ix:
        meas_ix.append(y)
    return dim_ix, meas_ix, dim_ix + meas_ix


def _number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _arrange(rows: Sequence[Sequence[Any]], order: Sequence[int], options: Mapping) -> list:
    """The rows sorted and cut as the display's options say: by the category the card reads first, or by its value (the second column)."""
    out = [list(r) for r in rows]
    sort = options.get('sort') or 'none'
    if sort != 'none' and order:
        if sort.startswith('value') and len(order) > 1:
            out.sort(key=lambda r: _number(r[order[1]]), reverse=sort == 'value_desc')
        elif sort.startswith('label'):
            out.sort(key=lambda r: '' if r[order[0]] is None else str(r[order[0]]).lower(), reverse=sort == 'label_desc')
    return out[:options['top_n']] if options.get('top_n') else out


def category_of(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> str | None:
    """The column a click on a mark of the display stands for: the first column the card reads (its category), if any."""
    shown = [c for c in columns if not str(c).startswith('_')]
    if not shown:
        return None
    keep = [i for i, c in enumerate(columns) if c in shown]
    types = column_types(shown, [[r[i] for i in keep] for r in rows[:VIEWER_ROWS]])
    order = _layout(display, shown, types)[2]
    return shown[order[0]] if order else None


def viewer_ddn(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> str:
    """The document the shared DDN viewer draws for a display.

    The viewer's scene engine turns a BI question document into a chart card, so the display is written in that shape: text columns
    become the question's dimensions and numeric columns its measures, and the rows are the preview.  The plain chart view of
    ``display_ddn`` is the export form.
    """
    triples = None
    if (display.get('aggregate') or {}).get('series_by') and len(columns) == 3:
        triples = [list(r) for r in rows]                       # (category, series, value): the card is given category totals and the series apart
        rows, columns = _category_totals(display['aggregate']['function'], triples), [columns[0], columns[2]]
    shown = [c for c in columns if not str(c).startswith('_')]
    keep = [i for i, c in enumerate(columns) if c in shown]
    all_rows = [[r[i] for i in keep] for r in rows]
    types = column_types(shown, all_rows)
    mapping = display.get('mapping') or {}
    dim_ix, meas_ix, order = _layout(display, shown, types)
    options = display.get('options') or {}
    data_rows = _arrange(all_rows, order, options)[:VIEWER_ROWS]            # arranged before the card's row limit, so "top 5" is the real top 5
    alias = re.sub(r'[^A-Za-z0-9_]', '_', display['datasources'][0]) or 'data'
    dims = [{'column': [alias, shown[i]], 'alias': shown[i]} for i in dim_ix]
    measures = [{'function': 'sum', 'column': [alias, shown[i]], 'alias': shown[i]} for i in meas_ix]
    if not dims and not measures:
        raise BIJobError('the datasource has no columns to draw', path='display')
    counted = not measures                                      # nothing numeric: count the rows instead
    if counted:
        measures = [{'function': 'count', 'column': [alias, shown[0]], 'alias': 'rows'}]
    preview = [[(str(r[i]) if i in dim_ix else _cell(r[i], types[i])) if r[i] is not None else ('' if i in dim_ix else 0) for i in order]
               + ([1] if counted else []) for r in data_rows]
    settings = {k: mapping[k] for k in ('x', 'y') if mapping.get(k)}
    settings.update({k: options[k] for k in ('number_format', 'show_values', 'color', 'x_title', 'y_title', 'y_min', 'y_max', 'goal', 'stack', 'legend') if k in options})      # how the card draws
    if triples is not None:
        series = _series_of(triples, [r[0] for r in preview], display['aggregate'])
        if series:
            settings['series'] = series
    fills = cell_fills(options.get('conditional_formatting') or [], [d['alias'] for d in dims] + [m['alias'] for m in measures], preview)
    if fills:
        settings['cell_fills'] = fills
    model = default_question_model(
        display.get('title') or display['name'], endpoint_id='job-display',
        sbsql={'from': {'relation': ['job', display['datasources'][0]], 'alias': alias}, 'columns': dims, 'measures': measures, 'limit': VIEWER_ROWS},
        visualization={'type': display['chart_type'], 'settings': settings}, preview_rows=preview)
    return question_to_ddn(model)[0]


MAX_DASHBOARD_DISPLAYS = 24


def normalize_dashboard(raw: Mapping, display_names: Sequence[str]) -> dict:
    """A dashboard composes displays of the job in a grid and offers column filters over their datasources."""
    if not isinstance(raw, Mapping):
        raise BIJobError('a dashboard must be an object', path='dashboard')
    reject_credentials(raw, 'dashboard')
    name = str(raw.get('name') or '').strip()
    if not _NAME.match(name):
        raise BIJobError('a dashboard needs a name (letters, digits, space, dot, dash or underscore)', path='dashboard.name')
    shown = [str(d) for d in (raw.get('displays') or [])]
    if not shown or len(shown) > MAX_DASHBOARD_DISPLAYS or len(set(shown)) != len(shown):
        raise BIJobError(f'a dashboard shows 1 to {MAX_DASHBOARD_DISPLAYS} different displays', path='dashboard.displays')
    for d in shown:
        if d not in display_names:
            raise BIJobError(f'unknown display {d}', path='dashboard.displays')
    columns = int(raw.get('columns') or 2)
    if not 1 <= columns <= 4:
        raise BIJobError('a dashboard has 1 to 4 columns', path='dashboard.columns')
    filters, seen = [], set()
    for f in raw.get('filters') or []:
        column = str((f or {}).get('column') or '').strip()
        if not column or column in seen:
            raise BIJobError('each filter needs its own column', path='dashboard.filters')
        seen.add(column)
        filters.append({'column': column, 'label': str(f.get('label') or column)[:80]})
    return {'id': str(raw.get('id') or ''), 'name': name, 'title': str(raw.get('title') or name)[:200],
            'displays': shown, 'columns': columns, 'filters': filters}


def apply_filters(values: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> list:
    """Keep rows whose value in each filtered column is one of the chosen values; a filter on a column the datasource lacks is ignored."""
    tests = []
    for column, chosen in (values or {}).items():
        wanted = [str(v) for v in (chosen if isinstance(chosen, (list, tuple)) else [chosen]) if v not in (None, '')]
        if wanted and column in columns:
            tests.append((list(columns).index(column), set(wanted)))
    return [r for r in rows if all(str(r[i]) in wanted for i, wanted in tests)]


def distinct_values(wanted: Sequence[str], columns: Sequence[str], rows: Sequence[Sequence[Any]], *, limit: int = 200) -> dict:
    """The distinct non-empty values (as text, sorted) of the wanted columns that the datasource has."""
    out = {}
    for column in wanted:
        if column in columns:
            i = list(columns).index(column)
            out[column] = sorted({str(r[i]) for r in rows if r[i] not in (None, '')})[:limit]
    return out


MAX_DRILL_ROWS = 1000


def detail_rows(filters: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]], *, limit: int = 200) -> dict:
    """The underlying rows of a display for a drill-through: the datasource's rows under every active filter, as they are (not grouped).

    Internal columns (those starting with ``_``) are left out.  ``applied`` lists the filters that matched a column of the datasource;
    ``ignored`` those that did not, so the dialog can say what it could and could not carry over.
    """
    limit = max(1, min(int(limit or 200), MAX_DRILL_ROWS))
    shown = [c for c in columns if not str(c).startswith('_')]
    keep = [i for i, c in enumerate(columns) if c in shown]
    chosen = {c: v for c, v in (filters or {}).items() if v not in (None, '', [])}
    applied = {c: v for c, v in chosen.items() if c in shown}
    matched = apply_filters(applied, columns, rows)
    return {'columns': shown, 'rows': [[r[i] for i in keep] for r in matched[:limit]], 'row_count': len(matched), 'truncated': len(matched) > limit,
            'applied': applied, 'ignored': sorted(set(chosen) - set(applied))}
