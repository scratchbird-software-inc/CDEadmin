##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Metabase serialization export: no credentials, stable ids, and a round trip through the importer."""

import io
import json
import zipfile

import yaml
from test_bi_superset_export import job

from pgadmin.cdeadmin.bi_jobs.metabase_export import export_job
from pgadmin.cdeadmin.bi_jobs.metabase_import import plan_import, read_bundle


def files(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return {n.split('/', 1)[1]: yaml.safe_load(z.read(n)) for n in z.namelist()}


def lines(info, level=None):
    return [r['message'] for r in info['report'] if level is None or r['level'] == level]


def by_model(f, model):
    return [v for v in f.values() if v.get('serdes/meta', [{}])[-1].get('model') == model]


def test_the_bundle_has_the_serialization_files_and_no_credentials():
    data, info = export_job(job())
    f = files(data)
    assert info['counts'] == {'datasets': 1, 'charts': 4, 'dashboards': 1}
    db = by_model(f, 'Database')[0]
    assert db['name'] == 'Demo SQLite' and db['engine'] == 'sqlite' and 'details' not in db and 'secret-account' not in str(f)
    table = by_model(f, 'Table')[0]
    assert table['name'] == 'work_orders' and table['schema'] == 'main' and table['db_id'] == 'Demo SQLite'
    fields = {v['name']: v for v in sorted(by_model(f, 'Field'), key=lambda v: v['position'])}
    assert list(fields) == ['status', 'technician', 'priority'] and fields['priority']['base_type'] == 'type/Integer'
    assert fields['status']['table_id'] == ['Demo SQLite', 'main', 'work_orders']
    assert [m['model'] for m in fields['status']['serdes/meta']] == ['Database', 'Schema', 'Table', 'Field']
    assert len(by_model(f, 'Collection')) == 1 and len(by_model(f, 'Card')) == 4 and len(by_model(f, 'Dashboard')) == 1


def test_questions_use_name_path_references_and_the_right_display():
    f = files(export_job(job())[0])
    cards = {c['name']: c for c in by_model(f, 'Card')}
    bar = cards['Orders by status']
    assert bar['display'] == 'bar' and bar['dataset_query']['type'] == 'query'
    q = bar['dataset_query']['query']
    path = ['Demo SQLite', 'main', 'work_orders']
    assert q['source-table'] == path and q['aggregation'] == [['count']] and q['breakout'] == [['field', path + ['status'], None]] and q['limit'] == 50
    kpi = cards['Total priority']
    assert kpi['display'] == 'scalar' and kpi['dataset_query']['query']['aggregation'] == [['sum', ['field', path + ['priority'], None]]]
    assert cards['All orders']['display'] == 'table' and 'aggregation' not in cards['All orders']['dataset_query']['query']


def test_what_metabase_cannot_hold_is_reported():
    _, info = export_job(job())
    assert any('local (cache-only) datasource' in m for m in lines(info, 'skipped')) and any('"graph" has no Metabase equivalent' in m for m in lines(info, 'skipped'))
    assert any('no connection details are included' in m for m in lines(info, 'info')) and any('sum of priority per status' in m for m in lines(info))
    assert any('filter "nowhere" matches no exported table' in m for m in lines(info))


def test_dashboard_layout_and_filter_mappings_are_written():
    f = files(export_job(job())[0])
    board = by_model(f, 'Dashboard')[0]
    assert board['parameters'][0]['name'] == 'Technician' and board['parameters'][0]['type'] == 'string/='
    cards = board['dashcards']
    assert [(c['row'], c['col'], c['size_x']) for c in cards] == [(0, 0, 12), (0, 12, 12), (6, 0, 12)]
    assert cards[0]['parameter_mappings'][0]['target'] == ['dimension', ['field', ['Demo SQLite', 'main', 'work_orders', 'technician'], None]]
    ids = {c['entity_id'] for c in by_model(f, 'Card')}
    assert {c['card_id'] for c in cards} <= ids and all(len(i) == 21 for i in ids)


def test_ids_are_stable_between_exports():
    assert files(export_job(job())[0]) == files(export_job(job())[0])


def test_a_round_trip_through_the_importer_keeps_charts_grouping_and_dashboard():
    plan = plan_import(read_bundle(export_job(job())[0]), '20:main')
    by = {d['title']: d for d in plan['displays']}
    assert by['Orders by status']['chart_type'] == 'bar' and by['Orders by status']['aggregate'] == {'group_by': 'status', 'function': 'count'}
    assert by['Orders by status']['row_limit'] == 50
    assert by['Total priority']['chart_type'] == 'kpi' and by['Total priority']['aggregate'] == {'function': 'sum', 'value': 'priority'}
    assert by['All orders']['chart_type'] == 'table'
    ds = plan['datasources'][0]
    assert ds['object']['name'] == 'main.work_orders' and [c['name'] for c in ds['columns']] == ['status', 'technician', 'priority']
    board = plan['dashboards'][0]
    assert board['title'] == 'Work board' and board['columns'] == 2 and board['filters'] == [{'column': 'technician', 'label': 'Technician', 'type': 'values', 'widget': 'select'}]
    assert board['displays'] == ['Orders by status', 'Total priority', 'All orders']


def test_a_table_without_a_schema_round_trips():
    j = job()
    j['datasources'][0]['object'] = {'kind': 'table', 'name': 'work_orders'}
    f = files(export_job(j)[0])
    assert by_model(f, 'Table')[0]['schema'] is None
    plan = plan_import(read_bundle(export_job(j)[0]), '20:main')
    assert plan['datasources'][0]['object']['name'] == 'work_orders' and len(plan['displays']) == 4


OPTIONS = {'sort': 'value_desc', 'top_n': 3, 'show_values': True, 'color': '#112233', 'number_format': {'decimals': 2, 'prefix': '$'}}


def with_options(options, name='By status'):
    j = job()
    next(d for d in j['displays'] if d['name'] == name)['options'] = options
    return j


def test_display_options_are_written_as_the_questions_own_sort_limit_and_chart_settings():
    f = files(export_job(with_options(OPTIONS))[0])
    card = next(c for c in by_model(f, 'Card') if c['name'] == 'Orders by status')
    q = card['dataset_query']['query']
    assert q['order-by'] == [['desc', ['aggregation', 0]]] and q['limit'] == 3                        # the limit is the top N
    s = card['visualization_settings']
    assert s['graph.show_values'] is True and s['series_settings'] == {'count': {'color': '#112233'}}
    assert s['column_settings'] == {json.dumps(['name', 'count']): {'decimals': 2, 'prefix': '$'}}


def test_a_sort_by_label_and_a_sort_with_nothing_to_sort_are_handled():
    f = files(export_job(with_options({'sort': 'label_asc'}))[0])
    card = next(c for c in by_model(f, 'Card') if c['name'] == 'Orders by status')
    assert card['dataset_query']['query']['order-by'] == [['asc', ['field', ['Demo SQLite', 'main', 'work_orders', 'status'], None]]]
    _, info = export_job(with_options({'sort': 'value_desc'}, name='All'))
    assert any('sort needs a grouping column' in r['message'] and r['name'] == 'All' for r in info['report'])


def test_options_survive_a_round_trip_through_the_importer():
    plan = plan_import(read_bundle(export_job(with_options(OPTIONS))[0]), '20:main')
    bar = next(d for d in plan['displays'] if d['title'] == 'Orders by status')
    assert bar['options'] == {'sort': 'value_desc', 'top_n': 3, 'show_values': True, 'color': '#112233', 'number_format': {'prefix': '$', 'decimals': 2}} \
        or bar['options'] == {'sort': 'value_desc', 'top_n': 3, 'color': '#112233', 'number_format': {'decimals': 2, 'prefix': '$'}}
    assert bar['row_limit'] == 2000
    by_label = plan_import(read_bundle(export_job(with_options({'sort': 'label_desc'}))[0]), '20:main')
    assert next(d for d in by_label['displays'] if d['title'] == 'Orders by status')['options']['sort'] == 'label_desc'


RULES = [{'column': 'priority', 'operator': '>=', 'value': 3, 'color': '#ffcc00', 'row': True}, {'column': 'priority', 'operator': 'between', 'value': 1, 'value2': 2, 'color': '#00ccff'},
         {'column': 'status', 'operator': 'contains', 'value': 'open', 'color': '#112233'}, {'column': 'status', 'operator': 'is_empty', 'color': '#445566'}]


def test_table_rules_round_trip_and_a_between_rule_is_named():
    data, info = export_job(with_options({'conditional_formatting': RULES}, name='All'))
    card = next(c for c in by_model(files(data), 'Card') if c['name'] == 'All orders')
    entries = card['visualization_settings']['table.column_formatting']
    assert [e['operator'] for e in entries] == ['>=', 'contains', 'is-null'] and entries[0]['highlight_row'] is True
    assert any('between on priority' in r['message'] and r['name'] == 'All' for r in info['report'])
    plan = plan_import(read_bundle(data), '20:main')
    back = next(d for d in plan['displays'] if d['title'] == 'All orders')
    assert back['options']['conditional_formatting'] == [                                         # the between rule could not be carried, the others came back as they were
        {'column': 'priority', 'operator': '>=', 'value': 3, 'color': '#ffcc00', 'row': True},
        {'column': 'status', 'operator': 'contains', 'value': 'open', 'color': '#112233'},
        {'column': 'status', 'operator': 'is_empty', 'color': '#445566'}]


def test_a_series_split_round_trips_as_a_second_breakout_and_a_stack_type():
    j = with_options({'stack': 'grouped'}, name='All')
    d = next(x for x in j['displays'] if x['name'] == 'All')
    d.update(chart_type='bar', aggregate={'group_by': 'technician', 'series_by': 'status', 'function': 'count'})
    data, _ = export_job(j)
    card = next(c for c in by_model(files(data), 'Card') if c['name'] == 'All orders')
    assert len(card['dataset_query']['query']['breakout']) == 2 and card['visualization_settings']['stackable.stack_type'] is None
    back = next(d for d in plan_import(read_bundle(data), '20:main')['displays'] if d['title'] == 'All orders')
    assert back['aggregate'] == {'group_by': 'technician', 'series_by': 'status', 'function': 'count'} and back['options'] == {'stack': 'grouped', 'show_values': False}      # Metabase shows no value labels unless asked
