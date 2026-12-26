import {
  KEYS_CHANGED_EVENT, USER_KEYS_STORAGE, loadUserKeys, saveUserKeys, setUserKeysSink,
} from 'sources/cdeadmin_ui/commands/KeyboardDispatcher';
import {KEYS_SYNC_EVENT, pullUserKeys, pushUserKeys, startUserKeysSync} from 'sources/cdeadmin_ui/commands/userKeysSync';

const memory = () => {
  const store = {};
  return {getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; }, store};
};
const answer = (body, ok = true) => jest.fn(() => Promise.resolve({ok, json: () => Promise.resolve(body)}));
const MINE = {overrides: {'grid.filter': 'Alt+Shift+G'}, userBindings: [{id: 'user.a', commandId: 'x.y', scope: 'global', key: 'Alt+Shift+J', label: 'X'}]};

afterEach(() => setUserKeysSink(null));

describe('a save of the user keys reaches the server', () => {
  it('sends the keys as the keybindings preference, with the CSRF header the page has', async () => {
    window.pgAdmin = {csrf_token_header: 'X-Test', csrf_token: 'tok'};
    const fetchImpl = answer({});
    expect(await pushUserKeys(MINE, fetchImpl)).toBe(true);
    const [url, init] = fetchImpl.mock.calls[0];
    expect(url).toBe('/cdeadmin/api/shell/preferences');
    expect(init.method).toBe('PUT');
    expect(init.headers['X-Test']).toBe('tok');
    expect(JSON.parse(init.body)).toEqual({preferences: {keybindings: MINE}});
    delete window.pgAdmin;
  });

  it('reports a refusal or an unreachable server as not accepted', async () => {
    expect(await pushUserKeys(MINE, answer({}, false))).toBe(false);
    expect(await pushUserKeys(MINE, jest.fn(() => Promise.reject(new Error('down'))))).toBe(false);
  });

  it('saveUserKeys sends each save, in order, and tells the page whether the server accepted it', async () => {
    const calls = [];
    const fetchImpl = jest.fn((url, init) => { calls.push(JSON.parse(init.body).preferences.keybindings.overrides); return Promise.resolve({ok: calls.length < 3}); });
    const heard = [];
    const onSync = (event) => heard.push(event.detail.ok);
    window.addEventListener(KEYS_SYNC_EVENT, onSync);
    const stop = startUserKeysSync({fetchImpl});
    const storage = memory();
    saveUserKeys({overrides: {a: 'F7'}}, storage);
    saveUserKeys({overrides: {a: 'F8'}}, storage);
    saveUserKeys({overrides: {}}, storage);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(calls).toEqual([{a: 'F7'}, {a: 'F8'}, {}]);
    expect(heard).toEqual([true, true, false]);
    stop();
    saveUserKeys({overrides: {b: 'F9'}}, storage);
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(fetchImpl).toHaveBeenCalledTimes(3);   // stopped: no more sends
    window.removeEventListener(KEYS_SYNC_EVENT, onSync);
  });
});

describe('this browser follows the server', () => {
  it('takes the keys the server has, tells open dispatchers, and does not send them back', async () => {
    const storage = memory();
    const heard = jest.fn();
    window.addEventListener(KEYS_CHANGED_EVENT, heard);
    const fetchImpl = answer({preferences: {keybindings: MINE}});
    expect(await pullUserKeys({fetchImpl, storage})).toBe('server');
    expect(loadUserKeys(storage)).toEqual(MINE);
    expect(heard).toHaveBeenCalledTimes(1);
    expect(fetchImpl).toHaveBeenCalledTimes(1);   // a read only
    expect(await pullUserKeys({fetchImpl, storage})).toBe('same');
    expect(heard).toHaveBeenCalledTimes(1);
    window.removeEventListener(KEYS_CHANGED_EVENT, heard);
  });

  it('the server wins over keys left in this browser', async () => {
    const storage = memory();
    storage.setItem(USER_KEYS_STORAGE, JSON.stringify({overrides: {old: 'F6'}, userBindings: []}));
    await pullUserKeys({fetchImpl: answer({preferences: {keybindings: {overrides: {}, userBindings: []}}}), storage});
    expect(loadUserKeys(storage)).toEqual({overrides: {}, userBindings: []});
  });

  it('uploads keys made before the server kept them, once', async () => {
    const storage = memory();
    storage.setItem(USER_KEYS_STORAGE, JSON.stringify(MINE));
    const fetchImpl = jest.fn((url, init) => Promise.resolve({ok: true, json: () => Promise.resolve({preferences: {}}), method: init?.method}));
    expect(await pullUserKeys({fetchImpl, storage})).toBe('uploaded');
    expect(fetchImpl.mock.calls.map(([, init]) => init?.method ?? 'GET')).toEqual(['GET', 'PUT']);
    expect(JSON.parse(fetchImpl.mock.calls[1][1].body).preferences.keybindings).toEqual(MINE);
  });

  it('does nothing when neither side has keys, and leaves the keys alone when the server cannot be read', async () => {
    const storage = memory();
    expect(await pullUserKeys({fetchImpl: answer({preferences: {}}), storage})).toBe('none');
    storage.setItem(USER_KEYS_STORAGE, JSON.stringify(MINE));
    expect(await pullUserKeys({fetchImpl: answer({}, false), storage})).toBe('failed');
    expect(await pullUserKeys({fetchImpl: jest.fn(() => Promise.reject(new Error('down'))), storage})).toBe('failed');
    expect(loadUserKeys(storage)).toEqual(MINE);
  });
});
