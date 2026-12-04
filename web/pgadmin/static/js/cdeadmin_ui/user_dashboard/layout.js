/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The user's own layout of the dashboard (docs/USER_DASHBOARD.md sections 5 and 10):
// tile order, which tiles are hidden, and what each shows while locked. It carries no
// data and no sizes (decision 11: tiles cannot be resized in 0.4). These are pure
// functions; the server validates and keeps the layout.

import {LOCKED_VIEWS} from './tileContract';

export const DEFAULT_ALERTS = Object.freeze({
  quiet_hours: {enabled: false, start: '22:00', end: '07:00'},
  muted_sources: [],
});

export function defaultLayout(tiles) {
  return {
    order: tiles.map((tile) => tile.id), hidden: [], locked: {},
    alerts: {quiet_hours: {...DEFAULT_ALERTS.quiet_hours}, muted_sources: []},
  };
}

// A layout from the server, completed against the tiles this build knows: a tile it
// does not mention goes to the end in its default place, and one it no longer has is
// dropped.
export function normaliseLayout(tiles, raw) {
  const known = tiles.map((tile) => tile.id);
  const base = defaultLayout(tiles);
  const order = (raw?.order || []).filter((id) => known.includes(id));
  return {
    order: [...order, ...known.filter((id) => !order.includes(id))],
    hidden: (raw?.hidden || []).filter((id) => known.includes(id)),
    locked: Object.fromEntries(Object.entries(raw?.locked || {})
      .filter(([id, view]) => known.includes(id) && LOCKED_VIEWS.includes(view))),
    alerts: {
      quiet_hours: {...base.alerts.quiet_hours, ...(raw?.alerts?.quiet_hours || {})},
      muted_sources: [...(raw?.alerts?.muted_sources || [])],
    },
  };
}

// The tiles in the user's order, with the hidden ones left out unless asked for.
export function orderedTiles(tiles, layout, {includeHidden = false} = {}) {
  const byId = Object.fromEntries(tiles.map((tile) => [tile.id, tile]));
  return layout.order.map((id) => byId[id]).filter(Boolean)
    .filter((tile) => includeHidden || !layout.hidden.includes(tile.id));
}

export function moveTile(layout, id, delta) {
  const from = layout.order.indexOf(id);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= layout.order.length) return layout;
  const order = [...layout.order];
  order.splice(to, 0, order.splice(from, 1)[0]);
  return {...layout, order};
}

export function setHidden(layout, id, hidden) {
  const rest = layout.hidden.filter((item) => item !== id);
  return {...layout, hidden: hidden ? [...rest, id] : rest};
}

// `view` is full, status or hidden; null goes back to the tile's own default.
export function setLockedView(layout, id, view) {
  const locked = {...layout.locked};
  if (view === null || view === undefined) delete locked[id];
  else if (LOCKED_VIEWS.includes(view)) locked[id] = view;
  else throw new Error(`The locked view is full, status or hidden, not ${view}`);
  return {...layout, locked};
}

export function setQuietHours(layout, quiet) {
  return {...layout, alerts: {...layout.alerts, quiet_hours: {...layout.alerts.quiet_hours, ...quiet}}};
}

export function setMuted(layout, source, muted) {
  const rest = layout.alerts.muted_sources.filter((item) => item !== source);
  return {...layout, alerts: {...layout.alerts, muted_sources: muted ? [...rest, source].sort() : rest}};
}

export function sameLayout(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}
