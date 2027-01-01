"""The quality plan (``qplan.sheet@1``, cases 1301 to 1326) against the DDN reference scenes, the checks of ``QPLAN-RULES.md`` through ``proc_qplan.analyse`` and the
caption and the arithmetic of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_qplan as q  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def step(key, **extra):
    return {'key': key, 'title': key, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_quality_plan_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'qplan.sheet@1']
        self.assertEqual(len(names), 26)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class Items(unittest.TestCase):
    def test_semicolons_split_and_trailing_empty_items_go(self):
        self.assertEqual(q.items_of('a; b;; c;;'), ['a', 'b', '', 'c'])
        self.assertEqual(q.items_of('Size (length; width)'), ['Size (length', 'width)'])
        self.assertEqual(q.items_of(None), [])


class Checks(unittest.TestCase):
    def test_a_clean_plan_has_no_diagnostics_and_counts_controls(self):
        r = q.analyse([step('a', owner='QA', characteristics='x; y', methods='m; n', criteria='c; d'), step('b')], [{'key': 'l', 'from': 'a', 'to': 'b'}], 'Plan')
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['controls'], 2)
        self.assertEqual(q.caption(r), '2 steps, 2 controls')
        self.assertEqual([s['number'] for s in r['steps']], ['1', '2'])

    def test_singular_caption(self):
        self.assertEqual(q.caption(q.analyse([step('a', owner='o', characteristics='x', methods='m', criteria='c')], [], 'p')), '1 step, 1 control')

    def test_missing_pieces(self):
        r = q.analyse([step('a', characteristics='x; y', methods='m', criteria='c; d')], [], '')
        self.assertEqual(found(r), [('SBN-QPLAN-METHOD', 'warning', 'a'), ('SBN-QPLAN-OWNER', 'warning', 'a'), ('SBN-QPLAN-PLAN', 'warning', None)])

    def test_longer_lists_and_unknown_kind_are_errors(self):
        r = q.analyse([step('a', kind='gate', owner='o', characteristics='x', methods='m; n', criteria='c')], [], 'p')
        self.assertIn(('SBN-QPLAN-KIND', 'error', 'a'), found(r))
        self.assertIn(('SBN-QPLAN-LISTS', 'error', 'a'), found(r))
        self.assertEqual(len(r['steps'][0]['rows']), 2)

    def test_links_must_go_forward_and_are_counted_once(self):
        steps = [step('a'), step('b')]
        r = q.analyse(steps, [{'key': 'l1', 'from': 'b', 'to': 'a'}, {'key': 'l2', 'from': 'a', 'to': 'a'}, {'key': 'l3', 'from': 'a', 'to': 'b'}, {'key': 'l4', 'from': 'a', 'to': 'b'}], 'p')
        self.assertEqual([(i['code'], i['target']) for i in r['issues']], [('SBN-QPLAN-LINK', 'l1'), ('SBN-QPLAN-LINK', 'l2'), ('SBN-QPLAN-DUPLICATE', 'l4')])
        self.assertEqual(len(r['links']), 1)

    def test_duplicate_numbers_and_empty_plan(self):
        r = q.analyse([step('a', number='A 1'), step('b', number='a  1')], [], 'p')
        self.assertEqual(found(r), [('SBN-QPLAN-DUPLICATE', 'warning', 'b')])
        self.assertEqual(found(q.analyse([], [], 'p')), [('SBN-QPLAN-EMPTY', 'warning', None)])

    def test_a_link_to_a_note_is_reported_by_the_whole_scene(self):
        """The reference passes every selected node as ``known``, so a link from a step to a note is an error (it is neither drawn nor counted)."""
        from pgadmin.cdeadmin.ddn_render import scene
        text = (conformance.CONFORMANCE / 'sbn' / '1310-qplan-link-to-note.sbnd').read_text()
        self.assertEqual([(d['code'], d['severity']) for d in scene.build_scene(text)['diagnostics'] if d['code'].startswith('SBN-Q')], [('SBN-QPLAN-LINK', 'error')])


if __name__ == '__main__':
    unittest.main()
