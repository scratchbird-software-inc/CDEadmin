##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The planning records (``attribution.record``, ``cohort.retention``, ``emissions.inventory``, ``calendar.events``, ``capability.plan``, ``scenario.calc``):
every reference drawing of the six types, and what their rules promise (counts, refusals and diagnostics) on documents written here."""

from __future__ import annotations

import datetime
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_planning_common as common, proc_scenario_calc as scenario, scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = {'attribution.record': 36, 'cohort.retention': 27, 'emissions.inventory': 40, 'calendar.events': 34, 'capability.plan': 31, 'scenario.calc': 36}


def fields(indent, values):
    return ''.join('%s%s %s\n' % (' ' * indent, name, json.dumps(value)) for name, value in values.items())


def record(family, key, title='', members=(), **values):
    """An object, or a container when it has members."""
    text = 'element "%s" as "%s"\n    with\n        id "%s"\n' % (key, 'container' if members else 'object', key)
    text += '        title %s\n' % json.dumps(title) if title else ''
    text += '        metadata\n            %s\n%s' % (family, fields(16, values)) if values else ''
    text += '        members\n' + ''.join('            item\n                id "%s"\n' % m for m in members) if members else ''
    return key, text


def uses(key, source, target):
    ends = ''.join('            item\n                definition\n                    id "%s"\n' % e for e in (source, target))
    return key, 'relation "%s" as "assoc"\n    with\n        id "%s"\n        endpoints\n%s' \
                '        metadata\n            x_emissions\n                kind "uses"\n' % (key, key, ends)


class Drawn:
    """A document of one view, drawn: every text of the picture and the diagnostics of the type."""

    def __init__(self, profile, records, review=False, **options):
        text = 'version sbnd_v1.00\n' + ''.join(t for _k, t in records)
        text += 'view "view" as "%s@1"\n    with\n        id "view"\n        title "Case"\n        selection\n            include\n' % profile
        text += ''.join('                item\n                    id "%s"\n' % k for k, _t in records)
        text += '        projection\n            options\n' + fields(16, options) if options else ''
        built = scene.build_scene(text, review=review)
        self.texts = [r['text'] for i in built['items'] for prim in i['primitives'] if prim['kind'] == 'text' for r in prim['runs']]
        self.text = ' '.join(self.texts)
        self.found = [(d['code'].split('-', 2)[2], d['severity'], d.get('target')) for d in built['diagnostics']
                      if d.get('code', '').startswith(('SBN-ATTRIBUTION', 'SBN-COHORT', 'SBN-EMISSIONS', 'SBN-CALENDAR', 'SBN-CAPABILITY', 'SBN-SCENARIO'))]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_matches(self):
        names = sorted(f.stem for f in (conformance.CONFORMANCE / 'sbn').glob('*.sbnd'))
        by_type = {t: [n for n in names if conformance.profile_of(n) == t + '@1'] for t in CASES}
        if not any(by_type.values()):
            self.skipTest('this conformance set is older than these types')
        for profile, cases in by_type.items():
            with self.subTest(profile):
                self.assertEqual(len(cases), CASES[profile])
                self.assertEqual([n for n in cases if conformance.verdict(n) != 'ok'], [])


class Attribution(unittest.TestCase):
    def journey(self, **options):
        touches = [record('x_attribution', 't%d' % k, kind='touch', channel=c, day=d) for k, (c, d) in enumerate((('Ad', 10), ('Email', 5), ('Search', 1)))]
        return Drawn('attribution.record', [record('x_attribution', 'j', 'Order', ('t0', 't1', 't2'), kind='journey', value=90), *touches], **options)

    def test_the_linear_model_shares_the_value_equally(self):
        d = self.journey(attribution_models='linear', value_unit='USD')
        self.assertIn('1 journey', d.text)
        self.assertGreaterEqual(sum(t.startswith('30') for t in d.texts), 3)
        self.assertEqual([f for f in d.found if f[1] == 'error'], [])

    def test_a_model_without_its_numbers_is_reported(self):
        self.assertIn('HALFLIFE', {f[0] for f in self.journey(attribution_models='decay').found})
        self.assertIn('WEIGHTS', {f[0] for f in self.journey(attribution_models='position').found})
        self.assertIn(('MODELS', 'error', 'view'), self.journey(attribution_models='first, magic').found)


class Cohorts(unittest.TestCase):
    def cohort(self, *counts, **values):
        members = [record('x_cohort', 'p%d' % k, kind='period', period=at, count=n) for k, (at, n) in enumerate(counts)]
        return Drawn('cohort.retention', [record('x_cohort', 'c', 'January', [m[0] for m in members], kind='cohort', **values), *members])

    def test_a_share_is_the_count_over_the_size(self):
        d = self.cohort((0, 200), (1, 50), size=200)
        self.assertIn('25', d.text)
        self.assertEqual([f for f in d.found if f[1] == 'error'], [])

    def test_a_missing_size_and_a_count_over_it_are_reported(self):
        self.assertIn('SIZE', {f[0] for f in self.cohort((0, 5)).found})
        self.assertIn('OVER', {f[0] for f in self.cohort((0, 5), (1, 9), size=5).found})

    def test_a_far_period_does_not_make_a_column_for_each_number(self):
        d = self.cohort((0, 5), (1000000000, 1), size=5)
        self.assertLess(len(d.texts), 100)
        self.assertIn('PERIOD', {f[0] for f in d.found})


class Emissions(unittest.TestCase):
    RECORD = {'organisation': 'Bakery', 'period_start': '2025-01-01', 'period_end': '2025-12-31', 'approach': 'Operational control'}

    def inventory(self, unit='kWh', link=True):
        records = [record('x_emissions', 'f', 'Gas', kind='factor', value=0.5, per='kWh', source='Supplier', year=2025),
                   record('x_emissions', 'a', 'Oven', kind='activity', scope=1, amount=1000, unit=unit, evidence='Invoices')]
        return Drawn('emissions.inventory', records + [uses('u', 'a', 'f')] * link, **self.RECORD)

    def test_an_amount_times_its_factor(self):
        d = self.inventory()
        self.assertIn('500', d.text)
        self.assertEqual(d.found, [])

    def test_other_units_and_no_factor_are_never_computed(self):
        d = self.inventory(unit='litre')
        self.assertIn(('MISMATCH', 'error'), {f[:2] for f in d.found})
        self.assertNotIn('500', d.text)
        self.assertIn(('NOFACTOR', 'warning'), {f[:2] for f in self.inventory(link=False).found})


class Calendar(unittest.TestCase):
    def test_days_agree_with_the_calendar_of_python(self):
        epoch = datetime.date(1970, 1, 1)
        for day in range(-700000, 2900000, 9973):
            date = epoch + datetime.timedelta(days=day)
            self.assertEqual(common.civil(day), (date.year, date.month, date.day))
            self.assertEqual(common.day_count(date.year, date.month, date.day), day)
            self.assertEqual(common.weekday(day), date.weekday())
        self.assertIsNone(common.day_number('2026-02-29'))

    def test_wrong_and_reversed_dates_are_refused(self):
        entries = [record('x_calevent', 'a', 'Fair', start='2026-03-05'), record('x_calevent', 'b', 'Lost', start='2026-02-30'),
                   record('x_calevent', 'c', 'Back', start='2026-03-09', end='2026-03-02')]
        d = Drawn('calendar.events', entries, month='2026-03', week_start='monday', language='en')
        self.assertIn(('DATE', 'error', 'b'), d.found)
        self.assertIn(('ORDER', 'error', 'c'), d.found)
        self.assertFalse([f for f in d.found if f[2] == 'a'])


class Capabilities(unittest.TestCase):
    def plan(self, review=False, levels='Basic; Working; Strong', status='planned', **values):
        records = [record('x_capability', 'c', 'Writing', ('e', 'a'), kind='capability', **values),
                   record('x_capability', 'e', 'Report', kind='evidence', source='Review'),
                   record('x_capability', 'a', 'Course', kind='action', owner='Ana', due='May', status=status)]
        return Drawn('capability.plan', records, review, **({'levels': levels} if levels else {}))

    def test_the_gap_is_target_minus_current(self):
        d = self.plan(current='basic', target='Strong')
        self.assertIn('1 capability, 1 evidence item, 1 action', d.text)
        self.assertIn('Gap: 2 levels (position 3 minus position 1).', d.text)
        self.assertEqual(d.found, [])

    def test_an_unread_scale_or_level_gives_no_gap(self):
        for levels in ('Basic', 'Basic; ; Strong', 'Basic; basic', '; '.join('Level %d' % k for k in range(10))):
            d = self.plan(levels=levels, current='Basic', target='Strong')
            self.assertEqual([f for f in d.found if f[0] == 'LEVELS'], [('LEVELS', 'error', 'view')])
            self.assertIn('Gap: not computed', d.text)
        self.assertIn(('CAPABILITY', 'error', 'c'), self.plan(current='Master', target='Strong').found)

    def test_a_missing_value_is_an_error_only_in_a_review(self):
        self.assertEqual(self.plan(target='Strong').found, [('CAPABILITY', 'warning', 'c')])
        self.assertEqual(self.plan(review=True, target='Strong').found, [('CAPABILITY', 'error', 'c')])

    def test_an_unknown_status_is_not_counted(self):
        d = self.plan(current='Basic', target='Strong', status='Planned')
        self.assertEqual(d.found, [('ACTION', 'error', 'a')])
        self.assertIn('Not counted (status not read: Planned): Course', d.text)


class Formulas(unittest.TestCase):
    def value(self, text, **names):
        return scenario.Formula(text).compute(names)

    def test_precedence_and_functions(self):
        for text, wanted in {'-2^2': -4, '2^3^2': 512, '2^-1': 0.5, '10 - 4 - 3': 3, '24 / 4 / 2': 3, 'round(2.5)': 3, 'round(-2.5)': -3, 'floor(-2.5)': -3,
                             'pow(2, 5)': 32,
                             'min(3, 1, 2) + max(4, 5)': 6, '2 * (1 + 2)': 6, 'abs(-3) + ceil(1.2)': 5, 'min * 2': 14}.items():
            with self.subTest(text):
                self.assertEqual(self.value(text, min=7.0), wanted)

    def test_what_is_not_a_formula_is_refused(self):
        for text in ('', '1 +', '(1', '1)', '1 2', 'x & 2', 'f(1)', 'pow(2)', 'min()', "'a'", 'a.b', 'x = 1', '__import__("os")', '1e999', '1' * 501,
                     '(' * 70 + '1' + ')' * 70, '-' * 400 + '1'):
            with self.subTest(text[:20]), self.assertRaises(scenario.FormulaError):
                scenario.Formula(text)

    def test_what_has_no_value_says_why(self):
        for text, why in {'1 / 0': 'division by zero', 'ln(0)': 'logarithm', 'sqrt(-1)': 'square root', 'exp(1000)': 'finite', '10^400': 'finite',
                          '(-8)^0.5': 'finite'}.items():
            with self.subTest(text), self.assertRaisesRegex(scenario.NotComputed, why):
                self.value(text)

    def test_six_digits(self):
        for value, wanted in {1 / 3: '0.333333', 1234567: '1234570', 1234565: '1234570', 0.0000012345678: '0.00000123457', 1e-7: '1e-7', 1e15: '1e+15',
                              999999.5: '1000000',
                              -0.0: '0', 1399.9999999999998: '1400', -2.50: '-2.5'}.items():
            self.assertEqual(scenario.format_number(value), wanted)


class Scenarios(unittest.TestCase):
    INPUTS = [record('x_scenario', 'i1', kind='input', name='x', value=2), record('x_scenario', 'i2', kind='input', name='y', value=10)]

    def calc(self, name, formula):
        return record('x_scenario', 'c-' + name, kind='calc', name=name, formula=formula)

    def test_a_scenario_replaces_inputs_and_the_order_does_not_matter(self):
        d = Drawn('scenario.calc', [*self.INPUTS, self.calc('late', 'early + 1'), self.calc('early', 'x * y'),
                                    record('x_scenario', 's', 'Double', ('o',), kind='scenario'),
                                    record('x_scenario', 'o', kind='override', input='x', value=4)])
        self.assertIn('2 inputs, 2 calculations, 1 scenario', d.texts)
        self.assertTrue({'20', '21', '40', '41'} <= set(d.texts))
        self.assertEqual(d.found, [])

    def test_a_cycle_has_no_value_and_is_an_error(self):
        d = Drawn('scenario.calc', [*self.INPUTS, self.calc('a', 'b + 1'), self.calc('b', 'a + 1'), self.calc('after', 'a')])
        self.assertEqual(d.found, [('CALC', 'error', 'c-a'), ('CALC', 'error', 'c-b')])
        self.assertEqual(d.texts.count('n/a'), 3)

    def test_an_observed_value_changes_nothing(self):
        d = Drawn('scenario.calc', [*self.INPUTS, self.calc('a', 'x * y'), record('x_scenario', 'o', kind='observed', calc='a', value=25.5, tool='Sheet')])
        self.assertTrue({'20', 'observed 25.5 (Sheet)', 'difference +5.5'} <= set(d.texts))

    def sweep(self, **values):
        return Drawn('scenario.calc', [*self.INPUTS, self.calc('a', '1 / x'), record('x_scenario', 'w', 'W', kind='sweep', input='x', **values)])

    def test_the_points_of_a_sweep(self):
        self.assertIn('(4 points)', self.sweep(**{'from': 1, 'to': 2, 'step': 0.3}).text)
        self.assertIn('200 points', self.sweep(**{'from': 1, 'to': 2, 'points': 200}).text)
        self.assertEqual(self.sweep(**{'from': -1, 'to': 1, 'step': 1}).found, [('EVAL', 'warning', 'w')])
        self.assertIn('(1 point)', self.sweep(**{'from': 1, 'to': 2, 'step': 5}).text)

    def test_sweeps_that_are_refused(self):
        for values in ({'step': 0}, {'step': -1}, {'step': 0.001}, {'step': 1e-320}, {'points': 1}, {'points': 2.5}, {'points': 201}, {'step': 1, 'points': 3},
                       {'points': 3, 'plot': 'x'}):
            with self.subTest(values):
                d = self.sweep(**{'from': 1, 'to': 2, **values})
                self.assertEqual(d.found, [('SWEEP', 'error', 'w')])
                self.assertIn('Sweep left out: W', d.text)
        self.assertEqual(self.sweep(**{'from': 1, 'to': 2}).found, [('SWEEP', 'warning', 'w')])

    def test_many_calculations_in_a_chain(self):
        chain = [self.calc('n%d' % k, 'n%d + 1' % (k + 1)) for k in range(1500)]
        d = Drawn('scenario.calc', [*self.INPUTS, *chain, self.calc('n1500', 'x')])
        self.assertIn('1502', d.texts)
        self.assertEqual(d.found, [])


if __name__ == '__main__':
    unittest.main()
