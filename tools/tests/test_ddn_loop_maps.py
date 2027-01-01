"""The six loop and map types (``causal.loop@1``, ``circular.returns@1``, ``stock.flow@1``, ``stakeholder.map@1``, ``wardley.map@1`` and ``scor.map@1``)
against the reference drawings of the notation, and what their rules documents promise: the counts and captions, the arithmetic, what is refused and the
diagnostics in a draft and in a review."""

from __future__ import annotations

import glob
import math
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_causal_loop as causal, proc_circular_returns as returns, proc_loop_expression as language  # noqa: E402
# noqa: E402
from pgadmin.cdeadmin.ddn_render import proc_scor_map as scor, proc_stakeholder_map as stakeholder, proc_stock_flow as stock, proc_wardley_map as wardley, scene
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = conformance.CONFORMANCE / 'sbn'
COUNTS = {'causal.loop@1': 27, 'circular.returns@1': 34, 'stock.flow@1': 44, 'stakeholder.map@1': 33, 'wardley.map@1': 36, 'scor.map@1': 31}
PREFIXES = ('SBN-CAUSAL-', 'SBN-RETURNS-', 'SBN-STOCKFLOW-', 'SBN-STAKEHOLDER-', 'SBN-WARDLEY-', 'SBN-SCOR-')

# What a case reports: the code without SBN- and how it is raised. 'missing' is a warning in a draft and an error in a review, 'wrong' always an error,
# 'remark' always a warning.
REPORTED = {
    '1984-causal-duplicate-link': [('CAUSAL-LINK', 'remark')],
    '1985-causal-polarity-missing': [('CAUSAL-POLARITY', 'missing')],
    '1986-causal-polarity-wrong': [('CAUSAL-POLARITY', 'wrong')],
    '1989-causal-variable-unnamed': [('CAUSAL-VARIABLE', 'missing')],
    '1990-causal-link-end': [('CAUSAL-LINK', 'wrong')],
    '1993-causal-empty': [('CAUSAL-EMPTY', 'remark')],
    '1994-causal-limit-variables': [('CAUSAL-LIMIT', 'remark')],
    '2114-returns-quantity-missing': [('RETURNS-QUANTITY', 'missing')],
    '2115-returns-quantity-bad': [('RETURNS-QUANTITY', 'wrong')] * 3,
    '2116-returns-quantity-zero': [('RETURNS-QUANTITY', 'remark')],
    '2118-returns-disposition-unknown': [('RETURNS-DISPOSITION', 'wrong')],
    '2121-returns-recovery-evidence': [('RETURNS-RECOVERY', 'missing')],
    '2125-returns-outside-product': [('RETURNS-OUTSIDE', 'wrong')],
    '2149-stock-option-steps': [('STOCKFLOW-OPTION', 'wrong')],
    '2152-stock-option-missing': [('STOCKFLOW-OPTION', 'missing')],
    '2155-stock-initial-missing': [('STOCKFLOW-VALUE', 'missing')],
    '2160-stock-expression-unknown': [('STOCKFLOW-EXPRESSION', 'wrong')],
    '2161-stock-cycle': [('STOCKFLOW-CYCLE', 'wrong')],
    '2162-stock-simulation-zero': [('STOCKFLOW-SIMULATION', 'wrong')],
    '2166-stock-unit-mismatch': [('STOCKFLOW-UNIT', 'remark')],
    '2173-stock-empty': [('STOCKFLOW-EMPTY', 'remark')],
    '2325-stakeholder-pair-limit': [('STAKEHOLDER-LIMIT', 'remark')],
    '2326-stakeholder-relation-self': [('STAKEHOLDER-RELATION', 'wrong')],
    '2329-stakeholder-name-missing': [('STAKEHOLDER-NAME', 'missing')],
    '2330-stakeholder-value-missing': [('STAKEHOLDER-VALUE', 'missing')] * 4,
    '2332-stakeholder-value-outside': [('STAKEHOLDER-VALUE', 'wrong')] * 2,
    '2335-stakeholder-scale-steps': [('STAKEHOLDER-SCALE', 'wrong')],
    '2337-stakeholder-axis-same': [('STAKEHOLDER-AXIS', 'remark')],
    '2339-stakeholder-type-missing': [('STAKEHOLDER-TYPE', 'missing')],
    '2341-stakeholder-outside': [('STAKEHOLDER-OUTSIDE', 'wrong')],
    '2360-wardley-movement-same': [('WARDLEY-MOVEMENT', 'remark'), ('WARDLEY-ALONE', 'remark')],
    '2364-wardley-dependency-repeat': [('WARDLEY-LINK', 'remark')],
    '2365-wardley-cycle': [('WARDLEY-CYCLE', 'wrong')],
    '2366-wardley-evolution-missing': [('WARDLEY-VALUE', 'missing')] * 2,
    '2373-wardley-same-place': [('WARDLEY-SAME-PLACE', 'remark')],
    '2376-wardley-empty': [('WARDLEY-EMPTY', 'remark')],
    '2009-scor-category-missing': [('SCOR-CATEGORY', 'missing')],
    '2011-scor-category-twice': [('SCOR-CATEGORY', 'wrong')],
    '2014-scor-process-name': [('SCOR-PROCESS', 'missing')],
    '2016-scor-measure-value-missing': [('SCOR-MEASURE', 'missing')],
    '2017-scor-measure-value-bad': [('SCOR-MEASURE', 'wrong')],
    '2020-scor-outside-category': [('SCOR-OUTSIDE', 'wrong')],
    '2022-scor-duplicate-process': [('SCOR-DUPLICATE', 'remark')],
    '2026-scor-fields-unread': [('SCOR-PROCESS', 'remark'), ('SCOR-MEASURE', 'remark')],
}


