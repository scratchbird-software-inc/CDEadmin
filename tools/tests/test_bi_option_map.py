##########################################################################
# CDEadmin - Multi-engine Database Administration
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
##########################################################################
"""Display options to and from Superset and Metabase chart settings; shapes are those of the two tools' own fixtures."""
import json

import pytest

from pgadmin.cdeadmin.bi_jobs import option_map as m


@pytest.mark.parametrize('fmt,expected', [
    (',d', {'decimals': 0}), (',.1f', {'decimals': 1}), (',.2f', {'decimals': 2}), (',.3f', {'decimals': 3}), ('$,.2f', {'decimals': 2, 'prefix': '$'}),
    (',.1%', {'percent': True, 'decimals': 1}), ('.2%', {'percent': True, 'decimals': 2}), ('.3%', {'percent': True, 'decimals': 3}),
    ('SMART_NUMBER', None), ('SMART_NUMBER_SIGNED', None), ('~g', None), ('', None), (None, None)])
def test_the_d3_formats_superset_offers_become_number_formats_exactly(fmt, expected):
    assert m.d3_to_format(fmt) == (expected, None)


def test_si_formats_are_carried_as_the_short_form_and_say_it_is_close_and_unknown_formats_are_named():
    parsed, note = m.d3_to_format('.3s')
    assert parsed == {'compact': True, 'decimals': 2} and 'close but not identical' in note
    assert m.d3_to_format('.1s')[0] == {'compact': True, 'decimals': 0}
    for bad in ('+,', '.4r', 'DURATION', 'MEMORY_BINARY', '%Y-%m-%d', 'abc'):
        parsed, note = m.d3_to_format(bad)
        assert parsed is None and bad in note and 'not imported' in note


@pytest.mark.parametrize('nf,expected', [
    ({'decimals': 0}, ',d'), ({'decimals': 1}, ',.1f'), ({'decimals': 2, 'prefix': '$'}, '$,.2f'), ({'decimals': 0, 'prefix': '$'}, '$,d'),
    ({'percent': True, 'decimals': 1}, ',.1%'), ({'percent': True}, ',.0%'), ({'compact': True, 'decimals': 2}, '.3s'), ({'compact': True}, '.2s'),
    ({'prefix': '$'}, '$,.2f'), ({}, None), (None, None)])
def test_number_formats_are_written_as_d3_formats(nf, expected):
    assert m.format_to_d3(nf) == (expected, [])


def test_what_a_d3_format_cannot_say_is_named():
    fmt, notes = m.format_to_d3({'decimals': 1, 'prefix': 'USD ', 'suffix': ' units'})
    assert fmt == ',.1f' and len(notes) == 2 and 'USD' in notes[0] and 'units' in notes[1]


def test_formats_that_superset_offers_survive_a_round_trip():
    for fmt in (',d', ',.1f', ',.2f', ',.3f', '$,.2f', ',.1%', '.3s'):
        nf, _ = m.d3_to_format(fmt)
        assert m.format_to_d3(nf)[0] == fmt, fmt
    assert m.format_to_d3(m.d3_to_format('.2%')[0])[0] == ',.2%'            # the same format with a thousands comma


# ---- Superset ------------------------------------------------------------------------------------------------------------
def test_superset_value_labels_format_and_sort_become_options():
    params = {'show_value': True, 'y_axis_format': ',.2f', 'x_axis_sort': 'count', 'x_axis_sort_asc': False, 'color_scheme': 'supersetColors'}
    options, notes, used = m.superset_options(params, 'bar', 'status', 'count')
    assert options == {'show_values': True, 'number_format': {'decimals': 2}, 'sort': 'value_desc'} and notes == []
    assert used == {'show_value', 'y_axis_format', 'x_axis_sort', 'x_axis_sort_asc'}                  # the colour scheme is not among them
    by_label, _, _ = m.superset_options({'x_axis_sort': 'status', 'x_axis_sort_asc': True}, 'bar', 'status', 'count')
    assert by_label['sort'] == 'label_asc'
    other, notes, _ = m.superset_options({'x_axis_sort': 'something_else'}, 'bar', 'status', 'count')
    assert 'sort' not in other and 'something_else' in notes[0]


def test_superset_shows_no_value_labels_unless_asked_so_a_missing_setting_means_off():
    assert m.superset_options({}, 'bar', None, None)[0] == {'show_values': False}
    assert m.superset_options({}, 'pie', None, None)[0] == {}                                      # the setting does not exist for a pie
    assert m.superset_options({'number_format': '.2%'}, 'pie', 'a', 'b')[0] == {'number_format': {'percent': True, 'decimals': 2}}
    assert m.superset_options({'y_axis_format': ',d'}, 'kpi', None, None)[0] == {'number_format': {'decimals': 0}}


