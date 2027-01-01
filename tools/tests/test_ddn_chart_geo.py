"""The geographic profiles (``geo.outline@1``, ``geo.symbols@1``, ``geo.choropleth@1``). The projection values are worked out by hand from the formulas of
the reference (``data-geo.ts``, PROJ for Equal Earth); the whole mark code is compared with the reference's own TypeScript on random and targeted inputs by
the oracle harness (not part of the test run)."""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.workspace import ddn_source
from pgadmin.cdeadmin.ddn_render import chart_geo, scene as scene_module  # noqa: E402

SQUARE = {'type': 'Feature', 'id': 'A', 'geometry': {'type': 'Polygon', 'coordinates': [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]}}
SECOND = {'type': 'Feature', 'properties': {'name': 'B'}, 'geometry': {'type': 'Polygon', 'coordinates': [[[20, 0], [30, 0], [30, 10], [20, 0]]]}}
COLLECTION = {'type': 'FeatureCollection', 'features': [SQUARE, SECOND]}


def document(profile, rows=(), geography=None, **options):
    out = ['version sbnd_v1.00', '']
    for i, row in enumerate(rows, 1):
        out.append('element "c::r%d" as "record"\n    with\n        id "c::r%d"\n        title "r%d"\n        metadata\n            x_record' % (i, i, i))
        out.extend('                %s %s' % (k, json.dumps(v)) for k, v in row.items())
        out.append('')
    if geography is not None:
        out.append('element "g" as "record"\n    with\n        id "g"\n        title "g"\n        metadata\n            x_record\n                geography %s\n' % ddn_source.quoted(json.dumps(geography)))
        options = {'geography': 'g', **options}
    ids = ''.join('                    item\n                        id "c::r%d"\n' % i for i in range(1, len(rows) + 1))
    opts = ''.join('                %s %s\n' % (k, json.dumps(v)) for k, v in options.items())
    out.append('view "view" as "%s"\n    with\n        id "view"\n        title "t"\n        selection\n            include\n' % profile + ids
               + '        projection\n            options\n                records\n' + ids + opts
               + '        background\n            color "#ffffff"\n')
    return '\n'.join(out)


def draw(profile, rows=(), geography=None, **options):
    built = scene_module.build_scene(document(profile, rows, geography, **options))
    return [i for i in built['items'] if (i['bounds']['x'], i['bounds']['y']) != (0, 0)], [d for d in built['diagnostics'] if d.get('message')]


def texts(item):
    return [r['text'] for p in item['primitives'] if p['kind'] == 'text' for r in p['runs']]


class Projections(unittest.TestCase):
    def test_cartesian_and_equirectangular(self):
        self.assertEqual(chart_geo.project_coordinate(3, 4, 'cartesian'), (3, -4))
        x, y = chart_geo.project_coordinate(90, 45, 'equirectangular')
        self.assertAlmostEqual(x, math.pi / 2)
        self.assertAlmostEqual(y, -math.pi / 4)

    def test_mercator_is_clamped_at_the_poles(self):
        x, y = chart_geo.project_coordinate(180, 0, 'mercator')
        self.assertAlmostEqual(x, math.pi)
        self.assertAlmostEqual(y, 0)
        self.assertAlmostEqual(chart_geo.project_coordinate(0, 90, 'mercator')[1], chart_geo.project_coordinate(0, 85.05112878, 'mercator')[1])
        self.assertAlmostEqual(-chart_geo.project_coordinate(0, 85.05112878, 'mercator')[1], math.pi, places=5)      # the square map: ln tan(pi/4 + 85.05 deg / 2) = pi

    def test_equal_earth_known_points(self):
        self.assertEqual(chart_geo.project_coordinate(0, 0, 'equalEarth'), (0.0, -0.0))
        x, y = chart_geo.project_coordinate(180, 0, 'equalEarth')
        self.assertAlmostEqual(x, 2 * math.sqrt(3) * math.pi / (3 * 1.340264), places=9)       # 2.7066...
        y_pole = chart_geo.project_coordinate(0, 90, 'equalEarth')[1]
        theta = math.pi / 3                                                                   # asin(sqrt(3)/2 * sin 90 deg)
        t2 = theta * theta
        self.assertAlmostEqual(y_pole, -theta * (1.340264 - .081106 * t2 + .000893 * t2 ** 3 + .003796 * t2 ** 4), places=9)

    def test_orthographic_drops_the_far_side(self):
        self.assertIsNone(chart_geo.project_coordinate(120, 0, 'orthographic'))
        x, y = chart_geo.project_coordinate(90, 0, 'orthographic')
        self.assertAlmostEqual(x, 1)
        self.assertAlmostEqual(y, 0)
        self.assertIsNotNone(chart_geo.project_coordinate(90.0, 0, 'orthographic'))

    def test_albers_origin_and_unknown_method(self):
        x, y = chart_geo.project_coordinate(0, 0, 'albers')
        self.assertAlmostEqual(x, 0)
        p1, p2 = 29.5 * math.pi / 180, 45.5 * math.pi / 180
        n = (math.sin(p1) + math.sin(p2)) / 2
        c = math.cos(p1) ** 2 + 2 * n * math.sin(p1)
        self.assertAlmostEqual(y, math.sqrt(c) / n - math.sqrt(c) / n)
        self.assertAlmostEqual(chart_geo.project_coordinate(0, 0, 'albers')[1], 0)
        self.assertIsNone(chart_geo.project_coordinate(0, 0, 'bogus'))