def obj(key, **extra):
    return {'key': key, 'title': key, **extra}


def link(key, a, z, **extra):
    return {'key': key, 'from': a, 'to': z, **extra}


def codes(result):
    return sorted((i['code'].split('-', 2)[2], i['severity'], i['target']) for i in result['issues'])


@unittest.skipUnless((CASES / '1984-causal-duplicate-link.sbnd').is_file(), 'needs a conformance set of the notation that has these types')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_matches(self):
        names = {profile: [] for profile in COUNTS}
        for file in sorted(glob.glob(str(CASES / '*.sbnd'))):
            name = os.path.basename(file)[:-5]
            if conformance.profile_of(name) in names:
                names[conformance.profile_of(name)].append(name)
        self.assertEqual({profile: len(found) for profile, found in names.items()}, COUNTS)
        verdicts = {name: conformance.verdict(name) for found in names.values() for name in found}
        self.assertEqual({name: verdict for name, verdict in verdicts.items() if verdict != 'ok'}, {})

    def test_what_a_draft_and_a_review_report(self):
        for case, expected in REPORTED.items():
            text = (CASES / (case + '.sbnd')).read_text()
            for review in (False, True):
                with self.subTest(case=case, review=review):
                    found = [(d['code'][4:], d['severity']) for d in scene.build_scene(text, review=review)['diagnostics'] if d.get('code',
                            '').startswith(PREFIXES)]
                    wanted = [(code, 'error' if how == 'wrong' or (how == 'missing' and review) else 'warning') for code, how in expected]
                    self.assertEqual(found, wanted)


