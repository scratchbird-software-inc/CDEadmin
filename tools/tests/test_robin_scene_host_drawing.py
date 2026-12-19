"""The viewer's scene engine hands a profile the host renderer draws to that renderer (one drawing), and keeps the graph engine for everything else."""
import glob
import os
from pathlib import Path

import pytest

from pgadmin.cdeadmin.design_store.robin_scene_engine import compile_robin_scene, slice_scene_response

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))
pytestmark = pytest.mark.skipif(not CONFORMANCE.is_dir(), reason='the DDN conformance set is not checked out')


def case(number):
    return Path(glob.glob(str(CONFORMANCE / 'ddn' / (number + '-*.ddn')))[0]).read_text()


@pytest.mark.parametrize('number,profile', [
    ('1000', 'dd.diamond@1'), ('1011', 'ost.tree@1'), ('1030', 'impact.map@1'), ('1049', 'exp.record@1'),
    ('914', 'burndown.chart@1'), ('953', 'smap.map@1')])
def test_a_host_drawn_profile_is_one_drawing_not_nodes_and_lines(number, profile):
    scene = compile_robin_scene(case(number), use_cache=False)
    assert scene['profile'] == profile
    assert scene['nodes'] == [] and scene['edges'] == []
    [drawing] = scene['widgets']
    assert drawing['widget_kind'] == 'drawing' and drawing['markup'].startswith('<rect')
    assert '<script' not in drawing['markup'] and 'javascript:' not in drawing['markup']
    served = slice_scene_response(scene, coords=list(scene['tiles_by_coord']))
    sent = [w for tile in served['loaded_tiles'].values() for w in tile['widgets'] if w['id'] == drawing['id']]
    assert sent and all(w['markup'] == drawing['markup'] for w in sent)       # every tile that touches the drawing carries the same one (the client keeps one by id)
    assert len(sent) <= 4 and len(drawing['markup']) < 200_000


def test_the_drawing_carries_the_documents_text_escaped():
    text = case('1011').replace('More new customers', 'More <b>new</b> & customers')
    markup = compile_robin_scene(text, use_cache=False)['widgets'][0]['markup']
    assert '<b>' not in markup and '&lt;b&gt;' in markup


def test_a_profile_the_host_renderer_does_not_take_over_keeps_the_graph_engine():
    erd = 'version ddn-next-1\n\nview "main" as "ddn@1"\n    with\n\nelement "a"\n    with\n        label "A"\n'
    scene = compile_robin_scene(erd, use_cache=False)
    assert not any(w.get('widget_kind') == 'drawing' for w in scene['widgets'])
