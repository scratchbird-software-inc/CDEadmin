"""The 1-2-4-All record (``ooo.record@1``, cases 1159 to 1179) against the DDN reference scenes (``rendering-one-two-four-all.md``, ``profiles/src/ooo.ts``, ``OOO-RULES.md``):
the checks through ``proc_ooo.analyse`` and the conformance cases through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_ooo  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def stage(key, word, members=(), **extra):
    return {'key': key, 'title': key, 'kind': 'stage', 'stage': word, 'note': None, 'members': list(members), **extra}


def entry(key):
    return {'key': key, 'title': key, 'who': None, 'note': None}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


FOUR = [stage('S', 'solo', ['a']), stage('P', 'pairs', ['b']), stage('F', 'fours', ['c']), stage('A', 'all', ['d'])]
ALL = [entry(k) for k in 'abcd']


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_ooo_case_matches(self):
        names = [n for n in sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
                 if conformance.profile_of(n) == 'ooo.record@1']
        self.assertEqual(len(names), 21)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Checks(unittest.TestCase):
    def test_a_clean_record_has_no_diagnostics(self):
        r = proc_ooo.analyse(FOUR, ALL, [{'key': 'l1', 'from': 'a', 'to': 'b'}, {'key': 'l2', 'from': 'b', 'to': 'c'}, {'key': 'l3', 'from': 'c', 'to': 'd'}], 'prompt')
        self.assertEqual(r['issues'], [])
        self.assertEqual([l['number'] for l in r['links']], [1, 2, 3])
        self.assertEqual(proc_ooo.caption(r), '1 solo notes, 1 pairs, 1 fours, 1 shared (3 links)')

    def test_orphan_empty_and_prompt(self):
        r = proc_ooo.analyse(FOUR, ALL, [], '')
        self.assertEqual(found(r), [('SBN-OOO-ORPHAN', 'warning', 'b'), ('SBN-OOO-ORPHAN', 'warning', 'c'), ('SBN-OOO-ORPHAN', 'warning', 'd'), ('SBN-OOO-PROMPT', 'warning', 'view')])
        self.assertEqual(found(proc_ooo.analyse([], [], [], 'p')), [('SBN-OOO-EMPTY', 'warning', 'view')])

    def test_link_checks(self):
        links = [{'key': 'back', 'from': 'b', 'to': 'a'}, {'key': 'self', 'from': 'a', 'to': 'a'}, {'key': 'x', 'from': 'a', 'to': 'b'}, {'key': 'y', 'from': 'a', 'to': 'b'},
                 {'key': 'n', 'from': 'a', 'to': 'note'}]
        r = proc_ooo.analyse(FOUR, ALL, links, 'p', {'a', 'b', 'note'})
        codes = found(r)
        self.assertIn(('SBN-OOO-LINK', 'error', 'back'), codes)
        self.assertIn(('SBN-OOO-SELF', 'error', 'self'), codes)
        self.assertIn(('SBN-OOO-DUPLICATE', 'warning', 'y'), codes)
        self.assertIn(('SBN-OOO-LINK', 'error', 'n'), codes)
        self.assertEqual([l['number'] for l in r['links']], [1, 2])

    def test_stage_checks_and_extra_columns(self):
        stages = [stage('S', 'solo', ['a']), stage('S2', 'solo', ['b']), stage('U', 'many', ['c']), stage('N', None, [], kind='other')]
        r = proc_ooo.analyse(stages, ALL, [], 'p')
        codes = found(r)
        self.assertIn(('SBN-OOO-STAGE', 'error', 'S2'), codes)
        self.assertIn(('SBN-OOO-STAGE', 'error', 'U'), codes)
        self.assertIn(('SBN-OOO-STAGE', 'warning', 'N'), codes)
        self.assertIn(('SBN-OOO-KIND', 'error', 'N'), codes)
        self.assertIn(('SBN-OOO-STAGE', 'error', 'd'), codes)
        self.assertEqual([c['role'] for c in r['columns']], ['fixed'] * 4 + ['repeat', 'unknown', 'unknown', 'loose'])
        self.assertEqual(r['entries'][3]['rank'], None)


if __name__ == '__main__':
    unittest.main()
