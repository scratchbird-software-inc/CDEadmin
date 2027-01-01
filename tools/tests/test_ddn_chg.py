"""The change record log (``chg.log@1``, cases 1570 to 1597) against the DDN reference scenes, the checks of ``CHG-RULES.md`` through ``proc_chg.analyse`` and the caption and the
diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_chg as c, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def rec(key, **extra):
    return {'key': key, 'title': key, 'kind': 'change', 'plan': 'p', 'affected': 'db', 'status': 'proposed', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, **kw):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, **kw)['diagnostics'] if d.get('code', '').startswith('SBN-CHG')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_change_log_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'chg.log@1']
        self.assertEqual(len(names), 28)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(code == 'SBN-CHG-LOG' and sev == 'warning' for code, sev, _ in diagnostics_of('1591-chg-no-log')))
        self.assertTrue(any(code == 'SBN-CHG-STATUS' and sev == 'error' for code, sev, _ in diagnostics_of('1585-chg-status-unknown')))
        self.assertTrue(any(code == 'SBN-CHG-OUTCOME' and sev == 'error' for code, sev, _ in diagnostics_of('1587-chg-outcome-unknown')))
        self.assertTrue(any(code == 'SBN-CHG-NOAPPROVAL' and sev == 'warning' for code, sev, _ in diagnostics_of('1579-chg-no-approval')))

    def test_a_missing_log_name_is_an_error_in_a_review(self):
        self.assertEqual([d[1] for d in diagnostics_of('1591-chg-no-log', review=True) if d[0] == 'SBN-CHG-LOG'], ['error'])
        self.assertEqual([d[1] for d in diagnostics_of('1591-chg-no-log') if d[0] == 'SBN-CHG-LOG'], ['warning'])


class Items(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(c.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(c.items_of(None), [])


class Checks(unittest.TestCase):
    def test_a_clean_log_has_no_diagnostics(self):
        r = c.analyse([rec('a', id='C1', status='closed', outcome='successful', approvals='Ann: approved', criteria='x; y', met='X')], 'Log')
        self.assertEqual(r['issues'], [])
        self.assertEqual([x['met'] for x in r['rows'][0]['criteria']], [True, False])
        self.assertEqual(r['rows'][0]['met'], 1)

    def test_log_name_is_incomplete_and_empty_is_a_warning(self):
        r = c.analyse([], '')
        self.assertEqual(found(r), [('SBN-CHG-EMPTY', 'warning', None), ('SBN-CHG-LOG', 'warning', None)])
        self.assertTrue(next(i for i in r['issues'] if i['code'] == 'SBN-CHG-LOG')['incomplete'])
        self.assertNotIn('incomplete', next(i for i in r['issues'] if i['code'] == 'SBN-CHG-EMPTY'))

    def test_wrong_values_are_errors(self):
        r = c.analyse([rec('a', kind='x', status='odd', outcome='odd', approvals='nocolon; Bob: maybe')], 'L')
        self.assertEqual([i['code'] for i in r['issues'] if i['severity'] == 'error'], ['SBN-CHG-KIND', 'SBN-CHG-STATUS', 'SBN-CHG-OUTCOME', 'SBN-CHG-APPROVAL', 'SBN-CHG-APPROVAL'])
        self.assertTrue(all('incomplete' not in i for i in r['issues']))

    def test_warnings(self):
        r = c.analyse([rec('a', id='C1', status='closed', plan='', affected='', approvals='Ann: rejected', met='z'),
                       rec('b', id='c1', status='proposed', outcome='failed')], 'L')
        self.assertEqual(found(r), [('SBN-CHG-AFFECTED', 'warning', 'a'), ('SBN-CHG-CLOSED', 'warning', 'a'), ('SBN-CHG-DUPLICATE', 'warning', 'b'),
                                    ('SBN-CHG-MET', 'warning', 'a'), ('SBN-CHG-NOAPPROVAL', 'warning', 'a'), ('SBN-CHG-OUTCOMEEARLY', 'warning', 'b'),
                                    ('SBN-CHG-PLAN', 'warning', 'a'), ('SBN-CHG-REJECTED', 'warning', 'a')])

    def test_approval_splits_at_the_last_colon(self):
        a = c.analyse([rec('a', approvals='Team: Ann: approved')], 'L')['rows'][0]['approvals'][0]
        self.assertEqual((a['who'], a['decision'], a['known']), ('Team: Ann', 'approved', True))

    def test_caption(self):
        r = c.analyse([rec('a'), rec('b', status='closed'), rec('c', status='odd')], 'L')
        self.assertEqual(c.caption(r), '3 changes: proposed 1, closed 1')
        self.assertEqual(c.caption(c.analyse([rec('a', status='')], 'L')), '1 change')
