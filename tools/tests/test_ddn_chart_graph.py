"""Hierarchy and link marks of the data charts (treemap, tidytree, radialtree, sunburst, circlepack, packedbubble, sankey, arc, force, edgebundle).
The documents have the shape of DDN's conformance case 187 (records with ``x_record`` metadata and a ``chart.basic@1`` view); the expected geometry is worked out by
hand from the reference layout rules, for the standard 896 x 590 chart area at (32, 58): hierarchies draw in (56, 82, 848, 502), links in (104, 90, 752, 490)."""

from __future__ import annotations

import json
import math
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import scene as scene_module  # noqa: E402

BLUE, GREEN, BROWN = '#337DB7', '#34976E', '#AC6538'


def document(rows, mark, **options):
    out = ['version ddn-next-1', '']
    for i, row in enumerate(rows, 1):
        out.append('element "c::r%d" as "record"\n    with\n        id "c::r%d"\n        title "r%d"\n        metadata\n            x_record' % (i, i, i))
        out.extend('                %s %s' % (k, json.dumps(v)) for k, v in row.items())
        out.append('')
    ids = ''.join('                    item\n                        id "c::r%d"\n' % i for i in range(1, len(rows) + 1))
    opts = ''.join('                %s %s\n' % (k, json.dumps(v)) for k, v in options.items())
    out.append('view "view" as "chart.basic@1"\n    with\n        id "view"\n        title "t"\n        selection\n            include\n' + ids
               + '        projection\n            options\n                records\n' + ids + '                mark "%s"\n' % mark
               + '                x "metadata.x_record.label"\n                y "metadata.x_record.value"\n' + opts
               + '        background\n            color "#ffffff"\n')
    return '\n'.join(out)


def draw(rows, mark, **options):
    """The items of the chart (without the frame), and the diagnostics' messages."""
    built = scene_module.build_scene(document(rows, mark, **options))
    items = [i for i in built['items'] if (i['bounds']['x'], i['bounds']['y']) != (0, 0)]       # without the frame
    return items, [d['message'] for d in built['diagnostics'] if d.get('message')]


def texts(item):
    return [r['text'] for p in item['primitives'] if p['kind'] == 'text' for r in p['runs']]


def prim(item, kind):
    return next(p for p in item['primitives'] if p['kind'] == kind)


def numbers(d):
    return [float(v) for v in re.findall(r'-?\d+\.?\d*', d)]


