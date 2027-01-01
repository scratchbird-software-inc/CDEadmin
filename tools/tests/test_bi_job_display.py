"""Displays of a job: validation and the SBN document drawn by the shared viewer."""
import datetime
import decimal

import pytest

from pgadmin.cdeadmin.bi_jobs.display import CHART_TYPES, column_types, display_ddn, normalize_display, viewer_ddn, aggregate_rows, category_of, detail_rows
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError
from pgadmin.cdeadmin.design_store.ddn_elements import inspect_ddn_text

SOURCES = ['orders', 'customers']


def test_a_display_binds_one_datasource_to_a_chart_type():
    d = normalize_display({'name': 'Orders by status', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'status', 'y': 'n'}}, SOURCES)
    assert d['chart_type'] == 'bar' and d['kind'] == 'chart' and d['mapping'] == {'x': 'status', 'y': 'n'} and d['title'] == 'Orders by status'
    assert normalize_display({'name': 't', 'chart_type': 'table', 'datasources': ['orders']}, SOURCES)['kind'] == 'table'
    assert 'bar' in CHART_TYPES and 'pie' in CHART_TYPES and 'kpi' in CHART_TYPES


@pytest.mark.parametrize('bad,match', [
    ({'name': '', 'chart_type': 'bar', 'datasources': ['orders']}, 'needs a name'),
    ({'name': 'x', 'chart_type': 'sunburst3d', 'datasources': ['orders']}, 'chart type'),
    ({'name': 'x', 'chart_type': 'bar', 'datasources': []}, 'one datasource'),
    ({'name': 'x', 'chart_type': 'bar', 'datasources': ['orders', 'customers']}, 'one datasource'),
    ({'name': 'x', 'chart_type': 'bar', 'datasources': ['nope']}, 'unknown datasource'),
    ({'name': 'x', 'chart_type': 'bar', 'datasources': ['orders'], 'password': 'p'}, 'never holds credentials')])
def test_a_bad_display_is_refused(bad, match):
    with pytest.raises(BIJobError, match=match):
        normalize_display(bad, SOURCES)


def test_column_types_are_read_from_the_values():
    assert column_types(['a', 'b', 'c'], [['x', 1, '2.5'], ['y', 2, None]]) == ['text', 'number', 'number']
    assert column_types(['a'], [[True]]) == ['text']                    # a boolean is not a measure
    assert column_types(['a'], []) == ['text']


def rows():
    return [['open', 2, decimal.Decimal('12.50'), datetime.date(2026, 11, 1)], ['closed', 1, None, datetime.date(2026, 11, 2)]]


def test_the_document_has_the_data_and_a_view_in_the_charts_profile():
    d = normalize_display({'name': 'Orders by status', 'chart_type': 'bar', 'datasources': ['orders']}, SOURCES)
    text = display_ddn(d, ['status', 'n', 'amount', 'day'], rows())
    assert text.startswith('version sbnd_v1.00') and 'view "display_view" as "chart.basic@1"' in text
    assert 'mark "bar"' in text and 'x "status"' in text and 'y "n"' in text
    assert 'item 12.5' in text and 'item "2026-11-01"' in text
    info = inspect_ddn_text(text)                                       # the repo's own SBN reader accepts it
    assert [v['id'] for v in info['views']] == ['display_view']


def test_mapping_picks_the_columns_and_refuses_an_unknown_one():
    d = normalize_display({'name': 'm', 'chart_type': 'line', 'datasources': ['orders'], 'mapping': {'x': 'day', 'y': 'amount'}}, SOURCES)
    assert 'x "day"' in display_ddn(d, ['status', 'n', 'amount', 'day'], rows())
    bad = dict(d, mapping={'x': 'missing'})
    with pytest.raises(BIJobError, match='not in the datasource'):
        display_ddn(bad, ['status', 'n'], rows())


def test_a_table_and_a_kpi_use_their_own_profiles_and_internal_columns_stay_out():
    t = normalize_display({'name': 't', 'chart_type': 'table', 'datasources': ['orders']}, SOURCES)
    text = display_ddn(t, ['status', 'n', '_locally_edited'], [['open', 1, False]])
    assert 'as "table.records@1"' in text and '_locally_edited' not in text
    k = normalize_display({'name': 'k', 'chart_type': 'kpi', 'datasources': ['orders']}, SOURCES)
    assert 'as "chart.gauge@1"' in display_ddn(k, ['total'], [[184220]])


def test_an_empty_result_still_makes_a_valid_document():
    d = normalize_display({'name': 'e', 'chart_type': 'bar', 'datasources': ['orders']}, SOURCES)
    assert inspect_ddn_text(display_ddn(d, ['status', 'n'], []))['views']


def test_the_viewer_document_is_drawn_as_a_chart_card_by_the_scene_engine():
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    d = normalize_display({'name': 'Priority', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'status', 'y': 'n'}}, SOURCES)
    text = viewer_ddn(d, ['status', 'n', '_locally_edited'], [['open', 3, False], ['closed', 1, False], ['scheduled', 2, True]])
    scene = compile_studio_scene(text, view_id='question_chart')
    assert scene['summary']['widget_count'] == 1
    from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_question
    q = ddn_to_question(text)['question']
    assert q['visualization'] == {'type': 'bar', 'settings': {'x': 'status', 'y': 'n'}}
    assert q['preview_rows'] == [['open', 3], ['closed', 1], ['scheduled', 2]]       # internal columns stay out; text first, numbers after


def test_a_datasource_with_nothing_numeric_is_counted():
    d = normalize_display({'name': 'Who', 'chart_type': 'bar', 'datasources': ['orders']}, SOURCES)
    from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_question
    q = ddn_to_question(viewer_ddn(d, ['name', 'city'], [['Acme', 'Paris'], ['Bolt', 'Lyon']]))['question']
    assert q['preview_rows'] == [['Acme', 'Paris', 1], ['Bolt', 'Lyon', 1]]
    assert q['query']['sbsql']['measures'][0]['function'] == 'count'


def test_the_mapping_decides_which_column_is_the_category_and_which_the_value():
    from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_question
    d = normalize_display({'name': 'm', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'summary', 'y': 'priority'}}, SOURCES)
    cols = ['work_order_id', 'technician', 'summary', 'priority']
    q = ddn_to_question(viewer_ddn(d, cols, [[1001, 'Ada', 'inspect', 3], [1002, 'Grace', 'seal', 2]]))['question']
    assert q['preview_rows'] == [['inspect', 'Ada', 1001, 3], ['seal', 'Grace', 1002, 2]]      # X first, Y last
    numeric_x = normalize_display({'name': 'n', 'chart_type': 'line', 'datasources': ['orders'], 'mapping': {'x': 'work_order_id', 'y': 'priority'}}, SOURCES)
    q2 = ddn_to_question(viewer_ddn(numeric_x, cols, [[1001, 'Ada', 'inspect', 3]]))['question']
    assert q2['preview_rows'][0][0] == '1001' and q2['preview_rows'][0][-1] == 3


