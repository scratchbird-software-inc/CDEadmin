/////////////////////////////////////////////////////////////
//
// ScratchBird Studio — Composed TiB three-tone icons
//
// Copyright (C) 2026, The ScratchBird Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Icons for the planned tabbed icon bars (docs/UI_*_SCREENS.md and the visual
// specification). Each icon is a recipe: a motif (what it is about) drawn in the
// three-tone 24x24 style, optionally with a badge (what is done to it) at the
// lower right, as the operation icons do. Recipes are data, so the catalog grows
// by a few dozen bytes per icon, not by raw SVG. Keys are the slug of the label.
// A designer may replace any recipe with a hand-drawn spec in
// tibThreeToneCatalog.jsx; a hand-drawn key always wins.

const TINT = 'var(--tib-tint, #C7E7FF)';
const SEC = 'var(--tib-secondary, #238BE8)';
const ACC = 'var(--tib-accent, #079E91)';
const ACC_TINT = 'var(--tib-accent-tint, #B8EEE5)';
const SURF = 'var(--tib-surface-tint, #EAF5FF)';

const n = (v) => String(v);
const tint = (d) => ['path', {d, fill: TINT, fillOpacity: '0.42'}];
const p = (d, stroke) => ['path', stroke ? {d, stroke} : {d}];
const c = (cx, cy, r, o = {}) => ['circle', {cx: n(cx), cy: n(cy), r: n(r), ...o}];
const l = (x1, y1, x2, y2, stroke) => ['line', stroke ? {x1: n(x1), y1: n(y1), x2: n(x2), y2: n(y2), stroke} : {x1: n(x1), y1: n(y1), x2: n(x2), y2: n(y2)}];
const rect = (x, y, w, h, rx = 0, o = {}) => ['rect', {x: n(x), y: n(y), width: n(w), height: n(h), rx: n(rx), ...o}];
const text = (s, size = 7.5, x = 12, y = 15, fill = SEC) => ['text', {x: n(x), y: n(y), textAnchor: 'middle', fontSize: n(size), fontWeight: '700', fontFamily: 'Arial, Helvetica, sans-serif', stroke: 'none', fill}, [s]];

const PAGE = () => [tint('M6 3.5 H14 L19 8.5 V20 H6 Z'), p('M14 3.5 V8.5 H19')];
const BOX = (x, y, w, h, rx = 1.5) => rect(x, y, w, h, rx, {fill: TINT, fillOpacity: '0.42'});

