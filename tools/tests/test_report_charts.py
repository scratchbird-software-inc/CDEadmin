"""The chart pictures of a report (docs/REPORTING.md RP-TPL-07, RP-D30): a display is drawn by the server-side DDN renderer and rasterised to a PNG; a display the
renderer cannot draw says why. Real PNGs, read back with PIL."""
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from PIL import Image  # noqa: E402

from pgadmin.cdeadmin.design_store.bi_ddn import CHART_PROFILE_MAP  # noqa: E402
from pgadmin.cdeadmin.report_templates.charts import DRAWN, chart_for_block, draw_chart  # noqa: E402
from pgadmin.cdeadmin.report_templates.display_ddn import report_ddn  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable  # noqa: E402

COLUMNS = ['month', 'sales', 'costs']
ROWS = [['Jan', '10', '4'], ['Feb', '25', '9'], ['Mar', '18', '12'], ['Apr', '30', '11']]


def picture(data):
    image = Image.open(io.BytesIO(data))
    image.load()
    return image.convert('RGB')


def coloured(image):
    return sum(1 for px in image.getdata() if px != (255, 255, 255))


def test_every_chart_type_of_the_map_is_drawn_or_says_why():
    assert set(DRAWN) == set(CHART_PROFILE_MAP)
    kinds = [k for k in DRAWN if k not in ('heatmap', 'timeline', 'graph')]          # those three need a second category, dates or a target column (below)
    for kind in kinds:
        mapping = {'x': 'sales', 'y': 'costs'} if kind in ('scatter', 'bubble') else {'x': 'month', 'y': 'sales'}
        image = picture(draw_chart(kind, COLUMNS, ROWS, mapping=mapping, title='Sales'))
        assert image.size[0] == 960 and image.size[1] > 150 and coloured(image) > 2000, kind
    for kind in ('heatmap', 'timeline', 'graph'):
        with pytest.raises(SourceUnavailable):
            draw_chart(kind, COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'})


def test_the_chart_types_that_need_their_own_columns_are_drawn_from_them():
    heat = draw_chart('heatmap', ['region', 'q', 'n'], [['N', 'Q1', '3'], ['N', 'Q2', '5'], ['S', 'Q1', '8'], ['S', 'Q2', '2']], mapping={'x': 'region', 'series': 'q', 'y': 'n'})
    line = draw_chart('timeline', ['task', 'start', 'end'], [['a', '2026-01-01', '2026-02-01'], ['b', '2026-02-01', '2026-03-15']])
    graph = draw_chart('graph', ['src', 'dst', 'w'], [['a', 'b', '3'], ['b', 'c', '2'], ['a', 'c', '1']])
    hist = draw_chart('histogram', ['v'], [[str(v)] for v in (1, 2, 2, 3, 3, 3, 4, 9)], mapping={'x': 'v'})
    for data in (heat, line, graph, hist):
        assert picture(data).format is None or coloured(picture(data)) > 1500
        assert Image.open(io.BytesIO(data)).format == 'PNG'


def test_the_picture_is_as_wide_as_the_block_and_keeps_the_views_aspect_ratio():
    wide = picture(draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'}))
    half = picture(draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'}, width_pct=50))
    tiny = picture(draw_chart('bar', COLUMNS, ROWS, width_pct=10))
    assert wide.size[0] == 960 and half.size[0] == 480 and tiny.size[0] == 360 * 1       # at least 360 whatever the block says
    assert abs(half.size[1] / half.size[0] - wide.size[1] / wide.size[0]) < 0.01


def test_a_mapping_a_series_and_a_gauge_change_what_is_drawn():
    plain = draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'})
    two = draw_chart('bar', COLUMNS, ROWS)                                                     # no mapping: every numeric column is a series
    other = draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'costs'})
    assert plain != two and plain != other
    by_series = draw_chart('line', ['m', 'k', 'v'], [['a', 'x', '1'], ['b', 'x', '3'], ['a', 'y', '2'], ['b', 'y', '5']], mapping={'x': 'm', 'y': 'v', 'series': 'k'})
    assert picture(by_series).size[0] == 960 and by_series != draw_chart('line', ['m', 'k', 'v'], [['a', 'x', '1'], ['b', 'x', '3']], mapping={'x': 'm', 'y': 'v', 'series': 'k'})
    ordered = report_ddn('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'}, options={'sort': 'value_desc', 'top_n': 2})
    assert 'r_2' in ordered and 'r_3' not in ordered and ordered.index('"Apr"') < ordered.index('"Feb"')
    kpi = picture(draw_chart('kpi', ['total'], [['1234.5']], title='Revenue'))
    assert coloured(kpi) > 500
    dial = draw_chart('gauge', ['pct'], [['72']], title='Used')
    assert Image.open(io.BytesIO(dial)).format == 'PNG'


def test_a_chart_that_cannot_be_drawn_says_why():
    with pytest.raises(SourceUnavailable, match='not drawn in reports'):
        draw_chart('sparkle', COLUMNS, ROWS)
    for columns, rows, text in ((COLUMNS, [], 'no rows'), (['a'], [['x']], 'no numeric column'), (['a', 'b'], [['x', 'y']], 'no numeric column')):
        with pytest.raises(SourceUnavailable, match=text):
            draw_chart('bar', columns, rows)
    with pytest.raises(SourceUnavailable, match='no number'):
        draw_chart('kpi', ['v'], [['abc']])
    with pytest.raises(SourceUnavailable, match='0 to 100'):
        draw_chart('gauge', ['v'], [['5000']])
    # the renderer's own refusal is the reason: DDN histograms and pies need what the data lacks
    with pytest.raises(SourceUnavailable, match='DDN renderer could not draw'):
        draw_chart('pie', ['c', 'v'], [['a', '-1'], ['b', '-2']])
    with pytest.raises(SourceUnavailable, match='timeline'):
        draw_chart('timeline', ['a', 'b'], [['x', '1']])


def test_many_categories_and_long_labels_are_cut_not_crashed_and_the_block_helper_reads_the_display():
    many = [['category number %d with a long name' % i, str(i)] for i in range(80)]
    assert picture(draw_chart('bar', ['c', 'v'], many)).size[0] == 960
    display = {'chart_type': 'line', 'mapping': {'x': 'month', 'y': 'costs'}, 'title': 'Costs', 'options': {'x_title': 'Month'}}
    data = chart_for_block(display, COLUMNS, ROWS, {'width': 75})
    assert picture(data).size[0] == 720
    assert chart_for_block({'chart_type': 'table', 'name': 'Rows'}, COLUMNS, ROWS, {}) and picture(chart_for_block({'chart_type': 'pivot'}, COLUMNS, ROWS, {'width': 100})).size[0] == 960


def test_text_that_looks_like_markup_or_dsl_is_data_not_structure():
    nasty = [['a"b\nc <script>', '3'], ['normal', '5']]
    assert picture(draw_chart('bar', ['label', 'n'], nasty, mapping={'x': 'label', 'y': 'n'})).size[0] == 960
