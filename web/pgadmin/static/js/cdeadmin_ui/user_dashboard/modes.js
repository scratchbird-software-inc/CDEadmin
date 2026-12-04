/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The four modes of the user dashboard (docs/USER_DASHBOARD.md section 3).
//
//   open       the dashboard is a page among the tabs; everything the user may do
//   resting    the dashboard covers the whole application area; nothing editable
//   locked     only the work area; tiles show only what their locked setting
//              allows; any click or key asks for the password
//   minimised  the window is minimised; the tray carries the status
//
// This file only decides what a mode allows and how modes follow events. It does
// not draw anything and does not touch the shell.

export const MODES = Object.freeze(['open', 'resting', 'locked', 'minimised']);

// Refresh cost: the open interval is set per tile; the others are slower
// (resting and locked) and slowest (minimised). The factors are placeholders
// until the owner confirms the defaults (docs/SPEC_GAP_REGISTER.md, UD decision 3).
export const REFRESH_FACTOR = Object.freeze({
  open: 1, resting: 3, locked: 3, minimised: 12,
});

export function isMode(mode) {
  return MODES.includes(mode);
}

// After a crash or a restart Robin comes back locked on the dashboard, not to an
// empty window; a fresh sign-in opens it.
export function startMode({resumed = false} = {}) {
  return resumed ? 'locked' : 'open';
}

export function refreshSeconds(tile, mode) {
  const base = Number(tile?.cost?.openSeconds);
  if (!Number.isFinite(base) || base <= 0 || !isMode(mode)) return null;
  return base * REFRESH_FACTOR[mode];
}

// Nothing can be edited except in the open mode; the menus, drawers and tab bar
// are shown only there.
export function allowsEditing(mode) {
  return mode === 'open';
}

export function showsChrome(mode) {
  return mode === 'open';
}

// Only the open mode runs a tile's action. While resting, any press returns to the
// user's work first; locked and minimised need the password or the window back.
export function allowsActions(mode) {
  return mode === 'open';
}


// state: {mode, before} where `before` is the mode to return to from minimised.
// events: rest, activity, lock, unlock, minimise, restore.
export function reduceMode(state, event) {
  const {mode, before = 'open'} = state;
  switch (event) {
  case 'rest':
    return mode === 'open' ? {mode: 'resting', before} : state;
  case 'activity':
    return mode === 'resting' ? {mode: 'open', before} : state;
  case 'lock':
    return mode === 'minimised'
      ? {mode: 'minimised', before: 'locked'}
      : {mode: 'locked', before};
  case 'unlock':
    return mode === 'locked' ? {mode: 'open', before} : state;
  case 'minimise':
    return mode === 'minimised' ? state : {mode: 'minimised', before: mode};
  case 'restore':
    return mode === 'minimised' ? {mode: before, before: 'open'} : state;
  default:
    return state;
  }
}