def test_options_become_superset_params_and_say_what_does_not_fit():
    options = {'show_values': False, 'number_format': {'decimals': 1, 'suffix': ' wo'}, 'sort': 'value_desc', 'top_n': 5, 'color': '#112233'}
    params, notes = m.superset_params(options, 'bar', 'count', 'status')
    assert params == {'show_value': False, 'y_axis_format': ',.1f', 'x_axis_sort': 'count', 'x_axis_sort_asc': False, 'row_limit': 5}
    assert any('after the number' in n for n in notes) and any('single colour' in n for n in notes)
    assert m.superset_params({'sort': 'label_asc'}, 'bar', 'count', 'status')[0]['x_axis_sort'] == 'status'
    pie, pie_notes = m.superset_params({'sort': 'value_desc', 'number_format': {'percent': True}}, 'pie', 'count', 'status')
    assert pie == {'sort_by_metric': True, 'number_format': ',.0%'} and pie_notes == []
    assert any('labels' in n for n in m.superset_params({'sort': 'label_asc'}, 'pie', 'count', 'status')[1])
    assert any('cannot be sorted' in n for n in m.superset_params({'sort': 'value_asc'}, 'table', 'count', 'status')[1])
    assert m.superset_params({}, 'table', None, None) == ({}, [])


# ---- Metabase ------------------------------------------------------------------------------------------------------------
def test_metabase_column_settings_series_colour_and_value_labels_become_options():
    settings = {'graph.show_values': True, 'series_settings': {'sum': {'color': '#509EE3', 'display': 'line'}},
                'column_settings': {'["name","sum"]': {'currency': 'USD', 'currency_style': 'symbol', 'decimals': 2, 'number_style': 'currency'},
                                    '["name","other"]': {'decimals': 5}}}
    options, notes, used = m.metabase_options(settings, 'line', 'sum')
    assert options == {'show_values': True, 'color': '#509ee3', 'number_format': {'prefix': '$', 'decimals': 2}} and notes == []
    assert used == {'graph.show_values', 'series_settings', 'column_settings'}


def test_metabase_number_styles_decimals_affixes_and_compact_scalars():
    assert m.metabase_options({'column_settings': {'["name","count"]': {'number_style': 'percent', 'decimals': 1}}}, 'bar', 'count')[0]['number_format'] == {'percent': True, 'decimals': 1}
    assert m.metabase_options({'column_settings': {'["name","count"]': {'number_style': 'decimal', 'decimals': 1, 'suffix': ' / 5'}}}, 'bar', 'count')[0]['number_format'] == {'decimals': 1, 'suffix': ' / 5'}
    assert m.metabase_options({'column_settings': {'["name","sum"]': {'number_style': 'currency', 'currency': 'EUR'}}}, 'kpi', 'sum')[0]['number_format'] == {'prefix': '€'}
    assert m.metabase_options({'column_settings': {'["name","sum"]': {'number_style': 'currency', 'currency': 'XYZ'}}}, 'kpi', 'sum')[0]['number_format'] == {'prefix': 'XYZ '}
    assert m.metabase_options({'scalar.compact_primary_number': True}, 'scalar', 'sum')[0] == {'number_format': {'compact': True}}
    _, notes, _ = m.metabase_options({'column_settings': {'["name","sum"]': {'number_style': 'scientific', 'scale': 100}}}, 'kpi', 'sum')
    assert any('scientific' in n for n in notes) and any('scale' in n for n in notes)


def test_metabase_shows_no_value_labels_unless_asked_and_a_pie_keeps_its_palette():
    assert m.metabase_options({}, 'bar', 'count')[0] == {'show_values': False}
    assert m.metabase_options({}, 'pie', 'count')[0] == {}
    assert 'color' not in m.metabase_options({'series_settings': {'count': {'color': '#112233'}}}, 'pie', 'count')[0]
    assert 'color' not in m.metabase_options({'series_settings': {'count': {'color': 'red'}}}, 'bar', 'count')[0]               # only a real hex colour


