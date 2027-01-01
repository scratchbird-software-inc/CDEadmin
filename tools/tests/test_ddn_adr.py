"""The architecture decision log (``adr.log@1``, cases 1327 to 1351) against the DDN reference scenes, the checks of ``ADR-RULES.md`` through ``proc_adr.analyse`` and the
caption and the diagnostics of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_adr as a, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def rec(key, **extra):
    return {'key': key, 'title': key, 'status': 'accepted', 'context': 'c', 'decision': 'd', **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text)['diagnostics'] if d.get('code', '').startswith('SBN-ADR')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_decision_log_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'adr.log@1']
        self.assertEqual(len(names), 25)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_diagnostics_of_drawn_cases(self):
        self.assertIn(('SBN-ADR-LOG', 'warning', 'view'), diagnostics_of('1347-adr-no-log'))
        self.assertIn(('SBN-ADR-EMPTY', 'warning', 'view'), diagnostics_of('1348-adr-no-records'))
        self.assertTrue(any(c == 'SBN-ADR-SUPERSEDE' and sev == 'error' for c, sev, _ in diagnostics_of('1339-adr-link-to-note')))
        self.assertTrue(any(c == 'SBN-ADR-SUPERSEDE' and sev == 'error' for c, sev, _ in diagnostics_of('1341-adr-link-cycle')))

    def test_a_missing_log_name_is_an_error_in_a_review(self):
        text = (conformance.CONFORMANCE / 'sbn' / '1347-adr-no-log.sbnd').read_text()
        self.assertEqual([d['severity'] for d in scene.build_scene(text, review=True)['diagnostics'] if d.get('code') == 'SBN-ADR-LOG'], ['error'])


class Items(unittest.TestCase):
    def test_every_semicolon_splits_and_empty_items_go(self):
        self.assertEqual(a.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(a.items_of('Size (length; width)'), ['Size (length', 'width)'])
        self.assertEqual(a.items_of(None), [])


class Checks(unittest.TestCase):
    def test_a_clean_log_has_no_diagnostics(self):
        r = a.analyse([rec('a', number='ADR-1'), rec('b', number='ADR-2', status='superseded')], [{'key': 'l', 'from': 'a', 'to': 'b'}], 'Log')
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['records'][0]['name'], 'ADR-1')
        self.assertEqual(r['links'][0]['number'], 1)

    def test_caption_order_and_singular(self):
        r = a.analyse([rec('a', status='proposed'), rec('b'), rec('c', status='mystery'), rec('d')], [], 'L')
        self.assertEqual(a.caption(r), '4 records: 2 accepted, 1 proposed')
        self.assertEqual(a.caption(a.analyse([rec('a', status='')], [], 'L')), '1 record')

    def test_status_checks(self):
        r = a.analyse([rec('a', status=''), rec('b', status='Accepted'), rec('c', status='proposed', decision='', context='')], [], '')
        self.assertEqual(found(r), [('SBN-ADR-FIELD', 'warning', 'c'), ('SBN-ADR-LOG', 'warning', None), ('SBN-ADR-STATUS', 'error', 'b'), ('SBN-ADR-STATUS', 'warning', 'a')])
        self.assertTrue(all(i.get('incomplete') for i in r['issues'] if i['code'] in ('SBN-ADR-LOG',) or (i['code'] == 'SBN-ADR-STATUS' and i['severity'] == 'warning')))
        self.assertFalse(any(i.get('incomplete') for i in r['issues'] if i['severity'] == 'error'))

    def test_a_decided_record_needs_a_decision(self):
        r = a.analyse([rec('a', decision='')], [], 'L')
        self.assertEqual(found(r), [('SBN-ADR-FIELD', 'warning', 'a')])

    def test_numbers_compare_loosely_and_numeric_values_are_digits(self):
        r = a.analyse([rec('a', number='ADR 1'), rec('b', number='adr  1'), rec('c', number=7)], [], 'L')
        self.assertEqual(found(r), [('SBN-ADR-DUPLICATE', 'warning', 'b')])
        self.assertEqual(r['records'][2]['number'], '7')

    def test_links_self_cycle_duplicate_and_unknown_end(self):
        recs = [rec('a', status='superseded'), rec('b', status='superseded'), rec('c')]
        links = [{'key': 'l1', 'from': 'a', 'to': 'a'}, {'key': 'l2', 'from': 'a', 'to': 'b'}, {'key': 'l3', 'from': 'b', 'to': 'a'}, {'key': 'l4', 'from': 'a', 'to': 'b'},
                 {'key': 'l5', 'from': 'a', 'to': 'n'}, {'key': 'l6', 'from': 'b', 'to': 'c'}]
        r = a.analyse(recs, links, 'L', ['a', 'b', 'c', 'n'])
        self.assertEqual([(i['code'], i['severity'], i['target']) for i in r['issues']][:4],
                         [('SBN-ADR-SUPERSEDE', 'error', 'l1'), ('SBN-ADR-SUPERSEDE', 'error', 'l3'), ('SBN-ADR-DUPLICATE', 'warning', 'l4'), ('SBN-ADR-SUPERSEDE', 'error', 'l5')])
        self.assertEqual([(l['from'], l['to'], l['number']) for l in r['links']], [('a', 'b', 1), ('b', 'c', 2)])

    def test_link_to_something_unknown_is_silent(self):
        self.assertEqual(a.analyse([rec('a')], [{'key': 'l', 'from': 'a', 'to': 'zz'}], 'L', ['a'])['issues'], [])

    def test_status_and_link_must_agree(self):
        r = a.analyse([rec('a'), rec('b'), rec('c', status='superseded')], [{'key': 'l', 'from': 'a', 'to': 'b'}], 'L')
        self.assertEqual(found(r), [('SBN-ADR-SUPERSEDE', 'warning', 'b'), ('SBN-ADR-SUPERSEDE', 'warning', 'c')])

    def test_an_empty_log(self):
        self.assertEqual(found(a.analyse([], [], 'L')), [('SBN-ADR-EMPTY', 'warning', None)])


if __name__ == '__main__':
    unittest.main()
