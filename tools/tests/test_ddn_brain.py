"""The brainstorm record (``brain.record@1``, cases 1072 to 1092) against the DDN reference scenes (``rendering-brainstorm.md``, ``profiles/src/brain.ts``):
the blocks, the checks of ``BRAIN-RULES.md`` through ``proc_brain.analyse`` and the conformance of every case of the profile."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_brain  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def rnd(key, members=(), **extra):
    return {'key': key, 'title': key, 'kind': None, 'members': list(members), **extra}


def idea(key, **extra):
    return {'key': key, 'title': key, 'kind': None, 'contributor': None, 'round': None, 'note': None, 'status': None, 'members': [], **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_brainstorm_case_matches(self):
        names = [os.path.basename(f)[:-5] for f in sorted(glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))]
        names = [n for n in names if conformance.profile_of(n) == 'brain.record@1']
        self.assertEqual(len(names), 21)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Blocks(unittest.TestCase):
    def test_order_unlabelled_then_text_blocks_then_rounds(self):
        r = proc_brain.analyse([rnd('r1', ['a'])], [idea('a'), idea('b'), idea('c', round='Warm-up'), idea('d', round='  Warm-up ')], 'Q')
        self.assertEqual([(b['source'], b['heading'], [i['key'] for i in b['ideas']]) for b in r['blocks']],
                         [('unlabelled', '', ['b']), ('text', 'Warm-up', ['c', 'd']), ('container', 'r1', ['a'])])
        self.assertEqual((r['ideas'], r['rounds']), (4, 2))

    def test_round_text_of_a_held_idea_is_ignored_and_a_nested_idea_follows_its_holder(self):
        r = proc_brain.analyse([rnd('r', ['a'])], [idea('a', round='X', members=['n']), idea('n'), idea('z')], 'Q')
        self.assertEqual([[i['key'] for i in b['ideas']] for b in r['blocks']], [['z'], ['a', 'n']])
        self.assertEqual(r['rounds'], 1)

    def test_parked_and_caption(self):
        r = proc_brain.analyse([], [idea('a', status='parked'), idea('b', status=' kept ')], 'Q')
        self.assertEqual((r['parked'], r['issues']), (1, []))
        self.assertEqual(proc_brain.caption(1, 1, 0), '1 idea in 1 round (0 parked)')
        self.assertEqual(proc_brain.caption(9, 2, 2), '9 ideas in 2 rounds (2 parked)')


class Checks(unittest.TestCase):
    def test_prompt_empty_and_status(self):
        r = proc_brain.analyse([rnd('r')], [idea('a', status='maybe')], '  ')
        self.assertEqual(found(r), [('SBN-BRAIN-EMPTY', 'warning', 'r'), ('SBN-BRAIN-PROMPT', 'warning', 'view'), ('SBN-BRAIN-STATUS', 'warning', 'a')])
        self.assertEqual([i['code'] for i in proc_brain.analyse([], [], 'Q')['issues']], ['SBN-BRAIN-EMPTY'])

    def test_kinds_are_errors(self):
        r = proc_brain.analyse([rnd('r', kind='step')], [idea('a', kind='thought')], 'Q')
        self.assertEqual([c for c in found(r) if c[0] == 'SBN-BRAIN-KIND'], [('SBN-BRAIN-KIND', 'error', 'a'), ('SBN-BRAIN-KIND', 'error', 'r')])

    def test_nesting_is_an_error_and_still_drawn(self):
        r = proc_brain.analyse([rnd('r1', ['r2', 'a']), rnd('r2', ['b'])], [idea('a', members=['c']), idea('b'), idea('c')], 'Q')
        self.assertEqual([c for c in found(r) if c[0] == 'SBN-BRAIN-NEST'], [('SBN-BRAIN-NEST', 'error', 'c'), ('SBN-BRAIN-NEST', 'error', 'r2')])
        r = proc_brain.analyse([], [idea('a', members=['b']), idea('b')], 'Q')
        self.assertIn(('SBN-BRAIN-NEST', 'error', 'b'), found(r))
        self.assertEqual([[i['key'] for i in b['ideas']] for b in r['blocks']], [['a', 'b']])

    def test_duplicates_ignore_capitals(self):
        r = proc_brain.analyse([], [idea('a', title='Text them'), idea('b', title='text THEM')], 'Q')
        self.assertEqual(found(r), [('SBN-BRAIN-DUPLICATE', 'warning', 'b')])


if __name__ == '__main__':
    unittest.main()
