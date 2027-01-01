##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The UML, SysML, SoaML, UAF, C4, state and MSC drawings: what each method writes in and around its elements."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.ddn_render import graph_view, scene  # noqa: E402

STARTERS = ROOT / 'web' / 'pgadmin' / 'cdeadmin' / 'ddn_render' / 'starters'
GROUP = ('uml', 'sysml', 'soaml', 'uaf', 'c4', 'state', 'msc')


def drawn(name):
    return scene.build_scene((STARTERS / (name + '.sbnd')).read_text(encoding='utf-8'))


def texts(built):
    found = []

    def walk(value):
        if isinstance(value, dict):
            found.extend(run.get('text', '') for run in value.get('runs', []) if isinstance(run, dict))
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)
    walk(built['items'])
    return found


def box(built, target):
    about = next(i for i in built['items'] if i.get('target') == target and i.get('layer') == 'content')['bounds']
    return about['x'], about['y'], about['x'] + about['width'], about['y'] + about['height']


class UmlFamily(unittest.TestCase):
    def holds(self, built, *wanted):
        said = ' '.join(texts(built))
        for text in wanted:
            self.assertIn(text, said)

    def inside(self, built, owner, *parts):
        a = box(built, owner)
        for part in parts:
            b = box(built, part)
            self.assertTrue(a[0] < b[0] and a[1] < b[1] and a[2] > b[2] and a[3] > b[3], '%s is not inside %s' % (part, owner))

    def test_every_starter_draws_cleanly(self):
        files = [f for f in sorted(STARTERS.glob('*.sbnd')) if f.stem.split('.')[0] in GROUP]
        have = {f.stem for f in files}
        self.assertEqual([], [t for t, m in graph_view.MODULES.items() if m in ('graph_uml', 'graph_sysml', 'graph_c4', 'graph_uaf') and t not in have])
        for f in files:
            with self.subTest(f.stem):
                self.assertEqual([], [d for d in drawn(f.stem)['diagnostics'] if d.get('severity') in ('error', 'warning')])

    def test_class_members_carry_their_adornments(self):
        self.holds(drawn('uml.structure@2'), '+ title : Text', '# shelf : Text', '+ /count : Number {readOnly}', 'items : T [0..*] {ordered}',
                   '\u00abinterface\u00bb', '\u00abenumeration\u00bb', 'T : Loan item', '[number]')

    def test_instances_show_classifier_and_slots(self):
        self.holds(drawn('uml.object@1'), 'atlas : Book', 'title = World atlas', 'pages = 320')

    def test_states_stand_inside_their_composite(self):
        built = drawn('state.composite@1')
        self.inside(built, 'wash', 'fill', 'spin', 'lock', 'open')
        self.holds(built, 'Drum', 'Door', 'start')
        self.assertLess(box(built, 'fill')[3], box(built, 'lock')[1])                                         # parallel regions lie one above the other

    def test_parts_and_artifacts_stand_inside_their_owner(self):
        self.inside(drawn('uml.composite@1'), 'machine', 'boiler', 'brewer', 'grinder')
        built = drawn('uml.deployment@1')
        self.inside(built, 'web', 'run')
        self.inside(built, 'run', 'site')
        self.inside(drawn('c4.container@1'), 'lib', 'web', 'jobs', 'db', 'q')

    def test_messages_are_numbered(self):
        self.holds(drawn('uml.communication@2'), '1.1.1: room 12', 'opt', '[guest has no booking]')

    def test_requirements_and_constraints_are_written_out(self):
        self.holds(drawn('sysml.requirements@1'), 'id = "R1"', '\u00absatisfy\u00bb', '\u00abverify\u00bb')
        self.holds(drawn('sysml.parametric@2'), '{time = volume / flow}', 'parameters')

    def test_c4_elements_name_kind_and_technology(self):
        self.holds(drawn('c4.container@1'), '[Person]', '[Container: Python]', '[SQL]')

    def test_user_text_is_data(self):
        source = (STARTERS / 'uml.structure@1.sbnd').read_text(encoding='utf-8').replace('Loan item', '<script>')
        self.assertIn('<script>', texts(scene.build_scene(source)))

    def test_regions_that_own_each_other_still_draw(self):
        source = (STARTERS / 'uml.deployment@1.sbnd').read_text(encoding='utf-8')
        region = source.index('id "region3"')
        broken = source[:region] + source[region:].replace('id "db"', 'id "site"', 1).replace('id "store"', 'id "web"', 1)
        self.assertTrue(scene.build_scene(broken)['items'])


if __name__ == '__main__':
    unittest.main()
