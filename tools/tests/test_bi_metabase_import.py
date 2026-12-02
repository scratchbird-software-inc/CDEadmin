##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Metabase import: file shapes follow Metabase's serialization export and its API (staged and legacy query forms)."""

import io
import json
import zipfile

import pytest
import yaml

from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.bi_jobs.metabase_import import plan_import, read_bundle

T = ['Sample Database', 'PUBLIC', 'ORDERS']


def fld(name, base='type/Float'):
    return ['field', {'base-type': base}, T + [name]]


def card(name, display, stage, entity, **extra):
    return dict({'name': name, 'entity_id': entity, 'display': display, 'parameters': [], 'visualization_settings': {},
                 'dataset_query': {'database': 'Sample Database', 'lib/type': 'mbql/query',
                                   'stages': [dict({'lib/type': 'mbql.stage/mbql', 'source-table': T}, **stage)]}}, **extra)


def zipped(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        for path, doc in files.items():
            z.writestr(path, yaml.safe_dump(doc))
    return buf.getvalue()


def serialization(extra=None):
    q = 'collections/main/queries/'
    files = {
        'databases/sample_database/schemas/public/tables/orders/orders.yaml': {'name': 'ORDERS'},
        **{f'databases/sample_database/schemas/public/tables/orders/fields/{n.lower()}.yaml':
           {'name': n, 'table_id': T, 'database_type': t, 'database_position': i}
           for i, (n, t) in enumerate([('ID', 'BIGINT'), ('STATUS', 'VARCHAR'), ('TOTAL', 'DOUBLE PRECISION'), ('ORDER DATE', 'DATE')])},
        q + 'revenue.yaml': card('Total Revenue', 'scalar', {'aggregation': [['sum', {}, fld('TOTAL')]]}, 'CARD-REVENUE'),
        q + 'by_status.yaml': card('Orders by status', 'bar', {'aggregation': [['count', {}]], 'breakout': [fld('STATUS', 'type/Text')],
                                                               'filters': [['=', {}, fld('STATUS', 'type/Text'), 'x']], 'limit': 20},
                                   'CARD-STATUS', visualization_settings={'graph.dimensions': ['STATUS']}),
        q + 'legacy.yaml': {'name': 'Average by month', 'entity_id': 'CARD-LEGACY', 'display': 'line', 'parameters': [], 'visualization_settings': {},
                            'dataset_query': {'type': 'query', 'database': 'Sample Database', 'query': {
                                'source-table': T, 'aggregation': [['avg', ['field', T + ['TOTAL'], None]]],
                                'breakout': [['field', T + ['STATUS'], {'temporal-unit': 'month'}]]}}},
        q + 'native.yaml': {'name': 'Hand SQL', 'entity_id': 'CARD-NATIVE', 'display': 'table',
                            'dataset_query': {'database': 'Sample Database', 'stages': [{'native': 'select 1', 'lib/type': 'mbql.stage/native'}]}},
        q + 'nested.yaml': card('On a question', 'table', {'source-table': None, 'source-card': 'CARD-REVENUE'}, 'CARD-NESTED'),
        q + 'map.yaml': card('A map', 'map', {}, 'CARD-MAP'),
        q + 'model.yaml': card('A model', 'table', {}, 'CARD-MODEL', type='model'),
        'collections/main/dashboards/board.yaml': {
            'name': 'Sales board', 'entity_id': 'DASH-1', 'serdes/meta': [{'model': 'Dashboard'}],
            'parameters': [{'id': 'p1', 'name': 'Status', 'type': 'string/=', 'slug': 'status'},
                           {'id': 'p2', 'name': 'When', 'type': 'date/range', 'slug': 'when'}],
            'tabs': [{'entity_id': 'T1', 'name': 'One', 'position': 0}, {'entity_id': 'T2', 'name': 'Two', 'position': 1}],
            'dashcards': [
                {'card_id': 'CARD-STATUS', 'row': 0, 'col': 0, 'dashboard_tab_id': ['DASH-1', 'T1'],
                 'parameter_mappings': [{'parameter_id': 'p1', 'card_id': 'CARD-STATUS', 'target': ['dimension', ['field', T + ['STATUS'], None]]}]},
                {'card_id': 'CARD-REVENUE', 'row': 0, 'col': 12, 'dashboard_tab_id': ['DASH-1', 'T1'], 'parameter_mappings': []},
                {'card_id': 'CARD-MAP', 'row': 6, 'col': 0, 'dashboard_tab_id': ['DASH-1', 'T2'], 'parameter_mappings': []},
                {'card_id': None, 'row': 9, 'col': 0, 'dashboard_tab_id': ['DASH-1', 'T2'], 'visualization_settings': {'virtual_card': {'display': 'text'}}}]},
    }
    files.update(extra or {})
    return zipped(files)


def plan(data=None, existing=None):
    return plan_import(read_bundle(data or serialization()), '20:main', existing)


def msgs(p, kind=None, level=None):
    return [r['message'] for r in p['report'] if (kind is None or r['kind'] == kind) and (level is None or r['level'] == level)]


def test_tables_become_cached_datasources_with_their_real_columns():
    p = plan()
    assert [d['name'] for d in p['datasources']] == ['ORDERS']
    ds = p['datasources'][0]
    assert ds['mode'] == 'cached' and ds['object'] == {'kind': 'table', 'name': 'PUBLIC.ORDERS'} and ds['connection_ref'] == '20:main'
    assert [c['name'] for c in ds['columns']] == ['ID', 'STATUS', 'TOTAL']                     # 'ORDER DATE' cannot be held and is reported
    assert any('ORDER DATE' in m for m in msgs(p, 'table'))
    assert any('connection details are not imported' in m for m in msgs(p, 'database'))


def test_questions_map_chart_type_grouping_and_aggregation():
    p = plan()
    by = {d['title']: d for d in p['displays']}
    assert by['Total Revenue']['chart_type'] == 'kpi' and by['Total Revenue']['aggregate'] == {'function': 'sum', 'value': 'TOTAL'}
    bar = by['Orders by status']
    assert bar['chart_type'] == 'bar' and bar['aggregate'] == {'group_by': 'STATUS', 'function': 'count'} and bar['row_limit'] == 20
    legacy = by['Average by month']                                                           # the older query form reads the same
    assert legacy['chart_type'] == 'line' and legacy['aggregate'] == {'group_by': 'STATUS', 'function': 'avg', 'value': 'TOTAL'}
    qm = msgs(p, 'question')
    assert any('question filters were not imported' in m for m in qm) and any('bucketing on STATUS' in m for m in qm)
    assert any('chart option(s) were not imported' in m for m in qm)


def test_what_cannot_become_a_display_is_reported_not_dropped():
    p = plan()
    assert {d['title'] for d in p['displays']} == {'Total Revenue', 'Orders by status', 'Average by month'}
    skipped = msgs(p, 'question', 'skipped')
    assert any('native SQL question not imported' in m for m in skipped)
    assert any('built on another question' in m for m in skipped)
    assert any('"map" is not supported' in m for m in skipped) and any('models are not imported' in m for m in skipped)


def test_dashboard_keeps_order_layout_and_equality_filters():
    p = plan()
    board = p['dashboards'][0]
    assert board['name'] == 'Sales board' and board['displays'] == ['Orders by status', 'Total Revenue']
    assert board['columns'] == 2 and board['filters'] == [{'column': 'STATUS', 'label': 'Status'}]
    dm = msgs(p, 'dashboard')
    assert any('text, heading or link card' in m for m in dm) and any('1 question(s) were not imported' in m for m in dm)
    assert any('tabs are flattened' in m for m in dm) and any('filter "When" (date/range)' in m for m in dm)


def test_names_stay_distinct_from_what_the_job_already_holds():
    p = plan(existing={'datasources': ['ORDERS'], 'displays': ['Total Revenue'], 'dashboards': ['Sales board']})
    assert p['datasources'][0]['name'] == 'ORDERS_2' and 'Total Revenue_2' in [d['name'] for d in p['displays']]
    assert p['dashboards'][0]['name'] == 'Sales board_2'


API_META = {'id': 1, 'name': 'Sample Database', 'tables': [
    {'id': 5, 'name': 'ORDERS', 'schema': 'PUBLIC', 'fields': [
        {'id': 50, 'name': 'STATUS', 'database_type': 'VARCHAR', 'position': 1}, {'id': 51, 'name': 'TOTAL', 'database_type': 'DOUBLE', 'position': 2}]}]}


def api_card(i, name, display, query):
    return {'id': i, 'name': name, 'display': display, 'visualization_settings': {}, 'dataset_query': {'type': 'query', 'database': 1, 'query': query}}


def api_bundle(with_meta=True):
    cards = [api_card(10, 'Revenue by status', 'bar', {'source-table': 5, 'aggregation': [['sum', ['field', 51, None]]],
                                                        'breakout': [['field', 50, None]]})]
    dash = {'id': 7, 'name': 'API board', 'parameters': [{'id': 'a', 'name': 'Status', 'type': 'string/='}],
            'dashcards': [{'card_id': 10, 'card': cards[0], 'row': 0, 'col': 0,
                           'parameter_mappings': [{'parameter_id': 'a', 'card_id': 10, 'target': ['dimension', ['field', 50, None]]}]}]}
    return json.dumps({'metadata': API_META if with_meta else None, 'dashboards': [dash]}).encode()


def test_api_json_resolves_numbered_tables_and_fields_through_the_metadata():
    p = plan(api_bundle())
    assert p['datasources'][0]['object'] == {'kind': 'table', 'name': 'PUBLIC.ORDERS'}
    assert [c['name'] for c in p['datasources'][0]['columns']] == ['STATUS', 'TOTAL']
    assert p['displays'][0]['aggregate'] == {'group_by': 'STATUS', 'function': 'sum', 'value': 'TOTAL'}
    assert p['dashboards'][0]['filters'] == [{'column': 'STATUS', 'label': 'Status'}]


def test_api_json_without_metadata_says_what_is_missing():
    p = plan(api_bundle(with_meta=False))
    assert p['displays'] == [] and any('add the database metadata JSON' in m for m in msgs(p, 'question', 'skipped'))


def test_api_json_may_be_a_single_card_or_a_list():
    one = json.dumps(api_card(1, 'One', 'table', {'source-table': 5})).encode()
    meta = json.dumps(API_META).encode()
    p = plan_import(read_bundle(json.dumps([json.loads(meta), json.loads(one)]).encode()), '20:main')
    assert [d['title'] for d in p['displays']] == ['One'] and p['displays'][0]['chart_type'] == 'table'


@pytest.mark.parametrize('data,message', [
    (b'{"hello": 1}', 'no Metabase questions'), (b'{broken', 'not valid JSON'), (b'plain text', 'not a ZIP'),
    (zipped({'../evil.yaml': {'a': 1}}), 'unsafe path'),
])
def test_unusable_files_are_refused(data, message):
    with pytest.raises(BIJobError, match=message):
        read_bundle(data)


def test_object_building_yaml_tags_are_refused():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('collections/a.yaml', '!!python/object/apply:os.system ["echo x"]')
    with pytest.raises(BIJobError, match='not valid YAML'):
        read_bundle(buf.getvalue())


def test_a_bare_equals_operator_as_metabase_writes_it_is_read_as_text():
    raw = ('name: Filtered\nentity_id: C\ndisplay: table\ndataset_query:\n  database: D\n  stages:\n  - source-table: [D, PUBLIC, T]\n'
           '    filters:\n    - - =\n      - {}\n      - 1\n')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('collections/c.yaml', raw)
    card = read_bundle(buf.getvalue())['cards'][0]
    assert card['dataset_query']['stages'][0]['filters'] == [['=', {}, 1]]


def test_chart_settings_and_sorting_of_a_metabase_question_become_display_options():
    """Settings as Metabase's own serialization baseline writes them (series colour, a currency column format, value labels), plus an order-by and a limit."""
    settings = {'graph.show_values': True, 'graph.x_axis.title_text': 'Status', 'series_settings': {'sum': {'color': '#509EE3', 'display': 'line'}},
                'column_settings': {'["name","sum"]': {'currency': 'USD', 'currency_style': 'symbol', 'decimals': 2, 'number_style': 'currency'}}}
    stage = {'aggregation': [['sum', {}, fld('TOTAL')]], 'breakout': [fld('STATUS', 'type/Text')],
             'order-by': [['desc', {}, ['aggregation', {}, 'u1']]], 'limit': 5}
    files = {'databases/d/schemas/p/tables/orders/fields/total.yaml': {'name': 'TOTAL', 'table_id': T, 'database_type': 'DOUBLE', 'database_position': 0},
             'databases/d/schemas/p/tables/orders/fields/status.yaml': {'name': 'STATUS', 'table_id': T, 'database_type': 'VARCHAR', 'database_position': 1},
             'collections/q.yaml': card('Top statuses', 'bar', stage, 'C-TOP', visualization_settings=settings)}
    p = plan_import(read_bundle(zipped(files)), '20:main')
    d = p['displays'][0]
    assert d['options'] == {'sort': 'value_desc', 'top_n': 5, 'color': '#509ee3', 'number_format': {'prefix': '$', 'decimals': 2}}      # showing values is the default
    assert d['row_limit'] == 2000
    note = next(r['message'] for r in p['report'] if r['name'] == 'Top statuses' and 'chart option' in r['message'])
    assert note.startswith('1 chart option(s)')                                                                  # only the axis title was left out


def test_a_sort_by_the_grouping_column_and_one_that_cannot_be_carried_are_told_apart():
    def run(order_by):
        stage = {'aggregation': [['count', {}]], 'breakout': [fld('STATUS', 'type/Text')], 'order-by': order_by}
        files = {'databases/d/schemas/p/tables/orders/fields/status.yaml': {'name': 'STATUS', 'table_id': T, 'database_type': 'VARCHAR', 'database_position': 0},
                 'databases/d/schemas/p/tables/orders/fields/total.yaml': {'name': 'TOTAL', 'table_id': T, 'database_type': 'DOUBLE', 'database_position': 1},
                 'collections/q.yaml': card('Q', 'bar', stage, 'C-Q')}
        return plan_import(read_bundle(zipped(files)), '20:main')
    label = run([['asc', {}, fld('STATUS', 'type/Text')]])
    assert label['displays'][0]['options']['sort'] == 'label_asc'
    other = run([['asc', {}, fld('TOTAL')]])
    assert 'sort' not in other['displays'][0]['options'] and any('sorting by TOTAL was not imported' in r['message'] for r in other['report'])
    two = run([['desc', {}, ['aggregation', {}, 'u']], ['asc', {}, fld('STATUS', 'type/Text')]])
    assert two['displays'][0]['options']['sort'] == 'value_desc' and any('additional sorting' in r['message'] for r in two['report'])
    legacy = run([['desc', ['aggregation', 0]]])                                                                # the older query form
    assert legacy['displays'][0]['options']['sort'] == 'value_desc'
