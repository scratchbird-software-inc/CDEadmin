"""The viewer's scene engine hands a profile the host renderer draws to that renderer (one drawing), and keeps the graph engine for everything else."""
import glob
import os
from pathlib import Path

import pytest

from pgadmin.cdeadmin.design_store.service import DesignStoreError
from pgadmin.cdeadmin.design_store.studio_scene_engine import compile_studio_scene, slice_scene_response

CONFORMANCE = Path(os.environ.get('CDEADMIN_DDN_CONFORMANCE', '/home/dcalford/Sandbox/Diagram-Design-Notation/standard/conformance'))
pytestmark = pytest.mark.skipif(not (CONFORMANCE / 'sbn').is_dir(), reason='needs the conformance set of the notation')


def case(number):
    return Path(glob.glob(str(CONFORMANCE / 'sbn' / (number + '-*.sbnd')))[0]).read_text()


@pytest.mark.parametrize('number,profile', [
    ('1000', 'dd.diamond@1'), ('1011', 'ost.tree@1'), ('1030', 'impact.map@1'), ('1049', 'exp.record@1'),
    ('914', 'burndown.chart@1'), ('953', 'smap.map@1')])
def test_a_host_drawn_profile_is_one_drawing_not_nodes_and_lines(number, profile):
    scene = compile_studio_scene(case(number), use_cache=False)
    assert scene['profile'] == profile
    assert scene['nodes'] == [] and scene['edges'] == []
    assert scene['widgets'] and all(w['widget_kind'] == 'drawing' for w in scene['widgets'])
    markup = ''.join(w['markup'] for w in scene['widgets'])
    assert '<script' not in markup and 'javascript:' not in markup
    served = slice_scene_response(scene, coords=list(scene['tiles_by_coord']))
    sent = {w['id']: w['markup'] for tile in served['loaded_tiles'].values() for w in tile['widgets']}
    sent.update({w['id']: w['markup'] for w in served.get('everywhere', ())})
    assert sent == {w['id']: w['markup'] for w in scene['widgets']}            # every piece reaches the browser, and a piece in several tiles is the same in each


def test_the_drawing_carries_the_documents_text_escaped():
    text = case('1011').replace('More new customers', 'More <b>new</b> & customers')
    markup = ''.join(w['markup'] for w in compile_studio_scene(text, use_cache=False)['widgets'])
    assert '<b>' not in markup and '&lt;b&gt;' in markup


def test_a_designer_document_keeps_the_boxes_its_designer_works_with():
    erd = ('version sbnd_v1.00\n// ScratchBird Studio module: scratchrobin.erd.model@1\n\nview "main" as "sbn@1"\n    with\n        title "Model"\n\n'
           'element "a" as "db.table"\n    with\n        title "A"\n')
    scene = compile_studio_scene(erd, use_cache=False)
    assert scene['nodes'] and not any(w.get('widget_kind') == 'drawing' for w in scene['widgets'])


def test_the_short_form_is_drawn_and_a_mistake_in_it_says_where():
    scene = compile_studio_scene('bar "Loans"\n    "May" 12\n    "June" 18\n', use_cache=False)
    assert 'June' in ''.join(w['markup'] for w in scene['widgets'])
    with pytest.raises(DesignStoreError, match='line 1'):
        compile_studio_scene('next-block\n', use_cache=False)


def test_the_scene_carries_the_host_diagnostics_and_a_review_makes_the_missing_ones_errors():
    text = case('1081')                                                        # brain-no-prompt: the prompt is only missing
    draft = compile_studio_scene(text)
    review = compile_studio_scene(text, review=True)
    missing = lambda scene: [d['severity'] for d in scene['diagnostics'] if d['code'] == 'SBN-BRAIN-PROMPT']
    assert missing(draft) == ['warning'] and missing(review) == ['error']
    assert missing(compile_studio_scene(text)) == ['warning']                  # the review scene did not replace the draft's cached one
    served = slice_scene_response(review)
    assert any(d['code'] == 'SBN-BRAIN-PROMPT' and d['severity'] == 'error' for d in served['diagnostics'])
    wrong = compile_studio_scene(case('1080'))                                 # brain-unknown-kind: a wrong value is an error in a draft too
    kinds = [d['severity'] for d in wrong['diagnostics'] if d['code'] == 'SBN-BRAIN-KIND']
    assert kinds and set(kinds) == {'error'}


def test_a_data_model_shows_connectors_typed_in_the_one_line_form():
    table = 'element "%s" as "entity"\n    with\n        id "%s"\n        title "%s"\n        members\n            item\n                id "%s.c"\n'
    column = 'element "%s.c" as "field"\n    with\n        id "%s.c"\n        title "c"\n'
    text = 'version sbnd_v1.00\n// ScratchBird Studio module: scratchrobin.erd.model@1\n\n' + ''.join(table % (n, n, n, n) + '\n' + column % (n, n) + '\n' for n in 'ab')
    text += 'relation "r" as "fk"\n    endpoint "a" at "a.c"\n    endpoint "b"\n'
    edges = compile_studio_scene(text, use_cache=False)['edges']
    assert [(e['source'], e['target']) for e in edges] == [('a', 'b')]


def test_a_diagram_over_the_persons_memory_setting_is_refused_and_one_within_it_is_drawn(monkeypatch):
    from pgadmin.cdeadmin.design_store import diagram_scenes
    from pgadmin.cdeadmin.workspace import new_diagram
    body = {'workspace': new_diagram.snapshot('chart.radar@1', 'Small')}
    asked = []

    def setting(megabytes):
        return lambda name, default: asked.append(name) or megabytes

    monkeypatch.setattr(diagram_scenes, 'memory_setting', setting(64))
    assert diagram_scenes.unsaved_scene(body, 1)['browser_memory'] == 64
    monkeypatch.setattr(diagram_scenes, 'memory_setting', setting(1))
    files = body['workspace']['files']
    files[body['workspace']['entry']] += '// a long remark\n' * 10000
    with pytest.raises(diagram_scenes.DiagramTooLarge):
        diagram_scenes.unsaved_scene(body, 1)
    assert {'diagram_host_memory', 'diagram_browser_memory'} <= set(asked)


def test_a_piece_tells_the_outline_of_its_shape_and_the_scene_counts_its_items():
    from pgadmin.cdeadmin.ddn_render import painter
    words = {'kind': 'text', 'runs': [{'text': 'a long name ' * 9, 'x': 12, 'y': 20, 'style': {'font-size': 12}}]}
    box = {'kind': 'rect', 'bounds': {'x': 10, 'y': 10, 'width': 80, 'height': 40}, 'paint': {'fill': '#fff'}}
    piece, = painter.draw_pieces({'items': [{'target': 't', 'layer': 'content', 'primitives': [box, words]}]}, 'k')
    assert piece['shape'] == (10, 10, 90, 50) and max(e[2] for e in piece['extents']) > 500
    from pgadmin.cdeadmin.workspace import new_diagram
    held = new_diagram.snapshot('chart.radar@1', 'Small')
    scene = compile_studio_scene(held['files'][held['entry']])
    assert scene['summary']['item_count'] == len({w['target'] for w in scene['widgets'] if w['target'] and w['layer'] == 'content'}) > 0