def test_options_become_metabase_settings_that_read_back_the_same():
    options = {'show_values': True, 'color': '#112233', 'number_format': {'decimals': 2, 'prefix': '$', 'suffix': ' k', 'percent': True}}
    settings, notes = m.metabase_settings(options, 'sum')
    assert settings == {'graph.show_values': True, 'series_settings': {'sum': {'color': '#112233'}},
                        'column_settings': {json.dumps(['name', 'sum']): {'number_style': 'percent', 'decimals': 2, 'prefix': '$', 'suffix': ' k'}}} and notes == []
    back, _, _ = m.metabase_options(settings, 'bar', 'sum')
    assert back == options
    assert m.metabase_settings({}, 'sum') == ({}, [])


# ---- conditional formatting ----------------------------------------------------------------------------------------------
def test_metabase_single_rules_become_rules_and_colour_ranges_are_named():
    """The rules are written as Metabase's own baseline (a formatted products table) has them."""
    entries = [{'color': '#84BB4C', 'columns': ['PRICE'], 'highlight_row': False, 'operator': '>', 'type': 'single', 'value': 100},
               {'color': '#ED6E6E', 'columns': ['PRICE', 'RATING'], 'highlight_row': True, 'operator': '<', 'type': 'single', 'value': 20},
               {'colors': ['#ED6E6E', '#F9CF48', '#84BB4C'], 'columns': ['RATING'], 'type': 'range', 'min_type': None, 'max_type': None},
               {'color': '#111111', 'columns': ['STATUS'], 'operator': 'is-null', 'type': 'single', 'highlight_row': False},
               {'color': '#222222', 'columns': ['STATUS'], 'operator': 'does-not-contain', 'type': 'single', 'value': 'x'},
               {'color': 'red', 'columns': ['STATUS'], 'operator': '=', 'type': 'single', 'value': 'x'}]
    options, notes, used = m.metabase_options({'table.column_formatting': entries}, 'table', None)
    rules = options['conditional_formatting']
    assert rules[0] == {'column': 'PRICE', 'operator': '>', 'color': '#84bb4c', 'row': False, 'value': 100}
    assert [(r['column'], r['row']) for r in rules[1:3]] == [('PRICE', True), ('RATING', True)]               # one rule per column
    assert rules[3] == {'column': 'STATUS', 'operator': 'is_empty', 'color': '#111111', 'row': False} and len(rules) == 4
    assert used == {'table.column_formatting'}
    assert any('colour range on RATING' in n for n in notes) and any('does-not-contain' in n for n in notes) and any('(=)' in n for n in notes)


def test_a_measure_named_by_the_tool_is_renamed_to_the_column_the_table_shows():
    options, _, _ = m.metabase_options({'table.column_formatting': [{'type': 'single', 'columns': ['sum'], 'operator': '>', 'value': 5, 'color': '#112233'}]},
                                       'table', 'sum', 'sum_priority')
    assert options['conditional_formatting'][0]['column'] == 'sum_priority'
    back, _ = m.metabase_settings({'conditional_formatting': [dict(column='sum_priority', operator='>', value=5, color='#112233')]}, 'sum', 'sum_priority')
    assert back['table.column_formatting'][0]['columns'] == ['sum']
    assert m.measure_name({'function': 'sum', 'value': 'priority'}) == 'sum_priority' and m.measure_name({'function': 'count'}) == 'count' and m.measure_name(None) is None


def test_rules_become_metabase_table_formatting_and_what_it_cannot_say_is_named():
    rules = [dict(column='p', operator='>=', value=3, color='#112233', row=True), dict(column='s', operator='contains', value='open', color='#445566'),
             dict(column='s', operator='not_empty', color='#778899'), dict(column='p', operator='between', value=1, value2=2, color='#aabbcc')]
    settings, notes = m.metabase_settings({'conditional_formatting': rules}, None)
    entries = settings['table.column_formatting']
    assert entries[0] == {'type': 'single', 'columns': ['p'], 'operator': '>=', 'color': '#112233', 'highlight_row': True, 'value': 3}
    assert entries[1]['operator'] == 'contains' and entries[2] == {'type': 'single', 'columns': ['s'], 'operator': 'not-null', 'color': '#778899', 'highlight_row': False}
    assert len(entries) == 3 and any('between on p' in n for n in notes)
    back, _, _ = m.metabase_options(settings, 'table', None)
    assert [(r['column'], r['operator']) for r in back['conditional_formatting']] == [('p', '>='), ('s', 'contains'), ('s', 'not_empty')]


