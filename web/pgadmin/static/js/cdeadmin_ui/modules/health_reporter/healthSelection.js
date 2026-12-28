/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the Monitor Navigator (the left drawer) and the Status work area share: the view shown, the host or service chosen, the filters and a counter that
// moves when the lists are read again. A per-window convenience; nothing here is stored.

import {useSyncExternalStore} from 'react';

export const VIEWS = ['home', 'tactical', 'problems', 'hosts', 'services', 'groups', 'outages', 'import', 'configure', 'notifications', 'settings', 'control', 'engine', 'reports', 'containment'];
const INITIAL = {view: 'home', key: null, action: null, cfgKind: 'host', cfgIndex: null, cfgNew: null, unhandled: false, soft: false, search: '', changes: 0};
let state = Object.freeze({...INITIAL});
const listeners = new Set();

export const healthSelection = {
  get: () => state,
  set(patch) {
    state = Object.freeze({...state, ...patch});
    listeners.forEach((listener) => listener());
  },
  changed() { healthSelection.set({changes: state.changes + 1}); },
  subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
  reset() { state = Object.freeze({...INITIAL}); listeners.forEach((listener) => listener()); },
};

export function useHealthSelection() {
  return useSyncExternalStore(healthSelection.subscribe, healthSelection.get);
}