def test_rows_are_grouped_and_reduced_by_a_typed_aggregate():
    cols = ['status', 'qty']
    rows = [['open', 3], ['closed', 1], ['open', '4'], ['closed', None], [None, 5]]
    d = normalize_display({'name': 'a', 'chart_type': 'bar', 'datasources': ['orders'],
                           'aggregate': {'group_by': 'status', 'function': 'sum', 'value': 'qty'}}, SOURCES)
    assert aggregate_rows(d['aggregate'], cols, rows) == (['status', 'sum_qty'], [['closed', 1], ['open', 7], [None, 5]])
    assert aggregate_rows({'group_by': 'status', 'function': 'count'}, cols, rows)[1] == [['closed', 2], ['open', 2], [None, 1]]
    assert aggregate_rows({'group_by': 'status', 'function': 'avg', 'value': 'qty'}, cols, rows)[1][1] == ['open', 3.5]
    assert aggregate_rows({}, cols, rows) == (cols, [list(r) for r in rows])


def test_aggregate_is_validated():
    for bad, msg in (({'group_by': 'a', 'function': 'median'}, 'function'), ({'function': 'sum'}, 'value column'),
                     ({'group_by': 'a', 'function': 'sum'}, 'value column')):
        with pytest.raises(BIJobError, match=msg):
            normalize_display({'name': 'a', 'datasources': ['orders'], 'aggregate': bad}, SOURCES)
    with pytest.raises(BIJobError, match='not in the datasource'):
        aggregate_rows({'group_by': 'nope', 'function': 'count'}, ['a'], [[1]])


def test_dashboards_compose_displays_and_filters_pick_rows():
    from pgadmin.cdeadmin.bi_jobs.display import apply_filters, normalize_dashboard
    d = normalize_dashboard({'name': 'Ops', 'displays': ['a', 'b'], 'columns': 3, 'filters': [{'column': 'status'}]}, ['a', 'b', 'c'])
    assert d['columns'] == 3 and d['filters'] == [{'column': 'status', 'label': 'status', 'type': 'values', 'widget': 'select'}] and d['title'] == 'Ops'
    for bad, msg in (({'name': 'x', 'displays': []}, 'different displays'), ({'name': 'x', 'displays': ['z']}, 'unknown display'),
                     ({'name': 'x', 'displays': ['a'], 'columns': 9}, '1 to 4'),
                     ({'name': 'x', 'displays': ['a'], 'filters': [{'column': 'c'}, {'column': 'c'}]}, 'own column')):
        with pytest.raises(BIJobError, match=msg):
            normalize_dashboard(bad, ['a', 'b'])
    rows = [['open', 1], ['closed', 2], ['open', 3]]
    cols = ['status', 'n']
    assert apply_filters({'status': 'open'}, cols, rows) == [['open', 1], ['open', 3]]
    assert apply_filters({'status': ['closed', 'open'], 'n': 2}, cols, rows) == [['closed', 2]]
    assert apply_filters({'missing': 'x', 'status': ''}, cols, rows) == rows        # unknown column and empty choice are ignored


def test_distinct_values_feed_the_filter_choices():
    from pgadmin.cdeadmin.bi_jobs.display import distinct_values
    rows = [['open', 1], ['closed', 2], ['open', 3], [None, 4], ['', 5]]
    assert distinct_values(['status', 'missing'], ['status', 'n'], rows) == {'status': ['closed', 'open']}
    assert distinct_values(['n'], ['status', 'n'], rows, limit=2) == {'n': ['1', '2']}


def test_without_a_group_column_the_whole_datasource_is_reduced_to_one_value():
    rows = [['open', 3], ['closed', 1], ['open', '4'], ['closed', None]]
    assert aggregate_rows({'function': 'sum', 'value': 'qty'}, ['status', 'qty'], rows) == (['sum_qty'], [[8]])
    assert aggregate_rows({'function': 'count'}, ['status', 'qty'], rows) == (['count'], [[4]])
    assert aggregate_rows({'function': 'avg', 'value': 'qty'}, ['status', 'qty'], []) == (['avg_qty'], [[None]])
    d = normalize_display({'name': 'k', 'chart_type': 'kpi', 'datasources': ['orders'], 'aggregate': {'function': 'count'}}, SOURCES)
    assert d['aggregate'] == {'function': 'count'}
    cols, out = aggregate_rows(d['aggregate'], ['status', 'qty'], rows)
    assert viewer_ddn(d, cols, out)


def test_a_display_chooses_what_a_click_on_its_marks_does():
    base = {'name': 'a', 'chart_type': 'bar', 'datasources': ['orders']}
    assert 'click' not in normalize_display(base, SOURCES)                                  # cross-filtering is the default and not stored
    assert normalize_display(dict(base, click='highlight'), SOURCES)['click'] == 'highlight'
    assert normalize_display(dict(base, click='none'), SOURCES)['click'] == 'none'
    with pytest.raises(BIJobError, match='click behaviour'):
        normalize_display(dict(base, click='drill'), SOURCES)


def test_the_category_of_a_display_is_the_column_its_marks_stand_for():
    cols = ['work_order_id', 'technician', 'summary', 'priority']
    rows = [[1001, 'Ada', 'inspect', 3], [1002, 'Grace', 'seal', 2]]
    plain = normalize_display({'name': 't', 'chart_type': 'table', 'datasources': ['orders']}, SOURCES)
    assert category_of(plain, cols, rows) == 'technician'                                    # the first text column leads the card
    mapped = normalize_display({'name': 'm', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'summary', 'y': 'priority'}}, SOURCES)
    assert category_of(mapped, cols, rows) == 'summary'
    grouped = normalize_display({'name': 'g', 'chart_type': 'bar', 'datasources': ['orders'], 'aggregate': {'group_by': 'technician', 'function': 'count'}}, SOURCES)
    assert category_of(grouped, ['technician', 'count'], [['Ada', 1], ['Grace', 1]]) == 'technician'
    assert category_of(plain, ['_locally_edited'], []) is None and category_of(plain, [], []) is None


def test_drill_through_returns_the_ungrouped_rows_under_every_active_filter():
    cols = ['technician', 'status', 'priority', '_locally_edited']
    rows = [['Ada', 'open', 3, False], ['Ada', 'closed', 1, False], ['Grace', 'open', 2, True], ['Ada', 'open', 5, False]]
    out = detail_rows({'technician': ['Ada'], 'status': ['open']}, cols, rows)
    assert out['columns'] == ['technician', 'status', 'priority'] and out['rows'] == [['Ada', 'open', 3], ['Ada', 'open', 5]]
    assert out['row_count'] == 2 and not out['truncated'] and out['applied'] == {'technician': ['Ada'], 'status': ['open']} and out['ignored'] == []
    assert detail_rows({}, cols, rows)['row_count'] == 4                                              # no filter: all rows
    assert detail_rows({'technician': ['Ada'], 'region': ['EU'], 'status': ['']}, cols, rows)['ignored'] == ['region']
    assert detail_rows({'technician': ['Ada']}, cols, rows, limit=1) == dict(detail_rows({'technician': ['Ada']}, cols, rows, limit=1),
                                                                             rows=[['Ada', 'open', 3]], row_count=3, truncated=True)
    assert detail_rows({}, cols, rows, limit=0)['rows'] != [] and len(detail_rows({}, cols, rows * 600, limit=5000)['rows']) == 1000


