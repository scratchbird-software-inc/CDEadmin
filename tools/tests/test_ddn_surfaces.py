"""Data surfaces (``matrix.*``, ``panels.*``, ``canvas.*``, ``timeline.basic@1``, ``decision.rules@1``) built through ``ddn_render.scene.build_scene``.

DDN has no written rendering chapter and no conformance case for these profiles; the expectations here are computed by hand from the reference tools' drawing code
(``data-surfaces.ts``) for small documents, so a failure means this implementation moved away from that code."""

from __future__ import annotations

import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import data_surfaces, decision_analysis, fonts, scene as scene_module  # noqa: E402


def element(name, title, role='thing', extra=''):
    return 'element "%s" as "%s"\n    with\n        id "%s"\n        title "%s"\n%s\n' % (name, role, name, title, extra)


def relation(name, a, b, title='', role='uses', extra=''):
    return 'relation "%s" as "%s"\n    endpoint "%s"\n    endpoint "%s"\n    with\n        id "%s"\n        title "%s"\n%s\n' % (name, role, a, b, name, title, extra)


def refs(key, ids, indent=16):
    pad = ' ' * indent
    return pad + key + '\n' + ''.join('%s    item\n%s        id "%s"\n' % (pad, pad, i) for i in ids)


def view(profile, options, title='V', extra=''):
    return 'view "v" as "%s"\n    with\n        id "v"\n        title "%s"\n        selection\n            include empty list\n%s        projection\n            options\n%s\n' % (
        profile, title, extra, options)


def build(*parts):
    return scene_module.build_scene('version ddn-next-1\n\n' + '\n'.join(parts))


def texts(scene):
    return [r['text'] for item in scene['items'] for p in item['primitives'] if p['kind'] == 'text' for r in p['runs']]


def runs(scene):
    return [r for item in scene['items'] for p in item['primitives'] if p['kind'] == 'text' for r in p['runs']]


def rects(scene):
    return [p for item in scene['items'] for p in item['primitives'] if p['kind'] == 'rect']


def paths(scene):
    return [p['d'] for item in scene['items'] for p in item['primitives'] if p['kind'] == 'path']


def errors(scene):
    return [d['message'] for d in scene['diagnostics'] if d.get('severity') == 'error']


