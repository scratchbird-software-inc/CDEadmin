"""The sample marks (histogram, density, qq, quantiledot) and the quality transforms (histogram, pareto, waterfall) of the chart profiles.

The expectations are computed by hand from DDN's rules: bin edges are equal-width and inclusive on the left, R-7 quantiles, Silverman bandwidth,
the 0..5 tick grid of the axes, and a plot rectangle of 800 x 468 at (96, 108) (the quality transforms use 786 x 468 at (84, 108))."""
from __future__ import annotations

import json
import math
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'web'))

from pgadmin.cdeadmin.ddn_render import chart_quality, chart_samples, scene as scene_module   # noqa: E402

SAMPLE = [1, 2, 2, 3, 3, 3, 4, 4, 5, 9]
X = 'metadata.x_record.v'


def document(rows, options, profile='chart.basic@1'):
    out = ['version ddn-next-1', '']
    for number, row in enumerate(rows, 1):
        out += ['element "c::r%d" as "record"' % number, '    with', '        id "c::r%d"' % number, '        metadata', '            x_record']
        out += ['                %s %s' % (key, json.dumps(value)) for key, value in row.items()]
        out.append('')
    ids = ['c::r%d' % n for n in range(1, len(rows) + 1)]
    out += ['view "view" as "%s"' % profile, '    with', '        id "view"', '        title "t"', '        selection', '            include']
    for ident in ids:
        out += ['                item', '                    id "%s"' % ident]
    out += ['        projection', '            options', '                records']
    for ident in ids:
        out += ['                    item', '                        id "%s"' % ident]

    def write(indent, values):
        for key, value in values.items():
            if isinstance(value, dict):
                out.append('%s%s' % (indent, key))
                write(indent + '    ', value)
            elif isinstance(value, list):
                out.append('%s%s' % (indent, key))
                out.extend('%s    item %s' % (indent, json.dumps(entry)) for entry in value)
            else:
                out.append('%s%s %s' % (indent, key, json.dumps(value)))
    write('                ', options)
    out += ['        background', '            color "#ffffff"']
    return '\n'.join(out) + '\n'


def build(rows, options, profile='chart.basic@1'):
    result = scene_module.build_scene(document(rows, options, profile))
    return result['items'][1:], result['diagnostics']          # the first item is the view's frame


def texts(item):
    return [run['text'] for p in item['primitives'] if p['kind'] == 'text' for run in p['runs']]


def paths(item):
    return [p['d'] for p in item['primitives'] if p['kind'] == 'path']


def rounded(bounds):
    return {k: round(v, 3) for k, v in bounds.items()}


def samples(values, **options):
    return build([{'v': v} for v in values], {'x': X, **options})


def messages(diagnostics):
    return [d['message'] for d in diagnostics if 'message' in d]


