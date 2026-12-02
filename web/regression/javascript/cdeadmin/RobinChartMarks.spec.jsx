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

describe('BI table grid', () => {
  function gridScene(rows, settings, headers = ['technician', 'priority']) {
    const scene = sceneWith('bar', []);
    scene.loaded_tiles['0:0'].widgets = [{id: 'g1', widget_kind: 'data_grid', title: 'Work orders', headers, rows, settings, x: 20, y: 20, width: 480, height: 300}];
    return scene;
  }
  function showGrid(rows, settings, props = {}) {
    const scene = gridScene(rows, settings);
    return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} {...props} />);
  }
  const ROWS2 = [['Ada', 7], ['Grace', 12], ['Katherine', 1234.5]];
  const texts = (container) => [...container.querySelectorAll('text')].map((t) => t.textContent);

  it('draws a plain grid as it always did', () => {
    const {container} = showGrid(ROWS2, undefined);
    expect(texts(container)).toEqual(expect.arrayContaining(['technician', 'priority', 'Ada', '7', 'Grace', '12']));
    expect(container.querySelectorAll('rect[rx="3"]').length).toBe(0);
  });

  it('colours the cells it is told to, with a text colour that stays readable', () => {
    const {container} = showGrid(ROWS2, {cell_fills: [[null, '#fde68a'], [null, '#7f1d1d'], [null, null]]});
    const filled = [...container.querySelectorAll('rect[rx="3"]')].map((r) => r.getAttribute('fill'));
    expect(filled).toEqual(['#fde68a', '#7f1d1d']);
    const white = [...container.querySelectorAll('text')].filter((t) => t.getAttribute('fill') === '#ffffff').map((t) => t.textContent);
    const dark = [...container.querySelectorAll('text')].filter((t) => t.getAttribute('fill') === '#0f172a').map((t) => t.textContent);
    expect(white).toEqual(['12']);                                                       // on the dark red
    expect(dark).toEqual(['7']);                                                         // on the light yellow
  });

  it('ignores a fill that is not a plain hex colour', () => {
    const {container} = showGrid(ROWS2, {cell_fills: [[null, 'url(#x)'], ['red', 'javascript:1'], [null, null]]});
    expect(container.querySelectorAll('rect[rx="3"]').length).toBe(0);
  });

  it('writes the numeric cells with the number format, and text cells untouched', () => {
    const {container} = showGrid(ROWS2, {number_format: {decimals: 1, prefix: '$'}});
    expect(texts(container)).toEqual(expect.arrayContaining(['$7.0', '$12.0', '$1,234.5', 'Ada']));
  });

  it('has rows that report a click and dim the others, only when the host asks', () => {
    const plain = showGrid(ROWS2, undefined);
    expect(plain.container.querySelectorAll('[data-mark-label]').length).toBe(0);
    const picked = [];
    const {container} = showGrid(ROWS2, undefined, {onSelectMark: (m) => picked.push(m), selectedMark: 'Grace'});
    fireEvent.click(container.querySelector('[data-mark-label="Ada"]'));
    expect(picked).toEqual([{widgetId: 'g1', label: 'Ada', value: 7, index: 0}]);
    expect(container.querySelector('[data-mark-label="Grace"]').getAttribute('opacity')).toBe('1');
    expect(container.querySelector('[data-mark-label="Ada"]').getAttribute('opacity')).toBe('0.35');
  });
});

describe('BI chart axis titles', () => {
  const show = (chartType, settings) => {
    const scene = sceneWith(chartType, [['a', 1], ['b', 2]]);
    const w = scene.loaded_tiles['0:0'].widgets.find((x) => x.chart_type) || scene.loaded_tiles['0:0'].widgets[0];
    w.settings = settings;
    return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} />);
  };
  it('writes the titles under and beside a bar chart', () => {
    const {container} = show('bar', {x_title: 'Technician', y_title: 'Orders'});
    expect(container.querySelector('[data-axis-title="x"]').textContent).toBe('Technician');
    expect(container.querySelector('[data-axis-title="y"]').getAttribute('transform')).toMatch(/^rotate\(-90/);
  });
  it('draws none when not set, and none on a pie', () => {
    expect(show('bar', {}).container.querySelectorAll('[data-axis-title]').length).toBe(0);
    expect(show('pie', {x_title: 'x'}).container.querySelectorAll('[data-axis-title]').length).toBe(0);
  });
});

describe('BI chart scale and goal', () => {
  const heights = (settings) => {
    const scene = sceneWith('bar', [['a', 10], ['b', 20]]);
    const w = scene.loaded_tiles['0:0'].widgets.find((x) => x.chart_type) || scene.loaded_tiles['0:0'].widgets[0];
    w.settings = settings;
    const {container} = render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} onSelectMark={() => {}} />);
    return {container, h: [...container.querySelectorAll('[data-mark-label] rect')].map((r) => Number(r.getAttribute('height')))};
  };
  it('scales bars to the chosen highest value and draws a goal line', () => {
    const auto = heights({}).h;
    const fixed = heights({y_max: 40, goal: {value: 30, label: 'Target'}});
    expect(fixed.h[1]).toBeLessThan(auto[1]);
    expect(fixed.h[1] / fixed.h[0]).toBeCloseTo(2, 0);
    expect(fixed.container.querySelector('[data-goal]').textContent).toBe('Target');
    expect(heights({}).container.querySelector('[data-goal]')).toBeNull();
  });
  it('lets a raised minimum shorten the bars', () => {
    expect(heights({y_min: 10}).h[0]).toBe(4);              // the smallest bar is at the floor
  });
});