# ---- presentation options -------------------------------------------------------------------------------------------------
def opts(**o):
    return normalize_display({'name': 'o', 'chart_type': 'bar', 'datasources': ['orders'], 'options': o}, SOURCES).get('options')


def test_options_are_typed_and_only_what_differs_from_the_defaults_is_kept():
    assert opts() is None and opts(sort='none', top_n='', show_values=True, color='', number_format={}) is None
    assert opts(sort='value_desc', top_n=5, show_values=False, color='#ABC') == {'sort': 'value_desc', 'top_n': 5, 'show_values': False, 'color': '#aabbcc'}
    assert opts(color='#2563EB') == {'color': '#2563eb'}
    assert opts(number_format={'decimals': 2, 'prefix': '$', 'suffix': ' k', 'compact': True, 'percent': False}) == {
        'number_format': {'decimals': 2, 'prefix': '$', 'suffix': ' k', 'compact': True}}
    assert opts(number_format={'decimals': 0}) == {'number_format': {'decimals': 0}}                    # zero decimals is a choice, not "unset"
    for bad, message in ((dict(sort='random'), 'sort must be'), (dict(top_n=0), 'top_n must be'), (dict(top_n=501), 'top_n must be'), (dict(top_n=2.5), 'top_n must be'),
                         (dict(top_n=True), 'top_n must be'), (dict(show_values='yes'), 'true or false'), (dict(color='blue'), 'hex colour'),
                         (dict(color='#12345'), 'hex colour'), (dict(font='big'), 'unknown display option'), (dict(number_format={'decimals': 9}), 'decimals'),
                         (dict(number_format={'prefix': 'x' * 9}), 'prefix is at most 8'), (dict(number_format={'prefix': 'a\nb'}), 'prefix'),
                         (dict(number_format={'locale': 'fr'}), 'takes decimals'), (dict(number_format={'compact': 'yes'}), 'true or false'), (dict(token='x'), 'credential')):
        with pytest.raises(BIJobError, match=message):
            opts(**bad)
    with pytest.raises(BIJobError, match='must be an object'):
        normalize_display({'name': 'o', 'chart_type': 'bar', 'datasources': ['orders'], 'options': 'big'}, SOURCES)


def card_rows(display, columns, rows):
    from pgadmin.cdeadmin.design_store.bi_ddn import ddn_to_question
    q = ddn_to_question(viewer_ddn(display, columns, rows))['question']
    return q['preview_rows'], q['visualization']['settings']


def test_categories_are_sorted_and_cut_before_the_card_takes_its_first_rows():
    cols = ['status', 'n']
    rows = [[f's{i:02d}', (i * 7) % 31] for i in range(40)]                                              # more rows than the card draws
    base = {'name': 'b', 'chart_type': 'bar', 'datasources': ['orders']}
    plain, _ = card_rows(normalize_display(base, SOURCES), cols, rows)
    assert [r[0] for r in plain][:3] == ['s00', 's01', 's02'] and len(plain) == 24
    top, _ = card_rows(normalize_display(dict(base, options={'sort': 'value_desc', 'top_n': 5}), SOURCES), cols, rows)
    expected = sorted(rows, key=lambda r: -r[1])[:5]
    assert [r[1] for r in top] == [r[1] for r in expected] and len(top) == 5                              # the true top five of all 40, not of the first 24
    low, _ = card_rows(normalize_display(dict(base, options={'sort': 'value_asc', 'top_n': 3}), SOURCES), cols, rows)
    assert [r[1] for r in low] == sorted(r[1] for r in rows)[:3]
    az, _ = card_rows(normalize_display(dict(base, options={'sort': 'label_desc', 'top_n': 2}), SOURCES), cols, rows)
    assert [r[0] for r in az] == ['s39', 's38']
    text, _ = card_rows(normalize_display(dict(base, options={'sort': 'label_asc'}), SOURCES), cols, [['b', 1], ['A', 2], ['c', 3], [None, 4]])
    assert [r[0] for r in text] == ['', 'A', 'b', 'c']                                                      # case-insensitive, an empty label first


def test_how_the_card_draws_travels_with_the_chart_and_the_mapping_is_kept():
    d = normalize_display({'name': 'm', 'chart_type': 'bar', 'datasources': ['orders'], 'mapping': {'x': 'status', 'y': 'n'},
                           'options': {'sort': 'value_desc', 'top_n': 3, 'color': '#112233', 'show_values': False,
                                       'number_format': {'decimals': 1, 'suffix': ' units'}}}, SOURCES)
    _, settings = card_rows(d, ['status', 'n'], [['a', 1], ['b', 2]])
    assert settings == {'x': 'status', 'y': 'n', 'color': '#112233', 'show_values': False, 'number_format': {'decimals': 1, 'suffix': ' units'}}
    _, plain = card_rows(normalize_display({'name': 'p', 'chart_type': 'bar', 'datasources': ['orders']}, SOURCES), ['status', 'n'], [['a', 1]])
    assert plain == {}                                                                                      # sorting and top_n are applied, not sent


def test_the_scene_engine_hands_the_card_its_settings():
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    d = normalize_display({'name': 'm', 'chart_type': 'bar', 'datasources': ['orders'], 'options': {'color': '#112233', 'number_format': {'percent': True}}}, SOURCES)
    scene = compile_studio_scene(viewer_ddn(d, ['status', 'n'], [['a', 1], ['b', 2]]), view_id='question_chart')
    widgets = [w for t in scene['tiles_by_coord'].values() for w in t.get('widgets', [])]
    assert widgets and widgets[0]['settings'] == {'color': '#112233', 'number_format': {'percent': True}}


# ---- conditional formatting ----------------------------------------------------------------------------------------------
from pgadmin.cdeadmin.bi_jobs.display import cell_fills, normalize_rules       # noqa: E402


def rules_of(*rules):
    return opts(conditional_formatting=list(rules))['conditional_formatting']


def test_rules_are_typed_and_normalised():
    assert rules_of({'column': 'priority', 'operator': '>', 'value': '100', 'color': '#FDE'}) == [
        {'column': 'priority', 'operator': '>', 'value': 100, 'color': '#ffddee'}]
    assert rules_of({'column': 'p', 'operator': 'between', 'value': 1.5, 'value2': 9, 'color': '#112233', 'row': True}) == [
        {'column': 'p', 'operator': 'between', 'value': 1.5, 'value2': 9, 'color': '#112233', 'row': True}]
    assert rules_of({'column': 's', 'operator': 'contains', 'value': 'open', 'color': '#112233'})[0]['value'] == 'open'
    assert rules_of({'column': 's', 'operator': 'is_empty', 'color': '#112233'}) == [{'column': 's', 'operator': 'is_empty', 'color': '#112233'}]
    assert rules_of({'column': 'n', 'operator': '=', 'value': '7', 'color': '#112233'})[0]['value'] == 7           # a number stays a number for =
    assert rules_of({'column': 'n', 'operator': '=', 'value': 'open', 'color': '#112233'})[0]['value'] == 'open'
    assert opts(conditional_formatting=[]) is None
    for bad, message in (({'operator': '>', 'value': 1, 'color': '#112233'}, 'column it colours'), ({'column': 'p', 'operator': 'like', 'color': '#112233'}, 'operator must be'),
                         ({'column': 'p', 'operator': '>', 'value': 'x', 'color': '#112233'}, 'compares with a number'), ({'column': 'p', 'operator': '>', 'value': 1, 'color': 'red'}, 'hex colour'),
                         ({'column': 'p', 'operator': 'between', 'value': 1, 'color': '#112233'}, 'two numbers'), ({'column': 'p', 'operator': 'contains', 'color': '#112233'}, 'compares with a value'),
                         ({'column': 'p', 'operator': '>', 'value': 1, 'color': '#112233', 'font': 'big'}, 'takes column'), ({'column': 'p', 'operator': '>', 'value': 1, 'color': '#112233', 'row': 'yes'}, 'true or false')):
        with pytest.raises(BIJobError, match=message):
            rules_of(bad)
    with pytest.raises(BIJobError, match='at most 20'):
        normalize_rules([{'column': 'p', 'operator': '>', 'value': 1, 'color': '#112233'}] * 21)
    with pytest.raises(BIJobError, match='list of at most'):
        normalize_rules('all red')


