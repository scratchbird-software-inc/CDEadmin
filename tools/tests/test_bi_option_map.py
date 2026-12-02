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
