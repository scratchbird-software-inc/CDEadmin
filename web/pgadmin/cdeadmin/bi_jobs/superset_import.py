##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Import of an Apache Superset export bundle into a job (docs/BI_JOB_MODEL.md, alpha scope).

A Superset export is a ZIP of YAML files (``metadata.yaml``, ``databases/``, ``datasets/``, ``charts/``, ``dashboards/``) linked by
UUID.  This clean-room reader maps what the job model can hold - datasets to datasources, charts to displays, dashboards to
dashboards with filters - and reports everything else in a loss report; nothing is dropped silently.  Database connection
details of the bundle are never read into the job: the caller chooses one of the job's own connections.  Only ``yaml.safe_load``
is used, and the archive is size-checked before anything is read.
"""

from __future__ import annotations

import io
import posixpath
import re
import zipfile
from typing import Any, Mapping

import yaml

from .datasource import normalize_datasource
from .display import normalize_dashboard, normalize_display
from .errors import BIJobError

MAX_FILES = 500
MAX_TOTAL_BYTES = 32 * 1024 * 1024
MAX_ENTRY_BYTES = 8 * 1024 * 1024
KINDS = ('Dashboard', 'Slice', 'SqlaTable', 'Database', 'assets')

#: Superset visualisation type to the job's display type.
VIZ = {
    'table': 'table', 'ag-grid-table': 'table', 'pivot_table_v2': 'pivot', 'pivot_table': 'pivot',
    'echarts_timeseries_bar': 'bar', 'dist_bar': 'bar', 'bar': 'bar',
    'echarts_timeseries_line': 'line', 'line': 'line', 'echarts_timeseries_smooth': 'line', 'echarts_timeseries_step': 'line',
    'echarts_area': 'area', 'area': 'area',
    'echarts_timeseries_scatter': 'scatter', 'bubble_v2': 'scatter', 'bubble': 'scatter',
    'pie': 'pie', 'big_number_total': 'kpi', 'big_number': 'kpi', 'gauge_chart': 'metric', 'funnel': 'funnel',
    'histogram_v2': 'histogram', 'histogram': 'histogram',
}
_AGG = {'COUNT': 'count', 'SUM': 'sum', 'AVG': 'avg', 'MIN': 'min', 'MAX': 'max'}
_SIMPLE_METRIC = re.compile(r'^\s*(count|sum|avg|min|max)\s*\(\s*(\*|1|"?([A-Za-z_][A-Za-z0-9_]*)"?)\s*\)\s*$', re.I)
_IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
#: Chart options that only style a chart; they are summarised rather than listed one by one.
_STYLE = ('color_scheme', 'show_legend', 'legendType', 'legendOrientation', 'legendMargin', 'rich_tooltip', 'tooltipTimeFormat',
          'y_axis_format', 'x_axis_time_format', 'xAxisLabelRotation', 'zoomable', 'show_value', 'stack', 'opacity', 'markerEnabled',
          'markerSize', 'seriesType', 'only_total', 'truncateYAxis', 'y_axis_bounds', 'minorTicks', 'label_colors', 'shared_label_colors',
          'map_label_colors', 'extra_form_data', 'dashboards', 'slice_id', 'viz_type', 'datasource', 'time_grain_sqla', 'time_range',
          'annotation_layers', 'forecastEnabled', 'orientation', 'show_empty_columns', 'comparison_type', 'logAxis', 'sort_series_type',
          'sort_series_ascending', 'x_axis_sort', 'x_axis_sort_asc', 'granularity_sqla', 'order_desc', 'contributionMode',
          'show_extra_controls', 'label_type', 'number_format', 'show_labels', 'labels_outside', 'donut', 'innerRadius', 'outerRadius')


class _Report:
    """Collects the loss report: what was imported with changes, and what was not imported."""

    def __init__(self):
        self.items: list[dict] = []

    def add(self, kind: str, name: str, message: str, level: str = 'lost') -> None:
        self.items.append({'level': level, 'kind': kind, 'name': name, 'message': message})


def _clean_name(raw: Any, fallback: str, taken: set, pattern: re.Pattern, allow_space: bool) -> str:
    text = re.sub(r'[^A-Za-z0-9_ .-]' if allow_space else r'[^A-Za-z0-9_]', '_', str(raw or '').strip()) or fallback
    if not re.match(r'[A-Za-z_]', text):
        text = '_' + text
    text = text[:100]
    name, n = text, 2
    while name.lower() in taken or not pattern.match(name):
        name, n = f'{text}_{n}', n + 1
    taken.add(name.lower())
    return name


def read_bundle(data: bytes) -> dict:
    """Read the YAML documents of a Superset export ZIP, by kind.  Raises ``BIJobError`` for anything that is not a safe export."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError):
        raise BIJobError('this is not a ZIP archive', path='bundle')
    infos = [i for i in archive.infolist() if not i.is_dir()]
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > MAX_TOTAL_BYTES or any(i.file_size > MAX_ENTRY_BYTES for i in infos):
        raise BIJobError('the archive is too large to import', path='bundle')
    names = {}
    for info in infos:
        clean = posixpath.normpath(info.filename.replace('\\', '/'))
        if clean.startswith('/') or clean.startswith('..') or '/../' in f'/{clean}/':
            raise BIJobError('the archive holds an unsafe path', path=info.filename)
        names[clean] = info
    meta_path = next((n for n in sorted(names, key=len) if posixpath.basename(n) == 'metadata.yaml'), None)
    if meta_path is None:
        raise BIJobError('metadata.yaml is missing: this is not a Superset export', path='bundle')
    root = posixpath.dirname(meta_path)

    def load(path):
        try:
            doc = yaml.safe_load(archive.read(names[path]).decode('utf-8'))
        except (yaml.YAMLError, UnicodeDecodeError):
            raise BIJobError('a file in the archive is not valid YAML', path=path)
        return doc

    meta = load(meta_path)
    if not isinstance(meta, Mapping) or str(meta.get('type') or '') not in KINDS:
        raise BIJobError('metadata.yaml does not describe a Superset export', path=meta_path)
    out = {'version': str(meta.get('version') or ''), 'databases': [], 'datasets': [], 'charts': [], 'dashboards': [], 'skipped': []}
    folders = {'databases': 'databases', 'datasets': 'datasets', 'charts': 'charts', 'dashboards': 'dashboards'}
    for path in sorted(names):
        if path == meta_path or not path.endswith(('.yaml', '.yml')):
            continue
        rel = posixpath.relpath(path, root) if root else path
        top = rel.split('/', 1)[0]
        if top not in folders:
            out['skipped'].append(rel)
            continue
        doc = load(path)
        if isinstance(doc, Mapping):
            out[top].append(dict(doc, _file=rel))
        else:
            out['skipped'].append(rel)
    return out