class Treemap(unittest.TestCase):
    ROWS = [{'label': 'A.x', 'value': 6}, {'label': 'A.y', 'value': 2}, {'label': 'B', 'value': 4}]

    def test_tiles_partition_the_plot(self):
        items, messages = draw(self.ROWS, 'treemap')
        self.assertEqual(messages, [])
        self.assertEqual([texts(i) for i in items], [['A: 8'], ['x: 6'], ['y: 2'], ['B: 4'], ['Rectangle area encodes weight; header strips identify parent groups.']])
        self.assertEqual([i['target'] for i in items], ['c::r1', 'c::r1', 'c::r2', 'c::r3', 'view'])
        # the root splits the width (depth 0 is horizontal): A has 8 of 12, B 4 of 12
        a, ax, ay, b = (prim(i, 'rect')['bounds'] for i in items[:4])
        self.assertEqual(a, {'x': 56.0, 'y': 82.0, 'width': 565.333, 'height': 502.0})
        self.assertEqual(b, {'x': 621.333, 'y': 82.0, 'width': 282.667, 'height': 502.0})
        # the parent's 24-pixel header strip is cut off, then the children stack vertically (depth 1): 6 of 8 and 2 of 8
        self.assertEqual(ax, {'x': 56.0, 'y': 106.0, 'width': 565.333, 'height': 358.5})
        self.assertEqual(ay, {'x': 56.0, 'y': 464.5, 'width': 565.333, 'height': 119.5})
        self.assertAlmostEqual(ax['height'] + ay['height'], a['height'] - 24, places=3)
        self.assertAlmostEqual(a['width'] + b['width'], 848, places=3)

    def test_fills_and_text(self):
        items, _ = draw(self.ROWS, 'treemap')
        paints = [prim(i, 'rect')['paint'] for i in items[:4]]
        self.assertEqual([p['fill'] for p in paints], ['#edf2f8', BLUE, GREEN, BROWN])         # parent, then leaves coloured by leaf index
        self.assertEqual([p['fill-opacity'] for p in paints], [1, .8, .8, .8])
        self.assertTrue(all(p['stroke'] == '#fff' and p['stroke-width'] == 2 for p in paints))
        run = prim(items[1], 'text')['runs'][0]
        self.assertEqual((run['x'], run['y'], run['style']['font-size'], run['style']['fill']), (61.0, 121.0, 11.0, '#ffffff'))

    def test_unit_is_appended_to_the_value(self):
        items, _ = draw(self.ROWS, 'treemap', unit='kg')
        self.assertEqual(texts(items[3]), ['B: 4 kg'])

    def test_depth_one_collapses_groups_into_leaves(self):
        items, _ = draw(self.ROWS, 'treemap', depth=1)
        self.assertEqual([texts(i) for i in items[:2]], [['A: 8'], ['B: 4']])
        self.assertEqual([prim(i, 'rect')['paint']['fill'] for i in items[:2]], [BLUE, GREEN])

    def test_depth_zero_is_a_summary_of_the_whole_area(self):
        items, _ = draw(self.ROWS, 'treemap', depth=0)
        self.assertEqual(texts(items[0]), ['Total 12'])
        self.assertEqual(items[0]['bounds'], {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 590.0})
        self.assertEqual(prim(items[0], 'rect')['paint']['fill'], '#eff6ff')

    def test_errors(self):
        for rows, options, message in (
                ([{'label': 'A', 'value': 1}, {'label': 'A.b', 'value': 1}], {}, 'Error: A declared hierarchy leaf cannot also be a parent.'),
                ([{'label': 'A.b', 'value': 1}, {'label': 'A.b', 'value': 1}], {}, 'Error: Hierarchy paths must identify unique leaves.'),
                ([{'label': 'A.b.c.d', 'value': 1}], {}, 'Error: Hierarchy depth exceeds three levels.'),
                ([{'label': 'A..b', 'value': 1}], {}, 'Error: Hierarchy needs nonempty dotted paths and nonnegative finite leaf weights.'),
                ([{'label': 'A', 'value': -1}], {}, 'Error: Hierarchy needs nonempty dotted paths and nonnegative finite leaf weights.'),
                ([{'label': 'A', 'value': 0}], {}, 'The hierarchy needs a positive total weight.'),
                ([{'label': 'A', 'value': 1}], {'depth': 1.5}, 'Hierarchy display depth must be an integer in 0..3.'),
                ([{'label': 'A', 'value': 1}], {'depth': 4}, 'Hierarchy display depth must be an integer in 0..3.')):
            with self.subTest(message=message, rows=rows):
                items, messages = draw(rows, 'treemap', **options)
                self.assertEqual(messages, [message])
                self.assertEqual([texts(i) for i in items], [[message]])