class Histogram(unittest.TestCase):
    def test_equal_width_bins_left_inclusive(self):
        items, diagnostics = samples(SAMPLE, mark='histogram', bin_count=5)
        self.assertEqual(messages(diagnostics), [])
        axes, bars, caption = items[0], items[1:-1], items[-1]
        # edges 1, 2.6, 4.2, 5.8, 7.4, 9 -> counts 3, 5, 1, 0, 1 (the last bin includes 9); the empty bin belongs to the view
        self.assertEqual([b['target'] for b in bars], ['c::r1', 'c::r4', 'c::r9', 'view', 'c::r10'])
        self.assertEqual([round(b['bounds']['height'], 3) for b in bars], [280.8, 468.0, 93.6, 0.0, 93.6])
        self.assertEqual([round(b['bounds']['x'], 3) for b in bars], [96.0, 256.0, 416.0, 576.0, 736.0])
        self.assertEqual({round(b['bounds']['width'], 3) for b in bars}, {159.0})                 # 160 less 10 % capped at 1
        self.assertEqual(bars[0]['primitives'][0]['paint']['fill'], '#337DB7')
        self.assertEqual(texts(axes), ['count', '0', '1', '2', '3', '4', '5', '1', '2.6', '4.2', '5.8', '7.4', '9', 'v'])
        self.assertEqual(texts(caption), ['n=10; 5 equal-width bins; left inclusive, right exclusive except final bin; count.'])

    def test_automatic_bin_count_is_the_square_root_rule(self):
        items, _ = samples(SAMPLE, mark='histogram')
        self.assertIn('n=10; 5 equal-width bins;', texts(items[-1])[0])           # ceil(sqrt(10)) = 4, at least 5

    def test_declared_domain_clip_and_probability(self):
        items, diagnostics = samples(SAMPLE, mark='histogram', bins={'count': 4, 'min': 0, 'max': 8}, outside='clip', normalize='probability')
        self.assertEqual(messages(diagnostics), [])
        # edges 0, 2, 4, 6, 8: 1 | 2 2 3 3 3 | 4 4 5 | 9 clipped to 8 -> 1, 5, 3, 1 of 10 samples
        self.assertEqual([round(b['bounds']['height'], 3) for b in items[1:-1]], [93.6, 468.0, 280.8, 93.6])
        self.assertIn('probability.', texts(items[-1])[0])

    def test_refusals(self):
        _, diagnostics = samples(SAMPLE, mark='histogram', bins={'count': 4, 'min': 0, 'max': 8})
        self.assertIn('A sample is outside the declared histogram domain.', messages(diagnostics))
        _, diagnostics = samples(SAMPLE, mark='histogram', bins=[0, 5, 10])
        self.assertIn('Direct histogram uses equal-width bins; explicit boundaries belong to the histogram transform.', messages(diagnostics))
        _, diagnostics = samples(SAMPLE, mark='histogram', bins={'count': 4}, bin_count=6)
        self.assertIn('Explicit bins and bin_count disagree.', messages(diagnostics))
        _, diagnostics = samples([3], mark='histogram')
        self.assertIn('histogram requires at least two observations.', messages(diagnostics))
        _, diagnostics = samples(SAMPLE, mark='histogram', bin_count=1)
        self.assertIn('Histogram needs data and 2..100 bins.', messages(diagnostics))


class Density(unittest.TestCase):
    def test_gaussian_estimate(self):
        items, diagnostics = samples(SAMPLE, mark='density')
        self.assertEqual(messages(diagnostics), [])
        axes, curve, caption = items
        mean = sum(SAMPLE) / 10
        bandwidth = 1.06 * math.sqrt(sum((v - mean) ** 2 for v in SAMPLE) / 10) * 10 ** -0.2
        self.assertAlmostEqual(bandwidth, 1.40927, places=4)
        self.assertEqual(texts(axes)[0], 'Density')
        self.assertEqual(curve['target'], 'c::r1')
        shape = curve['primitives'][0]
        self.assertEqual(shape['paint']['fill'], '#337DB7')
        self.assertEqual(shape['paint']['fill-opacity'], 0.18)
        self.assertEqual(shape['d'].count('L'), 81 + 2 - 1)                       # 81 evaluation points and the two baseline corners
        self.assertTrue(shape['d'].startswith('M96,'))
        self.assertTrue(shape['d'].endswith('L896,576L96,576Z'))
        self.assertEqual(texts(caption), ['Gaussian KDE; n=10; bandwidth 1.4093; area under curve ≈ 1.'])
        self.assertEqual([t for t in texts(axes) if t.startswith('-')], [chart_samples.number_label(1 - 3 * bandwidth)])

    def test_zero_variance_is_unknown(self):
        _, diagnostics = samples([2, 2, 2], mark='density')
        self.assertIn('KDE is UNKNOWN for zero-variance samples.', messages(diagnostics))
        self.assertIn('DDN-PJ132', [d['code'] for d in diagnostics])