describe('BI chart series', () => {
  const SERIES = {names: ['open', 'closed'], categories: ['Ada', 'Grace'], values: [[3, 1], [1, 3]], additive: true};
  const draw = (chartType, settings, extra = {}) => {
    const scene = sceneWith(chartType, [['Ada', 4], ['Grace', 4]]);
    const w = scene.loaded_tiles['0:0'].widgets.find((x) => x.chart_type) || scene.loaded_tiles['0:0'].widgets[0];
    w.settings = {series: SERIES, ...settings};
    return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} onSelectMark={() => {}} {...extra} />);
  };
  const rects = (c, label) => [...c.querySelectorAll(`[data-mark-label="${label}"] rect`)].map((r) => Number(r.getAttribute('height')));
  it('stacks the series of a category into one bar with a legend', () => {
    const {container} = draw('bar', {});
    const [a, b] = rects(container, 'Ada');
    expect(a / b).toBeCloseTo(3, 1);
    expect([...container.querySelectorAll('[data-legend]')].map((g) => g.getAttribute('data-legend'))).toEqual(['open', 'closed']);
  });
  it('stacks to 100% so both categories are equally tall', () => {
    const {container} = draw('bar', {stack: 'percent'});
    const total = (l) => rects(container, l).reduce((t, h) => t + h, 0);
    expect(total('Ada')).toBeCloseTo(total('Grace'), 3);
  });
  it('places series side by side when grouped, and hides the legend when told', () => {
    const {container} = draw('bar', {stack: 'grouped', legend: false});
    const xs = [...container.querySelectorAll('[data-mark-label="Ada"] rect')].map((r) => Number(r.getAttribute('x')));
    expect(xs[1]).toBeGreaterThan(xs[0]);
    expect(container.querySelectorAll('[data-legend]').length).toBe(0);
  });
  it('draws one line per series and keeps rows clickable by category', () => {
    const picked = [];
    const {container} = draw('line', {}, {onSelectMark: (m) => picked.push(m)});
    expect(container.querySelectorAll('path[stroke]').length).toBeGreaterThanOrEqual(2);
    fireEvent.click(container.querySelector('[data-mark-label="Grace"]'));
    expect(picked[0]).toMatchObject({label: 'Grace', value: 4});
  });
  it('draws a pie from the totals as before', () => {
    expect(draw('pie', {}).container.querySelectorAll('[data-legend]').length).toBe(0);
  });
});

describe('BI card fit to its viewer', () => {
  const real = global.ResizeObserver;
  let fire;
  beforeEach(() => {
    global.ResizeObserver = class {
      constructor(cb) { fire = (rect) => cb([{contentRect: rect}]); }
      observe() {}
      unobserve() {}
      disconnect() {}
    };
  });
  afterEach(() => { global.ResizeObserver = real; });
  const zoomOf = (container) => Number(/scale\(([\d.]+)\)/.exec([...container.querySelectorAll('g[transform]')].map((g) => g.getAttribute('transform')).find((t) => /^translate\([^)]*\) scale\(/.test(t)))[1]);

  it('fits to the size the container reports, not to the default size it assumed before that', async () => {
    const {container} = show('bar');
    const before = zoomOf(container);                                  // the default 960 x 620 viewport: a 600 x 400 scene
    expect(before).toBeCloseTo(1.15, 2);
    const {act} = require('@testing-library/react');
    act(() => fire({width: 500, height: 300}));
    const after = zoomOf(container);
    expect(after).toBeCloseTo(Math.min((500 - 48) / 600, (300 - 48) / 400), 2);          // the whole card fits the short viewer
    expect(after).toBeLessThan(before);
  });
});

describe('BI card viewer minimum height', () => {
  beforeAll(() => { global.ResizeObserver = global.ResizeObserver || class { observe() {} unobserve() {} disconnect() {} }; });
  const render2 = (props) => {
    const scene = sceneWith('bar', ROWS);
    return render(<RobinTiledCanvas scene={scene} loadedTiles={scene.loaded_tiles} onRequestTiles={() => {}} {...props} />);
  };
  it('keeps 300px by default and lets a host with a box of its own take it away', () => {
    expect(render2({}).container.querySelector('[aria-label="DDN diagram"]').style.minHeight).toBe('300px');
    expect(render2({minHeight: 0}).container.querySelector('[aria-label="DDN diagram"]').style.minHeight).toMatch(/^0(px)?$/);
  });
});
