"""The cybersecurity current and target profile (``csf.profile@1``, cases 1384 to 1410) against the DDN reference scenes, the checks of ``CSF-RULES.md`` through
``proc_csf.analyse`` and the caption and the diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_csf as c, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

LEVELS = 'none; some; full'


def row(key, **extra):
    return {'key': key, 'title': key, 'kind': 'outcome', 'outcome': key, 'current': 'some', 'target': 'full', 'evidence': 'e', 'action': 'a', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-CSF')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_profile_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'csf.profile@1']
        self.assertEqual(len(names), 27)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(code == 'SBN-CSF-PROFILE' and sev == 'warning' for code, sev, _ in diagnostics_of('1396-csf-no-profile')))
        self.assertTrue(any(code == 'SBN-CSF-LEVELS' and sev == 'error' for code, sev, _ in diagnostics_of('1393-csf-levels-one')))
        self.assertTrue(any(code == 'SBN-CSF-EMPTY' and sev == 'warning' for code, sev, _ in diagnostics_of('1402-csf-no-outcomes')))

    def test_a_missing_profile_name_is_an_error_in_a_review(self):
        self.assertEqual([sev for code, sev, _ in diagnostics_of('1396-csf-no-profile', review=True) if code == 'SBN-CSF-PROFILE'], ['error'])


class Levels(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_names_go(self):
        self.assertEqual(c.levels_of(' a; b;; c ;'), ['a', 'b', 'c'])
        self.assertEqual(c.levels_of(None), [])


class Checks(unittest.TestCase):
    def test_a_clean_profile_has_no_diagnostics(self):
        r = c.analyse([row('A')], 'P', LEVELS)
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['rows'][0]['gap'], 'below target')

    def test_gap_words_and_caption(self):
        r = c.analyse([row('A'), row('B', current='FULL'), row('C', current='full', target='some'), row('D', current='')], 'P', LEVELS)
        self.assertEqual([x['gap'] for x in r['rows']], ['below target', 'at target', 'above target', ''])
        self.assertEqual(c.caption(r), '4 outcomes: 1 below target, 1 at target, 1 above target (1 unset)')
        self.assertEqual(c.caption(c.analyse([row('A', current='x')], 'P', LEVELS)), '1 outcome (1 unset)')
        self.assertEqual(c.caption(c.analyse([], 'P', LEVELS)), '0 outcomes')

    def test_profile_levels_and_state_checks(self):
        r = c.analyse([row('A', current='')], '', '')
        self.assertEqual(found(r), [('SBN-CSF-LEVELS', 'warning', None), ('SBN-CSF-PROFILE', 'warning', None), ('SBN-CSF-STATE', 'warning', 'A')])
        self.assertTrue(all(i.get('incomplete') for i in r['issues']))
        self.assertEqual(found(c.analyse([], 'P', 'one')), [('SBN-CSF-EMPTY', 'warning', None), ('SBN-CSF-LEVELS', 'error', None)])
        r = c.analyse([row('A', current='bogus', target='a')], 'P', 'a; A; b')
        self.assertEqual(found(r), [('SBN-CSF-LEVELS', 'error', None), ('SBN-CSF-STATE', 'error', 'A')])
        self.assertFalse(any(i.get('incomplete') for i in r['issues']))

    def test_unknown_kind_evidence_action_and_duplicates(self):
        r = c.analyse([row('A', kind='risk'), row('B', evidence='', current='none', outcome='X'), row('C', action='', outcome='x ')], 'P', LEVELS)
        self.assertEqual(found(r), [('SBN-CSF-ACTION', 'warning', 'C'), ('SBN-CSF-DUPLICATE', 'warning', 'C'), ('SBN-CSF-KIND', 'error', 'A')])
        self.assertEqual(found(c.analyse([row('A', evidence='')], 'P', LEVELS)), [('SBN-CSF-EVIDENCE', 'warning', 'A')])

    def test_headings(self):
        r = c.analyse([row('A', function='Govern'), row('B', function=' govern '), row('C'), row('D'), row('E', function='Protect'), row('F', function='Govern')], 'P', LEVELS)
        self.assertEqual([x['heading'] for x in r['rows']], ['function', 'none', 'no-function', 'none', 'function', 'function'])
        self.assertEqual(c.analyse([row('A')], 'P', LEVELS)['rows'][0]['heading'], 'none')


if __name__ == '__main__':
    unittest.main()
