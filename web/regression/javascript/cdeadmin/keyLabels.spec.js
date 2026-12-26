/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {keyLabelFor, setKeyLabelSource} from '../../../pgadmin/static/js/cdeadmin_ui/commands/keyLabels';
import keyTable from '../../../pgadmin/cdeadmin/ui_descriptors/keybindings.json';
import {TActionsRegistry, T_ACTION_TARGET_KIND} from 'sources/cdeadmin_ui';

const TABLE = {bindings: [
  {id: 'grid.filter', scope: 'grid', key: 'Alt+Shift+F', status: 'active', target: {kind: 'surface', surface: 'data_grid', command: 'filter_builder'}},
  {id: 'sql.run', scope: 'editor', key: 'F5', aliases: ['Ctrl+Enter'], status: 'active', target: {kind: 'surface', surface: 'sql_editor', command: 'run'}},
  {id: 'debugger.step_into', scope: 'debugger', key: 'Alt+Shift+I', status: 'active', target: {kind: 'tool', tool: 'debugger', command: 'step_into'}},
  {id: 'tree.create', scope: 'tree', key: 'Alt+Shift+N', status: 'active', target: {kind: 'tree_role', suffixes: ['create']}},
  {id: 'grid.planned', scope: 'grid', key: 'Alt+Shift+Z', status: 'planned', target: {kind: 'surface', surface: 'data_grid', command: 'later'}},
]};

describe('key labels for actions', () => {
  afterEach(() => setKeyLabelSource(null, {}));

  it('names the key that runs a surface or tool command, and only that', () => {
    setKeyLabelSource(TABLE, {});
    expect(keyLabelFor('ds.tab-1.filter_builder')).toBe('Alt+Shift+F');
    expect(keyLabelFor('ds.tab-1.mnu.filter_builder')).toBe('Alt+Shift+F');
    expect(keyLabelFor('sql-surf.tab-2.run')).toBe('F5');
    expect(keyLabelFor('inst-3.tool.step_into')).toBe('Alt+Shift+I');
    expect(keyLabelFor('ds.tab-1.later')).toBe('');            // not active
    expect(keyLabelFor('some.other.filter_builder')).toBe('');  // not a surface action id
    expect(keyLabelFor('ds.tab-1.create')).toBe('');            // tree roles are not ribbon commands
  });

  it('shows the user\'s own key instead of the default', () => {
    setKeyLabelSource(TABLE, {overrides: {'grid.filter': 'Alt+Shift+G'}});
    expect(keyLabelFor('ds.tab-1.filter_builder')).toBe('Alt+Shift+G');
  });

  it('puts the label on the resolved action, which the ribbon prints after the name', () => {
    setKeyLabelSource(TABLE, {});
    const registry = new TActionsRegistry();
    registry.register({
      id: 'ds.tab-1.filter_builder', icon: 'action.filter', application: 'data-navigator',
      defaultText: 'Filter', defaultHint: 'Filter rows', focusScoped: true,
      target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke: () => {}},
    });
    expect(registry.resolve('ds.tab-1.filter_builder').shortcut).toBe('Alt+Shift+F');
  });

  it('lets the shell ask subscribers to resolve again after a key changes', () => {
    const registry = new TActionsRegistry();
    const heard = jest.fn();
    registry.subscribe(heard);
    registry.refresh();
    expect(heard).toHaveBeenCalledTimes(1);
  });

  it('names Ctrl+B and Ctrl+C on the data grid from the shared table, not from the button', () => {
    setKeyLabelSource(keyTable, {});
    expect(keyLabelFor('ds.7.bookmark_toggle')).toBe('Ctrl+B');
    expect(keyLabelFor('ds.7.copy')).toBe('Ctrl+C');
    setKeyLabelSource(keyTable, {overrides: {'grid.bookmark': 'Alt+Shift+K'}});
    expect(keyLabelFor('ds.7.bookmark_toggle')).toBe('Alt+Shift+K');
  });

  it('labels Execute Statement/Script, the command palette and Delete Row from the table', () => {
    setKeyLabelSource(keyTable, {});
    expect(keyLabelFor('sql-surf.4.exec_stmt')).toBe('F9');
    expect(keyLabelFor('sql-surf.4.exec_script')).toBe('F5');
    expect(keyLabelFor('shell.command_palette')).toBe('Ctrl+K');
    expect(keyLabelFor('ds.4.delete_row')).toBe('Ctrl+Delete');
    setKeyLabelSource(keyTable, {overrides: {'sql.execute_statement': 'Alt+Shift+E'}});
    expect(keyLabelFor('sql-surf.4.exec_stmt')).toBe('Alt+Shift+E');
    expect(keyLabelFor('ds.4.refresh')).toBe('');
  });
});