// ---------------------------------------------------------------- motifs
// Each returns nodes inside the 24x24 box. Motifs taking an argument are written 'name:arg'.
const MOTIFS = {
  // documents and files
  doc: () => PAGE(),
  doc_lines: () => [...PAGE(), l(9, 12, 16, 12, SEC), l(9, 15, 16, 15, SEC), l(9, 18, 13, 18, SEC)],
  fmt: (t) => [...PAGE(), text(t, t.length > 3 ? 5.6 : 6.6, 12.5, 16.2)],
  doc_code: () => [...PAGE(), p('M10.5 12 L8.5 14.2 L10.5 16.4', ACC), p('M14 12 L16 14.2 L14 16.4', ACC)],
  doc_image: () => [...PAGE(), c(10.5, 13, 1.1, {stroke: ACC}), p('M8 18.5 L11.5 15 L13.5 17 L15 15.5 L17 18.5', SEC)],
  sheet: () => [...PAGE(), l(8, 13, 17, 13, SEC), l(8, 16.5, 17, 16.5, SEC), l(12, 11, 12, 19, SEC)],
  book: () => [tint('M4.5 5 H11 C11.8 5 12 5.5 12 6 V19.5 C12 19 11.5 18.5 11 18.5 H4.5 Z'), tint('M19.5 5 H13 C12.2 5 12 5.5 12 6 V19.5 C12 19 12.5 18.5 13 18.5 H19.5 Z'), l(6.5, 9, 10, 9, SEC), l(14, 9, 17.5, 9, SEC)],
  folder: () => [tint('M3 6.5 H9.5 L11.5 8.5 H21 V19 H3 Z'), l(3, 11.5, 21, 11.5, SEC)],
  note: () => [tint('M4 4 H20 V15 L15 20 H4 Z'), p('M15 20 V15 H20', ACC), l(7, 8.5, 16.5, 8.5, SEC), l(7, 12, 13, 12, SEC)],
  // data and structure
  table: () => [BOX(3, 5, 18, 14, 2), l(3, 10, 21, 10, SEC), l(3, 14.5, 21, 14.5, SEC), l(9, 5, 9, 19, SEC)],
  grid: () => [BOX(3.5, 3.5, 17, 17, 2), l(9.2, 3.5, 9.2, 20.5, SEC), l(14.8, 3.5, 14.8, 20.5, SEC), l(3.5, 9.2, 20.5, 9.2, SEC), l(3.5, 14.8, 20.5, 14.8, SEC)],
  db: () => [tint('M4 6 C4 2.3 20 2.3 20 6 V18 C20 21.7 4 21.7 4 18 Z'), p('M4 6 C4 9.7 20 9.7 20 6 M4 12 C4 15.7 20 15.7 20 12', SEC)],
  server: () => [BOX(3.5, 4, 17, 6, 1.5), BOX(3.5, 13, 17, 6, 1.5), c(7, 7, 0.9, {stroke: ACC}), c(7, 16, 0.9, {stroke: ACC}), l(12, 7, 17, 7, SEC), l(12, 16, 17, 16, SEC)],
  rack: () => [BOX(5, 3, 14, 18, 1.5), l(5, 9, 19, 9, SEC), l(5, 15, 19, 15, SEC), c(8, 6, 0.8, {stroke: ACC}), c(8, 12, 0.8, {stroke: ACC}), c(8, 18, 0.8, {stroke: ACC})],
  cloud: () => [tint('M7 18 C4 18 3 14.5 5.5 13 C5.5 9 10.5 7.5 12.5 10.5 C15 8.5 19 10.5 18.5 14 C21 14.5 21 18 18 18 Z')],
  site: () => [tint('M4 20 V9 L12 4 L20 9 V20 Z'), rect(9.5, 13, 5, 7, 0.5, {stroke: SEC}), l(4, 20, 20, 20)],
  network: () => [c(12, 5.5, 2.3, {fill: TINT, fillOpacity: '0.42'}), c(5.5, 18, 2.3, {fill: TINT, fillOpacity: '0.42'}), c(18.5, 18, 2.3, {fill: TINT, fillOpacity: '0.42'}), l(12, 7.8, 6.5, 15.9, SEC), l(12, 7.8, 17.5, 15.9, SEC), l(7.8, 18, 16.2, 18, SEC)],
  tree: () => [BOX(8.5, 3, 7, 4.5), BOX(3, 16.5, 7, 4.5), BOX(14, 16.5, 7, 4.5), p('M12 7.5 V12 M6.5 16.5 V12 H17.5 V16.5', SEC)],
  layers: () => [tint('M12 3.5 L21 8 L12 12.5 L3 8 Z'), p('M3 12 L12 16.5 L21 12', SEC), p('M3 16 L12 20.5 L21 16', ACC)],
  cube: () => [tint('M12 3 L20 7.5 V16.5 L12 21 L4 16.5 V7.5 Z'), p('M4 7.5 L12 12 L20 7.5 M12 12 V21', SEC)],
  cable: () => [p('M4 8 H9 C13 8 11 16 15 16 H20', SEC), rect(2.5, 6.5, 3, 3, 0.8, {fill: TINT, fillOpacity: '0.6'}), rect(18.5, 14.5, 3, 3, 0.8, {fill: TINT, fillOpacity: '0.6'})],
  plug: () => [tint('M8 3 V8 M16 3 V8 M6 8 H18 V12 C18 15.5 15.5 17 12 17 C8.5 17 6 15.5 6 12 Z'), l(12, 17, 12, 21, ACC)],
  bolt: () => [tint('M13 3 L5.5 13.5 H11 L10 21 L18.5 10 H13 Z')],
  // people and security
  user: () => [c(12, 8, 3.6, {fill: TINT, fillOpacity: '0.42'}), tint('M4.5 20 C4.5 14.5 19.5 14.5 19.5 20 Z')],
  users: () => [c(9, 8.5, 3, {fill: TINT, fillOpacity: '0.42'}), tint('M3 19.5 C3 14.5 15 14.5 15 19.5 Z'), c(17, 9, 2.4, {stroke: SEC}), p('M16.5 14 C20 14 21.5 16.5 21.5 19', SEC)],
  key: () => [c(8, 12, 4, {fill: TINT, fillOpacity: '0.42'}), l(12, 12, 21, 12, ACC), l(18, 12, 18, 15.5, ACC), l(15, 12, 15, 14.5, ACC)],
  lock: () => [BOX(5.5, 10.5, 13, 10, 2), p('M8.5 10.5 V8 C8.5 3.5 15.5 3.5 15.5 8 V10.5', SEC), c(12, 15.5, 1.3, {stroke: ACC})],
  shield: () => [tint('M12 3 L20 6 V12 C20 16.5 16.5 19.8 12 21 C7.5 19.8 4 16.5 4 12 V6 Z'), p('M8.5 12 L11 14.5 L15.5 9.5', ACC)],
  vault: () => [BOX(3.5, 4.5, 17, 15, 2), c(12, 12, 3.6, {stroke: SEC}), l(12, 12, 14, 10, ACC), l(6, 19.5, 6, 21), l(18, 19.5, 18, 21)],
  cert: () => [BOX(3.5, 4, 17, 12, 1.5), l(7, 8.5, 14, 8.5, SEC), l(7, 11.5, 11, 11.5, SEC), c(16.5, 14.5, 2.2, {stroke: ACC}), p('M15.4 16.4 L14.8 20 L16.5 19 L18.2 20 L17.6 16.4', ACC)],
  terminal: () => [BOX(3, 4.5, 18, 15, 2), p('M7 10 L10 12.5 L7 15', ACC), l(12, 15.5, 16.5, 15.5, SEC)],
  // time
  calendar: () => [BOX(3.5, 5, 17, 15, 2), l(3.5, 10, 20.5, 10, SEC), l(8, 3, 8, 7), l(16, 3, 16, 7)],
  clock: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.42'}), p('M12 7 V12 L15.5 14', ACC)],
  timer: () => [c(12, 13.5, 7, {fill: TINT, fillOpacity: '0.42'}), l(12, 13.5, 14.5, 10.5, ACC), l(10, 3.5, 14, 3.5), l(12, 3.5, 12, 6.5), l(18, 7, 19.5, 5.5, SEC)],
  hourglass: () => [p('M6.5 3.5 H17.5 M6.5 20.5 H17.5'), tint('M7.5 3.5 C7.5 9 12 10.5 12 12 C12 13.5 7.5 15 7.5 20.5 H16.5 C16.5 15 12 13.5 12 12 C12 10.5 16.5 9 16.5 3.5 Z')],
  recur: () => [c(12, 12, 7.5, {fill: TINT, fillOpacity: '0.3'}), p('M12 7.5 V12 L14.5 13.5', ACC), p('M19 5 V8.5 H15.5', SEC)],
  // alerts and messages
  bell: () => [tint('M6 17 V11 C6 6 18 6 18 11 V17 L19.5 18.5 H4.5 Z'), p('M10 21 H14', ACC)],
  mail: () => [BOX(3, 5.5, 18, 13, 2), p('M3.5 7 L12 13 L20.5 7', SEC)],
  chat: () => [tint('M4 5 H20 V16 H11 L7 20 V16 H4 Z'), l(8, 9, 16, 9, SEC), l(8, 12, 13, 12, SEC)],
  warn: () => [tint('M12 3.5 L21.5 20 H2.5 Z'), l(12, 9.5, 12, 14.5, ACC), c(12, 17.2, 0.5, {stroke: ACC})],
  siren: () => [tint('M7 17 V12 C7 5.5 17 5.5 17 12 V17 Z'), l(5, 17, 19, 17), l(5, 20.5, 19, 20.5, SEC), l(12, 2.5, 12, 4.5, ACC)],
  flag: () => [l(5, 3.5, 5, 21), tint('M5 4.5 H18 L15 9 L18 13.5 H5')],
  milestone: () => [l(5, 3.5, 5, 21), tint('M5 6 H14 L18.5 10 L14 14 H5 Z')],
  tag: () => [tint('M3 12.5 V4 H11.5 L21 13.5 L13.5 21 Z'), c(8, 9, 1.6, {stroke: ACC})],
  ticket: () => [tint('M3.5 6.5 H20.5 V10 C18.8 10 18.8 14 20.5 14 V17.5 H3.5 V14 C5.2 14 5.2 10 3.5 10 Z'), l(14, 7, 14, 17, SEC )],
  pin: () => [tint('M12 21 C8 16.5 5.5 13.5 5.5 10 C5.5 5 18.5 5 18.5 10 C18.5 13.5 16 16.5 12 21 Z'), c(12, 10, 2.2, {stroke: ACC})],
  map: () => [tint('M3 6 L9 4 L15 6 L21 4 V18 L15 20 L9 18 L3 20 Z'), l(9, 4, 9, 18, SEC), l(15, 6, 15, 20, SEC)],
  // actions as nouns
  gear: () => [c(12, 12, 3, {stroke: ACC}), p('M12 3 V5.5 M12 18.5 V21 M3 12 H5.5 M18.5 12 H21 M5.6 5.6 L7.4 7.4 M16.6 16.6 L18.4 18.4 M5.6 18.4 L7.4 16.6 M16.6 7.4 L18.4 5.6', SEC), c(12, 12, 6.2, {fill: TINT, fillOpacity: '0.3'})],
  search: () => [c(10.5, 10.5, 6, {fill: TINT, fillOpacity: '0.42'}), l(15, 15, 20.5, 20.5, ACC)],
  filter: () => [tint('M3.5 4.5 H20.5 L14 12.5 V19.5 L10 17.5 V12.5 Z')],
  link: () => [p('M10 14 L14 10'), p('M9.5 8.5 L11 7 C12.5 5.5 15 5.5 16.5 7 C18 8.5 18 11 16.5 12.5 L15 14', SEC), p('M14.5 15.5 L13 17 C11.5 18.5 9 18.5 7.5 17 C6 15.5 6 13 7.5 11.5 L9 10', SEC)],
  attach: () => [p('M16.5 8.5 L9 16 C7.5 17.5 5.5 15.5 7 14 L14.5 6.5 C17 4 20.5 7.5 18 10 L10.5 17.5 C8 20 4 16 6.5 13.5', ACC)],
  copy: () => [BOX(8.5, 8.5, 11.5, 12), p('M15.5 8.5 V5.5 C15.5 4.8 15 4 14 4 H5.5 C4.8 4 4 4.5 4 5.5 V15 C4 15.7 4.5 16.5 5.5 16.5 H8.5', SEC)],
  trash: () => [tint('M6 7 H18 L17 20.5 H7 Z'), l(4.5, 7, 19.5, 7), p('M9.5 7 V4.5 H14.5 V7'), l(10, 11, 10, 17, SEC), l(14, 11, 14, 17, SEC)],
  undo: () => [p('M8.5 7.5 L4.5 11.5 L8.5 15.5'), p('M4.5 11.5 H14 C18 11.5 19.5 14 19.5 17', SEC)],
  eye: () => [tint('M2.5 12 C6 5.5 18 5.5 21.5 12 C18 18.5 6 18.5 2.5 12 Z'), c(12, 12, 2.8, {stroke: ACC})],
  camera: () => [tint('M3.5 8 H7.5 L9 5.5 H15 L16.5 8 H20.5 V19 H3.5 Z'), c(12, 13, 3.4, {stroke: ACC})],
  mic: () => [rect(9, 3.5, 6, 10.5, 3, {fill: TINT, fillOpacity: '0.42'}), p('M5.5 11.5 C5.5 18 18.5 18 18.5 11.5', SEC), l(12, 17, 12, 20.5, ACC)],
  printer: () => [tint('M7 3.5 H17 V8 H7 Z'), BOX(3.5, 8, 17, 8), rect(7, 13.5, 10, 7, 0.5, {stroke: SEC}), c(17.5, 10.5, 0.6, {stroke: ACC})],
  qr: () => [rect(4, 4, 6, 6, 1, {stroke: SEC}), rect(14, 4, 6, 6, 1, {stroke: SEC}), rect(4, 14, 6, 6, 1, {stroke: SEC}), rect(6, 6, 2, 2, 0, {fill: ACC, stroke: 'none'}), rect(16, 6, 2, 2, 0, {fill: ACC, stroke: 'none'}), rect(6, 16, 2, 2, 0, {fill: ACC, stroke: 'none'}), l(14, 15, 14, 20, ACC), l(17, 14, 20, 14, ACC), l(17, 17, 20, 17, ACC), l(20, 20, 17, 20, ACC)],
  barcode: () => [l(4.5, 5, 4.5, 19), l(7.5, 5, 7.5, 19, SEC), l(10, 5, 10, 19), l(13.5, 5, 13.5, 19, SEC), l(16, 5, 16, 19), l(19.5, 5, 19.5, 19, SEC)],
  // text and layout
  t_text: () => [l(5, 5, 19, 5), l(12, 5, 12, 19, ACC), l(9.5, 19, 14.5, 19, SEC)],
  heading: () => [text('H', 15, 12, 18.5, ACC), l(4, 4, 20, 4, SEC)],
  paragraph: () => [l(5, 6, 19, 6, SEC), l(5, 10, 19, 10), l(5, 14, 19, 14, SEC), l(5, 18, 13, 18)],
  bold: () => [text('B', 17, 12, 18.5, ACC)],
  italic: () => [text('I', 17, 12, 18.5, ACC)],
  list: () => [c(5.5, 7, 1.2, {stroke: ACC}), l(9, 7, 20, 7), c(5.5, 12, 1.2, {stroke: ACC}), l(9, 12, 20, 12, SEC), c(5.5, 17, 1.2, {stroke: ACC}), l(9, 17, 20, 17)],
  quote: () => [text('“', 22, 9, 20, ACC), l(13, 9, 20, 9, SEC), l(13, 13, 20, 13), l(13, 17, 18, 17, SEC)],
  toc: () => [l(5, 6, 19, 6), l(8, 10, 19, 10, SEC), l(8, 14, 19, 14, SEC), l(5, 18, 19, 18), c(5.5, 10, 0.5, {stroke: ACC}), c(5.5, 14, 0.5, {stroke: ACC})],
  footnote: () => [l(5, 6, 19, 6, SEC), l(5, 10, 19, 10, SEC), l(5, 16.5, 11, 16.5), text('1', 5, 5, 19, ACC), l(7.5, 19, 13, 19, ACC)],
  divider: () => [l(3, 12, 21, 12, ACC), l(6, 6, 18, 6, SEC), l(6, 18, 18, 18, SEC)],
  spacer: () => [l(6, 4.5, 18, 4.5), l(6, 19.5, 18, 19.5), l(12, 7.5, 12, 16.5, ACC), p('M9.5 10 L12 7.5 L14.5 10 M9.5 14 L12 16.5 L14.5 14', ACC)],
  frame: () => [rect(4, 4, 16, 16, 1.5, {strokeDasharray: '2.4 2', fill: TINT, fillOpacity: '0.3'}), l(8, 9, 16, 9, SEC), l(8, 12.5, 16, 12.5, SEC)],
  cols: () => [BOX(3.5, 4.5, 7.5, 15), BOX(13, 4.5, 7.5, 15), l(5.5, 9, 9, 9, SEC), l(15, 9, 18.5, 9, SEC)],
  pagebreak: () => [tint('M6 3.5 H18 V9 H6 Z'), tint('M6 15 H18 V20.5 H6 Z'), l(3, 12, 21, 12, ACC ), p('M3 12 H21', ACC)],
  indent: () => [l(4, 5, 20, 5), l(10, 9.5, 20, 9.5, SEC), l(10, 14, 20, 14, SEC), l(4, 18.5, 20, 18.5), p('M4 9 L7.5 11.7 L4 14.4', ACC)],
  align: () => [l(4, 4, 4, 20, ACC), BOX(6.5, 6, 11, 4, 1), BOX(6.5, 13.5, 7, 4, 1)],
  distribute: () => [l(4, 4, 20, 4, ACC), l(4, 20, 20, 20, ACC), BOX(7, 8, 10, 3, 1), BOX(7, 13, 10, 3, 1)],
  ruler: () => [BOX(3, 8, 18, 8, 1), l(7, 8, 7, 11.5, SEC), l(11, 8, 11, 12.5, SEC), l(15, 8, 15, 11.5, SEC), l(19, 8, 19, 12.5, SEC)],
  guides: () => [l(8, 3, 8, 21, ACC), l(3, 15, 21, 15, ACC), BOX(10.5, 5.5, 8, 6, 1)],
  snap: () => [l(3, 17, 21, 17, ACC), c(12, 17, 2.2, {fill: TINT, fillOpacity: '0.6'}), p('M12 5 V12', SEC), p('M9.5 9.5 L12 12.5 L14.5 9.5', SEC)],
  order: () => [BOX(3.5, 3.5, 11, 11), tint('M9.5 9.5 H20.5 V20.5 H9.5 Z'), p('M9.5 9.5 H20.5 V20.5 H9.5 Z', SEC)],
  group: () => [rect(3.5, 3.5, 17, 17, 2, {strokeDasharray: '2.4 2'}), BOX(7, 7, 5, 5, 1), BOX(12, 12, 5, 5, 1)],
  // look and feel
  font: () => [text('A', 17, 10, 18.5, ACC), text('a', 11, 18, 18.5, SEC)],
  size: () => [text('A', 12, 8, 17, ACC), p('M16 6 V18 M13.5 8.5 L16 6 L18.5 8.5 M13.5 15.5 L16 18 L18.5 15.5', SEC)],
  palette: () => [tint('M12 3.5 C6 3.5 3 8 3 12 C3 17.5 8 20.5 11 20.5 C13.5 20.5 13 18 14.5 17 C16.5 15.8 20.5 17 20.5 12 C20.5 7 16.5 3.5 12 3.5 Z'), c(8, 11, 1.2, {stroke: ACC}), c(12, 8, 1.2, {stroke: SEC}), c(16, 11, 1.2, {stroke: ACC})],
  bucket: () => [tint('M5 11 L11 5 L18 12 L12 18 Z'), p('M18.5 15 C18.5 15 20.5 17.5 20.5 18.8 C20.5 20 19.6 20.8 18.5 20.8 C17.4 20.8 16.5 20 16.5 18.8 C16.5 17.5 18.5 15 18.5 15 Z', ACC)],
  drop: () => [tint('M12 3.5 C12 3.5 5.5 11 5.5 14.8 C5.5 18.5 8.4 20.5 12 20.5 C15.6 20.5 18.5 18.5 18.5 14.8 C18.5 11 12 3.5 12 3.5 Z'), p('M9 15 C9 16.8 10.4 17.8 12 17.8', ACC)],
  shadow: () => [BOX(4, 4, 11, 11, 1.5), p('M17 8 V17 H8', SEC), p('M19.5 11 V19.5 H11', SEC)],
  gradient: () => [rect(4, 4, 16, 16, 2, {fill: TINT, fillOpacity: '0.15'}), rect(4, 4, 5, 16, 2, {fill: TINT, fillOpacity: '0.45', stroke: 'none'}), rect(9, 4, 5, 16, 0, {fill: TINT, fillOpacity: '0.3', stroke: 'none'}), rect(4, 4, 16, 16, 2)],
  corner: () => [p('M4 20 V12 C4 7.5 7.5 4 12 4 H20', SEC), p('M4 20 H20 V4', ACC )],
  border: () => [rect(4, 4, 16, 16, 1, {strokeWidth: '2.6'}), rect(8, 8, 8, 8, 0, {stroke: SEC})],
  shade: () => [rect(4, 4, 16, 16, 1.5), p('M4 12 L12 4 M4 18 L18 4 M8 20 L20 8 M14 20 L20 14', SEC)],
  sketch: () => [p('M4.5 18 C6 6 9 14 11 8 S16 17 19.5 6', ACC)],
  theme: () => [c(12, 12, 8, {fill: TINT, fillOpacity: '0.42'}), p('M12 4 A8 8 0 0 1 12 20 Z', SEC)],
  watermark: () => [BOX(4, 4, 16, 16, 1.5), p('M7 16 L17 8', ACC), text('ABC', 5, 12, 14, SEC)],
  letterhead: () => [...PAGE(), rect(8, 6, 4, 3, 0.5, {stroke: ACC}), l(8, 12, 17, 12, SEC)],
  // line and connector styles
  straight: () => [c(5, 18, 1.6, {fill: TINT, fillOpacity: '0.6'}), c(19, 6, 1.6, {fill: TINT, fillOpacity: '0.6'}), l(6.2, 16.8, 17.8, 7.2, ACC)],
  elbow: () => [c(5, 18, 1.6, {fill: TINT, fillOpacity: '0.6'}), c(19, 6, 1.6, {fill: TINT, fillOpacity: '0.6'}), p('M6.6 18 H12 V6 H17.4', ACC)],
  curved: () => [c(5, 18, 1.6, {fill: TINT, fillOpacity: '0.6'}), c(19, 6, 1.6, {fill: TINT, fillOpacity: '0.6'}), p('M6.6 18 C14 18 10 6 17.4 6', ACC)],
  arrow: () => [l(4, 12, 18, 12, ACC), p('M13.5 7.5 L18.5 12 L13.5 16.5', ACC)],
  arrows: () => [l(4, 8, 17, 8, ACC), p('M13 4.5 L17.5 8 L13 11.5', ACC), l(20, 16, 7, 16, SEC), p('M11 12.5 L6.5 16 L11 19.5', SEC)],
  jump: () => [p('M3 15 H8 C8 9.5 14 9.5 14 15 H21', ACC), l(11, 4, 11, 20, SEC)],
  linestyle: () => [l(4, 7, 20, 7, ACC), l(4, 12, 20, 12, SEC), p('M4 17 H7 M10 17 H14 M17 17 H20', ACC)],
  ports: () => [BOX(6, 6, 12, 12), c(6, 12, 1.6, {fill: SURF, stroke: ACC}), c(18, 12, 1.6, {fill: SURF, stroke: ACC}), c(12, 6, 1.6, {fill: SURF, stroke: ACC}), c(12, 18, 1.6, {fill: SURF, stroke: ACC})],
  // shapes
  box: () => [BOX(4, 6, 16, 12, 2)],
  ellipse: () => [['ellipse', {cx: '12', cy: '12', rx: '8.5', ry: '6', fill: TINT, fillOpacity: '0.42'}]],
  diamond: () => [tint('M12 3.5 L20.5 12 L12 20.5 L3.5 12 Z')],
  shapes: () => [BOX(3.5, 3.5, 9, 9, 1.5), c(16.5, 8, 4, {fill: TINT, fillOpacity: '0.42', stroke: SEC}), tint('M12 20.5 L7 12.5 H17 Z')],
  container: () => [rect(3.5, 3.5, 17, 17, 2, {fill: TINT, fillOpacity: '0.25'}), l(3.5, 8, 20.5, 8, SEC), BOX(7, 11, 4.5, 6, 1), BOX(13, 11, 4.5, 6, 1)],
  image: () => [BOX(3.5, 5, 17, 14, 2), c(8.5, 10, 1.6, {stroke: ACC}), p('M4 18 L10 12.5 L14 16 L16.5 13.5 L20 17', SEC)],
  logo: () => [rect(4, 4, 16, 16, 3, {fill: TINT, fillOpacity: '0.42'}), p('M8 15.5 L12 8 L16 15.5 Z', ACC)],
  icon: () => [c(12, 12, 8, {fill: TINT, fillOpacity: '0.3'}), p('M12 7 L13.5 10.5 L17 12 L13.5 13.5 L12 17 L10.5 13.5 L7 12 L10.5 10.5 Z', ACC)],
  star: () => [tint('M12 3.5 L14.6 9 L20.5 9.8 L16.2 13.9 L17.3 19.8 L12 17 L6.7 19.8 L7.8 13.9 L3.5 9.8 L9.4 9 Z')],
  // charts
  c_bar: () => [l(4, 3.5, 4, 20.5), l(4, 20.5, 21, 20.5), rect(5, 6, 10, 3, 0.5, {fill: TINT, fillOpacity: '0.6'}), rect(5, 11, 14, 3, 0.5, {stroke: ACC, fill: TINT, fillOpacity: '0.6'}), rect(5, 16, 7, 3, 0.5, {fill: TINT, fillOpacity: '0.6'})],
  c_column: () => [l(3.5, 20.5, 20.5, 20.5), rect(5, 12, 3.5, 8.5, 0.5, {fill: TINT, fillOpacity: '0.6'}), rect(10.2, 6, 3.5, 14.5, 0.5, {stroke: ACC, fill: TINT, fillOpacity: '0.6'}), rect(15.4, 9, 3.5, 11.5, 0.5, {fill: TINT, fillOpacity: '0.6'})],
  c_line: () => [l(4, 3.5, 4, 20.5), l(4, 20.5, 21, 20.5), p('M6 16 L10 11 L13.5 14 L19 6', ACC), c(10, 11, 0.9, {stroke: SEC}), c(13.5, 14, 0.9, {stroke: SEC})],
  c_area: () => [l(4, 20.5, 21, 20.5), tint('M4.5 17 L9 11 L13 14 L20 6 V20.5 H4.5 Z'), p('M4.5 17 L9 11 L13 14 L20 6', ACC)],
  c_pie: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.42'}), p('M12 12 V3.5 M12 12 L19.4 16.2', SEC), p('M12 3.5 A8.5 8.5 0 0 1 19.4 16.2 L12 12 Z', ACC)],
  c_donut: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.42'}), c(12, 12, 3.8, {fill: SURF}), p('M12 3.5 A8.5 8.5 0 0 1 19.4 16.2', ACC)],
  c_scatter: () => [l(4, 3.5, 4, 20.5), l(4, 20.5, 21, 20.5), c(8, 15, 1.2, {stroke: ACC}), c(11, 10, 1.2, {stroke: SEC}), c(14.5, 14, 1.2, {stroke: ACC}), c(17.5, 7.5, 1.2, {stroke: SEC}), c(9, 7, 1.2, {stroke: ACC})],
  c_bubble: () => [l(4, 20.5, 21, 20.5), c(8.5, 14, 3.5, {fill: TINT, fillOpacity: '0.5'}), c(15.5, 9, 4.5, {fill: TINT, fillOpacity: '0.5', stroke: ACC}), c(17.5, 17, 2, {fill: TINT, fillOpacity: '0.5'})],
  c_heat: () => [BOX(4, 4, 5, 5, 0.8), rect(10, 4, 5, 5, 0.8, {fill: ACC_TINT, fillOpacity: '0.9'}), BOX(16, 4, 4, 5, 0.8), rect(4, 10, 5, 5, 0.8, {fill: ACC_TINT, fillOpacity: '0.9'}), BOX(10, 10, 5, 5, 0.8), rect(16, 10, 4, 5, 0.8, {fill: ACC_TINT, fillOpacity: '0.5'}), BOX(4, 16, 5, 4, 0.8), BOX(10, 16, 5, 4, 0.8), rect(16, 16, 4, 4, 0.8, {fill: ACC_TINT, fillOpacity: '0.9'})],
  c_treemap: () => [BOX(3.5, 3.5, 10, 17, 1), BOX(13.5, 3.5, 7, 9, 1), rect(13.5, 12.5, 7, 8, 1, {fill: ACC_TINT, fillOpacity: '0.7'})],
  c_sunburst: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.3'}), c(12, 12, 5, {stroke: SEC}), c(12, 12, 1.8, {fill: ACC_TINT, fillOpacity: '0.9'}), p('M12 3.5 V7 M20.5 12 H17 M12 20.5 V17 M3.5 12 H7', SEC)],
  c_funnel: () => [tint('M3.5 5 H20.5 L14.5 12 V19 L9.5 17 V12 Z'), p('M6 8.5 H18', SEC)],
  c_radar: () => [tint('M12 3.5 L20 9.5 L17 19 H7 L4 9.5 Z'), p('M12 8 L16 11 L14.5 15.5 H9.5 L8 11 Z', ACC), l(12, 12, 12, 3.5, SEC)],
  c_gauge: () => [p('M4 17 C4 6 20 6 20 17', SEC), p('M4 17 C4 11 7 8 10 7', ACC), l(12, 17, 16, 10, ACC), c(12, 17, 1.4, {fill: TINT})],
  c_waterfall: () => [l(3.5, 20.5, 20.5, 20.5), rect(4.5, 5, 3.5, 15.5, 0.5, {fill: TINT, fillOpacity: '0.6'}), rect(9, 5, 3.5, 6, 0.5, {stroke: ACC, fill: ACC_TINT, fillOpacity: '0.6'}), rect(13.5, 8.5, 3.5, 5, 0.5, {stroke: ACC, fill: ACC_TINT, fillOpacity: '0.6'}), rect(17.8, 8.5, 2.7, 12, 0.5, {fill: TINT, fillOpacity: '0.6'})],
  c_sankey: () => [p('M4 6 H8 C13 6 11 16 16 16 H20', SEC), p('M4 11 H8 C13 11 11 6 16 6 H20', ACC), rect(3, 4.5, 2.4, 9, 0.5, {fill: TINT}), rect(18.6, 4.5, 2.4, 13, 0.5, {fill: TINT})],
  c_box: () => [l(12, 3.5, 12, 8), l(12, 16, 12, 20.5), BOX(7, 8, 10, 8, 1), l(7, 12, 17, 12, ACC), l(9.5, 3.5, 14.5, 3.5, SEC), l(9.5, 20.5, 14.5, 20.5, SEC)],
  c_violin: () => [tint('M12 3.5 C14 8 16.5 9 16.5 12 C16.5 15 14 16 12 20.5 C10 16 7.5 15 7.5 12 C7.5 9 10 8 12 3.5 Z'), l(12, 7, 12, 17, ACC)],
  c_hist: () => [l(3.5, 20.5, 20.5, 20.5), rect(4.5, 14, 3, 6.5, 0, {fill: TINT, fillOpacity: '0.6'}), rect(7.5, 8, 3, 12.5, 0, {fill: TINT, fillOpacity: '0.6', stroke: ACC}), rect(10.5, 4.5, 3, 16, 0, {fill: TINT, fillOpacity: '0.6'}), rect(13.5, 9, 3, 11.5, 0, {fill: TINT, fillOpacity: '0.6'}), rect(16.5, 15, 3, 5.5, 0, {fill: TINT, fillOpacity: '0.6'})],
  c_combo: () => [l(3.5, 20.5, 20.5, 20.5), rect(5, 13, 3.5, 7.5, 0.5, {fill: TINT, fillOpacity: '0.6'}), rect(10.2, 9, 3.5, 11.5, 0.5, {fill: TINT, fillOpacity: '0.6'}), rect(15.4, 11, 3.5, 9.5, 0.5, {fill: TINT, fillOpacity: '0.6'}), p('M5 9 L10.5 5.5 L15.5 8 L19.5 4', ACC)],
  c_spark: () => [p('M3 15 L7 10 L10 13 L14 6.5 L17 10 L21 5', ACC), l(3, 19, 21, 19, SEC)],
  c_kpi: () => [BOX(3.5, 5, 17, 14, 2), text('42', 8.5, 10.5, 15, ACC), p('M16 14 L18 11.5 L20 14', SEC)],
  c_cloud: () => [text('Aa', 9, 8, 10), text('Bb', 6, 17, 8, ACC), text('cd', 7.5, 15, 15.5, SEC), text('e', 5.5, 6.5, 18, ACC)],
  c_calheat: () => [BOX(3.5, 5, 17, 15, 2), l(3.5, 10, 20.5, 10, SEC), rect(6, 12, 3, 2.5, 0.5, {fill: ACC_TINT, fillOpacity: '0.9'}), rect(10.5, 12, 3, 2.5, 0.5, {fill: TINT}), rect(15, 12, 3, 2.5, 0.5, {fill: ACC_TINT, fillOpacity: '0.6'}), rect(6, 16, 3, 2.5, 0.5, {fill: TINT}), rect(10.5, 16, 3, 2.5, 0.5, {fill: ACC_TINT, fillOpacity: '0.9'})],
  c_gantt: () => [l(3.5, 3.5, 3.5, 20.5), rect(5, 5.5, 8, 3, 1, {fill: TINT, fillOpacity: '0.6'}), rect(8.5, 10.5, 9, 3, 1, {stroke: ACC, fill: ACC_TINT, fillOpacity: '0.6'}), rect(13, 15.5, 7.5, 3, 1, {fill: TINT, fillOpacity: '0.6'})],
  c_timeline: () => [l(3, 12, 21, 12), c(6, 12, 1.8, {fill: SURF, stroke: ACC}), c(12, 12, 1.8, {fill: SURF, stroke: ACC}), c(18, 12, 1.8, {fill: SURF, stroke: ACC}), l(6, 8, 6, 5, SEC), l(12, 16, 12, 19, SEC), l(18, 8, 18, 5, SEC)],
  c_trend: () => [l(4, 3.5, 4, 20.5), l(4, 20.5, 21, 20.5), p('M6 15 L10 12 L13 13 L19 7', SEC), p('M6 17 L19 8', ACC)],
  c_forecast: () => [l(4, 20.5, 21, 20.5), p('M5 16 L9 11 L13 13', ACC), p('M13 13 L17 9 L20 6', ACC), l(13, 4.5, 13, 19, SEC)],
  c_ref: () => [l(4, 20.5, 21, 20.5), p('M5 17 L9 12 L13 14 L19 7', SEC), l(3, 10, 21, 10, ACC)],
  c_outlier: () => [l(4, 20.5, 21, 20.5), c(8, 15, 1.2, {stroke: SEC}), c(11, 14, 1.2, {stroke: SEC}), c(14, 15.5, 1.2, {stroke: SEC}), c(17, 14.5, 1.2, {stroke: SEC}), c(12, 5.5, 1.6, {stroke: ACC})],
  c_anom: () => [p('M3.5 15 L7 15 L9 10 L11 18 L13 6 L15 16 H20.5', SEC), c(13, 6, 1.7, {stroke: ACC})],
  c_pivot: () => [BOX(3.5, 4, 17, 16, 1.5), l(3.5, 9, 20.5, 9, SEC), l(9, 4, 9, 20, SEC), rect(3.5, 4, 5.5, 5, 1, {fill: ACC_TINT, fillOpacity: '0.8'})],
  // diagram notations
  d_flow: () => [BOX(8, 3, 8, 4.5, 1), tint('M12 10 L16.5 13.5 L12 17 L7.5 13.5 Z'), BOX(8, 18.5, 8, 3, 1), l(12, 7.5, 12, 10), l(12, 17, 12, 18.5)],
  d_c4: () => [rect(3.5, 3.5, 17, 17, 1.5, {strokeDasharray: '2.4 2'}), BOX(6.5, 6.5, 6, 5), BOX(11.5, 13, 6, 5, 1 ), l(10, 11.5, 13, 13, ACC)],
  d_bpmn: () => [c(4.5, 12, 1.8, {stroke: ACC}), BOX(8, 9, 7, 6, 1.5), tint('M20 12 L22 14 L20 16 L18 14 Z'), l(6.3, 12, 8, 12), l(15, 12, 18.5, 14)],
  d_class: () => [BOX(5, 3.5, 14, 17, 1), l(5, 9, 19, 9, SEC), l(5, 14.5, 19, 14.5, SEC)],
  d_seq: () => [BOX(3.5, 3.5, 6, 3.5, 1), BOX(14.5, 3.5, 6, 3.5, 1), l(6.5, 7, 6.5, 20.5, SEC), l(17.5, 7, 17.5, 20.5, SEC), p('M6.5 11 H17 M14.5 9 L17 11 L14.5 13', ACC), p('M17.5 16 H7.5 M10 14 L7.5 16 L10 18', ACC)],
  d_state: () => [c(4.5, 6.5, 1.5, {fill: SEC}), BOX(8, 11, 12, 7, 3), p('M5.2 7.6 L9.5 11', ACC), l(8, 14.5, 20, 14.5, SEC)],
  d_activity: () => [c(12, 4.5, 1.6, {fill: SEC}), BOX(7.5, 8, 9, 4, 2), tint('M12 14 L16 17.5 L12 21 L8 17.5 Z'), l(12, 6, 12, 8), l(12, 12, 12, 14)],
  d_usecase: () => [['ellipse', {cx: '15', cy: '12', rx: '6', ry: '4', fill: TINT, fillOpacity: '0.42'}], c(5.5, 8, 1.7, {stroke: SEC}), p('M5.5 9.7 V14 M3 11.5 H8 M5.5 14 L3.5 18 M5.5 14 L7.5 18', SEC), l(8.5, 12, 9.5, 12, ACC)],
  d_org: () => [BOX(8, 3, 8, 4.5, 1), BOX(3, 16, 7, 4.5, 1), BOX(14, 16, 7, 4.5, 1), p('M12 7.5 V12 M6.5 16 V12 H17.5 V16', SEC)],
  d_swim: () => [rect(3.5, 4, 17, 16, 1, {fill: TINT, fillOpacity: '0.25'}), l(3.5, 9.3, 20.5, 9.3, SEC), l(3.5, 14.7, 20.5, 14.7, SEC), l(7.5, 4, 7.5, 20, SEC), BOX(10, 5.5, 5, 2.5, 0.5), BOX(14, 16.5, 5, 2.5, 0.5)],
  d_venn: () => [c(9, 12, 6, {fill: TINT, fillOpacity: '0.42'}), c(15, 12, 6, {fill: ACC_TINT, fillOpacity: '0.5', stroke: ACC})],
  d_fish: () => [l(3, 12, 20, 12, ACC), tint('M20 12 L22 9.5 V14.5 Z'), p('M6 5.5 L10 12 M10 5.5 L14 12 M6 18.5 L10 12 M10 18.5 L14 12', SEC)],
  d_mind: () => [c(12, 12, 3.2, {fill: TINT, fillOpacity: '0.6'}), c(4.5, 6, 1.7, {stroke: SEC}), c(19.5, 6, 1.7, {stroke: SEC}), c(4.5, 18, 1.7, {stroke: SEC}), c(19.5, 18, 1.7, {stroke: SEC}), p('M9.2 10.3 L5.8 7 M14.8 10.3 L18.2 7 M9.2 13.7 L5.8 17 M14.8 13.7 L18.2 17', ACC)],
  d_chen: () => [BOX(2.5, 8.5, 6, 7, 0.5), tint('M12 7.5 L15.5 12 L12 16.5 L8.5 12 Z'), BOX(15.5, 8.5, 6, 7, 0.5)],
  d_crow: () => [BOX(2.5, 8.5, 6, 7, 0.5), BOX(15.5, 8.5, 6, 7, 0.5), l(8.5, 12, 14, 12), p('M15.5 12 L12.5 9.5 M15.5 12 L12.5 12 M15.5 12 L12.5 14.5', ACC)],
  d_idef: () => [BOX(4, 3.5, 11, 7, 0.5), rect(9, 13.5, 11, 7, 3, {fill: TINT, fillOpacity: '0.42'}), l(9.5, 10.5, 9.5, 13.5, ACC)],
  // controls
  u_button: () => [rect(3.5, 7.5, 17, 9, 4.5, {fill: TINT, fillOpacity: '0.5'}), l(8, 12, 16, 12, ACC)],
  u_field: () => [rect(3.5, 7.5, 17, 9, 1.5, {fill: SURF}), l(6.5, 10.5, 6.5, 13.5, ACC), l(9.5, 12, 15, 12, SEC)],
  u_dropdown: () => [rect(3.5, 7.5, 17, 9, 1.5, {fill: SURF}), p('M14.5 11 L16.5 13.3 L18.5 11', ACC), l(6.5, 12, 11.5, 12, SEC)],
  u_checkbox: () => [rect(4.5, 4.5, 15, 15, 2.5, {fill: TINT, fillOpacity: '0.42'}), p('M8 12 L11 15 L16.5 8.5', ACC)],
  u_radio: () => [c(12, 12, 8, {fill: TINT, fillOpacity: '0.42'}), c(12, 12, 3.2, {fill: ACC, stroke: ACC})],
  u_tabs: () => [BOX(3.5, 9.5, 17, 11, 1), tint('M4 9.5 V6.5 C4 5.7 4.7 5 5.5 5 H9.5 C10.3 5 11 5.7 11 6.5 V9.5'), l(13.5, 7.5, 18, 7.5, SEC)],
  u_menu: () => [BOX(4, 4, 16, 16, 1.5), l(7, 8.5, 17, 8.5, SEC), l(7, 12, 17, 12), l(7, 15.5, 14, 15.5, SEC)],
  u_wire: () => [rect(5, 3, 14, 18, 2, {fill: SURF}), BOX(7.5, 5.5, 9, 3, 1), l(7.5, 12, 16.5, 12, SEC), rect(8.5, 16, 7, 3, 1.5, {stroke: ACC})],
  u_device: () => [rect(7, 3, 10, 18, 2, {fill: TINT, fillOpacity: '0.42'}), l(10.5, 18.5, 13.5, 18.5, ACC)],
  // work
  w_board: () => [BOX(3.5, 4, 5, 16, 1), BOX(9.5, 4, 5, 10, 1), BOX(15.5, 4, 5, 13, 1), l(5, 7, 7, 7, ACC), l(11, 7, 13, 7, ACC), l(17, 7, 19, 7, ACC)],
  w_card: () => [BOX(4, 5, 16, 14, 2), l(7, 9.5, 17, 9.5, SEC), l(7, 13, 14, 13), c(17, 15.8, 1, {stroke: ACC})],
  w_release: () => [tint('M12 3 C16.5 5 17.5 11 14.5 16 H9.5 C6.5 11 7.5 5 12 3 Z'), c(12, 9.5, 1.8, {stroke: ACC}), p('M9.5 16 L7 19.5 M14.5 16 L17 19.5', SEC)],
  w_asset: () => [tint('M3.5 8 L12 4 L20.5 8 V17 L12 21 L3.5 17 Z'), p('M3.5 8 L12 12 L20.5 8 M12 12 V21', SEC)],
  w_runbook: () => [...MOTIFSF.book(), p('M8.5 13 H10.5 M14 13 H16', ACC)],
  w_handover: () => [p('M4 8 H16 M12.5 4.5 L16 8 L12.5 11.5', ACC), p('M20 16 H8 M11.5 12.5 L8 16 L11.5 19.5', SEC)],
  w_scale: () => [l(12, 4, 12, 20), l(7, 20, 17, 20), p('M5 8 H19', SEC), p('M5 8 L3 13.5 H7 Z M19 8 L17 13.5 H21 Z', ACC)],
  w_cost: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.42'}), text('$', 11, 12, 16, ACC)],
  w_target: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.3'}), c(12, 12, 5, {stroke: SEC}), c(12, 12, 1.8, {fill: ACC, stroke: ACC})],
  w_sticky: () => [tint('M4 4 H20 V15 L15 20 H4 Z'), p('M15 20 V15 H20', ACC)],
  w_pen: () => [tint('M5 19 L6 14.5 L16 4.5 L19.5 8 L9.5 18 Z'), p('M14 6.5 L17.5 10', SEC)],
  w_wall: () => [rect(3, 4, 18, 12, 1.5, {fill: TINT, fillOpacity: '0.42'}), l(9, 20, 15, 20, SEC), l(12, 16, 12, 20), c(8, 10, 1.2, {fill: ACC, stroke: ACC}), c(12, 8.5, 1.2, {fill: SEC, stroke: SEC}), c(16, 11, 1.2, {fill: ACC, stroke: ACC})],
  w_engine: () => [BOX(4, 5, 16, 14, 2), c(12, 12, 3, {stroke: ACC}), p('M12 7 V9 M12 15 V17 M7 12 H9 M15 12 H17', SEC)],
  w_chip: () => [BOX(6.5, 6.5, 11, 11, 1.5), rect(9.5, 9.5, 5, 5, 0.8, {stroke: ACC}), p('M9.5 3.5 V6.5 M14.5 3.5 V6.5 M9.5 17.5 V20.5 M14.5 17.5 V20.5 M3.5 9.5 H6.5 M3.5 14.5 H6.5 M17.5 9.5 H20.5 M17.5 14.5 H20.5', SEC)],
  w_fn: () => [text('fx', 11, 12, 16.5, ACC), rect(3.5, 5, 17, 14, 2)],
  w_sigma: () => [p('M17.5 5 H6.5 L12.5 12 L6.5 19 H17.5', ACC)],
  w_brackets: () => [p('M8.5 4.5 C6 4.5 6.5 8 6 10 C5.8 11.5 5 12 4 12 C5 12 5.8 12.5 6 14 C6.5 16 6 19.5 8.5 19.5', SEC), p('M15.5 4.5 C18 4.5 17.5 8 18 10 C18.2 11.5 19 12 20 12 C19 12 18.2 12.5 18 14 C17.5 16 18 19.5 15.5 19.5', SEC)],
  w_sql: () => [BOX(3, 5, 18, 14, 2), text('SQL', 6.5, 12, 14.5, ACC)],
  w_cte: () => [BOX(3.5, 3.5, 9, 6, 1), BOX(11.5, 14.5, 9, 6, 1), p('M12.5 9.5 V12 H16 V14.5', ACC)],
  w_window: () => [BOX(3.5, 4, 17, 16, 1.5), l(3.5, 8.5, 20.5, 8.5, SEC), rect(7, 11, 6, 6, 0.5, {stroke: ACC})],
  w_diff: () => [BOX(3.5, 4, 7.5, 16, 1), BOX(13, 4, 7.5, 16, 1), l(5.5, 9, 9, 9, ACC), l(15, 9, 18.5, 9, SEC), l(5.5, 13, 9, 13, SEC), l(15, 13, 18.5, 13, ACC)],
  w_stack: () => [BOX(3.5, 3.5, 17, 5, 1), BOX(3.5, 10, 17, 5, 1), BOX(3.5, 16.5, 17, 4, 1)],
  w_hex: () => [c(12, 12, 2, {stroke: ACC}), p('M12 5 V8 M12 16 V19 M5 12 H8 M16 12 H19', SEC), rect(4, 4, 16, 16, 2)],
  w_cache: () => [tint('M4 6 C4 2.3 20 2.3 20 6 V12 C20 15.7 4 15.7 4 12 Z'), p('M4 6 C4 9.7 20 9.7 20 6', SEC), p('M12 15 V21 M9.5 18.5 L12 21 L14.5 18.5', ACC)],
  w_stream: () => [p('M3 8 C7 4 9 12 12 8 S17 4 21 8', SEC), p('M3 13 C7 9 9 17 12 13 S17 9 21 13', ACC), p('M3 18 C7 14 9 22 12 18 S17 14 21 18', SEC)],
  w_queue: () => [BOX(3.5, 7, 4, 10, 0.8), BOX(8.5, 7, 4, 10, 0.8), BOX(13.5, 7, 4, 10, 0.8), p('M19 12 H21', ACC)],
  w_sync: () => [p('M5 9 C6.5 5.5 10 4 13 5 C15.5 5.8 17.5 7.5 18.5 10', SEC), p('M19 5 V10 H14', SEC), p('M19 15 C17.5 18.5 14 20 11 19 C8.5 18.2 6.5 16.5 5.5 14', ACC), p('M5 19 V14 H10', ACC)],
  w_fan: () => [tint('M12 3.5 V10'), p('M12 10 L5 20 M12 10 L12 20 M12 10 L19 20', ACC), c(12, 5.5, 1.8, {fill: TINT, fillOpacity: '0.6'})],
  w_math: () => [text('+−', 11, 12, 16, ACC), rect(3.5, 4.5, 17, 15, 2)],
  w_pct: () => [text('%', 14, 12, 17.5, ACC), rect(3.5, 4.5, 17, 15, 2)],
  w_bookmark: () => [tint('M6.5 3.5 H17.5 V20.5 L12 16.5 L6.5 20.5 Z')],
  w_checklist: () => [p('M4.5 7 L6.5 9 L9.5 5.5', ACC), l(12, 7.5, 20, 7.5), p('M4.5 14 L6.5 16 L9.5 12.5', ACC), l(12, 14.5, 20, 14.5, SEC)],
  w_hex2: () => [text('0x', 9, 12, 15, ACC), rect(3.5, 5, 17, 14, 2)],
  w_geo: () => [c(12, 12, 8.5, {fill: TINT, fillOpacity: '0.3'}), p('M3.5 12 H20.5 M12 3.5 C8 8 8 16 12 20.5 C16 16 16 8 12 3.5', SEC)],
  w_lang: () => [text('A', 10, 8, 14, ACC), text('文', 9, 16.5, 17.5, SEC), rect(3.5, 4, 17, 16, 2)],
  w_rtl: () => [l(8, 6, 20, 6), l(8, 10.5, 20, 10.5, SEC), l(8, 15, 20, 15), p('M6 9 L3 12 L6 15', ACC)],
  w_access: () => [c(12, 5.5, 1.8, {stroke: ACC}), p('M5 9.5 H19 M12 9.5 V14 M12 14 L8.5 20 M12 14 L15.5 20', SEC)],
  w_doc_map: () => [BOX(3.5, 4, 17, 16, 1.5), l(9, 4, 9, 20, SEC), l(5, 8, 7.5, 8, ACC), l(5, 11, 7.5, 11, SEC), l(5, 14, 7.5, 14, SEC), l(11.5, 8, 18, 8), l(11.5, 11.5, 18, 11.5, SEC)],
};
// a few motifs use others
const MOTIFSF = MOTIFS;

