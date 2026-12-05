##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Superset export: the bundle holds no credentials, is stable, and survives a round trip through the importer."""

import io
import zipfile

import yaml

from pgadmin.cdeadmin.bi_jobs.superset_export import export_job
from pgadmin.cdeadmin.bi_jobs.superset_import import plan_import, read_bundle

COLS = [{'name': 'status', 'type': 'TEXT'}, {'name': 'technician', 'type': 'TEXT'}, {'name': 'priority', 'type': 'INTEGER'}]


def job():
    return {
        'job_id': 'job-1', 'name': 'Work orders', 'parameters': [],
        'connections': [{'connection_ref': '20:main', 'label': 'Demo SQLite', 'engine': 'SQLite', 'database_name': 'demo.sqlite',
                         'account_name': 'secret-account'}],
        'datasources': [{'name': 'work_orders', 'mode': 'cached', 'connection_ref': '20:main', 'columns': COLS,
                         'object': {'kind': 'table', 'name': 'main.work_orders'}},
                        {'name': 'lookup', 'mode': 'local', 'connection_ref': None, 'object': None, 'columns': COLS}],
        'displays': [
            {'name': 'By status', 'title': 'Orders by status', 'chart_type': 'bar', 'datasources': ['work_orders'],
             'aggregate': {'group_by': 'status', 'function': 'count'}, 'row_limit': 50},
            {'name': 'Total priority', 'title': 'Total priority', 'chart_type': 'kpi', 'datasources': ['work_orders'],
             'aggregate': {'function': 'sum', 'value': 'priority'}},
            {'name': 'All', 'title': 'All orders', 'chart_type': 'table', 'datasources': ['work_orders']},
            {'name': 'Mapped', 'title': 'Mapped', 'chart_type': 'line', 'datasources': ['work_orders'], 'mapping': {'x': 'status', 'y': 'priority'}},
            {'name': 'Graph', 'title': 'Graph', 'chart_type': 'graph', 'datasources': ['work_orders']},
            {'name': 'From lookup', 'title': 'From lookup', 'chart_type': 'table', 'datasources': ['lookup']}],
        'dashboards': [{'name': 'Board', 'title': 'Work board', 'displays': ['By status', 'Total priority', 'All', 'Graph'], 'columns': 2,
                        'filters': [{'column': 'technician', 'label': 'Technician'}, {'column': 'nowhere', 'label': 'Nowhere'}]}]}


def files(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n.split('/', 1)[1]: yaml.safe_load(z.read(n)) for n in z.namelist()}


def lines(info, level=None):
    return [r['message'] for r in info['report'] if level is None or r['level'] == level]


def test_the_bundle_has_superset_files_and_no_credentials():
    data, info = export_job(job())
    f = files(data)
    assert f['metadata.yaml']['type'] == 'Dashboard' and info['counts'] == {'datasets': 1, 'charts': 4, 'dashboards': 1}
    db = f['databases/Demo SQLite.yaml']
    assert db['sqlalchemy_uri'] == 'sqlite://localhost/demo.sqlite' and 'secret-account' not in str(f)
    chart = next(v for k, v in f.items() if k.startswith('charts/') and v['slice_name'] == 'Orders by status')
    assert chart['viz_type'] == 'echarts_timeseries_bar' and chart['params']['x_axis'] == 'status' and chart['params']['row_limit'] == 50
    assert chart['params']['metrics'][0]['sqlExpression'] == 'COUNT(*)'
    kpi = next(v for v in f.values() if isinstance(v, dict) and v.get('slice_name') == 'Total priority')
    assert kpi['viz_type'] == 'big_number_total' and kpi['params']['metric']['aggregate'] == 'SUM'
    assert kpi['params']['metric']['column'] == {'column_name': 'priority'}


def test_what_superset_cannot_hold_is_reported():
    _, info = export_job(job())
    skipped = lines(info, 'skipped')
    assert any('local (cache-only) datasource' in m for m in skipped) and any('"graph" has no Superset equivalent' in m for m in skipped)
    assert any('its datasource was not exported' in m for m in skipped)
    assert any('placeholder' in m for m in lines(info, 'info')) and any('column mapping became a sum of priority' in m for m in lines(info))
    assert any('filter "nowhere" matches no exported dataset' in m for m in lines(info)) and any('missing' in m for m in lines(info))


def test_ids_are_stable_between_exports():
    a = files(export_job(job())[0])
    b = files(export_job(job())[0])
    assert a == b
    assert len({v['uuid'] for k, v in a.items() if k.startswith(('charts/', 'datasets/', 'databases/', 'dashboards/'))}) == 7


def test_layout_and_filters_are_written_for_the_dashboard():
    f = files(export_job(job())[0])
    board = f['dashboards/Board.yaml']
    pos = board['position']
    assert pos['GRID_ID']['children'] == ['ROW-1', 'ROW-2'] and len(pos['ROW-1']['children']) == 2 and pos['CHART-1']['meta']['width'] == 6
    native = board['metadata']['native_filter_configuration']
    assert [n['name'] for n in native] == ['Technician'] and native[0]['targets'][0]['column'] == {'name': 'technician'}