def _metric_of(metric: Any, saved: Mapping) -> tuple[str, str] | None:
    """A metric as ``(function, column)``; ``None`` when it needs custom SQL.  ``column`` is empty for a plain count."""
    if isinstance(metric, Mapping):
        if metric.get('expressionType') == 'SIMPLE' and str(metric.get('aggregate') or '').upper() in _AGG:
            column = (metric.get('column') or {}).get('column_name') or ''
            return _AGG[str(metric['aggregate']).upper()], str(column)
        if metric.get('expressionType') == 'SQL':
            return _metric_of(metric.get('sqlExpression'), {})
        return None
    text = str(metric or '')
    if text == 'count' and text not in saved:                  # Superset's built-in row count
        return 'count', ''
    if text in saved:
        return _metric_of((saved[text] or {}).get('expression'), {})
    found = _SIMPLE_METRIC.match(text)
    if found:
        return found.group(1).lower(), (found.group(3) or '')
    return None


def _dataset_to_datasource(ds: Mapping, connection_ref: str, taken: set, report: _Report) -> dict | None:
    label = str(ds.get('table_name') or ds.get('_file'))
    if ds.get('sql'):
        report.add('dataset', label, 'virtual dataset (saved SQL) not imported; create a datasource over a table or view', 'skipped')
        return None
    columns, dropped, calculated = [], [], []
    for col in ds.get('columns') or []:
        name = str((col or {}).get('column_name') or '')
        if (col or {}).get('expression'):
            calculated.append(name)
        elif _IDENT.match(name):
            columns.append({'name': name, 'type': str(col.get('type') or '')})
        else:
            dropped.append(name)
    if calculated:
        report.add('dataset', label, f'calculated columns not imported: {", ".join(calculated[:8])}')
    if dropped:
        report.add('dataset', label, f'columns with names the job model cannot hold were left out: {", ".join(dropped[:8])}')
    saved = [m for m in ds.get('metrics') or [] if (m or {}).get('metric_name')]
    if saved:
        report.add('dataset', label, f'{len(saved)} saved metric(s) are used only where a chart applies them; they are not kept as objects', 'info')
    schema = str(ds.get('schema') or '').strip()
    name = _clean_name(ds.get('table_name'), 'datasource', taken, _IDENT, False)
    raw = {'name': name, 'mode': 'cached', 'connection_ref': connection_ref,
           'object': {'kind': 'table', 'name': f'{schema}.{ds["table_name"]}' if schema else str(ds['table_name'])}, 'columns': columns}
    try:
        return normalize_datasource(raw)
    except BIJobError as exc:
        report.add('dataset', label, f'not imported: {exc}', 'skipped')
        return None


