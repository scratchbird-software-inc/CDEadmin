##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Changes to a diagram that the host makes: moving an element, and adding a database (the fixture is a real SQLite catalog)."""

import json
from pathlib import Path

import pytest

from pgadmin.cdeadmin.ddn_render import include, parse, scene
from pgadmin.cdeadmin.design_store import diagram_scenes
from pgadmin.cdeadmin.workspace import new_diagram
from pgadmin.cdeadmin.workspace.diagram_edit import add_catalog, place

CATALOG = json.loads((Path(__file__).parents[2] / 'web/regression/javascript/cdeadmin/fixtures/sqlite-catalog-diagram.json').read_text(encoding='utf-8'))
FILE = CATALOG['file']
IDS = {r['name']: r for r in CATALOG['relations']}


def start():
    return new_diagram.snapshot('erd.crowfoot@1', 'Shop')


def view(snapshot):
    return next(r for r in parse.read_document(snapshot['files'][snapshot['entry']])['records'] if r.kind == 'view')


def regions(snapshot):
    return view(snapshot).props['regions']['items']


def drawn(snapshot):
    return scene.build_scene(include.merged(snapshot['files'], snapshot['entry'])[0], snapshot['view'])


def test_one_table_then_its_database_go_in_nested_regions():
    one = add_catalog(start(), CATALOG, [IDS['purchase']['resource_id']])
    assert (one['added'], one['dropped'], one['selected']) == (1, 0, 1)
    assert sorted(one['snapshot']['files']) == ['diagram.sbnd', FILE]
    assert '\nview ' not in one['snapshot']['files'][FILE]
    assert [(r['role'], r['name']) for r in regions(one['snapshot'])] == [('host', 'localhost'), ('server', 'Local SQLite'), ('database', 'shop.sqlite'), ('schema', 'main')]
    every = add_catalog(one['snapshot'], CATALOG)
    assert (every['added'], every['dropped'], every['selected']) == (2, 0, 3)
    assert len(regions(every['snapshot'])[3]['members']['items']) == 3
    text = every['snapshot']['files']['diagram.sbnd']
    assert 'title "Shop"' in text and 'algorithm "organic"' in text
    again = add_catalog(every['snapshot'], CATALOG)
    assert again['added'] == 0 and again['snapshot']['files'] == every['snapshot']['files']
    picture = drawn(every['snapshot'])
    assert set(picture['origins']) == {FILE + '::' + r['key'] for r in CATALOG['relations']}


def test_what_left_the_database_leaves_the_diagram():
    every = add_catalog(start(), CATALOG)
    fewer = {**CATALOG, 'relations': [r for r in CATALOG['relations'] if r['name'] != 'note']}
    after = add_catalog(every['snapshot'], fewer)
    assert (after['added'], after['dropped'], after['selected']) == (0, 1, 2)
    assert IDS['note']['key'] not in json.dumps(regions(after['snapshot']))


def test_a_diagram_saved_before_the_notation_was_renamed_is_renamed():
    now = start()
    old = {**now, 'entry': 'diagram.ddn', 'files': {'diagram.ddn': now['files']['diagram.sbnd'].replace('sbnd_v1.00', 'ddn-next-1')}}
    made = add_catalog(old, CATALOG)
    assert made['snapshot']['entry'] == 'diagram.sbnd' and made['added'] == 3


def test_an_object_or_a_type_that_cannot_be_added_is_refused():
    with pytest.raises(ValueError, match='not drawn'):
        add_catalog(start(), CATALOG, ['column:x'])
    other = {**start(), 'files': {'diagram.sbnd': start()['files']['diagram.sbnd'].replace('erd.crowfoot@1', 'kano.model@1')}}
    with pytest.raises(ValueError, match='not to this type'):
        add_catalog(other, CATALOG)


def test_a_moved_element_lands_where_it_was_dropped_and_only_it_is_pinned():
    made = add_catalog(start(), CATALOG)['snapshot']
    before, target = drawn(made)['origins'], FILE + '::' + IDS['note']['key']
    moved = place(made, target, 900, 60)
    after = drawn(moved)['origins'][target]
    assert after == pytest.approx((before[target][0] + 900, before[target][1] + 60), abs=.02)
    assert moved['files']['diagram.sbnd'].count('pinned true') == 1
    twice = place(moved, target, -10, 0)
    assert twice['files']['diagram.sbnd'].count('pinned true') == 1
    with pytest.raises(ValueError, match='fixed place'):
        place(made, 'nobody', 1, 1)


def test_the_browser_asks_for_a_move_and_gets_the_drawing_and_the_text():
    made = add_catalog(start(), CATALOG)['snapshot']
    answer = diagram_scenes.unsaved_scene({**made, 'place': {'target': FILE + '::' + IDS['note']['key'], 'dx': 50, 'dy': 0}}, ('someone',))
    assert 'pinned true' in answer['files']['diagram.sbnd'] and answer['scene'] and answer['loaded_tiles']


@pytest.mark.parametrize('name, target', [('dimensional.star@1', 'store'), ('wireframe.flow@1', 'home'), ('uml.structure@1', None), ('flow.basic@1', None)])
def test_elements_of_other_types_can_be_moved(name, target):
    made = new_diagram.snapshot(name, 'Shop')
    before = drawn(made)['origins']
    target = target or next(iter(before))
    after = drawn(place(made, target, 700, 40))['origins'][target]
    assert after == pytest.approx((before[target][0] + 700, before[target][1] + 40), abs=.02)


def test_a_dashboard_panel_changes_places_with_the_one_it_is_dropped_on():
    from pgadmin.cdeadmin.ddn_render import scene
    from pgadmin.cdeadmin.workspace.monitoring_dashboards import panels
    text = panels.files([panels.panel('p%d' % n, 'Panel %d' % n, [('reads', n, 'pages')]) for n in range(3)], 'T', 'm')[panels.FILE]
    start = {'format': 'ddn-source-workspace@1', 'entry': panels.FILE, 'view': 'dashboard', 'files': {panels.FILE: text}}

    def places(snapshot):
        drawn = scene.build_scene(snapshot['files'][panels.FILE], 'dashboard')
        assert not [d for d in drawn['diagnostics'] if d.get('message')]
        found = {}
        for item in drawn['items']:
            if item.get('layer') == 'content':
                found.setdefault(item['target'], (item['bounds']['x'], item['bounds']['y']))
        return found

    before = places(start)
    dx, dy = (before['p2'][k] - before['p1'][k] for k in (0, 1))
    moved = place(start, 'p1', dx, dy)
    after = places(moved)
    assert (after['p0'], after['p1'], after['p2']) == (before['p0'], before['p2'], before['p1'])
    assert place(moved, 'p1', -dx, -dy)['files'] == start['files']
    assert place(start, 'p1', 5, 5)['files'] == start['files']
    with pytest.raises(ValueError, match='another panel'):
        place(start, 'p1', 9000, 0)
