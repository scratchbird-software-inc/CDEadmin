##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Superset bundle import: file shapes follow Superset's own export (databases, datasets, charts, dashboards linked by UUID)."""

import io
import zipfile

import pytest
import yaml

from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.superset_import import plan_import, read_bundle

DB, DS, VIRT, C1, C2, C3, C4, DASH = ('00000000-0000-4000-8000-00000000000%d' % i for i in range(1, 9))


def bundle(extra=None, prefix='dashboard_export_2026'):
    files = {
        'metadata.yaml': {'version': '1.0.0', 'type': 'Dashboard', 'timestamp': '2026-01-01T00:00:00+00:00'},
        'databases/demo.yaml': {'database_name': 'demo', 'sqlalchemy_uri': 'postgresql://u:XXXXXXXXXX@host/db', 'uuid': DB, 'version': '1.0.0'},
        'datasets/demo/orders.yaml': {
            'table_name': 'orders', 'schema': 'public', 'sql': None, 'uuid': DS, 'database_uuid': DB, 'version': '1.0.0',
            'columns': [{'column_name': 'status', 'type': 'VARCHAR'}, {'column_name': 'qty', 'type': 'INTEGER'},
                        {'column_name': 'Order Date', 'type': 'DATE'}, {'column_name': 'double_qty', 'type': 'INTEGER', 'expression': 'qty*2'}],
            'metrics': [{'metric_name': 'total_qty', 'expression': 'SUM(qty)'}, {'metric_name': 'odd', 'expression': 'SUM(qty)/COUNT(*)'}]},
        'datasets/demo/virtual.yaml': {'table_name': 'virt', 'sql': 'select 1', 'uuid': VIRT, 'database_uuid': DB, 'columns': []},
        'charts/by_status.yaml': {
            'slice_name': 'Qty by status', 'viz_type': 'echarts_timeseries_bar', 'uuid': C1, 'dataset_uuid': DS, 'version': '1.0.0',
            'params': {'x_axis': 'status', 'metrics': ['total_qty', 'count'], 'groupby': ['Order Date'], 'row_limit': 500,
                       'adhoc_filters': [{'clause': 'WHERE'}], 'color_scheme': 'supersetColors', 'show_legend': True, 'custom_thing': 1}},
        'charts/custom.yaml': {'slice_name': 'Odd ratio', 'viz_type': 'pie', 'uuid': C2, 'dataset_uuid': DS,
                               'params': {'groupby': ['status'], 'metric': 'odd'}},
        'charts/map.yaml': {'slice_name': 'World', 'viz_type': 'world_map', 'uuid': C3, 'dataset_uuid': DS, 'params': {}},
        'charts/orphan.yaml': {'slice_name': 'Virtual', 'viz_type': 'table', 'uuid': C4, 'dataset_uuid': VIRT, 'params': {}},
        'dashboards/ops.yaml': {
            'dashboard_title': 'Ops board', 'uuid': DASH, 'css': 'body{}', 'version': '1.0.0',
            'position': {
                'ROOT_ID': {'children': ['GRID_ID'], 'id': 'ROOT_ID', 'type': 'ROOT'},
                'GRID_ID': {'children': ['ROW-1', 'ROW-2'], 'id': 'GRID_ID', 'type': 'GRID'},
                'ROW-1': {'children': ['CHART-1', 'CHART-2', 'CHART-3'], 'id': 'ROW-1', 'type': 'ROW'},
                'ROW-2': {'children': ['CHART-4'], 'id': 'ROW-2', 'type': 'ROW'},
                'CHART-1': {'id': 'CHART-1', 'type': 'CHART', 'meta': {'uuid': C1}},
                'CHART-2': {'id': 'CHART-2', 'type': 'CHART', 'meta': {'uuid': C2}},
                'CHART-3': {'id': 'CHART-3', 'type': 'CHART', 'meta': {'uuid': C3}},
                'CHART-4': {'id': 'CHART-4', 'type': 'CHART', 'meta': {'uuid': C4}}},
            'metadata': {'native_filter_configuration': [
                {'id': 'f1', 'name': 'Status', 'filterType': 'filter_select', 'targets': [{'column': {'name': 'status'}}]},
                {'id': 'f2', 'name': 'Dates', 'filterType': 'filter_time', 'targets': [{}]}]}},
    }
    files.update(extra or {})
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for path, doc in files.items():
            if doc is not None:
                z.writestr(f'{prefix}/{path}' if prefix else path, yaml.safe_dump(doc))
    return buf.getvalue()


