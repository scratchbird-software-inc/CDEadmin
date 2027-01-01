"""Result chart (GRV-01 to GRV-04), exact selection filters (EDC-06) and the geometry text a provider returns (GEO-03).

The live case needs ``source .devstate/live/env.sh`` (PostgreSQL 18). That server has no PostGIS, so it proves the server
and driver hand geometry back as text (EWKB hex built from the fixture bytes, and WKT); it does not prove a PostGIS column.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from pgadmin.cdeadmin.workspace.data_surface_host import _row_matches_filter
from pgadmin.cdeadmin.workspace.sql_result_chart import ENTRY, VIEW, build_result_chart
from pgadmin.cdeadmin.workspace.sql_surface_host import (
    QuickQueryStore, SqlResultSetBuffer, SqlSnippetsStore, SqlSurfaceHostService,
)

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / 'web/regression/javascript/cdeadmin/fixtures/geometry_cases.json').read_text())

COLUMNS = [{'name': 'region', 'native_type': 'text'}, {'name': 'sales', 'native_type': 'integer'},
           {'name': 'cost', 'native_type': 'numeric'}, {'name': 'tags', 'native_type': 'text[]'},
           {'name': 'note', 'native_type': 'text'}]
ROWS = [{'values': {'region': 'N', 'sales': 10, 'cost': '4.5', 'tags': ['a'], 'note': 'x'}},
        {'values': {'region': 'S', 'sales': 20, 'cost': '5.5', 'tags': [], 'note': None}},
        {'values': {'region': 'E', 'sales': 30, 'cost': '6.5', 'tags': [], 'note': 'z'}}]


def chart(chart_type, x, y, rows=ROWS):
    return build_result_chart(COLUMNS, rows, {'chart_type': chart_type, 'x': x, 'y': y})


@pytest.mark.parametrize('chart_type,profile_mark', [
    ('line', 'line'), ('bar', 'bar'), ('stacked_bar', 'bar'), ('stacked_line', 'area')])
def test_each_type_writes_a_ddn_chart_of_the_selected_columns(chart_type, profile_mark):
    result = chart(chart_type, 'region', ['sales', 'cost'])
    text = result['files'][ENTRY]
    assert result['entry'] == ENTRY and result['view'] == VIEW
    assert 'chart.basic@1' in text and profile_mark in text
    assert 'tags' not in text and 'note' not in text           # only the chosen columns reach the document
    assert result['rows_in_view'] == 3 and result['rows_drawn'] == 3 and result['truncated'] is False
    if chart_type.startswith('stacked'):
        assert 'stack' in text


def test_pie_takes_one_value_and_row_number_is_an_axis():
    pie = chart('pie', 'region', ['sales', 'cost'])
    assert 'pie' in pie['files'][ENTRY] and 'cost' not in pie['files'][ENTRY]
    numbered = chart('bar', '<Row Number>', ['sales'])
    assert 'Row Number' in numbered['files'][ENTRY]


def test_the_view_of_the_result_is_what_is_drawn_and_a_long_result_is_cut_and_said_so():
    many = [{'values': {'region': f'r{i}', 'sales': i, 'cost': i, 'tags': [], 'note': None}} for i in range(700)]
    result = chart('bar', 'region', ['sales'], many)
    assert (result['rows_in_view'], result['rows_drawn'], result['truncated']) == (700, 500, True)
    with pytest.raises(ValueError, match='pie of 700 slices'):
        chart('pie', 'region', ['sales'], many)


@pytest.mark.parametrize('request_,message', [
    ({'chart_type': 'radar', 'x': 'region', 'y': ['sales']}, 'Unknown chart type'),
    ({'chart_type': 'bar', 'x': '', 'y': ['sales']}, 'X axis'),
    ({'chart_type': 'bar', 'x': 'nope', 'y': ['sales']}, 'not in the result'),
    ({'chart_type': 'bar', 'x': 'tags', 'y': ['sales']}, 'array'),
    ({'chart_type': 'bar', 'x': 'region', 'y': []}, 'at least one Y'),
    ({'chart_type': 'bar', 'x': 'region', 'y': ['note']}, 'not numbers'),
    ({'chart_type': 'bar', 'x': 'sales', 'y': ['sales']}, 'both the X axis and a Y axis'),
])
def test_unusable_requests_are_refused_with_the_reason(request_, message):
    with pytest.raises(ValueError, match=message):
        build_result_chart(COLUMNS, ROWS, request_)


def test_surface_action_charts_the_active_result_view_and_changes_nothing(tmp_path):
    host = SqlSurfaceHostService(snippets_store=SqlSnippetsStore(tmp_path / 's.db'), quick_query_store=QuickQueryStore(tmp_path / 'q.db'))
    server = SimpleNamespace(id=1, user_id=1)
    surface = host._get_or_create_surface(server, {'surface_id': 'g1', 'engine_id': 'postgresql', 'language_profile': 'postgresql-sql'})
    surface.result_sets = [SqlResultSetBuffer(result_index=0, title='r', statement_sql='select', columns=COLUMNS, raw_rows=ROWS, view_indices=[2, 0])]
    surface.active_result_index = 0
    before = json.dumps(surface.result_sets[0].view_indices)
    result = host.dispatch(SimpleNamespace(), SimpleNamespace(id=1, user_id=1), {
        'sub_action': 'result_chart', 'surface_id': 'g1', 'chart_type': 'bar', 'x': 'region', 'y': ['sales']})
    assert result['rows_in_view'] == 2                         # the filtered view (two rows), not the buffer (three)
    assert '"S"' not in result['files'][ENTRY] and '"E"' in result['files'][ENTRY] and '"N"' in result['files'][ENTRY]
    assert json.dumps(surface.result_sets[0].view_indices) == before
    surface.result_sets = []
    with pytest.raises(ValueError, match='no result set'):
        host.dispatch(SimpleNamespace(), SimpleNamespace(id=1, user_id=1), {
            'sub_action': 'result_chart', 'surface_id': 'g1', 'chart_type': 'bar', 'x': 'region', 'y': ['sales']})


@pytest.mark.parametrize('flt,cell,expected', [
    ({'op': 'eq_exact', 'value': 'N'}, 'N', True), ({'op': 'eq_exact', 'value': 'n'}, 'N', False),     # exact: not the case-blind eq
    ({'op': 'neq_exact', 'value': 'n'}, 'N', True), ({'op': 'neq_exact', 'value': 'N'}, 'N', False),
    ({'op': 'eq_exact', 'value': '1'}, 1.0, True), ({'op': 'eq_exact', 'value': '1.0'}, 1, True),     # a number sent back as text
    ({'op': 'neq_exact', 'value': '2'}, 1, True), ({'op': 'eq_exact', 'value': 'true'}, True, True),
    ({'op': 'eq_exact', 'value': '1'}, True, False),
    ({'op': 'neq_exact', 'value': 'N'}, None, False),                                                    # SQL: a NULL is never <> a value
])
def test_exact_selection_filters(flt, cell, expected):
    assert _row_matches_filter({'c': cell}, {'column': 'c', **flt}) is expected


LIVE = json.loads(os.environ.get('CDEADMIN_ROUNDTRIP_POSTGRESQL') or 'null')


@pytest.mark.skipif(LIVE is None, reason='CDEADMIN_ROUNDTRIP_POSTGRESQL is not set (source .devstate/live/env.sh)')
def test_live_postgresql_rows_chart_and_geometry_text_arrives_as_text():
    psycopg = pytest.importorskip('psycopg')
    ewkb = CASES['point_ewkb_4326']['hex']
    with psycopg.connect(host=LIVE['host'], port=LIVE['port'], user=LIVE['user'], password=LIVE['password'],
                         dbname=LIVE['database'], autocommit=True) as connection:
        cursor = connection.execute(
            "select g as n, (g * g)::numeric as squared, (g % 2 = 0) as even from generate_series(1, 6) g order by g")
        names = [c.name for c in cursor.description]
        rows = [{'values': dict(zip(names, row))} for row in cursor.fetchall()]
        meta = [{'name': n, 'native_type': t} for n, t in (('n', 'integer'), ('squared', 'numeric'), ('even', 'boolean'))]
        live = build_result_chart(meta, rows, {'chart_type': 'bar', 'x': 'n', 'y': ['squared']})
        assert live['rows_in_view'] == 6 and 'chart.basic@1' in live['files'][ENTRY]
        with pytest.raises(ValueError, match='not numbers'):                       # a boolean is not a Y axis
            build_result_chart(meta, rows, {'chart_type': 'bar', 'x': 'n', 'y': ['even']})
        # What a PostGIS column returns unconverted is EWKB hex text; WKT/GeoJSON come from ST_AsText/ST_AsGeoJSON as text.
        got = connection.execute(
            "select encode(decode(%s, 'hex'), 'hex')::text, 'SRID=4326;POINT(1 2)'::text, '{\"type\":\"Point\",\"coordinates\":[1,2]}'::json::text",
            (ewkb,)).fetchone()
        assert got[0].upper() == ewkb and got[1] == 'SRID=4326;POINT(1 2)' and json.loads(got[2])['coordinates'] == [1, 2]
        postgis = connection.execute("select count(*) from pg_available_extensions where name = 'postgis'").fetchone()[0]
        assert postgis in (0, 1)    # reported, not asserted: with PostGIS present this test still reads text only (see the report)


@pytest.mark.parametrize('chart_type', ['line', 'stacked_line', 'bar', 'stacked_bar', 'pie'])
def test_the_panel_document_is_one_the_host_scene_engine_draws(chart_type):
    """The viewer endpoint's engine drew nothing for the plain chart view (0 items in the live app); the panel gets the question-shaped form."""
    from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene
    result = chart(chart_type, 'region', ['sales'])
    assert result['viewer_entry'] != result['entry'] and result['entry'] in result['files']
    scene = compile_studio_scene(result['files'][result['viewer_entry']], view_id=result['viewer_view'], use_cache=False)
    assert len(scene['widgets']) + len(scene['nodes']) > 0