def test_a_round_trip_through_the_importer_keeps_charts_grouping_and_dashboard():
    data, _ = export_job(job())
    plan = plan_import(read_bundle(data), '20:main')
    by = {d['title']: d for d in plan['displays']}
    assert by['Orders by status']['chart_type'] == 'bar' and by['Orders by status']['aggregate'] == {'group_by': 'status', 'function': 'count'}
    assert by['Orders by status']['row_limit'] == 50
    assert by['Total priority']['chart_type'] == 'kpi'
    assert by['All orders']['chart_type'] == 'table'
    assert [d['object']['name'] for d in plan['datasources']] == ['main.work_orders']
    assert [c['name'] for c in plan['datasources'][0]['columns']] == ['status', 'technician', 'priority']
    board = plan['dashboards'][0]
    assert board['title'] == 'Work board' and board['columns'] == 2 and board['filters'] == [{'column': 'technician', 'label': 'Technician', 'type': 'values', 'widget': 'select'}]
    assert board['displays'] == ['Orders by status', 'Total priority', 'All orders']


def test_a_job_with_no_dashboard_exports_charts_only():
    j = job()
    j['dashboards'] = []
    data, info = export_job(j)
    assert files(data)['metadata.yaml']['type'] == 'Slice' and info['counts']['dashboards'] == 0


def test_a_round_trip_keeps_the_order_of_the_displays():
    j = job()
    j['displays'] = [d for d in j['displays'] if d['name'] in ('All', 'By status', 'Total priority')]
    plan = plan_import(read_bundle(export_job(j)[0]), '20:main')
    assert [d['title'] for d in plan['displays']] == ['Orders by status', 'Total priority', 'All orders']      # the job's own order


OPTIONS = {'sort': 'value_desc', 'top_n': 3, 'show_values': False, 'number_format': {'decimals': 2}}


def with_options(options, name='By status'):
    j = job()
    next(d for d in j['displays'] if d['name'] == name)['options'] = options
    return j


def test_display_options_are_written_as_superset_chart_params():
    f = files(export_job(with_options(OPTIONS))[0])
    chart = next(v for k, v in f.items() if k.startswith('charts/') and v['slice_name'] == 'Orders by status')
    assert chart['params']['show_value'] is False and chart['params']['y_axis_format'] == ',.2f'
    assert chart['params']['x_axis_sort'] == 'count' and chart['params']['x_axis_sort_asc'] is False and chart['params']['row_limit'] == 3        # the top N


def test_options_that_a_superset_chart_cannot_hold_are_named_and_the_rest_is_still_written():
    _, info = export_job(with_options({'color': '#112233', 'number_format': {'decimals': 1, 'suffix': ' wo'}}))
    notes = [r['message'] for r in info['report'] if r['name'] == 'By status']
    assert any('single colour' in n for n in notes) and any('after the number' in n for n in notes)
    assert not any('display options' in r['message'] for r in info['report'])                      # no blanket "not carried" any more


def test_options_survive_a_round_trip_through_the_importer():
    plan = plan_import(read_bundle(export_job(with_options(OPTIONS))[0]), '20:main')
    bar = next(d for d in plan['displays'] if d['title'] == 'Orders by status')
    assert bar['options'] == {'sort': 'value_desc', 'top_n': 3, 'show_values': False, 'number_format': {'decimals': 2}}
    assert bar['row_limit'] == 2000                                                                  # the row limit became the top N: the cap on raw rows is back to the default
    shown = plan_import(read_bundle(export_job(with_options({'show_values': True, 'sort': 'label_asc'}))[0]), '20:main')
    assert next(d for d in shown['displays'] if d['title'] == 'Orders by status')['options'] == {'sort': 'label_asc'}      # showing values is the default: not stored


RULES = [{'column': 'priority', 'operator': '>=', 'value': 3, 'color': '#ffcc00', 'row': True}, {'column': 'priority', 'operator': 'between', 'value': 1, 'value2': 2, 'color': '#00ccff'},
         {'column': 'status', 'operator': 'contains', 'value': 'open', 'color': '#112233'}]


def test_table_rules_round_trip_and_a_text_rule_is_named():
    j = with_options({'conditional_formatting': RULES}, name='All')
    data, info = export_job(j)
    f = files(data)
    table = next(v for v in f.values() if isinstance(v, dict) and v.get('slice_name') == 'All orders')
    assert [e['column'] for e in table['params']['conditional_formatting']] == ['priority', 'priority'] and table['params']['conditional_formatting'][0]['toAllRow'] is True
    assert any('compares text' in r['message'] and r['name'] == 'All' for r in info['report'])
    plan = plan_import(read_bundle(data), '20:main')
    back = next(d for d in plan['displays'] if d['title'] == 'All orders')
    assert back['options']['conditional_formatting'] == RULES[:2] and not any('conditional_formatting' in r['message'] for r in plan['report'])


def test_a_series_split_round_trips_with_its_stack_and_legend():
    j = with_options({'stack': 'percent', 'legend': False}, name='All')
    d = next(x for x in j['displays'] if x['name'] == 'All')
    d.update(chart_type='bar', aggregate={'group_by': 'technician', 'series_by': 'status', 'function': 'count'})
    data, _ = export_job(j)
    chart = next(v for v in files(data).values() if isinstance(v, dict) and v.get('slice_name') == 'All orders')
    assert chart['params']['x_axis'] == 'technician' and chart['params']['groupby'] == ['status'] and chart['params']['stack'] == 'Expand' and chart['params']['show_legend'] is False
    back = next(d for d in plan_import(read_bundle(data), '20:main')['displays'] if d['title'] == 'All orders')
    assert back['aggregate'] == {'group_by': 'technician', 'series_by': 'status', 'function': 'count'} and back['options'] == {'stack': 'percent', 'legend': False}
