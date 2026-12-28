/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the Design Navigator (the left drawer) and the Design & Planning work area share: the open item (a model or a cube), or a planned surface chosen to read about, and a counter
// that moves when designs change so the Home follows. A per-window convenience; nothing here is stored.

import {useSyncExternalStore} from 'react';

const INITIAL = {tab: 'home', open: null, planned: null, changes: 0};
let state = Object.freeze({...INITIAL});
const listeners = new Set();

export const designSelection = {
  get: () => state,
  set(patch) { state = Object.freeze({...state, ...patch}); listeners.forEach((l) => l()); },
  // An item opened from the navigator or the Home: {kind: 'erd' | 'cube', projectId, designId, name}.
  openItem(item) { designSelection.set({tab: 'item', open: item, planned: null}); },
  showDocuments() { designSelection.set({tab: 'documents', planned: null}); },
  showDictionary() { designSelection.set({tab: 'dictionary', planned: null}); },
  openPlanned(id) { designSelection.set({tab: 'planned', planned: id}); },
  home() { designSelection.set({tab: 'home'}); },
  closeItem() { designSelection.set({tab: 'home', open: null}); },
  changed() { designSelection.set({changes: state.changes + 1}); },
  subscribe(l) { listeners.add(l); return () => listeners.delete(l); },
  reset() { state = Object.freeze({...INITIAL}); listeners.forEach((l) => l()); },
};

export function useDesignSelection() { return useSyncExternalStore(designSelection.subscribe, designSelection.get); }
