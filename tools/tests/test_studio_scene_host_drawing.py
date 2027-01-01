"""The viewer's scene engine hands a profile the host renderer draws to that renderer (one drawing), and keeps the graph engine for everything else."""
import glob
import os
from pathlib import Path

import pytest

from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene, slice_scene_response

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))
pytestmark = pytest.mark.skipif(not CONFORMANCE.is_dir(), reason='the SBN conformance set is not checked out')


def case(number):
    return Path(glob.glob(str(CONFORMANCE / 'ddn' / (number + '-*.ddn')))[0]).read_text()


@pytest.mark.parametrize('number,profile', [
    ('1000', 'dd.diamond@1'), ('1011', 'ost.tree@1'), ('1030', 'impact.map@1'), ('1049', 'exp.record@1'),
    ('914', 'burndown.chart@1'), ('953', 'smap.map@1')])
def test_a_host_drawn_profile_is_one_drawing_not_nodes_and_lines(number, profile):
    scene = compile_studio_scene(case(number), use_cache=False)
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
    markup = compile_studio_scene(text, use_cache=False)['widgets'][0]['markup']
    assert '<b>' not in markup and '&lt;b&gt;' in markup


def test_a_profile_the_host_renderer_does_not_take_over_keeps_the_graph_engine():
    erd = 'version ddn-next-1\n\nview "main" as "ddn@1"\n    with\n\nelement "a"\n    with\n        label "A"\n'
    scene = compile_studio_scene(erd, use_cache=False)
    assert not any(w.get('widget_kind') == 'drawing' for w in scene['widgets'])


def test_the_scene_carries_the_host_diagnostics_and_a_review_makes_the_missing_ones_errors():
    text = case('1081')                                                        # brain-no-prompt: the prompt is only missing
    draft = compile_studio_scene(text)
    review = compile_studio_scene(text, review=True)
    missing = lambda scene: [d['severity'] for d in scene['diagnostics'] if d['code'] == 'DDN-BRAIN-PROMPT']
    assert missing(draft) == ['warning'] and missing(review) == ['error']
    assert missing(compile_studio_scene(text)) == ['warning']                  # the review scene did not replace the draft's cached one
    served = slice_scene_response(review)
    assert any(d['code'] == 'DDN-BRAIN-PROMPT' and d['severity'] == 'error' for d in served['diagnostics'])
    wrong = compile_studio_scene(case('1080'))                                 # brain-unknown-kind: a wrong value is an error in a draft too
    kinds = [d['severity'] for d in wrong['diagnostics'] if d['code'] == 'DDN-BRAIN-KIND']
    assert kinds and set(kinds) == {'error'}