def plan(**kw):
    return plan_import(read_bundle(bundle(**kw)), '20:main')


def lines(p, kind=None, level=None):
    return [r for r in p['report'] if (kind is None or r['kind'] == kind) and (level is None or r['level'] == level)]


def test_datasets_become_cached_datasources_without_losing_columns_silently():
    p = plan()
    assert [d['name'] for d in p['datasources']] == ['orders']
    ds = p['datasources'][0]
    assert ds['mode'] == 'cached' and ds['connection_ref'] == '20:main' and ds['object'] == {'kind': 'table', 'name': 'public.orders'}
    assert [c['name'] for c in ds['columns']] == ['status', 'qty']                       # calculated and oddly named columns left out
    messages = ' '.join(r['message'] for r in lines(p, 'dataset'))
    assert 'calculated columns not imported: double_qty' in messages and 'Order Date' in messages
    assert any('virtual dataset' in r['message'] for r in lines(p, 'dataset', 'skipped'))
    assert 'XXXXXXXXXX' not in str(p) and 'postgresql://' not in str(p)                   # no connection details are carried over


def test_charts_map_type_grouping_and_metric_and_report_the_rest():
    p = plan()
    by = {d['title']: d for d in p['displays']}
    bar = by['Qty by status']
    assert bar['chart_type'] == 'bar' and bar['row_limit'] == 500
    assert bar['aggregate'] == {'group_by': 'status', 'function': 'sum', 'value': 'qty'}      # saved metric SUM(qty) resolved
    msgs = [r['message'] for r in lines(p, 'chart')]
    assert any('additional group-by columns not imported: Order Date' in m for m in msgs)
    assert any('1 additional metric' in m for m in msgs)
    assert by['Qty by status']['aggregate']['function'] == 'sum' and any('chart filters were not imported' in m for m in msgs)
    assert any(m.startswith('options not imported') for m in msgs)
    pie = by['Odd ratio']
    assert pie['chart_type'] == 'pie' and 'aggregate' not in pie
    assert any('custom SQL' in m for m in msgs)
    assert not any(t in by for t in ('World', 'Virtual'))
    assert any('"world_map" is not supported' in m for m in msgs) and any('its dataset was not imported' in m for m in msgs)


def test_dashboard_keeps_order_rows_and_filters_and_reports_losses():
    p = plan()
    board = p['dashboards'][0]
    assert board['name'] == 'Ops board' and board['displays'] == ['Qty by status', 'Odd ratio']
    assert board['columns'] == 3 and board['filters'] == [{'column': 'status', 'label': 'Status', 'type': 'values', 'widget': 'select'}]
    msgs = [r['message'] for r in lines(p, 'dashboard')]
    assert any('2 chart(s) were not imported' in m for m in msgs) and any('custom CSS' in m for m in msgs)
    assert any('filter "Dates" (filter_time) was not imported' in m for m in msgs)


def test_names_are_made_distinct_from_what_the_job_already_holds():
    p = plan_import(read_bundle(bundle()), '20:main', {'datasources': ['orders'], 'displays': ['Qty by status'], 'dashboards': ['Ops board']})
    assert p['datasources'][0]['name'] == 'orders_2'
    assert [d['name'] for d in p['displays']][0] == 'Qty by status_2'
    assert p['dashboards'][0]['name'] == 'Ops board_2'


def test_a_bundle_without_a_root_folder_is_accepted():
    assert [d['name'] for d in plan(prefix='')['datasources']] == ['orders']