HEAD = ['technician', 'status', 'priority']
ROWS = [['Ada', 'open', 3], ['Grace', 'closed', 12], ['Katherine', '', 7]]


def fills(*rules):
    return cell_fills(normalize_rules(list(rules)), HEAD, ROWS)


def rule(column, operator, value=None, color='#ff0000', **more):
    return dict(column=column, operator=operator, value=value, color=color, **more)


def test_the_first_rule_that_holds_decides_each_cell_and_numbers_compare_as_numbers():
    assert fills(rule('priority', '>', 5)) == [[None, None, None], [None, None, '#ff0000'], [None, None, '#ff0000']]
    assert fills(rule('priority', '>', 10, '#00ff00'), rule('priority', '>', 5, '#0000ff'))[1][2] == '#00ff00'          # the earlier rule wins
    assert fills(rule('priority', '>', 10, '#00ff00'), rule('priority', '>', 5, '#0000ff'))[2][2] == '#0000ff'
    assert fills(rule('priority', 'between', 3, '#aabbcc', value2=7))[0][2] == '#aabbcc' and fills(rule('priority', 'between', 7, value2=3))[2][2] == '#ff0000'   # either order, inclusive
    assert fills(rule('priority', '<=', 3))[0][2] == '#ff0000' and fills(rule('priority', '!=', 3))[0][2] is None
    assert fills(rule('priority', '=', 12))[1][2] == '#ff0000'
    assert fills(rule('priority', '>', 5))[0][1] is None                                                               # only that column's cells
    assert fills(rule('status', '>', 1)) is None                                                                       # text is not greater than a number


def test_text_rules_are_not_case_sensitive_and_empty_cells_can_be_found():
    assert [r[1] for r in fills(rule('status', 'contains', 'OPE'))] == ['#ff0000', None, None]
    assert [r[0] for r in fills(rule('technician', 'starts_with', 'g'))] == [None, '#ff0000', None]
    assert [r[0] for r in fills(rule('technician', 'ends_with', 'NE'))] == [None, None, '#ff0000']
    assert [r[1] for r in fills(rule('status', 'is_empty'))] == [None, None, '#ff0000'] and [r[1] for r in fills(rule('status', 'not_empty'))] == ['#ff0000', '#ff0000', None]
    assert [r[1] for r in fills(rule('status', '=', 'CLOSED'))] == [None, '#ff0000', None]


def test_a_row_rule_colours_the_whole_row_and_a_rule_for_a_missing_column_is_ignored():
    f = fills(rule('priority', '>', 10, row=True))
    assert f[1] == ['#ff0000'] * 3 and f[0] == [None] * 3
    assert fills(rule('nowhere', '>', 1)) is None and cell_fills([], HEAD, ROWS) is None and fills() is None
    mixed = fills(rule('status', '=', 'closed', '#111111'), rule('priority', '>', 10, '#222222', row=True))
    assert mixed[1] == ['#222222', '#111111', '#222222']                                                                # the earlier rule wins its own cell


def test_the_fills_follow_the_rows_as_they_are_sorted_and_cut_and_reach_the_grid_widget():
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    d = normalize_display({'name': 't', 'chart_type': 'table', 'datasources': ['orders'], 'aggregate': {'group_by': 'status', 'function': 'sum', 'value': 'qty'},
                           'options': {'sort': 'value_desc', 'top_n': 2, 'conditional_formatting': [rule('sum_qty', '>', 10, '#ffcc00')]}}, SOURCES)
    cols, rows = aggregate_rows(d['aggregate'], ['status', 'qty'], [['open', 3], ['closed', 12], ['open', 9], ['done', 1]])
    text = viewer_ddn(d, cols, rows)
    scene = compile_studio_scene(text, view_id='question_chart')
    grid = next(w for t in scene['tiles_by_coord'].values() for w in t.get('widgets', []))
    assert grid['widget_kind'] == 'data_grid' and grid['headers'] == ['status', 'sum_qty']
    assert grid['rows'] == [['open', 12], ['closed', 12]] or grid['rows'][0][1] >= grid['rows'][1][1]                 # largest first, cut to two
    assert grid['settings']['cell_fills'] == [[None, '#ffcc00'] if r[1] > 10 else [None, None] for r in grid['rows']]


def test_axis_titles_are_short_single_lines_and_reach_the_card_settings():
    assert opts(x_title=' Tech ', y_title='Orders') == {'x_title': 'Tech', 'y_title': 'Orders'}
    assert opts(x_title='  ') is None
    for bad in ('x' * 81, 'a\nb'):
        with pytest.raises(BIJobError, match='line of text'):
            opts(y_title=bad)


def test_scale_and_goal_are_typed():
    assert opts(y_min='0', y_max=100.5, goal={'value': '75', 'label': ' Target '}) == {'y_min': 0, 'y_max': 100.5, 'goal': {'value': 75, 'label': 'Target'}}
    assert opts(goal={'value': 3}) == {'goal': {'value': 3}}
    for bad, msg in (({'y_min': 'x'}, 'is a number'), ({'y_min': 5, 'y_max': 5}, 'below the highest'), ({'goal': {'label': 'a'}}, 'needs a number'),
                     ({'goal': {'value': 1, 'color': 'red'}}, 'takes a value')):
        with pytest.raises(BIJobError, match=msg):
            opts(**bad)


# ---- series --------------------------------------------------------------------------------------------------------------
SPLIT = {'group_by': 'status', 'series_by': 'tech', 'function': 'sum', 'value': 'qty'}
SPLIT_COLS = ['status', 'tech', 'sum_qty']
SPLIT_ROWS = [['open', 'Ada', 3], ['open', 'Grace', 4], ['closed', 'Ada', 5], ['open', 'Ada', 1], ['done', 'Katherine', 2]]


def test_a_series_column_needs_a_different_grouping_column():
    d = normalize_display({'name': 't', 'chart_type': 'bar', 'datasources': ['orders'], 'aggregate': SPLIT}, SOURCES)
    assert d['aggregate']['series_by'] == 'tech'
    for bad in ({'series_by': 'tech', 'function': 'count'}, {'group_by': 'tech', 'series_by': 'tech', 'function': 'count'}):
        with pytest.raises(BIJobError, match='series column'):
            normalize_display({'name': 't', 'chart_type': 'bar', 'datasources': ['orders'], 'aggregate': bad}, SOURCES)


