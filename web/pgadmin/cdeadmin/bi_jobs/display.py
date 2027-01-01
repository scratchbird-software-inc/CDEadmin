##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Displays of a job (docs/ANALYTICS_JOB_MODEL.md section 5 and 10 of the SBN change request).

A display is a configured SBN surface over one or more datasources of the job.  This first slice binds one datasource to a
chart, table or KPI view with a column mapping; the server turns the datasource's rows into an SBN document (a ``data`` block
and a view in the profile of the chosen chart) that the shared SBN viewer draws.  The full Metabase and Superset option set is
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
    policy = normalize_result_policy(raw.get('result_policy'))
    click = str(raw.get('click') or 'cross_filter')
    if click not in CLICK_MODES:
        raise BIJobError(f'click behaviour must be one of {", ".join(CLICK_MODES)}', path='display.click')
    out = {
        'id': str(raw.get('id') or ''), 'name': name, 'kind': 'chart' if chart not in ('table', 'pivot') else 'table',
        'chart_type': chart, 'datasources': sources,
        'mapping': {k: str(mapping[k]) for k in ('x', 'y', 'size', 'series') if mapping.get(k)},
        'title': str(raw.get('title') or name)[:200], 'description': str(raw.get('description') or '')[:2000],
        'row_limit': min(int(raw.get('row_limit') or MAX_ROWS), MAX_ROWS),
    }
    if aggregate:
        out['aggregate'] = aggregate
    if click != 'cross_filter':
        out['click'] = click
    if options:
        out['options'] = options
    if policy:
        out['result_policy'] = policy
    return out


AGGREGATES = ('count', 'sum', 'avg', 'min', 'max')
DATE_GRAINS = ('auto', 'day', 'week', 'month', 'quarter', 'year')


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
    unknown = sorted(set(raw) - {'sort', 'top_n', 'number_format', 'show_values', 'color', 'conditional_formatting', 'x_title', 'y_title', 'y_min', 'y_max', 'goal', 'stack', 'legend', 'date_grain'})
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
    grain = str(raw.get('date_grain') or 'auto')
    if grain not in DATE_GRAINS:
        raise BIJobError(f'date_grain must be one of {", ".join(DATE_GRAINS)}', path='display.options.date_grain')
    if grain != 'auto':
        out['date_grain'] = grain
    rules = normalize_rules(raw.get('conditional_formatting'))
    if rules:
        out['conditional_formatting'] = rules
    return out


RESULT_FORMATS = ('csv', 'json', 'jsonl', 'xlsx', 'svg', 'pdf')       # AN-RES-01; xlsx, svg and pdf come from the one export service of results/
DEFAULT_CACHE_TTL = 300
DEFAULT_PAGE_SIZE = 100


def normalize_result_policy(raw: Any) -> dict:
    """What a display lets a reader take from its result (AN-Q-11, AN-RES-01, AN-RES-02): columns that are never shown or exported, whether the
    result may be exported and in which formats (off unless the author allows it), how long a computed result may be reused and the page size."""
    if not raw:
        return {}
    if not isinstance(raw, Mapping) or set(raw) - {'redact', 'export', 'cache_ttl', 'page_size'}:
        raise BIJobError('a result policy takes redact, export, cache_ttl and page_size', path='display.result_policy')
    out: dict[str, Any] = {}
    redact = [str(c).strip() for c in (raw.get('redact') or []) if str(c).strip()]
    if redact:
        out['redact'] = list(dict.fromkeys(redact))
    export = raw.get('export')
    if export:
        if not isinstance(export, Mapping) or set(export) - {'allowed', 'formats'}:
            raise BIJobError('export takes allowed and formats', path='display.result_policy.export')
        formats = [str(f) for f in (export.get('formats') or [])]
        bad = [f for f in formats if f not in RESULT_FORMATS]
        if bad or (export.get('allowed') and not formats):
            raise BIJobError(f'export formats are {", ".join(RESULT_FORMATS)}; allow at least one', path='display.result_policy.export.formats')
        if export.get('allowed'):
            out['export'] = {'allowed': True, 'formats': list(dict.fromkeys(formats))}
    if raw.get('cache_ttl') not in (None, ''):
        ttl = _whole(raw['cache_ttl'], 'display.result_policy.cache_ttl', 0, 86400)
        if ttl != DEFAULT_CACHE_TTL:
            out['cache_ttl'] = ttl
    if raw.get('page_size') not in (None, ''):
        size = _whole(raw['page_size'], 'display.result_policy.page_size', 1, 500)
        if size != DEFAULT_PAGE_SIZE:
            out['page_size'] = size
    return out