class CausalLoops(unittest.TestCase):
    def test_an_even_number_of_negative_links_reinforces(self):
        r = causal.analyse([obj('a'), obj('b'), obj('d')], [link('1', 'a', 'b', polarity='+'), link('2', 'b', 'a', polarity='negative'),
                                                            link('3', 'b', 'd', polarity='-'),
                                                         link('4', 'd', 'a', polarity='positive'), link('5', 'd', 'd', polarity='-')])
        self.assertEqual([(g['name'], g['path'], g['negative']) for g in r['loops']], [('B1', [0, 1], 1), ('B2', [0, 1, 2], 1), ('B3', [2], 1)])
        self.assertEqual(causal.caption(r), '3 variables, 5 links, 3 loops (0 reinforcing, 3 balancing)')
        r = causal.analyse([obj('a'), obj('b')], [link('1', 'a', 'b', polarity='-'), link('2', 'b', 'a', polarity='-')])
        self.assertEqual([g['name'] for g in r['loops']], ['R1'])

    def test_a_link_with_no_polarity_is_in_no_loop(self):
        r = causal.analyse([obj('a'), obj('b')], [link('1', 'a', 'b', polarity='+'), link('2', 'b', 'a')])
        self.assertEqual((r['loops'], len(r['links'])), ([], 2))

    def test_the_search_stops_at_its_limit_in_a_dense_diagram(self):
        n = 20
        paths, more = causal.find_loops(n, {(a, z): 1 for a in range(n) for z in range(n) if a != z})
        self.assertTrue(more)
        self.assertEqual(len(paths), causal.MAX_LOOPS)

    def test_a_long_chain_without_a_loop_is_searched_quickly(self):
        n = 30
        self.assertEqual(causal.find_loops(n, {(a, z): 1 for a in range(n) for z in range(a + 1, n)}), ([], False))


class Returns(unittest.TestCase):
    def test_quantities_are_added_by_unit_in_whole_thousandths(self):
        products = [obj('p%d' % i, quantity=q, unit=u, disposition=d) for i, (q, u, d) in enumerate((('0.1', 'kg', 'repair'), ('0.2', 'KG', 'repair'),
                ('3', 'pieces', 'recycle')))]
        r = returns.analyse([obj('r', members=['p0', 'p1', 'p2'])], products)
        self.assertEqual(r['issues'], [])
        self.assertEqual(returns.caption(r), '3 products, 1 reason, 2 dispositions')
        self.assertTrue(any('0.3 kg' in cell for row in r['by_disposition'] for cell in row), r['by_disposition'])

    def test_what_reads_as_a_quantity(self):
        self.assertEqual([returns.thousandths(t) for t in ('12', '0.5', '1.2345', '-1', '1,5', '1e3', '')], [12000, 500, None, None, None, None, None])
        self.assertEqual((returns.share(1, 8, 'kg'), returns.share(0, 0, 'kg')), ('13% of 0.008 kg', 'n/a'))


class Expressions(unittest.TestCase):
    def value(self, text, **env):
        return language.Expression(text).value(env)

    def test_arithmetic(self):
        self.assertEqual(self.value('1 + 2 * 3'), 7)
        self.assertEqual(self.value('(1 + 2) * a', a=4), 12)
        self.assertEqual(language.Expression('b * a + b').symbols and set(language.Expression('b * a + b').symbols), {'a', 'b'})

    def test_what_is_not_the_language_is_refused(self):
        for text in ('', '1 +', '(1', 'a b', '__import__("os")', 'a.b', 'a[0]', 'x = 1', '"text"', 'lambda: 1', '1; 2', 'nofunction(1)'):
            with self.subTest(text=text), self.assertRaises(language.ExpressionError):
                language.Expression(text)

    def test_a_result_that_cannot_be_computed_is_refused(self):
        for text in ('1 / 0', 'ln(0)', 'sqrt(0 - 1)'):
            with self.subTest(text=text), self.assertRaises(language.ExpressionError):
                self.value(text)

    def test_the_length_and_the_depth_are_limited(self):
        self.assertEqual(self.value('(' * 60 + '1' + ')' * 60), 1)
        self.assertEqual(self.value('1' + ' ' * 499), 1)
        for text in ('(' * 70 + '1' + ')' * 70, '-' * 200 + '1', '1' + ' ' * 500, '(' * 5000 + '1' + ')' * 5000):
            with self.subTest(size=len(text)), self.assertRaises(language.ExpressionError):
                language.Expression(text)


