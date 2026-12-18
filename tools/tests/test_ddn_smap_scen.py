"""Diagnostics of the strategy map (``smap.map@1``) and the scenario board (``scen.board@1``): the checks of ``SMAP-RULES.md`` and ``SCEN-RULES.md``
(``profiles/src/smap.ts``, ``scen.ts`` of DDN revision 3a70cc4ea), through ``proc_smap.analyse``/``proc_scen.analyse`` and through ``build_scene`` for a drawn map and board."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import proc_scen, proc_smap, scene as scene_module  # noqa: E402


def band(key, kind='perspective', members=()):
    return {'key': key, 'kind': kind, 'members': list(members)}


def objective(key, kind='objective', title=None):
    return {'key': key, 'title': title or key, 'kind': kind, 'owner': None, 'note': None}


def link(key, a, b, hypothesis='we believe it', strength=None):
    return {'key': key, 'from': a, 'to': b, 'hypothesis': hypothesis, 'strength': strength}


def found(result):
    return sorted((i['code'], i['severity'], i['target']) for i in result['issues'])


class StrategyMapChecks(unittest.TestCase):
    def test_a_clean_map_has_no_diagnostics(self):
        r = proc_smap.analyse([band('p', members=['a', 'b'])], [objective('a'), objective('b')], [link('l', 'a', 'b')])
        self.assertEqual(r['issues'], [])
        self.assertEqual([k['opposite'] for k in r['links']], [False])

    def test_an_objective_outside_every_perspective_is_an_error_and_loose(self):
        r = proc_smap.analyse([band('p', members=['a'])], [objective('a'), objective('x')], [link('l', 'a', 'x')])
        self.assertIn(('DDN-SMAP-PERSPECTIVE', 'error', 'x'), found(r))
        self.assertEqual(r['loose'], ['x'])

    def test_an_objective_with_no_hypothesis_in_a_map_of_two_is_an_orphan_warning(self):
        r = proc_smap.analyse([band('p', members=['a', 'b'])], [objective('a'), objective('b')], [])
        self.assertEqual(found(r), [('DDN-SMAP-ORPHAN', 'warning', 'a'), ('DDN-SMAP-ORPHAN', 'warning', 'b')])
        self.assertEqual(proc_smap.analyse([band('p', members=['a'])], [objective('a')], [])['issues'], [])

    def test_kinds_unknown_missing_and_wrong(self):
        r = proc_smap.analyse([band('p1', 'swimlane', ['a']), band('p2', None, ['b']), band('p3', 'objective', ['c'])],
                              [objective('a', 'objective'), objective('b', 'objective'), objective('c', 'perspective')],
                              [link('l1', 'a', 'b'), link('l2', 'b', 'c')])
        self.assertEqual(found(r), [('DDN-SMAP-KIND', 'error', 'p1'), ('DDN-SMAP-KIND', 'warning', 'p2'), ('DDN-SMAP-PERSPECTIVE', 'error', 'c'),
                                    ('DDN-SMAP-PERSPECTIVE', 'error', 'p3')])
        no_kind = proc_smap.analyse([band('p', members=['a'])], [objective('a', None)], [])
        self.assertEqual(found(no_kind), [('DDN-SMAP-KIND', 'warning', 'a')])

    def test_a_self_hypothesis_is_an_error_and_not_counted(self):
        r = proc_smap.analyse([band('p', members=['a', 'b'])], [objective('a'), objective('b')], [link('s', 'a', 'a'), link('l', 'a', 'b')])
        self.assertIn(('DDN-SMAP-SELF', 'error', 's'), found(r))
        self.assertEqual([k['key'] for k in r['links']], ['l'])

    def test_a_repeated_hypothesis_is_a_warning_and_kept_once(self):
        r = proc_smap.analyse([band('p', members=['a', 'b'])], [objective('a'), objective('b')], [link('l1', 'a', 'b'), link('l2', 'a', 'b')])
        self.assertEqual(found(r), [('DDN-SMAP-DUPLICATE', 'warning', 'l2')])
        self.assertEqual([k['key'] for k in r['links']], ['l1'])

    def test_a_hypothesis_without_words_is_incomplete_and_opposite_links_are_flagged(self):
        r = proc_smap.analyse([band('p', members=['a', 'b'])], [objective('a'), objective('b')], [link('l1', 'a', 'b', ''), link('l2', 'b', 'a')])
        self.assertEqual(found(r), [('DDN-SMAP-HYPOTHESIS', 'warning', 'l1')])
        self.assertEqual([k['opposite'] for k in r['links']], [True, True])

    def test_an_empty_perspective_is_a_warning(self):
        r = proc_smap.analyse([band('p1', members=['a']), band('p2')], [objective('a')], [])
        self.assertEqual(found(r), [('DDN-SMAP-EMPTY', 'warning', 'p2')])

    def test_the_caption_and_the_arithmetic_of_a_drawing(self):
        self.assertEqual(proc_smap.caption(1, 1, 1), '1 perspective, 1 objective, 1 hypothesis')
        self.assertEqual(proc_smap.caption(4, 7, 0), '4 perspectives, 7 objectives, 0 hypotheses')
        self.assertEqual(proc_smap._edge_point((196.0, 116.0, 184.0, 56.0), (288.0, 244.0)), (288.0, 172.0))


class ScenarioBoardChecks(unittest.TestCase):
    @staticmethod
    def column(key, kind, members=()):
        return {'key': key, 'title': key, 'kind': kind, 'note': None, 'owner': None, 'members': list(members)}

    @staticmethod
    def entry(key, kind, label=None, value=None, unit=None, text=None):
        return {'key': key, 'title': key, 'kind': kind, 'label': label, 'value': value, 'unit': unit, 'text': text, 'note': None, 'owner': None}

    def board(self, columns, entries):
        return proc_scen.analyse(columns, entries)

    def test_differences_have_a_sign_at_most_four_decimals_and_a_unit_mark(self):
        self.assertEqual([proc_scen.difference(*p) for p in ((0.3, 0.1), (10.00004, 10), (2.5, 1.23456), (2.25, 5), (1000000.5, 1000000), (7, 7), (-9.5, -4))],
                         ['+0.2', '0', '+1.2654', '-2.75', '+0.5', '0', '-5.5'])
        r = self.board([self.column('b', 'baseline', ['m1', 'm2']), self.column('s', 'scenario', ['m3', 'm4'])],
                       [self.entry('m1', 'measure', 'Cost', 42000, 'euros'), self.entry('m2', 'measure', 'People', 4, 'staff'),
                        self.entry('m3', 'measure', 'Cost', 58, 'thousand euros'), self.entry('m4', 'measure', 'People', 5, 'staff')])
        measures = next(g for g in r['groups'] if g['id'] == 'measure')['rows']
        self.assertEqual([row['cells'][1]['difference'] for row in measures], ['-41942 ?', '+1'])
        self.assertIsNone(measures[0]['cells'][0]['difference'])
        self.assertIn(('DDN-SCEN-UNIT', 'warning', 'm3'), found(r))
        self.assertEqual((r['scenarios'], r['assumptions'], r['measures']), (1, 0, 2))

    def test_no_baseline_or_two_baselines_is_incomplete_and_a_value_that_is_not_a_number_is_an_error(self):
        r = self.board([self.column('s', 'scenario', ['m'])], [self.entry('m', 'measure', 'Cost', 'about 50000')])
        self.assertIn(('DDN-SCEN-BASELINE', 'warning', 'view'), found(r))
        self.assertIn(('DDN-SCEN-NUMBER', 'error', 'm'), found(r))
        measures = next(g for g in r['groups'] if g['id'] == 'measure')['rows']
        self.assertEqual(measures[0]['cells'][0]['difference'], '-')
        two = self.board([self.column('b1', 'baseline'), self.column('b2', 'baseline')], [])
        self.assertIn(('DDN-SCEN-BASELINE', 'warning', 'view'), found(two))
        self.assertNotIn('DDN-SCEN-BASELINE', [i['code'] for i in self.board([self.column('b', 'baseline')], [])['issues']])

    def test_entries_outside_and_columns_nested_and_wrong_kinds_are_errors(self):
        r = self.board([self.column('b', 'baseline', ['n', 'a']), self.column('n', 'scenario'), self.column('e', 'assumption'), self.column('u', 'future')],
                       [self.entry('a', 'assumption', 'Rent', 'x'), self.entry('x', 'assumption', 'Loose', 'y'), self.entry('w', 'baseline'), self.entry('q', 'idea')])
        codes = found(r)
        self.assertIn(('DDN-SCEN-PARENT', 'error', 'n'), codes)       # a column inside a column
        self.assertIn(('DDN-SCEN-PARENT', 'error', 'x'), codes)       # an entry in no column
        self.assertIn(('DDN-SCEN-PARENT', 'error', 'e'), codes)       # a column that says it is an entry
        self.assertIn(('DDN-SCEN-PARENT', 'error', 'w'), codes)       # an entry that says it is a column
        self.assertIn(('DDN-SCEN-KIND', 'error', 'u'), codes)
        self.assertIn(('DDN-SCEN-KIND', 'error', 'q'), codes)
        self.assertEqual(r['columns'][-1]['title'], 'No column')

    def test_missing_kind_is_a_warning_and_the_entry_goes_under_other_entries(self):
        r = self.board([self.column('b', None, ['a'])], [self.entry('a', None, 'Thing', 'v')])
        self.assertEqual([c for c in found(r) if c[0] == 'DDN-SCEN-KIND'], [('DDN-SCEN-KIND', 'warning', 'a'), ('DDN-SCEN-KIND', 'warning', 'b')])
        self.assertEqual([g['heading'] for g in r['groups']], ['Other entries'])
        self.assertEqual(r['columns'][0]['tag'], '')

    def test_the_same_label_twice_takes_a_second_row(self):
        r = self.board([self.column('b', 'baseline', ['a1']), self.column('s', 'scenario', ['a2', 'a3'])],
                       [self.entry('a1', 'assumption', 'Staff', '3'), self.entry('a2', 'assumption', 'Staff', '4'), self.entry('a3', 'assumption', 'Staff', '5')])
        self.assertIn(('DDN-SCEN-DUPLICATE', 'warning', 'a3'), found(r))
        rows = next(g for g in r['groups'] if g['id'] == 'assumption')['rows']
        self.assertEqual([len(row['cells'][0]['entries']) for row in rows], [1, 0])

    def test_a_scenario_without_narrative_or_change_is_a_warning(self):
        r = self.board([self.column('b', 'baseline', ['a1']), self.column('s', 'scenario', ['a2'])],
                       [self.entry('a1', 'assumption', 'Rent', '100'), self.entry('a2', 'assumption', 'Rent', '100')])
        self.assertIn(('DDN-SCEN-NARRATIVE', 'warning', 's'), found(r))
        self.assertIn(('DDN-SCEN-CHANGE', 'warning', 's'), found(r))
        changed = self.board([self.column('b', 'baseline', ['a1']), self.column('s', 'scenario', ['a2', 'n'])],
                             [self.entry('a1', 'assumption', 'Rent', '100'), self.entry('a2', 'assumption', 'Rent', '120'), self.entry('n', 'narrative', text='A story')])
        self.assertEqual(changed['issues'], [])

    def test_the_caption(self):
        self.assertEqual(proc_scen.caption(1, 1, 1), '1 scenario, 1 assumption, 1 measure')
        self.assertEqual(proc_scen.caption(0, 0, 3), '0 scenarios, 0 assumptions, 3 measures')


class BuiltThroughTheScene(unittest.TestCase):
    TEXT = ('version ddn-next-1\n\n'
            'element "p" as "container"\n    with\n        id "p"\n        title "Money"\n        metadata\n            x_smap\n                kind "perspective"\n'
            '        members\n            item\n                id "a"\n            item\n                id "b"\n\n'
            'element "a" as "object"\n    with\n        id "a"\n        title "A"\n        metadata\n            x_smap\n                kind "objective"\n\n'
            'element "b" as "object"\n    with\n        id "b"\n        title "B"\n        metadata\n            x_smap\n                kind "objective"\n\n'
            'relation "l" as "sysml.trace"\n    with\n        id "l"\n        endpoints\n            item\n                definition\n                    id "a"\n'
            '            item\n                definition\n                    id "b"\n        metadata\n            x_smap\n                hypothesis "A helps B"\n\n'
            'view "v" as "smap.map@1"\n    with\n        id "v"\n        title "T"\n')

    def test_a_strategy_map_is_drawn_with_the_fixed_note_and_the_caption(self):
        s = scene_module.build_scene(self.TEXT)
        words = [r['text'] for i in s['items'] for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]
        self.assertIn("Arrows show the author's hypotheses, not proven causes", words)
        self.assertIn('1 perspective, 2 objectives, 1 hypothesis', words)
        self.assertEqual([d for d in s['diagnostics'] if d.get('severity') == 'error'], [])

    def test_a_scenario_board_is_drawn_and_not_refused(self):
        text = self.TEXT.replace('smap.map@1', 'scen.board@1').replace('x_smap', 'x_scen').replace('"perspective"', '"baseline"').replace('"objective"', '"assumption"')
        s = scene_module.build_scene(text)
        words = [r['text'] for i in s['items'] for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]
        self.assertIn('0 scenarios, 2 assumptions, 0 measures', words)
        self.assertNotIn('DDN-PROFILE-NOT-DRAWN', [d['code'] for d in s['diagnostics']])


if __name__ == '__main__':
    unittest.main()