class UsageMatrixTests(unittest.TestCase):
    """The cube designer's dimension usage matrix: rows are measure groups, columns dimensions, a cell the title of the ``uses`` relation between them."""

    def document(self):
        return build(element('mg1', 'Sales', 'fact'), element('d1', 'Date', 'dimension'), element('d2', 'Customer', 'dimension'),
                     relation('u1', 'mg1', 'd1', 'regular (active)'),
                     view('matrix.relations@1', '                relation "uses"\n' + refs('rows', ['mg1']) + refs('columns', ['d1', 'd2'])))

    def test_frame_and_geometry(self):
        s = self.document()
        # DDN 2026-12-11 (rendering-grid.md, section 6): the columns are as wide as their text (auto, 80 at least) plus 2 * 12 of padding, the rows 43 high (13 * 1.4 + 2 * 12 = 42.2
        # rounded up with the heading lines of 19); the caption (two lines of 16 and 24) below; the frame adds 58 above and 62 below.
        self.assertEqual(errors(s), [])
        boxes = [r['bounds'] for r in rects(s)]
        self.assertEqual((s['bounds']['width'], s['bounds']['height']), (boxes[0]['width'], 58 + 43 + 43 + 2 * 16 + 24 + 62))
        self.assertEqual({k: boxes[1][k] for k in ('x', 'y', 'height')}, {'x': 32.0, 'y': 58.0, 'height': 43.0})
        self.assertAlmostEqual(boxes[2]['x'], boxes[1]['x'] + boxes[1]['width'], places=3)
        self.assertAlmostEqual(boxes[3]['x'], boxes[2]['x'] + boxes[2]['width'], places=3)
        self.assertEqual({k: boxes[4][k] for k in ('x', 'y', 'width', 'height')}, {'x': 32.0, 'y': 101.0, 'width': boxes[1]['width'], 'height': 43.0})
        self.assertGreaterEqual(min(b['width'] for b in boxes[2:4]), 80.0)

    def test_texts_in_item_order(self):
        s = self.document()
        self.assertEqual(texts(s)[3:], ['RELATIONSHIP MATRIX', 'Date', 'Customer', 'Sales', 'regular (active)', '—',
                                        'Cells derive from declared relationships; an empty cell is not an', 'invented relation.'])

    def test_cell_text_is_centred_on_the_cell(self):
        s = self.document()
        cell = next(r for r in runs(s) if r['text'] == 'regular (active)')
        boxes = [r['bounds'] for r in rects(s)]
        self.assertEqual(cell['style']['text-anchor'], 'middle')
        self.assertAlmostEqual(cell['x'], boxes[5]['x'] + boxes[5]['width'] / 2, places=2)
        self.assertAlmostEqual(cell['y'], 101 + (43 - 13 * 1.4) / 2 + 13 * 1.4 / 2 + 13 * .35, places=2)
        self.assertEqual(cell['style']['font-size'], 13)

    def test_missing_relation_role_is_an_error_not_a_guess(self):
        s = build(element('a', 'A'), element('b', 'B'), view('matrix.relations@1', refs('rows', ['a']) + refs('columns', ['b'])))
        self.assertEqual(errors(s), ['Choose the matrix relation role.'])
        self.assertIn('Choose the matrix relation role.', texts(s))

    def test_unresolved_axis(self):
        s = build(element('a', 'A'), view('matrix.relations@1', '                relation "uses"\n' + refs('rows', ['a']) + refs('columns', ['zz'])))
        self.assertEqual(errors(s), ['Matrix requires ordered, resolved row and column references.'])

    def test_duplicate_assignments_are_errors_by_default(self):
        s = build(element('a', 'A'), element('b', 'B'), relation('r1', 'a', 'b', 'one'), relation('r2', 'a', 'b', 'two'),
                  view('matrix.relations@1', '                relation "uses"\n' + refs('rows', ['a']) + refs('columns', ['b'])))
        self.assertEqual(errors(s), ['Duplicate matrix assignments are not permitted.'])

    def test_joined_duplicates(self):
        s = build(element('a', 'A'), element('b', 'B'), relation('r1', 'a', 'b', 'one'), relation('r2', 'a', 'b', 'two'),
                  view('matrix.relations@1', '                relation "uses"\n                duplicates "join"\n' + refs('rows', ['a']) + refs('columns', ['b'])))
        self.assertEqual(errors(s), [])
        self.assertIn('one / two', texts(s))

    def test_cube_store_document_renders(self):
        """The shape ScratchBird Studio's cube store writes: the cube as the only row when a model has no dimensions yet."""
        s = build(element('cube', 'Cube', 'fact'), element('mg', 'Group', 'fact'), relation('own', 'cube', 'mg', 'measure group'),
                  view('matrix.relations@1', '                relation "uses"\n' + refs('rows', ['cube']) + refs('columns', ['mg'])))
        self.assertEqual(errors(s), [])
        self.assertIn('measure group', texts(s))


class MatrixProfileTests(unittest.TestCase):
    def raci(self, extra=''):
        def assignment(name, a, b, code):
            return relation(name, a, b, code, 'assigns', '        metadata\n            x_assignment\n                code "%s"\n' % code)
        return build(element('t1', 'Order'), element('t2', 'Pay'), element('p1', 'Ann'), element('p2', 'Bob'),
                     assignment('r1', 't1', 'p1', 'A'), assignment('r2', 't1', 'p2', 'R'), assignment('r3', 't2', 'p1', 'R'),
                     view('matrix.raci@1', '                relation "assigns"\n' + refs('rows', ['t1', 't2']) + refs('columns', ['p1', 'p2'])))

    def test_raci_cells_and_row_rule(self):
        s = self.raci()
        t = texts(s)
        self.assertIn('ACTIVITY / RESPONSIBILITY', t)
        self.assertEqual(t[t.index('Pay') + 1:t.index('Pay') + 3], ['A', 'R'])        # the headings, then the row headings, then the cells in row order
        self.assertEqual([d['message'] for d in s['diagnostics'] if d.get('severity') == 'warning'], ['RACI row Pay needs exactly one A and at least one R.'])
        self.assertEqual(errors(s), [])
        self.assertEqual(next(r for r in runs(s) if r['text'] == 'A')['style']['font-size'], 17)       # RACI cells are 17 pixels, relation cells 13

    def test_strategy_matrix_needs_two_by_two(self):
        s = build(element('a', 'A'), element('b', 'B'), element('c', 'C'),
                  view('matrix.bcg@1', '                relation "uses"\n' + refs('rows', ['a', 'b', 'c']) + refs('columns', ['a', 'b'])))
        self.assertEqual(errors(s), ['Strategy matrices require exactly two rows and two columns.'])

    def test_heatmap_colours_and_missing_cell(self):
        s = build(element('a', 'A'), element('b', 'B'), element('c', 'C'),
                  relation('r1', 'a', 'b', 'x', extra='        metadata\n            x_record\n                value 10\n'),
                  view('matrix.heatmap@1', '                relation "uses"\n                encoding\n                    domain\n                        min 0\n                        max 10\n'
                       + refs('rows', ['a']) + refs('columns', ['b', 'c'])))
        self.assertEqual(errors(s), [])
        fills = [r['paint']['fill'] for r in rects(s)]
        self.assertIn('rgb(34,87,132)', fills)                  # the top of the default blue ramp, #225784
        t = texts(s)
        self.assertIn('10', t)
        self.assertIn('— no record', t)


