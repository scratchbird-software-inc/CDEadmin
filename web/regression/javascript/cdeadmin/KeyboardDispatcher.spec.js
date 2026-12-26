import {
  KeyboardDispatcher, parseCombo, eventMatches, scopeOfTarget, findRoleActions, loadUserKeys, saveUserKeys, createScopeTracker,
} from 'sources/cdeadmin_ui/commands/KeyboardDispatcher';
import {registerToolKeys} from 'sources/cdeadmin_ui/commands/toolKeys';
import {CommandRegistry} from 'sources/cdeadmin_ui/commands/CommandRegistry';
import table from '../../../pgadmin/cdeadmin/ui_descriptors/keybindings.json';

const press = (init) => {
  const event = {
    ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, key: '', code: '',
    defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, ...init,
  };
  return event;
};
const node = (actions) => ({item: {id: 1}, itemData: {cde_context_actions: [{}], _type: 'cde_resource'}, actions});

function build({selected, actions, notify = jest.fn(), shell = {}, tree = {}} = {}) {
  return {
    notify,
    dispatcher: new KeyboardDispatcher({
      table, notify, shell,
      tree: {selected: () => selected, actions: () => actions, refresh: jest.fn(), openActionsMenu: jest.fn(), ...tree},
    }),
  };
}

describe('the key table', () => {
  it('parses every default and alias', () => {
    table.bindings.forEach((binding) => {
      [binding.key, ...(binding.aliases || [])].forEach((key) => expect(() => parseCombo(key)).not.toThrow());
    });
  });

  it('matches punctuation and letters on the physical key, not the character produced', () => {
    const combo = parseCombo('Alt+Shift+[');
    expect(eventMatches(combo, press({altKey: true, shiftKey: true, key: '{', code: 'BracketLeft'}))).toBe(true);
    const letter = parseCombo('Alt+Shift+E');
    expect(eventMatches(letter, press({altKey: true, shiftKey: true, key: '´', code: 'KeyE'}))).toBe(true);
    expect(eventMatches(letter, press({altKey: true, key: 'e', code: 'KeyE'}))).toBe(false);
  });

  it('treats Mod as Ctrl or Cmd and matches named keys', () => {
    expect(eventMatches(parseCombo('Mod+Enter'), press({metaKey: true, key: 'Enter', code: 'Enter'}))).toBe(true);
    expect(eventMatches(parseCombo('Mod+Enter'), press({ctrlKey: true, key: 'Enter', code: 'Enter'}))).toBe(true);
    expect(eventMatches(parseCombo('F5'), press({key: 'F5', code: 'F5'}))).toBe(true);
    expect(eventMatches(parseCombo('Shift+F7'), press({shiftKey: true, key: 'F7'}))).toBe(true);
  });
});

describe('scopes', () => {
  it('follows the focused element', () => {
    document.body.innerHTML = '<div role="tree"><span id="a"></span></div><div class="cm-editor"><i id="b"></i></div><p id="c"></p>' +
      '<div data-cdeadmin-scope="grid"><b id="d"></b></div>';
    expect(scopeOfTarget(document.getElementById('a'))).toBe('tree');
    expect(scopeOfTarget(document.getElementById('b'))).toBe('editor');
    expect(scopeOfTarget(document.getElementById('c'))).toBe('global');
    expect(scopeOfTarget(document.getElementById('d'))).toBe('grid');
  });
});

describe('scope tracker', () => {
  it('answers for a key aimed at the page body with the area last used', () => {
    document.body.innerHTML = '<div role="tree"><span id="leaf"></span></div>';
    const tracker = createScopeTracker(window);
    document.getElementById('leaf').dispatchEvent(new Event('pointerdown', {bubbles: true}));
    expect(tracker.scopeFor({target: document.body})).toBe('tree');
    expect(tracker.scopeFor({target: document.getElementById('leaf')})).toBe('tree');
    document.body.dispatchEvent(new Event('pointerdown', {bubbles: true}));
    expect(tracker.scopeFor({target: document.body})).toBe('global');
    tracker.dispose();
  });
});

