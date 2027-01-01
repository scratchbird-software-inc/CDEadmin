##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The SBN document of an Analytics display for a report picture (docs/REPORTING.md RP-TPL-07).

A report draws a display through the server-side SBN renderer, so the picture is the SBN view of the display. ``bi_jobs.display.display_ddn`` writes the export form of
a display (it knows only the x and y mapping); a picture needs the view each mark requires - a series binding for a heatmap, a target for a graph, one row per
category - so this module shapes the rows for the chart type and writes the same document form (a ``data`` block and a view in the profile
``design_store.bi_ddn.CHART_PROFILE_MAP`` names) with the shared emitters. Every chart type of the map is covered. A display the SBN view cannot hold is refused with
the reason (``SourceUnavailable``), never drawn as something else.

Options of the display that SBN's chart views do not carry (a single colour, axis range, value labels, number format, the x axis title) are not applied: the view
uses SBN's own palette and axes; ``y_title`` becomes the view's unit label. ``sort`` and ``top_n`` are applied to the rows before they are written.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from ..bi_jobs.display import column_types, _cell
from ..design_store.bi_ddn import CHART_PROFILE_MAP, DEFAULT_DIALECT, _emit_chart_view, _emit_data_block
from .preview import SourceUnavailable

MAX_POINTS = 500          # rows of a chart picture
MAX_TABLE_ROWS = 50       # rows of a table picture (a report has table blocks for the full rows)
SINGLE_NUMBER = ('metric', 'kpi', 'number')
GAUGES = ('gauge', 'progress')
CATEGORY_TYPES = ('bar', 'row', 'line', 'trend', 'area', 'combo', 'waterfall', 'pareto', 'pie', 'donut', 'funnel', 'treemap')
_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$')


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(str(value).replace(',', ''))
    except ValueError:
        return None


def _total(values: Sequence[float]) -> float | int:
    total = sum(values)
    return int(total) if float(total).is_integer() else total


def _is_date(values: Sequence[Any]) -> bool:
    present = [v for v in values if v not in (None, '')]
    return bool(present) and all(_DATE.match(str(v).strip()) for v in present)