def test_superset_rules_in_and_out():
    entries = [{'column': 'priority', 'operator': '>', 'targetValue': 100, 'colorScheme': '#ACE1C4', 'toAllRow': False, 'toTextColor': False},
               {'column': 'SUM(qty)', 'operator': '<=x<=', 'targetValueLeft': 1, 'targetValueRight': 9, 'colorScheme': '#FFDDEE', 'toAllRow': True, 'toTextColor': True},
               {'column': 'priority', 'operator': '<x<', 'targetValueLeft': 1, 'targetValueRight': 9, 'colorScheme': '#FFFFFF'},
               {'column': 'priority', 'operator': '==', 'targetValue': 3, 'colorScheme': 'rgba(1,2,3,1)'}]
    options, notes, used = m.superset_options({'conditional_formatting': entries}, 'table', None, 'SUM(qty)', 'sum_qty')
    assert options['conditional_formatting'] == [
        {'column': 'priority', 'color': '#ace1c4', 'row': False, 'operator': '>', 'value': 100},
        {'column': 'sum_qty', 'color': '#ffddee', 'row': True, 'operator': 'between', 'value': 1, 'value2': 9}]          # the metric label became the column
    assert used == {'conditional_formatting'}
    assert any('colours the text' in n for n in notes) and any('"<x<"' in n for n in notes) and any('not a hex colour' in n for n in notes)
    params, out_notes = m.superset_params({'conditional_formatting': options['conditional_formatting'] + [dict(column='s', operator='contains', value='a', color='#112233')]},
                                          'table', 'SUM(qty)', None, 'sum_qty')
    assert params['conditional_formatting'][1] == {'column': 'SUM(qty)', 'colorScheme': '#ffddee', 'toAllRow': True, 'toTextColor': False,
                                                   'operator': '<=x<=', 'targetValueLeft': 1, 'targetValueRight': 9}
    assert len(params['conditional_formatting']) == 2 and any('compares text' in n for n in out_notes)
    assert 'conditional_formatting' not in m.superset_params({'conditional_formatting': options['conditional_formatting']}, 'bar', 'x', 'y')[0]
    assert any('applies to tables' in n for n in m.superset_params({'conditional_formatting': options['conditional_formatting']}, 'bar', 'x', 'y')[1])


def test_axis_titles_in_and_out_of_both_tools():
    o, _, used = m.superset_options({'x_axis_title': ' Tech ', 'y_axis_title': 'Orders'}, 'bar', 'x', 'y')
    assert o == {'x_title': 'Tech', 'y_title': 'Orders', 'show_values': False} and {'x_axis_title', 'y_axis_title'} <= used
    assert m.superset_params({'x_title': 'Tech', 'y_title': 'Orders'}, 'bar', 'y', 'x')[0]['y_axis_title'] == 'Orders'
    assert 'x_axis_title' not in m.superset_params({'x_title': 'Tech'}, 'pie', 'y', 'x')[0]
    o, _, used = m.metabase_options({'graph.x_axis.title_text': 'Tech', 'graph.y_axis.title_text': 'Orders'}, 'bar', 'count')
    assert o == {'x_title': 'Tech', 'y_title': 'Orders', 'show_values': False} and 'graph.y_axis.title_text' in used
    s, _ = m.metabase_settings({'x_title': 'Tech', 'y_title': 'Orders'}, 'count')
    assert s['graph.x_axis.title_text'] == 'Tech' and s['graph.y_axis.title_text'] == 'Orders'


def test_scale_and_goal_in_and_out_of_both_tools():
    o, _, used = m.superset_options({'y_axis_bounds': [0, 100]}, 'bar', 'x', 'y')
    assert o['y_min'] == 0 and o['y_max'] == 100 and 'y_axis_bounds' in used
    assert m.superset_options({'y_axis_bounds': [None, 50]}, 'bar', 'x', 'y')[0]['y_max'] == 50
    p, n = m.superset_params({'y_min': 5, 'goal': {'value': 9}}, 'bar', 'y', 'x')
    assert p['y_axis_bounds'] == [5, None] and any('goal line' in x for x in n)
    s, _ = m.metabase_settings({'y_min': 0, 'y_max': 10, 'goal': {'value': 7, 'label': 'T'}}, 'count')
    assert (s['graph.y_axis.auto_range'], s['graph.y_axis.min'], s['graph.y_axis.max'], s['graph.goal_value'], s['graph.goal_label']) == (False, 0, 10, 7, 'T')
    o, _, used = m.metabase_options(s, 'bar', 'count')
    assert (o['y_min'], o['y_max'], o['goal']) == (0, 10, {'value': 7, 'label': 'T'}) and 'graph.goal_value' in used
    assert 'y_min' not in m.metabase_options({'graph.y_axis.min': 3}, 'bar', 'count')[0]       # a bound is only taken when the range is manual
