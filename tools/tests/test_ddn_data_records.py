"""The data and record diagrams (``chebotko.conceptual@1``, ``chebotko.logical@1``, ``olap.cube@1``, ``prov.record@1``, ``runlin.record@1`` and ``val.plan@1``)
against the reference scenes of the notation, and what their rules promise: the counts, the cells of a cube, the matches and the diagnostics."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_chebotko_conceptual as conceptual, proc_olap_cube as olap, proc_prov_record as prov, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = {'chebotko.conceptual@1': 12, 'chebotko.logical@1': 9, 'olap.cube@1': 52, 'prov.record@1': 30, 'runlin.record@1': 23, 'val.plan@1': 24}


def issues(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity']) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-')]


def texts(case):
    built = scene.build_scene((conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text())
    return [run['text'] for item in built['items'] for p in item['primitives'] if p['kind'] == 'text' for run in p['runs']]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_matches(self):
        names = sorted(f[:-5] for f in os.listdir(conformance.CONFORMANCE / 'sbn') if f.endswith('.sbnd'))
        mine = [n for n in names if conformance.profile_of(n) in CASES]
        for profile, count in CASES.items():
            with self.subTest(profile):
                cases = [n for n in mine if conformance.profile_of(n) == profile]
                self.assertEqual(len(cases), count)
                self.assertEqual([n for n in cases if conformance.verdict(n) != 'ok'], [])

    def test_a_wrong_value_is_an_error_and_what_may_be_unfinished_is_a_warning(self):
        for case, code, severity in (
                ('1938-olap-dimension-kind', 'SBN-OLAP-DIMENSION', 'error'), ('1943-olap-member-duplicate', 'SBN-OLAP-MEMBER', 'error'),
                ('1955-olap-fact-same', 'SBN-OLAP-FACT', 'error'), ('1933-olap-fact-lacking', 'SBN-OLAP-FACT', 'warning'),
                ('1963-olap-outside-dimension', 'SBN-OLAP-OUTSIDE', 'error'), ('1763-prov-type-unknown', 'SBN-PROV-TYPE', 'error'),
                ('1764-prov-type-missing', 'SBN-PROV-TYPE', 'warning'), ('1757-prov-wrong-kinds', 'SBN-PROV-KINDS', 'warning'),
                ('1715-runlin-state-unknown', 'SBN-RUNLIN-STATE', 'error'), ('1713-runlin-event-state', 'SBN-RUNLIN-EVENTSTATE', 'warning'),
                ('1664-val-result-unknown', 'SBN-VAL-RESULT', 'error'), ('1662-val-passed-outstanding', 'SBN-VAL-PASSED', 'warning')):
            with self.subTest(case):
                self.assertEqual({s for c, s in issues(case) if c == code}, {severity})

    def test_a_missing_value_is_a_warning_in_a_draft_and_an_error_in_a_review(self):
        for case, code in (('1957-olap-view-rows-missing', 'SBN-OLAP-VIEW'), ('1767-prov-no-record', 'SBN-PROV-RECORD'),
                           ('1766-prov-kind-missing', 'SBN-PROV-KIND'), ('1720-runlin-no-record', 'SBN-RUNLIN-RECORD'), ('1670-val-no-use', 'SBN-VAL-PLAN')):
            with self.subTest(case):
                self.assertEqual([s for c, s in issues(case) if c == code], ['warning'])
                self.assertEqual([s for c, s in issues(case, review=True) if c == code], ['error'])

    def test_a_circle_of_derived_relations_is_reported_once(self):
        self.assertEqual(issues('1759-prov-cycle').count(('SBN-PROV-CYCLE', 'warning')), 1)

    def test_what_cannot_be_read_is_listed_and_not_counted(self):
        self.assertIn('Something nobody classified (no kind written)', texts('1666-val-kind-missing'))
        self.assertIn('1 scenario: passed 1; 1 stakeholder', texts('1666-val-kind-missing'))
        self.assertIn(olap.NO_PIVOT, texts('1958-olap-view-not-dimension'))


class EmptyViews(unittest.TestCase):
    def test_a_view_with_nothing_in_it_still_says_what_is_missing(self):
        for profile, missing, empty in (('olap.cube@1', 'SBN-OLAP-VIEW', 'SBN-OLAP-EMPTY'), ('prov.record@1', 'SBN-PROV-RECORD', 'SBN-PROV-EMPTY'),
                                        ('runlin.record@1', 'SBN-RUNLIN-RECORD', 'SBN-RUNLIN-EMPTY'), ('val.plan@1', 'SBN-VAL-PLAN', 'SBN-VAL-EMPTY')):
            text = 'version sbnd_v1.00\n\nview "v" as "%s"\n    with\n        id "v"\n        title "Nothing"\n' % profile
            for review, severity in ((False, 'warning'), (True, 'error')):
                with self.subTest(profile, review=review):
                    found = {(d['code'], d.get('severity')) for d in scene.build_scene(text, review=review)['diagnostics']}
                    self.assertLessEqual({(missing, severity), (empty, 'warning')}, found)


class CubeCells(unittest.TestCase):
    def test_one_rule_makes_every_cell(self):
        self.assertEqual([olap.aggregate(w, [2, 3.5]) for w in olap.AGGREGATIONS], ['5.5', '2', '2', '3.5', 'n/a'])
        self.assertEqual([olap.aggregate(w, []) for w in olap.AGGREGATIONS], [''] * 5)
        self.assertEqual((olap.aggregate('none', [7.0]), olap.aggregate('sum', [1.005, 0]), olap.aggregate('sum', [0.1, 0.2])), ('7', '1.01', '0.3'))

    def test_members_on_a_circle_of_parents_stand_at_the_top(self):
        a, b, c = (olap.Member(k, k, '') for k in 'abc')
        a.parent, b.parent, c.parent = b, a, b
        tree, cycle = olap.build_tree([a, b, c])
        self.assertEqual([(m.key, m.depth) for m in tree], [('a', 0), ('b', 0), ('c', 1)])
        self.assertEqual([m.key for m in cycle], ['a', 'b'])

    def test_a_part_without_a_name_or_a_value_does_not_read(self):
        self.assertEqual([p[1:] for p in olap.pairs('A = 1, B, =2, C=, D=1=2')], [('A', '1'), ('', ''), ('', ''), ('', ''), ('', '')])


class Lines(unittest.TestCase):
    @staticmethod
    def boxes(band, count):
        return [prov.Box(prov.r.Element('%d-%d' % (band, i), '', 'entity', {}), band, 200.0 * i, 180.0 * band, 150.0, 100.0) for i in range(count)]

    def test_two_ends_on_one_edge_stay_apart(self):
        bands = [self.boxes(b, 3) for b in range(3)]
        lines = prov.Lines(bands)
        ends = [lines.add(bands[1][1], bands[2][k])[0][0] for k in (0, 1, 2)]
        self.assertEqual(len(set(ends)), 3)
        self.assertGreaterEqual(min(abs(a - b) for a in ends for b in ends if a != b), prov.APART)

    def test_a_line_past_the_middle_band_takes_the_gap(self):
        bands = [self.boxes(0, 1), self.boxes(1, 2), self.boxes(2, 2)]
        lines = prov.Lines(bands)
        self.assertTrue(lines.meets((75.0, 360.0), (75.0, 100.0)))
        self.assertFalse(lines.meets(*lines.add(bands[2][1], bands[0][0])))

    def test_a_badge_keeps_clear_of_the_other_lines(self):
        lines = prov.Lines([[], [], []])
        for line in (((0.0, 0.0), (200.0, 0.0)), ((100.0, -50.0), (100.0, 50.0))):
            lines.keep(line)
        self.assertEqual(lines.badge(0), (116.0, 0.0))                 # 14 clear of the crossing line, in steps of 4 from the middle
        self.assertEqual(prov.near_line((0.0, 0.0), (1.0, 0.0), (100.0, 14.0), (150.0, 14.0), 14.0), None)

    def test_a_circle_is_found_without_following_every_path(self):
        self.assertTrue(prov.has_cycle([('a', 'b'), ('b', 'c'), ('c', 'a')]))
        self.assertFalse(prov.has_cycle([('a', 'b'), ('a', 'c'), ('b', 'c')]))


class Row(unittest.TestCase):
    def test_related_entities_are_neighbours(self):
        order = conceptual.order_of(4, [(0, 3), (3, 1)])
        at = {e: i for i, e in enumerate(order)}
        self.assertEqual(sorted(order), [0, 1, 2, 3])
        self.assertEqual((abs(at[0] - at[3]), abs(at[3] - at[1])), (1, 1))


if __name__ == '__main__':
    unittest.main()
