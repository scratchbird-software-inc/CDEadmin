"""The nominal group technique record (``ngt.record@1``, cases 1113 to 1134) against the DDN reference scenes: the lists, sums and checks of ``NGT-RULES.md``
through ``proc_ngt.analyse`` and the arithmetic of the numbers through ``proc_ngt.number_text``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_ngt  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def lst(key, *members, title=None, kind=None):
    return {'key': key, 'title': title or key, 'kind': kind, 'members': list(members)}


def idea(key, ranks=None, **extra):
    return {'key': key, 'title': key, 'kind': None, 'by': None, 'clarification': None, 'ranks': ranks, 'members': [], **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_ngt_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')) if conformance.profile_of(os.path.basename(f)[:-5]) == 'ngt.record@1')
        self.assertEqual(len(names), 22)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Numbers(unittest.TestCase):
    def test_four_decimals_trimmed(self):
        self.assertEqual([proc_ngt.number_text(v) for v in (2.5, 3.14159, 100.0, 0.1 + 0.2, -0.00001, -1.3)], ['2.5', '3.1416', '100', '0.3', '0', '-1.3'])

    def test_ranks_parse_at_the_last_colon_and_drop_bad_parts(self):
        r = proc_ngt.parse_ranks('Ana:4, Ben 3, :2, Sam:high, Ben:1e999, X:y:2.5, Z:.5')
        self.assertEqual([(x['name'], x['value']) for x in r['ranks']], [('Ana', 4.0), ('X:y', 2.5), ('Z', 0.5)])
        self.assertEqual(r['bad'], 4)

    def test_caption_and_count_words(self):
        self.assertEqual(proc_ngt.caption(1, 1, 0), '1 participant, 1 idea, 0 ranked')
        self.assertEqual(proc_ngt.caption(3, 4, 4), '3 participants, 4 ideas, 4 ranked')
        self.assertEqual(proc_ngt.count_text(1), '1 idea')


class Checks(unittest.TestCase):
    def test_clean_record(self):
        r = proc_ngt.analyse([lst('p', 'a', title='Ana')], [idea('a', 'Ana:3'), idea('b', 'Ana:2')], 'Q?', 'scale')
        self.assertEqual([i['key'] for i in r['ideas']], ['b'])
        self.assertEqual(found(r), [('SBN-NGT-PRIVATE', 'warning', 'b')])
        r = proc_ngt.analyse([], [idea('a', 'Ana:3, Ben:1'), idea('b', 'Ana:2.5')], 'Q?', 'scale')
        self.assertEqual([i['total'] for i in r['ideas']], [4.0, 2.5])
        self.assertEqual(r['participants'], ['Ana', 'Ben'])
        self.assertEqual(found(r), [('SBN-NGT-PARTICIPANT', 'warning', None)])
        self.assertEqual(r['issues'][0]['message'], 'Ben ranked only 1 of 2 ideas')

    def test_missing_question_scale_and_ideas(self):
        r = proc_ngt.analyse([], [idea('a', 'Ana:3')])
        codes = {i['code']: i for i in r['issues']}
        self.assertTrue(codes['SBN-NGT-QUESTION']['incomplete'] and codes['SBN-NGT-SCALE']['incomplete'])
        self.assertEqual(found(proc_ngt.analyse([], [], 'Q', 's')), [('SBN-NGT-EMPTY', 'warning', None)])

    def test_kinds_ranks_and_nesting_are_errors(self):
        r = proc_ngt.analyse([lst('p', 'a', 'q', kind='team'), lst('q')], [idea('a', 'Ana 3', kind='thing'), idea('b', 'Ana:1, ana:2', members=['a'])], 'Q', 's')
        got = found(r)
        self.assertIn(('SBN-NGT-KIND', 'error', 'p'), got)
        self.assertIn(('SBN-NGT-KIND', 'error', 'a'), got)
        self.assertIn(('SBN-NGT-NEST', 'error', 'q'), got)
        self.assertIn(('SBN-NGT-NEST', 'error', 'a'), got)
        self.assertIn(('SBN-NGT-RANKS', 'warning', 'b'), got)
        self.assertEqual(next(i for i in r['ideas'] if i['key'] == 'b')['total'], 3.0)

    def test_the_first_list_holds_an_idea(self):
        r = proc_ngt.analyse([lst('p1', 'a'), lst('p2', 'a')], [idea('a')], 'Q', 's')
        self.assertEqual([len(p['ideas']) for p in r['privates']], [1, 0])
        self.assertEqual(r['ideas'], [])


if __name__ == '__main__':
    unittest.main()
