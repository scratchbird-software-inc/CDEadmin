/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The tile contract (docs/USER_DASHBOARD.md section 4) and the four standard
// tiles the frame starts with (section 5): Session, Connections, Quick starts and
// My work. A tile is data: what it reads, what it shows while locked, how often it
// refreshes and where a click goes. The page draws any tile that follows the
// contract and never needs to know which tile it is.

import gettext from 'sources/gettext';
import {isMode, refreshSeconds} from './modes';

export const SCOPES = Object.freeze(['local', 'master']);
export const LOCKED_VIEWS = Object.freeze(['full', 'status', 'hidden']);

const REQUIRED = ['id', 'scope', 'source', 'locked', 'cost'];

// A tile that does not follow the contract is refused when it is registered, not
// when it is drawn.
export function validateTile(tile) {
  REQUIRED.forEach((key) => {
    if (tile?.[key] === undefined || tile[key] === null) {
      throw new Error(`A tile needs "${key}"`);
    }
  });
  if (typeof tile.id !== 'string' || !tile.id) throw new Error('A tile needs an id');
  if (!SCOPES.includes(tile.scope)) throw new Error(`Tile ${tile.id}: scope is local or master`);
  if (!LOCKED_VIEWS.includes(tile.locked)) {
    throw new Error(`Tile ${tile.id}: locked is full, status or hidden`);
  }
  if (!(Number(tile.cost.openSeconds) > 0)) {
    throw new Error(`Tile ${tile.id}: cost needs an open refresh interval`);
  }
  return tile;
}

// The connections tile's colour word, from the counts and the attention items:
// a dropped or failed connection is a problem, critical when any item is critical;
// connections that need verifying are a warning; nothing defined is unknown; all
// else is fine. It reads the counts only, so it works in the locked view too.
export function connectionsHealth(data) {
  if (!data || !Number.isFinite(data.defined)) return 'unknown';
  if ((data.items || []).some((item) => item.severity === 'critical')) return 'failed';
  if (data.dropped > 0 || data.failed > 0 || data.needs_verification > 0) return 'warning';
  if (data.defined === 0) return 'unknown';
  return 'ok';
}

// What the locked "status" view keeps of the connections tile: counts and a
// colour, no connection names, no errors (section 3, Locked).
export function connectionsStatusView(data) {
  if (!data) return data;
  const {items, by_engine: byEngine, ...counts} = data; // eslint-disable-line no-unused-vars
  return {...counts, items: [], hidden: true, health: connectionsHealth(data)};
}

// What the locked "status" view keeps of the attention tile: how many items are open and
// the worst severity, never a message or a connection name.
export function attentionStatusView(data) {
  const summary = data?.summary || {};
  return {items: [], hidden: true, summary: {open: summary.open || 0, unread: summary.unread || 0, worst: summary.worst || null}};
}

// A tile whose source is not built yet: the server says what it waits on, the page shows
// that, and the locked status view keeps nothing (never zero, never a name).
const waiting = (id, title, source, locked, action = null) => ({
  id, title, scope: 'local', source, locked, permission: null,
  cost: {openSeconds: 60}, attention: false, action, statusView: () => ({}),
});