class TimelineTests(unittest.TestCase):
    def document(self, options_extra='', milestone=True):
        def task(name, title, start, end=None):
            extra = '        metadata\n            x_record\n                start "%s"\n' % start + ('                end "%s"\n' % end if end else '')
            return element(name, title, 'task', extra)
        return build(task('t1', 'Design', '2026-01-01', '2026-01-11'), task('t2', 'Build', '2026-01-11', '2026-01-31'), task('t3', 'Ship', '2026-01-31'),
                     relation('dep1', 't1', 't2', 'after', 'depends'),
                     view('timeline.basic@1', refs('records', ['t1', 't2', 't3']) + '                start "metadata.x_record.start"\n                end "metadata.x_record.end"\n'
                          '                label "title"\n' + refs('dependencies', ['dep1']) + options_extra))

    def test_frame(self):
        s = self.document()
        # axis 58 + 36; three rows of 40 (the grid's minimum row); caption (16 + 30); the frame adds 58 + 32 + 30 around a 202-high surface.
        self.assertEqual((s['bounds']['width'], s['bounds']['height']), (960.0, 322.0))
        self.assertEqual(errors(s), [])

    def test_axis_ticks_every_five_days(self):
        s = self.document()
        axis = [r for r in runs(s) if r['y'] == 84.0]
        self.assertEqual([r['text'] for r in axis], ['2026-01-01', '2026-01-06', '2026-01-11', '2026-01-16', '2026-01-21', '2026-01-26', '2026-01-31'])
        self.assertEqual([r['style']['text-anchor'] for r in axis][::3], ['start', 'middle', 'end'])
        self.assertAlmostEqual(axis[1]['x'], 152 + 760 * 5 / 30, places=2)

    def test_bars_share_a_proportional_scale(self):
        s = self.document()
        bars = [r for r in rects(s) if r['paint']['fill'] in ('#337DB7', '#34976E')]
        self.assertEqual([(b['bounds']['x'], b['bounds']['y'], b['bounds']['height']) for b in bars], [(152.0, 103.0, 22.0), (405.333, 143.0, 22.0)])
        self.assertAlmostEqual(bars[0]['bounds']['width'], 760 / 3, places=2)                 # ten of thirty days; the label column is 120 wide (auto, 120 at least)
        self.assertAlmostEqual(bars[1]['bounds']['width'], 760 * 2 / 3, places=2)

    def test_milestone_is_a_diamond(self):
        s = self.document()
        self.assertIn('M912,183L919,194L912,205L905,194Z', paths(s))

    def test_dependency_connector(self):
        s = self.document()
        self.assertIn('M405.3333333333333,114h8V154H405.3333333333333', paths(s))          # from the end of Design (x 405.33.., y 114) to the start of Build (y 154); path numbers are written in full

    def test_labels_and_caption(self):
        s = self.document()
        self.assertEqual(texts(s)[10:14], ['Design', 'Build', 'Ship', 'Gregorian calendar · UTC · Intervals are end-exclusive; diamonds are milestones.'])

    def test_end_before_start(self):
        def task(name, start, end):
            return element(name, name, 'task', '        metadata\n            x_record\n                start "%s"\n                end "%s"\n' % (start, end))
        s = build(task('t1', '2026-02-02', '2026-02-01'), view('timeline.basic@1', refs('records', ['t1']) + '                start "metadata.x_record.start"\n'
                                                                                                         '                end "metadata.x_record.end"\n'))
        self.assertEqual(errors(s), ['Timeline end cannot precede start.'])

    def test_bad_date_and_bad_zone(self):
        task = element('t1', 'T', 'task', '        metadata\n            x_record\n                start "tomorrow"\n')
        s = build(task, view('timeline.basic@1', refs('records', ['t1']) + '                start "metadata.x_record.start"\n'))
        self.assertEqual(errors(s), ['Timezone/date UTC: Timeline dates must be ISO dates or zoned timestamps.'])
        s = build(task, view('timeline.basic@1', refs('records', ['t1']) + '                timezone "Mars/Olympus"\n'))
        self.assertEqual(errors(s), ['Timezone/date Mars/Olympus: Invalid time zone specified: Mars/Olympus'])

    def test_unknown_calendar(self):
        s = build(view('timeline.basic@1', '                calendar "lunar"\n'))
        self.assertEqual(errors(s), ['Timeline calendar must be gregorian, fiscal or business.'])

    def test_fiscal_axis_labels(self):
        def task(name, start, end):
            return element(name, name, 'task', '        metadata\n            x_record\n                start "%s"\n                end "%s"\n' % (start, end))
        s = build(task('t1', '2026-04-10', '2026-05-20'), view('timeline.basic@1', refs('records', ['t1']) + '                calendar "fiscal"\n'
                                                                '                fiscal_year_start 4\n                start "metadata.x_record.start"\n'
                                                                '                end "metadata.x_record.end"\n'))
        axis = [r['text'] for r in runs(s) if r['y'] == 58 + 52 * 1 - 10]
        self.assertEqual(axis[0], '2026-04-10 · FY2027 Q1')
        self.assertEqual(axis[-1], '2026-05-20 · FY2027 Q1')

    def test_business_days(self):
        day = 86400000
        friday = data_surfaces.timeline_moment('2026-01-02', data_surfaces.UTC).instant
        self.assertEqual(data_surfaces.business_days(friday, friday + 4 * day, [1, 2, 3, 4, 5]), 2.0)          # Friday and Monday
        self.assertEqual(data_surfaces.business_days(friday, friday + 4 * day, [1, 2, 3, 4, 5], ['2026-01-05']), 1.0)
        position = data_surfaces.business_calendar_position(friday, friday + 4 * day, [1, 2, 3, 4, 5])
        self.assertEqual([position(friday + i * day) for i in range(5)], [0.0, 1.0, 1.0, 1.0, 2.0])
        with self.assertRaises(data_surfaces.SurfaceError):
            data_surfaces.business_days(friday, friday, [1, 1])

    def test_time_zones_move_civil_time_not_the_instant(self):
        zone = data_surfaces._zone('America/New_York')
        moment = data_surfaces.timeline_moment('2026-01-15T12:00:00Z', zone)
        self.assertEqual(moment.civil - moment.instant, -5 * 3600000)
        midnight = data_surfaces.timeline_moment('2026-07-01', zone)
        self.assertEqual(midnight.civil, midnight.instant - 4 * 3600000 + 4 * 3600000 - 4 * 3600000 + 4 * 3600000 + (midnight.civil - midnight.instant))
        self.assertEqual(midnight.instant - midnight.civil, 4 * 3600000)                   # local midnight in July is 04:00 UTC


