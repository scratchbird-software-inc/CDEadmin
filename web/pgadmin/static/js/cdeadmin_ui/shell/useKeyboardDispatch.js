/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {useEffect, useRef} from 'react';
import gettext from 'sources/gettext';
import getApiInstance from '../../api_instance';
import {commandRegistry} from '../commands/CommandRegistry';
import {setKeyLabelSource} from '../commands/keyLabels';
import {KEYS_CHANGED_EVENT, KeyboardDispatcher, USER_KEYS_STORAGE, createScopeTracker, loadUserKeys} from '../commands/KeyboardDispatcher';
import {treeKeys} from '../commands/treeKeyProvider';
import {pullUserKeys, startUserKeysSync} from '../commands/userKeysSync';

const KEYBINDINGS_URL = '/cdeadmin/api/ui/keybindings';

// The key table speaks of the Run menu (the menu taxonomy's name); the SQL editor keeps its menu under the name Query. A
// window without a menu of the asked name opens its stand-in, if the name has one.
export const MENU_STAND_INS = Object.freeze({run: ['query']});

export function openMenuByName(name) {
  const bar = document.querySelector('[role="menubar"]');
  if(!bar) return false;
  for(const candidate of [name, ...(MENU_STAND_INS[name] || [])]) {
    const trigger = [...bar.querySelectorAll('[data-menu-name]')].find((el) => el.getAttribute('data-menu-name') === candidate);
    if(trigger) {
      trigger.focus();
      trigger.click();
      return true;
    }
  }
  return false;
}

// Until the shared table arrives (or if it cannot), the palette key still works.
export const FALLBACK_TABLE = Object.freeze({
  schema: 'cdeadmin.keybindings.v1',
  bindings: Object.freeze([Object.freeze({
    id: 'shell.command_palette', label: 'Open the command palette', scope: 'global', key: 'Ctrl+K',
    aliases: Object.freeze(['Meta+K']), inherited: Object.freeze([]), status: 'active',
    target: Object.freeze({kind: 'shell', action: 'command_palette'}),
  })]),
  retired: Object.freeze([]),
});

/**
 * One keydown listener for the project shell (G-2). The default keys come from the shared table; the
 * handlers below are the shell's own actions. Tree keys are answered by the tree (treeKeyProvider).
 */
/* The Add button of the grid being edited in the open form: the focused grid first, else the first one that can add. */
export function addGridRow(event, notify) {
  const dialog = event?.target?.closest?.('[role="dialog"]') || document.querySelector('[role="dialog"]');
  const addOf = (grid) => grid?.querySelector('[data-cdeadmin-qa-key$=".add"]');
  const grids = [...(dialog?.querySelectorAll('[data-cdeadmin-qa-key^="object-editor.grid."]') ?? [])];
  const own = event?.target?.closest?.('[data-cdeadmin-qa-key^="object-editor.grid."]');
  const add = addOf(own) || addOf(grids.find((grid) => addOf(grid) && !addOf(grid).disabled));
  if(!add || add.disabled) {
    notify(gettext('This form has no grid you can add a row to.'));
    return false;
  }
  add.click();
  return true;
}

export function useKeyboardDispatch({actionsRegistry, instancesRef, focusedIdRef, focusInstance, closeInstance, togglePalette, notify, runFetch = null}) {
  const latest = useRef({});
  latest.current = {actionsRegistry, instancesRef, focusedIdRef, focusInstance, closeInstance, togglePalette, notify, runFetch};

  useEffect(() => {
    const call = () => latest.current;
    const cycle = (step) => {
      const {instancesRef: list, focusedIdRef: focused, focusInstance: focus} = call();
      const docked = list.current.filter((item) => !item.detached);
      if(docked.length < 2) return;
      const index = docked.findIndex((item) => item.instanceId === focused.current);
      focus(docked[(index + step + docked.length) % docked.length].instanceId);
    };
    const shell = {
      focus_tree: () => {
        const tree = document.getElementById('id-object-explorer') || document.querySelector('[role="tree"]');
        (document.querySelector('[role="treeitem"][aria-selected="true"]') || tree)?.focus();
      },
      close_tab: () => call().closeInstance(call().focusedIdRef.current),
      tab_previous: () => cycle(-1),
      tab_next: () => cycle(1),
      command_palette: () => call().togglePalette(),
      form_add_row: (event) => addGridRow(event, call().notify),
      menu: openMenuByName,
    };
    const dispatcher = new KeyboardDispatcher({
      table: FALLBACK_TABLE, shell, tree: treeKeys, commands: commandRegistry, user: loadUserKeys(),
      actions: {
        getActiveInstance: () => call().actionsRegistry?.getActiveInstance?.(),
        has: (id) => call().actionsRegistry?.has?.(id),
        resolve: (id) => call().actionsRegistry.resolve(id),
        execute: (id) => call().actionsRegistry.execute(id),
      },
      notify: (message) => call().notify(message),
    });
    let live = true;
    let loadedTable = FALLBACK_TABLE;
    // The table is optional at mount: without an API (or without an answer) the palette key still works.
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
      call().actionsRegistry?.refresh?.();
    };
    window.addEventListener(KEYS_CHANGED_EVENT, onKeysChanged);
    // The user's keys live on the server; this browser's copy is brought in line once, and every later save goes up.
    // The shell's own fetch is used, so its session, CSRF header and test doubles apply.
    const fetchImpl = (...args) => call().runFetch?.(...args);
    const stopSync = startUserKeysSync({fetchImpl});
    pullUserKeys({fetchImpl}).catch(() => {});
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
      stopSync();
      scopes.dispose();
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener(KEYS_CHANGED_EVENT, onKeysChanged);
      window.removeEventListener('storage', onStorage);
    };
  }, []);
}