class QuantileComparison(unittest.TestCase):
    Z95 = 1.6448536269514722
    Z75 = 0.6744897501960817

    def test_normal_qq(self):
        items, diagnostics = samples(SAMPLE, mark='qq', unit='kg')
        self.assertEqual(messages(diagnostics), [])
        title, dots, reference, caption = items[1], items[2:12], items[12], items[13]
        self.assertEqual(texts(title), ['Theoretical normal quantiles'])
        self.assertEqual([d['target'] for d in dots], ['c::r%d' % n for n in range(1, 11)])
        # the lowest sample sits at the left bottom corner of the plot, the highest at the right top corner
        self.assertEqual(dots[0]['bounds'], {'x': 92.0, 'y': 572.0, 'width': 8, 'height': 8})
        self.assertEqual(dots[-1]['bounds'], {'x': 892.0, 'y': 104.0, 'width': 8, 'height': 8})
        self.assertEqual(dots[1]['bounds']['y'], 513.5)                           # sample 2: (2 - 1) / 8 of the height above the bottom
        # quartiles 2.25 and 4 -> slope 1.75 / (2 * 0.67449), intercept 3.125
        slope = 1.75 / (2 * self.Z75)
        start, end = paths(reference)[0][1:].split('L')
        # at the low end the line is below the smallest sample, so it stops at the bottom of the plot
        self.assertLess(3.125 - slope * self.Z95, 1)
        self.assertAlmostEqual(float(start.split(',')[1]), 576, delta=0.01)
        self.assertGreater(float(start.split(',')[0]), 96)
        self.assertAlmostEqual(float(end.split(',')[1]), 576 - (3.125 + slope * self.Z95 - 1) / 8 * 468, delta=0.01)
        self.assertEqual(reference['primitives'][0]['paint']['stroke-dasharray'], '5 3')
        self.assertEqual(texts(caption), ['Normal Q–Q: theoretical normal quantiles against sample (kg); quartile reference line; n=10.'])

    def test_refusals(self):
        _, diagnostics = samples([4, 4, 4], mark='qq')
        self.assertIn('Normal QQ comparison is UNKNOWN for zero-variance samples.', messages(diagnostics))
        _, diagnostics = samples([4], mark='qq')
        self.assertIn('qq requires at least two observations.', messages(diagnostics))


class QuantileDots(unittest.TestCase):
    def test_lanes_and_sources(self):
        items, diagnostics = samples(SAMPLE, mark='quantiledot')
        self.assertEqual(messages(diagnostics), [])
        axis, caption, dots = items[0], items[1], items[2:]
        self.assertEqual(texts(axis), ['1', '3', '5', '7', '9', '10 quantiles of v'])
        self.assertEqual(texts(caption), ['10 equal-probability quantiles; vertical displacement avoids overlap and has no quantitative meaning.'])
        self.assertEqual(len(dots), 10)
        self.assertEqual(dots[0]['bounds'], {'x': 134.0, 'y': 562.0, 'width': 14, 'height': 14})     # R-7 value 1.45 at 96 + 800 * 0.45 / 8
        # quantiles 4, 5 and 6 all equal 3 (x = 296) and stack in lanes of 16.8
        self.assertEqual([d['bounds']['x'] for d in dots[3:6]], [289.0, 289.0, 289.0])
        self.assertEqual([d['bounds']['y'] for d in dots[3:6]], [562.0, 545.2, 528.4])
        self.assertEqual([d['target'] for d in dots[3:6]], ['c::r4', 'c::r5', 'c::r5'])

    def test_unit_names_the_axis(self):
        items, _ = samples(SAMPLE, mark='quantiledot', unit='cm')
        self.assertEqual(texts(items[0])[-1], '10 quantiles of cm')
        self.assertIn('; cm; vertical displacement', texts(items[1])[0])


def quality(rows, **options):
    return build(rows, {'mark': 'bar', 'x': 'metadata.x_record.c', 'y': 'metadata.x_record.m', **options}, 'chart.quality@1')


