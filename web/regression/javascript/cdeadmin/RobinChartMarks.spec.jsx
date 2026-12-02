/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The marks of a BI chart card in the shared DDN viewer: clickable only when a host asks for it, dimmed when another mark is selected.

import React from 'react';
import {render, screen, fireEvent} from '@testing-library/react';
import {RobinTiledCanvas} from 'sources/cdeadmin_ui/integrations/ddn/RobinTiledCanvas';

function sceneWith(chartType, rows) {
  const bounds = {min_x: 0, min_y: 0, max_x: 600, max_y: 400, width: 600, height: 400};
  const tile = {tx: 0, ty: 0, coord: '0:0', tile_key: 't', bounds, nodes: [], edges: [], zones: [],
    widgets: [{id: 'w1', widget_kind: 'bi_card', card_type: 'question', chart_type: chartType, title: 'Orders', rows, x: 20, y: 20, width: 480, height: 300}]};
  return {ddn_sha256: 'x', view_id: 'v', profile: 'chart.basic@1', canvas_bounds: bounds, tile_size: 1024, views: [], summary: {widget_count: 1},
    diagnostics: [], minimap: [], tile_index: [{tx: 0, ty: 0, coord: '0:0', tile_key: 't', bounds, node_count: 0, edge_count: 0}], loaded_tiles: {'0:0': tile}};
}

const ROWS = [['open', 3], ['closed', 5], ['scheduled', 2]];

function show(chartType, props = {}) {
  const scene = sceneWith(chartType, ROWS);
  return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} {...props} />);
}

describe('BI chart card marks', () => {
  beforeAll(() => {
    global.ResizeObserver = global.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} };
  });

  it('are plain graphics when the host does not ask for clicks', () => {
    const {container} = show('bar');
    expect(container.querySelectorAll('[data-mark-label]')).toHaveLength(0);
  });

  it.each(['bar', 'pie', 'line', 'table'])('report a click on a %s mark with its label and value', (chart) => {
    const picked = [];
    const {container} = show(chart, {onSelectMark: (m) => picked.push(m)});
    const marks = container.querySelectorAll('[data-mark-label]');
    expect(marks.length).toBeGreaterThanOrEqual(3);
    fireEvent.click(container.querySelector('[data-mark-label="closed"]'));
    expect(picked).toEqual([{widgetId: 'w1', label: 'closed', value: 5, index: 1}]);
  });

  it('can be chosen with the keyboard', () => {
    const picked = [];
    const {container} = show('bar', {onSelectMark: (m) => picked.push(m.label)});
    fireEvent.keyDown(container.querySelector('[data-mark-label="open"]'), {key: 'Enter'});
    fireEvent.keyDown(container.querySelector('[data-mark-label="scheduled"]'), {key: ' '});
    expect(picked).toEqual(['open', 'scheduled']);
  });

  it('dims the marks other than the selected one', () => {
    const {container} = show('bar', {onSelectMark: () => {}, selectedMark: 'closed'});
    const opacity = (label) => container.querySelector(`[data-mark-label="${label}"]`).getAttribute('opacity');
    expect(opacity('closed')).toBe('1');
    expect(opacity('open')).toBe('0.35');
    expect(container.querySelector('[data-mark-label="closed"]').getAttribute('aria-pressed')).toBe('true');
  });
});

describe('BI chart card settings', () => {
  function withSettings(settings, rows = [['open', 1500], ['closed', 5]], chart = 'bar') {
    const scene = sceneWith(chart, rows);
    scene.loaded_tiles['0:0'].widgets[0].settings = settings;
    return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} />);
  }
  const texts = (container) => [...container.querySelectorAll('text')].map((t) => t.textContent);

  it('draws as it always did when the card has no settings', () => {
    const {container} = withSettings(undefined);
    expect(texts(container)).toEqual(expect.arrayContaining(['1.5k', '5']));
    expect(container.querySelectorAll('rect[fill="#ffffff"]').length).toBeGreaterThan(0);
  });

  it('writes the values with the chosen number format', () => {
    const {container} = withSettings({number_format: {decimals: 1, suffix: ' wo'}}, [['open', 12], ['closed', 5]]);
    expect(texts(container)).toEqual(expect.arrayContaining(['12.0 wo', '5.0 wo']));
  });

  it('hides the value labels when asked and keeps the category labels', () => {
    const {container} = withSettings({show_values: false});
    expect(texts(container)).not.toContain('1.5k');
    expect(texts(container)).toEqual(expect.arrayContaining(['open', 'closed']));
  });

  it('paints every bar in the chosen colour, and ignores a colour that is not a hex colour', () => {
    const {container} = withSettings({color: '#112233'});
    const fills = [...container.querySelectorAll('rect[rx="4"]')].map((r) => r.getAttribute('fill'));
    expect(fills.length).toBe(2);
    expect(new Set(fills)).toEqual(new Set(['#112233']));
    const bad = withSettings({color: 'url(#evil)'});
    const badFills = [...bad.container.querySelectorAll('rect[rx="4"]')].map((r) => r.getAttribute('fill'));
    expect(badFills.some((f) => String(f).includes('evil'))).toBe(false);
  });

  it('writes a headline number with the chosen format', () => {
    const {container} = withSettings({number_format: {prefix: '$', decimals: 0}}, [['total', 4210]], 'kpi');
    expect(texts(container)).toContain('$4,210');
  });
});
