/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {
  KEYS_CHANGED_EVENT, USER_KEYS_STORAGE, loadUserKeys, setUserKeysSink,
} from './KeyboardDispatcher';

/*
 * A user's own keys follow the user, not the browser (G-2). The server keeps them with the user's other preferences
 * (`keybindings`, PUT/GET /cdeadmin/api/shell/preferences); this browser keeps a copy so keys work before the server
 * answers and when it cannot be reached. The server's copy wins when it has one; a user who has keys here and none on the
 * server (made before the server kept them) gets them uploaded once.
 */
export const KEYS_SYNC_EVENT = 'cdeadmin:keys-sync';
const PREFERENCES_URL = '/cdeadmin/api/shell/preferences';

function csrfHeaders() {
  if(typeof window === 'undefined') return {};
  const pgAdmin = window.pgAdmin;
  const name = pgAdmin?.csrf_token_header || 'X-pgA-CSRFToken';
  const token = pgAdmin?.csrf_token || document?.querySelector?.('meta[name="csrf-token"]')?.getAttribute('content') || '';
  return token ? {[name]: token} : {};
}

function report(ok) {
  globalThis.window?.dispatchEvent?.(new CustomEvent(KEYS_SYNC_EVENT, {detail: {ok}}));
}

const shape = (keys) => ({overrides: keys?.overrides ?? {}, userBindings: keys?.userBindings ?? []});
const isEmpty = (keys) => !Object.keys(keys.overrides).length && !keys.userBindings.length;

/** Sends the user's keys to the server; true when it accepted them. */
export async function pushUserKeys(keys, fetchImpl = globalThis.fetch) {
  try {
    const response = await fetchImpl(PREFERENCES_URL, {
      method: 'PUT',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', ...csrfHeaders()},
      body: JSON.stringify({preferences: {keybindings: shape(keys)}}),
    });
    return Boolean(response?.ok);
  } catch {
    return false;
  }
}

/**
 * Brings this browser's keys in line with the server's. Returns 'server' (the server's keys replaced this browser's),
 * 'same', 'uploaded' (this browser's keys went up because the server had none), 'none' or 'failed'.
 */
export async function pullUserKeys({fetchImpl = globalThis.fetch, storage = globalThis.localStorage} = {}) {
  let stored;
  try {
    const response = await fetchImpl(PREFERENCES_URL, {credentials: 'same-origin'});
    if(!response?.ok) return 'failed';
    stored = (await response.json())?.preferences?.keybindings;
  } catch {
    return 'failed';
  }
  const local = shape(loadUserKeys(storage));
  if(stored && typeof stored === 'object') {
    const remote = shape(stored);
    if(JSON.stringify(remote) === JSON.stringify(local)) return 'same';
    // Written straight to storage: going through saveUserKeys would send the server's own copy back to it.
    storage?.setItem(USER_KEYS_STORAGE, JSON.stringify(remote));
    globalThis.window?.dispatchEvent?.(new Event(KEYS_CHANGED_EVENT));
    return 'server';
  }
  if(isEmpty(local)) return 'none';
  return (await pushUserKeys(local, fetchImpl)) ? 'uploaded' : 'failed';
}

/** Makes every save of the user's keys reach the server, one after another; returns the function that stops that. */
export function startUserKeysSync({fetchImpl = globalThis.fetch} = {}) {
  let chain = Promise.resolve();
  setUserKeysSink((keys) => {
    chain = chain.then(() => pushUserKeys(keys, fetchImpl)).then(report);
  });
  return () => setUserKeysSink(null);
}