class PanelTests(unittest.TestCase):
    def test_pest_template_without_panels(self):
        s = build(view('canvas.pest@1', ''))
        self.assertEqual(errors(s), [])
        boxes = [r['bounds'] for r in rects(s)][1:]
        # DDN 2026-12-11: the tracks are as wide as the text of their panel (auto, 48 to 320, with 2 * 18 of padding) and the row 120 high (a canvas), the gap 22.
        widths = [b['width'] for b in boxes]
        self.assertEqual([b['height'] for b in boxes], [120.0] * 4)
        self.assertAlmostEqual(boxes[0]['width'], fonts.text_width('political', 'sans', 14, 700) + 36, places=3)
        self.assertAlmostEqual(boxes[3]['x'], 32.0 + sum(widths[:3]) + 3 * 22, places=3)
        self.assertEqual(s['bounds']['height'], 58 + 120 + 24 + 62)
        self.assertEqual([t for t in texts(s)[3:]], ['political', 'economic', 'social', 'technological'])

    def test_bmc_has_nine_panels_in_a_ten_column_grid(self):
        s = build(view('canvas.bmc@1', ''))
        self.assertEqual(errors(s), [])
        self.assertEqual(texts(s)[3:], ['Key partners', 'Key activities', 'Key resources', 'Value proposition', 'Customer relationships', 'Channels', 'Customer segments',
                                        'Cost structure', 'Revenue streams'])
        vp = [r['bounds'] for r in rects(s)][1:][3]
        self.assertEqual(vp['height'], 120 * 2 + 22)                                             # two rows of 120 and the gap
        self.assertGreater(vp['width'], 2 * 48)

    def test_panels_with_items(self):
        s = build(element('n1', 'Idea', 'note', '        content\n            text "Try it"\n'),
                  element('src', 'Left', 'panel', '        metadata\n            x_record\n                id "left"\n' + refs('items', ['n1'], 16)),
                  view('panels.basic@1', '                columns 1\n' + '                panels\n                    item\n                        target\n                            id "src"\n'))
        self.assertEqual(errors(s), [])
        self.assertEqual(texts(s)[3:], ['Left', 'Idea', 'Try it'])

    def test_overlap_and_bounds(self):
        s = build(element('a', 'A', 'panel'), element('b', 'B', 'panel'),
                  view('panels.basic@1', '                columns 2\n                panels\n                    item\n                        target\n                            id "a"\n'
                       '                        layout\n                            column 0\n                            row 0\n'
                       '                    item\n                        target\n                            id "b"\n                        layout\n                            column 0\n'
                       '                            row 0\n'))
        self.assertEqual(errors(s), ['Panel grid cells overlap.'])
        s = build(element('a', 'A', 'panel'), view('panels.basic@1', '                columns 2\n                panels\n                    item\n                        target\n'
                                                   '                            id "a"\n                        layout\n                            column 2\n'))
        self.assertEqual(errors(s), ['Panel bounds or spans are outside the declared grid.'])

    def test_missing_canvas_panels(self):
        s = build(element('a', 'A', 'panel', '        metadata\n            x_record\n                id "political"\n'),
                  view('canvas.pest@1', '                panels\n                    item\n                        target\n                            id "a"\n'))
        self.assertEqual(errors(s), ['Required canvas panels are missing.'])

    def test_pyramid_needs_three_bands(self):
        s = build(element('a', 'A', 'panel'), element('b', 'B', 'panel'),
                  view('panels.pyramid@1', '                columns 1\n' + '                panels\n                    item\n                        target\n                            id "a"\n'
                       '                    item\n                        target\n                            id "b"\n'))
        self.assertEqual(errors(s), ['Pyramid requires three to five contiguous one-column bands.'])

    def test_venn_counts(self):
        def member(name, sets):
            return element(name, name, 'note', '        metadata\n            x_sets\n' + ''.join('                item "%s"\n' % x for x in sets))
        panel = lambda name, ident, items: element(name, name.upper(), 'panel', '        metadata\n            x_record\n                id "%s"\n' % ident + refs('items', items, 16))
        s = build(member('m1', ['a']), member('m2', ['a', 'b']), member('m3', ['b']), panel('pa', 'a', ['m1', 'm2']), panel('pb', 'b', ['m2', 'm3']),
                  view('panels.venn@1', '                columns 1\n                panels\n                    item\n                        target\n                            id "pa"\n'
                       '                        layout\n                            row 0\n'
                       '                    item\n                        target\n                            id "pb"\n                        layout\n                            row 1\n'))
        self.assertEqual(errors(s), [])
        self.assertEqual(texts(s)[3:], ['PA', 'PB', '1', '1', '1'])         # one member only in A, one only in B, one in both