describe('tree keys', () => {
  const alt = (code, key) => press({altKey: true, shiftKey: true, code, key});

  it('runs the action the selected node declares for the role', async () => {
    const execute = jest.fn();
    const {dispatcher} = build({
      selected: node(), actions: [{id: 'resource.firebird.table.inspect', enabled: true, execute}],
    });
    const event = alt('KeyE', 'E');
    await expect(dispatcher.handle(event, 'tree')).resolves.toBe(true);
    expect(execute).toHaveBeenCalled();
    expect(event.defaultPrevented).toBe(true);
  });

  it('prefers the exact role over a script that merely ends the same way', () => {
    const found = findRoleActions([
      {id: 'resource.postgresql.role.script_drop', enabled: true},
      {id: 'resource.postgresql.role.drop', enabled: true},
    ], ['drop']);
    expect(found.map((a) => a.id)).toEqual(['resource.postgresql.role.drop']);
  });

  it('Alt+Shift+S runs the node\'s own Search Objects action, and says why a role has none', async () => {
    const execute = jest.fn();
    const database = build({selected: node([]), actions: [
      {id: 'database.postgresql.search_objects', enabled: true, execute},
      {id: 'database.postgresql.maintenance', enabled: true},
    ]});
    await database.dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyS', key: 'S'}), 'tree');
    expect(execute).toHaveBeenCalledTimes(1);

    const role = build({selected: node([]), actions: [{id: 'resource.postgresql.role.drop', enabled: true}]});
    await role.dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyS', key: 'S'}), 'tree');
    expect(role.notify).toHaveBeenCalledWith('Select a database, schema or table to search its objects.');
  });

  it('fills the roles of a real role node, whose editor entries come from the descriptor', () => {
    const actions = [
      {id: 'family-editor-edit', enabled: true}, {id: 'family-editor-drop', enabled: true},
      {id: 'provider-category-object', children: [
        {id: 'resource.postgresql.role.query'}, {id: 'resource.postgresql.role.browse'}, {id: 'resource.postgresql.role.inspect'}]},
      {id: 'provider-category-generate_sql', children: [{id: 'resource.postgresql.role.generate_sql_ddl_drop'}]},
      {id: 'provider-category-operations', children: [{id: 'resource.postgresql.role.drop-owned'}]},
    ];
    const ids = (suffixes) => findRoleActions(actions, suffixes).map((a) => a.id);
    expect(ids(['drop'])).toEqual(['family-editor-drop']);
    expect(ids(['properties', 'edit', 'inspect'])).toEqual(['family-editor-edit']);
    expect(ids(['studio', 'query'])).toEqual(['resource.postgresql.role.query']);
    expect(ids(['browse_data'])).toEqual([]);
    expect(ids(['create'])).toEqual([]);
    expect(findRoleActions([{id: 'family-editor-create-table'}, {id: 'family-editor-create-view'}], ['create'])).toHaveLength(2);
  });

  it('finds the role inside a menu category and prefers the first suffix', () => {
    const found = findRoleActions([{id: 'provider-category-object', children: [
      {id: 'resource.mysql.table.inspect', enabled: true}, {id: 'database-target-properties', enabled: true},
    ]}], ['properties', 'edit', 'inspect']);
    expect(found.map((a) => a.id)).toEqual(['database-target-properties']);
  });

  it('says why a declared action is disabled and does not run it', async () => {
    const execute = jest.fn();
    const {dispatcher, notify} = build({
      selected: node(), actions: [{id: 'resource.sqlite.table.drop', enabled: false, disabledReason: 'The database is read only.', execute}],
    });
    await dispatcher.handle(alt('KeyD', 'D'), 'tree');
    expect(execute).not.toHaveBeenCalled();
    expect(notify).toHaveBeenCalledWith('The database is read only.');
  });

  it('says so when the node declares no such action, still claiming the key', async () => {
    const {dispatcher, notify} = build({selected: node(), actions: [{id: 'resource.duckdb.table.inspect', enabled: true, execute: jest.fn()}]});
    const event = alt('KeyG', 'G');
    await expect(dispatcher.handle(event, 'tree')).resolves.toBe(true);
    expect(event.defaultPrevented).toBe(true);
    expect(notify).toHaveBeenCalledWith('This engine declares no debugger for this object.');
  });

  it('opens the action menu when several actions fill a role', async () => {
    const openActionsMenu = jest.fn();
    const {dispatcher} = build({
      selected: node(), actions: [{id: 'resource.mysql.table.create', enabled: true, execute: jest.fn()},
        {id: 'resource.mysql.view.create', enabled: true, execute: jest.fn()}],
      tree: {openActionsMenu},
    });
    await dispatcher.handle(alt('KeyN', 'N'), 'tree');
    expect(openActionsMenu).toHaveBeenCalled();
  });

  it('leaves the key alone for a node of the inherited tree', async () => {
    const {dispatcher} = build({selected: {item: {}, itemData: {_type: 'table'}}, actions: []});
    const event = alt('KeyE', 'E');
    await expect(dispatcher.handle(event, 'tree')).resolves.toBe(false);
    expect(event.defaultPrevented).toBe(false);
  });

  it('refreshes the node on F5 in the tree only', async () => {
    const refresh = jest.fn();
    const {dispatcher} = build({selected: node(), actions: [], tree: {refresh}});
    const event = press({key: 'F5', code: 'F5'});
    await expect(dispatcher.handle(event, 'global')).resolves.toBe(false);
    expect(event.defaultPrevented).toBe(false);
    await expect(dispatcher.handle(press({key: 'F5', code: 'F5'}), 'tree')).resolves.toBe(true);
    expect(refresh).toHaveBeenCalledWith({id: 1});
  });
});

