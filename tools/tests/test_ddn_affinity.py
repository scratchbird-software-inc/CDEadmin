"""The affinity grouping record (``affinity.record@1``, cases 1093 to 1112) against the DDN reference scenes (``rendering-affinity.md``, ``profiles/src/affinity.ts``): the checks of
``AFFINITY-RULES.md`` through ``proc_affinity.analyse`` and the conformance cases through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_affinity as affinity  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def group(key, title, members=(), **extra):
    return {'key': key, 'title': title, 'kind': None, 'note': None, 'members': list(members), **extra}


def note(key, title, **extra):
    return {'key': key, 'title': title, 'kind': None, 'also': None, 'pin': None, 'contributor': None, 'members': [], **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_affinity_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'affinity.record@1']
        self.assertEqual(len(names), 20)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class AffinityChecks(unittest.TestCase):
    def test_clean_record_numbers_notes_and_counts_pins(self):
        r = affinity.analyse([group('g', 'Reminders', ['a', 'b'])], [note('a', 'Text them', pin='x'), note('b', 'Card')])
        self.assertEqual(r['issues'], [])
        self.assertEqual((r['groups'], r['notes'], r['pins']), (1, 2, 1))
        self.assertEqual([n['number'] for n in r['blocks'][0]['notes']], [1, 2])

    def test_ungrouped_block_keeps_original_numbers_and_warns(self):
        r = affinity.analyse([group('g', 'G', ['b'])], [note('a', 'first'), note('b', 'second')])
        self.assertEqual([b['heading'] for b in r['blocks']], ['G', 'Ungrouped'])
        self.assertEqual([n['number'] for n in r['blocks'][1]['notes']], [1])
        self.assertEqual(found(r), [('SBN-AFFINITY-UNGROUPED', 'warning', 'a')])

    def test_also_names_dedupe_match_and_diagnose(self):
        r = affinity.analyse([group('g1', 'Easier', ['a']), group('g2', 'Other', ['b'])],
                             [note('a', 'x', also=' other , OTHER, Easier, nowhere,'), note('b', 'y')])
        self.assertEqual(r['blocks'][0]['notes'][0]['also'], ['other', 'Easier', 'nowhere'])
        self.assertEqual([b['alsoCount'] for b in r['blocks']], [0, 1])
        self.assertEqual(found(r), [('SBN-AFFINITY-ALSO', 'error', 'a'), ('SBN-AFFINITY-ALSO', 'warning', 'a')])

    def test_kind_nesting_duplicates_and_empty(self):
        r = affinity.analyse([group('g', 'A', ['h', 'a', 'a2'], kind='box'), group('h', 'a')], [note('a', 'T', kind='card', members=['a2']), note('a2', 't')])
        codes = found(r)
        self.assertIn(('SBN-AFFINITY-KIND', 'error', 'g'), codes)
        self.assertIn(('SBN-AFFINITY-KIND', 'error', 'a'), codes)
        self.assertIn(('SBN-AFFINITY-NEST', 'error', 'h'), codes)
        self.assertIn(('SBN-AFFINITY-DUPLICATE', 'warning', 'h'), codes)
        self.assertIn(('SBN-AFFINITY-DUPLICATE', 'warning', 'a2'), codes)
        self.assertIn(('SBN-AFFINITY-EMPTY', 'warning', 'h'), codes)
        self.assertEqual([c for c in found(affinity.analyse([], [])) ], [('SBN-AFFINITY-EMPTY', 'warning', None)])

    def test_captions_and_count_lines(self):
        self.assertEqual(affinity.caption(1, 1, 1), '1 group, 1 note, 1 pin')
        self.assertEqual(affinity.caption(3, 8, 0), '3 groups, 8 notes, 0 pins')
        self.assertEqual(affinity.count_line(1, 0), '1 note')
        self.assertEqual(affinity.count_line(0, 0), '0 notes')
        self.assertEqual(affinity.count_line(3, 2), '3 notes (+2 also)')


if __name__ == '__main__':
    unittest.main()