def test_the_split_is_reduced_per_category_and_series_and_stack_options_are_typed():
    cols, rows = aggregate_rows(SPLIT, ['status', 'tech', 'qty', 'x'][:3], SPLIT_ROWS)
    assert cols == SPLIT_COLS and rows == [['closed', 'Ada', 5], ['done', 'Katherine', 2], ['open', 'Ada', 4], ['open', 'Grace', 4]]
    with pytest.raises(BIJobError, match='not in the datasource'):
        aggregate_rows(dict(SPLIT, series_by='nowhere'), ['status', 'tech', 'qty'], SPLIT_ROWS)
    assert opts(stack='grouped', legend=False) == {'stack': 'grouped', 'legend': False} and opts(stack='stacked', legend=True) is None
    with pytest.raises(BIJobError, match='stack must'):
        opts(stack='wide')
    with pytest.raises(BIJobError, match='legend must'):
        opts(legend='no')


def split_scene(options=None, function='sum', **more):
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    d = normalize_display({'name': 't', 'chart_type': 'bar', 'datasources': ['orders'], 'aggregate': dict(SPLIT, function=function), 'options': options or {}, **more}, SOURCES)
    cols, rows = aggregate_rows(d['aggregate'], ['status', 'tech', 'qty'], SPLIT_ROWS)
    scene = compile_studio_scene(viewer_ddn(d, cols, rows), view_id='question_chart')
    return next(w for t in scene['tiles_by_coord'].values() for w in t.get('widgets', []))


def test_the_card_gets_category_totals_as_rows_and_the_series_apart():
    w = split_scene()
    assert w['rows'] == [['closed', 5], ['done', 2], ['open', 8]]                         # the totals: marks, sorting and cross filtering work on these
    s = w['settings']['series']
    assert s['categories'] == ['closed', 'done', 'open'] and s['additive'] is True and s['cut'] == 0
    assert s['names'] == ['Ada', 'Grace', 'Katherine'] and s['values'] == [[5, 0, 4], [0, 0, 4], [0, 2, 0]]


def test_sorting_and_top_n_apply_to_the_category_totals_and_non_additive_functions_flag_it():
    w = split_scene({'sort': 'value_desc', 'top_n': 2})
    assert [r[0] for r in w['rows']] == ['open', 'closed'] and w['settings']['series']['categories'] == ['open', 'closed']
    assert split_scene(function='avg')['settings']['series']['additive'] is False


def test_only_the_largest_series_are_kept_and_the_rest_counted():
    from pgadmin.cdeadmin.bi_jobs.display import _series_of
    triples = [['c', f's{i}', i + 1] for i in range(11)]
    s = _series_of(triples, ['c'], {'function': 'sum'})
    assert len(s['names']) == 8 and s['names'][0] == 's10' and s['cut'] == 3


# -- dashboard v2: tabs, a 24-column grid, text and metric cards, filters that keep their settings, links (AN-DASH-01 to 08) ------
def test_the_earlier_dashboard_form_becomes_cards_in_columns_and_a_card_form_keeps_its_layout():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    old = normalize_dashboard({'name': 'Ops', 'displays': ['a', 'b', 'c'], 'columns': 2}, ['a', 'b', 'c'])
    assert [(c['display'], c['x'], c['y'], c['w'], c['h']) for c in old['cards']] == [('a', 0, 0, 12, 8), ('b', 12, 0, 12, 8), ('c', 0, 8, 12, 8)]
    assert old['displays'] == ['a', 'b', 'c'] and old['tabs'] == [{'id': 'main', 'title': 'Main'}] and old['links'] == [] and old['auto_refresh'] == 0
    again = normalize_dashboard(old, ['a', 'b', 'c'])
    assert again == old                                                       # normalising is stable


def test_cards_stay_inside_the_grid_do_not_overlap_and_unplaced_cards_find_a_free_place():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    names = ['a', 'b']
    board = lambda *cards, **extra: normalize_dashboard({'name': 'B', 'cards': list(cards), **extra}, names)   # noqa: E731
    d = lambda name, **at: {'kind': 'display', 'display': name, **at}                                           # noqa: E731
    placed = board(d('a', x=0, y=0, w=24, h=6), d('b'))
    assert [(c['display'], c['x'], c['y'], c['w'], c['h']) for c in placed['cards']] == [('a', 0, 0, 24, 6), ('b', 0, 6, 12, 8)]
    for bad, message in [([d('a', x=20, y=0, w=8, h=4)], 'ends at column 24'), ([d('a', x=0, y=0, w=12, h=4), d('b', x=6, y=2, w=12, h=4)], 'overlap'),
                         ([d('a', x=0, y=0, w=0, h=4)], 'from 1 to 24'), ([d('nope')], 'unknown display'), ([], '1 to 100 cards')]:
        with pytest.raises(BIJobError, match=message):
            board(*bad)
    two_tabs = board(d('a', x=0, y=0, w=12, h=4, tab='one'), d('b', x=0, y=0, w=12, h=4, tab='two'), tabs=[{'id': 'one'}, {'id': 'two', 'title': 'Two'}])
    assert [t['title'] for t in two_tabs['tabs']] == ['one', 'Two']           # the same place on different tabs is fine
    with pytest.raises(BIJobError, match='unknown tab'):
        board(d('a', tab='three'))
    with pytest.raises(BIJobError, match='1 to 16 tabs'):
        board(d('a'), tabs=[{'id': f't{i}'} for i in range(17)])


def test_text_cards_are_markdown_without_html_and_metric_panels_are_static_snapshots():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    base = {'name': 'B', 'cards': [{'kind': 'display', 'display': 'a'}]}
    text = normalize_dashboard(dict(base, cards=base['cards'] + [{'kind': 'text', 'text': '# Title\n\n*notes*'}]), ['a'])
    assert text['cards'][-1]['text'].startswith('# Title')
    for bad, message in [({'kind': 'text', 'text': '<script>x</script>'}, 'raw HTML'), ({'kind': 'text', 'text': 'x' * 20001}, '1 to 20000'),
                         ({'kind': 'text', 'text': '  '}, '1 to 20000'), ({'kind': 'metric', 'title': 'CPU'}, 'needs a title and a value')]:
        with pytest.raises(BIJobError, match=message):
            normalize_dashboard(dict(base, cards=base['cards'] + [bad]), ['a'])
    metric = normalize_dashboard(dict(base, cards=base['cards'] + [{'kind': 'metric', 'title': 'CPU', 'value': '42', 'unit': '%', 'as_of': '2026-12-02'}]), ['a'])
    assert metric['cards'][-1]['static'] is True and metric['cards'][-1]['value'] == '42'
    assert len(normalize_dashboard(dict(base, cards=[{'kind': 'display', 'display': 'a'}] + [{'kind': 'text', 'text': 't', 'x': 0, 'y': i * 2, 'w': 1, 'h': 1}
                                                                                           for i in range(99)]), ['a'])['cards']) == 100