describe('shell keys', () => {
  it('opens a menu by name and lets the shell handle tabs and the palette', async () => {
    const menu = jest.fn();
    const tab_next = jest.fn();
    const command_palette = jest.fn();
    const {dispatcher} = build({shell: {menu, tab_next, command_palette}});
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F'}), 'global');
    expect(menu).toHaveBeenCalledWith('system');
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'BracketRight', key: '}'}), 'global');
    expect(tab_next).toHaveBeenCalled();
    await dispatcher.handle(press({ctrlKey: true, key: 'k', code: 'KeyK'}), 'global');
    await dispatcher.handle(press({ctrlKey: true, shiftKey: true, key: 'F', code: 'KeyF'}), 'global');
    expect(command_palette).toHaveBeenCalledTimes(2);
  });

  it('does not take Ctrl+K for Format SQL: the editor key is Alt+Shift+K', async () => {
    const format = table.bindings.find((b) => b.id === 'editor.format_sql');
    expect(format.key).toBe('Alt+Shift+K');
  });

  it('says so when the window has no such menu', async () => {
    const {dispatcher, notify} = build({shell: {menu: () => false}});
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'Digit1', key: '!'}), 'global');
    expect(notify).toHaveBeenCalledWith('There is no edit menu in this window.');
  });

  it('opens the Object menu on Alt+Shift+O', async () => {
    const menu = jest.fn(() => true);
    const {dispatcher} = build({shell: {menu}});
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyO', key: 'O'}), 'global');
    expect(menu).toHaveBeenCalledWith('object');
  });

  it('ignores events another handler already took', async () => {
    const menu = jest.fn();
    const {dispatcher} = build({shell: {menu}});
    const event = press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F', defaultPrevented: true});
    await expect(dispatcher.handle(event, 'global')).resolves.toBe(false);
    expect(menu).not.toHaveBeenCalled();
  });

  it('lets the narrower scope win: Alt+Shift+F in the grid is the filter, not the System menu', () => {
    const {dispatcher} = build({});
    const event = press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F'});
    expect(dispatcher.candidates(event, 'grid').map((r) => r.binding.id)).toEqual(['grid.filter', 'shell.menu_system']);
    // a grid without the filter command skips, and the wider scope answers
  });
});

