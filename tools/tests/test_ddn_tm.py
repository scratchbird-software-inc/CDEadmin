"""The threat model (``tm.model@1``, cases 1352 to 1383) against the DDN reference scenes, the checks of ``TM-RULES.md`` through ``proc_tm.analyse`` and the caption and the
diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_tm as t, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def asset(key, **extra):
    return {'key': key, 'title': key, **extra}


def threat(key, **extra):
    return {'key': key, 'title': key, 'kind': 'threat', 'target': 'a', 'status': 'open', **extra}


def run(items, boundaries=(), flows=(), checklist='STRIDE', known=None):
    keys = known if known is not None else [i['key'] for i in [*items, *boundaries]]
    return t.analyse(items, boundaries, flows, checklist, keys)


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, **kw):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, **kw)['diagnostics'] if d.get('code', '').startswith('SBN-TM')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_threat_model_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'tm.model@1']
        self.assertEqual(len(names), 32)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertTrue(any(c == 'SBN-TM-CHECKLIST' and sev == 'warning' for c, sev, _ in diagnostics_of('1376-tm-no-checklist')))
        self.assertTrue(any(c == 'SBN-TM-TARGET' and sev == 'error' for c, sev, _ in diagnostics_of('1366-tm-target-missing')))
        self.assertTrue(any(c == 'SBN-TM-NEST' and sev == 'error' for c, sev, _ in diagnostics_of('1373-tm-boundary-three')))
        self.assertTrue(any(c == 'SBN-TM-FLOW' and sev == 'error' for c, sev, _ in diagnostics_of('1372-tm-flow-self')))

    def test_a_missing_checklist_or_status_is_an_error_in_a_review(self):
        self.assertEqual([d[1] for d in diagnostics_of('1376-tm-no-checklist', review=True) if d[0] == 'SBN-TM-CHECKLIST'], ['error'])
        self.assertTrue(all(d[1] == 'error' for d in diagnostics_of('1368-tm-status-missing', review=True) if d[0] == 'SBN-TM-STATUS'))
        self.assertTrue(any(d[1] == 'warning' for d in diagnostics_of('1368-tm-status-missing') if d[0] == 'SBN-TM-STATUS'))


class Items(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(t.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(t.items_of(None), [])


class Reading(unittest.TestCase):
    def test_a_clean_model_has_no_diagnostics(self):
        r = run([asset('a'), asset('b'), threat('t1', status='mitigated', mitigations='x; y', evidence='e')], flows=[{'key': 'f', 'from': 'a', 'to': 'b', 'name': 'login'}])
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['badges'], {'a': [1]})
        self.assertEqual(r['threats'][0]['mitigations'], ['x', 'y'])

    def test_chain_and_crossings(self):
        outer, inner = {'key': 'o', 'title': 'O', 'members': ['i']}, {'key': 'i', 'title': 'I', 'members': ['a']}
        r = run([asset('a'), asset('b')], [outer, inner], [{'key': 'f', 'from': 'a', 'to': 'b'}])
        self.assertEqual(r['assets'][0]['chain'], ['i', 'o'])
        self.assertEqual([(b['key'], b['depth'], b['parent']) for b in r['boundaries']], [('o', 1, None), ('i', 2, 'o')])
        self.assertEqual(r['flows'][0]['crossings'], ['i', 'o'])
        r = run([asset('a'), asset('b', members=[])], [outer, inner, {'key': 'p', 'title': 'P', 'members': ['b']}], [{'key': 'f', 'from': 'b', 'to': 'a'}])
        self.assertEqual(r['flows'][0]['crossings'], ['p', 'o', 'i'])

    def test_a_boundary_three_deep_and_nesting_errors(self):
        bs = [{'key': 'x', 'title': 'x', 'members': ['y', 'th']}, {'key': 'y', 'title': 'y', 'members': ['z']}, {'key': 'z', 'title': 'z', 'members': []}]
        r = run([asset('a'), threat('th')], bs)
        self.assertEqual([i['target'] for i in r['issues'] if i['code'] == 'SBN-TM-NEST'], ['th', 'z'])
        r = run([asset('a', members=['b']), asset('b')])
        self.assertEqual(found(r), [('SBN-TM-NEST', 'error', 'a')])

    def test_flows(self):
        flows = [{'key': 'f1', 'from': 'a', 'to': 'a'}, {'key': 'f2', 'from': 'a', 'to': 'n'}, {'key': 'f3', 'from': 'a', 'to': 'b', 'kind': 'wire'},
                 {'key': 'f4', 'from': 'a', 'to': 'b', 'name': 'Login'}, {'key': 'f5', 'from': 'b', 'to': 'a', 'name': 'login'}, {'key': 'f6', 'from': 'a', 'to': 'zz'}]
        r = run([asset('a'), asset('b')], flows=flows, known=['a', 'b', 'n'])
        self.assertEqual(found(r), [('SBN-TM-DUPLICATE', 'warning', 'f5'), ('SBN-TM-FLOW', 'error', 'f1'), ('SBN-TM-FLOW', 'error', 'f2'), ('SBN-TM-KIND', 'error', 'f3')])
        self.assertEqual([f['key'] for f in r['flows']], ['f4', 'f5'])
        self.assertEqual(len(r['unread']), 3)

    def test_threat_targets_and_statuses(self):
        items = [asset('a', title='Server'), asset('b', title='server'), threat('t1', target=' SERVER '), threat('t2', target='Se rver'), threat('t3', target=''),
                 threat('t4', target='Server', status=''), threat('t5', target='Server', status='Open')]
        r = run(items)
        self.assertEqual(found(r), [('SBN-TM-DUPLICATE', 'warning', 'b'), ('SBN-TM-STATUS', 'error', 't5'), ('SBN-TM-STATUS', 'warning', 't4'), ('SBN-TM-TARGET', 'error', 't2'),
                                    ('SBN-TM-TARGET', 'error', 't3'), ('SBN-TM-TARGET', 'warning', 't1'), ('SBN-TM-TARGET', 'warning', 't4'), ('SBN-TM-TARGET', 'warning', 't5')])
        self.assertEqual(r['badges'], {'a': [1, 4, 5], 'b': [1, 4, 5]})
        self.assertTrue(all(i.get('incomplete') for i in r['issues'] if i['code'] == 'SBN-TM-STATUS' and i['severity'] == 'warning'))
        self.assertFalse(any(i.get('incomplete') for i in r['issues'] if i['severity'] == 'error'))

    def test_mitigation_evidence_and_duplicates(self):
        r = run([asset('a'), threat('m', status='mitigated'), threat('c', status='accepted', title='C'), threat('c2', status='accepted', title=' c ', evidence='e')])
        self.assertEqual(found(r), [('SBN-TM-DUPLICATE', 'warning', 'c2'), ('SBN-TM-EVIDENCE', 'warning', 'c'), ('SBN-TM-EVIDENCE', 'warning', 'm'), ('SBN-TM-MITIGATION', 'warning', 'm')])

    def test_checklist_empty_and_kind(self):
        r = run([threat('t', kind='threat', target='x'), asset('o', kind='weird')], [{'key': 'b', 'title': 'B', 'kind': 'zone', 'members': []}], checklist='  ')
        self.assertEqual(found(r), [('SBN-TM-CHECKLIST', 'warning', None), ('SBN-TM-EMPTY', 'warning', None), ('SBN-TM-KIND', 'error', 'b'), ('SBN-TM-KIND', 'error', 'o'),
                                    ('SBN-TM-TARGET', 'error', 't')])
        self.assertEqual([i['incomplete'] for i in r['issues'] if i['code'] == 'SBN-TM-CHECKLIST'], [True])


class Caption(unittest.TestCase):
    def test_counts_singular_and_status_order(self):
        r = run([asset('a'), threat('t1', status='transferred'), threat('t2', status='open'), threat('t3', status='weird')], [{'key': 'b', 'title': 'B', 'members': ['a']}])
        self.assertEqual(t.caption(r), '1 asset, 1 boundary, 3 threats: 1 open, 1 transferred')
        self.assertEqual(t.caption(run([])), '0 assets')


if __name__ == '__main__':
    unittest.main()