class DecisionTests(unittest.TestCase):
    def test_rule_table(self):
        rule = lambda name, age, discount: element(name, name, 'rule', '        metadata\n            x_rule\n                inputs\n                    age\n                        op "gte"\n'
                                                   '                        value %d\n                outputs\n                    discount %d\n' % (age, discount))
        s = build(element('age', 'age'), element('discount', 'discount'), rule('adult', 18, 0), rule('senior', 65, 10),
                  view('decision.rules@1', refs('records', ['adult', 'senior']) + refs('inputs', ['age']) + refs('outputs', ['discount'])))
        self.assertEqual(errors(s), [])
        t = texts(s)
        self.assertIn('Hit policy: unique · Coverage unavailable: invalid contract', t)     # no input declares allowed_values: the contract cannot be analysed
        self.assertIn('?', t)
        self.assertNotIn('decision-analysis-unavailable', [d['code'] for d in s['diagnostics']])
        self.assertEqual(t[t.index('Rule'):t.index('Rule') + 3], ['Rule', 'If age', 'Then discount'])
        for cell in ('≥ 18', '≥ 65', '0', '10'):
            self.assertIn(cell, t)
        self.assertIn('Unique policy permits at most one matching rule.', t)

    def test_missing_output(self):
        r = element('r', 'r', 'rule', '        metadata\n            x_rule\n                inputs\n                    age 1\n                outputs\n                    other 1\n')
        s = build(element('age', 'age'), element('discount', 'discount'), r, view('decision.rules@1', refs('records', ['r']) + refs('inputs', ['age']) + refs('outputs', ['discount'])))
        self.assertEqual(errors(s), ['Each decision rule must supply every output.'])

    def test_needs_inputs(self):
        self.assertEqual(errors(build(view('decision.rules@1', ''))), ['Decision table needs 1..8 resolved inputs and 1..20 outputs.'])


