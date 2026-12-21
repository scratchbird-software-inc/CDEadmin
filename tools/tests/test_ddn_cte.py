"""The control-to-evidence map (``cte.map@1``, cases 1437 to 1460) against the DDN reference scenes, the checks of ``CTE-RULES.md`` through ``proc_cte.analyse`` and the
caption and the diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_cte as c, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def obj(key, **extra):
    return {'key': key, 'title': key, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, review=False):
    text = (conformance.CONFORMANCE / 'ddn' / (case + '.ddn')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('DDN-CTE')]


@unittest.skipUnless(conformance.CONFORMANCE.is_dir(), 'the DDN conformance set is not checked out')
class AgainstTheReference(unittest.TestCase):
    def test_every_control_evidence_case_matches(self):
        names = sorted(os.path.basename(f)[:-4] for f in glob.glob(str(conformance.CONFORMANCE / 'ddn' / '*.ddn')))
        names = [n for n in names if conformance.profile_of(n) == 'cte.map@1']
        self.assertEqual(len(names), 24)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(code == 'DDN-CTE-LINK' and sev == 'error' for code, sev, _ in diagnostics_of('1446-cte-link-reverse')))
        self.assertTrue(any(code == 'DDN-CTE-LINK' and sev == 'error' for code, sev, _ in diagnostics_of('1449-cte-link-self')))
        self.assertTrue(any(code == 'DDN-CTE-UNMAPPED' for code, _, _ in diagnostics_of('1441-cte-unmapped')))
        self.assertTrue(any(code == 'DDN-CTE-UNUSED' for code, _, _ in diagnostics_of('1442-cte-unused')))

    def test_a_missing_map_name_is_an_error_in_a_review(self):
        draft = [d for d in diagnostics_of('1453-cte-no-map') if d[0] == 'DDN-CTE-MAP']
        review = [d for d in diagnostics_of('1453-cte-no-map', review=True) if d[0] == 'DDN-CTE-MAP']
        self.assertEqual([d[1] for d in draft], ['warning'])
        self.assertEqual([d[1] for d in review], ['error'])


class Checks(unittest.TestCase):
    def test_a_clean_map_has_no_diagnostics(self):
        r = c.analyse([obj('a', id='AC-1', review='draft'), obj('e', kind='evidence', id='EV-1')], [{'key': 'l', 'from': 'a', 'to': 'e', 'coverage': 'monthly'}], 'Map')
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['links'][0]['number'], 1)
        self.assertEqual(r['links'][0]['coverage'], 'monthly')
        self.assertEqual(c.caption(r), '1 control, 1 evidence item, 1 mapping; 1 draft')

    def test_caption_order_and_zero_counts(self):
        r = c.analyse([obj('a', review='rejected'), obj('b', review='reviewed'), obj('d', review='Approved'), obj('e')], [], 'M')
        self.assertEqual(c.caption(r), '4 controls, 0 evidence items, 0 mappings; 1 reviewed, 1 rejected')
        self.assertEqual(c.caption(c.analyse([obj('a')], [], 'M')), '1 control, 0 evidence items, 0 mappings')

    def test_missing_name_is_incomplete_and_wrong_values_are_not(self):
        r = c.analyse([obj('a', kind='gate', review='Approved')], [], '')
        self.assertEqual(found(r), [('DDN-CTE-KIND', 'error', 'a'), ('DDN-CTE-MAP', 'warning', None), ('DDN-CTE-REVIEW', 'error', 'a'), ('DDN-CTE-UNMAPPED', 'warning', 'a')])
        self.assertTrue(all(i.get('incomplete') for i in r['issues'] if i['code'] == 'DDN-CTE-MAP'))
        self.assertFalse(any(i.get('incomplete') for i in r['issues'] if i['severity'] == 'error'))

    def test_unmapped_unused_and_reviewed_bare(self):
        r = c.analyse([obj('a', review='reviewed'), obj('e', kind='evidence')], [], 'M')
        self.assertEqual(found(r), [('DDN-CTE-REVIEWED', 'warning', 'a'), ('DDN-CTE-UNMAPPED', 'warning', 'a'), ('DDN-CTE-UNUSED', 'warning', 'e')])

    def test_links_must_go_from_control_to_evidence_and_are_counted_once(self):
        items = [obj('a'), obj('b'), obj('x', kind='evidence'), obj('y', kind='evidence')]
        links = [{'key': 'l1', 'from': 'x', 'to': 'a'}, {'key': 'l2', 'from': 'a', 'to': 'b'}, {'key': 'l3', 'from': 'x', 'to': 'y'}, {'key': 'l4', 'from': 'a', 'to': 'a'},
                 {'key': 'l5', 'from': 'a', 'to': 'x'}, {'key': 'l6', 'from': 'a', 'to': 'x'}, {'key': 'l7', 'from': 'a', 'to': 'note'}, {'key': 'l8', 'from': 'a', 'to': 'zz'}]
        r = c.analyse(items, links, 'M', ['a', 'b', 'x', 'y', 'note'])
        self.assertEqual([(i['code'], i['target']) for i in r['issues'] if i['code'] in ('DDN-CTE-LINK', 'DDN-CTE-DUPLICATE')],
                         [('DDN-CTE-LINK', 'l1'), ('DDN-CTE-LINK', 'l2'), ('DDN-CTE-LINK', 'l3'), ('DDN-CTE-LINK', 'l4'), ('DDN-CTE-DUPLICATE', 'l6'), ('DDN-CTE-LINK', 'l7')])
        self.assertEqual([(l['from'], l['to'], l['number']) for l in r['links']], [('a', 'x', 1)])

    def test_duplicate_ids_compare_loosely_per_kind(self):
        r = c.analyse([obj('a', id='AC 1'), obj('b', id='ac  1'), obj('e', kind='evidence', id='AC 1')], [], 'M')
        self.assertEqual([i for i in found(r) if i[0] == 'DDN-CTE-DUPLICATE'], [('DDN-CTE-DUPLICATE', 'warning', 'b')])

    def test_numbers_are_texts_and_an_empty_map(self):
        r = c.analyse([obj('a', id=7, version=2.0)], [], 'M')
        self.assertEqual((r['controls'][0]['id'], r['controls'][0]['version']), ('7', '2'))
        self.assertIn(('DDN-CTE-EMPTY', 'warning', None), found(c.analyse([], [], 'M')))

    def test_the_name_of_a_card_is_its_id_else_its_title(self):
        self.assertEqual(c.name_of({'id': 'AC-1', 'title': 'T'}), 'AC-1')
        self.assertEqual(c.name_of({'id': '', 'title': 'T'}), 'T')


if __name__ == '__main__':
    unittest.main()
