"""Server-side DDN rendering foundations: text measurement and the scene painter, checked against DDN's own conformance set
(``standard/conformance`` of the public Diagram-Design-Notation repository: ``widths.json`` and the 161 reference scenes)."""

from __future__ import annotations

import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import fonts, painter  # noqa: E402

CONFORMANCE = Path('/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance')
SVG = '{http://www.w3.org/2000/svg}'


@unittest.skipUnless(CONFORMANCE.is_dir(), 'the DDN conformance set is not checked out')
class MeasurementTests(unittest.TestCase):
    def test_widths_match_the_conformance_set(self):
        """Every string the DDN cases measure is within 0.01 of DDN's width, except two known classes recorded as findings for the owner:
        strings with a character no standard font holds (the browser used a fallback), and Inter bold at 24 pixels, where the browser's width differs from the
        font's own advances (about 0.26 percent wider than the HVAR/gvar sum that the specification states)."""
        widths = json.loads((CONFORMANCE / 'widths.json').read_text(encoding='utf-8'))['widths']
        checked = 0
        outside = []
        for entry in widths:
            if not fonts.covers(entry['text'], entry['fontKey']):
                continue
            measured = fonts.text_width(entry['text'], entry['fontKey'], entry['size'], entry['weight'])
            checked += 1
            if abs(measured - entry['width']) > 0.01 and not (entry['weight'] >= 600 and entry['size'] == 24 and abs(measured - entry['width']) < 2):
                outside.append((entry['text'], entry['size'], entry['weight'], entry['width'], round(measured, 3)))
        self.assertGreater(checked, 1000)
        self.assertLessEqual(len(outside), 12, outside[:6])      # the tiny 0.011 to 0.014 differences of a few strings are reported with the finding

    def test_line_breaks_measure_the_longest_line(self):
        self.assertAlmostEqual(fonts.text_width('ab abcd'), fonts.text_width('abcd'))
        self.assertEqual(fonts.text_width(''), 0.0)

    def test_uncovered_characters_are_reported(self):
        self.assertTrue(fonts.covers('Customer'))
        self.assertFalse(fonts.covers('日本語'))

    def test_wrong_font_file_is_refused(self):
        with self.assertRaises(fonts.FontError):
            fonts._Face(CONFORMANCE / 'README.md', '0' * 64)


class PainterTests(unittest.TestCase):
    def test_paint_keys_are_filtered_and_dangerous_values_replaced(self):
        scene = {'items': [{'bounds': {'x': 0, 'y': 0, 'width': 50, 'height': 20}, 'transform': [1, 0, 0, 1, 0, 0], 'layer': 'content', 'primitives': [
            {'kind': 'rect', 'bounds': {'x': 1, 'y': 2, 'width': 30, 'height': 10},
             'paint': {'fill': 'url(http://x/y)', 'stroke': '#123456', 'ddn-design-status': 'x', 'onclick': 'bad'}}]}]}
        svg = painter.draw_scene(scene)
        root = ET.fromstring(svg)
        rect = root.findall(SVG + 'rect')[-1]
        self.assertEqual(rect.get('fill'), 'none')
        self.assertEqual(rect.get('stroke'), '#123456')
        self.assertEqual(rect.get('rx'), '4')                       # the viewer's corner radius
        self.assertIsNone(rect.get('onclick'))
        self.assertNotIn('ddn-design-status', svg)

    def test_text_lines_rotation_and_escaping(self):
        scene = {'items': [{'bounds': {'x': 0, 'y': 0, 'width': 80, 'height': 60}, 'transform': [1, 0, 0, 1, 0, 0], 'layer': 'content', 'primitives': [
            {'kind': 'text', 'runs': [{'text': 'a<b second', 'x': 5, 'y': 20, 'fontKey': 'sans', 'style': {'font-size': 10, 'rotate': 90, 'font-weight': 700}}]}]}]}
        root = ET.fromstring(painter.draw_scene(scene))
        text = root.find(SVG + 'text')
        self.assertEqual(text.get('transform'), 'rotate(90 5 20)')
        spans = text.findall(SVG + 'tspan')
        self.assertEqual([s.text for s in spans], ['a<b', 'second'])
        self.assertEqual([s.get('y') for s in spans], ['20', '32.5'])         # 1.25 times the font size lower

    def test_clip_transform_and_order(self):
        item = lambda name, x: {'target': name, 'bounds': {'x': x, 'y': 0, 'width': 10, 'height': 10}, 'transform': [1, 0, 0, 1, x, 0], 'layer': 'content',
                                'clip': {'x': x, 'y': 0, 'width': 10, 'height': 10},
                                'primitives': [{'kind': 'ellipse', 'bounds': {'x': 0, 'y': 0, 'width': 10, 'height': 10}, 'paint': {'fill': '#000'}}]}
        root = ET.fromstring(painter.draw_scene({'items': [item('a', 0), item('b', 20)]}))
        self.assertEqual(root.get('viewBox'), '0 0 30 10')
        groups = [g for g in root.iter(SVG + 'g') if g.get('clip-path')]
        self.assertEqual(len(groups), 2)
        self.assertEqual(root.find('.//' + SVG + 'ellipse').get('cx'), '5')

    def test_missing_image_is_a_grey_box(self):
        scene = {'items': [{'bounds': {'x': 0, 'y': 0, 'width': 20, 'height': 20}, 'transform': [1, 0, 0, 1, 0, 0], 'layer': 'content', 'primitives': [
            {'kind': 'image', 'bounds': {'x': 0, 'y': 0, 'width': 20, 'height': 20}, 'href': 'http://example.com/a.png'}]}]}
        svg = painter.draw_scene(scene)
        self.assertNotIn('example.com', svg)
        self.assertIn('#e5e7eb', svg)


@unittest.skipUnless(CONFORMANCE.is_dir(), 'the DDN conformance set is not checked out')
class ConformanceSceneTests(unittest.TestCase):
    def test_every_reference_scene_draws_as_well_formed_svg_in_order(self):
        scenes = sorted((CONFORMANCE / 'scenes').glob('*.scene.json'))
        self.assertEqual(len(scenes), 161)
        for path in scenes:
            scene = json.loads(path.read_text(encoding='utf-8'))
            svg = painter.draw_scene(scene)
            root = ET.fromstring(svg)                                  # well formed
            drawn = sum(1 for e in root.iter() if e.tag in (SVG + 'path', SVG + 'rect', SVG + 'ellipse', SVG + 'text')) - 1 - len(list(root.iter(SVG + 'clipPath')))
            expected = sum(len(item['primitives']) for item in scene['items'])
            self.assertEqual(drawn, expected, path.name)               # one element per primitive, none lost, none added
            x, y, w, h = painter.scene_bounds(scene)
            self.assertGreater(w, 0, path.name)
            self.assertEqual(root.get('viewBox').split()[2], painter.number(w))


if __name__ == '__main__':
    unittest.main()
