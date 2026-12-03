/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {render, screen, within} from '@testing-library/react';
import {withTheme} from '../fake_theme';
import {ERDModelsNavigator} from 'sources/cdeadmin_ui/integrations/ddn/ERDModelsNavigator';
import {
  DESIGN_SHORTCUT_EVENT, claimDesignShortcut, postDesignShortcut,
  resetDesignShortcutsForTests, takePendingDesignShortcuts,
} from 'sources/cdeadmin_ui/integrations/ddn/designShortcut';

beforeEach(() => resetDesignShortcutsForTests());

describe('design shortcut hand-off', () => {
  it('keeps a posted shortcut until a navigator takes it, and only by kind', () => {
    const erd = {design_shortcut: 'erd_from_database', endpointId: 4};
    const cube = {design_shortcut: 'cube_from_table'};
    postDesignShortcut(erd);
    postDesignShortcut(cube);
    expect(takePendingDesignShortcuts(['erd_from_database'])).toEqual([erd]);
    expect(takePendingDesignShortcuts(['erd_from_database'])).toEqual([]);
    expect(takePendingDesignShortcuts(['cube_from_table'])).toEqual([cube]);
  });

  it('is not replayed once a mounted navigator has claimed the event', () => {
    const received = [];
    const listener = (event) => { received.push(event.detail); claimDesignShortcut(event.detail); };
    window.addEventListener(DESIGN_SHORTCUT_EVENT, listener);
    const detail = {design_shortcut: 'cube_from_table'};
    postDesignShortcut(detail);
    window.removeEventListener(DESIGN_SHORTCUT_EVENT, listener);
    expect(received).toEqual([detail]);
    expect(takePendingDesignShortcuts(['cube_from_table'])).toEqual([]);
  });

  it('opens the catalog import for a database when the shortcut was posted before the ERD navigator mounted', async () => {
    postDesignShortcut({design_shortcut: 'erd_from_database', endpointId: 27,
      providerId: 'sqlite', endpointLabel: 'Frappe Books'});
    const projectClient = {listProjects: jest.fn(async () => [{project_id: 'models', name: 'Models', access: 'owner'}]),
      createProject: jest.fn()};
    const designClient = {listDesigns: jest.fn(async () => [])};
    const Nav = withTheme(ERDModelsNavigator);
    render(<Nav projectClient={projectClient} designClient={designClient} onOpenModel={jest.fn()} />);
    const dialog = await screen.findByRole('dialog', {name: /Import SQL DDL, DBML or Live Catalog/});
    expect(within(dialog).getByDisplayValue('27')).toBeInTheDocument();
    expect(within(dialog).getByDisplayValue('Frappe Books ERD')).toBeInTheDocument();
    expect(takePendingDesignShortcuts(['erd_from_database'])).toEqual([]);
  });
});

describe('catalog import from a known database', () => {
  it('names the database and does not ask for an endpoint id or a file path', async () => {
    postDesignShortcut({design_shortcut: 'erd_from_database', endpointId: 27, providerId: 'firebird',
      endpointLabel: 'localhost', databaseLabel: 'cdeadmin_demo.fdb', endpointUrl: '/endpoint/27', database_target_id: 'db-1'});
    const projectClient = {listProjects: jest.fn(async () => [{project_id: 'models', name: 'Models', access: 'owner'}]), createProject: jest.fn()};
    const Nav = withTheme(ERDModelsNavigator);
    render(<Nav projectClient={projectClient} designClient={{listDesigns: jest.fn(async () => [])}} onOpenModel={jest.fn()} />);
    const dialog = await screen.findByRole('dialog', {name: /Import SQL DDL, DBML or Live Catalog/});
    expect(within(dialog).getByText(/cdeadmin_demo\.fdb/)).toBeInTheDocument();
    expect(within(dialog).queryByLabelText(/Registered Endpoint ID/)).not.toBeInTheDocument();
    expect(within(dialog).queryByLabelText(/Local Database File Path/)).not.toBeInTheDocument();
  });
});

describe('live catalog model read', () => {
  const {readCatalogModel} = require('sources/cdeadmin_ui/integrations/ddn/catalogModel');

  it('asks the endpoint for the catalog_model action of one database', async () => {
    const post = jest.fn(async () => ({data: {data: {engine: 'firebird', tables: [{name: 'T'}], warnings: ['w']}}}));
    const model = await readCatalogModel('/endpoint/7', 'db-1', {api: {post}});
    expect(post).toHaveBeenCalledWith('/endpoint/7', {action: 'catalog_model', request: {database_target_id: 'db-1'}});
    expect(model.tables).toEqual([{name: 'T'}]);
    expect(model.warnings).toEqual(['w']);
  });

  it('refuses without a registered database and reports an unreadable catalog', async () => {
    await expect(readCatalogModel('', 'db-1', {api: {post: jest.fn()}})).rejects.toThrow(/Choose a registered database/);
    await expect(readCatalogModel('/e', 'db', {api: {post: async () => ({data: {data: {}}})}})).rejects.toThrow(/could not be read/);
  });
});

describe('table shortcuts name the clicked table', () => {
  const {tableShortcutFields, isTableShortcut} = require('sources/cdeadmin_ui/integrations/ddn/designShortcut');

  it('adds the table name for the table-scoped shortcuts only', () => {
    expect(isTableShortcut('cube_from_table')).toBe(true);
    expect(isTableShortcut('erd_from_database')).toBe(false);
    expect(tableShortcutFields('cube_from_table', {label: ' bi_sales '})).toEqual({table: 'bi_sales', object_name: 'bi_sales'});
    expect(tableShortcutFields('screen_mesh_from_table', {label: 'customers'}).table).toBe('customers');
    expect(tableShortcutFields('erd_from_database', {label: 'db'})).toEqual({});
    expect(tableShortcutFields('cube_from_table', {})).toEqual({});
  });
});

describe('catalog read failures', () => {
  const {readCatalogModel} = require('sources/cdeadmin_ui/integrations/ddn/catalogModel');

  it('shows the reason the server gave instead of the bare status code', async () => {
    const api = {post: jest.fn(async () => { const e = new Error('Request failed with status code 400'); e.response = {data: {errormsg: 'This connection has no catalog to read'}}; throw e; })};
    await expect(readCatalogModel('/e', 'db', {api})).rejects.toThrow('This connection has no catalog to read');
  });

  it('falls back to the error message when the server gave none', async () => {
    const api = {post: jest.fn(async () => { throw new Error('Network Error'); })};
    await expect(readCatalogModel('/e', 'db', {api})).rejects.toThrow('Network Error');
  });
});
