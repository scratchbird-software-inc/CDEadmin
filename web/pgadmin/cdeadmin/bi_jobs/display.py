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
    return out


AGGREGATES = ('count', 'sum', 'avg', 'min', 'max')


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
    return {**({'group_by': group} if group else {}), 'function': function, **({'value': value} if value else {})}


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
    for key, column in (('group_by', group), ('value', value)):
        if column and column not in names:
            raise BIJobError(f'column {column} is not in the datasource', path=f'display.aggregate.{key}')
    vi = names.index(value) if value else None
    measure = f'{function}_{value}' if value and function != 'count' else 'count'
    if not group:
        return [measure], [[_reduce(function, [r[vi] if vi is not None else 1 for r in rows], vi is None)]]
    gi = names.index(group)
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
    shown = [c for c in columns if not str(c).startswith('_')]
    keep = [i for i, c in enumerate(columns) if c in shown]
    data_rows = [[r[i] for i in keep] for r in rows[:VIEWER_ROWS]]
    types = column_types(shown, data_rows)
    mapping = display.get('mapping') or {}
    dim_ix, meas_ix, order = _layout(display, shown, types)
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