def _chart_to_display(chart: Mapping, source: Mapping, taken: set, report: _Report) -> dict | None:
    label = str(chart.get('slice_name') or chart.get('_file'))
    viz = str(chart.get('viz_type') or '')
    if viz not in VIZ:
        report.add('chart', label, f'chart type "{viz}" is not supported; chart not imported', 'skipped')
        return None
    params = chart.get('params') if isinstance(chart.get('params'), Mapping) else {}
    saved = {m['metric_name']: m for m in (source['dataset'].get('metrics') or []) if m.get('metric_name')}
    columns = {c['name'] for c in source['datasource']['columns']}
    display: dict[str, Any] = {'name': _clean_name(label, 'display', taken, re.compile(r'^[A-Za-z_][A-Za-z0-9_ .-]{0,119}$'), True),
                               'title': label, 'chart_type': VIZ[viz], 'datasources': [source['datasource']['name']]}
    if chart.get('description'):
        display['description'] = str(chart['description'])
    if params.get('row_limit'):
        try:
            display['row_limit'] = max(1, int(params['row_limit']))
        except (TypeError, ValueError):
            pass
    groups = [g for g in ([params.get('x_axis')] if isinstance(params.get('x_axis'), str) else []) + list(params.get('groupby') or [])
              if isinstance(g, str)]
    metrics = list(params.get('metrics') or ([params['metric']] if params.get('metric') else []))
    if VIZ[viz] not in ('table', 'pivot') and groups and metrics:
        function = _metric_of(metrics[0], saved)
        if function is None:
            report.add('chart', label, 'its metric is custom SQL and was not imported; the display draws the rows as they are')
        elif groups[0] not in columns:
            report.add('chart', label, f'group column {groups[0]} is not a column of the datasource; grouping not imported')
        elif function[1] and function[1] not in columns:
            report.add('chart', label, f'metric column {function[1]} is not a column of the datasource; grouping not imported')
        else:
            display['aggregate'] = {'group_by': groups[0], 'function': function[0], **({'value': function[1]} if function[1] else {})}
        if len(groups) > 1:
            report.add('chart', label, f'additional group-by columns not imported: {", ".join(groups[1:4])}')
        if len(metrics) > 1:
            report.add('chart', label, f'{len(metrics) - 1} additional metric(s) not imported')
    if params.get('adhoc_filters') or params.get('where') or params.get('having'):
        report.add('chart', label, 'chart filters were not imported')
    other = sorted(k for k in params if k not in _STYLE and k not in (
        'x_axis', 'groupby', 'metrics', 'metric', 'row_limit', 'adhoc_filters', 'where', 'having', 'all_columns', 'columns', 'query_mode'))
    styled = [k for k in params if k in _STYLE and params[k] not in (None, '', [], {}, False)]
    if other or styled:
        report.add('chart', label, f'options not imported: {len(other) + len(styled)} (e.g. {", ".join((other + styled)[:5])})', 'info')
    try:
        return normalize_display(display, [source['datasource']['name']])
    except BIJobError as exc:
        report.add('chart', label, f'not imported: {exc}', 'skipped')
        return None


def _charts_in(position: Mapping) -> tuple[list[str], int]:
    """Chart UUIDs of a dashboard layout in reading order, and the largest number of charts in one row."""
    order: list[str] = []
    widest = 1

    def walk(node_id, seen):
        nonlocal widest
        node = position.get(node_id)
        if not isinstance(node, Mapping) or node_id in seen:
            return
        seen = seen | {node_id}
        if node.get('type') == 'CHART':
            uuid = (node.get('meta') or {}).get('uuid')
            if uuid and uuid not in order:
                order.append(str(uuid))
            return
        children = [c for c in node.get('children') or [] if isinstance(c, str)]
        if node.get('type') == 'ROW':
            widest = max(widest, sum(1 for c in children if (position.get(c) or {}).get('type') == 'CHART'))
        for child in children:
            walk(child, seen)

    walk('ROOT_ID', frozenset())
    return order, widest