describe('surface keys', () => {
  const registry = (ids, active = 'inst-1') => {
    const known = new Map(Object.entries(ids));
    return {
      getActiveInstance: () => active,
      has: (id) => known.has(id),
      resolve: (id) => ({id, enabled: known.get(id).enabled !== false, text: known.get(id).text || id}),
      execute: jest.fn(async () => ({})),
    };
  };
  const run = async (actions, init, scope, target) => {
    const notify = jest.fn();
    const dispatcher = new KeyboardDispatcher({table, notify, actions});
    const event = press({...init, target});
    const claimed = await dispatcher.handle(event, scope);
    return {claimed, event, notify};
  };

  it('runs the focused grid\'s command on F6', async () => {
    const actions = registry({'ds.inst-1.commit': {}});
    const out = await run(actions, {key: 'F6', code: 'F6'}, 'grid');
    expect(out.claimed).toBe(true);
    expect(out.event.defaultPrevented).toBe(true);
    expect(actions.execute).toHaveBeenCalledWith('ds.inst-1.commit');
  });

  it('falls back to the other surface when the active one has the command (SQL results grid)', async () => {
    const actions = registry({'sql-surf.inst-1.commit': {}});
    await run(actions, {key: 'F6', code: 'F6'}, 'grid');
    expect(actions.execute).toHaveBeenCalledWith('sql-surf.inst-1.commit');
  });

  it('says why a present command cannot run', async () => {
    const actions = registry({'sql-surf.inst-1.cancel': {enabled: false}});
    const out = await run(actions, {altKey: true, shiftKey: true, key: 'C', code: 'KeyC'}, 'editor');
    expect(actions.execute).not.toHaveBeenCalled();
    expect(out.notify).toHaveBeenCalledWith('Nothing is running to cancel.');
  });

  it('leaves the key alone when the focused surface has no such command', async () => {
    const actions = registry({});
    const out = await run(actions, {key: 'F6', code: 'F6'}, 'grid');
    expect(out.claimed).toBe(false);
    expect(out.event.defaultPrevented).toBe(false);
  });

  it('never takes a grid key typed into a text field', async () => {
    const actions = registry({'ds.inst-1.paste': {}});
    const field = {closest: (selector) => (selector.includes('input') ? {} : null)};
    const out = await run(actions, {ctrlKey: true, key: 'v', code: 'KeyV'}, 'grid', field);
    expect(out.claimed).toBe(false);
    expect(actions.execute).not.toHaveBeenCalled();
  });

  it('every active surface key names its command', () => {
    table.bindings.filter((b) => b.status === 'active' && b.target.kind === 'surface').forEach((b) => {
      expect(b.target.command).toBeTruthy();
    });
  });
});

describe('tool keys', () => {
  const step = {altKey: true, shiftKey: true, key: 'O', code: 'KeyO'};
  const run = async (scope = 'debugger') => {
    const notify = jest.fn();
    const dispatcher = new KeyboardDispatcher({table, notify});
    const event = press(step);
    const claimed = await dispatcher.handle(event, scope);
    return {claimed, event, notify};
  };

  it('runs the open debugger\'s command, and the debugger scope beats the Object menu', async () => {
    const stepOver = jest.fn();
    const dispose = registerToolKeys('debugger', {step_over: {run: stepOver, enabled: () => true}});
    const out = await run();
    dispose();
    expect(out.claimed).toBe(true);
    expect(stepOver).toHaveBeenCalledTimes(1);
  });

  it('says why a disabled debugger command cannot run', async () => {
    const stepOver = jest.fn();
    const dispose = registerToolKeys('debugger', {step_over: {run: stepOver, enabled: () => false}});
    const out = await run();
    dispose();
    expect(stepOver).not.toHaveBeenCalled();
    expect(out.notify).toHaveBeenCalledWith('Stepping is available while the debugger is paused on a line.');
  });

  it('leaves the key to the next scope once the debugger closes', async () => {
    const shell = {menu: jest.fn(() => true)};
    const dispose = registerToolKeys('debugger', {step_over: {run: jest.fn()}});
    dispose();
    const dispatcher = new KeyboardDispatcher({table, notify: jest.fn(), shell});
    await dispatcher.handle(press(step), 'debugger');
    expect(shell.menu).toHaveBeenCalledWith('object');
  });

  it('every active tool key names its command', () => {
    table.bindings.filter((b) => b.target.kind === 'tool').forEach((b) => {
      expect(b.status).toBe('active');
      expect(b.target.command).toBeTruthy();
    });
  });
});

