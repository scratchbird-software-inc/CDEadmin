/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Hand-off of a navigator context-menu design shortcut ("Design from this
// database", "New cube from this table", "New screen mesh from this table",
// "Where used") to the designer navigator that acts on it.  The designer
// application may not be mounted yet when the menu item runs, so a posted
// shortcut is kept until a navigator takes it; one that is already mounted
// receives it as an event and claims it so it is not replayed on a later mount.

export const DESIGN_SHORTCUT_EVENT = 'cdeadmin:design-shortcut';

let pending = [];

export function postDesignShortcut(detail) {
  pending.push(detail);
  window.dispatchEvent(new CustomEvent(DESIGN_SHORTCUT_EVENT, {detail}));
}

// Mark a shortcut received as an event as handled.
export function claimDesignShortcut(detail) {
  pending = pending.filter((item) => item !== detail);
}

// Remove and return the waiting shortcuts of the given kinds.
export function takePendingDesignShortcuts(kinds) {
  const taken = pending.filter((item) => kinds.includes(item?.design_shortcut));
  pending = pending.filter((item) => !taken.includes(item));
  return taken;
}

export function resetDesignShortcutsForTests() {
  pending = [];
}
