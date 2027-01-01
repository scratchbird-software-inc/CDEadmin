"""The quadrant chart, the Cynefin framework, the packet layout, the block grid and the git history against their rules documents (``QUADRANT-``, ``CYNEFIN-``, ``PACKET-``,
``BLOCK-`` and ``GIT-RULES.md``). The notation has no reference drawing for them, so places are compared with each other and no size is tested."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import proc_git_history as git, scene  # noqa: E402

STARTERS = Path(scene.__file__).resolve().parent / 'starters'
TYPES = ('quadrant.chart@1', 'cynefin.domains@1', 'packet.layout@1', 'block.grid@1', 'git.history@1')


def lines(values, indent):
    out = []
    for key, value in values.items():
        pad = ' ' * indent
        if isinstance(value, dict):
            out += [pad + key, *lines(value, indent + 4)]
        elif isinstance(value, list):
            out.append(pad + key)
            for entry in value:
                out += [pad + '    item', *(lines(entry, indent + 8) if isinstance(entry, dict) else [pad + '        item "%s"' % cell for cell in entry])]
        else:
            out.append(pad + key + (' "%s"' % value if isinstance(value, str) else ' %s' % str(value).lower()))
    return out


def draw(profile, elements, links=(), **view):
    """The scene of a small view: elements are (id, role, properties), links (id, source, target, properties)."""
    text = ['version sbnd_v1.00']
    for ident, role, props in elements:
        text += ['element "%s" as "%s"' % (ident, role), '    with', *lines({'id': ident, 'title': ident.upper(), **props}, 8)]
    for ident, source, target, props in links:
        text += ['relation "%s" as "assoc"' % ident, '    with', *lines({'id': ident, **props, 'endpoints': [{'definition': {'id': source}}, {'definition': {'id': target}}]}, 8)]
    text += ['view "v" as "%s"' % profile, '    with', *lines({'id': 'v', 'title': 'T', **view}, 8)]
    return scene.build_scene('\n'.join(text) + '\n')


def meta(ident, key, role='object', **values):
    return ident, role, {'metadata': {key: values}} if values else {}


def found(drawing):
    return sorted((d['code'], d['severity'], d['target']) for d in drawing['diagnostics'] if d.get('severity'))


def box(drawing, ident):
    return next(i['bounds'] for i in drawing['items'] if i['target'] == ident)


def words(drawing, ident=None):
    return [r['text'] for i in drawing['items'] if ident in (None, i['target']) for p in i['primitives'] if p['kind'] == 'text' for r in p['runs']]


def packet(rows, columns=('field', 'bits'), **options):
    record = ('p', 'record', {'data': {'columns': [{'id': c} for c in columns], 'rows': rows}})
    return draw('packet.layout@1', [record], **({'projection': {'options': options}} if options else {}))


class Every(unittest.TestCase):
    def test_the_starters_draw_without_a_warning(self):
        for name in TYPES:
            drawing = scene.build_scene((STARTERS / (name + '.sbnd')).read_text(encoding='utf-8'))
            self.assertEqual(found(drawing), [], name)
            self.assertGreater(len(drawing['items']), 5, name)

    def test_a_new_diagram_is_empty(self):
        for name in TYPES:
            text = 'version sbnd_v1.00\nelement "a" as "object"\n    with\n        id "a"\n        title "Other"\nview "v" as "%s"\n    with\n        id "v"\n        title "New"\n' \
                   '        selection\n            include empty list\n' % name
            drawing = scene.build_scene(text)
            self.assertEqual(found(drawing), [], name)
            self.assertNotIn('a', [i['target'] for i in drawing['items']], name)

    def test_an_arrow_has_an_open_head_and_no_id_for_a_title(self):
        for name in TYPES:
            if name == 'packet.layout@1':
                continue
            drawing = draw(name, [('a', 'object', {}), ('b', 'object', {})], [('r', 'a', 'b', {}), ('s', 'b', 'a', {'title': 'back'})])
            arrow = next(i for i in drawing['items'] if i['target'] == 'r')
            self.assertGreater(len([p for p in arrow['primitives'] if p['kind'] == 'path']), 1, name)
            self.assertEqual(words(drawing, 'r'), [], name)
            self.assertEqual(words(drawing, 's'), ['back'], name)

    def test_a_note_stands_right_of_the_picture(self):
        for name in TYPES:
            drawing = draw(name, [('a', 'record' if name.startswith('packet') else 'object', {}), ('n', 'note', {})])
            self.assertGreater(box(drawing, 'n')['x'], box(drawing, 'a')['x'] + box(drawing, 'a')['width'], name)


class Quadrant(unittest.TestCase):
    def test_scores_place_the_items_and_the_options_name_the_quadrants(self):
        drawing = draw('quadrant.chart@1', [meta('a', 'x_quadrant', x=0, y=0), meta('b', 'x_quadrant', x=1, y=1)], projection={'options': {'q2': 'Wins', 'x_low': 'Small'}})
        dot = lambda i: next(p['bounds'] for t in drawing['items'] if t['target'] == i for p in t['primitives'] if p['kind'] == 'ellipse')
        self.assertLess(dot('a')['x'], dot('b')['x'])
        self.assertGreater(dot('a')['y'], dot('b')['y'])
        self.assertTrue({'Wins', 'Small'} <= set(words(drawing)))

    def test_an_item_without_both_scores_is_listed_and_a_wrong_score_is_an_error(self):
        drawing = draw('quadrant.chart@1', [meta('a', 'x_quadrant', x=0.5), meta('b', 'x_quadrant', x=0.5, y=1.2)])
        self.assertEqual(found(drawing), [('SBN-QUADRANT-POSITION', 'error', 'b'), ('SBN-QUADRANT-POSITION', 'warning', 'a')])
        self.assertIn('(no position)', words(drawing, 'a'))


class Cynefin(unittest.TestCase):
    def test_the_domains_stand_in_the_published_places(self):
        drawing = draw('cynefin.domains@1', [meta(d, 'x_cynefin', domain=d) for d in ('complex', 'complicated', 'chaotic', 'clear', 'confusion')])
        at = {d: box(drawing, d) for d in ('complex', 'complicated', 'chaotic', 'clear', 'confusion')}
        self.assertEqual(found(drawing), [])
        self.assertTrue(at['complex']['x'] < at['confusion']['x'] < at['complicated']['x'] and at['chaotic']['x'] < at['confusion']['x'] < at['clear']['x'])
        self.assertTrue(at['complex']['y'] < at['confusion']['y'] < at['chaotic']['y'] and at['complicated']['y'] < at['confusion']['y'] < at['clear']['y'])
        self.assertIn('act – sense – respond', words(drawing))

    def test_chips_start_at_the_outer_edge(self):
        drawing = draw('cynefin.domains@1', [meta(i, 'x_cynefin', domain=d) for i, d in (('a', 'complex'), ('b', 'complex'), ('c', 'clear'), ('d', 'clear'))])
        self.assertLess(box(drawing, 'a')['y'], box(drawing, 'b')['y'])
        self.assertGreater(box(drawing, 'c')['y'], box(drawing, 'd')['y'])

    def test_no_domain_is_a_warning_and_an_older_name_an_error(self):
        drawing = draw('cynefin.domains@1', [meta('a', 'x_cynefin'), meta('b', 'x_cynefin', domain='simple')])
        self.assertEqual(found(drawing), [('SBN-CYNEFIN-DOMAIN', 'error', 'b'), ('SBN-CYNEFIN-DOMAIN', 'warning', 'a')])
        self.assertIn('(no domain)', words(drawing, 'a'))
        self.assertEqual(found(draw('cynefin.domains@1', [meta('a', 'x_cynefin', domain={'very': 'clear'})])), [('SBN-CYNEFIN-DOMAIN', 'error', 'a')])


class Packet(unittest.TestCase):
    def test_a_field_continues_on_the_next_row(self):
        drawing = packet([['One', '24'], ['Two', '16']])
        self.assertEqual(found(drawing), [])
        self.assertTrue({'One', 'Two', 'Two (cont.)'} <= set(words(drawing)))

    def test_bit_0_may_be_at_the_right(self):
        rows = [['One', '8'], ['Two', '8']]
        left = lambda drawing: {words({'items': [i]})[0]: i['bounds']['x'] for i in drawing['items'] if words({'items': [i]}) in (['One'], ['Two'])}
        normal, mirrored = left(packet(rows, row_bits=16)), left(packet(rows, row_bits=16, bit_origin='right'))
        self.assertLess(normal['One'], normal['Two'])
        self.assertGreater(mirrored['One'], mirrored['Two'])

    def test_widths_overlaps_and_gaps_are_reported(self):
        drawing = packet([['One', '8', '0'], ['Two', '8', '16'], ['In', '4', '20'], ['None', '0', '24']], ('field', 'bits', 'start'))
        self.assertEqual(found(drawing), [('SBN-PACKET-GAP', 'warning', 'p'), ('SBN-PACKET-OVERLAP', 'error', 'p'), ('SBN-PACKET-WIDTH', 'error', 'p')])
        self.assertEqual(found(packet([['One']], ('field',))), [('SBN-PACKET-WIDTH', 'error', 'p')])

    def test_a_variable_field_is_dashed_and_a_record_without_fields_is_valid(self):
        drawing = packet([['Rest', '8', 'true']], ('field', 'bits', 'variable'))
        self.assertIn('Rest …', words(drawing))
        self.assertTrue(any(p.get('paint', {}).get('stroke-dasharray') for i in drawing['items'] for p in i['primitives']))
        self.assertEqual(found(draw('packet.layout@1', [('p', 'record', {})])), [])

    def test_a_huge_width_does_not_make_an_endless_drawing(self):
        self.assertEqual(found(packet([['One', '1000000000000']])), [('packet-rows-not-drawn', 'warning', 'p')])


class Blocks(unittest.TestCase):
    def test_blocks_fill_three_columns_and_wrap(self):
        drawing = draw('block.grid@1', [('a', 'object', {}), ('b', 'object', {}), meta('c', 'x_grid', span=2), ('d', 'object', {})])
        at = {i: box(drawing, i) for i in 'abcd'}
        self.assertEqual(at['a']['y'], at['b']['y'])
        self.assertGreater(at['c']['y'], at['a']['y'])
        self.assertEqual((at['c']['x'], at['d']['y']), (at['a']['x'], at['c']['y']))
        self.assertEqual(at['c']['x'] + at['c']['width'], at['b']['x'] + at['b']['width'])

    def test_a_group_holds_its_members(self):
        drawing = draw('block.grid@1', [('g', 'container', {'members': [{'id': 'a'}, {'id': 'b'}]}), ('a', 'object', {}), ('b', 'object', {})])
        group = box(drawing, 'g')
        for ident in 'ab':
            inner = box(drawing, ident)
            self.assertTrue(group['x'] < inner['x'] and inner['x'] + inner['width'] < group['x'] + group['width'])
            self.assertTrue(group['y'] < inner['y'] and inner['y'] + inner['height'] < group['y'] + group['height'])

    def test_span_parent_and_a_group_in_itself(self):
        both = [('g', 'container', {'members': [{'id': 'a'}]}), ('h', 'container', {'members': [{'id': 'a'}, {'id': 'h'}]}), meta('a', 'x_grid', span=5)]
        self.assertEqual(found(draw('block.grid@1', both)), [('SBN-GRID-PARENT', 'error', 'a'), ('SBN-GRID-PARENT', 'error', 'h'), ('SBN-GRID-SPAN', 'warning', 'a')])
        ring = [('g', 'container', {'members': [{'id': 'h'}]}), ('h', 'container', {'members': [{'id': 'g'}]})]
        self.assertEqual([d[0] for d in found(draw('block.grid@1', ring))], ['SBN-GRID-PARENT'])


class Git(unittest.TestCase):
    def test_lanes_columns_and_the_main_branch_first(self):
        drawing = draw('git.history@1', [meta('a', 'x_git', branch='work'), meta('b', 'x_git', tag='v1'), meta('c', 'x_git', branch='work')],
                       projection={'options': {'main_branch': 'trunk'}})
        self.assertEqual([w for w in words(drawing) if w in ('trunk', 'work')], ['trunk', 'work'])
        self.assertTrue(box(drawing, 'a')['x'] < box(drawing, 'b')['x'] < box(drawing, 'c')['x'])
        self.assertLess(box(drawing, 'b')['y'], box(drawing, 'a')['y'])
        self.assertIn('v1', words(drawing, 'b'))

    def test_a_tag_and_a_branch_may_be_numbers(self):
        self.assertTrue({'1.1', '2024'} <= set(words(draw('git.history@1', [meta('a', 'x_git', tag=1.1, branch=2024)]))))

    def test_a_branch_off_goes_down_first_and_a_merge_along_first(self):
        (x0, _), (x1, y1), (_, y2) = git.route((0, 0), (100, 50), True)
        self.assertEqual((x0, x1, y1, y2), (0, 0, 50, 50))
        (_, y0), (x1, y1), (x2, _) = git.route((0, 50), (100, 0), False)
        self.assertEqual((y0, y1, x1, x2), (50, 50, 100, 100))

    def test_a_connector_back_in_time_is_reported(self):
        self.assertEqual(found(draw('git.history@1', [('a', 'object', {}), ('b', 'object', {})], [('r', 'b', 'a', {})])), [('SBN-GIT-ORDER', 'warning', 'r')])


if __name__ == '__main__':
    unittest.main()
