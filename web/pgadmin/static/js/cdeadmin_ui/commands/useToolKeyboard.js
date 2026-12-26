/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useEffect} from 'react';
import getApiInstance from '../../api_instance';
import {setKeyLabelSource} from './keyLabels';
import {KEYS_CHANGED_EVENT, KeyboardDispatcher, USER_KEYS_STORAGE, createScopeTracker, loadUserKeys} from './KeyboardDispatcher';

const KEYBINDINGS_URL = '/cdeadmin/api/ui/keybindings';

/**
 * The shared key table for a tool that runs in its own window (the debugger is an iframe), where the project shell's
 * dispatcher is not listening. Only keys that target a tool (registerToolKeys) can run here; the rest stay free.
 * `notify(message)` shows a disabled reason.
 */
export function useToolKeyboard(notify) {
  useEffect(() => {
    const dispatcher = new KeyboardDispatcher({table: {bindings: []}, user: loadUserKeys(), notify: (message) => notify?.(message)});
    let live = true;
    let loadedTable = {bindings: []};
    let request = null;
    try {
      request = getApiInstance()?.get?.(KEYBINDINGS_URL);
    } catch {
      request = null;
    }
    Promise.resolve(request).then((response) => {
      const table = response?.data?.data;
      if(live && response?.data?.success === 1 && Array.isArray(table?.bindings)) {
        loadedTable = table;
        setKeyLabelSource(table, loadUserKeys());
        dispatcher.setTable(table, loadUserKeys());
      }
    }).catch(() => {});
    const onKeysChanged = () => {
      setKeyLabelSource(loadedTable, loadUserKeys());
      dispatcher.setTable(loadedTable, loadUserKeys());
    };
    window.addEventListener(KEYS_CHANGED_EVENT, onKeysChanged);
    // Another window of the same app (the debugger runs in a frame) hears the change through storage.
    const onStorage = (event) => {
      if(event.key === USER_KEYS_STORAGE) onKeysChanged();
    };
    window.addEventListener('storage', onStorage);
    const scopes = createScopeTracker(window);
    const onKeyDown = (event) => {
      dispatcher.handle(event, scopes.scopeFor(event)).catch(() => {});
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      live = false;
      scopes.dispose();
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener(KEYS_CHANGED_EVENT, onKeysChanged);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
}
