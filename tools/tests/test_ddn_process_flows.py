"""The process, responsibility, production and procurement flows (``process.conformance@1``, ``process.discovery@1``, ``process.performance@1``,
``procurement.flow@1``, ``production.flow@1`` and ``role.resp@1``) against the reference scenes, and what their rules documents promise: the counts, what
is refused and the diagnostics."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import scene  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = {'process.conformance@1': 38, 'process.discovery@1': 35, 'process.performance@1': 32, 'procurement.flow@1': 38, 'production.flow@1': 32,
         'role.resp@1': 34}
DAY = '2026-12-01'


class Source:
    """A small source: elements and relations with the metadata block of one type."""

    def __init__(self, profile, block, title='A view'):
        self.head = 'view "view" as "%s"\n    with\n        id "view"\n%s        selection\n            include\n' % (profile, '        title "%s"\n' % title
                                                                                                                      if title else '')
        self.block, self.parts, self.keys = block, [], []

    def _meta(self, meta):
        rows = ''.join('                %s "%s"\n' % pair for pair in meta.items())
        return '        metadata\n            %s\n%s' % (self.block, rows) if meta else ''

    def add(self, key, title='', inside=(), role='object', **meta):
        members = '        members\n' + ''.join('            item\n                id "%s"\n' % m for m in inside) if inside else ''
        self.parts.append('element "%s" as "%s"\n    with\n        id "%s"\n%s%s%s'
                          % (key, role, key, '        title "%s"\n' % title if title else '', self._meta(meta), members))
        self.keys.append(key)
        return self

    def link(self, key, source, target, **meta):
        ends = ''.join('            item\n                definition\n                    id "%s"\n' % e for e in (source, target))
        self.parts.append('relation "%s" as "assoc"\n    with\n        id "%s"\n        endpoints\n%s%s' % (key, key, ends, self._meta(meta)))
        self.keys.append(key)
        return self

    def draw(self, review=False):
        chosen = ''.join('                item\n                    id "%s"\n' % k for k in self.keys)
        built = scene.build_scene('version sbnd_v1.00\n\n' + '\n'.join([*self.parts, self.head + chosen]), review=review)
        words = [r['text'] for i in built['items'] for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]
        found = [(d['code'][4:], d['severity'], d.get('target')) for d in built['diagnostics'] if d.get('code', '').startswith('SBN-')]
        return words, found


def log(profile, block, *events):
    source = Source(profile, block)
    for i, (case, activity, at) in enumerate(events):
        source.add('e%d' % i, kind='event', **{k: v for k, v in (('case', case), ('activity', activity), ('at', at)) if v})
    return source


def conformance_log(*events):
    """A model Received -> Paid -> Sent and the events of a log."""
    source = log('process.conformance@1', 'x_pconformance', *events)
    source.add('r', 'Received', kind='state', initial='yes').add('p', 'Paid', kind='state').add('s', 'Sent', kind='state', final='yes')
    return source.link('t1', 'r', 'p', kind='step', activity='Pay').link('t2', 'p', 's', kind='step', activity='Send')


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_case_of_the_six_types_matches(self):
        names = {profile: [] for profile in CASES}
        for path in sorted((conformance.CONFORMANCE / 'sbn').glob('*.sbnd')):
            names.get(conformance.profile_of(path.stem), []).append(path.stem)
        if not any(names.values()):
            self.skipTest('this conformance set is older than the six types')
        for profile, own in names.items():
            with self.subTest(profile):
                self.assertEqual(len(own), CASES[profile])
                self.assertEqual({n: v for n in own if (v := conformance.verdict(n)) != 'ok'}, {})


class Logs(unittest.TestCase):
    def test_a_case_conforms_is_incomplete_or_has_an_invalid_event(self):
        words, found = conformance_log(('C1', 'Pay', DAY), ('C1', 'Send', '2026-12-02'), ('C2', 'Pay', DAY), ('C3', 'Send', DAY)).draw()
        self.assertEqual(found, [])
        self.assertIn('3 states, 2 steps, 4 events in 3 cases: conforms 1, first invalid event 1, incomplete 1', words)

    def test_a_model_with_no_initial_state_and_a_step_to_nothing(self):
        source = Source('process.conformance@1', 'x_pconformance').add('a', 'A', kind='state', final='yes').add('e', kind='event', case='C1', activity='Go',
                                                                                                                at=DAY)
        source.link('t', 'a', 'e', kind='step', activity='Go')
        found = source.draw()[1]
        self.assertIn(('PCONFORMANCE-MODEL', 'warning', 'view'), found)
        self.assertIn(('PCONFORMANCE-STEP', 'error', 't'), found)
        self.assertIn(('PCONFORMANCE-MODEL', 'error', 'view'), source.draw(review=True)[1])

    def test_discovery_counts_what_follows_directly(self):
        words, found = log('process.discovery@1', 'x_pdiscovery', ('C1', 'A', DAY), ('C1', 'B', '2026-12-02'), ('C2', 'A', DAY), ('C2', 'B', '2026-12-02'),
                           ('C3', 'A', DAY)).draw()
        self.assertEqual(found, [])
        self.assertIn('67%', words)

    def test_discovery_warns_of_ties_duplicates_and_near_names(self):
        found = log('process.discovery@1', 'x_pdiscovery', ('C1', 'A', DAY), ('C1', 'A', DAY), ('C1', 'B', DAY), ('c1', 'A', DAY)).draw()[1]
        self.assertEqual({(code, severity) for code, severity, _ in found}, {('PDISCOVERY-' + c, 'warning') for c in ('TIE', 'DUPLICATE', 'SIMILAR')})

    def test_an_event_that_does_not_read_is_refused(self):
        for profile, block, missing, bad in (('process.discovery@1', 'x_pdiscovery', 'PDISCOVERY-EVENT', 'PDISCOVERY-EVENT'),
                                             ('process.performance@1', 'x_pperformance', 'PPERF-CASE', 'PPERF-TIME')):
            with self.subTest(profile):
                source = log(profile, block, ('C1', 'A', DAY), ('', 'B', DAY), ('C1', 'C', '2026-02-30'))
                self.assertEqual(source.draw()[1], [(missing, 'warning', 'e1'), (bad, 'error', 'e2')])
                self.assertIn((missing, 'error', 'e1'), source.draw(review=True)[1])

    def test_performance_limits_the_cases_it_reads(self):
        found = log('process.performance@1', 'x_pperformance', *(('C%d' % i, 'A', DAY) for i in range(62))).draw()[1]
        self.assertEqual(found, [('PPERF-LIMIT', 'warning', 'e60'), ('PPERF-LIMIT', 'warning', 'e61')])


class Responsibilities(unittest.TestCase):
    def source(self, *letters):
        source = Source('role.resp@1', 'x_role').add('r', 'Baker', role='container', kind='role').add('d', 'Bake', kind='responsibility', decision='decides')
        for i, letter in enumerate(letters):
            source.link('l%d' % i, 'r', 'd', kind='assign', **({'raci': letter} if letter else {}))
        return source

    def test_one_accountable_and_one_responsible(self):
        self.assertEqual(self.source('R', 'A').draw()[1], [])
        words, found = self.source('C').draw()
        self.assertEqual(found, [('ROLE-RACI', 'warning', 'd')] * len(found))
        self.assertTrue(found)
        self.assertIn('no A', ' '.join(words))

    def test_letters_that_are_wrong_or_missing(self):
        self.assertIn(('ROLE-LINK', 'error', 'l2'), self.source('R', 'A', 'RA').draw()[1])
        self.assertIn(('ROLE-LINK', 'warning', 'l2'), self.source('R', 'A', '').draw()[1])
        self.assertIn(('ROLE-LINK', 'error', 'l2'), self.source('R', 'A', '').draw(review=True)[1])


class Production(unittest.TestCase):
    def source(self, **handoff):
        work = {'kind': 'work', 'quantity': '4', 'as_of': DAY}
        source = Source('production.flow@1', 'x_production')
        source.add('a', 'Cutting', ['w1', 'w2', 'c'], 'container', kind='step').add('b', 'Packing', ['w3'], 'container', kind='step')
        source.add('c', 'Two saws', kind='constraint', type='capacity').add('w1', 'Frame', id='W-1', status='in-progress', **work)
        source.add('w2', 'Frame', id='W-2', status='blocked', **work).add('w3', 'Frame', id='W-3', status='done', **work)
        return source.add('h', kind='handoff', **{'from': 'cutting', 'to': 'Packing', 'count': '7', **handoff})

    def test_the_counts(self):
        words, found = self.source().draw()
        self.assertEqual(found, [])
        self.assertIn('2 steps, 3 work records, 1 handoff', words)
        self.assertIn('Work in progress: 2 (1 in-progress + 1 blocked)', words)
        self.assertIn('capacity: Two saws', words)

    def test_a_handoff_that_does_not_read_is_left_out(self):
        for wrong in ({'to': 'Shipping'}, {'to': 'Cutting'}, {'count': '2.5'}, {'count': '-1'}):
            with self.subTest(wrong):
                words, found = self.source(**wrong).draw()
                self.assertEqual(found, [('PRODUCTION-HANDOFF', 'error', 'h')])
                self.assertTrue(any(w.startswith('Handoff left out: ') for w in words))

    def test_a_work_record_is_counted_once_and_only_with_a_status(self):
        source = Source('production.flow@1', 'x_production').add('a', 'Cutting', ['w1', 'w2', 'w3'], 'container', kind='step')
        for key, id_, status in (('w1', 'W-1', 'planned'), ('w2', 'w-1', 'planned'), ('w3', 'W-3', 'shipped')):
            source.add(key, 'Frame', kind='work', id=id_, status=status, quantity='1', as_of=DAY)
        words, found = source.draw()
        self.assertEqual(found, [('PRODUCTION-WORK', 'error', 'w2'), ('PRODUCTION-WORK', 'error', 'w3')])
        self.assertIn('Not counted (same id as an earlier record): w-1', words)
        self.assertIn('Not counted (status not read: shipped): W-3', words)


class Procurement(unittest.TestCase):
    def matrix(self, *criteria, alternatives=('Alpha', 'Beta')):
        source = Source('procurement.flow@1', 'x_procurement')
        for i, title in enumerate(alternatives):
            source.add('a%d' % i, title, kind='alternative')
        for i, (weight, scores) in enumerate(criteria):
            source.add('c%d' % i, 'Criterion %d' % i, kind='criterion', scores=scores, **({'weight': weight} if weight else {}))
        return source

    def test_the_weighted_score_rounds_a_half_up(self):
        words, found = self.matrix(('1', 'Alpha=3.01, beta=4'), ('1', 'Alpha=3.02, Beta=0.25')).draw()
        self.assertEqual(found, [])
        self.assertIn('3.02', words)
        self.assertIn('2.13', words)
        self.assertIn('0 needs, 2 alternatives, 2 criteria, 0 orders', words)

    def test_a_missing_value_is_never_zero(self):
        source = self.matrix(('1', 'Alpha=3'), ('1', 'Alpha=5, Beta=5'))
        words, found = source.draw()
        self.assertEqual(found, [('PROCUREMENT-SCORE', 'warning', 'c0')])
        self.assertEqual((words.count('n/a'), words.count('4.00')), (1, 1))
        self.assertEqual(source.draw(review=True)[1], [('PROCUREMENT-SCORE', 'error', 'c0')])
        words, found = self.matrix(('', 'Alpha=3, Beta=4')).draw()
        self.assertEqual(found, [('PROCUREMENT-WEIGHT', 'warning', 'c0')])
        self.assertEqual(words.count('n/a'), 3)

    def test_numbers_and_names_that_do_not_read(self):
        words, found = self.matrix(('1.234', 'Alpha=3, Beta=4'), ('1000.01', 'Alpha=3, Beta=4')).draw()
        self.assertEqual(found, [('PROCUREMENT-WEIGHT', 'error', 'c0'), ('PROCUREMENT-WEIGHT', 'error', 'c1')])
        self.assertEqual(words.count('not read'), 2)
        found = self.matrix(('1', 'Alpha 3, Nobody=3, Beta=4, Beta=5, Alpha=high')).draw()[1]
        self.assertEqual(found, [('PROCUREMENT-SCORE', 'error', 'c0')] * 4)
        self.assertIn(('PROCUREMENT-WEIGHT', 'warning', 'view'), self.matrix(('0', 'Alpha=3, Beta=4')).draw()[1])

    def test_orders_and_links(self):
        source = Source('procurement.flow@1', 'x_procurement').add('p', 'Quotes', kind='plan', need='A mixer').add('x', 'PO-9', kind='order', status='ordered',
                                                                                                                   as_of=DAY)
        source.add('h', 'Desk', ['o'], 'container', kind='handoff').add('o', 'PO-1', kind='order', status='Shipped', as_of='2026-02-29')
        words, found = source.draw()
        self.assertEqual(sorted(found), [('PROCUREMENT-ASOF', 'error', 'o'), ('PROCUREMENT-LINK', 'error', 'p'), ('PROCUREMENT-LINK', 'warning', 'h'),
                                         ('PROCUREMENT-OUTSIDE', 'error', 'x'), ('PROCUREMENT-STATUS', 'error', 'o')])
        self.assertIn('PO-9: an order outside every handoff is not read', ' '.join(words))


class EveryType(unittest.TestCase):
    def test_a_view_with_nothing_in_it_says_so_and_draws_nothing(self):
        for profile, block, code in (('process.conformance@1', 'x_pconformance', 'PCONFORMANCE'), ('process.discovery@1', 'x_pdiscovery', 'PDISCOVERY'),
                                     ('process.performance@1', 'x_pperformance', 'PPERF'), ('procurement.flow@1', 'x_procurement', 'PROCUREMENT'),
                                     ('production.flow@1', 'x_production', 'PRODUCTION'), ('role.resp@1', 'x_role', 'ROLE')):
            with self.subTest(profile):
                words, found = Source(profile, block).draw()
                self.assertFalse([w for w in words if w.startswith('0 ')])           # not even the caption
                self.assertIn((code + '-EMPTY', 'warning', 'view'), found)


if __name__ == '__main__':
    unittest.main()
