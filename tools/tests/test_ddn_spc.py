"""The control chart (``spc.chart@1``, cases 1201 to 1220) against the DDN reference scenes (``rendering-control-chart.md``, ``profiles/src/spc.ts``) and the
statistics of ``SPC-RULES.md`` through ``proc_spc.compute`` / ``spc_range``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_spc  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def points(*values, labels=None):
    return [{'key': 'p%d' % i, 'title': 'T%d' % i, 'label': (labels[i] if labels else str(i + 1)), 'value': v, 'note': None} for i, v in enumerate(values)]


def codes(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_control_chart_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'spc.chart@1']
        self.assertEqual(len(names), 20)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Statistics(unittest.TestCase):
    def test_limits_flags_and_caption(self):
        r = proc_spc.compute(points(10, 11, 10, 12, 30), None, 4)
        self.assertEqual(r['baseline'], 4)
        self.assertAlmostEqual(r['xbar'], 10.75)
        self.assertAlmostEqual(r['mrbar'], 4 / 3, places=9)
        self.assertEqual([p['flagged'] for p in r['points']], [False, False, False, False, True])
        self.assertEqual(proc_spc.spc_caption(r['valid'], r['baseline'], r['flagged']), '5 points, 4 in the baseline, 1 outside the limits')
        self.assertEqual(proc_spc.spc_caption(1, 0, 0), '1 point, 0 in the baseline, 0 outside the limits')

    def test_moving_range_joins_valid_points_across_a_gap(self):
        r = proc_spc.compute(points(1, None, 4, 'x', 6), None, None)
        self.assertEqual([p['mr'] for p in r['points']], [None, None, 3, None, 2])
        found = codes(r)
        self.assertIn(('SBN-SPC-VALUE', 'error', 'p3'), found)
        self.assertIn(('SBN-SPC-VALUE', 'warning', 'p1'), found)

    def test_unusable_baseline_computes_nothing(self):
        for option in (1, 9, 2.5, 'x'):
            r = proc_spc.compute(points(1, 2, 3), None, option)
            self.assertIsNone(r['ucl'])
            self.assertEqual(r['baseline'], 0)
            self.assertIn(('SBN-SPC-BASELINE', 'error', None), codes(r))
        self.assertEqual(proc_spc.compute(points(1, 2, 3), None, 'x')['bad_baseline'], 'x')

    def test_too_few_points_and_duplicates_and_empty(self):
        self.assertIn(('SBN-SPC-BASELINE', 'warning', None), codes(proc_spc.compute(points(5), None, None)))
        self.assertIn(('SBN-SPC-EMPTY', 'warning', None), codes(proc_spc.compute([], None, None)))
        self.assertIn(('SBN-SPC-DUPLICATE', 'warning', 'p1'), codes(proc_spc.compute(points(1, 2, labels=['A', 'a']), None, None)))

    def test_number_text_is_never_negative_zero(self):
        self.assertEqual(proc_spc.spc_number(-0.00001), '0')
        self.assertEqual(proc_spc.spc_number(10.06666), '10.0667')
        self.assertEqual(proc_spc.spc_number(3.0), '3')


class Axis(unittest.TestCase):
    def test_ranges_of_the_chapter_table(self):
        self.assertEqual(proc_spc.spc_range(8.3, 11.9)[:3], (8, 12, 1))
        self.assertEqual(proc_spc.spc_range(7, 7)[3], [6, 6.5, 7, 7.5, 8])
        self.assertEqual(proc_spc.spc_range(-5.44, 1.5)[3], [-6, -4, -2, 0, 2])


if __name__ == '__main__':
    unittest.main()
