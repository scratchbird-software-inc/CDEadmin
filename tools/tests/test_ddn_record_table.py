"""``table.records@1`` and composed panels with a child view, built through ``ddn_render.scene.build_scene``.

DDN has no written rendering chapter for these; the expectations are computed by hand from the reference tools' code (``records.ts``, ``table.ts``,
``project-core.ts``) for small documents, so a failure means this implementation moved away from that code."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import fonts, parse, record_table, scene as scene_module  # noqa: E402

DATA = '''data "d1"
    with
        id "d1"
        columns
            item
                id "name"
            item
                id "qty"
                alignment "rt"
        rows
            item
                item "Alpha"
                item 3
            item
                item "Beta"
                item 12
'''


def table_view(options='', view_id='v', title='Stock'):
    return ('view "%s" as "table.records@1"\n    with\n        id "%s"\n        title "%s"\n        projection\n            options\n'
            '                records\n                    item\n                        id "d1"\n%s') % (view_id, view_id, title, options)


def build(*parts, view=None):
    return scene_module.build_scene('version ddn-next-1\n\n' + '\n'.join(parts), view)


def prims(scene, target, kind):
    return [p for item in scene['items'] if item['target'] == target and item['layer'] == 'content' for p in item['primitives'] if p['kind'] == kind]


def runs(scene, target):
    return [(r['text'], r['x'], r['y'], r['style'].get('text-anchor')) for p in prims(scene, target, 'text') for r in p['runs']]


class RecordTableTests(unittest.TestCase):
    def setUp(self):
        self.scene = build(DATA, table_view('                order\n                    item\n                        key "qty"\n                        direction "desc"\n'))

    def test_frame_follows_the_table(self):
        # DDN 2026-12-11 (rendering-grid.md, section 10): the table is as wide as its text (auto columns, 48 to 320), not the width available; the frame is 58 above, 62 below
        rects = prims(self.scene, 'v', 'rect')
        width = sum(r['bounds']['width'] for r in rects[:2])
        note = 4 * 15.4                                                                    # the caption wraps in a table this narrow: four lines of 11 * 1.4 and an ellipsis
        height = 3 * 28.8 + note + 26
        self.assertAlmostEqual(self.scene['items'][1]['bounds']['height'], height, 6)
        self.assertEqual(self.scene['items'][1]['bounds']['x'], 32.0)
        self.assertEqual(self.scene['items'][1]['bounds']['y'], 58.0)
        self.assertAlmostEqual(self.scene['items'][1]['bounds']['width'], max(width, 120.0), 6)
        self.assertEqual(self.scene['bounds']['width'], 960.0)                              # max(960, width + 64)
        self.assertAlmostEqual(self.scene['bounds']['height'], height + 120, 6)

    def test_columns_rows_and_order(self):
        text = runs(self.scene, 'v')
        self.assertEqual([t[0] for t in text[:6]], ['name', 'qty', 'Beta', '12', 'Alpha', '3'])
        rects = prims(self.scene, 'v', 'rect')
        right_edge = rects[1]['bounds']['x'] + rects[1]['bounds']['width']
        self.assertAlmostEqual(text[3][1], right_edge - 8, 6)                               # the right-aligned column's body text ends 8 before its right edge
        self.assertEqual(text[3][3], 'end')
        self.assertIsNone(text[1][3])                                                      # a heading is aligned by the header's setting (left), not by the column's code
        self.assertEqual(text[0][1:], (40.0, 78.0, None))                               # header baseline: 58 + 4 + 16
        self.assertAlmostEqual(text[2][2], 58 + 28.8 + 4 + 16, 6)                           # the second row, sorted by qty descending: Beta (12) before Alpha (3)

    def test_fills_alternate(self):
        fills = [(p['bounds']['y'], p['paint']['fill']) for p in prims(self.scene, 'v', 'rect')][::2]
        self.assertEqual([f for _, f in fills], ['#eef2f6', '#ffffff', '#f5f7fb'])

    def test_note_stands_below_the_table(self):
        note = runs(self.scene, 'v')[6:]
        self.assertEqual(' '.join(t[0] for t in note[:4]), 'Source-bound table · no expression or decision-rule')       # four lines, the last cut with an ellipsis
        self.assertEqual(note[4][0], '…')
        self.assertAlmostEqual(note[0][2], 58 + 3 * 28.8 + 22, 6)
        self.assertEqual(note[0][1], 40.0)

    def test_width_is_the_width_available_to_a_fill_table(self):
        # the option width is no longer a minimum (DDN 2026-12-11): auto columns are as wide as their text; only a column with a percentage fills the width available
        plain = build(DATA, table_view('                width 1000\n'))
        self.assertLess(plain['items'][1]['bounds']['width'], 400)
        percent = DATA.replace('id "name"', 'id "name"\n                percentage 30').replace('id "qty"', 'id "qty"\n                percentage 70')
        filled = build(percent, table_view('                width 1000\n'))
        self.assertAlmostEqual(filled['items'][1]['bounds']['width'], 1000.0, 6)
        self.assertEqual(filled['bounds']['width'], 1064.0)

    def test_filter_columns_and_paths(self):
        records = '''element "e1" as "record"
    with
        id "e1"
        title "One"
        metadata
            x_record
                record
                    rule "r1"
                    on true
element "e2" as "record"
    with
        id "e2"
        title "Two"
        metadata
            x_record
                record
                    rule "r2"
                    on false
'''
        options = ('                records\n                    item\n                        id "e1"\n                    item\n                        id "e2"\n'
                   '                columns\n                    item\n                        id "x_record.rule"\n                        path "metadata.x_record.record.rule"\n                        label "Rule"\n'
                   '                filter\n                    item\n                        key "metadata.x_record.record.on"\n                        value false\n')
        view = 'view "v" as "table.records@1"\n    with\n        id "v"\n        title "G"\n        projection\n            options\n' + options
        scene = build(records, view)
        self.assertEqual([t[0] for t in runs(scene, 'v')[:2]], ['Rule', 'r2'])
        self.assertEqual(scene['diagnostics'], [{'code': 'view-frame-inferred'}])

    def test_missing_cell_is_reported_and_skip_drops_the_row(self):
        records = 'element "e1" as "record"\n    with\n        id "e1"\n        title "One"\n'
        base = ('                records\n                    item\n                        id "e1"\n'
                '                columns\n                    item\n                        id "nope"\n')
        reported = build(records, 'view "v" as "table.records@1"\n    with\n        id "v"\n        projection\n            options\n' + base)
        self.assertEqual([d['message'] for d in reported['diagnostics'] if d.get('code') == 'table-projection'], ['A record is missing a declared table column.'])
        self.assertEqual(runs(reported, 'v')[0][0], 'nope')                                 # an empty cell draws no text (alignedLine)
        self.assertEqual(runs(reported, 'v')[1][0], 'Source-bound')
        skipped = build(records, 'view "v" as "table.records@1"\n    with\n        id "v"\n        projection\n            options\n' + base + '                missing "skip"\n')
        self.assertEqual([d for d in skipped['diagnostics'] if d.get('code') == 'table-projection'], [])
        self.assertAlmostEqual(skipped['items'][1]['bounds']['height'], 28.8 + 4 * 15.4 + 26, 6)   # the header row only, and the caption on four lines

    def test_unknown_reference_is_reported(self):
        scene = build(table_view().replace('"d1"', '"nope"'))
        codes = [d['message'] for d in scene['diagnostics'] if d.get('code') == 'table-projection']
        self.assertEqual(codes, ['A table record reference is unavailable.', 'Choose table columns to display records.'])

    def test_cell_wraps_at_column_width_less_sixteen(self):
        measure = lambda t: fonts.text_width(t, 'sans', 16, 400)
        text = 'alpha beta gamma'
        width = measure('alpha beta') + 16 + 0.5                                           # the cell's text width is the column width less 2 * 8
        laid = record_table.layout_table([{'id': 'a'}], [[text]], width, measure, line_height=20.8, header=False)
        self.assertEqual(laid['rows'][0]['cells'][0], ['alpha beta', 'gamma'])
        self.assertAlmostEqual(laid['rows'][0]['height'], 2 * 20.8 + 8, 6)

    def test_a_long_word_borrows_width_from_the_other_columns(self):
        measure = lambda t: fonts.text_width(t, 'sans', 16, 400)
        columns = [{'id': 'a', 'percentage': 50}, {'id': 'b', 'percentage': 50}]
        long_word = 'Incomprehensibilities'
        need = measure(long_word) + 16
        laid = record_table.layout_table(columns, [[long_word, 'x']], 2 * need - 10, measure, header=False)
        self.assertAlmostEqual(laid['widths'][0], need, 6)
        self.assertAlmostEqual(sum(laid['widths']), 2 * need - 10, 6)
        self.assertEqual(laid['rows'][0]['cells'][0], [long_word])

    def test_percentages(self):
        self.assertEqual(record_table.column_percentages([{'percentage': 30}, {}]), [30, 70])
        self.assertEqual(record_table.column_percentages([{'percentage': 80}, {'percentage': 60}]), [50, 50])
        self.assertEqual(record_table.column_percentages([{'percentage': 20}, {'percentage': 20}]), [20, 80])

    def test_a_grid_setting_that_is_wrong_replaces_the_table_by_its_message(self):
        scene = build(DATA, table_view('                grid\n                    column_width 0\n'))
        item = next(i for i in scene['items'] if i['target'] == 'v' and i['layer'] == 'content')
        self.assertEqual(item['bounds']['height'], 40.0)
        self.assertEqual([r for r in runs(scene, 'v')][0][0], 'A grid size must be a positive number, auto, fill or an object.')
        self.assertEqual(scene['bounds']['height'], 160.0)

    def test_data_records_are_read(self):
        document = parse.read_document('version ddn-next-1\n\n' + DATA)
        self.assertEqual([(r.kind, r.id) for r in document['records']], [('data', 'd1')])


CHART = '''view "c1" as "chart.basic@1"
    with
        id "c1"
        title "Bars"
        selection
            include empty list
        projection
            options
                records
                    item
                        id "d1"
                x "name"
                y "qty"
                mark "bar"
'''


def dashboard(child='c1', view_id='dash'):
    return ('view "%s" as "panels.composed@1"\n    with\n        id "%s"\n        title "Dash"\n        selection\n            include empty list\n        projection\n'
            '            options\n                columns 1\n                panels\n                    item\n                        target\n'
            '                            id "%s"\n                        kind "view"\n                        title "Panel one"\n'
            '                        layout\n                            row 0\n                            column 0\n') % (view_id, view_id, child)


class ComposedChildTests(unittest.TestCase):
    def setUp(self):
        self.scene = build(DATA, CHART, dashboard(), view='dash')
        self.child = build(DATA, CHART, dashboard(), view='c1')

    def test_no_adapter_error(self):
        messages = [d.get('message') for d in self.scene['diagnostics']]
        self.assertNotIn('Child-view projection adapter is unavailable.', messages)

    def test_child_is_moved_into_the_panel(self):
        # the chart view alone is 960 x 710 at 0, 0. The panel is 960 + 2 * 18 wide at x 32, y 58; its header is 20 + 24 high;
        # the child stands at x 32 + 18 + 0 (the panel is exactly as wide as the child needs), y 58 + 44 + 18
        frame = next(i for i in self.scene['items'][1:] if i['layer'] == 'views')
        self.assertEqual(frame['bounds'], {'x': 50.0, 'y': 120.0, 'width': 960.0, 'height': 710.0})
        self.assertEqual(frame['transform'], [1, 0, 0, 1, 50.0, 120.0])
        self.assertEqual(frame['clip'], frame['bounds'])
        moved = [i for i in self.scene['items'] if i['target'] == 'd1']
        original = [i for i in self.child['items'] if i['target'] == 'd1']
        self.assertEqual(len(moved), len(original))
        for a, b in zip(moved, original):
            self.assertAlmostEqual(a['bounds']['x'], b['bounds']['x'] + 50.0, 6)
            self.assertAlmostEqual(a['bounds']['y'], b['bounds']['y'] + 120.0, 6)
            self.assertEqual(a['clip'], frame['bounds'])

    def test_frame_follows_the_panel(self):
        # panel width 960 + 36 = 996; height 44 + 710 + 36 = 790; frame 32 + 996 + 32 wide and 58 + (790 + 24) + 32 + 30 high
        self.assertEqual(self.scene['bounds']['width'], 1060.0)
        self.assertEqual(self.scene['bounds']['height'], 934.0)
        self.assertEqual(runs(self.scene, 'c1')[0][0], 'Panel one')

    def test_child_may_be_a_record_table(self):
        scene = build(DATA, table_view(), dashboard('v'), view='dash')
        self.assertEqual([d for d in scene['diagnostics'] if d.get('severity') == 'error'], [])
        self.assertIn('Beta', [t[0] for t in runs(scene, 'v')])
        table = [i for i in scene['items'] if i['target'] == 'v'][-1]            # the panel's own item comes first
        self.assertEqual((table['bounds']['x'], table['bounds']['y']), (50.0 + 32.0, 120.0 + 58.0))                        # inside the child's own frame

    def test_child_that_is_composed_is_refused(self):
        scene = build(DATA, CHART, dashboard('dash2', 'dash'), dashboard('c1', 'dash2'), view='dash')
        self.assertIn('Only one child-view level is permitted in composed panels.', [d.get('message') for d in scene['diagnostics']])

    def test_projector_refuses_a_cycle_and_a_second_level(self):
        document = parse.read_document('version ddn-next-1\n\n' + DATA + CHART + dashboard())
        views = {r.id: r for r in document['records'] if r.kind == 'view'}
        text = 'version ddn-next-1\n\n' + DATA + CHART + dashboard()
        dest = {'x': 0.0, 'y': 0.0, 'width': 10.0, 'height': 10.0}
        deep = scene_module._child_projector(text, views['dash'], None, (), 1)(views['c1'], dest)
        self.assertEqual(deep['diagnostics'][0]['message'], 'Composed panels permit one child-view level without cycles.')
        self.assertEqual(deep['entries'], [])
        cycle = scene_module._child_projector(text, views['dash'], None, ('c1',), 0)(views['c1'], dest)
        self.assertEqual(cycle['unavailable'], ['panel-inclusion:c1'])


if __name__ == '__main__':
    unittest.main()
