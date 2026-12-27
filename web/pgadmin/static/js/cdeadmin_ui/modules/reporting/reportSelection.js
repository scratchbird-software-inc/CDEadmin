/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// What the Report Library (the left drawer) and the Reporting work area share: the template chosen, the tab shown, and a counter that moves
// when templates change so the drawer's list follows. A per-window convenience; nothing here is stored.

import {useSyncExternalStore} from 'react';

const INITIAL = {templateId: null, reportId: null, tab: 'home', filter: 'templates', blockId: null, partKey: null, changes: 0};
let state = Object.freeze({...INITIAL});
const listeners = new Set();

export const reportSelection = {
  get: () => state,
  set(patch) {
    state = Object.freeze({...state, ...patch});
    listeners.forEach((listener) => listener());
  },
  changed() { reportSelection.set({changes: state.changes + 1}); },
  subscribe(listener) { listeners.add(listener); return () => listeners.delete(listener); },
  reset() { state = Object.freeze({...INITIAL}); listeners.forEach((listener) => listener()); },
};

export function useReportSelection() {
  return useSyncExternalStore(reportSelection.subscribe, reportSelection.get);
}
