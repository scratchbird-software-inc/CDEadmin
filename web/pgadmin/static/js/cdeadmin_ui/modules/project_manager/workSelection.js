/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the Project Manager's left drawer (the Work Navigator) and its work area share: the asset type chosen, the tab shown and a
// counter that moves when assets change, so the drawer's counts follow. A per-window convenience; nothing here is stored.

import {useSyncExternalStore} from 'react';

let state = Object.freeze({typeId: null, projectId: null, projectName: '', tab: 'home', asset: null, changes: 0});
const listeners = new Set();

export const workSelection = {
  get: () => state,
  set(patch) {
    state = Object.freeze({...state, ...patch});
    listeners.forEach((listener) => listener());
  },
  changed() { workSelection.set({changes: state.changes + 1}); },
  subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
  reset() { state = Object.freeze({typeId: null, projectId: null, projectName: '', tab: 'home', asset: null, changes: 0}); listeners.forEach((listener) => listener()); },
};

export function useWorkSelection() {
  return useSyncExternalStore(workSelection.subscribe, workSelection.get);
}
