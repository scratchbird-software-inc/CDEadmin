"""The multivoting record (``mvote.record@1``, cases 1135 to 1158) against the DDN reference scenes (``rendering-multivote.md``, ``profiles/src/mvote.ts``,
``MVOTE-RULES.md``): the checks through ``proc_mvote.analyse``, the number rules, and the arithmetic of a drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_mvote as mv  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def rnd(key='r', members=(), kind='round', title='Round 1'):
    return {'key': key, 'title': title, 'kind': kind, 'members': list(members)}


def obj(key, title=None, **extra):
    return {'key': key, 'title': title or key, 'kind': None, 'voter': None, 'votes': None, 'members': [], **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_multivote_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*mvote-*.sbnd')))
        self.assertEqual(len(names), 24)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Numbers(unittest.TestCase):
    def test_drawn_numbers(self):
        self.assertEqual([mv.number_text(v) for v in (2.5, 3.14159, 100.0, 0.1 + 0.2, 103.14159, 0.0, 3.0, 0.03125)], ['2.5', '3.1416', '100', '0.3', '103.1416', '0', '3', '0.0313'])

    def test_votes_parts(self):
        votes, bad = mv.parse_votes('Text them: 3, a:b:2.5, :1, Card 2, X:1e999, Y:-2, Z:.5')
        self.assertEqual(votes, [('Text them', 3.0), ('a:b', 2.5), ('Z', 0.5)])
        self.assertEqual(bad, [':1', 'Card 2', 'X:1e999', 'Y:-2'])

    def test_allowance_number(self):
        self.assertEqual(mv.allowance_number('5 votes each'), 5.0)
        self.assertIsNone(mv.allowance_number('some'))

    def test_caption_plurals(self):
        self.assertEqual(mv.caption(1, 1, 1), '1 round, 1 item, 1 voter')
        self.assertEqual(mv.caption(2, 6, 4), '2 rounds, 6 items, 4 voters')


class Checks(unittest.TestCase):
    def test_sums_and_extra_rows(self):
        r = mv.analyse([rnd(members=['a', 'b', 'p', 'q'])], [obj('a', 'Text them'), obj('b', 'Call'), obj('p', 'Ana', kind='ballot', voter='Ana', votes='text  THEM:2, Fridge:1, Text them:1'),
                                                           obj('q', 'Ben', voter='Ben', votes='Call:3')], 'Q?', '5 each')
        round_ = r['rounds'][0]
        self.assertEqual([i['total'] for i in round_['items']], [3.0, 3.0])
        self.assertEqual([x['text'] for x in round_['extras']], ['Fridge'])
        self.assertEqual([b['used'] for b in round_['ballots']], [4.0, 3.0])
        self.assertEqual(found(r), [('SBN-MVOTE-VOTES', 'error', 'p')])

    def test_over_allowance_missing_question_and_allowance(self):
        r = mv.analyse([rnd(members=['a', 'p'])], [obj('a'), obj('p', voter='Ana', votes='a:9')], '', '3 votes')
        self.assertEqual(found(r), [('SBN-MVOTE-OVER', 'warning', 'p'), ('SBN-MVOTE-QUESTION', 'warning', 'view')])
        r = mv.analyse([rnd(members=['a', 'p'])], [obj('a'), obj('p', voter='Ana', votes='a:1')], 'Q', '')
        self.assertEqual(found(r), [('SBN-MVOTE-ALLOWANCE', 'warning', 'view')])

    def test_kind_nesting_duplicates_and_empty(self):
        r = mv.analyse([rnd('r1', ['r2', 'a'], kind='x'), rnd('r2')], [obj('a', 'T', members=['b']), obj('b', 'T', kind='thing')], 'Q', 'x')
        codes = found(r)
        self.assertIn(('SBN-MVOTE-KIND', 'error', 'r1'), codes)
        self.assertIn(('SBN-MVOTE-KIND', 'error', 'b'), codes)
        self.assertIn(('SBN-MVOTE-NEST', 'error', 'r2'), codes)
        self.assertIn(('SBN-MVOTE-NEST', 'error', 'b'), codes)
        self.assertIn(('SBN-MVOTE-DUPLICATE', 'warning', 'b'), codes)
        self.assertIn(('SBN-MVOTE-EMPTY', 'warning', 'r1'), codes)

    def test_unnamed_round_is_first_and_inner_object_follows_holder(self):
        r = mv.analyse([rnd('r', ['a', 'p'])], [obj('x'), obj('a', members=['b']), obj('b'), obj('p', voter='V')], 'Q', 'x')
        self.assertEqual([x['key'] for x in r['rounds']], [None, 'r'])
        self.assertEqual([i['key'] for i in r['rounds'][1]['items']], ['a', 'b'])

    def test_empty_view_reports_no_round(self):
        self.assertEqual(found(mv.analyse([], [], 'Q', 'x')), [('SBN-MVOTE-EMPTY', 'warning', 'view')])


if __name__ == '__main__':
    unittest.main()