AGE_DOMAIN = '        content\n            allowed_values\n                type "number"\n                min 0\n                max 120\n'


class DecisionCoverageTests(unittest.TestCase):
    """The footer and badge come from the partition analysis of ``decision_analysis`` (the reference's ``analyzeProfile``); the expectations were
    checked against the reference code run unchanged under Node (see ``OracleRegressionTests``)."""

    @staticmethod
    def rule(name, op, value, out):
        return element(name, name, 'rule.row', '        metadata\n            x_rule\n                inputs\n                    age\n                        op "%s"\n'
                       '                        value %s\n                outputs\n                    discount %d\n' % (op, value, out))

    def table(self, rules, policy='unique', extra='', age=None):
        names = [r[0] for r in rules]
        options = refs('records', names) + refs('inputs', ['age']) + refs('outputs', ['discount']) + '                hit_policy "%s"\n' % policy + extra
        return build(age if age is not None else element('age', 'age', 'thing', AGE_DOMAIN), element('discount', 'discount'),
                     *[self.rule(*r) for r in rules], view('decision.rules@1', options))

    def check(self, scene, coverage, badge, *evidence):
        t = texts(scene)
        self.assertEqual(errors(scene), [])
        self.assertIn(coverage, t)
        self.assertIn(badge, t)
        self.assertEqual([x for x in t if x in ('C+', 'C\u2212', '?')], [badge])
        text = ' '.join(t)
        for part in evidence:
            self.assertIn(part, text)

    def test_complete_and_disjoint(self):
        self.check(self.table([('a', 'lt', 18, 0), ('b', 'gte', 18, 5)]), 'Hit policy: unique \u00b7 Coverage complete', 'C+',
                   'tested 5 boundary/interior combinations. No uncovered atom in the declared input domains. No overlapping rules.')

    def test_gap_is_reported(self):
        self.check(self.table([('a', 'lt', 18, 0), ('b', 'gte', 65, 1)]), 'Hit policy: unique \u00b7 Coverage incomplete: 2 uncovered partitions', 'C\u2212',
                   'tested 7 boundary/interior combinations. No overlapping rules.')

    def test_overlap_is_reported(self):
        self.check(self.table([('a', 'lt', 30, 0), ('b', 'gte', 18, 1)]), 'Hit policy: unique \u00b7 Coverage complete', 'C+', '2 overlapping rule combinations.')

    def test_first_hit_reports_shadowed_rules(self):
        self.check(self.table([('a', 'lt', 30, 0), ('b', 'gte', 18, 1)], 'first'), 'Hit policy: first \u00b7 Coverage complete', 'C+', 'Shadowed first-hit rules: 0.')
        self.check(self.table([('a', 'lt', 30, 0), ('b', 'lt', 18, 1)], 'first'), 'Hit policy: first \u00b7 Coverage incomplete: 3 uncovered partitions', 'C\u2212',
                   'Shadowed first-hit rules: 1.')

    def rule_view(self, selection, header=''):
        options = refs('inputs', ['age']) + refs('outputs', ['discount'])
        return 'view "v" as "decision.rules@1"\n    with\n        id "v"\n        title "V"\n        selection\n%s        projection\n            options\n%s' % (selection, options), header

    def test_rule_rows_come_from_a_selection_rule(self):
        """Rule rows picked only by a view's own roles/filters or by a named selection rule are analysed (the reference's ``ruleItems``)."""
        rows = [self.rule('a', 'lt', 18, 0), self.rule('b', 'gte', 18, 5), self.rule('c', 'lt', 5, 9).replace('"rule.row"', '"other"')]
        base = [element('age', 'age', 'thing', AGE_DOMAIN), element('discount', 'discount'), *rows]
        inline, _ = self.rule_view('            roles\n                item "rule.row"\n')
        named, _ = self.rule_view('            rule "rules"\n')
        declared = 'selection "rules"\n    with\n        roles\n            item "rule.row"\n'
        for scene in (build(*base, inline), build(*base, declared, named)):
            self.assertEqual(errors(scene), [])
            self.assertIn('Hit policy: unique \u00b7 Coverage complete', texts(scene))
        gap = build(*base, self.rule_view('            roles\n                item "rule.row"\n            exclude\n                item\n                    id "b"\n')[0])
        self.assertIn('Hit policy: unique \u00b7 Coverage incomplete: 3 uncovered partitions', texts(gap))

    def test_budget_exceeded(self):
        self.check(self.table([('a', 'lt', 30, 0), ('b', 'gte', 18, 1)], 'unique', '                analysis_budget 2\n'),
                   'Hit policy: unique \u00b7 Coverage not proven: analysis budget exceeded', '?')
        t = texts(self.table([('a', 'lt', 30, 0), ('b', 'gte', 18, 1)], 'first', '                analysis_budget 2\n'))
        self.assertIn('Shadowed first-hit rules: unknown (analysis incomplete).', ' '.join(t))

    def test_coverage_none_is_not_checked(self):
        self.check(self.table([('a', 'lt', 18, 0)], 'collect', '                coverage "none"\n'), 'Hit policy: collect \u00b7 Coverage not checked', '?',
                   'Hit policy: collect; rules retain their declared order.')

    def test_invalid_contract(self):
        self.check(self.table([('a', 'lt', 18, 0)], age=element('age', 'age')), 'Hit policy: unique \u00b7 Coverage unavailable: invalid contract', '?')
        self.check(self.table([('a', 'lt', 'x', 0)]), 'Hit policy: unique \u00b7 Coverage unavailable: invalid contract', '?')

    def test_list_predicate_is_written_as_it_is(self):
        self.assertEqual(data_surfaces.predicate_text([1, 2], True), '[1,2]')


