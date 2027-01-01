"""The house of quality (``qfd.house@1``, cases 1221 to 1245) against the DDN reference scenes: the links, the importance and the checks of ``QFD-RULES.md``
through ``proc_qfd.analyse`` and the conformance of every case."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_qfd  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def item(key, kind, **extra):
    return {'key': key, 'title': key, 'kind': kind, **extra}


def codes(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_house_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')) if conformance.profile_of(os.path.basename(f)[:-5]) == 'qfd.house@1')
        self.assertEqual(len(names), 25)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Importance(unittest.TestCase):
    def house(self, links, weight=5):
        return proc_qfd.analyse([item('n', 'need', weight=weight, links=links), item('a', 'characteristic', title='Wall'), item('b', 'characteristic', title='Seal')], [], 'legend')

    def test_importance_is_weight_times_cell_and_links_split_at_the_last_colon(self):
        r = self.house('wall: 9, Seal:3')
        self.assertEqual([c['importance'] for c in r['chars']], [45, 15])
        self.assertEqual(r['issues'], [])
        self.assertEqual(self.house('Wall:Seal:3')['chars'][0]['importance'], 0)

    def test_parts_not_read_off_the_house_and_repeated(self):
        r = self.house('Wall:9, Wall:1, Nope:2, Seal:-1, junk')
        n = r['needs'][0]
        self.assertEqual((n['repeated'], n['off_house'], n['not_read']), (['Wall:1'], ['Nope:2'], ['Seal:-1', 'junk']))
        self.assertEqual([c['importance'] for c in r['chars']], [45, 0])
        self.assertEqual(sorted(c for c, _s, _t in codes(r)), ['SBN-QFD-DUPLICATE', 'SBN-QFD-LINKS', 'SBN-QFD-LINKS'])

    def test_weights_that_add_nothing(self):
        self.assertEqual(self.house('Wall:9', None)['chars'][0]['importance'], 0)
        self.assertIn(('SBN-QFD-WEIGHT', 'warning', 'n'), codes(self.house('Wall:9', None)))
        bad = self.house('Wall:9', 'heavy')
        self.assertIn(('SBN-QFD-WEIGHT', 'error', 'n'), codes(bad))
        self.assertEqual(bad['needs'][0]['written'], 'heavy')
        self.assertIn(('SBN-QFD-WEIGHT', 'error', 'n'), codes(self.house('Wall:9', -1)))

    def test_rounding_and_numbers_as_drawn(self):
        self.assertEqual(proc_qfd.number(0.00004), '0')
        self.assertEqual(proc_qfd.number(1.23456), '1.2346')
        self.assertEqual(proc_qfd.number(-0.0), '0')
        self.assertEqual(proc_qfd.number(51.0), '51')
        r = proc_qfd.analyse([item('n', 'need', weight=0.1, links='A:3, B:3'), item('a', 'characteristic', title='A'), item('b', 'characteristic', title='B')], [], 'x')
        self.assertEqual(sorted(c['importance'] for c in r['chars']), [0.3, 0.3])
        self.assertEqual([proc_qfd.band(v) for v in (1, 3, 9, 5, 0, 0.5)], [1, 3, 9, 0, 0, 0])
        self.assertEqual(proc_qfd.caption(1, 1), '1 need, 1 characteristic')
        self.assertEqual(proc_qfd.caption(0, 2), '0 needs, 2 characteristics')


class Checks(unittest.TestCase):
    def test_kinds_directions_and_the_empty_house(self):
        r = proc_qfd.analyse([item('x', 'wish'), item('y', None), item('c', 'characteristic', direction='sideways')], [], None)
        self.assertEqual(sorted(codes(r)), sorted([('SBN-QFD-KIND', 'error', 'x'), ('SBN-QFD-KIND', 'warning', 'y'), ('SBN-QFD-DIRECTION', 'error', 'c'),
                                                   ('SBN-QFD-EMPTY', 'warning', 'view'), ('SBN-QFD-STRENGTHS', 'warning', 'view')]))
        self.assertEqual([u['kind'] for u in r['unplaced']], ['wish', ''])
        self.assertEqual(r['chars'][0]['direction'], '')
        self.assertEqual(r['chars'][0]['bad_direction'], 'sideways')

    def test_correlations(self):
        things = [item('a', 'characteristic'), item('b', 'characteristic'), item('n', 'need', weight=1)]
        links = [{'key': 'l1', 'from': 'b', 'to': 'a', 'correlation': 'negative'}, {'key': 'l2', 'from': 'a', 'to': 'b', 'correlation': 'positive'},
                 {'key': 'l3', 'from': 'a', 'to': 'a', 'correlation': 'positive'}, {'key': 'l4', 'from': 'a', 'to': 'n', 'correlation': 'positive'},
                 {'key': 'l5', 'from': 'a', 'to': 'b'}, {'key': 'l6', 'from': 'a', 'to': 'b', 'correlation': 'maybe'}]
        r = proc_qfd.analyse(things, links, 's')
        self.assertEqual(r['roof'], [{'key': 'l1', 'i': 0, 'j': 1, 'sign': '-'}])
        self.assertEqual([s['key'] for s in r['skipped']], ['l3', 'l4', 'l5', 'l6'])
        got = {(c, s, t) for c, s, t in codes(r)}
        self.assertIn(('SBN-QFD-DUPLICATE', 'warning', 'l2'), got)
        self.assertIn(('SBN-QFD-CORRELATION', 'warning', 'l5'), got)
        self.assertIn(('SBN-QFD-CORRELATION', 'error', 'l6'), got)


if __name__ == '__main__':
    unittest.main()