class Trees(unittest.TestCase):
    ROWS = [{'label': 'A.x', 'value': 3}, {'label': 'B.y', 'value': 1}]

    def test_tidytree_positions(self):
        items, messages = draw(self.ROWS, 'tidytree')
        self.assertEqual(messages, [])
        # roots are not drawn; per node: its edges to its children, then its own item
        self.assertEqual([texts(i) for i in items], [[], ['A'], ['x'], [], ['B'], ['y'], ['Tidy hierarchy; named roots remain separate; position encodes hierarchy, not weight.']])
        # two leaves across 848 pixels: slots at 56 + 0.5 * 424 and 56 + 1.5 * 424; depth 1 at y = 82 + 12, depth 2 at y = 82 + 12 + (502 - 50)
        dots = [prim(items[i], 'ellipse')['bounds'] for i in (1, 2, 4, 5)]
        self.assertEqual([(d['x'] + d['width'] / 2, d['y'] + d['height'] / 2) for d in dots], [(268.0, 94.0), (268.0, 546.0), (692.0, 94.0), (692.0, 546.0)])
        self.assertEqual([d['width'] for d in dots], [12.0, 8.0, 12.0, 8.0])                    # parents radius 6, leaves 4
        self.assertEqual([prim(items[i], 'ellipse')['paint']['fill'] for i in (1, 2, 4, 5)], ['#1E2D43', BLUE, '#1E2D43', GREEN])
        self.assertEqual(numbers(prim(items[0], 'path')['d']), [268.0, 94.0, 268.0, 546.0])
        self.assertEqual(prim(items[0], 'path')['paint']['stroke'], BLUE)
        label = prim(items[2], 'text')['runs'][0]
        self.assertEqual((label['x'], label['y'], label['style']['text-anchor']), (268.0, 566.0, 'middle'))

    def test_radialtree_positions(self):
        items, _ = draw(self.ROWS, 'radialtree')
        radius = 502 * .42
        dots = [prim(items[i], 'ellipse')['bounds'] for i in (1, 2, 4, 5)]
        centres = [(d['x'] + d['width'] / 2, d['y'] + d['height'] / 2) for d in dots]
        # centre (480, 333); the first leaf is at angle 0 (slot 0.5 of 2 turns a quarter, less the quarter that starts at the top), the second at pi; parents half way out
        for got, want in zip(centres, [(480 + radius / 2, 333), (480 + radius, 333), (480 - radius / 2, 333), (480 - radius, 333)]):
            self.assertAlmostEqual(got[0], want[0], delta=.002)
            self.assertAlmostEqual(got[1], want[1], delta=.002)
        self.assertTrue(texts(items[-1])[0].startswith('Radial hierarchy;'))


class Sunburst(unittest.TestCase):
    def test_sectors(self):
        items, _ = draw([{'label': 'A.x', 'value': 6}, {'label': 'A.y', 'value': 2}, {'label': 'B', 'value': 4}], 'sunburst')
        self.assertEqual([texts(i) for i in items[:4]], [['A'], ['x'], ['y'], ['B']])
        ring = 502 / 4                                           # two levels, the plot is 848 x 502
        a = prim(items[0], 'path')
        self.assertEqual(a['d'].split('A')[0], 'M480,%s' % (333 - ring))                      # starts at the top: 12 o'clock on the outer edge of ring one... radius ring * 1
        self.assertEqual(a['paint']['stroke'], '#fff')
        self.assertEqual(a['paint']['fill'], BLUE)                                            # the group's colour is its index among the roots
        self.assertAlmostEqual(a['paint']['fill-opacity'], .45 + .5 * 1 / 2)
        self.assertIn(' 1 1 ', a['d'])                                                        # 240 degrees: the large-arc flag
        self.assertAlmostEqual(prim(items[1], 'path')['paint']['fill-opacity'], .95)
        # B spans the last 120 degrees, so its outer arc ends back at the top
        self.assertTrue(prim(items[3], 'path')['d'].split('A')[1].split('L')[0].endswith('480,%s' % (333 - ring)))


