"""The distribution and dense chart marks (box plot, violin, dot plot, beeswarm, heatmap, density heatmap, calendar, word cloud), checked against hand
computed geometry. DDN has no conformance case for these marks yet, so the expectations follow the reference tools' drawing rules."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import scene as scene_module  # noqa: E402


def document(rows, mark, options=''):
    """rows: dicts of label/value/series/extra fields (numbers or strings)."""
    out = ['version ddn-next-1', '']
    for i, row in enumerate(rows, 1):
        out += ['element "conf::r%d" as "record"' % i, '    with', '        id "conf::r%d"' % i, '        title "r%d"' % i, '        metadata', '            x_record']
        for key, value in row.items():
            out.append('                %s %s' % (key, '"%s"' % value if isinstance(value, str) else value))
        out.append('')
    ids = ['                    item\n                        id "conf::r%d"' % i for i in range(1, len(rows) + 1)]
    out += ['view "view" as "chart.basic@1"', '    with', '        id "view"', '        title "t"', '        selection', '            include', *ids,
            '        projection', '            options', '                records', *ids, '                mark "%s"' % mark]
    out += ['                ' + line for line in options.strip().splitlines()]
    out += ['        background', '            color "#ffffff"', '']
    return '\n'.join(out)


def build(rows, mark, options):
    """The named items and the diagnostics of the data scene (the finished scene drops the names and descriptions)."""
    from pgadmin.cdeadmin.ddn_render import chart, datascene
    captured = []

    class Capturing(datascene.DataScene):
        def finish(self):
            captured.append(self)
            return super().finish()
    original = chart.DataScene
    chart.DataScene = Capturing
    try:
        finished = scene_module.build_scene(document(rows, mark, options))
    finally:
        chart.DataScene = original
    scene = captured[0]
    return {'items': scene.entries, 'diagnostics': scene.diagnostics, 'finished': finished}


def named(built, prefix):
    return [i for i in built['items'] if i['name'].startswith(prefix)]


def box_options(extra=''):
    return 'x "metadata.x_record.label"\ny "metadata.x_record.value"\n' + extra


class BoxPlotTests(unittest.TestCase):
    ROWS = [{'label': 'A', 'value': v} for v in (1, 2, 3, 4, 5, 6, 7, 8, 9, 50)] + [{'label': 'B', 'value': v} for v in (10, 20, 30)]

    def test_quartiles_whiskers_and_outliers(self):
        built = build(self.ROWS, 'boxplot', box_options())
        a = named(built, 'A: median')[0]
        # R-7: 10 values, Q1 = 3.25, median = 5.5, Q3 = 7.75; fence 7.75 + 1.5 * 4.5 = 14.5, so 50 is an outlier and the upper whisker is 9
        self.assertEqual(a['name'], 'A: median 5.5')
        self.assertEqual(a['description'], 'R-7 quartiles 3.25, 5.5, 7.75; Tukey whiskers 1, 9')
        outliers = named(built, 'Outlier')
        self.assertEqual([o['name'] for o in outliers], ['Outlier 50'])
        self.assertEqual([p['kind'] for p in a['primitives']], ['path', 'rect', 'path', 'text'])
        self.assertEqual(a['primitives'][3]['runs'][0]['text'], 'n=10')
        self.assertEqual(named(built, 'B: median')[0]['name'], 'B: median 20')
        self.assertTrue(any(i['name'] == 'Chart explanation' and i['description'] == 'R-7 quartiles; median; Tukey 1.5-IQR whiskers and outliers.' for i in built['items']))

    def test_order_of_items(self):
        names = [i['name'] for i in build(self.ROWS, 'boxplot', box_options())['items']]
        self.assertLess(names.index('Chart axes'), names.index('Chart explanation'))
        self.assertLess(names.index('Chart explanation'), names.index('A: median 5.5'))
        self.assertLess(names.index('A: median 5.5'), names.index('Outlier 50'))
        self.assertLess(names.index('Outlier 50'), names.index('B: median 20'))

    def test_geometry_follows_the_value_scale(self):
        built = build(self.ROWS, 'boxplot', box_options())
        a = named(built, 'A: median')[0]
        # domain [1, 50]; plot is the default 64, 108, 800 x 468, so the y scale is 576 - (v - 1) / 49 * 468
        ys = lambda v: 576 - (v - 1) / 49 * 468
        rect = a['primitives'][1]
        self.assertAlmostEqual(rect['bounds']['y'], ys(7.75), places=2)
        self.assertAlmostEqual(rect['bounds']['height'], ys(3.25) - ys(7.75), places=2)
        w = min(70, 800 / 2 * 0.45)
        self.assertAlmostEqual(rect['bounds']['width'], w, places=2)
        self.assertAlmostEqual(rect['bounds']['x'], 96 + 200 - w / 2, places=2)
        out = named(built, 'Outlier')[0]
        self.assertAlmostEqual(out['bounds']['y'], ys(50) - 4, places=2)
        self.assertEqual(out['bounds']['width'], 8)

    def test_minmax_whiskers_with_the_boxplot_transform(self):
        built = build(self.ROWS, 'boxplot', box_options('transform "boxplot"\nwhiskers "minmax"'))
        self.assertEqual(named(built, 'A: median')[0]['description'], 'R-7 quartiles 3.25, 5.5, 7.75; Min/max whiskers 1, 50')
        self.assertEqual(named(built, 'Outlier'), [])

    def test_more_than_forty_categories_is_an_error(self):
        rows = [{'label': 'c%d' % i, 'value': i} for i in range(41)]
        built = build(rows, 'boxplot', box_options())
        self.assertEqual([d['message'] for d in built['diagnostics']], ['Distribution charts are bounded to 40 categories.'])


class ViolinTests(unittest.TestCase):
    def test_violin_draws_density_median_and_range(self):
        rows = [{'label': 'A', 'value': v} for v in (1, 2, 3, 4, 5)]
        built = build(rows, 'violin', box_options())
        a = named(built, 'A: median')[0]
        self.assertEqual(a['name'], 'A: median 3')
        self.assertEqual([p['kind'] for p in a['primitives']], ['path', 'path', 'ellipse', 'text'])
        outline = a['primitives'][0]
        self.assertEqual(outline['paint']['fill-opacity'], 0.2)
        self.assertTrue(outline['d'].endswith('Z'))
        self.assertEqual(outline['d'].count('L'), 121)         # 61 points down and 61 points back
        self.assertEqual(a['primitives'][1]['paint']['stroke-width'], 5)
        self.assertEqual(a['description'], 'R-7 quartiles 2, 3, 4')   # a violin has no whiskers to describe

    def test_a_group_of_one_is_drawn_as_its_median(self):
        built = build([{'label': 'A', 'value': 1}, {'label': 'B', 'value': 1}, {'label': 'B', 'value': 2}], 'violin', box_options())
        self.assertEqual([p['kind'] for p in named(built, 'A: median')[0]['primitives']], ['ellipse', 'text'])
        self.assertEqual([(d['code'], d['message']) for d in built['diagnostics']],
                         [('DDN-PJ132', 'KDE is UNKNOWN with fewer than two observations. The group is drawn as its median only.')])


class DotPlotTests(unittest.TestCase):
    def test_ties_spread_symmetrically(self):
        rows = [{'label': 'A', 'value': v} for v in (5, 5, 5, 7)]
        built = build(rows, 'dotplot', box_options())
        dots = [i for i in built['items'] if i['name'].startswith('A: ')]
        self.assertEqual([d['name'] for d in dots], ['A: 5', 'A: 5', 'A: 5', 'A: 7'])
        radius = min(9, 800 / 8)
        separation = 2.3 * radius
        centres = [d['bounds']['x'] + radius for d in dots]
        self.assertAlmostEqual(centres[0], 96 + 400 - separation, places=2)
        self.assertAlmostEqual(centres[1], 96 + 400, places=2)
        self.assertAlmostEqual(centres[2], 96 + 400 + separation, places=2)
        self.assertAlmostEqual(centres[3], 96 + 400, places=2)
        self.assertEqual(dots[0]['description'], 'Horizontal displacement is collision avoidance only.')
        self.assertEqual(dots[0]['primitives'][0]['paint']['fill-opacity'], 0.85)

    def test_beeswarm_moves_colliding_dots_out(self):
        rows = [{'label': 'A', 'value': v} for v in (5, 5, 5)]
        dots = [i for i in build(rows, 'beeswarm', box_options())['items'] if i['name'] == 'A: 5']
        separation = 2.3 * 9
        centres = [d['bounds']['x'] + 9 for d in dots]
        self.assertAlmostEqual(centres[0], 96 + 400, places=2)
        self.assertAlmostEqual(centres[1], 96 + 400 + separation, places=2)
        # the third dot takes the first free lane on the left; whether that is one or two separations away depends on floating point at exactly one
        # separation (the collision test is a strict less-than), which both implementations evaluate with the same doubles
        for a in range(3):
            for b in range(a):
                self.assertGreaterEqual(abs(centres[a] - centres[b]), separation - 0.01)


class HeatmapTests(unittest.TestCase):
    ROWS = [{'label': c, 'value': v, 'group': g} for c, g, v in (('Mon', 'am', 0), ('Tue', 'am', 10), ('Mon', 'pm', 2))]
    OPTIONS = box_options('series "metadata.x_record.group"')

    def test_cells_are_coloured_by_value(self):
        built = build(self.ROWS, 'heatmap', self.OPTIONS)
        names = [i['name'] for i in built['items']]
        self.assertEqual(names[-3:], ['Mon, am: 0', 'Tue, am: 10', 'Mon, pm: 2'])
        self.assertIn('Intensity scale', names)
        cells = {i['name']: i for i in built['items'] if ', ' in i['name']}
        cell = cells['Mon, am: 0']['primitives'][0]
        self.assertEqual(cell['paint']['fill'], 'rgb(240,245,250)')
        self.assertEqual(cells['Tue, am: 10']['primitives'][0]['paint']['fill'], 'rgb(51,125,183)')
        self.assertEqual(cells['Mon, pm: 2']['primitives'][0]['paint']['fill'], 'rgb(202,221,237)')    # t = .2: 202.2, 221, 236.6
        self.assertEqual(cells['Tue, am: 10']['bounds'], {'x': 96 + 400, 'y': 108, 'width': 400, 'height': 234})
        self.assertEqual(cells['Mon, pm: 2']['bounds'], {'x': 96, 'y': 108 + 234, 'width': 400, 'height': 234})
        self.assertEqual(cells['Tue, am: 10']['primitives'][1]['runs'][0]['text'], '10')

    def test_labels_come_before_cells(self):
        names = [i['name'] for i in build(self.ROWS, 'heatmap', self.OPTIONS)['items']]
        self.assertEqual(names[names.index('Chart explanation') + 1:names.index('Chart explanation') + 5], ['Mon', 'Tue', 'am', 'pm'])

    def test_duplicate_cells_are_refused(self):
        built = build(self.ROWS + [{'label': 'Mon', 'value': 1, 'group': 'am'}], 'heatmap', self.OPTIONS)
        self.assertEqual([i['name'] for i in built['items'] if ', ' in i['name']], [])
        self.assertEqual([i['name'] for i in built['items']], ['Projection needs valid data'])   # the checks come before the scale
        self.assertIn('Heatmap has duplicate category/series cells.', str(built['diagnostics']))

    def test_heatmap_requires_a_series(self):
        built = build(self.ROWS, 'heatmap', box_options())
        self.assertIn('requires a series binding', str(built['diagnostics']))


class DensityHeatmapTests(unittest.TestCase):
    def test_bins_count_observations(self):
        rows = [{'label': x, 'value': y} for x, y in ((0, 0), (0, 1), (1, 0), (1, 1), (0.1, 0.1))]
        built = build(rows, 'densityheatmap', box_options('bin_count 2'))
        bins = {i['name']: i for i in built['items'] if i['name'].startswith('Bin ')}
        self.assertEqual(set(bins), {'Bin 0:0: 2', 'Bin 1:0: 1', 'Bin 0:1: 1', 'Bin 1:1: 1'})
        self.assertEqual(bins['Bin 0:0: 2']['primitives'][0]['paint']['fill'], 'rgb(51,125,183)')
        self.assertEqual(bins['Bin 0:0: 2']['bounds'], {'x': 96, 'y': 108 + 234, 'width': 400, 'height': 234})
        self.assertTrue(any(i['description'] == '2 × 2 bins; color encodes observation count; empty bins are blank.' for i in built['items'] if 'description' in i))

    def test_bin_count_is_bounded(self):
        rows = [{'label': 0, 'value': 0}, {'label': 1, 'value': 1}]
        self.assertIn('requires 2..60 bins', str(build(rows, 'densityheatmap', box_options('bin_count 1'))['diagnostics']))

    def test_zero_range_is_unknown(self):
        rows = [{'label': 1, 'value': 0}, {'label': 1, 'value': 1}]
        self.assertIn('zero range', str(build(rows, 'densityheatmap', box_options())['diagnostics']))


class CalendarTests(unittest.TestCase):
    OPTIONS = 'x "metadata.x_record.label"\ny "metadata.x_record.value"\nx_type "date"\n'

    def test_days_fall_in_monday_first_weeks(self):
        rows = [{'label': '2024-01-01', 'value': 1}, {'label': '2024-01-03', 'value': 4}, {'label': '2024-01-08', 'value': 2}]
        built = build(rows, 'calendar', self.OPTIONS)
        days = {i['name']: i for i in built['items'] if i['name'].startswith('2024-')}
        cell = min(28, 800 / 2, 468 / 7)
        self.assertAlmostEqual(cell, 28)
        self.assertEqual(days['2024-01-01: 1']['bounds'], {'x': 96, 'y': 108, 'width': 27, 'height': 27})
        self.assertEqual(days['2024-01-03: 4']['bounds'], {'x': 96, 'y': 108 + 2 * 28, 'width': 27, 'height': 27})
        self.assertEqual(days['2024-01-08: 2']['bounds'], {'x': 96 + 28, 'y': 108, 'width': 27, 'height': 27})
        self.assertEqual([i['name'] for i in built['items'] if i['name'] in ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun', 'Jan 2024')],
                         ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun', 'Jan 2024'])

    def test_duplicate_day_is_refused(self):
        rows = [{'label': '2024-01-01', 'value': 1}, {'label': '2024-01-01T10:00:00Z', 'value': 2}]
        self.assertIn('more than one value for a UTC day', str(build(rows, 'calendar', self.OPTIONS)['diagnostics']))

    def test_iso_week_labels(self):
        rows = [{'label': '2024-12-30', 'value': 1}, {'label': '2025-01-06', 'value': 2}]
        built = build(rows, 'calendar', self.OPTIONS + 'iso true\n')
        self.assertEqual([i['name'] for i in built['items'] if i['name'].startswith('ISO week')], ['ISO week 2025-W01', 'ISO week 2025-W02'])


class WordCloudTests(unittest.TestCase):
    def test_largest_word_is_centred(self):
        rows = [{'label': 'big', 'value': 10}, {'label': 'small', 'value': 1}]
        built = build(rows, 'wordcloud', box_options())
        words = [i for i in built['items'] if i['name'] in ('big: 10', 'small: 1')]
        self.assertEqual([w['name'] for w in words], ['big: 10', 'small: 1'])
        big = words[0]['primitives'][0]['runs'][0]
        self.assertEqual(big['text'], 'big')
        self.assertAlmostEqual(big['x'], 96 + 400, places=2)
        self.assertEqual(big['style']['font-size'], 800 / 9 if False else min(58, max(30, 800 / 9)))
        self.assertEqual(big['style']['font-weight'], 700)
        self.assertEqual(big['style']['fill'], '#337DB7')
        self.assertEqual(words[1]['primitives'][0]['runs'][0]['style']['fill'], '#34976E')
        small = words[1]['bounds']
        self.assertFalse(small['x'] < words[0]['bounds']['x'] + words[0]['bounds']['width'] + 3 and small['x'] + small['width'] + 3 > words[0]['bounds']['x']
                         and small['y'] < words[0]['bounds']['y'] + words[0]['bounds']['height'] + 3 and small['y'] + small['height'] + 3 > words[0]['bounds']['y'])

    def test_nonpositive_weights_are_refused(self):
        self.assertIn('Word clouds require', str(build([{'label': 'a', 'value': 0}], 'wordcloud', box_options())['diagnostics']))


if __name__ == '__main__':
    unittest.main()