// ---------------------------------------------------------------- badges
// Drawn at the lower right: a surface-tinted disc with a small glyph.
const disc = (...inner) => [c(17.5, 17.5, 5.4, {fill: SURF, className: 'icon-surface', stroke: 'currentColor', strokeWidth: '1.6'}), ...inner];
const BADGES = {
  plus: () => disc(l(15.1, 17.5, 19.9, 17.5, SEC), l(17.5, 15.1, 17.5, 19.9, ACC)),
  minus: () => disc(l(15.1, 17.5, 19.9, 17.5, ACC)),
  check: () => disc(p('M15 17.6 L16.9 19.4 L20 15.6', ACC)),
  cross: () => disc(p('M15.4 15.4 L19.6 19.6 M19.6 15.4 L15.4 19.6', ACC)),
  out: () => disc(p('M17.5 20 V15 M15.2 17.2 L17.5 14.9 L19.8 17.2', ACC)),
  in: () => disc(p('M17.5 15 V20 M15.2 17.8 L17.5 20.1 L19.8 17.8', ACC)),
  pencil: () => disc(p('M15 20 L15.6 17.6 L19 14.2 L20.8 16 L17.4 19.4 Z', ACC)),
  search: () => disc(c(17, 17, 2, {stroke: SEC}), l(18.5, 18.5, 20.3, 20.3, ACC)),
  refresh: () => disc(p('M19.8 16.8 C19 14.6 16.3 14 14.9 15.9 M19.8 14.6 V16.8 H17.6', ACC), p('M15.2 18.4 C16 20.6 18.7 21 20 19.2', SEC)),
  lock: () => disc(rect(15.2, 17.4, 4.6, 3.2, 0.6, {stroke: ACC}), p('M16.2 17.4 V16.4 C16.2 14.6 18.8 14.6 18.8 16.4 V17.4', SEC)),
  warn: () => disc(p('M17.5 14.6 L20.4 19.8 H14.6 Z', ACC), l(17.5, 16.6, 17.5, 18.2, SEC)),
  clock: () => disc(c(17.5, 17.5, 3, {stroke: SEC}), p('M17.5 15.8 V17.5 L18.8 18.3', ACC)),
  eye: () => disc(p('M14.2 17.5 C15.6 14.6 19.4 14.6 20.8 17.5 C19.4 20.4 15.6 20.4 14.2 17.5 Z', SEC), c(17.5, 17.5, 0.9, {stroke: ACC})),
  hide: () => disc(p('M14.2 17.5 C15.6 14.6 19.4 14.6 20.8 17.5 C19.4 20.4 15.6 20.4 14.2 17.5 Z', SEC), l(15, 20.2, 20, 14.8, ACC)),
  link: () => disc(p('M16.2 18.8 L18.8 16.2', ACC), p('M15.4 17.6 C14.7 16.7 15.5 15.6 16.6 15.6 M19.6 17.4 C20.3 18.3 19.5 19.4 18.4 19.4', SEC)),
  gear: () => disc(c(17.5, 17.5, 1.4, {stroke: ACC}), p('M17.5 14.2 V15.2 M17.5 19.8 V20.8 M14.2 17.5 H15.2 M19.8 17.5 H20.8', SEC)),
  copy: () => disc(rect(16.2, 16.2, 3.6, 3.6, 0.6, {stroke: ACC}), p('M15 18.4 V15 H18.4', SEC)),
  star: () => disc(p('M17.5 14.6 L18.4 16.6 L20.5 16.8 L18.9 18.2 L19.4 20.3 L17.5 19.2 L15.6 20.3 L16.1 18.2 L14.5 16.8 L16.6 16.6 Z', ACC)),
  question: () => disc(text('?', 6.4, 17.5, 20, ACC)),
  play: () => disc(p('M16 15 L20 17.5 L16 20 Z', ACC)),
  pause: () => disc(l(16.2, 15.4, 16.2, 19.6, ACC), l(18.8, 15.4, 18.8, 19.6, ACC)),
  trash: () => disc(p('M15.6 16 H19.4 L19 20 H16 Z', ACC), l(15, 16, 20, 16, SEC)),
  undo: () => disc(p('M16.2 15.6 L14.8 17 L16.2 18.4 M14.8 17 H18.6 C19.8 17 20.4 17.8 20.4 18.8', ACC)),
  bell: () => disc(p('M15.6 19 V17.2 C15.6 15 19.4 15 19.4 17.2 V19 L20 19.6 H15 Z', ACC)),
  user: () => disc(c(17.5, 15.9, 1.2, {stroke: SEC}), p('M15.2 20.4 C15.2 17.6 19.8 17.6 19.8 20.4', ACC)),
  up: () => disc(p('M17.5 20 V15 M15.2 17.3 L17.5 15 L19.8 17.3', ACC)),
  down: () => disc(p('M17.5 15 V20 M15.2 17.7 L17.5 20 L19.8 17.7', ACC)),
  right: () => disc(p('M15 17.5 H20 M17.8 15.2 L20.1 17.5 L17.8 19.8', ACC)),
  left: () => disc(p('M20 17.5 H15 M17.2 15.2 L14.9 17.5 L17.2 19.8', ACC)),
  flag: () => disc(l(15.6, 15, 15.6, 20.4, SEC), p('M15.6 15.2 H19.8 L18.6 16.8 L19.8 18.4 H15.6', ACC)),
  filter: () => disc(p('M14.8 15.2 H20.2 L18 17.8 V20 L17 19.4 V17.8 Z', ACC)),
  save: () => disc(p('M15.2 15.2 H19 L19.9 16.1 V19.9 H15.2 Z', ACC), l(16.4, 19.9, 16.4, 18, SEC), l(18.6, 19.9, 18.6, 18, SEC)),
  pin: () => disc(c(17.5, 16.6, 1.9, {stroke: ACC}), l(17.5, 18.5, 17.5, 20.6, SEC)),
  sort: () => disc(p('M16 15.2 V20 M14.6 18.6 L16 20 L17.4 18.6', ACC), p('M19 20 V15.2 M17.6 16.6 L19 15.2 L20.4 16.6', SEC)),
  sigma: () => disc(p('M19.6 15.2 H15.6 L18 17.5 L15.6 19.8 H19.6', ACC)),
  auto: () => disc(p('M17.5 14.8 L18.3 16.7 L20.2 17.5 L18.3 18.3 L17.5 20.2 L16.7 18.3 L14.8 17.5 L16.7 16.7 Z', ACC)),
  tick_clock: () => disc(c(17.5, 17.5, 3, {stroke: SEC}), p('M16.2 17.6 L17.2 18.6 L19 16.4', ACC)),
};