def apply_result_policy(policy: Mapping | None, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> tuple[list[str], list[list[Any]]]:
    """The columns and rows a reader may have: redacted columns are gone before anything else is done with the result."""
    hidden = set((policy or {}).get('redact') or [])
    keep = [i for i, c in enumerate(columns) if c not in hidden]
    return [columns[i] for i in keep], [[r[i] for i in keep] for r in rows]


def export_result(columns: Sequence[str], rows: Sequence[Sequence[Any]], fmt: str, name: str) -> dict:
    """The result as a file: ``{filename, mime, content_b64, rows}``.  csv escapes leading = + - @ so a spreadsheet never runs a cell as a formula."""
    import base64
    import csv
    import io
    import json
    safe = re.sub(r'[^A-Za-z0-9_.-]+', '_', name).strip('_') or 'result'

    def plain(v):
        return v.isoformat() if isinstance(v, (datetime.date, datetime.datetime)) else (float(v) if isinstance(v, decimal.Decimal) else v)
    if fmt == 'csv':
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([str(c) for c in columns])
        for r in rows:
            writer.writerow(["'" + v if isinstance(v, str) and v[:1] in ('=', '+', '-', '@', '\t', '\r') else ('' if v is None else plain(v)) for v in r])
        data, mime = buf.getvalue().encode('utf-8'), 'text/csv'
    elif fmt in ('json', 'jsonl'):
        records = [dict(zip(columns, [plain(v) for v in r])) for r in rows]
        text = json.dumps(records, ensure_ascii=False) if fmt == 'json' else '\n'.join(json.dumps(x, ensure_ascii=False) for x in records)
        data, mime = text.encode('utf-8'), 'application/json' if fmt == 'json' else 'application/x-ndjson'
    elif fmt in ('xlsx', 'svg', 'pdf'):
        from pgadmin.cdeadmin.results.renderers import export_tabular      # the export service Reporting shares: bounded and formula-safe
        data = export_tabular({'schema': {'columns': [{'name': str(c)} for c in columns]}}, [[plain(v) for v in r] for r in rows], fmt)
        mime = {'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'svg': 'image/svg+xml', 'pdf': 'application/pdf'}[fmt]
        data = data.encode('utf-8') if isinstance(data, str) else bytes(data)
    else:
        raise BIJobError(f'export format must be one of {", ".join(RESULT_FORMATS)}', path='format')
    return {'filename': f'{safe}.{fmt}', 'mime': mime, 'content_b64': base64.b64encode(data).decode('ascii'), 'rows': len(rows)}


def bucket_date(value: Any, grain: str) -> Any:
    """A date or ISO date text as the label of its day, ISO week (Monday), month, quarter or year; anything else is returned as it is."""
    if grain in (None, '', 'auto'):
        return value
    if isinstance(value, datetime.datetime):
        day = value.date()
    elif isinstance(value, datetime.date):
        day = value
    else:
        try:
            day = datetime.date.fromisoformat(str(value)[:10])
        except ValueError:
            return value
    if grain == 'day':
        return day.isoformat()
    if grain == 'week':
        return (day - datetime.timedelta(days=day.weekday())).isoformat()
    if grain == 'month':
        return f'{day.year:04d}-{day.month:02d}'
    if grain == 'quarter':
        return f'{day.year:04d}-Q{(day.month - 1) // 3 + 1}'
    return f'{day.year:04d}'


def apply_date_grain(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[list[Any]]:
    """Group dates before the display is drawn: the category column (the group-by column, or X) is replaced by its bucket label."""
    grain = (display.get('options') or {}).get('date_grain')
    column = (display.get('aggregate') or {}).get('group_by') or (display.get('mapping') or {}).get('x')
    if not grain or column not in columns:
        return [list(r) for r in rows]
    i = list(columns).index(column)
    return [[bucket_date(v, grain) if k == i else v for k, v in enumerate(r)] for r in rows]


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
    """The SBN document of a display: a ``data`` block of the rows and a view in the chart's profile."""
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
    lines = [f'version {DEFAULT_DIALECT}', f'// ScratchBird Studio BI job display: {display["name"]}', '']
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


def _point_columns(display: Mapping, shown: list[str], rows: list[list[Any]], types: list[str]):
    """Rows of a scatter or bubble as (x, y, size, label): the numeric columns the mapping names, else the first three numeric ones."""
    mapping = display.get('mapping') or {}
    numeric = [c for c, t in zip(shown, types) if t == 'number']
    for key in ('x', 'y', 'size'):
        if mapping.get(key) and mapping[key] not in shown:
            raise BIJobError(f'column {mapping[key]} is not in the datasource', path=f'display.mapping.{key}')
    x = mapping.get('x') or (numeric[0] if numeric else None)
    rest = [c for c in numeric if c != x]
    y = mapping.get('y') or (rest[0] if rest else None)
    size = mapping.get('size') or next((c for c in rest if c != y), None)
    if not x or not y:
        raise BIJobError('a scatter or bubble chart needs two numeric columns: X and Y', path='display.mapping')
    label = next((c for c, t in zip(shown, types) if t == 'text'), None)
    chosen = [c for c in (x, y, size, label) if c]
    ix = [shown.index(c) for c in chosen]
    new_rows = [[r[i] for i in ix] for r in rows]
    new_shown = list(chosen)
    new_types = [types[i] for i in ix]
    dim_ix = [i for i, c in enumerate(new_shown) if c == label] if label else []
    meas_ix = [i for i in range(len(new_shown)) if i not in dim_ix]
    return new_rows, new_shown, new_types, dim_ix, meas_ix, list(range(len(new_shown)))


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
    """The document the shared SBN viewer draws for a display.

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
    if display.get('chart_type') in ('scatter', 'bubble'):
        all_rows, shown, types, dim_ix, meas_ix, order = _point_columns(display, shown, all_rows, types)
    else:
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
GRID_COLUMNS = 24                                   # the dashboard grid (docs/ANALYTICS_MODULE.md AN-DASH-03, AD-7)
MAX_CARDS = 100
MAX_TABS = 16
MAX_LINKS = 64
MAX_TEXT = 20000
MAX_CARD_HEIGHT = 48
DEFAULT_CARD_W, DEFAULT_CARD_H = 12, 8
CARD_KINDS = ('display', 'text', 'metric')
FILTER_TYPES = ('values', 'text', 'number', 'date')
FILTER_WIDGETS = ('select', 'multi', 'search', 'range')
_WIDGETS_OF = {'values': ('select', 'multi'), 'text': ('search',), 'number': ('range',), 'date': ('range',)}
AUTO_REFRESH = (0, 30, 60, 300, 900, 1800, 3600)    # seconds; 0 is off
_ID = re.compile(r'^[a-z0-9][a-z0-9_-]{0,23}$')
_HTML = re.compile(r'<\s*[A-Za-z/!?]')
_LINK = re.compile(r'^https?://[^\s<>"\']{1,500}$', re.IGNORECASE)


def _whole(value: Any, path: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value or not low <= int(value) <= high:
        raise BIJobError(f'must be a whole number from {low} to {high}', path=path)
    return int(value)


def _line(value: Any, path: str, limit: int) -> str:
    text = str(value or '').strip()
    if len(text) > limit or any(ord(c) < 32 for c in text):
        raise BIJobError(f'is one line of at most {limit} characters', path=path)
    return text


def place_cards(cards: Sequence[Mapping]) -> list[dict]:
    """Give every card without a position the first free place on its tab (row by row, 12 wide, 8 high); a placed card is untouched."""
    placed = [dict(c) for c in cards]
    taken: dict[str, list[tuple[int, int, int, int]]] = {}
    for c in placed:
        if all(k in c for k in ('x', 'y', 'w', 'h')):
            taken.setdefault(c.get('tab') or 'main', []).append((c['x'], c['y'], c['w'], c['h']))
    for c in placed:
        if all(k in c for k in ('x', 'y', 'w', 'h')):
            continue
        w, h = int(c.get('w') or DEFAULT_CARD_W), int(c.get('h') or DEFAULT_CARD_H)
        w = max(1, min(w, GRID_COLUMNS))
        used = taken.setdefault(c.get('tab') or 'main', [])
        y = 0
        while True:
            for x in range(0, GRID_COLUMNS - w + 1):
                if not any(x < ux + uw and ux < x + w and y < uy + uh and uy < y + h for ux, uy, uw, uh in used):
                    c.update(x=x, y=y, w=w, h=h)
                    used.append((x, y, w, h))
                    break
            else:
                y += 1
                continue
            break
    return placed


def _tab(raw: Any, i: int) -> dict:
    if not isinstance(raw, Mapping):
        raise BIJobError('a tab must be an object', path=f'dashboard.tabs[{i}]')
    tab_id = str(raw.get('id') or '').strip().lower()
    if not _ID.match(tab_id):
        raise BIJobError('a tab id is 1 to 24 characters: a-z, 0-9, dash or underscore', path=f'dashboard.tabs[{i}].id')
    return {'id': tab_id, 'title': _line(raw.get('title') or tab_id, f'dashboard.tabs[{i}].title', 80) or tab_id}


def _card(raw: Any, i: int, display_names: Sequence[str], tabs: Sequence[str]) -> dict:
    path = f'dashboard.cards[{i}]'
    if not isinstance(raw, Mapping):
        raise BIJobError('a card must be an object', path=path)
    kind = str(raw.get('kind') or ('display' if raw.get('display') else ''))
    if kind not in CARD_KINDS:
        raise BIJobError(f'a card is one of {", ".join(CARD_KINDS)}', path=f'{path}.kind')
    out: dict[str, Any] = {'id': str(raw.get('id') or f'c{i + 1}'), 'kind': kind, 'tab': str(raw.get('tab') or tabs[0])}
    if not _ID.match(out['id']):
        raise BIJobError('a card id is 1 to 24 characters: a-z, 0-9, dash or underscore', path=f'{path}.id')
    if out['tab'] not in tabs:
        raise BIJobError(f'unknown tab {out["tab"]}', path=f'{path}.tab')
    for key, low, high in (('x', 0, GRID_COLUMNS - 1), ('y', 0, 10000), ('w', 1, GRID_COLUMNS), ('h', 1, MAX_CARD_HEIGHT)):
        if raw.get(key) is not None:
            out[key] = _whole(raw[key], f'{path}.{key}', low, high)
    if 'x' in out and 'w' in out and out['x'] + out['w'] > GRID_COLUMNS:
        raise BIJobError(f'a card ends at column {GRID_COLUMNS} at most', path=f'{path}.w')
    if kind == 'display':
        name = str(raw.get('display') or '')
        if name not in display_names:
            raise BIJobError(f'unknown display {name}', path=f'{path}.display')
        out['display'] = name
        click = str(raw.get('click') or 'inherit')
        if click != 'inherit' and click not in CLICK_MODES:
            raise BIJobError(f'click behaviour must be inherit or one of {", ".join(CLICK_MODES)}', path=f'{path}.click')
        if click != 'inherit':
            out['click'] = click
    elif kind == 'text':
        text = str(raw.get('text') or '')
        if not text.strip() or len(text) > MAX_TEXT:
            raise BIJobError(f'a text card holds 1 to {MAX_TEXT} characters', path=f'{path}.text')
        if _HTML.search(text):
            raise BIJobError('a text card is markdown: raw HTML is not allowed', path=f'{path}.text')
        out['text'] = text
    else:
        # A metric panel is a static snapshot (owner decision 2026-11-10): it never claims a live value.
        out.update(title=_line(raw.get('title'), f'{path}.title', 80), value=_line(raw.get('value'), f'{path}.value', 40),
                   unit=_line(raw.get('unit'), f'{path}.unit', 20), source=_line(raw.get('source'), f'{path}.source', 120),
                   as_of=_line(raw.get('as_of'), f'{path}.as_of', 40), static=True)
        if not out['title'] or not out['value']:
            raise BIJobError('a metric panel needs a title and a value', path=path)
    if raw.get('title') and kind != 'metric':
        out['title'] = _line(raw['title'], f'{path}.title', 120)
    return out


def _filter(raw: Any, i: int, display_names: Sequence[str]) -> dict:
    path = f'dashboard.filters[{i}]'
    if not isinstance(raw, Mapping):
        raise BIJobError('a filter must be an object', path=path)
    column = str(raw.get('column') or '').strip()
    if not column:
        raise BIJobError('each filter needs its own column', path=path)
    ftype = str(raw.get('type') or 'values')
    if ftype not in FILTER_TYPES:
        raise BIJobError(f'filter type must be one of {", ".join(FILTER_TYPES)}', path=f'{path}.type')
    widget = str(raw.get('widget') or _WIDGETS_OF[ftype][0])
    if widget not in _WIDGETS_OF[ftype]:
        raise BIJobError(f'a {ftype} filter uses {" or ".join(_WIDGETS_OF[ftype])}', path=f'{path}.widget')
    out: dict[str, Any] = {'column': column, 'label': _line(raw.get('label') or column, f'{path}.label', 80) or column, 'type': ftype, 'widget': widget}
    if raw.get('default') not in (None, '', []):
        default = raw['default']
        items = default if isinstance(default, (list, tuple)) else [default]
        if len(items) > 50 or any(not isinstance(v, (str, int, float)) or isinstance(v, bool) or len(str(v)) > 200 for v in items):
            raise BIJobError('a default is up to 50 short values', path=f'{path}.default')
        out['default'] = [str(v) for v in items] if isinstance(default, (list, tuple)) else str(default)
    if raw.get('pinned'):
        out['pinned'] = True                       # the author pins the value; otherwise a filter is the viewer's own (AN-DASH-04)
    targets = [str(t) for t in (raw.get('targets') or [])]
    for t in targets:
        if t not in display_names:
            raise BIJobError(f'unknown display {t}', path=f'{path}.targets')
    if targets:
        out['targets'] = list(dict.fromkeys(targets))
    return out


def normalize_dashboard(raw: Mapping, display_names: Sequence[str]) -> dict:
    """A dashboard: tabs, a 24-column grid of cards (a display, markdown text or a static metric panel), filters and links.

    The earlier form (``displays`` and 1 to 4 ``columns``) is still read: it becomes cards laid out row by row. ``displays`` is always the
    list of the display cards, so exports and importers that know only displays keep working. Saving a filter keeps its type, widget,
    default, pin and targets (the earlier designer overwrote them, QA defect).
    """
    if not isinstance(raw, Mapping):
        raise BIJobError('a dashboard must be an object', path='dashboard')
    reject_credentials(raw, 'dashboard')
    name = str(raw.get('name') or '').strip()
    if not _NAME.match(name):
        raise BIJobError('a dashboard needs a name (letters, digits, space, dot, dash or underscore)', path='dashboard.name')
    tabs_raw = raw.get('tabs')
    tabs = [_tab(t, i) for i, t in enumerate(tabs_raw)] if tabs_raw else [{'id': 'main', 'title': 'Main'}]
    if len(tabs) > MAX_TABS or len({t['id'] for t in tabs}) != len(tabs):
        raise BIJobError(f'a dashboard has 1 to {MAX_TABS} tabs with different ids', path='dashboard.tabs')
    tab_ids = [t['id'] for t in tabs]
    columns = int(raw.get('columns') or 2)
    if not 1 <= columns <= 4:
        raise BIJobError('a dashboard has 1 to 4 columns', path='dashboard.columns')
    if raw.get('cards') is not None:
        cards_raw = list(raw['cards'])
    else:                                                      # the earlier form: one display card per display, in columns
        shown = [str(d) for d in (raw.get('displays') or [])]
        if not shown or len(shown) > MAX_DASHBOARD_DISPLAYS or len(set(shown)) != len(shown):
            raise BIJobError(f'a dashboard shows 1 to {MAX_DASHBOARD_DISPLAYS} different displays', path='dashboard.displays')
        width = GRID_COLUMNS // columns
        cards_raw = [{'kind': 'display', 'display': d, 'id': f'c{i + 1}', 'tab': tab_ids[0], 'x': (i % columns) * width, 'y': (i // columns) * DEFAULT_CARD_H,
                      'w': width, 'h': DEFAULT_CARD_H} for i, d in enumerate(shown)]
    if not cards_raw or len(cards_raw) > MAX_CARDS:
        raise BIJobError(f'a dashboard has 1 to {MAX_CARDS} cards', path='dashboard.cards')
    cards = place_cards([_card(c, i, display_names, tab_ids) for i, c in enumerate(cards_raw)])
    if len({c['id'] for c in cards}) != len(cards):
        raise BIJobError('two cards have the same id', path='dashboard.cards')
    for tab in tab_ids:                                        # no two cards of a tab overlap
        placed = [c for c in cards if c['tab'] == tab]
        for i, a in enumerate(placed):
            for b in placed[i + 1:]:
                if a['x'] < b['x'] + b['w'] and b['x'] < a['x'] + a['w'] and a['y'] < b['y'] + b['h'] and b['y'] < a['y'] + a['h']:
                    raise BIJobError(f'cards {a["id"]} and {b["id"]} overlap', path='dashboard.cards')
    cards.sort(key=lambda c: (tab_ids.index(c['tab']), c['y'], c['x']))
    displays = list(dict.fromkeys(c['display'] for c in cards if c['kind'] == 'display'))
    filters, seen = [], set()
    for i, f in enumerate(raw.get('filters') or []):
        item = _filter(f, i, displays)
        if item['column'] in seen:
            raise BIJobError('each filter needs its own column', path='dashboard.filters')
        seen.add(item['column'])
        filters.append(item)
    links = []
    for i, link in enumerate(raw.get('links') or []):
        # the key is ``href``: a job never holds a key named url (it could be a connection detail, see datasource.FORBIDDEN_KEYS)
        href = str((link or {}).get('href') or '').strip()
        if not _LINK.match(href):
            raise BIJobError('a link is an http or https address', path=f'dashboard.links[{i}].href')
        links.append({'label': _line((link or {}).get('label') or href, f'dashboard.links[{i}].label', 80) or href, 'href': href})
    if len(links) > MAX_LINKS:
        raise BIJobError(f'a dashboard has at most {MAX_LINKS} links', path='dashboard.links')
    refresh = int(raw.get('auto_refresh') or 0)
    if refresh not in AUTO_REFRESH:
        raise BIJobError(f'auto refresh is one of {", ".join(str(r) for r in AUTO_REFRESH)} seconds', path='dashboard.auto_refresh')
    return {'id': str(raw.get('id') or ''), 'name': name, 'title': str(raw.get('title') or name)[:200], 'displays': displays, 'columns': columns,
            'tabs': tabs, 'cards': cards, 'filters': filters, 'links': links, 'auto_refresh': refresh}


def rename_displays(board: Mapping, mapping: Mapping[str, str]) -> dict:
    """The dashboard with its display names changed (cards and filter targets), for imports that rename displays."""
    out = dict(board)
    out['displays'] = [mapping.get(d, d) for d in board.get('displays', [])]
    if board.get('cards') is not None:
        out['cards'] = [dict(c, display=mapping.get(c['display'], c['display'])) if c.get('kind', 'display') == 'display' else dict(c)
                        for c in board['cards']]
    out['filters'] = [dict(f, targets=[mapping.get(t, t) for t in f['targets']]) if f.get('targets') else dict(f) for f in board.get('filters', [])]
    return out


def _num(value: Any) -> float | None:
    try:
        number = float(str(value).replace(',', '.')) if not isinstance(value, bool) else None
    except (TypeError, ValueError):
        return None
    return number if number is not None and number == number and abs(number) != float('inf') else None


def _holds_filter(chosen: Any, cell: Any) -> bool:
    """One filter test. A list or a single value keeps the rows whose cell is one of them; ``{'contains': text}`` is a case-insensitive search;
    ``{'from': a, 'to': b}`` is a range over numbers, or over ISO dates and times as text (either end may be missing)."""
    if isinstance(chosen, Mapping):
        if 'contains' in chosen:
            return str(chosen['contains']).casefold() in str(cell if cell is not None else '').casefold()
        low, high = chosen.get('from'), chosen.get('to')
        numeric = all(_num(v) is not None for v in (low, high) if v not in (None, '')) and _num(cell) is not None
        if numeric:
            value = _num(cell)
            return (low in (None, '') or value >= _num(low)) and (high in (None, '') or value <= _num(high))
        text = str(cell if cell is not None else '')
        return bool(text) and (low in (None, '') or text >= str(low)) and (high in (None, '') or text[:len(str(high))] <= str(high))
    wanted = [str(v) for v in (chosen if isinstance(chosen, (list, tuple)) else [chosen]) if v not in (None, '')]
    return not wanted or str(cell) in set(wanted)


def _usable(chosen: Any) -> bool:
    if isinstance(chosen, Mapping):
        return any(chosen.get(k) not in (None, '') for k in ('contains', 'from', 'to'))
    return any(v not in (None, '') for v in (chosen if isinstance(chosen, (list, tuple)) else [chosen]))


def apply_filters(values: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> list:
    """Keep the rows that satisfy every filter (see ``_holds_filter``); a filter on a column the datasource lacks, or with no value, is ignored."""
    tests = [(list(columns).index(column), chosen) for column, chosen in (values or {}).items() if column in columns and _usable(chosen)]
    return [r for r in rows if all(_holds_filter(chosen, r[i]) for i, chosen in tests)]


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