def plan_import(bundle: Mapping, connection_ref: str, existing: Mapping | None = None) -> dict:
    """Map a read bundle to ``{datasources, displays, dashboards, report}``; nothing is applied.

    ``existing`` holds the names already in the job (``datasources``, ``displays``, ``dashboards``); imported items get distinct names.
    """
    existing = existing or {}
    report = _Report()
    for db in bundle['databases']:
        report.add('database', str(db.get('database_name') or db.get('_file')),
                   'connection details are not imported; the datasources use the connection you chose', 'info')
    for path in bundle['skipped']:
        report.add('file', path, 'not a database, dataset, chart or dashboard file; ignored', 'info')
    taken_ds: set = {n.lower() for n in existing.get('datasources', [])}
    sources: dict[str, dict] = {}
    for ds in bundle['datasets']:
        made = _dataset_to_datasource(ds, connection_ref, taken_ds, report)
        if made:
            sources[str(ds.get('uuid'))] = {'datasource': made, 'dataset': ds}
    taken_display: set = {n.lower() for n in existing.get('displays', [])}
    displays: dict[str, dict] = {}
    for chart in bundle['charts']:
        source = sources.get(str(chart.get('dataset_uuid')))
        if source is None:
            report.add('chart', str(chart.get('slice_name') or chart.get('_file')), 'its dataset was not imported; chart not imported', 'skipped')
            continue
        made = _chart_to_display(chart, source, taken_display, report)
        if made:
            displays[str(chart.get('uuid'))] = made
    dashboards = []
    taken_board: set = {n.lower() for n in existing.get('dashboards', [])}
    for board in bundle['dashboards']:
        label = str(board.get('dashboard_title') or board.get('_file'))
        order, widest = _charts_in(board.get('position') if isinstance(board.get('position'), Mapping) else {})
        shown = [displays[u]['name'] for u in order if u in displays]
        missing = len([u for u in order if u not in displays])
        if missing:
            report.add('dashboard', label, f'{missing} chart(s) were not imported and are missing from the dashboard')
        if not shown:
            report.add('dashboard', label, 'no chart of this dashboard could be imported; dashboard not imported', 'skipped')
            continue
        position = board.get('position') if isinstance(board.get('position'), Mapping) else {}
        if any((n or {}).get('type') == 'TABS' for n in position.values() if isinstance(n, Mapping)):
            report.add('dashboard', label, 'tabs are flattened into one page')
        if any((n or {}).get('type') in ('MARKDOWN', 'HEADER', 'DIVIDER') and (n.get('meta') or {}).get('text') for n in position.values()
               if isinstance(n, Mapping) and n.get('type') != 'HEADER'):
            report.add('dashboard', label, 'text, markdown and divider components are not imported')
        if board.get('css'):
            report.add('dashboard', label, 'custom CSS is not imported')
        columns_used = {c['name'] for u in order if u in displays for s in sources.values() if s['datasource']['name'] in displays[u]['datasources']
                        for c in s['datasource']['columns']}
        filters = []
        for native in ((board.get('metadata') or {}).get('native_filter_configuration') or []):
            target = ((native.get('targets') or [{}])[0].get('column') or {}).get('name')
            if native.get('filterType') == 'filter_select' and target in columns_used and target not in [f['column'] for f in filters]:
                filters.append({'column': target, 'label': str(native.get('name') or target)})
            else:
                report.add('dashboard', label, f'filter "{native.get("name") or native.get("id")}" ({native.get("filterType")}) was not imported')
        try:
            dashboards.append(normalize_dashboard({
                'name': _clean_name(label, 'dashboard', taken_board, re.compile(r'^[A-Za-z_][A-Za-z0-9_ .-]{0,119}$'), True),
                'title': label, 'displays': shown, 'columns': min(widest, 4), 'filters': filters}, shown))
        except BIJobError as exc:
            report.add('dashboard', label, f'not imported: {exc}', 'skipped')
    return {'datasources': [s['datasource'] for s in sources.values()], 'displays': list(displays.values()), 'dashboards': dashboards,
            'report': report.items}
