##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""The compiled drawing code gives the same picture as the Python code, and a large diagram is drawn in seconds (docs/NOTATION_TOOLS.md section 4)."""

import random
import time

import pytest

from pgadmin.cdeadmin.ddn_render import kernel, painter, scene
from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene


def model(tables, links=1.3):
    """A made-up data model: tables in a chain of neighbourhoods, with arrows between near ones."""
    pick = random.Random(7)
    out = ['version sbnd_v1.00', '', 'view "main" as "sbn@1"', '    with', '        title "Model"', '        layout', '            algorithm layered', '']
    for n in range(tables):
        out += ['element "t%d" as "db.table"' % n, '    with', '        title "Table %d"' % n, '        description "Some text %d"' % n, '']
    for n in range(int(tables * links)):
        a = pick.randrange(tables)
        b = max(0, min(tables - 1, a + pick.randrange(-9, 10)))
        if a != b:
            out += ['relation "r%d" as "db.foreign_key"' % n, '    endpoint "t%d"' % a, '    endpoint "t%d"' % b, '']
    return '\n'.join(out)


@pytest.mark.parametrize('tables', (12, 40, 70))
def test_the_compiled_code_draws_what_the_python_code_draws(tables, monkeypatch):
    if kernel.library() is None:
        pytest.skip('the compiled part is not built here (tools/development/drawing_kernel.py)')
    text = model(tables)
    compiled = painter.draw_scene(scene.build_scene(text))
    monkeypatch.setenv('STUDIO_DRAWING_KERNEL', 'off')
    assert kernel.library() is None
    assert painter.draw_scene(scene.build_scene(text)) == compiled


@pytest.mark.parametrize('tables, seconds, compiled', ((70, 10, True), (70, 25, False), (300, 30, True)))
def test_a_large_diagram_is_drawn_in_seconds(tables, seconds, compiled, monkeypatch):
    """The limits are about five times what was measured, so that a busy computer does not fail them and a return to minutes does."""
    if not compiled:
        monkeypatch.setenv('STUDIO_DRAWING_KERNEL', 'off')
    elif kernel.library() is None:
        pytest.skip('the compiled part is not built here (tools/development/drawing_kernel.py)')
    text, begun = model(tables), time.process_time()
    drawn = compile_studio_scene(text, view_id='main', use_cache=False)
    assert time.process_time() - begun < seconds
    assert len(drawn['tiles']) > 1


def test_a_large_data_model_opens_in_seconds_in_its_designer():
    """The designer of data models has its own placing and routing. 500 tables took under a second when this was written, and over half a minute before."""
    text, begun = model(500).replace('version sbnd_v1.00\n', 'version sbnd_v1.00\n// ScratchBird Studio module: scratchrobin.erd.model@1\n', 1), time.process_time()
    drawn = compile_studio_scene(text, view_id='main', use_cache=False)
    assert time.process_time() - begun < 10
    assert len(drawn['nodes']) == 500 and len(drawn['edges']) > 500
