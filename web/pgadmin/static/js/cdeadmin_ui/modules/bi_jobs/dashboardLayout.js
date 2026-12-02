/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * The dashboard grid (docs/ANALYTICS_MODULE.md AN-DASH-02, AN-DASH-03, AD-7): 24 columns, cards on tabs, no two cards of a tab overlapping.
 * Pure functions over the card list, the same rules as bi_jobs/display.py; the server checks them again on save. Every change returns a new
 * list (so undo and redo are a stack of lists) and refuses what would leave the grid or overlap another card instead of pushing cards around.
 */

export const GRID_COLUMNS = 24;
export const MAX_CARDS = 100;
export const MAX_TABS = 16;
export const MAX_CARD_HEIGHT = 48;
export const DEFAULT_W = 12;
export const DEFAULT_H = 8;

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

export function cardsOfTab(cards, tab) {
  return cards.filter((c) => c.tab === tab);
}

export function fits(card, others) {
  if (card.x < 0 || card.y < 0 || card.w < 1 || card.h < 1 || card.h > MAX_CARD_HEIGHT || card.x + card.w > GRID_COLUMNS) return false;
  return !others.some((o) => o.id !== card.id && o.tab === card.tab && overlaps(card, o));
}

/** The first free place of a w by h card on a tab, row by row. */
export function firstFree(cards, tab, w = DEFAULT_W, h = DEFAULT_H) {
  const width = Math.max(1, Math.min(w, GRID_COLUMNS));
  const there = cardsOfTab(cards, tab);
  for (let y = 0; y < 10000; y += 1) {
    for (let x = 0; x + width <= GRID_COLUMNS; x += 1) {
      if (fits({id: '', tab, x, y, w: width, h}, there)) return {x, y, w: width, h};
    }
  }
  return {x: 0, y: 0, w: width, h};
}

let counter = 0;
function newId(cards) {
  const used = new Set(cards.map((c) => c.id));
  do { counter += 1; } while (used.has(`c${counter}`));
  return `c${counter}`;
}

export function addCard(cards, card, tab) {
  if (cards.length >= MAX_CARDS) return {cards, ok: false, reason: `A dashboard has at most ${MAX_CARDS} cards.`};
  const place = firstFree(cards, tab, card.w, card.h);
  return {cards: [...cards, {...card, id: newId(cards), tab, ...place}], ok: true};
}

export function removeCard(cards, id) {
  return cards.filter((c) => c.id !== id);
}

function change(cards, id, patch) {
  const card = cards.find((c) => c.id === id);
  if (!card) return {cards, ok: false, reason: 'No such card.'};
  const moved = {...card, ...patch};
  if (!fits(moved, cards)) return {cards, ok: false, reason: 'The card would leave the grid or cover another card.'};
  return {cards: cards.map((c) => (c.id === id ? moved : c)), ok: true};
}

export const moveCard = (cards, id, dx, dy) => {
  const card = cards.find((c) => c.id === id);
  return card ? change(cards, id, {x: card.x + dx, y: card.y + dy}) : {cards, ok: false, reason: 'No such card.'};
};

export const resizeCard = (cards, id, dw, dh) => {
  const card = cards.find((c) => c.id === id);
  return card ? change(cards, id, {w: card.w + dw, h: card.h + dh}) : {cards, ok: false, reason: 'No such card.'};
};

export const moveToTab = (cards, id, tab) => {
  const card = cards.find((c) => c.id === id);
  if (!card) return {cards, ok: false, reason: 'No such card.'};
  const place = fits({...card, tab}, cards) ? {} : firstFree(cards.filter((c) => c.id !== id), tab, card.w, card.h);
  return change(cards, id, {tab, ...place});
};

/** CSS grid placement of a card: 1-based lines, so a card at x 0 with width 12 is column 1 spanning 12. */
export function gridStyle(card) {
  return {gridColumn: `${card.x + 1} / span ${card.w}`, gridRow: `${card.y + 1} / span ${card.h}`};
}

export function slug(text, taken) {
  const base = String(text || 'tab').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 20) || 'tab';
  let id = base;
  for (let i = 2; taken.includes(id); i += 1) id = `${base}-${i}`;
  return id;
}

export function addTab(tabs, title) {
  if (tabs.length >= MAX_TABS) return {tabs, ok: false, reason: `A dashboard has at most ${MAX_TABS} tabs.`};
  const id = slug(title, tabs.map((t) => t.id));
  return {tabs: [...tabs, {id, title: String(title || '').trim() || id}], ok: true, id};
}

/** Remove a tab; its cards move to the first remaining tab (never lost). The last tab cannot be removed. */
export function removeTab(tabs, cards, id) {
  if (tabs.length <= 1) return {tabs, cards, ok: false, reason: 'A dashboard keeps at least one tab.'};
  const rest = tabs.filter((t) => t.id !== id);
  let next = cards;
  cardsOfTab(cards, id).forEach((c) => { next = moveToTab(next, c.id, rest[0].id).cards; });
  return {tabs: rest, cards: next, ok: true};
}

/** An undo and redo history of any value; a change after an undo drops what was undone. */
export function history(initial, limit = 100) {
  return {past: [], present: initial, future: [], limit};
}

export function record(h, next) {
  if (next === h.present) return h;
  return {...h, past: [...h.past, h.present].slice(-h.limit), present: next, future: []};
}

export const canUndo = (h) => h.past.length > 0;
export const canRedo = (h) => h.future.length > 0;
export const undo = (h) => (canUndo(h) ? {...h, past: h.past.slice(0, -1), present: h.past[h.past.length - 1], future: [h.present, ...h.future]} : h);
export const redo = (h) => (canRedo(h) ? {...h, past: [...h.past, h.present], present: h.future[0], future: h.future.slice(1)} : h);