class QualityHistogram(unittest.TestCase):
    BASE = {'mark': 'bar', 'transform': 'histogram', 'y': 'metadata.x_record.m'}

    def test_explicit_boundaries(self):
        items, diagnostics = build([{'m': v} for v in (1, 2, 2)], {**self.BASE, 'bins': [0, 2, 10]}, 'chart.quality@1')
        self.assertEqual(messages(diagnostics), [])
        axes, first, second, caption = items
        self.assertEqual(texts(axes), ['m', '0', '0', '0.4', '2', '0.8', '4', '1.2', '6', '1.6', '8', '2', '10'])
        # [0, 2) holds 1, [2, 10] holds 2 (an exact boundary belongs to the upper bin)
        self.assertEqual((first['target'], second['target']), ('c::r1', 'c::r2'))
        self.assertEqual(rounded(first['bounds']), {'x': 96.0, 'y': 342.0, 'width': 153.6, 'height': 234.0})
        self.assertEqual(rounded(second['bounds']), {'x': 256.0, 'y': 108.0, 'width': 614.4, 'height': 468.0})
        self.assertEqual(texts(caption), ['Explicit bins; left inclusive, right exclusive except final upper boundary; count'])

    def test_refusals(self):
        rows = [{'m': v} for v in (1, 2, 12)]
        _, diagnostics = build(rows, {**self.BASE, 'bins': [0, 2, 10]}, 'chart.quality@1')
        self.assertIn('A sample is outside the declared histogram boundaries.', messages(diagnostics))
        _, diagnostics = build(rows, self.BASE, 'chart.quality@1')
        self.assertIn('Histogram transform requires explicit bin boundaries.', messages(diagnostics))
        _, diagnostics = build(rows, {**self.BASE, 'bins': [0, 20], 'step': 5}, 'chart.quality@1')
        self.assertIn('Explicit boundaries cannot also declare a bin step/count.', messages(diagnostics))
        _, diagnostics = build(rows, {**self.BASE, 'bins': [0, 5, 5]}, 'chart.quality@1')
        self.assertIn('Histogram needs 2..101 finite, strictly increasing bin boundaries.', messages(diagnostics))
        _, diagnostics = build(rows, {**self.BASE, 'mark': 'line', 'bins': [0, 20]}, 'chart.quality@1')
        self.assertIn('histogram requires the bar mark.', messages(diagnostics))

    def test_boundary_histogram_policies(self):
        bins = chart_quality.boundary_histogram([-1, 0, 5, 20], [0, 5, 10], 'density', 'clip')
        self.assertEqual([b.count for b in bins], [2, 2])                         # -1 clips to 0 (first bin), 20 clips to 10 (the last bin includes its upper end)
        self.assertAlmostEqual(bins[0].value, 2 / 4 / 5)
        self.assertEqual([b.count for b in chart_quality.boundary_histogram([-1, 0, 5], [0, 5, 10], 'count', 'drop')], [1, 1])


class QualityPareto(unittest.TestCase):
    ROWS = [{'c': 'A', 'm': 5}, {'c': 'B', 'm': 20}, {'c': 'A', 'm': 10}, {'c': 'C', 'm': 5}]

    def test_descending_with_cumulative_line(self):
        items, diagnostics = quality(self.ROWS, transform='pareto')
        self.assertEqual(messages(diagnostics), [])
        axes, b_bar, b_dot, a_bar, a_dot, c_bar, c_dot, line, caption = items
        self.assertEqual(texts(axes)[-3:], ['B', 'A', 'C'])
        self.assertEqual([i['target'] for i in (b_bar, a_bar, c_bar)], ['c::r2', 'c::r1', 'c::r4'])     # A merges r1 and r3 and keeps the first source
        self.assertEqual(rounded(b_bar['bounds']), {'x': 122.667, 'y': 108.0, 'width': 213.333, 'height': 468.0})
        self.assertEqual(rounded(a_bar['bounds']), {'x': 389.333, 'y': 225.0, 'width': 213.333, 'height': 351.0})
        self.assertEqual(rounded(c_bar['bounds']), {'x': 656.0, 'y': 459.0, 'width': 213.333, 'height': 117.0})
        self.assertEqual(b_bar['primitives'][0]['paint']['fill'], '#337DB7')
        self.assertEqual(a_bar['primitives'][0]['paint']['fill'], '#337DB7')          # one colour for every bar
        # cumulative 50, 87.5 and 100 % of 40
        self.assertEqual([d['bounds']['y'] + 4 for d in (b_dot, a_dot, c_dot)], [342.0, 166.5, 108.0])
        self.assertEqual(b_dot['primitives'][0]['paint']['fill'], '#dc2626')
        self.assertEqual([round(float(n), 3) for n in re.findall(r'[\d.]+', paths(line)[0])], [229.333, 342, 496, 166.5, 762.667, 108])
        self.assertEqual(texts(line), ['0%', '25%', '50%', '75%', '100%'])
        self.assertEqual(texts(caption), ['Descending measurements; line shows cumulative percentage.'])

    def test_refusals(self):
        _, diagnostics = quality([{'c': 'A', 'm': -1}], transform='pareto')
        self.assertIn('Pareto requires nonnegative finite category measurements.', messages(diagnostics))
        _, diagnostics = quality([{'c': 'A', 'm': 0}], transform='pareto')
        self.assertIn('Pareto needs a finite positive total.', messages(diagnostics))
        _, diagnostics = quality(self.ROWS, transform='pareto', series='c')
        self.assertIn('The pareto transform does not admit an authored series option.', messages(diagnostics))
        _, diagnostics = quality([{'c': 'A', 'm': '5'}], transform='pareto')
        self.assertIn('Quality measurements must be finite numbers; numeric strings are not coerced.', messages(diagnostics))