class StockAndFlow(unittest.TestCase):
    def model(self, rate='k * S', **options):
        elements = [obj('S', kind='stock', initial=100), obj('k', kind='constant', value='0.5'), obj('c', kind='cloud')]
        return stock.analyse(elements, [link('f', 'c', 'S', kind='flow', rate=rate, name='In')], {'step': 0.1, 'horizon': 2, **options})

    def test_growth_follows_the_exact_solution(self):
        r = self.model()
        self.assertEqual(r['issues'], [])
        self.assertEqual(stock.caption(r), 'simulated, RK4, step 0.1, horizon 2, 20 steps')
        self.assertEqual(len(r['values']), 21)
        self.assertAlmostEqual(r['values'][-1][0], 100 * math.e, delta=1e-3)

    def test_nothing_is_simulated_when_something_is_missing_or_wrong(self):
        for r, code in ((self.model(rate=''), 'EXPRESSION'), (self.model(rate='nothing'), 'EXPRESSION'), (self.model(horizon=0.25), 'OPTION'),
                        (self.model(step=''), 'OPTION'),
                        (self.model(step=0.000001, horizon=1000), 'OPTION'), (self.model(rate='1 / (S - 100)'), 'SIMULATION')):
            self.assertIn(code, [i[0] for i in codes(r)])
            self.assertIsNone(r['values'])
            self.assertEqual(stock.caption(r), 'not simulated')

    def test_the_last_step_is_reported_once(self):
        self.assertEqual((stock.sampled(10, 5), stock.sampled(10, 4)), ([0, 5, 10], [0, 4, 8, 10]))


class Stakeholders(unittest.TestCase):
    def test_counts_links_and_values(self):
        r = stakeholder.analyse([obj('a', x='2.50', y=4), obj('b', x=7, y='3,5'), obj('g', kind='group', x=1, y=1)],
                                [link('1', 'a', 'b', type='knows', direction='Directed'), link('2', 'b', 'b', type='is'), link('3', 'a', 'g', type='in')], {})
        self.assertEqual(stakeholder.caption(r), '2 stakeholders, 1 relationship')
        self.assertEqual([(p['x'], p['x_text'], p['y'], p['y_text'], p['links']) for p in r['people']],
                         [(250, '2.5', 400, '4', 1), (None, '7 (outside the scale)', None, 'not read: 3,5', 1)])
        self.assertEqual(codes(r), [('KIND', 'error', 'g'), ('RELATION', 'error', '2'), ('RELATION', 'error', '3'), ('VALUE', 'error', 'b'),
                                    ('VALUE', 'error', 'b')])

    def test_a_scale_that_does_not_read_gives_one_to_five(self):
        for options, scale, count in (({}, (1, 5), 0), ({'scale_min': -3, 'scale_max': 3}, (-3, 3), 0), ({'scale_max': 10}, (1, 10), 0),
                                      ({'scale_min': 5, 'scale_max': 5}, (1, 5), 1),
                                      ({'scale_min': 0, 'scale_max': 11}, (1, 5), 1), ({'scale_min': '1.5'}, (1, 5), 1)):
            r = stakeholder.analyse([obj('a', x=2, y=2)], [], options)
            self.assertEqual((r['scale'], [i[0] for i in codes(r)]), (scale, ['SCALE'] * count), options)

    def test_an_undirected_relationship_is_the_same_either_way_round(self):
        people = [obj('a', x=1, y=1), obj('b', x=2, y=2)]
        both = lambda way: stakeholder.analyse(people, [link('1', 'a', 'b', type='knows', direction=way), link('2', 'b', 'a', type='Knows', direction=way)], {})
        self.assertEqual([i[0] for i in codes(both('undirected'))], ['DUPLICATE'])
        self.assertEqual(codes(both('directed')), [])


