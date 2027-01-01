"""The spaghetti diagram (``spag.diagram@1``, cases 1271 to 1300) against the DDN reference scenes (``rendering-spaghetti.md``, ``profiles/src/spag.ts``,
``SPAG-RULES.md``): the checks and the lengths through ``proc_spag.analyse`` and the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_spag  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def place(key, centre=None, **extra):
    return {'key': key, 'title': key, 'kind': None, 'centre': centre, **extra}


def step(key, a, b, **extra):
    return {'key': key, 'from': a, 'to': b, 'kind': None, 'path': None, 'order': None, 'note': None, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_spaghetti_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'spag.diagram@1']
        self.assertEqual(len(names), 30)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Numbers(unittest.TestCase):
    def test_number_rounds_half_up_and_drops_zeros(self):
        self.assertEqual([proc_spag.number(v) for v in (124.4340, 53.47, 19.0, 0.005, 2.5)], ['124.43', '53.47', '19', '0.01', '2.5'])

    def test_caption_uses_singular_for_one(self):
        self.assertEqual(proc_spag.caption(1, 1, 1), '1 place, 1 alternative, 1 step')
        self.assertEqual(proc_spag.caption(6, 2, 11), '6 places, 2 alternatives, 11 steps')

    def test_scale_reads_numbers_and_numeric_text(self):
        self.assertEqual(proc_spag.spag_scale(0.05, ' m ')['value'], 0.05)
        self.assertEqual(proc_spag.spag_scale('0.5', 'm')['value'], 0.5)
        self.assertIsNone(proc_spag.spag_scale(0, 'm')['value'])
        self.assertTrue(proc_spag.spag_scale('abc', None)['written'])


class Checks(unittest.TestCase):
    def test_lengths_alternatives_and_the_length_text(self):
        r = proc_spag.analyse([place('a', (0, 0)), place('b', (30, 40)), place('c')], [step('s1', 'a', 'b', path='x'), step('s2', 'b', 'c', path='y')], 0.5, 'm')
        self.assertEqual([i['code'] for i in r['issues']], [])
        first, second = r['alternatives']
        self.assertEqual((first['units'], first['notMeasured'], second['notMeasured']), (50.0, 0, 1))
        self.assertEqual(proc_spag.length_text(first, r['scale']), '25 m')
        self.assertEqual(proc_spag.length_text(second, r['scale']), 'not measured')

    def test_uncalibrated_text_and_unmeasured_count(self):
        r = proc_spag.analyse([place('a', (0, 0)), place('b', (3, 4)), place('c')], [step('s1', 'a', 'b'), step('s2', 'b', 'c')])
        self.assertEqual(proc_spag.length_text(r['alternatives'][0], r['scale']), '5 drawing units (uncalibrated) (1 step not measured)')

    def test_scale_checks(self):
        self.assertIn(('SBN-SPAG-SCALE', 'error', 'view'), found(proc_spag.analyse([], [], 0, 'm')))
        self.assertIn(('SBN-SPAG-SCALE', 'warning', 'view'), found(proc_spag.analyse([], [], 2, None)))
        self.assertIn(('SBN-SPAG-SCALE', 'warning', 'view'), found(proc_spag.analyse([], [], None, 'm')))

    def test_kind_step_and_order_checks(self):
        r = proc_spag.analyse([place('a'), place('b'), place('n', kind='note')],
                              [step('k', 'a', 'b', kind='move'), step('e', 'a', 'n'), step('self', 'a', 'a'), step('o', 'a', 'b', order='1.5')])
        codes = found(r)
        self.assertIn(('SBN-SPAG-KIND', 'error', 'n'), codes)
        self.assertIn(('SBN-SPAG-KIND', 'error', 'k'), codes)
        self.assertIn(('SBN-SPAG-STEP', 'error', 'e'), codes)
        self.assertIn(('SBN-SPAG-STEP', 'error', 'self'), codes)
        self.assertIn(('SBN-SPAG-STEP', 'error', 'o'), codes)
        self.assertEqual([u['why'] for u in r['unread']], ['kind move', 'an end is not a place', 'from a place to itself'])

    def test_order_duplicate_and_broken_path(self):
        r = proc_spag.analyse([place('a'), place('b'), place('c'), place('a2', title='A')],
                              [step('s1', 'a', 'b', order=1), step('s2', 'a', 'b', order=1), step('s3', 'c', 'a', order=2)])
        codes = found(r)
        self.assertIn(('SBN-SPAG-ORDER', 'warning', 's2'), codes)
        self.assertIn(('SBN-SPAG-DUPLICATE', 'warning', 's2'), codes)
        self.assertIn(('SBN-SPAG-ORDER', 'warning', 's3'), codes)

    def test_empty_messages(self):
        self.assertEqual(found(proc_spag.analyse([], [])), [('SBN-SPAG-EMPTY', 'warning', 'view')])
        self.assertEqual(proc_spag.analyse([place('a')], [])['issues'][0]['message'], 'No step is written')

    def test_duplicate_titles(self):
        r = proc_spag.analyse([place('a', title='Dock'), place('b', title=' dock')], [])
        self.assertIn(('SBN-SPAG-DUPLICATE', 'warning', 'b'), found(r))


if __name__ == '__main__':
    unittest.main()