@pytest.mark.parametrize('data,message', [
    (b'not a zip', 'not a ZIP'),
    (None, 'metadata.yaml is missing'),
])
def test_bad_archives_are_refused(data, message):
    if data is None:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('charts/x.yaml', 'a: 1')
        data = buf.getvalue()
    with pytest.raises(BIJobError, match=message):
        read_bundle(data)


def test_unsafe_paths_wrong_types_and_bad_yaml_are_refused():
    def zipped(files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for k, v in files.items():
                z.writestr(k, v)
        return buf.getvalue()
    with pytest.raises(BIJobError, match='unsafe path'):
        read_bundle(zipped({'metadata.yaml': 'type: Dashboard', '../evil.yaml': 'a: 1'}))
    with pytest.raises(BIJobError, match='does not describe'):
        read_bundle(zipped({'metadata.yaml': 'type: Something'}))
    with pytest.raises(BIJobError, match='not valid YAML'):
        read_bundle(zipped({'metadata.yaml': 'type: Dashboard', 'charts/a.yaml': 'a: [unclosed'}))
    # YAML tags that would build Python objects are not executed
    with pytest.raises(BIJobError, match='not valid YAML'):
        read_bundle(zipped({'metadata.yaml': 'type: Dashboard', 'charts/a.yaml': '!!python/object/apply:os.system ["echo x"]'}))


def test_the_builtin_count_metric_is_a_row_count():
    p = plan(extra={'charts/by_status.yaml': {
        'slice_name': 'Count by status', 'viz_type': 'pie', 'uuid': C1, 'dataset_uuid': DS, 'params': {'groupby': ['status'], 'metric': 'count'}}})
    pie = next(d for d in p['displays'] if d['title'] == 'Count by status')
    assert pie['aggregate'] == {'group_by': 'status', 'function': 'count'}


def test_value_labels_number_format_and_sort_of_a_superset_chart_become_display_options():
    chart = {'slice_name': 'Qty', 'viz_type': 'echarts_timeseries_bar', 'uuid': C1, 'dataset_uuid': DS,
             'params': {'x_axis': 'status', 'metrics': [{'expressionType': 'SIMPLE', 'aggregate': 'SUM', 'column': {'column_name': 'qty'}, 'label': 'SUM(qty)'}],
                        'show_value': True, 'y_axis_format': '$,.2f', 'x_axis_sort': 'SUM(qty)', 'x_axis_sort_asc': False, 'row_limit': 5,
                        'color_scheme': 'supersetColors', 'zoomable': True}}
    p = plan(extra={'charts/by_status.yaml': chart})
    d = next(x for x in p['displays'] if x['title'] == 'Qty')
    assert d['options'] == {'sort': 'value_desc', 'top_n': 5, 'number_format': {'prefix': '$', 'decimals': 2}}      # showing values is the default
    assert d['row_limit'] == 2000                                                                                   # the limit is the top N now
    note = next(r['message'] for r in p['report'] if r['name'] == 'Qty' and r['message'].startswith('options not imported'))
    assert 'color_scheme' in note and 'show_value' not in note and 'y_axis_format' not in note                  # what was carried is not reported as lost


def test_a_superset_chart_without_value_labels_imports_with_them_off_and_unknown_formats_are_named():
    chart = {'slice_name': 'Plain', 'viz_type': 'pie', 'uuid': C1, 'dataset_uuid': DS, 'params': {'groupby': ['status'], 'metric': 'count', 'number_format': '.4r'}}
    p = plan(extra={'charts/by_status.yaml': chart})
    pie = next(x for x in p['displays'] if x['title'] == 'Plain')
    assert 'options' not in pie and any('".4r"' in r['message'] and 'not imported' in r['message'] for r in p['report'])
    bar = {'slice_name': 'Bars', 'viz_type': 'echarts_timeseries_bar', 'uuid': C1, 'dataset_uuid': DS, 'params': {'x_axis': 'status', 'metrics': ['count']}}
    shown = next(x for x in plan(extra={'charts/by_status.yaml': bar})['displays'] if x['title'] == 'Bars')
    assert shown['options'] == {'show_values': False}                                                              # Superset shows none unless asked
