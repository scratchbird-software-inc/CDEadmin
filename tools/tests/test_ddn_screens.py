"""Screen wireframes and flows (``WIREFRAME-RULES.md``) and dimensional models (``DIMENSIONAL-RULES.md``): what the rules promise, and the starter of each
type."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import proc_dimensional_star as star, scene  # noqa: E402

STARTERS = Path(scene.__file__).resolve().parent / 'starters'
TYPES = ('wireframe.ui@1', 'wireframe.ui@2', 'wireframe.flow@1', 'dimensional.star@1', 'erd.crowfoot@1', 'concept.map@1')


def starter(name):
    return (STARTERS / (name + '.sbnd')).read_text(encoding='utf-8')


def drawn(text):
    result = scene.build_scene(text)
    return result, {d['code'] for d in result['diagnostics'] if d.get('severity') in ('error', 'warning')}


def words(result, target=None):
    return [r['text'] for i in result['items'] if target in (None, i['target']) for p in i['primitives'] for r in p.get('runs', ())]


def box(result, target, layer='content'):
    return next(i['bounds'] for i in result['items'] if i['target'] == target and i['layer'] == layer)


class Starters(unittest.TestCase):
    def test_every_starter_draws_without_a_fault(self):
        for name in TYPES:
            with self.subTest(name):
                result, faults = drawn(starter(name))
                self.assertEqual(faults, set())
                self.assertGreater(len(result['items']), 4)


class Screens(unittest.TestCase):
    def test_a_closed_dropdown_shows_its_first_option_only(self):
        result, _ = drawn(starter('wireframe.ui@2'))
        self.assertEqual(words(result, 'status'), ['All statuses'])

    def test_a_grid_has_its_columns_and_type_hints(self):
        result, _ = drawn(starter('wireframe.ui@2'))
        self.assertLessEqual({'Open orders', 'Customer', 'decimal'}, set(words(result, 'grid')))

    def test_a_region_is_a_fraction_of_its_image(self):
        result, _ = drawn(starter('wireframe.ui@2'))
        image, region = box(result, 'map'), box(result, 'stop')
        self.assertAlmostEqual(region['x'], image['x'] + 0.62 * image['width'])
        self.assertAlmostEqual(region['height'], 0.27 * image['height'])

    def test_controls_stand_in_their_screen_and_screens_side_by_side(self):
        result, _ = drawn(starter('wireframe.flow@1'))
        home, recipe, cook, back = box(result, 'home', 'frames'), box(result, 'recipe', 'frames'), box(result, 'cook'), box(result, 'back')
        self.assertLess(home['x'] + home['width'], recipe['x'])
        self.assertTrue(recipe['x'] < cook['x'] and cook['x'] + cook['width'] < recipe['x'] + recipe['width'])
        self.assertLess(cook['y'] + cook['height'], back['y'])

    def test_an_arrow_from_a_region_starts_at_its_edge_and_shows_the_address(self):
        result, _ = drawn(starter('wireframe.flow@1'))
        region, arrow = box(result, 'offer'), box(result, 'n2', 'relations')
        self.assertAlmostEqual(arrow['x'], region['x'] + region['width'])
        self.assertIn('click \u00b7 /today', words(result, 'n2'))

    def test_the_warnings_of_the_rules(self):
        text = starter('wireframe.ui@2')
        unscoped = text.replace('                    id "orders"\n                members', '                    id "find"\n                members')
        self.assertIn('SBN-UI-FRAME', drawn(unscoped)[1])
        self.assertIn('SBN-UI-REGION', drawn(text.replace('as "ui.input"', 'as "ui.region"'))[1])
        flow = starter('wireframe.flow@1')
        self.assertIn('navigation-target', drawn(flow.replace('element "timer" as "ui.frame"', 'element "timer" as "ui.label"'))[1])


class Dimensional(unittest.TestCase):
    def test_measures_come_before_keys_with_their_tags(self):
        found = words(drawn(starter('dimensional.star@1'))[0], 'sales')
        self.assertLess(found.index('Measures'), found.index('Keys'))
        self.assertLessEqual({'one row per order line', 'non', 'DD'}, set(found))

    def test_roll_ups_are_drawn_in_the_box_and_references_outside_it(self):
        result, _ = drawn(starter('dimensional.star@1'))
        lines = {i['target'] for i in result['items'] if i['layer'] == 'relations'}
        self.assertEqual(lines, {'r1', 'r2', 'r3', 'r4', 'r5'})
        self.assertIn('ship date', words(result, 'r2'))

    def test_a_cycle_of_levels_is_drawn_as_arrows(self):
        text = starter('dimensional.star@1')
        head, tail = text.split('relation "p5" as "part"')                   # quarter to year becomes quarter to day
        result, faults = drawn(head + 'relation "p5" as "part"' + tail.replace('"date_year"', '"date_day"', 1))
        self.assertEqual(faults, {'SBN-DIM-LEVEL'})
        self.assertIn('p5', {i['target'] for i in result['items'] if i['layer'] == 'relations'})

    def test_branches_take_their_own_lanes(self):
        tree = star.level_tree(list('dwmqy'), [('d', 'w'), ('w', 'y'), ('d', 'm'), ('m', 'q'), ('q', 'y')])
        self.assertEqual(tree.order, list('dwmqy'))
        self.assertEqual(tree.width, 2)
        self.assertEqual(len(tree.paths), 5)
        self.assertIsNone(star.level_tree(['a', 'b'], [('a', 'b'), ('b', 'a')]))


class Emptiness(unittest.TestCase):
    def test_a_view_that_lists_nothing_shows_nothing(self):
        for name in ('wireframe.flow@1', 'dimensional.star@1'):
            view = 'view "view" as "%s"\n    with\n        selection\n            include empty list\n' % name
            result, faults = drawn('version sbnd_v1.00\n\nelement "a" as "fact"\n\n' + view)
            self.assertEqual((len(result['items']), faults), (1, set()))


if __name__ == '__main__':
    unittest.main()