describe('user keys', () => {
  it('maps a key to a registered command and to a macro, and replaces a default', async () => {
    const commands = new CommandRegistry();
    const execute = jest.fn();
    commands.register({id: 'test.hello', label: 'Hello', execute});
    const macro = {schema: 'cdeadmin.command-macro.v1', steps: [{commandId: 'test.hello', arguments: {n: 2}}]};
    const menu = jest.fn();
    const dispatcher = new KeyboardDispatcher({
      table, commands, shell: {menu}, notify: jest.fn(), tree: {},
      user: {
        overrides: {'shell.menu_system': 'Alt+Shift+J'},
        userBindings: [{key: 'Ctrl+Alt+1', commandId: 'test.hello'}, {key: 'Ctrl+Alt+2', macro}],
      },
    });
    await dispatcher.handle(press({ctrlKey: true, altKey: true, key: '1', code: 'Digit1'}), 'global');
    await dispatcher.handle(press({ctrlKey: true, altKey: true, key: '2', code: 'Digit2'}), 'global');
    expect(execute).toHaveBeenCalledTimes(2);
    expect(execute.mock.calls[1][0]).toEqual({n: 2});
    // the default no longer opens the System menu; the replacement does
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F'}), 'global');
    expect(menu).not.toHaveBeenCalled();
    await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyJ', key: 'J'}), 'global');
    expect(menu).toHaveBeenCalledWith('system');
  });

  it('leaves a command without a key when the user removed its key', async () => {
    const menu = jest.fn();
    const dispatcher = new KeyboardDispatcher({table, shell: {menu}, notify: jest.fn(), tree: {}, user: {overrides: {'shell.menu_system': ''}}});
    expect(await dispatcher.handle(press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F'}), 'global')).not.toBe('done');
    expect(menu).not.toHaveBeenCalled();
    // its key is free for another command, and the other keys still work
    const other = new KeyboardDispatcher({table, shell: {menu}, notify: jest.fn(), tree: {}, user: {overrides: {}}});
    await other.handle(press({altKey: true, shiftKey: true, code: 'KeyF', key: 'F'}), 'global');
    expect(menu).toHaveBeenCalledWith('system');
  });

  it('tells a user a disabled command is disabled', async () => {
    const commands = new CommandRegistry();
    commands.register({id: 'test.off', label: 'Off', execute: jest.fn(), enabledWhen: () => false, disabledReason: 'Open a connection first.'});
    const notify = jest.fn();
    const dispatcher = new KeyboardDispatcher({table, commands, notify, user: {userBindings: [{key: 'Ctrl+Alt+3', commandId: 'test.off'}]}});
    await dispatcher.handle(press({ctrlKey: true, altKey: true, key: '3', code: 'Digit3'}), 'global');
    expect(notify).toHaveBeenCalledWith('Open a connection first.');
  });

  it('stores and reads user keys', () => {
    const store = {};
    const storage = {getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; }};
    saveUserKeys({overrides: {'tree.drop': 'Alt+Shift+J'}, userBindings: []}, storage);
    expect(loadUserKeys(storage).overrides['tree.drop']).toBe('Alt+Shift+J');
    expect(loadUserKeys({getItem: () => 'not json'})).toEqual({overrides: {}, userBindings: []});
  });
});
