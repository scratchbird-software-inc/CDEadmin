"""The postmortem record (``pm.record@1``, cases 1489 to 1513) against the DDN reference scenes, the checks of ``PM-RULES.md`` through ``proc_pm.analyse``, the caption and
the draft-versus-review severity of each diagnostic code through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_pm as p, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def rec(key, kind, **extra):
    return {'key': key, 'title': key, 'kind': kind, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def diagnostics_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-PM')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_postmortem_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'pm.record@1']
        self.assertEqual(len(names), 25)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_missing_kind_and_title_are_warnings_while_drafting_and_errors_in_a_review(self):
        self.assertEqual([s for c, s, _ in diagnostics_of('1505-pm-kind-missing') if c == 'SBN-PM-KIND'], ['warning'])
        self.assertEqual([s for c, s, _ in diagnostics_of('1505-pm-kind-missing', True) if c == 'SBN-PM-KIND'], ['error'])
        self.assertEqual([s for c, s, _ in diagnostics_of('1508-pm-no-title') if c == 'SBN-PM-TITLE'], ['warning'])
        self.assertEqual([s for c, s, _ in diagnostics_of('1508-pm-no-title', True) if c == 'SBN-PM-TITLE'], ['error'])

    def test_wrong_values_are_errors_and_the_rest_stay_warnings_in_a_review(self):
        for review in (False, True):
            self.assertEqual({s for c, s, _ in diagnostics_of('1506-pm-kind-unknown', review) if c == 'SBN-PM-KIND'}, {'error'})
            self.assertEqual({s for c, s, _ in diagnostics_of('1504-pm-status-unknown', review) if c == 'SBN-PM-STATUS'}, {'error'})
            self.assertEqual({s for c, s, _ in diagnostics_of('1497-pm-address-unmatched', review) if c == 'SBN-PM-ADDRESS'}, {'error'})
        for case, code in (('1499-pm-unaddressed', 'SBN-PM-UNADDRESSED'), ('1500-pm-factor-no-evidence', 'SBN-PM-EVIDENCE'), ('1501-pm-event-no-time', 'SBN-PM-TIME'),
                           ('1502-pm-done-no-evidence', 'SBN-PM-DONE'), ('1503-pm-action-no-owner', 'SBN-PM-ACTION'), ('1507-pm-duplicates', 'SBN-PM-DUPLICATE'),
                           ('1509-pm-empty', 'SBN-PM-EMPTY')):
            for review in (False, True):
                got = [s for c, s, _ in diagnostics_of(case, review) if c == code]
                self.assertTrue(got and set(got) == {'warning'}, (case, review, got))


class Checks(unittest.TestCase):
    def test_a_clean_record_has_no_diagnostics(self):
        r = p.analyse([rec('e', 'event', time='09:00'), rec('f', 'factor', evidence='log'), rec('a', 'action', owner='Ann', addresses='F', status='done', evidence='ticket')], 'T')
        self.assertEqual(r['issues'], [])
        self.assertEqual(r['actions'][0]['addresses'], [1])

    def test_items_split_at_every_semicolon(self):
        self.assertEqual(p.items_of('a; b;; c;;'), ['a', 'b', 'c'])
        self.assertEqual(p.items_of(None), [])

    def test_caption(self):
        r = p.analyse([rec('e', 'event'), rec('f', 'factor'), rec('a', 'action', status='open'), rec('b', 'action', status='done'), rec('c', 'action', status='mystery')], 'T')
        self.assertEqual(p.caption(r), '1 event, 1 factor, 3 actions: 1 open, 1 done')
        self.assertEqual(p.caption(p.analyse([], 'T')), '0 events, 0 factors, 0 actions')

    def test_incomplete_marks_only_the_missing_title_and_kind(self):
        r = p.analyse([rec('x', ''), rec('y', 'odd'), rec('a', 'action', status='bad', addresses='nobody')], '')
        marked = sorted((i['code'], i['target']) for i in r['issues'] if i.get('incomplete'))
        self.assertEqual(marked, [('SBN-PM-KIND', 'x'), ('SBN-PM-TITLE', None)])
        self.assertTrue(all(i['severity'] == 'error' for i in r['issues'] if i['code'] in ('SBN-PM-STATUS', 'SBN-PM-ADDRESS') or (i['code'] == 'SBN-PM-KIND' and i['target'] == 'y')))

    def test_address_matches_the_first_factor_ignoring_case_and_edge_spaces(self):
        r = p.analyse([rec('f1', 'factor', title='Slow rule', evidence='e'), rec('f2', 'factor', title='slow rule ', evidence='e'),
                       rec('a', 'action', title='A', owner='o', addresses=' SLOW RULE ; slow rule')], 'T')
        self.assertEqual(r['actions'][0]['addresses'], [1])
        self.assertEqual(found(r), [('SBN-PM-DUPLICATE', 'warning', 'f2'), ('SBN-PM-UNADDRESSED', 'warning', 'f2')])

    def test_action_without_factor_and_owner_gives_two_warnings(self):
        r = p.analyse([rec('a', 'action', status='done')], 'T')
        self.assertEqual(found(r), [('SBN-PM-ACTION', 'warning', 'a'), ('SBN-PM-ACTION', 'warning', 'a'), ('SBN-PM-DONE', 'warning', 'a')])

    def test_an_empty_record(self):
        self.assertEqual(found(p.analyse([], 'T')), [('SBN-PM-EMPTY', 'warning', None)])


if __name__ == '__main__':
    unittest.main()
