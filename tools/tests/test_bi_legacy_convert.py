##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Conversion of the earlier BI questions and dashboards into job content, from models built by the earlier module's own builders."""

from pgadmin.cdeadmin.bi_jobs.legacy_convert import plan_conversion
from pgadmin.cdeadmin.design_store.bi_ddn import (
    ddn_to_dashboard, ddn_to_question, default_dashboard_model, default_question_model, dashboard_to_ddn, question_to_ddn,
)


def sb(measure=None, columns=('status',), **extra):
    return {'from': {'relation': ['main', 'work_orders'], 'alias': 'wo'},
            'columns': [{'column': ['wo', c], 'alias': c} for c in columns],
            'measures': [measure] if measure else [], 'limit': 100, **extra}


def question(name, sbsql=None, chart='bar', raw_sql=None, settings=None):
    model = default_question_model(name, sbsql=sbsql, raw_sql=raw_sql, visualization={'type': chart, 'settings': settings or {}})
    parsed = ddn_to_question(question_to_ddn(model)[0])           # as it comes back from the design store
    return parsed.get('question', parsed)


def item(design_id, name, model):
    return {'design_id': design_id, 'name': name, 'model': model}


def card(cid, qid, chart='bar', y=0, x=0, tab='main'):
    return {'id': cid, 'tab_id': tab, 'type': 'question', 'title': cid, 'question': {'question_design_id': qid},
            'visualization': {'type': chart}, 'layout': {'x': x, 'y': y, 'w': 12, 'h': 8}}


def dashboard(name, cards, filters=None, tabs=None):
    model = default_dashboard_model(name, cards=cards, filters=filters or [], tabs=tabs)
    parsed = ddn_to_dashboard(dashboard_to_ddn(model)[0])
    return parsed.get('dashboard', parsed)


def messages(p, kind=None, level=None):
    return [r['message'] for r in p['report'] if (kind is None or r['kind'] == kind) and (level is None or r['level'] == level)]


def convert(questions, dashboards=(), existing=None):
    return plan_conversion(questions, list(dashboards), '20:main', existing)


def test_a_structured_question_becomes_a_display_over_a_cached_datasource():
    q = question('Orders by status', sb({'function': 'count', 'column': None, 'alias': 'n'}))
    p = convert([item('q1', 'Orders by status', q)])
    assert [d['name'] for d in p['datasources']] == ['work_orders']
    ds = p['datasources'][0]
    assert ds['mode'] == 'cached' and ds['connection_ref'] == '20:main' and ds['object'] == {'kind': 'table', 'name': 'main.work_orders'}
    assert [c['name'] for c in ds['columns']] == ['status']
    d = p['displays'][0]
    assert d['title'] == 'Orders by status' and d['chart_type'] == 'bar' and d['aggregate'] == {'group_by': 'status', 'function': 'count'} and d['row_limit'] == 100
    assert any('only the columns the questions use' in m for m in messages(p, 'table'))


def test_measures_over_a_column_and_whole_table_values_are_kept():
    q1 = question('Sum', sb({'function': 'sum', 'column': ['wo', 'priority'], 'alias': 's'}, columns=('status',)))
    q2 = question('Total', sb({'function': 'avg', 'column': ['wo', 'priority'], 'alias': 'a'}, columns=()), chart='kpi')
    p = convert([item('q1', 'Sum', q1), item('q2', 'Total', q2)])
    by = {d['title']: d for d in p['displays']}
    assert by['Sum']['aggregate'] == {'group_by': 'status', 'function': 'sum', 'value': 'priority'}
    assert by['Total']['aggregate'] == {'function': 'avg', 'value': 'priority'} and by['Total']['chart_type'] == 'kpi'
    assert [c['name'] for c in p['datasources'][0]['columns']] == ['status', 'priority']          # one datasource shared by both questions


def test_what_cannot_be_converted_is_reported_not_dropped():
    sql = question('Hand SQL', raw_sql='select 1')
    many = question('Many', sb({'function': 'count_distinct', 'column': ['wo', 'status'], 'alias': 'd'}, columns=('status', 'technician')))
    p = convert([item('q1', 'Hand SQL', sql), item('q2', 'Many', many)])
    assert any('saved SQL question not imported' in m for m in messages(p, 'question', 'skipped'))
    assert any('"count_distinct" is not supported' in m for m in messages(p, 'question'))
    assert [d['title'] for d in p['displays']] == ['Many'] and 'aggregate' not in p['displays'][0]
    assert any('alerts, subscriptions and embeds' in r['name'] for r in p['report'])


def test_a_dashboard_keeps_card_order_layout_and_equality_filters():
    q1 = question('A', sb({'function': 'count', 'column': None, 'alias': 'n'}, columns=('status', 'technician')))
    q2 = question('B', sb({'function': 'count', 'column': None, 'alias': 'n'}))
    board = dashboard('Ops', [card('c1', 'q1', y=0, x=0), card('c2', 'q2', y=0, x=12), card('c3', 'q1', y=8), {'id': 't', 'type': 'text', 'title': 'Note', 'text': {'markdown': 'x'}}],
                      filters=[{'id': 'f1', 'name': 'Technician', 'operator': 'eq', 'targets': [{'card_id': 'c1', 'field': 'technician'}]},
                               {'id': 'f2', 'name': 'Range', 'operator': 'between', 'targets': [{'card_id': 'c1', 'field': 'status'}]}])
    p = convert([item('q1', 'A', q1), item('q2', 'B', q2)], [item('d1', 'Ops', board)])
    b = p['dashboards'][0]
    assert b['title'] == 'Ops' and b['displays'] == ['A', 'B']
    assert b['filters'] == [{'column': 'technician', 'label': 'Technician', 'type': 'values', 'widget': 'select'}]
    assert [(c['kind'], c.get('display'), c['x'], c['y']) for c in b['cards']] == [('display', 'A', 0, 0), ('display', 'B', 12, 0), ('display', 'A', 0, 8), ('text', None, 0, 24)]
    assert b['cards'][3]['text'] == 'x'                                                  # the text card is kept, no longer dropped
    dm = messages(p, 'dashboard')
    assert any('filter "Range" was not converted' in m for m in dm) and not any('text or metric panel' in m for m in dm)


