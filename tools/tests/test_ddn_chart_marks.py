"""The cartesian and arc marks of ``chart.py`` (bar, top-k, point, line, area, pie, donut, gauge, funnel, radar, parallel coordinates, candlestick, trend, error bars)
and the number and text rules every data mark shares.

DDN has no conformance case for these marks. The expectations below are the differences found by running DDN's ``data-charts.ts`` unchanged (with a mock record
source, under Node 22) beside ``chart.draw_chart`` on several thousand random and targeted inputs; each one is a rule of that code."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import chart, datascene, statistics  # noqa: E402

BOUNDS = {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 590.0}


class Scene(datascene.DataScene):
    def __init__(self, rows, settings, bounds=BOUNDS):
        super().__init__(settings, {}, [], bounds)
        self.rows = [datascene.Datum(r, 's%d' % i, i, ['s%d' % i]) for i, r in enumerate(rows)]

    def data(self):
        return self.rows


def draw(rows, **settings):
    scene = Scene(rows, {'x': 'x', 'y': 'y', **settings})
    scene.authored = dict(settings)
    chart.draw_chart(scene, 'chart.basic@1')
    scene.finish()
    return scene


def messages(scene):
    return [d['message'] for d in scene.diagnostics]


def names(scene):
    return [e['name'] for e in scene.entries]


class NumberTextTests(unittest.TestCase):
    def test_number_label_is_number_to_precision_five(self):
        label = datascene.number_label
        self.assertEqual(label(12345.6), '12346')
        self.assertEqual(label(12344.5), '12345')                       # a tie rounds away from zero
        self.assertEqual(label(-1.1102230246251565e-16), '-1.1102e-16')  # JavaScript writes an exponent below 1e-6
        self.assertEqual(label(0.000012345678), '0.000012346')
        self.assertEqual(label(1e21), '1e+21')
        self.assertEqual(label(-0.0), '0')

    def test_grouped_is_to_locale_string(self):
        grouped = datascene.grouped
        self.assertEqual(grouped(1.0005), '1.001')                       # rounds the shortest digits, not the binary value
        self.assertEqual(grouped(999.9995), '1,000')
        self.assertEqual(grouped(1e21), '1,000,000,000,000,000,000,000')
        self.assertEqual(grouped(-0.0004), '-0')
        self.assertEqual(grouped(123456789.123456), '123,456,789.123')

    def test_sums_are_left_to_right(self):
        self.assertEqual(datascene.total([7.77, 1.0005, 7.77]), 7.77 + 1.0005 + 7.77)
        self.assertEqual(datascene.number_label(datascene.total([0.1] * 10)), '1')
        self.assertEqual(statistics._sum([7.77, 1.0005, 7.77]), 7.77 + 1.0005 + 7.77)

    def test_axis_dates_truncate_toward_zero_and_keep_four_digit_years(self):
        self.assertEqual(chart.date_label(-0.5), '1970-01-01')
        self.assertEqual(chart.date_label(chart.numeric_date('0998-12-30')), '0998-12-30')

    def test_funnel_caption_sums_like_javascript(self):
        s = draw([{'x': 'A', 'y': 7.77}, {'x': 'B', 'y': 1.0005}, {'x': 'C', 'y': 7.77}], mark='funnel')
        self.assertEqual(s.entries[-1]['description'], 'Stage widths encode values; 3 stages; total 16.541.')


class OptionRuleTests(unittest.TestCase):
    def test_options_a_mark_does_not_admit(self):
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}], mark='donut', series='s')
        self.assertIn('Option series does not apply to donut', messages(s))
        s = draw([{'x': 'a', 'y': 1}], mark='gauge', k=3)
        self.assertIn('Option k does not apply to gauge', messages(s))

    def test_unknown_mark(self):
        self.assertEqual(chart.chart_option_errors('chart.basic@1', {'mark': 'zigzag'})[0], 'No chart operation is registered for zigzag')

    def test_transform_operations_admit_only_their_fields(self):
        errors = chart.chart_option_errors('chart.quality@1', {'transform': 'waterfall', 'step': 's', 'bins': [1, 2], 'aggregate': 'sum'})
        self.assertEqual(errors, ['Option bins does not apply to bar', 'Option aggregate does not apply to bar'])

    def test_extrusion_depth_rule(self):
        self.assertEqual(chart.chart_option_errors('chart.basic@1', {'mark': 'bar', 'iso': True, 'depth': 3000}),
                         ['Chart extrusion depth must be a channel name or a finite number between 0 and 2000'])
        self.assertEqual(chart.chart_option_errors('chart.basic@1', {'mark': 'bar', 'iso': True, 'depth': 'd'}), [])

    def test_boxplot_transform_restrictions(self):
        rows = [{'x': 'a', 'y': 1}, {'x': 'a', 'y': 2}, {'x': 'a', 'y': 4}]
        s = draw(rows, mark='boxplot', transform='boxplot', whiskers=2, quartiles='zz', series='s')
        self.assertIn('Boxplot transform requires boxplot mark, linear quartiles and iqr/1.5 or minmax whiskers.', messages(s))
        self.assertIn('Boxplot transform does not admit authored series.', messages(s))
        s = draw(rows, mark='boxplot', transform='boxplot', whiskers=1.5)
        self.assertEqual(messages(s), [])

    def test_extrusion_depth_per_record_and_caption(self):
        s = draw([{'x': 'a', 'y': 1, 'd': 5}, {'x': 'b', 'y': 2, 'd': -1}, {'x': 'c', 'y': 2, 'd': 'z'}], mark='bar', iso=True, depth='d')
        self.assertEqual(messages(s).count('Every extrusion depth must be finite and between 0 and 2000'), 2)
        s = draw([{'x': 'a', 'y': 1, 'd': 5}], mark='bar', iso=True, depth='d')
        self.assertEqual(s.entries[-1]['name'], 'Chart explanation')
        self.assertEqual(s.entries[-1]['description'], 'Top faces preserve the value scale; depth is a presentation setting.')
        self.assertEqual(s.extrusion_depths, {1: 5})


class MarkRuleTests(unittest.TestCase):
    def test_top_k_uses_ten_when_k_is_not_a_number(self):
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}], mark='topk', k='a')
        self.assertNotIn('Top-k requires k in 1..100.', messages(s))
        self.assertEqual(s.entries[1]['description'], 'Top 10 categories by value; remaining values grouped as Others.')

    def test_top_k_accepts_an_integral_float(self):
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}, {'x': 'c', 'y': 3}], mark='topk', k=2.0)
        self.assertEqual([n for n in names(s) if ':' in n], ['c: 3', 'b: 2', 'Others: 1'])

    def test_trend_failures_read_like_string_of_error(self):
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}], mark='line', trend={'method': 'linear'})
        self.assertEqual(messages(s), ['Error: Trend requires numeric x.'])
        s = draw([{'x': 1, 'y': 1}, {'x': 2, 'y': 2}], mark='line', x_type='number', trend={'method': 'bogus'})
        self.assertEqual(messages(s), ['Error: Trend method must be linear or loess.'])

    def test_axis_title_is_the_unit_even_when_empty(self):
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}], mark='bar', unit='')
        axes = next(e for e in s.entries if e['name'] == 'Chart axes')
        self.assertEqual(axes['primitives'][0]['runs'][0]['text'], '')
        s = draw([{'x': 'a', 'y': 1}, {'x': 'b', 'y': 2}], mark='bar')
        self.assertEqual(next(e for e in s.entries if e['name'] == 'Chart axes')['primitives'][0]['runs'][0]['text'], 'y')

    def test_histogram_normalize_true_is_drawn_as_the_reference_names_it(self):
        s = draw([{'x': float(v)} for v in range(1, 9)], mark='histogram', y=None, normalize=True)
        axes = next(e for e in s.entries if e['name'] == 'Chart axes')
        self.assertEqual(axes['primitives'][0]['runs'][0]['text'], 'count')
        self.assertIn('true.', s.entries[-1]['description'])


class SceneRuleTests(unittest.TestCase):
    def test_add_rejects_negative_extent_and_non_finite_geometry(self):
        s = datascene.DataScene({}, {}, [], BOUNDS)
        s.add('negative', {'x': 0, 'y': 0, 'width': -1, 'height': 5}, [])
        s.add('primitive', {'x': 0, 'y': 0, 'width': 5, 'height': 5}, [datascene.box({'x': 0, 'y': 0, 'width': 1, 'height': -2})])
        s.add('nan', {'x': 0, 'y': 0, 'width': float('nan'), 'height': 5}, [])
        s.add('fine', {'x': 0, 'y': 0, 'width': 0, 'height': 0}, [])
        self.assertEqual([e['name'] for e in s.entries], ['fine'])
        self.assertEqual([d['code'] for d in s.diagnostics], ['DDN-PROJECTION-RANGE'] * 3)


if __name__ == '__main__':
    unittest.main()
