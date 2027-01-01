"""The monitoring snapshot (``mon.board@1``, cases 1539 to 1569) against the DDN reference scenes, the checks of ``MON-RULES.md`` through ``proc_mon.analyse`` and the
severity of the diagnostics of the drawing (draft and review) through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_mon as m, proc_support, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def src(key, **extra):
    return {'key': key, 'title': key, 'value': 10, **extra}


def found(result):
    return sorted(((i['code'], i['severity'], i['target']) for i in result['issues']), key=lambda t: (t[0], t[1], t[2] or ''))


def run(inputs, board='B', asof='now', stale=None):
    return m.analyse(inputs, board, asof, stale)


def diagnostics_of(case, review=False):
    text = (conformance.CONFORMANCE / 'sbn' / (case + '.sbnd')).read_text()
    return [(d['code'], d['severity'], d.get('target')) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code', '').startswith('SBN-MON')]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_monitoring_case_matches(self):
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
        names = [n for n in names if conformance.profile_of(n) == 'mon.board@1']
        self.assertEqual(len(names), 31)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_draft_and_review_severity_of_a_missing_name_and_as_of(self):
        self.assertIn(('SBN-MON-BOARD', 'warning', 'view'), diagnostics_of('1562-mon-no-board'))
        self.assertIn(('SBN-MON-BOARD', 'error', 'view'), diagnostics_of('1562-mon-no-board', review=True))
        self.assertIn(('SBN-MON-BOARD', 'warning', 'view'), diagnostics_of('1563-mon-no-asof'))
        self.assertIn(('SBN-MON-BOARD', 'error', 'view'), diagnostics_of('1563-mon-no-asof', review=True))

    def test_wrong_values_are_errors_in_a_draft_too(self):
        for case, code in (('1546-mon-range-error', 'SBN-MON-RANGE'), ('1547-mon-warn-above-crit', 'SBN-MON-THRESHOLD'), ('1549-mon-bad-word', 'SBN-MON-THRESHOLD'),
                           ('1552-mon-negative-age', 'SBN-MON-VALUE'), ('1553-mon-stale-zero', 'SBN-MON-VALUE'), ('1556-mon-severity-unknown', 'SBN-MON-SEVERITY'),
                           ('1564-mon-kind-unknown', 'SBN-MON-KIND')):
            self.assertTrue(any(c == code and sev == 'error' for c, sev, _ in diagnostics_of(case)), case)

    def test_warnings_stay_warnings_in_a_review(self):
        for case, code in (('1551-mon-no-value', 'SBN-MON-VALUE'), ('1557-mon-event-no-source', 'SBN-MON-SOURCE'), ('1560-mon-empty', 'SBN-MON-EMPTY'), ('1561-mon-duplicate-titles', 'SBN-MON-DUPLICATE')):
            self.assertTrue(any(c == code and sev == 'warning' for c, sev, _ in diagnostics_of(case, review=True)), case)


class Numbers(unittest.TestCase):
    def test_shown_numbers(self):
        self.assertEqual([proc_support.shown_number(v) for v in (42.123456, 1.5, -0.0, 42, 0.00001, 100.0)], ['42.1235', '1.5', '0', '42', '0', '100'])

    def test_fraction_is_clamped_and_rounded(self):
        self.assertEqual(proc_support.range_fraction(150, {'min': 0, 'max': 100}), 1.0)
        self.assertEqual(proc_support.range_fraction(-5, {'min': 0, 'max': 100}), 0.0)
        self.assertEqual(proc_support.range_fraction(0.1 + 0.2, {'min': 0, 'max': 0.6}), 0.5)


class States(unittest.TestCase):
    def state(self, **extra):
        return run([src('a', **extra)])['sources'][0]['state']

    def test_bad_above_and_a_value_on_a_threshold_is_the_worse_state(self):
        self.assertEqual([self.state(value=v, warn=70, crit=90) for v in (42, 70, 89, 90)], ['ok', 'warning', 'warning', 'critical'])

    def test_bad_below(self):
        self.assertEqual([self.state(value=v, warn=25, crit=10, bad='below') for v in (30, 25, 11, 10)], ['ok', 'warning', 'warning', 'critical'])

    def test_no_state_without_value_threshold_or_a_usable_bad_word(self):
        self.assertEqual([self.state(value=1), self.state(value=None, warn=1), self.state(value=1, warn=2, bad='sideways')], ['', '', ''])

    def test_float_noise_is_rounded_away(self):
        self.assertEqual(self.state(value=0.1 + 0.2, warn=0.3), 'warning')

    def test_freshness(self):
        def fresh(age, stale):
            return run([src('a', age=age)], stale=stale)['sources'][0]['fresh']
        self.assertEqual([fresh(4, 10), fresh(10, 10), fresh(12, 10), fresh(-1, 10), fresh(None, 10), fresh(4, None)], ['fresh', 'fresh', 'stale', '', '', ''])

    def test_the_nice_maximum(self):
        def rng(**extra):
            return run([src('a', **extra)])['sources'][0]['range']
        self.assertEqual(rng(value=42), {'min': 0, 'max': 50})
        self.assertEqual(rng(value=42, warn=70, crit=90), {'min': 0, 'max': 100})
        self.assertEqual(rng(value=7), {'min': 0, 'max': 8})
        self.assertEqual(rng(value=1240), {'min': 0, 'max': 1500})
        self.assertEqual(rng(value=0), {'min': 0, 'max': 1})

    def test_off_scale_and_the_gauge(self):
        r = run([src('a', value=150, min=0, max=100), src('b', value=-5, min=0, max=100), src('c'), src('d', value=None)])['sources']
        self.assertEqual([x['off'] for x in r], ['high', 'low', '', ''])
        self.assertEqual([x['scale'] for x in r], [True, True, True, False])

    def test_caption(self):
        r = run([src('a', warn=5, age=20), src('b', warn=50, age=1), src('c')], stale=10)
        r['events'] = [{}, {}]
        self.assertEqual(m.caption(r), '3 sources: 1 ok, 1 warning, 1 stale; 2 events')
        self.assertEqual(m.caption(run([])), '0 sources')
        self.assertEqual(m.caption({'sources': [], 'events': [{}], 'counts': {'ok': 0, 'warning': 0, 'critical': 0, 'stale': 0}}), '1 event')
        self.assertEqual(m.caption(run([src('a')])), '1 source')


class Checks(unittest.TestCase):
    def test_a_clean_snapshot_has_no_diagnostics(self):
        self.assertEqual(run([src('cpu', warn=70, crit=90, age=1), {'key': 'e', 'title': 'Hello', 'kind': 'event', 'source': 'CPU', 'severity': 'info'}], stale=10)['issues'], [])

    def test_name_and_as_of_are_incomplete_warnings(self):
        r = run([src('a')], board='', asof=None)
        self.assertEqual(found(r), [('SBN-MON-BOARD', 'warning', None)] * 2)
        self.assertTrue(all(i.get('incomplete') for i in r['issues']))

    def test_wrong_values_are_unmarked_errors(self):
        r = run([src('a', age=-3, warn=9, crit=5, min=10, max=5), src('b', value='high', bad='up'), src('c', kind='widget')], stale=0)
        self.assertEqual(found(r), [('SBN-MON-KIND', 'error', 'c'), ('SBN-MON-RANGE', 'error', 'a'), ('SBN-MON-THRESHOLD', 'error', 'a'), ('SBN-MON-THRESHOLD', 'error', 'b'),
                                    ('SBN-MON-VALUE', 'error', None), ('SBN-MON-VALUE', 'error', 'a'), ('SBN-MON-VALUE', 'error', 'b')])
        self.assertFalse(any(i.get('incomplete') for i in r['issues']))

    def test_threshold_order_follows_the_direction(self):
        self.assertEqual(found(run([src('a', warn=10, crit=5)])), [('SBN-MON-THRESHOLD', 'error', 'a')])
        self.assertEqual(run([src('a', warn=5, crit=10, bad='below')])['issues'][0]['message'], 'With bad below, warn must not be less than crit')
        self.assertEqual(run([src('a', warn=10, crit=5, bad='below')])['issues'], [])

    def test_value_text_is_kept_and_reported(self):
        r = run([src('a', value='n/a')])
        self.assertEqual(r['sources'][0]['written'], 'n/a')
        self.assertEqual(found(r), [('SBN-MON-VALUE', 'error', 'a')])

    def test_warnings(self):
        r = run([src('a', value=None), src('A '), {'key': 'e', 'title': 't', 'kind': 'event', 'source': 'nowhere'}])
        self.assertEqual(found(r), [('SBN-MON-DUPLICATE', 'warning', 'A '), ('SBN-MON-SOURCE', 'warning', 'e'), ('SBN-MON-VALUE', 'warning', 'a')])

    def test_event_severity(self):
        r = run([src('a'), {'key': 'e', 'title': 't', 'kind': 'event', 'severity': 'fatal'}])
        self.assertEqual(found(r), [('SBN-MON-SEVERITY', 'error', 'e')])

    def test_a_missing_kind_is_a_source_and_an_empty_snapshot_is_a_warning(self):
        self.assertEqual(len(run([src('a')])['sources']), 1)
        self.assertEqual(found(run([])), [('SBN-MON-EMPTY', 'warning', None)])
        self.assertEqual(run([src('c', kind='widget')])['others'][0]['kind'], 'widget')


if __name__ == '__main__':
    unittest.main()