def test_a_card_that_draws_a_question_differently_gets_its_own_display():
    q = question('A', sb({'function': 'count', 'column': None, 'alias': 'n'}), chart='bar')
    board = dashboard('Ops', [card('c1', 'q1', chart='pie')])
    p = convert([item('q1', 'A', q)], [item('d1', 'Ops', board)])
    assert {d['chart_type'] for d in p['displays']} == {'bar', 'pie'}
    assert p['dashboards'][0]['displays'] == ['A - Ops']
    assert next(d for d in p['displays'] if d['name'] == 'A - Ops')['aggregate'] == {'group_by': 'status', 'function': 'count'}


def test_a_dashboard_whose_questions_cannot_convert_is_reported_and_names_stay_distinct():
    sql = question('Hand SQL', raw_sql='select 1')
    board = dashboard('Ops', [card('c1', 'q1')])
    p = convert([item('q1', 'Hand SQL', sql)], [item('d1', 'Ops', board)])
    assert p['dashboards'] == [] and any('no question of this dashboard could be converted' in m for m in messages(p, 'dashboard', 'skipped'))
    q = question('A', sb({'function': 'count', 'column': None, 'alias': 'n'}))
    p = convert([item('q1', 'A', q)], existing={'datasources': ['work_orders'], 'displays': ['A']})
    assert p['datasources'][0]['name'] == 'work_orders_2' and p['displays'][0]['name'] == 'A_2'


def test_designs_are_read_from_a_real_design_store_and_converted(tmp_path_factory):
    """The earlier module's designs, saved in a real design store, are read back, converted and stay untouched."""
    from pgadmin.cdeadmin.bi_jobs.legacy_read import read_legacy_designs
    from pgadmin.cdeadmin.design_store import DesignStore
    from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
    import pytest
    store = DesignStore(db_path=tmp_path_factory.mktemp('legacy_designs') / 'designs.fdb')      # session-lived: Firebird fixes its lock dir per process
    q = default_question_model('Orders by status', sbsql=sb({'function': 'count', 'column': None, 'alias': 'n'}), visualization={'type': 'bar'})
    qd = store.create_design(project_id='analytics', key='orders-by-status', kind='question', title='Orders by status',
                             ddn_text=question_to_ddn(q)[0], actor_id=1)
    board = default_dashboard_model('Ops', cards=[card('c1', qd['id'])])
    store.create_design(project_id='analytics', key='ops', kind='dashboard', title='Ops', ddn_text=dashboard_to_ddn(board)[0], actor_id=1)
    store.create_design(project_id='other', key='x', kind='question', title='Elsewhere', ddn_text=question_to_ddn(q)[0], actor_id=1)
    designs = read_legacy_designs(store, 'analytics')
    assert sorted((d['kind'], d['name']) for d in designs) == [('dashboard', 'Ops'), ('question', 'Orders by status')]
    plan = plan_conversion([d for d in designs if d['kind'] == 'question'], [d for d in designs if d['kind'] == 'dashboard'], '20:main')
    assert plan['displays'][0]['aggregate'] == {'group_by': 'status', 'function': 'count'}
    assert plan['dashboards'][0]['displays'] == ['Orders by status']
    assert len(store.list_designs(project_id='analytics')) == 2                         # the originals are untouched
    with pytest.raises(BIJobError, match='choose the project'):
        read_legacy_designs(store, '')


def test_tabs_text_metric_panels_and_links_are_kept_and_html_stays_plain_text():
    q1 = question('A', sb({'function': 'count', 'column': None, 'alias': 'n'}, columns=('status', 'technician')))
    board = dashboard('Ops', [card('c1', 'q1', y=0, x=0), {'id': 't', 'type': 'text', 'tab_id': 'notes', 'text': {'markdown': '# Hi <b>there</b>'}},
                              {'id': 'm', 'type': 'metric_panel', 'tab_id': 'notes', 'metric_panel': {'snapshot_mode': 'static', 'rows': [['CPU', '42%'], ['Disk', '7%']]}}],
                      tabs=[{'id': 'main', 'name': 'Main'}, {'id': 'notes', 'name': 'Notes'}])
    board['links'] = [{'label': 'Docs', 'url': 'https://example.com'}, {'label': 'Bad', 'url': 'javascript:alert(1)'}]
    p = convert([item('q1', 'A', q1)], [item('d1', 'Ops', board)])
    b = p['dashboards'][0]
    assert [t['title'] for t in b['tabs']] == ['Main', 'Notes'] and b['links'] == [{'label': 'Docs', 'href': 'https://example.com'}]
    notes = [c for c in b['cards'] if c['tab'] == 'notes']
    texts = [c for c in notes if c['kind'] == 'text']
    metrics = [c for c in notes if c['kind'] == 'metric']
    assert len(texts) == 1 and texts[0]['text'] == '# Hi &lt;b>there&lt;/b>'
    assert sorted((c['title'], c['value'], c['static']) for c in metrics) == [('CPU', '42%', True), ('Disk', '7%', True)]
    dm = messages(p, 'dashboard')
    assert any('raw HTML' in m for m in dm) and any('not an http or https' in m for m in dm)