class Splitting(unittest.TestCase):
    def test_a_ring_over_the_antimeridian_is_cut_into_two(self):
        ring = [(170, 0), (-170, 0), (-170, 10), (170, 10), (170, 0)]
        parts = chart_geo.split_antimeridian(ring)
        self.assertEqual(len(parts), 2)
        for part in parts:
            self.assertTrue(all(-180 <= p[0] <= 180 for p in part))
        self.assertEqual(sorted(round(min(p[0] for p in part)) for part in parts), [-180, 170])

    def test_a_short_ring_is_dropped(self):
        self.assertEqual(chart_geo.split_antimeridian([(0, 0), (1, 1)]), [])

    def test_a_line_is_split_at_the_jump_with_the_latitude_interpolated(self):
        parts = chart_geo.split_line_antimeridian([(170, 0), (-170, 20)])
        self.assertEqual(parts, [[(170, 0), (180, 10.0)], [(-180, 10.0), (-170, 20)]])
        self.assertEqual(chart_geo.split_line_antimeridian([(0, 0), (10, 10)]), [[(0, 0), (10, 10)]])


class Views(unittest.TestCase):
    def test_no_geography_reports_it_and_draws_the_notice(self):
        items, diagnostics = draw('geo.outline@1')
        self.assertEqual([d['message'] for d in diagnostics], ['Declared geography is unavailable; supply local GeoJSON.'])
        self.assertTrue(any('Projection needs valid data' in texts(i) or 'Declared geography is unavailable; supply local GeoJSON.' in texts(i) for i in items))

    def test_outline_in_equirectangular_fits_the_area(self):
        items, diagnostics = draw('geo.outline@1', geography={'type': 'FeatureCollection', 'features': [SQUARE]}, method='equirectangular')
        self.assertEqual(diagnostics, [])
        shape = next(p for i in items for p in i['primitives'] if p['kind'] == 'path')
        # the square spans 10 degrees each way: fit = min(816, 480) / 10 deg in radians, so it is 480 tall, centred at x 480 and y 58 + 30 + 45 = 133
        self.assertEqual(shape['paint']['stroke'], '#8DA0B8')
        self.assertEqual(shape['paint']['fill'], '#FFFFFF')
        self.assertEqual(shape['paint']['fill-rule'], 'evenodd')
        numbers = [float(v) for v in shape['d'].replace('M', ' ').replace('L', ' ').replace('Z', ' ').replace(',', ' ').split()]
        xs, ys = numbers[0::2], numbers[1::2]
        self.assertAlmostEqual(max(ys) - min(ys), 480.0, places=2)
        self.assertAlmostEqual(max(xs) - min(xs), 480.0, places=2)
        self.assertAlmostEqual(min(xs), 32 + (896 - 480) / 2, places=2)
        self.assertAlmostEqual(min(ys), 58 + 30 + (590 - 100 - 480) / 2, places=2)

    def test_choropleth_colours_matched_features_and_warns_for_the_rest(self):
        rows = [{'region': 'A', 'value': 1}, {'region': 'B', 'value': 3}, {'region': 'Z', 'value': 2}]
        items, diagnostics = draw('geo.choropleth@1', rows, COLLECTION)
        self.assertEqual([d['message'] for d in diagnostics], ['Record Z has no geographic feature.'])
        self.assertEqual(diagnostics[0]['severity'], 'warning')
        fills = {i['primitives'][0]['paint']['fill'] for i in items if i['primitives'] and i['primitives'][0]['kind'] == 'path'}
        self.assertIn('rgb(229,240,251)', fills)           # the lowest value: the first colour of the default blue ramp, #E5F0FB
        self.assertIn('rgb(34,87,132)', fills)             # the highest value: #225784
        scale = next(i for i in items if any('1 → 3' in t for t in texts(i)))
        self.assertEqual(len([p for p in scale['primitives'] if p['kind'] == 'rect']), 20)

    def test_choropleth_without_a_record_for_a_feature_is_neutral_with_a_warning(self):
        items, diagnostics = draw('geo.choropleth@1', [{'region': 'A', 'value': 1}], COLLECTION)
        self.assertEqual([d['message'] for d in diagnostics], ['No record matches feature B.'])

    def test_choropleth_keys_must_be_unique_and_values_finite(self):
        _, diagnostics = draw('geo.choropleth@1', [{'region': 'A', 'value': 1}, {'region': 'A', 'value': 2}], COLLECTION)
        self.assertEqual([d['message'] for d in diagnostics], ['Choropleth keys must be unique with finite values.'])
        _, diagnostics = draw('geo.choropleth@1', [{'region': 'A', 'value': 'x'}], COLLECTION)
        self.assertEqual([d['message'] for d in diagnostics], ['Choropleth keys must be unique with finite values.'])

    def test_symbols_scale_the_area_with_the_size(self):
        rows = [{'longitude': 10, 'latitude': 20, 'n': 4}, {'longitude': -30, 'latitude': 5, 'n': 16}]
        items, diagnostics = draw('geo.symbols@1', rows, COLLECTION, size='n')
        self.assertEqual(diagnostics, [])
        circles = [i for i in items if i['primitives'] and i['primitives'][0]['kind'] == 'ellipse' and i['bounds']['width'] <= 32 and len(i['primitives']) == 1]
        self.assertEqual(sorted(round(i['bounds']['width'], 3) for i in circles), [16.0, 32.0])     # radius 16 * sqrt(size / 16): 8 and 16
        self.assertTrue(any(i['bounds']['width'] == 320 for i in items))                           # the symbol area scale

    def test_symbols_without_a_size_have_radius_four_and_a_bad_coordinate_is_reported(self):
        rows = [{'longitude': 10, 'latitude': 20}, {'longitude': 200, 'latitude': 0}]
        items, diagnostics = draw('geo.symbols@1', rows, COLLECTION)
        self.assertEqual([d['message'] for d in diagnostics], ['Geographic symbols require valid lon/lat and nonnegative finite size.'])
        self.assertIn(8.0, [i['bounds']['width'] for i in items])

    def test_cartesian_geometry_is_drawn_y_up_and_unrestricted(self):
        shape = {'type': 'Polygon', 'coordinates': [[[0, 0], [1000, 0], [1000, 500], [0, 0]]]}
        items, diagnostics = draw('geo.outline@1', geography=shape, method='cartesian')
        self.assertEqual(diagnostics, [])
        self.assertTrue(any('1 x/y features (y up); outlines are drawn shapes.' in ' '.join(texts(i)) for i in items))

    def test_a_longitude_out_of_range_is_refused(self):
        _, diagnostics = draw('geo.outline@1', geography={'type': 'Point', 'coordinates': [200, 0]})
        self.assertEqual([d['message'] for d in diagnostics], ['GeoJSON longitude/latitude must be finite and within range.'])

    def test_an_unknown_projection_or_mark_is_refused(self):
        self.assertEqual([d['message'] for d in draw('geo.outline@1', geography=SQUARE, method='bogus')[1]], ['Unsupported geographic projection bogus.'])
        self.assertEqual([d['message'] for d in draw('geo.outline@1', geography=SQUARE, mark='bogus')[1]], ['Geographic marks are outline, symbol or choropleth.'])

    def test_the_graticule_draws_before_the_features(self):
        items, _ = draw('geo.outline@1', geography=COLLECTION, graticule=True)
        names = [i.get('name') for i in items]
        paths = [i for i in items if i['primitives'] and i['primitives'][0]['kind'] == 'path']
        self.assertEqual(paths[0]['primitives'][0]['paint'].get('stroke-opacity'), 0.4)

    def test_the_ids_of_a_feature_come_from_id_then_the_name(self):
        features = chart_geo._features({'type': 'FeatureCollection', 'features': [SQUARE, SECOND, {'type': 'Feature', 'id': 7, 'geometry': {'type': 'Point', 'coordinates': [1, 2]}}]}, False)
        self.assertEqual([f.id for f in features], ['A', 'B', '7'])

    def test_geometry_errors_read_like_the_reference(self):
        for bad, message in (({'type': 'Nope'}, 'Unsupported GeoJSON geometry Nope.'),
                             ({'type': 'LineString', 'coordinates': [[0, 0]]}, 'A GeoJSON line requires at least two coordinates.'),
                             ({'type': 'Polygon', 'coordinates': [[[0, 0], [1, 1], [2, 2], [3, 3]]]}, 'GeoJSON polygon rings must be closed with at least four coordinates.'),
                             ({'type': 'Point', 'coordinates': ['a', 0]}, 'GeoJSON coordinates must be finite numbers.')):
            with self.assertRaises(chart_geo.GeoError) as caught:
                chart_geo._features(bad, False)
            self.assertEqual(str(caught.exception), message)

    def test_supplied_geography_is_found_by_the_reference_key(self):
        text = document('geo.outline@1').replace('view "view"', 'element "g" as "record"\n    with\n        id "g"\n        title "g"\n\nview "view"')
        text = text.replace('        projection\n            options\n', '        projection\n            options\n                geography "g"\n')
        refused = scene_module.build_scene(text)
        self.assertEqual([d['message'] for d in refused['diagnostics'] if d.get('message')], ['Declared geography is unavailable; supply local GeoJSON.'])
        built = scene_module.build_scene(text, geography={json.dumps(['', 'g'], separators=(',', ':')): COLLECTION})
        self.assertEqual([d for d in built['diagnostics'] if d.get('message')], [])
        self.assertTrue(any(i['primitives'] and i['primitives'][0]['kind'] == 'path' for i in built['items']))


if __name__ == '__main__':
    unittest.main()