class WardleyMaps(unittest.TestCase):
    def test_heights_come_from_the_longest_chain(self):
        objects = [obj('n', kind='need', evolution='0.5')] + [obj(k, kind='component', evolution=e) for k, e in (('a', '0.1'), ('b', '0.2'), ('d', '0.3'))]
        needs = [link(a + z, a, z, kind='dependency') for a, z in (('n', 'd'), ('n', 'a'), ('a', 'b'), ('b', 'd'), ('d', 'a'))]
        r = wardley.analyse(objects, needs)
        self.assertEqual(r['levels'], {'a': 1, 'b': 2, 'd': 3})
        self.assertEqual([e['height'] for e in r['components']], [750, 500, 250])
        self.assertEqual(codes(r), [('CYCLE', 'error', 'da')])
        self.assertEqual(wardley.caption(r), '1 need, 3 components, 5 dependencies, 0 movements')
        self.assertEqual([wardley.height_at(k, 6) for k in range(1, 7)], [857, 714, 571, 429, 286, 143])

    def test_what_reads_as_a_number(self):
        self.assertEqual([wardley.thousandths(t) for t in ('0', '0.5', '0.125', '1', '1.000')], [0, 500, 125, 1000, 1000])
        self.assertEqual([wardley.thousandths(t) for t in ('1.001', '.5', '0.1234', '-0.2', '1e-1', 'half', '')], [None] * 7)
        self.assertEqual([wardley.number_text(v) for v in (0, 500, 250, 1000)], ['0', '0.5', '0.25', '1'])

    def test_links_that_are_not_drawn_are_written(self):
        objects = [obj('n', kind='need', evolution=0), obj('a', kind='component', evolution=1), obj('x', evolution=1)]
        r = wardley.analyse(objects, [link('1', 'a', 'n', kind='dependency'), link('2', 'a', 'a', kind='dependency'), link('3', 'n', 'x', kind='dependency'),
                                      link('4', 'n', 'a', kind='movement', target=1), link('5', 'a', 'a', kind='movement')])
        self.assertEqual((r['dependencies'], r['movements'], len(r['left_out'])), ([], [], 6))

    def test_a_long_chain_written_backwards(self):
        keys = ['c%d' % i for i in range(60)]
        levels, loops = wardley.find_levels(['n'], keys, [*reversed(list(zip(keys, keys[1:]))), ('n', 'c0')])
        self.assertEqual((levels['c0'], levels['c59'], loops), (1, 60, set()))


class ScorMaps(unittest.TestCase):
    def test_numbers_are_rounded_to_two_decimals(self):
        self.assertEqual([scor.number_text(t) for t in ('98.456', '7.0', '12.5', '-3', '0', '0.005')], ['98.46', '7', '12.5', '-3', '0', '0.01'])
        self.assertEqual([scor.number_text(t) for t in ('1,5', '1e3', '.5', 'ten', '', '9' * 400)], [None] * 6)

    def test_counts_and_the_caption(self):
        r = scor.analyse([obj('s', category='Source', members=['a', 'b']), obj('p', category='plan')], [obj('a', owner='X'), obj('b', kind='measure', value=12,
                unit='days', target=10)])
        self.assertEqual(scor.caption(r), '1 category used, 1 sub-process, 1 measure')
        self.assertEqual([scor.counts(r['categories'].get(w)) for w in ('plan', 'source', 'return')], ['0 sub-processes, 0 measures',
                '1 sub-process, 1 measure', 'not written'])
        measure = r['categories']['source']['measure'][0]
        self.assertEqual((measure['value_text'], measure['target_text']), ('12 days', '10 days'))
        self.assertEqual(codes(r), [('EMPTY', 'warning', 'p')])

    def test_a_category_left_out_takes_all_it_holds_with_it(self):
        r = scor.analyse([obj('one', category='source', members=['a']), obj('two', category='SOURCE', members=['b']), obj('three', category='deliver',
                members=['d'])],
                         [obj('a'), obj('b'), obj('d')])
        self.assertEqual(scor.caption(r), '1 category used, 1 sub-process, 0 measures')
        self.assertEqual(codes(r), [('CATEGORY', 'error', 'three'), ('CATEGORY', 'error', 'two')])
        self.assertEqual(len(r['left_out']), 2)


if __name__ == '__main__':
    unittest.main()
