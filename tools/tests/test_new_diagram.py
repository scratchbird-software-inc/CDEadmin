##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A new diagram of every type of the notation: its first text is written and drawn on the host."""

import pytest

from pgadmin.cdeadmin.ddn_render import scene
from pgadmin.cdeadmin.workspace import new_diagram


def test_the_list_says_where_a_type_is_filed_and_whether_a_database_can_fill_it():
    types = new_diagram.types()
    assert len({t['id'] for t in types}) == len(types) >= 249
    assert {t['id'] for t in types if t['catalog']} == {'erd.crowfoot@1', 'sbn@1'}
    assert all(t['label'] and t['method'] and t['kind'] for t in types)


@pytest.mark.parametrize('name', [t['id'] for t in new_diagram.types()])
def test_every_type_of_the_notation_can_be_started_and_drawn(name):
    made = new_diagram.snapshot(name, 'My "own" diagram')
    text = made['files'][made['entry']]
    assert 'title "My ""own"" diagram"' in text and 'conf::' not in text
    drawn = scene.build_scene(text, made['view'])
    faults = [d for d in drawn['diagnostics'] if d.get('message')]                # the others describe the drawing; one with a message is told to the person
    assert not faults, faults
    if not new_diagram.CATALOG.get(name):
        assert len(drawn['items']) > 1 and drawn['bounds']['width'] > 40


@pytest.mark.parametrize('name, title, said', [('erd.crowfoot@1', ' ', 'needs a name'), ('erd.crowfoot@1', 'two\nlines', 'line breaks'), ('no.such@1', 'x', 'no diagram type'), ('erd.crowfoot@1', 'x' * 257, '256')])
def test_a_new_diagram_is_refused_with_the_reason(name, title, said):
    with pytest.raises(ValueError, match=said):
        new_diagram.snapshot(name, title)
