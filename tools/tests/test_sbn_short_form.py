##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The short form of SBN (``ddn_render/short_form.py``): what people write by hand is read as the long form."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'web'))

from pgadmin.cdeadmin.ddn_render import include, scene, short_form  # noqa: E402
from pgadmin.cdeadmin.ddn_render.parse import DDNParseError, read_document  # noqa: E402
from pgadmin.cdeadmin.workspace.diagram_edit import add_catalog, place  # noqa: E402

LONG = '''version sbnd_v1.00
element "a" as "entity"
    with
        title "Say ""hello"""
        description "connect a to b: 'x'"
view "v" as "sbn@1"
    with
        style
            font "serif"
    use "a"
'''


def records(text):
    return {r.id: r for r in read_document(text)['records']}


def rows(record):
    return [row['items'] for row in record.props['data']['rows']['items']]


class ShortForm(unittest.TestCase):
    def test_the_long_form_is_returned_as_it_is(self):
        self.assertIs(short_form.expanded(LONG), LONG)
        self.assertEqual(records(LONG)['a'].props['title'], 'Say "hello"')
        companion = 'version sbna_v1.00\nscene intro\n'
        self.assertIs(short_form.expanded(companion), companion)

    def test_what_is_written_is_in_the_long_form(self):
        text = short_form.expanded('erd Sales : "The ""big"" one"\n    Customer\n        Key.int\n    Order : Say "hi"\n    connect Customer to Order\n')
        self.assertIs(short_form.expanded(text), text)
        self.assertEqual(records(text)['Sales'].props['title'], 'The "big" one')
        self.assertEqual(records(text)['Order'].props['title'], 'Say "hi"')

    def test_erd(self):
        found = records('// a comment\nerd Sales as field:rt.type\n    Customer Account : Buyers\n        Key.int\n        "a.b"."x""y"\n    \'Order\'\n'
                        '    connect Customer Account at Key to Order as assoc named Places : places\n        with\n            font-size 12pt\n')
        self.assertEqual(rows(found['Customer Account']), [['Key', 'int'], ['a.b', 'x"y']])
        self.assertEqual(found['Customer Account'].props['title'], 'Buyers')
        self.assertEqual(found['Customer Account'].props['data']['columns']['items'][0]['alignment'], 'rt')
        self.assertEqual(found['Places'].endpoints, ['Customer Account', 'Order'])
        self.assertEqual(found['Places'].props['style'], {'font_size': 16})
        self.assertEqual([u['target'] for u in found['Sales'].uses], ['Customer Account', 'Order', 'Places'])

    def test_mindmap_nesting_makes_branches(self):
        found = records('mindmap Holiday\n    Travel\n        Flights\n    Budget\n')
        ends = [tuple(found[e].props.get('title', e) for e in r.endpoints) for r in found.values() if r.kind == 'relation']
        self.assertEqual(ends, [('Holiday', 'Travel'), ('Travel', 'Flights'), ('Holiday', 'Budget')])
        self.assertEqual(found['Holiday'].kind, 'view')

    def test_bars(self):
        found = records('bar Sales\n    North East 12\n    "South" -1.5\n    North East 3\n')
        values = [(r['items'][0].strip('\u200b'), r['items'][1]) for r in found['Sales (rows)'].props['rows']['items']]
        self.assertEqual(values, [('North East', 12), ('South', -1.5), ('North East', 3)])
        drawn = scene.build_scene('bar Sales\n    a 1\n    a 2\n', 'Sales')
        self.assertEqual([d for d in drawn['diagnostics'] if d.get('severity') == 'error'], [])

    def test_data_notes_and_drafts(self):
        found = records('data People\n    name:text.age:integer\n    Ann.41\n    Bo.\nelement Person as entity from People\nerd V\n    use Person\n    Later\n        draft\n'
                        '            // kept\n            as written\n    notes why : ## Why\n        one\n        line\n\n        - item\n')
        self.assertEqual(rows(found['Person']), [['Ann', 41], ['Bo', None]])
        self.assertEqual(found['Later'].props['description'], '// kept\u2028as written')
        self.assertEqual((found['why'].props['title'], found['why'].props['description']), ('Why', 'one line\u2028- item'))

    def test_template_and_defaults(self):
        found = records('defaults element\n    font mono\n    look handdrawn\ndefaults element as entity\n    font serif\ntemplate T as entity\n    with\n        parameters\n'
                        '            size\n                default 10\n        style.font_size parameter size\nerd V\n    element A as entity using T\n        with\n'
                        '            arguments\n                size 20\n    element B as entity using T\n        with\n            font sans\n')
        self.assertEqual(found['A'].props['style'], {'font_size': 20, 'font': 'serif', 'look': 'handdrawn'})
        self.assertEqual(found['B'].props['style'], {'font': 'sans', 'font_size': 10, 'look': 'handdrawn'})

    def test_included_short_files(self):
        files = {'main.sbnd': 'include "lib/shared.sbnd"\nerd V\n    use "lib/shared.sbnd"::Customer\n    Order\n    connect "lib/shared.sbnd"::Customer at Key to Order\n',
                 'lib/shared.sbnd': 'element Customer as entity\n    data\n        field\n        Key\n'}
        text, problems = include.merged(files, 'main.sbnd')
        self.assertEqual(problems, [])
        found = records(text)
        customer = found['lib/shared.sbnd::Customer']
        self.assertEqual((customer.props['title'], customer.props['data']['columns']['items'][0]['id']), ('Customer', 'field'))
        self.assertEqual(found['V'].uses[0]['target'], 'lib/shared.sbnd::Customer')
        files['lib/shared.sbnd'] += 'rubbish\n'
        self.assertIn('lib/shared.sbnd, line 5: ', include.merged(files, 'main.sbnd')[1][0]['message'])

    def test_what_a_picture_does_not_need_is_passed_over(self):
        found = records('source Feed as host\n    with\n        channel x\nstyle "a.css"\nworkarea W as sbn\n    with\n        page.size a4\nerd V\n    A\ndocument D as pdf\n    use V\n')
        self.assertEqual(sorted(found), ['A', 'V'])

    def test_a_mistake_in_the_opened_file_keeps_its_line(self):
        files = {'main.sbnd': 'include "b.sbnd"\n// a comment\n\nerd V\n    A\n    connect A to Nowhere\n', 'b.sbnd': 'element B as entity\n'}
        text, problems = include.merged(files, 'main.sbnd')
        self.assertEqual(text, files['main.sbnd'])
        self.assertTrue(problems[0]['message'].startswith('line 6: '), problems)

    def test_short_lines_among_long_ones_are_seen(self):
        mixed = 'view "V" as "sbn@1"\n   with\n      title "x"\n   element Customer as entity\n'
        self.assertEqual(sorted(records(mixed)), ['Customer', 'V'])
        prose = 'element "A" as "entity"\n    with\n        description\n            one\n              two\n'
        self.assertEqual(records(prose)['A'].props['description'], 'one\n  two')

    def test_the_font_nearest_to_the_drawing_wins(self):
        def fonts(text):
            card = next(item for item in scene.build_scene(text, 'V')['items'] if item['target'] == 'A')
            return set(re.findall(r"'fontKey': '(\w+)'", repr(card)))

        self.assertEqual(fonts('defaults element\n    font serif\nerd V\n    A\n    with\n        font mono\n'), {'mono'})
        self.assertEqual(fonts('defaults element\n    font mono\nerd V\n    A\n'), {'mono'})
        own = 'element A as entity\n    with\n        font serif\nerd V\n    use A\n%s    with\n        font sans\n'
        self.assertEqual(fonts(own % ''), {'serif'})
        self.assertEqual(fonts(own % '        with\n            font mono\n'), {'mono'})

    def test_mistakes_name_their_line(self):
        for text, line, part in (('erd V\n    A\n    connect A to B\n', 3, 'nothing named “B”'), ('erd V\n\tA\n', 2, 'tab'), ('bar V\n    North\n', 2, 'number'),
                                 ('erd V\n    A\n    A\n', 3, 'already'), ('erd V\n    "A\n', 2, 'quotation mark'), ('hello\n', 1, 'statement'), ('erd V\n    A\n    B\n    connect A to B as assoc Places\n', 4, 'one word'),
                                 ('data D\n    a.b\n    1.2.3\n', 3, '3 cells'), ('view V as sbn::pie\n    A\n', 1, 'type of diagram'),
                                 ('erd V\n    A\n        with\n            x 1\n            x 2\n', 5, 'twice')):
            with self.subTest(text), self.assertRaises(DDNParseError) as caught:
                read_document(text)
            self.assertTrue(str(caught.exception).startswith('line %d: ' % line), caught.exception)
            self.assertIn(part, str(caught.exception))

    def test_a_short_file_is_not_edited_by_hand_of_the_program(self):
        snapshot = {'format': 'ddn-source-workspace@1', 'entry': 'main.sbnd', 'view': 'V', 'files': {'main.sbnd': 'erd V\n    A\n'}}
        for change in (lambda: place(snapshot, 'A', 10, 10), lambda: add_catalog(snapshot, {})):
            with self.assertRaisesRegex(ValueError, 'short form'):
                change()
        self.assertEqual(snapshot['files']['main.sbnd'], 'erd V\n    A\n')


if __name__ == '__main__':
    unittest.main()
