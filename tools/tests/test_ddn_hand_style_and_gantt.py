"""What the rules of four corrected drawings promise: the hand-drawn look (``rendering-handdrawn.md``), the newer parts of the Gantt chart
(``rendering-grid.md`` 14.11 to 14.15), proportional counting and calendars of the resource load (``rendering-resource-load.md`` 11 and 12) and the room
of a group title's band (``group-titles.md``)."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import fonts, gantt, groups, hand_style as hand, proc_load as load, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

INK = {'fill': 'none', 'stroke': '#475569', 'stroke-width': 1.5}
LINE = {'kind': 'path', 'd': 'M0,0H100', 'paint': INK}


def box(target='n1', x=0.0):
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': 0, 'width': 150, 'height': 70}, 'transform': [1, 0, 0, 1, x, 0], 'primitives': [
        {'kind': 'rect', 'bounds': {'x': 0, 'y': 0, 'width': 150, 'height': 70}, 'paint': {'fill': '#ffffff', 'stroke': '#475569', 'stroke-width': 1.2}},
        {'kind': 'text', 'runs': [{'text': 'Name', 'x': 5, 'y': 20, 'style': {'font-size': 16}}]}]}


def built(case):
    path, = glob.glob(str(conformance.CONFORMANCE / 'sbn' / (case + '-*.sbnd')))
    return scene.build_scene(Path(path).read_text(encoding='utf-8'))


def messages(case):
    return ' | '.join(str(d.get('message', '')) for d in built(case)['diagnostics'])


class TheHandDrawnLook(unittest.TestCase):
    HAND = {'look': 'handdrawn'}

    def test_the_worked_examples_of_the_chapter(self):
        seed = hand.primitive_seed(42, 1, 0)
        self.assertEqual(seed, 3260726775)
        unit = hand.unit_numbers(seed)
        self.assertEqual([unit() for _ in range(4)], [-0.6396484375, 0.19140625, -0.04296875, 0.6416015625])
        self.assertEqual([p['d'] for p in hand.redraw(LINE, 'content', seed, 1)],
                         ['M-0.41,0.77C33.1,1.29 66.62,0.65 100.14,0.54', 'M0.24,0.79C33.51,1.15 66.79,0.34 100.07,-1.18'])

    def test_only_the_outline_changes(self):
        before = box()
        after, = hand.apply([before], self.HAND, {})
        self.assertEqual(after['bounds'], before['bounds'])
        self.assertEqual(after['primitives'][-1], before['primitives'][-1])
        self.assertEqual([p['kind'] for p in after['primitives']], ['path', 'path', 'text'])
        self.assertEqual(after['primitives'][1]['paint']['fill'], 'none')                # the second pass never covers the first

    def test_the_same_document_always_has_the_same_wobble(self):
        draw = lambda target: [p.get('d') for p in hand.apply([box(target)], self.HAND, {})[0]['primitives']]
        self.assertEqual(draw('n1'), draw('renamed'))
        self.assertNotEqual(draw('n1'), [p.get('d') for p in hand.apply([box()], {**self.HAND, 'seed': 7}, {})[0]['primitives']])

    def test_an_element_can_have_the_look_alone_or_refuse_it(self):
        plain, drawn = hand.apply([box('a'), box('b', 200)], {}, {'b': self.HAND})
        self.assertEqual((plain['primitives'][0]['kind'], drawn['primitives'][0]['kind']), ('rect', 'path'))
        refused, = hand.apply([box('a')], self.HAND, {'a': {'look': 'classic'}})
        self.assertEqual(refused['primitives'][0]['kind'], 'rect')

    def test_an_unreadable_path_stays_as_it_is(self):
        odd = {'kind': 'path', 'd': 'M0,0L10', 'paint': INK}
        self.assertEqual(hand.redraw(odd, 'content', 1, 1), [odd])


class TheGanttChart(unittest.TestCase):
    def test_critical_tasks_have_no_slack(self):
        tasks, links = gantt.critical_path([(0, 4), (4, 9), (0, 3), (9, 9)], [(0, 1), (1, 3), (2, 3)])
        self.assertEqual((tasks, links), ({0, 1, 3}, {0, 1}))

    def test_a_cycle_has_no_critical_path(self):
        self.assertIsNone(gantt.critical_path([(0, 1), (1, 2)], [(0, 1), (1, 0)]))

    def test_the_legend_starts_a_new_line_when_the_room_ends(self):
        places, lines = gantt.legend_places([60, 60, 60], 200, 1)
        self.assertEqual(([line for _x, line in places], lines), ([0, 0, 1], 2))

    @unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
    def test_what_cannot_be_drawn_is_said(self):
        self.assertIn('Timeline dependencies form a cycle.', messages('2603'))
        self.assertIn('A window names a row that does not exist', messages('2606'))


class TheResourceLoad(unittest.TestCase):
    WEEK = {'start': 0, 'end': 6}                       # 1970-01-01 is a Thursday: two working days, a weekend, three working days

    def test_proportional_counting_gives_the_share_of_the_days(self):
        first, second = {'start': 0, 'end': 6}, {'start': 7, 'end': 13}
        self.assertEqual([load.contribution(2000, (3, 8), (3, 8), b, None, True) for b in (first, second)], [1333, 667])
        self.assertEqual([load.contribution(2000, (3, 8), (3, 8), b, None, False) for b in (first, second)], [2000, 2000])

    def test_a_day_off_cuts_the_capacity_of_its_week(self):
        self.assertEqual(load.bucket_capacity(4000, load.Calendar(), self.WEEK), 4000)
        self.assertEqual(load.bucket_capacity(4000, load.Calendar(days_off=[(0, 0)]), self.WEEK), 3200)
        self.assertEqual(load.bucket_capacity(4000, load.Calendar(days_off=[(0, 1), (1, 1)]), self.WEEK), 2400)

    def test_an_assignment_with_no_working_day_counts_nowhere(self):
        self.assertEqual(load.contribution(2000, (2, 3), (2, 3), self.WEEK, load.Calendar(), False), 0)

    def test_a_wrong_weekday_is_reported_and_the_usual_week_used(self):
        calendar, problems = load.read_calendar([1, 9], None)
        self.assertEqual((calendar.weekdays, len(problems)), ([1, 2, 3, 4, 5], 1))


class TheBandOfAGroup(unittest.TestCase):
    BOXES = {'a': (100, 0, 50, 50), 'b': (160, 100, 50, 50)}

    def region(self, name, member, side='left', **extra):
        return {'id': 'g' + member, 'name': name, 'title': {'side': side}, 'members': {'items': [{'id': member}]}, **extra}

    def test_all_lanes_share_one_edge_beyond_the_outermost_element(self):
        lanes = [self.region('One', 'a'), self.region('Two', 'b')]
        edges = groups.band_edges(lanes, self.BOXES)
        self.assertEqual(edges, {0: ('left', 42), 1: ('left', 42)})                      # 100 less the margin of 30 and the band of 28
        self.assertEqual(groups.with_edge(groups.frame_bounds(lanes[1], self.BOXES), edges[1]), (42, 60, 198, 120))

    def test_a_group_without_a_name_or_with_its_own_bounds_stays(self):
        own = {'bounds': {'x': 0, 'y': 0, 'width': 9, 'height': 9}}
        self.assertEqual(groups.band_edges([self.region('', 'a'), self.region('Own', 'b', **own), self.region('Top', 'b', 'top')], self.BOXES), {})

    def test_the_bpmn_types_put_the_title_on_the_left(self):
        self.assertEqual([groups.title_side({}, None, p) for p in ('bpmn.process@1', 'sbn@1')], ['left', 'top'])
        self.assertEqual(groups.title_side({'title': {'side': 'top'}}, None, 'bpmn.process@1'), 'top')


class TheWidthOfWideCharacters(unittest.TestCase):
    def test_a_full_width_character_the_font_does_not_hold_is_one_em(self):
        self.assertEqual(fonts.text_width('日本語', 'sans', 16), 48)


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_gantt_and_load_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        for profile, count in (('timeline.gantt@1', 40), ('resource.load@1', 26)):
            mine = [n for n in names if conformance.profile_of(n) == profile]
            self.assertEqual(len(mine), count)
            self.assertEqual({n: v for n in mine if (v := conformance.verdict(n)) != 'ok'}, {})


if __name__ == '__main__':
    unittest.main()
