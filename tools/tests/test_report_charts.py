"""The chart pictures of a report (docs/REPORTING.md RP-TPL-07, RP-D30): the common types are drawn, the rest say why not. Real PNGs, read back with PIL."""
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from PIL import Image  # noqa: E402

from pgadmin.cdeadmin.report_templates.charts import DRAWN, chart_for_block, draw_chart  # noqa: E402
from pgadmin.cdeadmin.report_templates.preview import SourceUnavailable  # noqa: E402

COLUMNS = ['month', 'sales', 'costs']
ROWS = [['Jan', '10', '4'], ['Feb', '25', '9'], ['Mar', '18', '12'], ['Apr', '30', '11']]


def picture(data):
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def coloured(image):
    return sum(1 for px in image.getdata() if px != (255, 255, 255))


@pytest.mark.parametrize('kind', ['bar', 'row', 'line', 'trend', 'area', 'pie', 'donut', 'scatter', 'bubble'])
def test_every_drawn_type_is_a_png_of_the_blocks_width_with_something_drawn(kind):
    mapping = {'x': 'sales', 'y': 'costs'} if kind in ('scatter', 'bubble') else {'x': 'month', 'y': 'sales'}
    image = picture(draw_chart(kind, COLUMNS, ROWS, mapping=mapping, title='Sales'))
    assert image.format == 'PNG' and image.size == (960, 499) and coloured(image) > 2000
    narrow = picture(draw_chart(kind, COLUMNS, ROWS, mapping=mapping, width_pct=50))
    assert narrow.size[0] == 480


def test_a_mapping_a_series_and_options_change_the_picture_and_a_single_number_is_drawn_big():
    plain = draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'})
    two = draw_chart('bar', COLUMNS, ROWS)                                                     # no mapping: every numeric column is a series
    coloured_bars = draw_chart('bar', COLUMNS, ROWS, mapping={'x': 'month', 'y': 'sales'}, options={'color': '#059669'})
    assert plain != two and plain != coloured_bars
    assert (5, 150, 105) in set(picture(coloured_bars).getdata())
    by_series = draw_chart('line', ['m', 'k', 'v'], [['a', 'x', '1'], ['b', 'x', '3'], ['a', 'y', '2'], ['b', 'y', '5']], mapping={'x': 'm', 'y': 'v', 'series': 'k'})
    assert picture(by_series).size[0] == 960
    kpi = picture(draw_chart('kpi', ['total'], [['1234.5']], options={'number_format': {'decimals': 1, 'prefix': '$'}}, title='Revenue'))
    assert coloured(kpi) > 500


def test_a_chart_that_cannot_be_drawn_says_why():
    for kind in ('heatmap', 'boxplot', 'treemap', 'funnel', 'histogram', 'table', 'pivot', 'timeline'):
        with pytest.raises(SourceUnavailable, match='not drawn in reports yet'):
            draw_chart(kind, COLUMNS, ROWS)
    for columns, rows, text in ((COLUMNS, [], 'no rows'), (['a'], [['x']], 'no numeric column'), (['a', 'b'], [['x', 'y']], 'no numeric column'),
                                (['a', 'b'], [['x', '0']], 'nothing to divide')):
        kind = 'pie' if 'divide' in text else 'bar'
        with pytest.raises(SourceUnavailable, match=text):
            draw_chart(kind, columns, rows)
    with pytest.raises(SourceUnavailable, match='no number'):
        draw_chart('kpi', ['v'], [['abc']])
    assert set(DRAWN) >= {'bar', 'line', 'pie', 'kpi'}


def test_many_categories_and_long_labels_are_cut_not_crashed_and_the_block_helper_reads_the_display():
    many = [['category number %d with a long name' % i, str(i)] for i in range(80)]
    assert picture(draw_chart('bar', ['c', 'v'], many)).format == 'PNG'
    display = {'chart_type': 'line', 'mapping': {'x': 'month', 'y': 'costs'}, 'title': 'Costs', 'options': {'x_title': 'Month'}}
    data = chart_for_block(display, COLUMNS, ROWS, {'width': 75})
    assert picture(data).size[0] == 720
