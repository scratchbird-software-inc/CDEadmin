/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the Streams drawer, the work area and the right drawer of the Data Developer share: the surface shown (home, testdata, copy, or a status page), the engine whose limits are shown, and a
// counter that moves when the streams change. A per-window convenience; nothing here is stored.

import {useSyncExternalStore} from 'react';

const INITIAL = {tab: 'home', status: null, engine: null, changes: 0};
let state = Object.freeze({...INITIAL});
const listeners = new Set();

export const developerSelection = {
  get: () => state,
  set(patch) { state = Object.freeze({...state, ...patch}); listeners.forEach((l) => l()); },
  home() { developerSelection.set({tab: 'home'}); },
  show(tab) { developerSelection.set({tab, status: null}); },
  showStatus(id) { developerSelection.set({tab: 'status', status: id}); },
  chooseEngine(engine) { developerSelection.set({engine}); },
  changed() { developerSelection.set({changes: state.changes + 1}); },
  subscribe(l) { listeners.add(l); return () => listeners.delete(l); },
  reset() { state = Object.freeze({...INITIAL}); listeners.forEach((l) => l()); },
};

export function useDeveloperSelection() { return useSyncExternalStore(developerSelection.subscribe, developerSelection.get); }
