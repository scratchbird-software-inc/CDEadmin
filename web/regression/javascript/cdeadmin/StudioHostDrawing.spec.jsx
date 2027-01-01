/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// A drawing from the host renderer (a `drawing` widget) is shown and exported as given, in the shared SBN viewer.

import {render} from '@testing-library/react';
import {StudioTiledCanvas} from 'sources/cdeadmin_ui/integrations/ddn/StudioTiledCanvas';
import {keepTiles} from 'sources/cdeadmin_ui/integrations/ddn/DDNViewerSurface';

const MARKUP = '<rect x="0" y="0" width="300" height="200" fill="#ffffff"/><text x="10" y="20">Outcome</text>';

function sceneWithDrawing() {
  const bounds = {min_x: 0, min_y: 0, max_x: 300, max_y: 200, width: 300, height: 200};
  const tile = {tx: 0, ty: 0, coord: '0:0', tile_key: 't', bounds, nodes: [], edges: [], zones: [],
    widgets: [{id: 'host-drawing', widget_kind: 'drawing', title: '', x: 0, y: 0, width: 300, height: 200, markup: MARKUP}]};
  return {ddn_sha256: 'x', view_id: 'v', profile: 'ost.tree@1', canvas_bounds: bounds, tile_size: 1024, views: [], summary: {widget_count: 1},
    diagnostics: [], minimap: [], tile_index: [{tx: 0, ty: 0, coord: '0:0', tile_key: 't', bounds, node_count: 0, edge_count: 0}], loaded_tiles: {'0:0': tile}};
}

describe('host drawing widget', () => {
  beforeAll(() => {
    global.ResizeObserver = global.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} };
  });

  it('is drawn in the viewer', () => {
    const scene = sceneWithDrawing();
    const {container} = render(<StudioTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} />);
    const drawing = container.querySelector('[data-cdeadmin-host-drawing]');
    expect(drawing).not.toBeNull();
    expect(drawing.textContent).toContain('Outcome');
  });
});

describe('the memory setting of the browser', () => {
  const tile = (bytes) => ({nodes: [], edges: [], widgets: [{markup: 'x'.repeat(bytes)}]});

  it('lets go of the oldest tiles that are not in view when the setting is passed', () => {
    const held = {'0:0': tile(60000), '1:0': tile(60000)};
    expect(Object.keys(keepTiles(held, {'2:0': tile(60000)}, ['0:0', '2:0'], 1))).toEqual(['0:0', '2:0']);
    expect(Object.keys(keepTiles(held, {'2:0': tile(60000)}, ['2:0'], 100))).toEqual(['0:0', '1:0', '2:0']);
  });
});