// ---------------------------------------------------------------- composition
export function slugOfLabel(label) {
  return String(label).toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '');
}

function motifNodes(spec) {
  const [name, arg] = String(spec).split(':');
  const fn = MOTIFS[name];
  if (!fn) throw new Error(`Unknown icon motif: ${spec}`);
  return fn(arg);
}

// A badge is a named glyph, 'm:motif' (a miniature of another motif) or 't:AB' (a short text mark).
// A fourth recipe element is a short text tag at the upper right that tells apart icons that would otherwise match.
function badgeNodes(badge) {
  if (badge.startsWith('m:')) {
    const s = 0.4;
    return [c(17.5, 17.5, 5.6, {fill: SURF, className: 'icon-surface', stroke: 'currentColor', strokeWidth: '1.6'}), ['g', {transform: `translate(${n(17.5 - 12 * s)} ${n(17.5 - 12 * s)}) scale(${n(s)})`}, motifNodes(badge.slice(2))]];
  }
  if (badge.startsWith('t:')) {
    const t = badge.slice(2);
    return [c(17.5, 17.5, 5.6, {fill: SURF, className: 'icon-surface', stroke: 'currentColor', strokeWidth: '1.6'}), text(t, t.length > 2 ? 4.6 : 5.6, 17.5, 19.3, ACC)];
  }
  const b = BADGES[badge];
  if (!b) throw new Error(`Unknown icon badge: ${badge}`);
  return b();
}

