"""The risk response plan (``rrp.plan@1``, cases 1461 to 1488) against the DDN reference scenes, the checks of ``RRP-RULES.md`` through ``proc_rrp.analyse`` and the caption
and the diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_rrp as r, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

LEVELS = 'low; medium; high'


def plan(key, **extra):
    return {'key': key, 'title': key, 'response': 'mitigate', 'trigger': 't', 'before': 'high', 'after': 'low', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, **kw):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, **kw)['diagnostics'] if d.get('code', '').startswith('SBN-RRP')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_response_plan_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'rrp.plan@1']
        self.assertEqual(len(names), 28)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(c == 'SBN-RRP-PLAN' and sev == 'warning' for c, sev, _ in diagnostics_of('1472-rrp-no-plan')))
        self.assertTrue(any(c == 'SBN-RRP-LEVELS' and sev == 'error' for c, sev, _ in diagnostics_of('1470-rrp-levels-repeat')))
        self.assertTrue(any(c == 'SBN-RRP-EMPTY' and sev == 'warning' for c, sev, _ in diagnostics_of('1481-rrp-no-plans')))

    def test_a_missing_plan_name_is_an_error_in_a_review(self):
        self.assertEqual([sev for c, sev, _ in diagnostics_of('1472-rrp-no-plan', review=True) if c == 'SBN-RRP-PLAN'], ['error'])

    def test_a_missing_response_is_an_error_in_a_review_only(self):
        self.assertEqual({sev for c, sev, _ in diagnostics_of('1474-rrp-response-missing') if c == 'SBN-RRP-RESPONSE'}, {'warning'})
        self.assertEqual({sev for c, sev, _ in diagnostics_of('1474-rrp-response-missing', review=True) if c == 'SBN-RRP-RESPONSE'}, {'error'})


class Lists(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(r.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(r.items_of(None), [])
        self.assertEqual(r.same('  High   Risk '), 'high risk')


class Checks(unittest.TestCase):
    def test_a_clean_plan_has_no_diagnostics(self):
        res = r.analyse([plan('a', owner='o', actions='x; y')], 'Plan', LEVELS)
        self.assertEqual(res['issues'], [])
        self.assertEqual((res['rows'][0]['before_level'], res['rows'][0]['after_level'], res['rows'][0]['change']), (2, 0, 'lower'))

    def test_levels_checks(self):
        res = r.analyse([plan('a')], '', '')
        self.assertEqual({(i['code'], i['severity'], i.get('incomplete', False)) for i in res['issues'] if i['code'] != 'SBN-RRP-STATE'},
                         {('SBN-RRP-PLAN', 'warning', True), ('SBN-RRP-LEVELS', 'warning', True)})
        self.assertEqual(found(r.analyse([], 'P', 'one'))[0:1], [('SBN-RRP-EMPTY', 'warning', None)])
        self.assertIn(('SBN-RRP-LEVELS', 'error', None), found(r.analyse([], 'P', 'one; ONE')))
        two = r.analyse([plan('a')], 'P', 'low; high; Low')
        self.assertIn(('SBN-RRP-LEVELS', 'error', None), found(two))
        self.assertEqual(two['rows'][0]['after_level'], 0)             # the first of two equal names is used

    def test_a_wrong_value_is_an_error_and_never_incomplete(self):
        res = r.analyse([plan('a', kind='risk', response='ignore', status='open', before='huge')], 'P', LEVELS)
        errors = [i for i in res['issues'] if i['severity'] == 'error']
        self.assertEqual(sorted(i['code'] for i in errors), ['SBN-RRP-KIND', 'SBN-RRP-RESPONSE', 'SBN-RRP-STATE', 'SBN-RRP-STATUS'])
        self.assertFalse(any(i.get('incomplete') for i in errors))
        self.assertEqual(res['counts'], {w: 0 for w in r.RESPONSES})

    def test_only_a_missing_response_is_incomplete(self):
        res = r.analyse([plan('a', response=''), plan('b', before='')], 'P', LEVELS)
        self.assertEqual([(i['code'], i['target']) for i in res['issues'] if i.get('incomplete')], [('SBN-RRP-RESPONSE', 'a')])
        self.assertIn(('SBN-RRP-STATE', 'warning', 'b'), found(res))

    def test_warnings(self):
        res = r.analyse([plan('a', response='accept', actions='x', trigger='', after='high', before='low'), plan('b', status='closed', id='R1'), plan('c', id=' r1 ')], 'P', LEVELS)
        self.assertEqual(found(res), [('SBN-RRP-ACCEPT', 'warning', 'a'), ('SBN-RRP-CLOSED', 'warning', 'b'), ('SBN-RRP-DUPLICATE', 'warning', 'c'),
                                      ('SBN-RRP-HIGHER', 'warning', 'a'), ('SBN-RRP-OWNER', 'warning', 'a'), ('SBN-RRP-TRIGGER', 'warning', 'a')])

    def test_caption(self):
        res = r.analyse([plan('a'), plan('b', response='accept', accepted_by='x', after='high'), plan('c', response='?', after='high', before='low')], 'P', LEVELS)
        self.assertEqual(r.caption(res), '3 plans: 1 mitigate, 1 accept; 1 lower, 1 same, 1 higher')
        self.assertEqual(r.caption(r.analyse([plan('a', before='')], 'P', LEVELS)), '1 plan: 1 mitigate')


if __name__ == '__main__':
    unittest.main()
