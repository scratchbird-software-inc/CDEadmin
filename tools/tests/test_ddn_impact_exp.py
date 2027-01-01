"""The impact map (``impact.map@1``, cases 1030 to 1048) and the experiment record (``exp.record@1``, cases 1049 to 1071) against the DDN reference scenes
(revision 65903182d: ``rendering-impact-map.md``, ``rendering-experiment.md``, ``profiles/src/impact.ts``, ``exp.ts``), the checks of ``IMPACT-RULES.md`` and ``EXP-RULES.md``
through ``proc_impact.analyse``/``proc_exp.analyse`` and the arithmetic of a drawing through ``build_scene``."""

from __future__ import annotations

import glob
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pgadmin.cdeadmin.ddn_render import proc_exp, proc_impact, scene as scene_module  # noqa: E402
import test_ddn_conformance_set as conformance  # noqa: E402


def node(key, kind, **extra):
    return {'key': key, 'title': key, 'kind': kind, 'note': None, 'owner': None, 'measure': None, 'status': None, 'evidence': None, 'decision': None, 'reason': None,
            'method': None, 'date': None, 'source': None, **extra}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


def cases(first, last):
    names = sorted(os.path.basename(f)[:-5] for f in glob.glob(str(conformance.CONFORMANCE / 'sbn' / '*.sbnd')))
    return [n for n in names if n[:4].isdigit() and first <= int(n[:4]) <= last]


@unittest.skipUnless((conformance.CONFORMANCE / 'sbn').is_dir(), 'needs the conformance set of the notation')
class AgainstTheReference(unittest.TestCase):
    def test_every_impact_map_case_matches(self):
        names = cases(1030, 1048)
        self.assertEqual(len(names), 19)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})

    def test_every_experiment_record_case_matches(self):
        names = cases(1049, 1071)
        self.assertEqual(len(names), 23)
        self.assertEqual({n: conformance.verdict(n) for n in names if conformance.verdict(n) != 'ok'}, {})


class ImpactChecks(unittest.TestCase):
    def test_a_clean_map_has_no_diagnostics_and_counts_shipped_deliverables(self):
        r = proc_impact.analyse([node('g', 'goal', measure='m'), node('a', 'actor'), node('i', 'impact'), node('d', 'deliverable', status='shipped', evidence='seen')],
                                [('g', 'a'), ('a', 'i'), ('i', 'd')])
        self.assertEqual(r['issues'], [])
        self.assertEqual((r['actors'], r['impacts'], r['deliverables'], r['shipped']), (1, 1, 1, 1))
        self.assertEqual([n['depth'] for n in r['nodes']], [0, 1, 2, 3])

    def test_goal_parent_and_status_checks(self):
        r = proc_impact.analyse([node('g1', 'goal'), node('g2', 'goal'), node('d', 'deliverable', status='finished')], [('g1', 'g2')])
        codes = found(r)
        self.assertIn(('SBN-IMPACT-GOAL', 'warning', 'g1'), codes)
        self.assertIn(('SBN-IMPACT-PARENT', 'error', 'g2'), codes)
        self.assertIn(('SBN-IMPACT-STATUS', 'warning', 'd'), codes)
        self.assertIn(('SBN-IMPACT-ORPHAN', 'warning', 'd'), codes)
        self.assertEqual([i['code'] for i in proc_impact.analyse([node('a', 'actor')], [])['issues'] if i['code'] == 'SBN-IMPACT-GOAL'], ['SBN-IMPACT-GOAL'])

    def test_a_second_parent_is_an_error_and_the_first_stays_the_tree_parent(self):
        r = proc_impact.analyse([node('g', 'goal', measure='m'), node('a', 'actor'), node('i1', 'impact'), node('i2', 'impact'), node('d', 'deliverable')],
                                [('g', 'a'), ('a', 'i1'), ('a', 'i2'), ('i1', 'd'), ('i2', 'd')])
        self.assertIn(('SBN-IMPACT-PARENT', 'error', 'd'), found(r))
        self.assertEqual(next(n for n in r['nodes'] if n['key'] == 'd')['parent'], 'i1')

    def test_a_cycle_is_an_error_and_the_last_link_is_not_a_tree_link(self):
        r = proc_impact.analyse([node('a', 'actor'), node('i', 'impact')], [('a', 'i'), ('i', 'a')])
        self.assertIn(('SBN-IMPACT-CYCLE', 'error', 'a'), found(r))
        self.assertEqual({n['key']: n['parent'] for n in r['nodes']}, {'a': None, 'i': 'a'})

    def test_kinds_missing_unknown_and_the_caption(self):
        r = proc_impact.analyse([node('a', None), node('b', 'sprint')], [])
        self.assertEqual([c for c in found(r) if c[0] == 'SBN-IMPACT-KIND'], [('SBN-IMPACT-KIND', 'error', 'b'), ('SBN-IMPACT-KIND', 'warning', 'a')])
        self.assertEqual(proc_impact.caption(1, 1, 1, 0), '1 actor, 1 impact, 1 deliverable (0 shipped)')
        self.assertEqual(proc_impact.caption(3, 4, 6, 2), '3 actors, 4 impacts, 6 deliverables (2 shipped)')


