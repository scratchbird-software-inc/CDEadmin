##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Export of a job as an Apache Superset export bundle (docs/ANALYTICS_JOB_MODEL.md, alpha scope).

The ZIP holds the files Superset's own export writes (``metadata.yaml``, ``databases/``, ``datasets/``, ``charts/``, ``dashboards/``),
linked by UUID.  Identifiers are derived from the job, so exporting twice gives the same UUIDs.  A job never holds a credential, and the
bundle holds none: each database gets a placeholder address that must be set in Superset.  Whatever a Superset bundle cannot say (local
datasources, display types Superset has no equivalent for, the column mapping of a plain chart) is listed in the report.
"""

from __future__ import annotations

import io
import uuid
import zipfile
from typing import Any, Mapping

import yaml

from .import_common import Report
from .option_map import measure_name, superset_params

VERSION = '1.0.0'
_NAMESPACE = uuid.UUID('6f1c7c3e-5d0e-4a39-9f0e-2d7b8b1a9c11')
#: The job's display type to Superset's visualisation type.
VIZ = {'table': 'table', 'pivot': 'pivot_table_v2', 'bar': 'echarts_timeseries_bar', 'line': 'echarts_timeseries_line',
       'area': 'echarts_area', 'scatter': 'echarts_timeseries_scatter', 'pie': 'pie', 'kpi': 'big_number_total',
       'metric': 'gauge_chart', 'funnel': 'funnel', 'histogram': 'histogram_v2'}
SCHEME = {'sqlite': 'sqlite', 'postgresql': 'postgresql', 'mysql': 'mysql', 'mariadb': 'mysql', 'firebird': 'firebird', 'duckdb': 'duckdb'}
_SQL = {'count': 'COUNT', 'sum': 'SUM', 'avg': 'AVG', 'min': 'MIN', 'max': 'MAX'}


def _id(job_id: str, kind: str, name: str) -> str:
    return str(uuid.uuid5(_NAMESPACE, f'{job_id}:{kind}:{name}'))


def _table_of(datasource: Mapping) -> tuple[str | None, str]:
    name = str((datasource.get('object') or {}).get('name') or '')
    schema, _, table = name.rpartition('.')
    return (schema or None), table or name


def _metric(function: str, column: str | None) -> dict:
    if function == 'count':
        return {'expressionType': 'SQL', 'sqlExpression': 'COUNT(*)', 'label': 'count', 'hasCustomLabel': False}
    return {'expressionType': 'SIMPLE', 'column': {'column_name': column}, 'aggregate': _SQL[function],
            'label': f'{_SQL[function]}({column})', 'hasCustomLabel': False}


def _params(display: Mapping, datasource: Mapping, report: Report) -> dict:
    """The ``params`` of a Superset chart for a display: grouping and metric, or the rows as they are."""
    chart, name = display['chart_type'], display['name']
    agg = display.get('aggregate') or {}
    params: dict[str, Any] = {'viz_type': VIZ[chart], 'row_limit': int(display.get('row_limit') or 1000)}
    columns = [c['name'] for c in datasource.get('columns') or []]
    if agg:
        metric = _metric(agg['function'], agg.get('value'))
        group = agg.get('group_by')
        if chart in ('table', 'pivot'):
            params.update({'query_mode': 'aggregate', 'groupby': [group] if group else [], 'metrics': [metric]})
        elif chart in ('pie', 'funnel', 'gauge_chart') or chart in ('kpi', 'metric'):
            params.update({'metric': metric, **({'groupby': [group]} if group and chart in ('pie', 'funnel') else {})})
            if group and chart in ('kpi', 'metric'):
                report.add('display', name, 'a single-value chart has no grouping in Superset; the grouping was left out')
        else:
            params.update({'metrics': [metric], **({'x_axis': group} if group else {}), 'groupby': [agg['series_by']] if agg.get('series_by') else []})
    else:
        mapping = display.get('mapping') or {}
        if chart in ('table', 'pivot'):
            params.update({'query_mode': 'raw', 'all_columns': columns})
        elif mapping.get('x') and mapping.get('y') and chart not in ('pie', 'kpi', 'metric', 'funnel'):
            params.update({'x_axis': mapping['x'], 'metrics': [_metric('sum', mapping['y'])], 'groupby': []})
            report.add('display', name, f'the column mapping became a sum of {mapping["y"]} per {mapping["x"]} (Superset charts summarise)', 'info')
        else:
            report.add('display', name, 'it draws the rows as they are; Superset charts need a grouping and a metric, so it was exported as a table', 'info')
            params.update({'viz_type': 'table', 'query_mode': 'raw', 'all_columns': columns})
    options = display.get('options') or {}
    if options or agg.get('series_by'):
        first = (params.get('metrics') or [params.get('metric')] or [None])[0]
        written, notes = superset_params(options, 'table' if params.get('viz_type') == 'table' else chart, (first or {}).get('label'),
                                         agg.get('group_by') or (display.get('mapping') or {}).get('x'), measure_name(agg), bool(agg.get('series_by')))
        params.update(written)
        for note in notes:
            report.add('display', name, note)
    return params


def export_job(job: Mapping) -> tuple[bytes, dict]:
    """Return ``(zip bytes, {report, counts})`` for a job as returned by the service (never contains credentials)."""
    report = Report()
    job_id = job['job_id']
    connections = {c['connection_ref']: c for c in job.get('connections', [])}
    files: dict[str, Any] = {}
    sources = {}
    for ds in job.get('datasources', []):
        if ds.get('mode') in ('local', 'joined') or not ds.get('object'):
            report.add('datasource', ds['name'], ('a joined datasource is computed locally' if ds.get('mode') == 'joined' else 'a local (cache-only) datasource has no table in a database') + '; it was not exported', 'skipped')
            continue
        sources[ds['name']] = ds
    used_db = {}
    for name, ds in sources.items():
        conn = connections.get(ds['connection_ref'], {})
        db_name = conn.get('label') or conn.get('database_name') or 'database'
        db_uuid = _id(job_id, 'database', ds['connection_ref'])
        if ds['connection_ref'] not in used_db:
            used_db[ds['connection_ref']] = db_uuid
            scheme = SCHEME.get(str(conn.get('engine') or '').lower(), 'postgresql')
            files[f'databases/{db_name}.yaml'] = {
                'database_name': db_name, 'sqlalchemy_uri': f'{scheme}://localhost/{conn.get("database_name") or ""}'.rstrip('/'),
                'cache_timeout': None, 'expose_in_sqllab': True, 'allow_run_async': False, 'allow_ctas': False, 'allow_cvas': False,
                'allow_dml': False, 'allow_file_upload': False, 'extra': {}, 'uuid': db_uuid, 'version': VERSION}
            report.add('database', db_name, 'the address is a placeholder and no credentials are included; set the connection in Superset', 'info')
        schema, table = _table_of(ds)
        files[f'datasets/{db_name}/{table}_{name}.yaml'] = {
            'table_name': table, 'schema': schema, 'sql': None, 'main_dttm_col': None, 'description': ds.get('description') or None,
            'default_endpoint': None, 'offset': 0, 'cache_timeout': None, 'catalog': None, 'params': None, 'template_params': None,
            'filter_select_enabled': True, 'fetch_values_predicate': None, 'extra': None, 'normalize_columns': False,
            'always_filter_main_dttm': False, 'metrics': [{'metric_name': 'count', 'verbose_name': 'COUNT(*)', 'metric_type': 'count',
                                                           'expression': 'COUNT(*)', 'description': None, 'd3format': None,
                                                           'extra': {}, 'warning_text': None}],
            'columns': [{'column_name': c['name'], 'verbose_name': None, 'is_dttm': False, 'is_active': True, 'type': c.get('type') or None,
                         'advanced_data_type': None, 'groupby': True, 'filterable': True, 'expression': None, 'description': None,
                         'python_date_format': None, 'extra': {}} for c in ds.get('columns') or []],
            'version': VERSION, 'uuid': _id(job_id, 'dataset', name), 'database_uuid': db_uuid}
    charts = {}
    for display in job.get('displays', []):
        name = display['name']
        source = sources.get(display['datasources'][0])
        if display['chart_type'] not in VIZ:
            report.add('display', name, f'display type "{display["chart_type"]}" has no Superset equivalent; not exported', 'skipped')
            continue
        if source is None:
            report.add('display', name, 'its datasource was not exported; the display was not exported', 'skipped')
            continue
        params = _params(display, source, report)
        chart_uuid = _id(job_id, 'chart', name)
        params['datasource'] = f'{len(charts) + 1}__table'
        files[f'charts/{len(charts) + 1:03d}_{name}.yaml'] = {
            'slice_name': display.get('title') or name, 'description': display.get('description') or None, 'certified_by': None,
            'certification_details': None, 'viz_type': params['viz_type'], 'params': params, 'query_context': None, 'cache_timeout': None,
            'uuid': chart_uuid, 'version': VERSION, 'dataset_uuid': _id(job_id, 'dataset', source['name'])}
        charts[name] = {'uuid': chart_uuid, 'id': len(charts) + 1, 'title': display.get('title') or name, 'dataset': source['name']}
    if job.get('parameters'):
        report.add('job', job['name'], 'job parameters are not part of a Superset export and were not exported')
    boards = job.get('dashboards', [])
    for board in boards:
        shown = [charts[n] for n in board['displays'] if n in charts]
        if len(shown) != len(board['displays']):
            report.add('dashboard', board['name'], f'{len(board["displays"]) - len(shown)} display(s) were not exported and are missing')
        if not shown:
            report.add('dashboard', board['name'], 'no display of this dashboard could be exported; dashboard not exported', 'skipped')
            continue
        per_row = max(1, min(int(board.get('columns') or 2), 4))
        position: dict[str, Any] = {
            'DASHBOARD_VERSION_KEY': 'v2', 'ROOT_ID': {'children': ['GRID_ID'], 'id': 'ROOT_ID', 'type': 'ROOT'},
            'GRID_ID': {'children': [], 'id': 'GRID_ID', 'parents': ['ROOT_ID'], 'type': 'GRID'},
            'HEADER_ID': {'id': 'HEADER_ID', 'meta': {'text': board.get('title') or board['name']}, 'type': 'HEADER'}}
        for r in range(0, len(shown), per_row):
            row_id = f'ROW-{r // per_row + 1}'
            position['GRID_ID']['children'].append(row_id)
            position[row_id] = {'children': [], 'id': row_id, 'meta': {'background': 'BACKGROUND_TRANSPARENT'}, 'type': 'ROW',
                                'parents': ['ROOT_ID', 'GRID_ID']}
            for chart in shown[r:r + per_row]:
                node = f'CHART-{chart["id"]}'
                position[row_id]['children'].append(node)
                position[node] = {'children': [], 'id': node, 'type': 'CHART', 'parents': ['ROOT_ID', 'GRID_ID', row_id],
                                  'meta': {'chartId': chart['id'], 'height': 50, 'width': 12 // per_row, 'sliceName': chart['title'],
                                           'uuid': chart['uuid']}}
        native = []
        for f in board.get('filters', []):
            targets = [{'datasetUuid': _id(job_id, 'dataset', c['dataset']), 'column': {'name': f['column']}} for c in shown
                       if f['column'] in [x['name'] for x in sources[c['dataset']].get('columns') or []]]
            if targets:
                native.append({'id': 'NATIVE_FILTER-' + _id(job_id, 'filter', board['name'] + f['column'])[:12], 'name': f.get('label') or f['column'],
                               'filterType': 'filter_select', 'type': 'NATIVE_FILTER', 'targets': targets[:1], 'controlValues': {},
                               'defaultDataMask': {'filterState': {}, 'extraFormData': {}}, 'cascadeParentIds': [],
                               'scope': {'rootPath': ['ROOT_ID'], 'excluded': []}})
            else:
                report.add('dashboard', board['name'], f'filter "{f["column"]}" matches no exported dataset; not exported')
        files[f'dashboards/{board["name"]}.yaml'] = {
            'dashboard_title': board.get('title') or board['name'], 'description': None, 'css': '', 'slug': None, 'certified_by': None,
            'certification_details': None, 'published': False, 'uuid': _id(job_id, 'dashboard', board['name']), 'position': position,
            'metadata': {'native_filter_configuration': native, 'color_scheme': '', 'refresh_frequency': 0, 'timed_refresh_immune_slices': [],
                         'expanded_slices': {}, 'label_colors': {}, 'shared_label_colors': {}, 'map_label_colors': {}, 'color_scheme_domain': []},
            'version': VERSION}
    kind = 'Dashboard' if any(p.startswith('dashboards/') for p in files) else 'Slice'
    root = f'job_export_{job["name"].replace(" ", "_")}'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{root}/metadata.yaml', yaml.safe_dump({'version': VERSION, 'type': kind, 'timestamp': '1970-01-01T00:00:00+00:00'}, sort_keys=False))
        for path, doc in sorted(files.items()):
            z.writestr(f'{root}/{path}', yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))
    counts = {'datasets': sum(1 for p in files if p.startswith('datasets/')), 'charts': len(charts),
              'dashboards': sum(1 for p in files if p.startswith('dashboards/'))}
    return buf.getvalue(), {'report': report.items, 'counts': counts, 'filename': f'{root}.zip'}
