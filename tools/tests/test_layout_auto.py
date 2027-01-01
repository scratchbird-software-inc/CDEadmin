"""``layout algorithm auto``: in layers when the view has connectors, in a grid when it has none (rendering-layout.md, section 2)."""

import pytest

from pgadmin.cdeadmin.ddn_render import short_form
from pgadmin.cdeadmin.ddn_render.scene import build_scene


@pytest.mark.parametrize('connected,used', [(True, 'layered'), (False, 'grid')])
def test_auto_places_an_entity_diagram_by_its_connectors(connected, used):
    source = ('version sbnd_v1.00\n' + ''.join(f'element "{name}" as "entity"\n    with\n        id "{name}"\n' for name in ('a', 'b')) +
              ('relation "r" as "foreign_key"\n    with\n        id "r"\n        endpoints\n            item\n                definition\n                    id "a"\n'
               '            item\n                definition\n                    id "b"\n' if connected else '') +
              'view "v" as "erd.crowfoot@1"\n    with\n        id "v"\n        layout\n            algorithm "auto"\n    use "a"\n    use "b"\n' + ('    use "r"\n' if connected else ''))
    found = [d['algorithm'] for d in build_scene(short_form.expanded(source), 'v')['diagnostics'] if d.get('code') == 'layout-computed']
    assert found == [used]