class ExperimentChecks(unittest.TestCase):
    def test_a_clean_record(self):
        r = proc_exp.analyse([node('h', 'hypothesis', decision='accept', reason='r'), node('e', 'experiment', status='done'), node('c', 'criterion'), node('o', 'observation')],
                             [('h', 'e'), ('e', 'c'), ('e', 'o')])
        self.assertEqual(r['issues'], [])
        self.assertEqual((r['hypotheses'], r['experiments'], r['criteria'], r['observations']), (1, 1, 1, 1))

    def test_decision_status_and_missing_parts(self):
        r = proc_exp.analyse([node('h', 'hypothesis', decision='probably'), node('e', 'experiment', decision='accept', status='finished')], [('h', 'e')])
        codes = found(r)
        self.assertIn(('SBN-EXP-DECISION', 'error', 'h'), codes)
        self.assertIn(('SBN-EXP-DECISION', 'warning', 'e'), codes)
        self.assertIn(('SBN-EXP-STATUS', 'warning', 'e'), codes)
        self.assertIn(('SBN-EXP-OBSERVATION', 'warning', 'h'), codes)
        self.assertIn(('SBN-EXP-REASON', 'warning', 'h'), codes)
        self.assertIn(('SBN-EXP-CRITERION', 'warning', 'e'), codes)
        self.assertIn(('SBN-EXP-EMPTY', 'warning', 'x'), found(proc_exp.analyse([node('x', 'hypothesis')], [])))

    def test_an_observation_from_a_hypothesis_is_a_root_and_a_wrong_parent_error(self):
        r = proc_exp.analyse([node('h', 'hypothesis'), node('o', 'observation')], [('h', 'o')])
        self.assertIn(('SBN-EXP-PARENT', 'error', 'o'), found(r))
        self.assertIsNone(next(n for n in r['nodes'] if n['key'] == 'o')['parent'])

    def test_the_caption(self):
        self.assertEqual(proc_exp.caption(1, 1, 1, 1), '1 hypothesis, 1 experiment, 1 criterion, 1 observation')
        self.assertEqual(proc_exp.caption(2, 3, 0, 5), '2 hypotheses, 3 experiments, 0 criteria, 5 observations')


class BuiltThroughTheScene(unittest.TestCase):
    @staticmethod
    def text(profile, section, kinds):
        out = ['version sbnd_v1.00\n']
        for key, kind in kinds:
            out.append('element "%s" as "object"\n    with\n        id "%s"\n        title "%s"\n        metadata\n            %s\n                kind "%s"\n' % (key, key, key.upper(), section, kind))
        for i in range(len(kinds) - 1):
            out.append('relation "l%d" as "assoc"\n    with\n        id "l%d"\n        endpoints\n            item\n                definition\n                    id "%s"\n'
                       '            item\n                definition\n                    id "%s"\n' % (i, i, kinds[i][0], kinds[i + 1][0]))
        out.append('view "v" as "%s"\n    with\n        id "v"\n        title "T"\n' % profile)
        return '\n'.join(out)

    @staticmethod
    def words(s):
        return [r['text'] for i in s['items'] for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]

    def test_an_impact_map_has_margin_words_and_a_caption_and_is_not_refused(self):
        s = scene_module.build_scene(self.text('impact.map@1', 'x_impact', [('g', 'goal'), ('a', 'actor'), ('i', 'impact'), ('d', 'deliverable')]))
        w = self.words(s)
        for word in ('Goal', 'Who', 'How', 'What', 'Deliverable', '1 actor, 1 impact, 1 deliverable (0 shipped)'):
            self.assertIn(word, w)
        self.assertNotIn('SBN-PROFILE-NOT-DRAWN', [d['code'] for d in s['diagnostics']])

    def test_an_experiment_record_has_no_margin_words(self):
        s = scene_module.build_scene(self.text('exp.record@1', 'x_exp', [('h', 'hypothesis'), ('e', 'experiment'), ('c', 'criterion')]))
        w = self.words(s)
        self.assertIn('1 hypothesis, 1 experiment, 1 criterion, 0 observations', w)
        self.assertNotIn('Who', w)
        self.assertNotIn('SBN-PROFILE-NOT-DRAWN', [d['code'] for d in s['diagnostics']])


if __name__ == '__main__':
    unittest.main()
