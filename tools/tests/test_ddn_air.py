"""The AI risk assessment record (``air.risk@1``, cases 1411 to 1436) against the DDN reference scenes, the checks of ``AIR-RULES.md`` through ``proc_air.analyse`` and the
caption and the diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_air as a, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def stake(key, **extra):
    return {'key': key, 'title': key, 'kind': 'stakeholder', 'interest': 'i', **extra}


def risk(key, **extra):
    return {'key': key, 'title': key, 'kind': 'risk', 'stakeholders': 's', 'stage': 'design', 'response': 'monitor', 'evaluation': 'e', 'status': 'open', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-AIR')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_ai_risk_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'air.risk@1']
        self.assertEqual(len(names), 26)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(c == 'SBN-AIR-SYSTEM' and sev == 'warning' for c, sev, _ in diagnostics_of('1428-air-no-system')))
        self.assertTrue(any(c == 'SBN-AIR-EMPTY' and sev == 'warning' for c, sev, _ in diagnostics_of('1429-air-no-risks')))
        self.assertTrue(any(c == 'SBN-AIR-STAKEHOLDER' and sev == 'error' for c, sev, _ in diagnostics_of('1416-air-stakeholder-unknown')))
        self.assertTrue(any(c == 'SBN-AIR-STAGE' and sev == 'error' for c, sev, _ in diagnostics_of('1417-air-stage-unknown')))
        self.assertTrue(any(c == 'SBN-AIR-STAGES' and sev == 'error' for c, sev, _ in diagnostics_of('1419-air-stages-repeat')))

    def test_a_missing_system_or_response_is_an_error_in_a_review(self):
        for case, code in (('1428-air-no-system', 'SBN-AIR-SYSTEM'), ('1421-air-response-missing', 'SBN-AIR-RESPONSE')):
            self.assertEqual({sev for c, sev, _ in diagnostics_of(case) if c == code}, {'warning'})
            self.assertEqual({sev for c, sev, _ in diagnostics_of(case, review=True) if c == code}, {'error'})


class Lists(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(a.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(a.items_of(None), [])

    def test_same_ignores_capitals_and_repeated_spaces(self):
        self.assertEqual(a.same('  Data   Prep '), a.same('data prep'))


class Checks(unittest.TestCase):
    def test_a_clean_record_has_no_diagnostics(self):
        r = a.analyse([stake('s'), risk('r1'), risk('r2', response='mitigate', action='do')], 'Sys', 'Purpose', 'design; data')
        self.assertEqual(r['issues'], [])
        self.assertEqual([x['number'] for x in r['risks']], [1, 2])

    def test_caption_order_and_singular(self):
        r = a.analyse([stake('s'), risk('r1', response='mitigate', action='x'), risk('r2'), risk('r3', response='')], 'S', 'P', '')
        self.assertEqual(a.caption(r), '3 risks: 1 mitigate, 1 monitor; 1 stakeholder')
        self.assertEqual(a.caption(a.analyse([], 'S', 'P', '')), '0 risks; 0 stakeholders')
        self.assertEqual(a.caption(a.analyse([risk('r')], 'S', 'P', '')), '1 risk: 1 monitor; 0 stakeholders')

    def test_system_purpose_and_empty(self):
        r = a.analyse([], '', ' ', '')
        self.assertEqual(found(r), [('SBN-AIR-EMPTY', 'warning', None), ('SBN-AIR-SYSTEM', 'warning', None), ('SBN-AIR-SYSTEM', 'warning', None)])
        self.assertEqual([i.get('incomplete') for i in r['issues'] if i['code'] == 'SBN-AIR-SYSTEM'], [True, True])

    def test_wrong_values_are_errors_and_never_incomplete(self):
        r = a.analyse([stake('s'), risk('a', kind='x', response='Mitigate', status='late', stage='nope', stakeholders='ghost')], 'S', 'P', 'design; Design')
        self.assertEqual(found(r), [('SBN-AIR-KIND', 'error', 'a'), ('SBN-AIR-RESPONSE', 'error', 'a'), ('SBN-AIR-STAGE', 'error', 'a'),
                                    ('SBN-AIR-STAGES', 'error', None), ('SBN-AIR-STAKEHOLDER', 'error', 'a'), ('SBN-AIR-STATUS', 'error', 'a')])
        self.assertFalse(any(i.get('incomplete') for i in r['issues']))

    def test_missing_response_is_incomplete_and_the_others_are_warnings(self):
        r = a.analyse([stake('s'), risk('a', response=''), risk('b', response='accept', evaluation=''), risk('c', response='avoid'), risk('d', stage='', stakeholders='')], 'S', 'P', 'design')
        self.assertEqual(found(r), [('SBN-AIR-ACTION', 'warning', 'c'), ('SBN-AIR-EVALUATION', 'warning', 'b'), ('SBN-AIR-RESPONSE', 'warning', 'a'),
                                    ('SBN-AIR-STAGE', 'warning', 'd'), ('SBN-AIR-STAKEHOLDER', 'warning', 'd')])
        self.assertEqual([i['target'] for i in r['issues'] if i.get('incomplete')], ['a'])

    def test_stage_is_not_checked_without_air_stages(self):
        self.assertEqual(found(a.analyse([stake('s'), risk('a', stage='whatever')], 'S', 'P', '')), [])

    def test_stakeholder_lookup_ignores_capitals(self):
        r = a.analyse([stake('Loan Applicants'), risk('a', stakeholders=' loan applicants ')], 'S', 'P', '')
        self.assertEqual(r['issues'], [])

    def test_duplicates_ignore_capitals_and_spaces(self):
        r = a.analyse([stake('S One'), stake('s  one'), risk('R 1', title='Same  risk', stakeholders='s one'), risk('r2', title='same risk', stakeholders='s one')], 'S', 'P', '')
        self.assertEqual(found(r), [('SBN-AIR-DUPLICATE', 'warning', 'r2'), ('SBN-AIR-DUPLICATE', 'warning', 's  one')])


if __name__ == '__main__':
    unittest.main()
