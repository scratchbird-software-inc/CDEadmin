/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Editing the user's own layout of the dashboard in the Customise view (docs/USER_DASHBOARD.md
// sections 5 and 10): move a tile, show or hide it, set what it shows while locked, set quiet hours
// and mutes. These only change the draft the person is editing. The host validates and keeps the
// layout, completes it, orders the tiles, applies the hidden ones and the locked views
// (web/pgadmin/cdeadmin/user_dashboard/layout.py, view.py).

import {LOCKED_VIEWS} from './tileContract';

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