class _Table:
    """Named columns of rows with their kinds; the shape the document is written from."""

    def __init__(self, columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> None:
        self.columns = list(columns)
        self.rows = [list(r) for r in rows]
        self.kinds = column_types(self.columns, self.rows)

    def index(self, name: str | None) -> int | None:
        return self.columns.index(name) if name in self.columns else None

    def numeric(self) -> list[str]:
        return [c for c, k in zip(self.columns, self.kinds) if k == 'number']

    def textual(self) -> list[str]:
        return [c for c, k in zip(self.columns, self.kinds) if k != 'number']

    def column(self, name: str) -> list[Any]:
        i = self.columns.index(name)
        return [r[i] for r in self.rows]


def _arrange(table: _Table, category: str, value: str | None, options: Mapping) -> None:
    """The display's ``sort`` and ``top_n`` on its rows: by the value column or by the category label."""
    sort, top = options.get('sort') or 'none', options.get('top_n')
    ci, vi = table.index(category), table.index(value)
    if sort.startswith('value') and vi is not None:
        table.rows.sort(key=lambda r: (_number(r[vi]) is None, _number(r[vi]) or 0.0), reverse=sort == 'value_desc')
    elif sort.startswith('label') and ci is not None:
        table.rows.sort(key=lambda r: str(r[ci]).lower(), reverse=sort == 'label_desc')
    if top:
        table.rows = table.rows[:int(top)]


def _summed(table: _Table, keys: Sequence[str], value: str) -> _Table:
    """One row per distinct key tuple with the sum of ``value`` (SBN needs a single record at each category and series)."""
    ki, vi = [table.columns.index(k) for k in keys], table.columns.index(value)
    cells: dict[tuple, list[float]] = {}
    for row in table.rows:
        number = _number(row[vi])
        if number is not None:
            cells.setdefault(tuple(str(row[i]) for i in ki), []).append(number)
    names = list(keys) + [value]
    return _Table(names, [list(key) + [_total(values)] for key, values in cells.items()])


def _wide_to_long(table: _Table, category: str, measures: Sequence[str]) -> _Table:
    """Several measure columns become one series each: (category, series, value) rows."""
    ci = table.columns.index(category)
    out = []
    for name in measures:
        vi = table.columns.index(name)
        for row in table.rows:
            if _number(row[vi]) is not None:
                out.append([row[ci], name, _number(row[vi])])
    return _Table([category, 'series', 'value'], out)


def _document(title: str, profile: str, table: _Table, options: Mapping[str, Any], raw: Sequence[str] = ()) -> str:
    """The SBN text: the ``data`` block of the table and the chart view with its projection options."""
    shown = table.columns
    data_columns = [{'id': 'row_id', 'type': 'text'}] + [{'id': n, 'type': k if k in ('number', 'text') else 'text'} for n, k in zip(shown, table.kinds)]
    body = [[f'r_{n + 1}'] + [_cell(v, table.kinds[i]) for i, v in enumerate(row)] for n, row in enumerate(table.rows)]
    lines = [f'version {DEFAULT_DIALECT}', '// ScratchBird Studio report chart', '']
    lines.extend(_emit_data_block('display_data', data_columns, body))
    lines.extend(_emit_chart_view('display_view', title or 'Chart', profile, 'display_data', options))
    return '\n'.join(lines).rstrip() + '\n'


def _unit(options: Mapping) -> dict[str, Any]:
    return {'unit': str(options['y_title'])} if options.get('y_title') else {}


def report_ddn(chart_type: str, columns: Sequence[str], rows: Sequence[Sequence[Any]], *, mapping: Mapping | None = None, options: Mapping | None = None,
               title: str = '') -> str:
    """The SBN document for a display's rows, or ``SourceUnavailable`` saying why the display has no SBN view."""
    if chart_type not in CHART_PROFILE_MAP:
        raise SourceUnavailable('a %s chart has no SBN view' % chart_type)
    mapping, options = dict(mapping or {}), dict(options or {})
    keep = [i for i, c in enumerate(columns) if not str(c).startswith('_')]
    shown = [columns[i] for i in keep]
    limit = MAX_TABLE_ROWS if CHART_PROFILE_MAP[chart_type][0] == 'table.records@1' else MAX_POINTS
    body = [[r[i] for i in keep] for r in list(rows)[:limit]]
    if not shown or not body:
        raise SourceUnavailable('the display has no rows')
    table = _Table(shown, body)
    profile, mark = CHART_PROFILE_MAP[chart_type]
    numeric, textual = table.numeric(), table.textual()
    title = title or ''

    if profile == 'table.records@1':
        table.rows = table.rows[:MAX_TABLE_ROWS]
        return _document(title, profile, table, {'columns': [{'id': c, 'label': c} for c in table.columns]})

    if chart_type in SINGLE_NUMBER or chart_type in GAUGES:
        value = next((_number(r[-1]) for r in table.rows if _number(r[-1]) is not None), None)
        if value is None:
            raise SourceUnavailable('the display has no number to show')
        label = str(table.columns[-1])
        if chart_type in SINGLE_NUMBER:                                   # a figure is shown as its own record, not as a percentage on a dial
            figure = _Table([label], [[value]])
            return _document(title, 'table.records@1', figure, {'columns': [{'id': label, 'label': label}]})
        top = _number(options.get('y_max')) or _number(options.get('goal'))
        shown_value = value if 0 <= value <= 100 else (100.0 * value / top if top and 0 <= value <= top else None)
        if shown_value is None:
            raise SourceUnavailable('a gauge draws a value from 0 to 100 (or up to the display goal), and this one is %s' % value)
        gauge = _Table(['label', 'value'], [[label, round(shown_value, 6)]])
        return _document(title, profile, gauge, {'x': 'label', 'y': 'value', 'mark': mark, **_unit(options)})

    if chart_type == 'timeline':
        dates = [c for c in table.columns if _is_date(table.column(c))]
        if not dates:
            raise SourceUnavailable('a timeline needs a column of ISO dates')
        start = mapping['x'] if mapping.get('x') in dates else dates[0]
        end = next((c for c in dates if c != start), start)
        label = next((c for c in textual if c not in dates), start)
        return _document(title, profile, table, {'start': start, 'end': end, 'label': label})

    if chart_type in ('scatter', 'bubble'):
        x = mapping.get('x') if mapping.get('x') in numeric else (numeric[0] if numeric else None)
        rest = [c for c in numeric if c != x]
        y = mapping.get('y') if mapping.get('y') in numeric and mapping.get('y') != x else (rest[0] if rest else None)
        if x is None or y is None:
            raise SourceUnavailable('the display needs two numeric columns, X and Y')
        size = mapping.get('size') if mapping.get('size') in numeric else (next((c for c in rest if c != y), None) if chart_type == 'bubble' else None)
        series = mapping.get('series') if mapping.get('series') in table.columns else None
        opts: dict[str, Any] = {'x': x, 'y': y, 'mark': mark, 'x_type': 'number', **_unit(options)}
        if size:
            opts['size'] = size
            opts['layers'] = [{'mark': 'point', 'x': x, 'y': y}]            # a size channel belongs to a point layer
        if series:
            opts['series'] = series
        return _document(title, profile, table, opts)

    if chart_type == 'histogram':
        x = mapping.get('x') if mapping.get('x') in numeric else mapping.get('y') if mapping.get('y') in numeric else (numeric[0] if numeric else None)
        if x is None:
            raise SourceUnavailable('the display has no numeric column to draw')
        return _document(title, profile, _Table([x], [[r] for r in table.column(x)]), {'x': x, 'mark': mark, 'x_type': 'number'})

    if chart_type == 'graph':
        source = mapping.get('x') if mapping.get('x') in textual else (textual[0] if textual else None)
        target = next((c for c in textual if c != source), None)
        weight = mapping.get('y') if mapping.get('y') in numeric else (numeric[0] if numeric else None)
        if source is None or target is None or weight is None:
            raise SourceUnavailable('a graph needs a source column, a target column and a numeric weight')
        return _document(title, profile, table, {'x': source, 'y': weight, 'target': target, 'mark': mark})

    # the category charts: bar, line, area, pie, donut, funnel, treemap, heatmap, boxplot, dotplot and their variants
    category = mapping.get('x') if mapping.get('x') in table.columns else (textual[0] if textual else table.columns[0])
    measures = [c for c in numeric if c != category]
    value = mapping.get('y') if mapping.get('y') in measures else (measures[0] if measures else None)
    if value is None:
        raise SourceUnavailable('the display has no numeric column to draw')
    series = mapping.get('series') if mapping.get('series') in table.columns and mapping.get('series') not in (category, value) else None
    layers: list[dict[str, Any]] = []
    if chart_type == 'heatmap' and not series:
        series = next((c for c in textual if c != category), None)
        if series is None:
            raise SourceUnavailable('a heatmap needs a second category column for its rows')
    if chart_type not in ('heatmap', 'bar', 'row', 'line', 'trend', 'area', 'combo'):
        series = None
    if series is None and not mapping.get('y') and len(measures) > 1 and chart_type in ('bar', 'row', 'line', 'trend', 'area'):
        table = _wide_to_long(table, category, measures)                      # every numeric column is a series, as the display's mapping says nothing else
        series, value = 'series', 'value'
    elif chart_type == 'combo':                                              # the first measure as bars and the next as a line, on one value axis
        second = next((c for c in measures if c != value), None)
        names = [category, value] + ([second] if second else [])
        table = _Table(names, [[r[table.columns.index(n)] for n in names] for r in table.rows])
        if second:
            layers = [{'mark': 'bar', 'x': category, 'y': value}, {'mark': 'line', 'x': category, 'y': second}]
    elif chart_type in ('boxplot', 'vector-neighbors'):
        table = _Table([category, value], [[r[table.columns.index(category)], r[table.columns.index(value)]] for r in table.rows])
    else:
        keys = [category] + ([series] if series else [])
        table = _summed(table, keys, value)
    _arrange(table, category, value if series is None else None, options)
    if not table.rows:
        raise SourceUnavailable('the display has no numbers to draw')
    opts = {'x': category, 'y': value, **_unit(options)}
    if mark:
        opts['mark'] = mark
    if series:
        opts['series'] = series
        if chart_type in ('bar', 'row', 'line', 'trend', 'area') and str(options.get('stack') or '') in ('stacked', 'percent'):
            opts['arrangement'] = 'stack' if options['stack'] == 'stacked' else 'percent'
            opts['series_missing'] = 'zero'
    if chart_type in ('line', 'trend', 'area') and _is_date(table.column(category)):
        opts['x_type'] = 'date'
    if chart_type in ('waterfall', 'pareto'):
        opts['transform'] = chart_type
    if chart_type == 'waterfall':                                            # every row is a change (delta) to the running total; SBN reads the kind from a step column
        table = _Table(table.columns + ['step'], [r + ['delta'] for r in table.rows])
        opts['step'] = 'step'
    if layers:
        opts['layers'] = layers
    return _document(title, profile, table, opts)