class QualityWaterfall(unittest.TestCase):
    ROWS = [{'c': 'Start', 'm': 100, 's': 'delta'}, {'c': 'Up', 'm': 20, 's': 'delta'}, {'c': 'Down', 'm': -50, 's': 'delta'},
            {'c': 'Sub', 'm': 70, 's': 'subtotal'}, {'c': 'More', 'm': 30, 's': 'delta'}, {'c': 'End', 'm': 100, 's': 'total'}]
    STEP = 'metadata.x_record.s'

    def test_running_totals(self):
        items, diagnostics = quality(self.ROWS, transform='waterfall', step=self.STEP)
        self.assertEqual(messages(diagnostics), [])
        axes, steps, caption = items[0], items[1:-1], items[-1]
        self.assertEqual(texts(axes)[-6:], ['Start', 'Up', 'Down', 'Sub', 'More', 'End'])
        self.assertEqual([s['target'] for s in steps], ['c::r%d' % n for n in range(1, 7)])
        # domain 0..120 over 468 px; six bands of 133.33 px with bars 80 % wide
        first = steps[0]
        self.assertEqual(rounded(first['bounds']), {'x': 109.333, 'y': 186.0, 'width': 106.667, 'height': 390.0})
        self.assertEqual(first['primitives'][0]['paint']['fill'], '#34976E')
        self.assertEqual([round(float(n), 3) for n in re.findall(r'[\d.]+', first['primitives'][1]['d'])], [216, 186, 242.667])
        self.assertEqual(first['primitives'][1]['paint']['stroke-dasharray'], '3 2')
        down = steps[2]
        self.assertEqual((down['bounds']['y'], down['bounds']['height']), (108.0, 195.0))
        self.assertEqual(down['primitives'][0]['paint']['fill'], '#AC6538')
        sub, last = steps[3], steps[5]
        self.assertEqual((sub['bounds']['y'], sub['bounds']['height']), (303.0, 273.0))
        self.assertEqual(sub['primitives'][0]['paint']['fill'], '#337DB7')
        self.assertEqual(last['primitives'][0]['paint']['fill'], '#8259B1')
        self.assertEqual(len(last['primitives']), 1)                              # no connector after the final step
        self.assertEqual(texts(caption), ['Running totals; deltas change the total, subtotals and totals summarize it.'])

    def test_refusals(self):
        options = {'transform': 'waterfall', 'step': self.STEP}
        _, diagnostics = quality([{'c': 'A', 'm': 10, 's': 'delta'}, {'c': 'T', 'm': 11, 's': 'total'}], **options)
        self.assertIn('Waterfall subtotal/total differs from the running total.', messages(diagnostics))
        _, diagnostics = quality([{'c': 'A', 'm': 10, 's': 'delta'}, {'c': 'A', 'm': 1, 's': 'delta'}], **options)
        self.assertIn('Waterfall requires distinct ordered stage labels.', messages(diagnostics))
        _, diagnostics = quality([{'c': 'A', 'm': 10, 's': 'jump'}], **options)
        self.assertIn('Waterfall step values are delta, subtotal or total.', messages(diagnostics))
        _, diagnostics = quality(self.ROWS, transform='waterfall')
        self.assertIn('Waterfall requires a step field binding.', messages(diagnostics))

    def test_baseline_offsets_the_first_step(self):
        items, diagnostics = quality([{'c': 'A', 'm': 10, 's': 'delta'}, {'c': 'T', 'm': 60, 's': 'total'}], transform='waterfall', step=self.STEP, baseline=50)
        self.assertEqual(messages(diagnostics), [])
        self.assertEqual(len(items), 4)                                           # axes, two steps, caption


class JavaScriptNumbers(unittest.TestCase):
    def test_string_forms(self):
        text = chart_samples.js_number
        self.assertEqual([text(v) for v in (5.0, 0.1, 1 / 3, 1e-7, 1.5e-7, 1e21, 123456789012345678901.0, -2.5, 0.000001, 100.0)],
                         ['5', '0.1', '0.3333333333333333', '1e-7', '1.5e-7', '1e+21', '123456789012345680000', '-2.5', '0.000001', '100'])


if __name__ == '__main__':
    unittest.main()