class Circles(unittest.TestCase):
    def test_flat_circles_share_one_scale(self):
        rows = [{'label': 'a', 'value': math.pi}, {'label': 'b', 'value': 4 * math.pi}]
        items, _ = draw(rows, 'circlepack')
        self.assertEqual([texts(i) for i in items[:2]], [['a'], ['b']])
        # radii 1 and 2; the shared scale is the smaller of (848 - 24) / 6 and (502 - 40) / 4
        factor = 115.5
        a, b = (prim(i, 'ellipse')['bounds'] for i in items[:2])
        self.assertAlmostEqual(a['width'], 2 * factor, delta=.01)
        self.assertAlmostEqual(b['width'], 4 * factor, delta=.01)
        self.assertAlmostEqual(a['x'], 56 + (848 - 6 * factor - 24) / 2, delta=.01)             # the row of groups is centred
        self.assertAlmostEqual(a['y'] + a['height'] / 2, 333, delta=.01)
        self.assertAlmostEqual(b['x'] - (a['x'] + a['width']), 24, delta=.01)                   # the gap between groups
        paint = prim(items[0], 'ellipse')['paint']
        self.assertEqual((paint['fill'], paint['fill-opacity'], paint['stroke']), (BLUE, .78, '#ffffff'))
        self.assertEqual(prim(items[0], 'text')['runs'][0]['y'], 333 + 4)

    def test_packedbubble_groups_by_first_path_part(self):
        rows = [{'label': 'g.a', 'value': math.pi}, {'label': 'g.b', 'value': 4 * math.pi}, {'label': 'h.c', 'value': math.pi}]
        items, messages = draw(rows, 'packedbubble')
        self.assertEqual(messages, [])
        self.assertEqual([texts(i) for i in items[:5]], [['a', '3.1416'], ['b', '12.566'], ['g: 15.708'], ['c', '3.1416'], ['h: 3.1416']])
        a, b, c = (prim(items[i], 'ellipse')['bounds'] for i in (0, 1, 3))
        self.assertAlmostEqual(b['width'] / a['width'], 2, places=3)                           # area ratio 4 : 1
        self.assertAlmostEqual(a['width'], c['width'], places=3)                               # the scale is global
        self.assertEqual(prim(items[0], 'text')['runs'][0]['style']['font-size'], 10.0)
        self.assertEqual(len([p for p in items[0]['primitives'] if p['kind'] == 'text']), 2)   # the name and the value


class Sankey(unittest.TestCase):
    ROWS = [{'label': 'A', 'to': 'C', 'value': 3}, {'label': 'B', 'to': 'C', 'value': 1}]

    def test_ribbons_and_nodes(self):
        items, messages = draw(self.ROWS, 'sankey', target='to')
        self.assertEqual(messages, [])
        # ribbons in link order, then nodes in order of first appearance (A, C, B), then the explanation
        self.assertEqual([i['target'] for i in items], ['c::r1', 'c::r2', 'c::r1', 'c::r1', 'c::r2', 'view'])
        self.assertEqual([texts(i) for i in items[2:5]], [['A: 3'], ['C: 4'], ['B: 1']])
        # plot (104, 90, 752, 490): two nodes in column one share 490 - gap 16, so one unit is 474 / 4 = 118.5 high
        a, c, b = (prim(i, 'rect')['bounds'] for i in items[2:5])
        self.assertEqual(a, {'x': 104.0, 'y': 90.0, 'width': 18.0, 'height': 355.5})
        self.assertEqual(b, {'x': 104.0, 'y': 461.5, 'width': 18.0, 'height': 118.5})
        self.assertEqual(c, {'x': 838.0, 'y': 90.0, 'width': 18.0, 'height': 474.0})
        first = prim(items[0], 'path')
        self.assertEqual(first['d'], 'M122,267.75C480,267.75 480,267.75 838,267.75')
        self.assertEqual((first['paint']['stroke'], first['paint']['stroke-width'], first['paint']['stroke-opacity']), (BLUE, 355.5, .45))
        second = prim(items[1], 'path')
        self.assertEqual(second['d'], 'M122,520.75C480,520.75 480,504.75 838,504.75')       # stacked below the first ribbon at C
        self.assertEqual(second['paint']['stroke'], GREEN)
        run = prim(items[3], 'text')['runs'][0]                                              # the last column labels to the left of its bar
        self.assertEqual((run['x'], run['style']['text-anchor']), (830.0, 'end'))
        run = prim(items[2], 'text')['runs'][0]
        self.assertEqual((run['x'], run['y'], run['style']['text-anchor']), (130.0, 90 + 355.5 / 2 + 4, 'start'))

    def test_errors(self):
        for rows, message in (
                ([{'label': 'A', 'to': 'B', 'value': 1}, {'label': 'B', 'to': 'A', 'value': 1}], 'Sankey flows must form a directed acyclic graph.'),
                ([{'label': 'A', 'to': 'A', 'value': 1}], 'Weighted links require distinct nonempty endpoints and positive finite weights.'),
                ([{'label': 'A', 'to': 'B', 'value': 0}], 'Weighted links require distinct nonempty endpoints and positive finite weights.'),
                ([{'label': 'A', 'value': 1}], 'Weighted links require distinct nonempty endpoints and positive finite weights.')):
            with self.subTest(message=message, rows=rows):
                items, messages = draw(rows, 'sankey', target='to')
                self.assertEqual(messages, [message])
                self.assertEqual([texts(i) for i in items], [[message]])