def test_a_filter_keeps_its_type_widget_default_pin_and_targets_through_a_save():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    board = {'name': 'B', 'displays': ['a', 'b'], 'filters': [
        {'column': 'region', 'label': 'Region', 'type': 'values', 'widget': 'multi', 'default': ['EMEA'], 'pinned': True, 'targets': ['a']},
        {'column': 'amount', 'type': 'number', 'widget': 'range', 'default': '10'}, {'column': 'name', 'type': 'text'}]}
    saved = normalize_dashboard(board, ['a', 'b'])
    assert saved['filters'][0] == {'column': 'region', 'label': 'Region', 'type': 'values', 'widget': 'multi', 'default': ['EMEA'], 'pinned': True,
                                   'targets': ['a']}
    assert saved['filters'][2]['widget'] == 'search'
    assert normalize_dashboard(saved, ['a', 'b'])['filters'] == saved['filters']       # saving what was loaded changes nothing (QA defect)
    for bad, message in [({'column': 'x', 'type': 'number', 'widget': 'select'}, 'range'), ({'column': 'x', 'type': 'wide'}, 'filter type'),
                         ({'column': 'x', 'targets': ['zzz']}, 'unknown display'), ({'column': ''}, 'its own column')]:
        with pytest.raises(BIJobError, match=message):
            normalize_dashboard(dict(board, filters=[bad]), ['a', 'b'])


def test_links_are_web_addresses_and_auto_refresh_is_one_of_the_fixed_choices():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    d = normalize_dashboard({'name': 'B', 'displays': ['a'], 'auto_refresh': 60, 'links': [{'label': 'Docs', 'href': 'https://example.com/x'}, {'href': 'http://a.b'}]}, ['a'])
    assert d['auto_refresh'] == 60 and d['links'][1]['label'] == 'http://a.b'
    for bad in ({'links': [{'href': 'javascript:alert(1)'}]}, {'links': [{'href': 'https://a.b/"x'}]}, {'auto_refresh': 7}):
        with pytest.raises(BIJobError):
            normalize_dashboard(dict({'name': 'B', 'displays': ['a']}, **bad), ['a'])
    with pytest.raises(BIJobError, match='at most 64'):
        normalize_dashboard({'name': 'B', 'displays': ['a'], 'links': [{'href': f'https://a.b/{i}'} for i in range(65)]}, ['a'])


def test_importing_renames_the_displays_of_cards_and_filter_targets_and_drops_cards_of_displays_that_were_left_out():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard, rename_displays
    board = normalize_dashboard({'name': 'B', 'cards': [{'kind': 'display', 'display': 'a'}, {'kind': 'display', 'display': 'b'}, {'kind': 'text', 'text': 't'}],
                                 'filters': [{'column': 'r', 'targets': ['a', 'b']}]}, ['a', 'b'])
    moved = rename_displays(board, {'a': 'a_2'})
    assert [c.get('display') for c in moved['cards'] if c['kind'] == 'display'] == ['a_2', 'b'] and moved['filters'][0]['targets'] == ['a_2', 'b']
    assert board['cards'][0]['display'] == 'a'                                       # the original is untouched


def test_filters_choose_values_search_text_and_range_over_numbers_and_dates():
    from pgadmin.cdeadmin.bi_jobs.display import apply_filters
    cols = ['region', 'name', 'amount', 'day']
    rows = [['EMEA', 'Ada Lovelace', 10, '2026-01-05'], ['APAC', 'Bo', 20, '2026-02-10'], ['EMEA', 'Cy Ada', 30, '2026-03-15'], [None, None, None, None]]
    f = lambda **kw: [r[1] for r in apply_filters(kw, cols, rows)]                                       # noqa: E731
    assert f(region=['EMEA']) == ['Ada Lovelace', 'Cy Ada'] and f(region='APAC') == ['Bo']                 # values, as before
    assert f(name={'contains': 'ADA'}) == ['Ada Lovelace', 'Cy Ada']                                        # a search ignores case
    assert f(amount={'from': 15}) == ['Bo', 'Cy Ada'] and f(amount={'to': '20'}) == ['Ada Lovelace', 'Bo'] and f(amount={'from': 11, 'to': 25}) == ['Bo']
    assert f(day={'from': '2026-02-01', 'to': '2026-02-28'}) == ['Bo'] and f(day={'to': '2026-02-10'}) == ['Ada Lovelace', 'Bo']
    assert f(region=['EMEA'], amount={'from': 20}) == ['Cy Ada']                                            # every filter must hold
    assert f(region=[], name={'contains': ''}, amount={}, nosuch=['x']) == ['Ada Lovelace', 'Bo', 'Cy Ada', None]   # empty and unknown filters are ignored


# -- the result policy: redaction, export, cache time and page size (AN-Q-11, AN-RES-01, AN-RES-02) ---------------------------------------
def test_a_result_policy_is_typed_keeps_only_what_differs_from_the_defaults_and_exports_are_off_unless_allowed():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_display, normalize_result_policy
    assert normalize_result_policy(None) == {} and normalize_result_policy({'cache_ttl': 300, 'page_size': 100, 'export': {'allowed': False}}) == {}
    p = normalize_result_policy({'redact': ['ssn', 'ssn', ' '], 'export': {'allowed': True, 'formats': ['csv', 'xlsx', 'csv']}, 'cache_ttl': 60, 'page_size': 25})
    assert p == {'redact': ['ssn'], 'export': {'allowed': True, 'formats': ['csv', 'xlsx']}, 'cache_ttl': 60, 'page_size': 25}
    for bad, message in [({'export': {'allowed': True, 'formats': []}}, 'at least one'), ({'export': {'allowed': True, 'formats': ['docx']}}, 'csv, json'),
                         ({'cache_ttl': 86401}, '0 to 86400'), ({'page_size': 501}, '1 to 500'), ({'nope': 1}, 'redact, export'), ({'cache_ttl': 'x'}, 'whole number')]:
        with pytest.raises(BIJobError, match=message):
            normalize_result_policy(bad)
    shown = normalize_display({'name': 'D', 'datasources': ['orders'], 'result_policy': {'redact': ['ssn']}}, ['orders'])
    assert shown['result_policy'] == {'redact': ['ssn']}


