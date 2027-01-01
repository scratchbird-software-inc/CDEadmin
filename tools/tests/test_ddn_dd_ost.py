"""Double Diamond records (``dd.diamond@1``) and opportunity solution trees (``ost.tree@1``): every conformance case against the reference scene (DDN revision 65903182d),
the checks of ``DD-RULES.md`` and ``OST-RULES.md`` through ``proc_dd.analyse``/``proc_ost.analyse`` and the arithmetic of a drawing."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_dd, proc_ost  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402

CASES = sorted(p.stem for p in (conformance.CONFORMANCE / 'sbn').glob('*.sbnd')) if conformance.CONFORMANCE.is_dir() else []


def numbered(first, last):
    return [n for n in CASES if n.split('-')[0].isdigit() and first <= int(n.split('-')[0]) <= last]


@unittest.skipUnless(CASES, 'the DDN conformance set is not checked out')
class ConformanceCases(unittest.TestCase):
    def test_every_double_diamond_case_matches_the_reference_scene(self):
        names = numbered(989, 1010)
        self.assertEqual(len(names), 22)
        self.assertEqual([n for n in names if conformance.verdict(n) != 'ok'], [])

    def test_every_opportunity_tree_case_matches_the_reference_scene(self):
        names = numbered(1011, 1029)
        self.assertEqual(len(names), 19)
        self.assertEqual([n for n in names if conformance.verdict(n) != 'ok'], [])


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def phase(key, word, members=(), kind='phase', title=None, note=None):
    return {'key': key, 'title': title or key, 'kind': kind, 'phase': word, 'note': note, 'members': list(members)}


def record(key, kind='research', rnd=None):
    return {'key': key, 'title': key, 'kind': kind, 'round': rnd, 'source': None, 'note': None}


def arrow(key, a, b, why='because'):
    return {'key': key, 'from': a, 'to': b, 'why': why}


class DoubleDiamondChecks(unittest.TestCase):
    def test_the_four_columns_are_fixed_in_order_and_extra_columns_follow(self):
        r = proc_dd.analyse([phase('p4', 'deliver', ['d']), phase('p1', 'discover', ['a']), phase('p5', 'discover', ['b']), phase('p6', 'explore', ['c'])],
                            [record('a'), record('b'), record('c'), record('d', 'evidence'), record('x')], [])
        self.assertEqual([c['role'] for c in r['columns']], ['fixed'] * 4 + ['repeat', 'unknown', 'loose'])
        self.assertEqual([c['written'] for c in r['columns'][:4]], [True, False, False, True])
        self.assertEqual([c['phase'] for c in r['columns'][:4]], list(proc_dd.PHASES))
        self.assertIn(('SBN-DD-PHASE', 'error', 'p5'), found(r))
        self.assertIn(('SBN-DD-PHASE', 'error', 'p6'), found(r))
        self.assertIn(('SBN-DD-PHASE', 'error', 'x'), found(r))

    def test_arrows_are_numbered_in_the_order_written_and_self_and_repeated_ones_are_dropped(self):
        r = proc_dd.analyse([phase('p', 'discover', ['a', 'b'])], [record('a'), record('b')],
                            [arrow('l1', 'b', 'a'), arrow('s', 'a', 'a'), arrow('l2', 'a', 'b'), arrow('l3', 'a', 'b', '')])
        self.assertEqual([(k['key'], k['number']) for k in r['links']], [('l1', 1), ('l2', 2)])
        self.assertIn(('SBN-DD-SELF', 'error', 's'), found(r))
        self.assertIn(('SBN-DD-DUPLICATE', 'warning', 'l3'), found(r))

    def test_kinds_why_evidence_orphans_and_rounds(self):
        r = proc_dd.analyse([phase('p', 'deliver', ['a', 'b', 'c']), phase('q', 'define', ['o'], kind=None)],
                            [record('a', 'concept', '1'), record('b', None, '1 '), record('c', 'idea', 'round 1'), record('o')], [arrow('l', 'a', 'b', '')])
        codes = found(r)
        self.assertIn(('SBN-DD-KIND', 'warning', 'b'), codes)
        self.assertIn(('SBN-DD-KIND', 'error', 'c'), codes)
        self.assertIn(('SBN-DD-KIND', 'warning', 'q'), codes)
        self.assertIn(('SBN-DD-WHY', 'warning', 'l'), codes)
        self.assertIn(('SBN-DD-EVIDENCE', 'warning', 'p'), codes)
        self.assertIn(('SBN-DD-ORPHAN', 'warning', 'c'), codes)
        self.assertEqual(r['rounds'], 2)

    def test_the_caption_and_the_arithmetic_of_a_drawing(self):
        self.assertEqual(proc_dd.caption(1, 1, 1), '1 record, 1 arrow, 1 round')
        self.assertEqual(proc_dd.caption(7, 6, 2), '7 records, 6 arrows, 2 rounds')
        # chapter section 13, example 1: the edge point of the first card toward the third
        self.assertEqual(proc_dd._edge_point((44.0, 155.0, 184.0, 102.0), (360.0, 207.5)), (228.0, 206.62))


def node(key, kind, **extra):
    return {'key': key, 'title': key, 'kind': kind, 'note': None, 'owner': None, 'source': None, 'evidence': None, 'status': None, 'result': None, **extra}


class OpportunityTreeChecks(unittest.TestCase):
    def test_each_node_hangs_under_its_first_allowed_parent_and_a_cycle_link_is_an_error_link(self):
        r = proc_ost.analyse([node('o', 'outcome'), node('a', 'opportunity'), node('b', 'opportunity'), node('s', 'solution')],
                             [{'from': 'o', 'to': 'a'}, {'from': 'o', 'to': 'b'}, {'from': 'a', 'to': 's'}, {'from': 'b', 'to': 's'}, {'from': 'b', 'to': 'a'}, {'from': 'a', 'to': 'b'}])
        by = {n['key']: n for n in r['nodes']}
        self.assertEqual((by['a']['parent'], by['b']['parent'], by['s']['parent']), ('o', 'o', 'a'))
        self.assertEqual([by[k]['depth'] for k in 'oabs'], [0, 1, 1, 2])
        self.assertIn(('SBN-OST-PARENT', 'error', 's'), found(r))
        self.assertIn(('SBN-OST-CYCLE', 'error', 'a'), found(r))

    def test_kinds_outcome_count_and_orphans(self):
        r = proc_ost.analyse([node('o1', 'outcome'), node('o2', 'outcome'), node('p', 'idea'), node('q', None), node('s', 'solution')], [{'from': 'o1', 'to': 's'}])
        codes = found(r)
        self.assertIn(('SBN-OST-OUTCOME', 'warning', 'o1'), codes)
        self.assertIn(('SBN-OST-KIND', 'error', 'p'), codes)
        self.assertIn(('SBN-OST-KIND', 'warning', 'q'), codes)
        self.assertIn(('SBN-OST-PARENT', 'error', 's'), codes)
        self.assertIn(('SBN-OST-ORPHAN', 'warning', 'p'), codes)
        none = proc_ost.analyse([node('a', 'opportunity')], [])
        self.assertIn(('SBN-OST-OUTCOME', 'warning', 'view'), found(none))

    def test_evidence_source_status_and_untested_assumptions(self):
        r = proc_ost.analyse([node('o', 'outcome'), node('a', 'opportunity', evidence='customer'), node('b', 'opportunity', evidence='validated', source='x'),
                              node('s', 'solution', status='running'), node('x', 'assumption'), node('t', 'test', status='finished', evidence='inferred')],
                             [{'from': 'o', 'to': 'a'}, {'from': 'o', 'to': 'b'}, {'from': 'a', 'to': 's'}, {'from': 's', 'to': 'x'}, {'from': 'x', 'to': 't'}])
        codes = found(r)
        for expected in (('SBN-OST-SOURCE', 'warning', 'a'), ('SBN-OST-EVIDENCE', 'warning', 'b'), ('SBN-OST-STATUS', 'warning', 's'), ('SBN-OST-STATUS', 'warning', 't'),
                         ('SBN-OST-EVIDENCE', 'warning', 't')):
            self.assertIn(expected, codes)
        self.assertNotIn('SBN-OST-UNTESTED', [c[0] for c in codes])
        self.assertIn(('SBN-OST-UNTESTED', 'warning', 'x'), found(proc_ost.analyse([node('x', 'assumption')], [])))
        by = {n['key']: n['mark'] for n in r['nodes']}
        self.assertEqual((by['a'], by['b'], by['t']), ('customer', '', ''))

    def test_the_caption_the_counts_and_the_layout_numbers(self):
        self.assertEqual(proc_ost.caption(1, 1, 1, 1, 0), '1 opportunity, 1 solution, 1 assumption, 1 test (0 done)')
        self.assertEqual(proc_ost.caption(4, 4, 4, 5, 2), '4 opportunities, 4 solutions, 4 assumptions, 5 tests (2 done)')
        # three leaves 0, 1, 2 and the parent of all three at 1; a second root continues the numbering
        order = ['o', 'a', 'b', 'c', 'r']
        tree = [('o', 'a'), ('o', 'b'), ('o', 'c')]
        self.assertEqual(proc_ost._numbers(order, tree), {'a': 0.0, 'b': 1.0, 'c': 2.0, 'o': 1.0, 'r': 3.0})


if __name__ == '__main__':
    unittest.main()