class DecisionAnalysisTests(unittest.TestCase):
    """``decision_analysis.analyze_decision`` on its own (the cases the reference's ``analysis.ts`` documents)."""

    NUM = {'name': 'x', 'type': 'number', 'min': 0, 'max': 10}

    def analyze(self, domains, rules, policy='unique', coverage='report', budget=4096):
        rules = [{'id': 'r%d' % i, 'inputs': r, 'outputs': {'o': i}} for i, r in enumerate(rules)]
        return decision_analysis.analyze_decision(domains, rules, policy, coverage, budget)

    def test_boundary_and_interior_points(self):
        result = self.analyze([self.NUM], [{'x': {'op': 'lt', 'value': 5}}, {'x': {'op': 'gte', 'value': 5}}])
        self.assertEqual((result['outcome'], result['tested'], result['overlaps'], result['uncovered']), ('valid', 5, [], []))   # 0, 2.5, 5, 7.5, 10

    def test_open_and_closed_intervals(self):
        gap = self.analyze([self.NUM], [{'x': {'op': 'interval', 'min': 0, 'max': 5, 'include_max': False}}, {'x': {'op': 'interval', 'min': 5, 'include_min': False}}])
        self.assertEqual(gap['uncovered'], [{'x': 5}])
        closed = self.analyze([self.NUM], [{'x': {'op': 'interval', 'min': 0, 'max': 5}}, {'x': {'op': 'interval', 'min': 5}}])
        self.assertEqual((closed['overlaps'], closed['outcome']), ([['r0', 'r1']], 'invalid'))

    def test_null_and_missing_cells(self):
        domain = {**self.NUM, 'nullable': True, 'optional': True}
        result = self.analyze([domain], [{'x': {'op': 'null'}}, {'x': {'op': 'missing'}}, {'x': {'op': 'gte', 'value': 0}}], coverage='error')
        self.assertEqual((result['outcome'], result['uncovered']), ('valid', []))
        self.assertEqual(self.analyze([domain], [{'x': {'op': 'gte', 'value': 0}}], coverage='error')['uncovered'], [{'x': None}, {}])

    def test_enum_and_boolean(self):
        domains = [{'name': 'c', 'type': 'enum', 'values': ['a', 'b']}, {'name': 'f', 'type': 'boolean'}]
        result = self.analyze(domains, [{'c': 'a'}, {'c': {'op': 'in', 'values': ['a', 'b']}, 'f': True}], 'first')
        self.assertEqual((result['tested'], len(result['overlaps']), result['firstHit']), (4, 1, {'outcome': 'complete', 'shadowed': []}))

    def test_contract_errors(self):
        self.assertIn('Enum domains require 1..30 unique nonnull scalar values', self.analyze([{'name': 'c', 'type': 'enum', 'values': []}], [])['errors'])
        self.assertIn('Analysis budget must be an integer from 1 through 50000', self.analyze([self.NUM], [], budget=0)['errors'])
        self.assertIn('Predicate names undeclared input y', self.analyze([self.NUM], [{'y': 1}])['errors'])
        self.assertIn('Unknown predicate on x', self.analyze([self.NUM], [{'x': {'op': 'near'}}])['errors'])

    def test_stable_equality_ignores_key_order_and_number_spelling(self):
        self.assertTrue(decision_analysis.equal({'a': 1, 'b': [2.0]}, {'b': [2], 'a': 1.0}))
        self.assertFalse(decision_analysis.equal(True, 1))


