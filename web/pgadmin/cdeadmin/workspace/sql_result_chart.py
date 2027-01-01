##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""One-shot chart of a SQL Editor result set (data_navigator_surfaces.rst GRV-01 to GRV-04).

The rows of the active result's view are written as an SBN document by the report chart writer
(``report_templates.display_ddn.report_ddn``), the same writer reports use, so the editor owns no chart component and the shared SBN
viewer draws the picture. Nothing here touches the result, the session or the history.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from ..report_templates.display_ddn import MAX_POINTS, report_ddn
from ..report_templates.preview import SourceUnavailable

#: The Query Tool's five graph types and the Analytics chart type each one is drawn as.
#: ``(chart type, stacked)``. A stacked line is a stacked area: SBN draws a stacked line filled.
CHART_TYPES: dict[str, tuple[str, bool]] = {
    'line': ('line', False),
    'stacked_line': ('area', True),
    'bar': ('bar', False),
    'stacked_bar': ('bar', True),
    'pie': ('pie', False),
}
ROW_NUMBER = '<Row Number>'
ROW_NUMBER_COLUMN = 'Row Number'
ENTRY = 'result_chart.sbnd'
VIEWER_ENTRY = 'result_chart_viewer.sbnd'
VIEW = 'display_view'


def _is_array(column: Mapping[str, Any]) -> bool:
    native = str(column.get('native_type') or column.get('data_type') or '')
    return bool(column.get('is_array')) or native.endswith('[]') or native.startswith('_')


def _number(value: Any) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return str(value).strip() != ''


def _viewer_document(chart_type: str, kind: str, stacked: bool, category: str, y: Sequence[str], table: Sequence[Sequence[Any]],
                     mapping: Mapping[str, Any], options: Mapping[str, Any]) -> str | None:
    """The same chart in the shape the host's viewer scene engine draws (the Analytics display writer), or ``None`` if it cannot be.

    ``ENTRY`` is the plain SBN chart, the export form; the viewer's scene engine draws only question-shaped documents, so the
    panel is given this one.
    """
    from ..bi_jobs.display import BIJobError, viewer_ddn
    display = {'name': 'result', 'title': '', 'datasources': ['result'], 'chart_type': kind,
               'mapping': dict(mapping), 'options': dict(options)}
    try:
        return viewer_ddn(display, [category, *y], [list(r) for r in table])
    except (BIJobError, ValueError, KeyError):
        return None


def build_result_chart(columns: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]], request: Mapping[str, Any]) -> dict[str, Any]:
    """The SBN workspace of a chart over ``rows`` (the ``values`` mappings of the result's view), or ``ValueError`` saying why not."""
    chart_type = str(request.get('chart_type') or '')
    if chart_type not in CHART_TYPES:
        raise ValueError('Unknown chart type: %s.' % (chart_type or 'none'))
    names = [str(c.get('name')) for c in columns]
    x = str(request.get('x') or '')
    y = [str(v) for v in (request.get('y') or []) if v]
    if chart_type == 'pie':
        y = y[:1]
    if not x:
        raise ValueError('Choose the X axis column.' if chart_type != 'pie' else 'Choose the label column.')
    if x != ROW_NUMBER:
        if x not in names:
            raise ValueError('Column %s is not in the result.' % x)
        if _is_array(columns[names.index(x)]):
            raise ValueError('Column %s is an array and cannot be an axis.' % x)
    if not y:
        raise ValueError('Choose at least one Y axis column.')
    for name in y:
        if name not in names:
            raise ValueError('Column %s is not in the result.' % name)
        if _is_array(columns[names.index(name)]):
            raise ValueError('Column %s is an array and cannot be an axis.' % name)
    shown = [r.get('values') or {} for r in rows]
    for name in y:
        present = [v.get(name) for v in shown if v.get(name) is not None]
        if not present or not all(_number(v) for v in present):
            raise ValueError('Column %s has values that are not numbers; the Y axis needs numeric columns.' % name)
    category = ROW_NUMBER_COLUMN if x == ROW_NUMBER else x
    if category in y:
        raise ValueError('Column %s cannot be both the X axis and a Y axis.' % category)
    if x == ROW_NUMBER:
        table = [[n + 1] + [v.get(c) for c in y] for n, v in enumerate(shown)]
    else:
        table = [[v.get(x)] + [v.get(c) for c in y] for v in shown]
    if chart_type == 'pie' and len(table) > MAX_POINTS:
        raise ValueError('A pie of %d slices cannot be drawn; the limit is %d. Filter the result or choose a bar chart.' % (len(table), MAX_POINTS))
    drawn = min(len(table), MAX_POINTS)
    mapping: dict[str, Any] = {'x': category}
    if len(y) == 1:
        mapping['y'] = y[0]
    kind, stacked = CHART_TYPES[chart_type]
    options = {'stack': 'stacked'} if stacked else {}
    try:
        text = report_ddn(kind, [category] + y, table, mapping=mapping, options=options, title='')
    except SourceUnavailable as problem:
        raise ValueError(str(problem)) from problem
    files = {ENTRY: text}
    viewer = _viewer_document(chart_type, kind, stacked, category, y, table[:MAX_POINTS], mapping, options)
    if viewer:
        files[VIEWER_ENTRY] = viewer
    return {
        'files': files,
        'entry': ENTRY,
        'view': VIEW,
        'viewer_entry': VIEWER_ENTRY if viewer else ENTRY,
        'viewer_view': None if viewer else VIEW,
        'chart_type': chart_type,
        'rows_in_view': len(table),
        'rows_drawn': drawn,
        'truncated': len(table) > drawn,
    }