def test_redaction_removes_the_columns_before_anything_else_and_an_export_never_runs_a_cell_as_a_formula():
    import base64
    import datetime
    import decimal
    import io
    from pgadmin.cdeadmin.bi_jobs.display import apply_filters, apply_result_policy, export_result
    cols, rows = ['name', 'ssn', 'amount'], [['Ada', '111', 5], ['Bo', '222', 7]]
    shown, kept = apply_result_policy({'redact': ['ssn']}, cols, rows)
    assert shown == ['name', 'amount'] and kept == [['Ada', 5], ['Bo', 7]]
    assert apply_filters({'ssn': ['111']}, shown, kept) == kept                         # a filter on a hidden column is ignored, so it cannot be probed
    assert apply_result_policy(None, cols, rows) == (cols, rows)
    data = [['=cmd|calc', decimal.Decimal('1.5'), datetime.date(2026, 1, 2)], ['+x', None, None]]
    csv_out = export_result(['a', 'b', 'c'], data, 'csv', 'My report!')
    text = base64.b64decode(csv_out['content_b64']).decode()
    assert csv_out['filename'] == 'My_report.csv' and csv_out['rows'] == 2
    assert text.splitlines() == ['a,b,c', "'=cmd|calc,1.5,2026-01-02", "'+x,,"]
    assert base64.b64decode(export_result(['a'], [[1], [2]], 'jsonl', 'x')['content_b64']).decode().splitlines() == ['{"a": 1}', '{"a": 2}']
    assert base64.b64decode(export_result(['a'], [[1]], 'json', 'x')['content_b64']).decode() == '[{"a": 1}]'
    import zipfile
    sheet = zipfile.ZipFile(io.BytesIO(base64.b64decode(export_result(['a', 'b'], [['=x', 2]], 'xlsx', 'x')['content_b64']))).read('xl/worksheets/sheet1.xml').decode()
    assert 't="inlineStr"' in sheet and '<f>' not in sheet                                      # text stays text: the shared writer never makes a formula
    assert base64.b64decode(export_result(['a'], [[1]], 'pdf', 'x')['content_b64']).startswith(b'%PDF')
    assert b'<svg' in base64.b64decode(export_result(['a'], [[1]], 'svg', 'x')['content_b64'])
    with pytest.raises(BIJobError, match='csv, json'):
        export_result(['a'], [], 'docx', 'x')


def test_every_chart_type_the_display_offers_is_written_as_ddn_the_shared_libraries_accept():
    from pgadmin.cdeadmin.bi_jobs.display import CHART_TYPES, normalize_display, viewer_ddn
    from test_bi_job_ddn import inspect_ddn_text
    columns, rows = ['region', 'amount'], [['EMEA', 10], ['APAC', 7], ['AMER', 3]]
    for kind in ('donut', 'gauge', 'progress', 'number', 'trend', 'funnel', 'pie', 'line', 'row', 'heatmap', 'boxplot', 'treemap'):
        assert kind in CHART_TYPES
        display = normalize_display({'name': 'D', 'datasources': ['orders'], 'chart_type': kind, 'mapping': {'x': 'region', 'y': 'amount'}}, ['orders'])
        assert inspect_ddn_text(viewer_ddn(display, columns, rows)), kind


def test_dates_are_grouped_by_day_week_month_quarter_or_year_before_a_display_is_drawn():
    import datetime
    from pgadmin.cdeadmin.bi_jobs.display import aggregate_rows, apply_date_grain, bucket_date, normalize_options
    d = datetime.date(2026, 5, 20)                                                  # a Wednesday
    assert [bucket_date(d, g) for g in ('auto', 'day', 'week', 'month', 'quarter', 'year')] == [d, '2026-05-20', '2026-05-18', '2026-05', '2026-Q2', '2026']
    assert bucket_date('2026-12-31T23:00:00', 'quarter') == '2026-Q4' and bucket_date('n/a', 'month') == 'n/a' and bucket_date(None, 'year') is None
    assert normalize_options({'date_grain': 'month'}) == {'date_grain': 'month'} and normalize_options({'date_grain': 'auto'}) == {}
    with pytest.raises(BIJobError, match='date_grain'):
        normalize_options({'date_grain': 'decade'})
    display = {'aggregate': {'function': 'sum', 'group_by': 'day', 'value': 'amount'}, 'options': {'date_grain': 'month'}}
    rows = [['2026-01-03', 5], ['2026-01-20', 7], ['2026-02-01', 1]]
    grouped = apply_date_grain(display, ['day', 'amount'], rows)
    assert aggregate_rows(display['aggregate'], ['day', 'amount'], grouped)[1] == [['2026-01', 12], ['2026-02', 1]]
    assert apply_date_grain({'aggregate': {'group_by': 'zzz'}, 'options': {'date_grain': 'month'}}, ['day'], [['2026-01-03']]) == [['2026-01-03']]


# -- where used, and revision compare (AN-DASH-16, AN-VER-05, AN-VER-06) ------------------------------------------------------------------
def _job():
    from pgadmin.cdeadmin.bi_jobs.display import normalize_dashboard
    displays = [{'name': 'By region', 'datasources': ['orders']}, {'name': 'Targets', 'datasources': ['joined']}, {'name': 'Lonely', 'datasources': ['notes']}]
    board = normalize_dashboard({'name': 'Ops', 'cards': [{'kind': 'display', 'display': 'By region'}, {'kind': 'display', 'display': 'Targets'}],
                                 'filters': [{'column': 'r', 'targets': ['By region']}]}, [d['name'] for d in displays])
    legacy = {'name': 'Old', 'displays': ['Lonely']}
    return {'datasources': [{'name': 'orders'}, {'name': 'targets'}, {'name': 'joined', 'derived': {'inputs': ['orders', 'targets']}},
                            {'name': 'ranked', 'inputs': ['orders']}, {'name': 'notes'}],
            'displays': displays, 'dashboards': [board, legacy]}


def test_where_used_names_the_datasources_displays_and_dashboards_that_depend_on_a_part():
    from pgadmin.cdeadmin.bi_jobs.usage import where_used
    job = _job()
    used = lambda kind, name: [(u['kind'], u['name'], u['how']) for u in where_used(job, kind, name)['used_by']]       # noqa: E731
    assert used('datasource', 'orders') == [('datasource', 'joined', 'join of it'), ('datasource', 'ranked', 'query reads it'),
                                            ('display', 'By region', 'draws it'), ('dashboard', 'Ops', 'through a display')]
    assert used('display', 'By region') == [('dashboard', 'Ops', '1 card(s)')]
    assert used('display', 'Lonely') == [('dashboard', 'Old', 'shows it')]
    assert used('datasource', 'targets') == [('datasource', 'joined', 'join of it')]
    assert used('dashboard', 'Ops') == []
    with pytest.raises(BIJobError, match='no display named'):
        where_used(job, 'display', 'zzz')
    with pytest.raises(BIJobError, match='kind must be'):
        where_used(job, 'card', 'x')


def test_a_revision_compare_lists_added_removed_and_changed_parts_by_name_and_ignores_stamps():
    from pgadmin.cdeadmin.bi_jobs.usage import compare_jobs
    old = {'name': 'Sales', 'datasources': [{'name': 'a', 'limit': 10, 'version': 1}, {'name': 'b'}], 'displays': [{'name': 'd', 'chart_type': 'bar'}],
           'dashboards': [], 'parameters': []}
    new = {'name': 'Sales', 'datasources': [{'name': 'a', 'limit': 20, 'version': 9}, {'name': 'c'}], 'displays': [{'name': 'd', 'chart_type': 'line',
           'title': 'T'}], 'dashboards': [{'name': 'x'}], 'parameters': [{'name': 'p'}]}
    diff = compare_jobs(old, new)
    assert diff['datasources'] == {'added': ['c'], 'removed': ['b'], 'changed': [{'name': 'a', 'keys': ['limit']}]}
    assert diff['displays']['changed'] == [{'name': 'd', 'keys': ['chart_type', 'title']}] and diff['dashboards']['added'] == ['x']
    assert diff['parameters_changed'] is True and diff['identical'] is False and diff['job'] == []
    assert compare_jobs(old, dict(old))['identical'] is True