// The standard dashboard (section 5), in its default order.
export const STANDARD_TILES = Object.freeze([
  {
    id: 'session', title: () => gettext('You'), scope: 'local',
    source: 'session service', locked: 'hidden', permission: null,
    cost: {openSeconds: 60}, attention: false, action: null,
  },
  {
    id: 'connections', title: () => gettext('Connections'), scope: 'local',
    source: 'connection state service', locked: 'status', permission: null,
    cost: {openSeconds: 10}, attention: true, action: 'open_data_explorer',
    statusView: connectionsStatusView,
  },
  {
    id: 'attention', title: () => gettext('Needs attention'), scope: 'local',
    source: 'attention feed', locked: 'status', permission: null,
    cost: {openSeconds: 10}, attention: true, action: 'open_attention_item',
    statusView: attentionStatusView,
  },
  waiting('running_now', () => gettext('Running now'), 'run state of Analytics, ETL, CDC and quality runs (to follow)', 'status'),
  waiting('database_health', () => gettext('Database health'), 'monitoring collectors (to follow)', 'status'),
  waiting('machines', () => gettext('Machines and processes'), 'Health Reporter (not built)', 'status'),
  {
    id: 'my_work', title: () => gettext('My work'), scope: 'local',
    source: 'Activity journal (connections), favourites; SQL history, project store and job library to follow', locked: 'hidden',
    permission: null, cost: {openSeconds: 60}, attention: false,
    action: 'open_recent',
  },
  waiting('on_call', () => gettext('On call and due soon'), 'Project Manager (not built)', 'hidden'),
  waiting('incidents', () => gettext('Open incidents'), 'Project Manager (not built)', 'hidden'),
  waiting('change_in_flight', () => gettext('Change in flight'), 'open comparison and diagram plans (to follow)', 'hidden'),
  {
    id: 'quick_starts', title: () => gettext('Start something'), scope: 'local',
    source: 'shell commands', locked: 'hidden', permission: null,
    cost: {openSeconds: 600}, attention: false, action: 'quick_start',
  },
  {
    id: 'organisation', title: () => gettext('Organisation'), scope: 'master',
    source: 'master (none registered)', locked: 'status', permission: null,
    cost: {openSeconds: 300}, attention: false, action: null, statusView: () => ({}),
  },
].map(validateTile));

export function tileById(id) {
  return STANDARD_TILES.find((tile) => tile.id === id) || null;
}

// What one tile shows now.
//
//   null                              the tile is absent (not permitted, or hidden
//                                     while locked): never a blank card
//   {state: 'loading'}                nothing read yet
//   {state: 'ok', data, asOf}         the data and when it was read
//   {state: 'stale', data, asOf,      the source cannot be read: the last value is
//     reason}                         kept and marked stale, never shown as zero
//   {state: 'unavailable', reason,    the source cannot be read and there is no
//     asOf}                           earlier value
//
// payload   the tile's answer from the server ({status, as_of, data, reason})
// lastGood  the last payload that was ok, kept by the caller
// options   {mode, permissions (a Set or array of permission names),
//            lockedOverride (a tile id -> full|status|hidden map)}
export function tileView(tile, payload, {mode = 'open', permissions = [], lockedOverride = {}, lastGood = null} = {}) {
  if (!isMode(mode)) throw new Error(`Unknown mode ${mode}`);
  if (tile.permission && !new Set(permissions).has(tile.permission)) return null;

  // Minimised shows status only (decision 9), by the same per-tile setting as locked.
  const lockedRule = mode === 'locked' || mode === 'minimised' ? (lockedOverride[tile.id] || tile.locked) : 'full';
  if (lockedRule === 'hidden') return null;

  let view;
  if (!payload) {
    view = {state: 'loading'};
  } else if (payload.status === 'unavailable') {
    view = lastGood?.data
      ? {state: 'stale', data: lastGood.data, asOf: lastGood.as_of, reason: payload.reason}
      : {state: 'unavailable', reason: payload.reason, asOf: payload.as_of};
  } else {
    view = {state: 'ok', data: payload.data, asOf: payload.as_of};
  }
  if (lockedRule === 'status' && view.data) {
    view = {...view, data: tile.statusView ? tile.statusView(view.data) : {}};
  }
  return {
    ...view, id: tile.id, locked: lockedRule === 'status',
    refreshSeconds: refreshSeconds(tile, mode),
  };
}

// The tiles to draw, in order, for the payload the server sent.
export function visibleTiles(tiles, payload, options = {}) {
  return tiles
    .map((tile) => {
      const view = tileView(tile, payload?.tiles?.[tile.id], options);
      return view ? {tile, view} : null;
    })
    .filter(Boolean);
}
