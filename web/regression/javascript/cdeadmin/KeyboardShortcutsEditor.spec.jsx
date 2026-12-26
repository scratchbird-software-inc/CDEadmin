/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {act, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {KEYS_SYNC_EVENT} from '../../../pgadmin/static/js/cdeadmin_ui/commands/userKeysSync';
import {commandRegistry} from '../../../pgadmin/static/js/cdeadmin_ui/commands/CommandRegistry';
import {KeyboardShortcutsEditor} from '../../../pgadmin/static/js/cdeadmin_ui/shell/settings/KeyboardShortcutsEditor';
import {
  KEYS_CHANGED_EVENT, USER_KEYS_STORAGE, comboFromEvent, effectiveKeys, keyConflicts, keyRejection, loadUserKeys,
} from '../../../pgadmin/static/js/cdeadmin_ui/commands/KeyboardDispatcher';

const TABLE = {
  schema: 'cdeadmin.keybindings.v1',
  bindings: [
    {id: 'grid.filter', label: 'Open the filter builder', scope: 'grid', key: 'Alt+Shift+F', status: 'active', target: {kind: 'surface'}},
    {id: 'tree.search_objects', label: 'Search objects', scope: 'tree', key: 'Alt+Shift+S', status: 'active', target: {kind: 'tree_role'}},
    {id: 'global.palette', label: 'Command palette', scope: 'global', key: 'Ctrl+K', status: 'active', target: {kind: 'shell'}},
    {id: 'editor.run', label: 'Run the statement', scope: 'editor', key: 'F5', aliases: ['Ctrl+Enter'], status: 'active', target: {kind: 'surface'}},
  ],
};

const key = (init) => ({key: '', code: '', ctrlKey: false, altKey: false, shiftKey: false, metaKey: false, ...init});

describe('key helpers', () => {
  it('reads a key event as a combination, by physical key for letters', () => {
    expect(comboFromEvent(key({key: 'Ƒ', code: 'KeyF', altKey: true, shiftKey: true}))).toBe('Alt+Shift+F');
    expect(comboFromEvent(key({key: 'Delete', code: 'Delete', ctrlKey: true}))).toBe('Ctrl+Delete');
    expect(comboFromEvent(key({key: 'F6', code: 'F6'}))).toBe('F6');
    expect(comboFromEvent(key({key: 'Alt', code: 'AltLeft', altKey: true}))).toBeNull();
  });

  it('refuses keys that would break typing or navigation', () => {
    expect(keyRejection('F7')).toBe('');
    expect(keyRejection('Alt+Shift+F')).toBe('');
    expect(keyRejection('A')).not.toBe('');
    expect(keyRejection('Shift+A')).not.toBe('');
    expect(keyRejection('Tab')).not.toBe('');
  });

  it('finds a clash in the same or a global scope, never across unrelated scopes', () => {
    expect(keyConflicts(TABLE, {}, 'grid.filter', 'Alt+Shift+S')).toEqual([]);          // tree vs grid
    expect(keyConflicts(TABLE, {}, 'grid.filter', 'Ctrl+K').map((b) => b.id)).toEqual(['global.palette']);
    expect(keyConflicts(TABLE, {}, 'editor.run', 'Ctrl+Enter')).toEqual([]);             // its own alias
    expect(keyConflicts(TABLE, {'tree.search_objects': 'Alt+Shift+Y'}, 'grid.filter', 'Alt+Shift+S')).toEqual([]);
  });
});

describe('the user own keys in clash checks', () => {
  const mine = [{id: 'user.a', commandId: 'demo.run', scope: 'grid', key: 'Alt+Shift+J', label: 'Run the demo'}];

  it('a table key cannot take a combination one of the user own keys already uses, in an overlapping scope', () => {
    expect(keyConflicts(TABLE, {}, 'grid.filter', 'Alt+Shift+J', mine).map((b) => b.id)).toEqual(['user.a']);
    expect(keyConflicts(TABLE, {}, 'tree.search_objects', 'Alt+Shift+J', mine)).toEqual([]);   // tree vs grid
  });

  it('a user key cannot take a table key, and is not its own clash', () => {
    expect(keyConflicts(TABLE, {}, 'user.a', 'Alt+Shift+F', mine).map((b) => b.id)).toEqual(['grid.filter']);
    expect(keyConflicts(TABLE, {}, 'user.a', 'Alt+Shift+J', mine)).toEqual([]);
  });
});

describe('a removed key', () => {
  it('leaves the command with no key, frees the combination and keeps the other keys', () => {
    const binding = TABLE.bindings[3];
    expect(effectiveKeys(binding, {'editor.run': ''})).toEqual([]);
    expect(effectiveKeys(binding, {})).toEqual(['F5', 'Ctrl+Enter']);
    expect(keyConflicts(TABLE, {'editor.run': ''}, 'grid.filter', 'F5')).toEqual([]);
  });
});

describe('KeyboardShortcutsEditor', () => {
  const Editor = withTheme(() => (
    <KeyboardShortcutsEditor fetchImpl={() => Promise.resolve({ok: true, json: () => Promise.resolve({success: 1, data: TABLE})})} />
  ));
  beforeEach(() => window.localStorage.clear());

  const open = async () => {
    render(<Editor />);
    await screen.findByText('Open the filter builder');
  };
  const rowOf = (id) => document.querySelector(`[data-binding="${id}"]`);
  const press = (init) => act(() => {
    fireEvent.keyDown(window, key(init));
  });

  it('changes a key by pressing the new one, saves it and tells open dispatchers', async () => {
    const heard = jest.fn();
    window.addEventListener(KEYS_CHANGED_EVENT, heard);
    await open();
    fireEvent.click(rowOf('grid.filter').querySelector('button'));
    press({key: 'G', code: 'KeyG', altKey: true, shiftKey: true});
    await waitFor(() => expect(rowOf('grid.filter')).toHaveTextContent('Alt+Shift+G'));
    expect(rowOf('grid.filter')).toHaveTextContent('default Alt+Shift+F');
    expect(loadUserKeys().overrides).toEqual({'grid.filter': 'Alt+Shift+G'});
    expect(JSON.parse(window.localStorage.getItem(USER_KEYS_STORAGE)).overrides['grid.filter']).toBe('Alt+Shift+G');
    expect(heard).toHaveBeenCalled();
    window.removeEventListener(KEYS_CHANGED_EVENT, heard);
  });

  it('refuses a key another command already uses and names that command', async () => {
    await open();
    fireEvent.click(rowOf('grid.filter').querySelector('button'));
    press({key: 'k', code: 'KeyK', ctrlKey: true});
    expect(await screen.findByText(/already used by "Command palette"/)).toBeInTheDocument();
    expect(loadUserKeys().overrides).toEqual({});
  });

  it('cancels with Escape and resets one key or all of them', async () => {
    await open();
    fireEvent.click(rowOf('grid.filter').querySelector('button'));
    press({key: 'Escape', code: 'Escape'});
    expect(rowOf('grid.filter')).toHaveTextContent('Alt+Shift+F');
    expect(loadUserKeys().overrides).toEqual({});

    window.localStorage.setItem(USER_KEYS_STORAGE, JSON.stringify({overrides: {'grid.filter': 'Alt+Shift+G'}, userBindings: []}));
    document.body.innerHTML = '';
    await open();
    fireEvent.click(screen.getAllByRole('button', {name: 'Reset'})[0]);
    await waitFor(() => expect(loadUserKeys().overrides).toEqual({}));
  });

  describe('your own keys', () => {
    let release;
    beforeEach(() => {
      release = commandRegistry.register({id: 'demo.run', label: 'Run the demo', execute: () => 'ran'});
    });
    afterEach(() => release());

    it('adds a key for a registered command, saves it and refuses a key already in use', async () => {
      const heard = jest.fn();
      window.addEventListener(KEYS_CHANGED_EVENT, heard);
      await open();
      fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Command'}));
      fireEvent.click(screen.getByRole('option', {name: 'Run the demo'}));
      fireEvent.click(screen.getByRole('button', {name: 'Add a key'}));
      press({key: 'F', code: 'KeyF', altKey: true, shiftKey: true});   // the grid filter's key in the default scope chain (global overlaps)
      await waitFor(() => expect(screen.getByText(/already used by/)).toBeInTheDocument());
      expect(loadUserKeys().userBindings).toEqual([]);
      press({key: 'J', code: 'KeyJ', altKey: true, shiftKey: true});
      await waitFor(() => expect(loadUserKeys().userBindings).toHaveLength(1));
      const saved = loadUserKeys().userBindings[0];
      expect(saved).toMatchObject({commandId: 'demo.run', scope: 'global', key: 'Alt+Shift+J', label: 'Run the demo'});
      expect(document.querySelector('[data-test="user-binding-key"]')).toHaveTextContent('Alt+Shift+J');
      expect(heard).toHaveBeenCalled();
      window.removeEventListener(KEYS_CHANGED_EVENT, heard);
    });

    it('narrows the command list by what is typed, keeping the chosen command', async () => {
      const other = commandRegistry.register({id: 'demo.other', label: 'Something else entirely', execute: () => 'x'});
      try {
        await open();
        fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Command'}));
        expect(screen.getAllByRole('option').map((o) => o.textContent.replace('✓', ''))).toEqual(expect.arrayContaining(['Run the demo', 'Something else entirely']));
        fireEvent.click(screen.getByRole('option', {name: 'Run the demo'}));
        fireEvent.change(screen.getByLabelText('Find a command to bind'), {target: {value: 'else'}});
        fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Command'}));
        const names = screen.getAllByRole('option').map((o) => o.textContent.replace('✓', ''));
        expect(names).toContain('Something else entirely');
        expect(names).toContain('Run the demo');   // the chosen one stays
        fireEvent.change(screen.getByLabelText('Find a command to bind'), {target: {value: 'zzzz'}});
        fireEvent.mouseDown(screen.getByRole('combobox', {name: 'Command'}));
        expect(screen.getAllByRole('option').map((o) => o.textContent.replace('✓', ''))).toEqual(['Run the demo']);
      } finally {
        other();
      }
    });

    it('changes and removes one of the user own keys', async () => {
      window.localStorage.setItem(USER_KEYS_STORAGE, JSON.stringify({overrides: {}, userBindings: [
        {id: 'user.a', commandId: 'demo.run', scope: 'global', key: 'Alt+Shift+J', label: 'Run the demo'},
      ]}));
      await open();
      const row = document.querySelector('[data-user-binding="user.a"]');
      fireEvent.click(within(row).getByRole('button', {name: 'Change'}));
      press({key: 'L', code: 'KeyL', altKey: true, shiftKey: true});
      await waitFor(() => expect(loadUserKeys().userBindings[0].key).toBe('Alt+Shift+L'));
      fireEvent.click(within(document.querySelector('[data-user-binding="user.a"]')).getByRole('button', {name: 'Remove'}));
      await waitFor(() => expect(loadUserKeys().userBindings).toEqual([]));
      expect(document.querySelector('[data-user-binding="user.a"]')).toBeNull();
    });
  });

  it('narrows the table of keys by what is typed in its search box', async () => {
    await open();
    fireEvent.change(screen.getByLabelText('Find a command or key'), {target: {value: 'palette'}});
    await waitFor(() => expect(rowOf('grid.filter')).toBeNull());
    expect(rowOf('global.palette')).not.toBeNull();
  });

  it('shows the keys that arrive from the server after it opened, and warns when the server refuses a save', async () => {
    await open();
    expect(rowOf('grid.filter')).toHaveTextContent('Alt+Shift+F');
    act(() => {
      window.localStorage.setItem(USER_KEYS_STORAGE, JSON.stringify({overrides: {'grid.filter': 'Alt+Shift+Y'}, userBindings: []}));
      window.dispatchEvent(new Event(KEYS_CHANGED_EVENT));
    });
    await waitFor(() => expect(rowOf('grid.filter')).toHaveTextContent('Alt+Shift+Y'));
    expect(screen.queryByText(/did not accept your keys/)).toBeNull();
    act(() => { window.dispatchEvent(new CustomEvent(KEYS_SYNC_EVENT, {detail: {ok: false}})); });
    expect(screen.getByText(/did not accept your keys/)).toBeInTheDocument();
    act(() => { window.dispatchEvent(new CustomEvent(KEYS_SYNC_EVENT, {detail: {ok: true}})); });
    expect(screen.queryByText(/did not accept your keys/)).toBeNull();
  });

  it('removes a key without a replacement, shows it as removed, and restores it with Reset', async () => {
    await open();
    fireEvent.click(within(rowOf('grid.filter')).getByRole('button', {name: 'Remove key'}));
    await waitFor(() => expect(loadUserKeys().overrides).toEqual({'grid.filter': ''}));
    expect(rowOf('grid.filter').querySelector('[data-test="binding-key"]')).toHaveTextContent('No key');
    expect(rowOf('grid.filter')).toHaveTextContent('removed; default Alt+Shift+F');
    expect(within(rowOf('grid.filter')).queryByRole('button', {name: 'Remove key'})).toBeNull();
    fireEvent.click(within(rowOf('grid.filter')).getByRole('button', {name: 'Reset'}));
    await waitFor(() => expect(loadUserKeys().overrides).toEqual({}));
    expect(rowOf('grid.filter').querySelector('[data-test="binding-key"]')).toHaveTextContent('Alt+Shift+F');
  });
});