export function composeIcon([label, motif, badge, tag]) {
  const base = motifNodes(motif);
  const nodes = badge ? [['g', {transform: 'translate(0 0) scale(0.8)'}, base], ...badgeNodes(badge)] : [...base];
  if (tag) {
    nodes.push(rect(13.6, 1, 9.4, 6.6, 1.6, {fill: SURF, className: 'icon-surface', stroke: SEC, strokeWidth: '1'}), text(tag, tag.length > 2 ? 4.3 : 5.2, 18.3, 5.9, ACC));
  }
  return {label, nodes};
}

// recipes: [label, motif, badge]; returns {slug: {label, nodes}}. Keys already present in `existing` are kept as they are.
export function composeTibIcons(recipes, existing = {}) {
  const out = {};
  recipes.forEach((r) => {
    const slug = slugOfLabel(r[0]);
    if (existing[slug] || out[slug]) return;
    out[slug] = composeIcon(r);
  });
  return out;
}

export const TIB_COMPOSED_MOTIFS = Object.freeze(Object.keys(MOTIFS));
export const TIB_COMPOSED_BADGES = Object.freeze(Object.keys(BADGES));
export const isComposedBadge = (b) => !b || b.startsWith('m:') || b.startsWith('t:') || Object.prototype.hasOwnProperty.call(BADGES, b);
export const isComposedMotif = (m) => Object.prototype.hasOwnProperty.call(MOTIFS, String(m).split(':')[0]);