def test_a_display_is_laid_out_and_cut_into_tiles_on_the_host_not_in_the_browser():
    """ScratchBird Studio's own scene engine draws the display document (the SBN project's example runtime is not used)."""
    from pgadmin.cdeadmin.bi_jobs.display import normalize_display, viewer_ddn
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene, slice_scene_response
    for kind in ('bar', 'pie', 'line', 'funnel', 'gauge', 'table', 'heatmap', 'treemap', 'boxplot'):
        display = normalize_display({'name': 'D', 'datasources': ['o'], 'chart_type': kind, 'mapping': {'x': 'region', 'y': 'amount'}}, ['o'])
        scene = slice_scene_response(compile_studio_scene(viewer_ddn(display, ['region', 'amount'], [['EMEA', 10], ['APAC', 7]]), view_id=None, tile_size=1024))
        assert scene['view_id'] and scene['tile_size'] == 1024 and scene['canvas_bounds'] and scene['tile_index'], kind
        assert scene['loaded_tiles'] and set(scene['loaded_tiles']) <= {t['coord'] if isinstance(t, dict) else t for t in scene['tile_index']}, kind


def test_the_analytics_modules_never_load_the_ddn_projects_example_runtime():
    """The viewer is ScratchBird Studio's own (DDNViewerSurface over studio_scene_engine): no file of the Analytics modules imports the SBN runtime."""
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[2] / 'web/pgadmin/static/js/cdeadmin_ui/modules/bi_jobs'
    bad = [f.name for f in root.glob('*.js*') if any(t in f.read_text() for t in ('@ddn/', 'vendor/ddn', 'ddn-standalone', 'createCompleteRuntime'))]
    assert bad == []


# -- every chart type is drawn by the host: the scene carries its marks (owner direction 2026-12-02) -----------------------------------------
def _marks(kind, columns, rows, **mapping):
    from pgadmin.cdeadmin.bi_jobs.display import normalize_display, viewer_ddn
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    display = normalize_display({'name': 'D', 'datasources': ['o'], 'chart_type': kind, 'mapping': mapping}, ['o'])
    scene = compile_studio_scene(viewer_ddn(display, columns, rows), view_id=None)
    widget = scene['widgets'][0]
    return widget, widget.get('marks')


def test_each_chart_type_that_the_canvas_does_not_draw_itself_arrives_with_host_computed_marks():
    from pgadmin.cdeadmin.design_store.bi_chart_marks import HOST_DRAWN
    rows = [['EMEA', 120, 30], ['APAC', 80, 20], ['AMER', 55, 15], ['LATAM', 40, 9]]
    for kind in sorted(set(HOST_DRAWN) - {'scatter', 'bubble'}):
        widget, marks = _marks(kind, ['region', 'amount', 'cost'], rows)
        assert marks and {m['kind'] for m in marks} <= {'rect', 'path', 'circle', 'line', 'text'}, kind
        assert widget['body']['w'] > 120, kind
    for kind in ('bar', 'line', 'area', 'pie', 'table'):
        assert _marks(kind, ['region', 'amount'], rows)[1] is None                       # these keep the canvas's own drawing


def test_bubble_and_scatter_use_the_numeric_columns_the_mapping_names_and_size_the_bubbles_by_value():
    rows = [['a', 1, 10, 100], ['b', 2, 20, 400], ['c', 3, 15, 25]]
    _, marks = _marks('bubble', ['name', 'x', 'y', 'n'], rows, x='x', y='y', size='n')
    circles = sorted((m for m in marks if m['kind'] == 'circle'), key=lambda m: m['cx'])
    assert [c['label'] for c in circles] == ['a', 'b', 'c'] and [c['value'] for c in circles] == [10, 20, 15]
    assert circles[1]['r'] > circles[0]['r'] > circles[2]['r']                             # 400 > 100 > 25
    _, plain = _marks('scatter', ['x', 'y'], [[1, 5], [2, 9]])
    assert {c['r'] for c in plain if c['kind'] == 'circle'} == {4}
    with pytest.raises(BIJobError, match='two numeric columns'):
        _marks('scatter', ['name', 'x'], [['a', 1]])


def test_waterfall_runs_a_total_and_steps_reset_at_a_total_row():
    from pgadmin.cdeadmin.design_store.bi_chart_marks import compute_marks
    marks = compute_marks('waterfall', [['Start', 100, 'delta'], ['Up', 50, 'delta'], ['Down', -30, 'delta'], ['End', 0, 'total']], {}, 600, 300)
    rects = [m for m in marks if m['kind'] == 'rect' and 'label' in m]
    assert [(r['label'], r['value'], r['fill']) for r in rects] == [('Start', 100, '#16a34a'), ('Up', 50, '#16a34a'), ('Down', -30, '#dc2626'), ('End', 120.0, '#475569')]
    up, down = rects[1], rects[2]
    assert down['y'] < up['y'] + up['h'] and abs(down['y'] - up['y']) < up['h']          # the decrease starts where the increase ended


def test_the_numbers_the_marks_are_computed_from_are_right():
    from pgadmin.cdeadmin.design_store.bi_chart_marks import box_summary, compute_marks, fmt
    b = box_summary([1, 2, 3, 4, 5, 6, 7, 8, 9, 100])
    assert (b['q1'], b['median'], b['q3']) == (3.25, 5.5, 7.75) and b['outliers'] == [100] and b['high'] == 9           # R-7 quartiles, Tukey whiskers
    pareto = compute_marks('pareto', [['a', 50], ['b', 30], ['c', 20]], {}, 600, 300)
    assert [m['label'] for m in pareto if m['kind'] == 'rect' and 'label' in m] == ['a', 'b', 'c'] and any('50%' == m.get('text') for m in pareto)
    hist = compute_marks('histogram', [[v] for v in (1, 1, 2, 2, 2, 9)], {'bins': 2}, 600, 300)
    assert [m['value'] for m in hist if m['kind'] == 'rect' and 'label' in m] == [5, 1]
    donut = compute_marks('donut', [['a', 1], ['b', 3]], {}, 600, 300)
    assert [m['value'] for m in donut if m['kind'] == 'path'] == [1, 3]
    tree = [m for m in compute_marks('treemap', [['a', 6], ['b', 3], ['c', 1]], {}, 200, 200) if m['kind'] == 'rect']
    areas = {m['label']: m['w'] * m['h'] for m in tree}
    assert areas['a'] > areas['b'] > areas['c'] and abs(sum(areas.values()) - 196 * 196) < 0.1 * 196 * 196
    assert fmt(1500, {'number_format': {'compact': True, 'prefix': '$', 'decimals': 1}}) == '$1.5k' and fmt(0.25, {'number_format': {'percent': True}}) == '25%'
    gauge = compute_marks('gauge', [['load', 40]], {'y_max': 80}, 400, 300)
    assert any(m['kind'] == 'text' and m['text'] == '40' for m in gauge)
    combo = compute_marks('combo', [['a', 10, 5], ['b', 20, 8]], {'layers': [{'mark': 'bar'}, {'mark': 'area'}]}, 600, 300)
    assert {m['kind'] for m in combo} >= {'rect', 'path', 'circle'}
    tr = compute_marks('trend', [['Jan', 100], ['Feb', 125]], {}, 400, 200)
    assert any('▲' in m.get('text', '') and '25.0%' in m.get('text', '') for m in tr)