class Links(unittest.TestCase):
    def test_arc(self):
        rows = [{'label': 'A', 'to': 'B', 'value': 5}, {'label': 'B', 'to': 'C', 'value': 2}, {'label': 'A', 'to': 'C', 'value': 1}]
        items, messages = draw(rows, 'arc', target='to')
        self.assertEqual(messages, [])
        # weights A 6, B 7, C 3: the axis orders B, A, C at 104 + (i + .5) * 752 / 3
        xs = {'B': 104 + 752 / 6, 'A': 104 + 752 / 2, 'C': 104 + 752 * 5 / 6}
        upper, lower = (xs['C'] - xs['B']) / 2, (xs['A'] - xs['B']) / 2
        baseline = 90 + upper + 12
        self.assertEqual(items[0]['bounds'], {'x': 104.0, 'y': 90.0, 'width': 752.0, 'height': round(upper + lower + 48, 3)})        # the axis item, first of all
        self.assertEqual(numbers(prim(items[0], 'path')['d'].replace('H', ' ')), [104.0, baseline, 856.0])        # path numbers are written in full, as JavaScript writes them
        # A -> B runs right to left over the axis: a half circle whose radius is half the distance, drawn with the sweep flag set
        ab = prim(items[1], 'path')
        self.assertEqual(ab['d'], 'M480,352.66666666666663A125.33333333333334,125.33333333333334 0 0 1 229.33333333333331,352.66666666666663')      # numbers written in full
        self.assertEqual(ab['paint']['stroke-width'], 6.0)                                      # 1 + 5 * 5 / 5
        self.assertEqual(ab['paint']['stroke-opacity'], .6)
        self.assertEqual([i['target'] for i in items[:4]], ['view', 'c::r1', 'c::r2', 'c::r3'])
        self.assertEqual([texts(i) for i in items[4:7]], [['A'], ['B'], ['C']])               # nodes in order of appearance
        dot = prim(items[4], 'ellipse')
        self.assertAlmostEqual(dot['bounds']['width'] / 2, 4 + 10 * math.sqrt(6 / 7), places=3)
        self.assertAlmostEqual(dot['bounds']['x'] + dot['bounds']['width'] / 2, 480, places=3)
        self.assertEqual(dot['paint']['fill'], '#1E2D43')
        self.assertTrue(texts(items[-1])[0].startswith('3 nodes · 3 links · nodes ordered by total weight'))

    def test_force_is_deterministic_and_fills_the_padded_area(self):
        rows = [{'label': 'A', 'to': 'B', 'value': 1}]
        first, _ = draw(rows, 'force', target='to')
        second, _ = draw(rows, 'force', target='to')
        self.assertEqual(first, second)
        self.assertEqual([texts(i) for i in first[1:3]], [['A'], ['B']])
        centres = []
        for item in first[1:3]:
            d = prim(item, 'ellipse')['bounds']
            self.assertEqual(d['width'], 34.0)                                                  # 5 + 12 * sqrt(1)
            centres.append((d['x'] + d['width'] / 2, d['y'] + d['height'] / 2))
        # two nodes span the layout: opposite corners of the area inset by min(70, 15 %) and min(35, 15 %)
        self.assertEqual(sorted(c[0] for c in centres), [104 + 70, 104 + 752 - 70])
        self.assertEqual(sorted(c[1] for c in centres), [90 + 35, 90 + 490 - 35])
        link = prim(first[0], 'path')['paint']
        self.assertEqual((link['stroke'], link['stroke-opacity'], link['stroke-width']), ('#CBD7E6', 1, 5.0))
        self.assertEqual([prim(i, 'ellipse')['paint']['fill'] for i in first[1:3]], [BLUE, GREEN])
        self.assertTrue(texts(first[-1])[0].startswith('Deterministic force layout (seed 0xB1024)'))

    def test_edgebundle(self):
        rows = [{'label': 'g.a', 'to': 'h.c', 'value': 2}, {'label': 'g.a', 'to': 'g.b', 'value': 1}]
        items, messages = draw(rows, 'edgebundle', target='to')
        self.assertEqual(messages, [])
        self.assertEqual([texts(i) for i in items[2:5]], [['a'], ['c'], ['b']])               # nodes in order of appearance, labelled with their last segment
        # three leaves, two levels, radius 196 around (480, 335): g.a at -30 degrees, g.b at 90, h.c at 210; g and h at slots 0.5 and 2; the root at the centre
        radius = 196
        a = (480 + radius * math.cos(-math.pi / 6), 335 + radius * math.sin(-math.pi / 6))
        c = (480 + radius * math.cos(7 * math.pi / 6), 335 + radius * math.sin(7 * math.pi / 6))
        nums = numbers(prim(items[0], 'path')['d'])
        # the route runs g.a, g, the root, h, h.c: a move, three quadratic curves and a closing line
        self.assertEqual(prim(items[0], 'path')['d'].count('Q'), 3)
        self.assertAlmostEqual(nums[0], a[0], delta=.002)
        self.assertAlmostEqual(nums[1], a[1], delta=.002)
        self.assertAlmostEqual(nums[-2], c[0], delta=.002)
        self.assertAlmostEqual(nums[-1], c[1], delta=.002)
        group = (480 + radius / 2 * math.cos(math.pi / 6), 335 + radius / 2 * math.sin(math.pi / 6))                  # g: slot .5 of 3 leaves, depth 1 of 2
        self.assertAlmostEqual(nums[2], group[0], delta=.002)
        self.assertAlmostEqual(nums[3], group[1], delta=.002)
        self.assertEqual(prim(items[0], 'path')['paint']['stroke-width'], 3.5)                 # 1 + 2.5 * 2 / 2
        # the same group: g.a to g.b goes g.a, g, g.b
        self.assertEqual(prim(items[1], 'path')['d'].count('Q'), 1)
        dots = {texts(i)[0]: prim(i, 'ellipse')['bounds'] for i in items[2:5]}
        self.assertEqual(dots['a']['width'], 7.0)
        anchors = {texts(i)[0]: prim(i, 'text')['runs'][0]['style']['text-anchor'] for i in items[2:5]}
        self.assertEqual(anchors, {'a': 'start', 'c': 'end', 'b': 'start'})

    def test_link_errors(self):
        rows = [{'label': 'a.b.c.d', 'to': 'x', 'value': 1}]
        items, messages = draw(rows, 'edgebundle', target='to')
        self.assertEqual(messages, ['Edge bundles are bounded to three hierarchy levels.'])


if __name__ == '__main__':
    unittest.main()
