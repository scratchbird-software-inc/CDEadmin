"""The service-level review (``slr.review@1``, cases 1598 to 1623) against the DDN reference scenes, the checks of ``SLR-RULES.md`` through ``proc_slr.analyse``, the caption, the
severities of a draft and of a review and the arithmetic of the drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_slr as p, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def obj(key, **extra):
    return {'key': key, 'title': key, 'kind': 'objective', 'window': 'May', 'goal': 'atleast', 'target': 99, 'observed': 99.5, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def codes_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity']) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-SLR')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_review_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'slr.review@1']
        self.assertEqual(len(names), 26)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_a_missing_review_name_is_a_warning_in_a_draft_and_an_error_in_a_review(self):
        self.assertEqual(codes_of('1618-slr-no-review'), [('SBN-SLR-REVIEW', 'warning')])
        self.assertEqual(codes_of('1618-slr-no-review', review=True), [('SBN-SLR-REVIEW', 'error')])

    def test_the_other_missing_things_stay_warnings_in_a_review(self):
        for case, code in (('1607-slr-no-goal', 'SBN-SLR-GOAL'), ('1600-slr-no-observation', 'SBN-SLR-OBSERVATION'), ('1609-slr-no-window', 'SBN-SLR-WINDOW'),
                           ('1617-slr-duplicate-ids', 'SBN-SLR-DUPLICATE'), ('1619-slr-empty', 'SBN-SLR-EMPTY')):
            self.assertEqual({c for c in codes_of(case, review=True)}, {(code, 'warning')}, case)

    def test_wrong_values_are_errors_in_a_draft(self):
        for case, code in (('1604-slr-good-over-total', 'SBN-SLR-GOOD'), ('1610-slr-range-error', 'SBN-SLR-RANGE'), ('1608-slr-goal-unknown', 'SBN-SLR-GOAL'),
                           ('1615-slr-kind-unknown', 'SBN-SLR-KIND'), ('1601-slr-observed-and-good', 'SBN-SLR-OBSERVATION'), ('1606-slr-target-not-number', 'SBN-SLR-VALUE')):
            self.assertEqual({c for c in codes_of(case)}, {(code, 'error')}, case)


class Checks(unittest.TestCase):
    def test_a_clean_review_has_no_diagnostics(self):
        res = p.analyse([obj('a', id='S1'), obj('b', id='S2', goal='atmost', target=200, observed=180)], 'Q2')
        self.assertEqual(res['issues'], [])
        self.assertEqual((res['met'], res['missed']), (2, 0))
        self.assertEqual(p.caption(res), '2 objectives: 2 met')

    def test_only_the_review_name_is_marked_incomplete(self):
        res = p.analyse([obj('a', goal=None, observed=None, window=None), obj('b', kind='x', target='n')], '')
        for i in res['issues']:
            self.assertEqual(bool(i.get('incomplete')), i['code'] == 'SBN-SLR-REVIEW', i)

    def test_met_missed_margin_and_float_noise(self):
        res = p.analyse([obj('a', target=0.3, observed=0.1 + 0.2), obj('b', goal='atmost', target=1, observed=1.5), obj('c', target=5, observed=4)], 'R')
        self.assertEqual([r['result'] for r in res['rows']], ['met', 'missed', 'missed'])
        self.assertEqual([r['margin'] for r in res['rows']], [0, 0.5, -1])
        self.assertEqual(p.caption(res), '3 objectives: 1 met, 2 missed')
        self.assertEqual([p.margin_text(r['margin']) for r in res['rows']], ['0', '+0.5', '-1'])

    def test_good_and_total_compute_the_observation_and_the_unit(self):
        res = p.analyse([obj('a', observed=None, good=999, total=1000, target=99.5)], 'R')
        r = res['rows'][0]
        self.assertEqual((r['observation'], r['computed'], r['unit'], r['result']), (99.9, True, '%', 'met'))

    def test_observation_errors_make_it_unusable_and_the_words_are_kept(self):
        res = p.analyse([obj('a', observed=None, good=5), obj('b', observed=None, good=5, total=0), obj('c', observed=1, good=1, total=2), obj('d', observed=None, good=9, total=3),
                         obj('e', observed='high')], 'R')
        self.assertEqual(found(res), [('SBN-SLR-GOOD', 'error', 'd'), ('SBN-SLR-OBSERVATION', 'error', 'a'), ('SBN-SLR-OBSERVATION', 'error', 'c'),
                                      ('SBN-SLR-VALUE', 'error', 'b'), ('SBN-SLR-VALUE', 'error', 'e')])
        self.assertEqual([r['observation'] for r in res['rows']], [None] * 5)
        self.assertEqual([r['result'] for r in res['rows']], [''] * 5)
        self.assertEqual(res['rows'][0]['good_written'], '5')
        self.assertEqual(res['rows'][4]['observed_written'], 'high')

    def test_a_target_or_goal_that_cannot_be_used_is_kept_as_written(self):
        res = p.analyse([obj('a', target='fast'), obj('b', goal='around')], 'R')
        self.assertEqual(res['rows'][0]['target_written'], 'fast')
        self.assertEqual(p._target_text(res['rows'][0]), 'fast')
        self.assertEqual((res['rows'][1]['result'], p._target_text(res['rows'][1])), ('', 'around 99'))
        self.assertEqual(found(res), [('SBN-SLR-GOAL', 'error', 'b'), ('SBN-SLR-VALUE', 'error', 'a')])

    def test_range_default_off_scale_and_errors(self):
        res = p.analyse([obj('a'), obj('b', min=0, max=50, target=40, observed=70), obj('c', min=10, max=10), obj('d', max=-1)], 'R')
        self.assertEqual(res['rows'][0]['range'], {'min': 0, 'max': 100})
        self.assertEqual(res['rows'][1]['off'], 'high')
        self.assertEqual([(i['code'], i['target']) for i in res['issues']], [('SBN-SLR-RANGE', 'c'), ('SBN-SLR-RANGE', 'd')])

    def test_kind_missing_is_accepted_duplicate_ids_ignore_case_and_empty_is_a_warning(self):
        res = p.analyse([obj('a', kind=None, id='S1'), obj('b', id=' s1 ')], 'R')
        self.assertEqual(found(res), [('SBN-SLR-DUPLICATE', 'warning', 'b')])
        self.assertEqual(found(p.analyse([], 'R')), [('SBN-SLR-EMPTY', 'warning', None)])
        self.assertEqual(p.caption(p.analyse([], 'R')), '0 objectives')
        self.assertEqual(p.caption(p.analyse([obj('a', observed=None)], 'R')), '1 objective')


class Drawing(unittest.TestCase):
    TEXT = ('version sbnd_v1.00\n\nelement "o" as "object"\n    with\n        id "o"\n        title "Uptime"\n        metadata\n            x_slr\n'
            '                window "May"\n                target 99\n                goal "atleast"\n                observed 99.5\n\nview "v" as "slr.review@1"\n    with\n        id "v"\n'
            '        projection\n            options\n                slr_review "Q2"\n')

    def test_the_arithmetic_of_a_row_and_the_caption(self):
        items = scene.build_scene(self.TEXT)['items']
        row = next(i for i in items if i['target'] == 'o')
        # the band: 8 + 20 (name) + 8 = 36 high; the table starts 16 below it; the head row is 28 high; the row grows to its gauge (6 + 14 + 10 + 5 + two label lines + 6: the target label hides behind the maximum)
        self.assertEqual(row['bounds']['y'], 64 + 36 + 16 + 28)
        self.assertEqual(row['bounds']['height'], 6 + 14 + 10 + 5 + 2 * 14 + 6)
        caption = next(i for i in items if i['target'] == 'v' and i['bounds']['height'] == 28 and i['bounds']['y'] > row['bounds']['y'])
        self.assertEqual(caption['primitives'][1]['runs'][0]['text'], '1 objective: 1 met')


if __name__ == '__main__':
    unittest.main()