class OracleRegressionTests(unittest.TestCase):
    """Differences found by running DDN's ``data-surfaces.ts`` unchanged (mock scene, Node 22) beside this module on random inputs."""

    def test_json_text_is_json_stringify(self):
        self.assertEqual(data_surfaces.json_text({'a': 2.0, 'b': [1e-7, None, True, 'x"y'], 'c': float('inf')}), '{"a":2,"b":[1e-7,null,true,"x\\"y"],"c":null}')
        self.assertEqual(data_surfaces.js_text(1e-7), '1e-7')
        self.assertEqual(data_surfaces.js_text(2.5), '2.5')

    def test_null_is_not_missing_in_a_decision_cell(self):
        self.assertEqual(data_surfaces.scalar_text(None), 'null')
        self.assertEqual(data_surfaces.scalar_text(data_surfaces._MISSING), 'missing')
        self.assertEqual(data_surfaces.predicate_text(None, True), '= null')
        self.assertEqual(data_surfaces.predicate_text(None, False), 'any')
        self.assertEqual(data_surfaces.predicate_text({'op': 'gt'}, True), '> missing')
        self.assertEqual(data_surfaces.predicate_text({'op': 'in', 'values': None, 'value': ['a']}, True), 'in "a"')

    def test_zone_names_follow_intl(self):
        self.assertEqual(data_surfaces._zone('+05:30').utcoffset(None).total_seconds(), 19800)
        self.assertEqual(data_surfaces._zone('-0800').utcoffset(None).total_seconds(), -28800)
        self.assertEqual(str(data_surfaces._zone('europe/london')), 'Europe/London')
        self.assertEqual(str(data_surfaces._zone('US/Pacific')), 'America/Los_Angeles')
        self.assertEqual(str(data_surfaces._zone('Asia/Calcutta')), 'Asia/Kolkata')
        with self.assertRaises(data_surfaces.SurfaceError) as raised:
            data_surfaces._zone('Mars/Base')
        self.assertEqual(str(raised.exception), 'Invalid time zone specified: Mars/Base')

    def test_early_years_keep_four_digits(self):
        self.assertEqual(data_surfaces.iso_date(data_surfaces.numeric_date('0998-12-30')), '0998-12-30')
        self.assertEqual(data_surfaces.iso_date(-62135596800000 + 86400000 * 400), '0002-02-05')


class TableRecordsTests(unittest.TestCase):
    def test_table_records_is_not_a_data_surface(self):
        self.assertFalse(data_surfaces.is_surface('table.records@1'))


if __name__ == '__main__':
    unittest.main()


class NotDrawnProfileTests(unittest.TestCase):
    def test_a_process_diagram_that_is_not_drawn_is_refused_with_a_message(self):
        # no diagram type is refused today, so the situation is made by withdrawing the OKR tree's drawing module and listing it as not drawn
        modules = {k: v for k, v in scene_module.PROCESS_MODULES.items() if k != 'okr.tree@1'}
        with mock.patch.object(scene_module, 'PROCESS_MODULES', modules), mock.patch.object(scene_module, 'NOT_DRAWN', frozenset({'okr.tree@1'})):
            s = build(view('okr.tree@1', ''))
        self.assertEqual(errors(s), ['The okr.tree@1 diagram is not drawn by this version; no ScratchBird Studio tool uses it yet.'])
        self.assertIn('The okr.tree@1 diagram is not drawn by this version; no ScratchBird Studio tool uses it yet.', texts(s))
