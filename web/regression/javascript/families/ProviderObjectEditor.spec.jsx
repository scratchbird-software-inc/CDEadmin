import pgAdmin from 'sources/pgadmin';
import {providerTreeContextActions} from 'pgbrowser/ProviderContextMenu';
import {
  familyEditorContextActions, openFamilyCreate, operationTarget, providerEndpointUrl, refreshProviderListing, tryOpenFamilyEditor,
} from 'pgbrowser/ProviderObjectEditor';
import {descriptorClient, resetDescriptorClient} from '../../../pgadmin/static/js/cdeadmin_ui/objects';
import {loadEngineBundle} from './familyFixtures';

jest.mock('sources/api_instance', () => () => ({
  get: jest.fn(async (url) => ({data: {success: 1, data: {__url: url}}})),
  post: jest.fn(async (url, payload) => (globalThis.__postOverride ?
    globalThis.__postOverride(url, payload) : {data: {success: 1, data: {}}})),
}));

const serverData = {_type: 'server', _id: 7, cde_endpoint: true, cde_engine_id: 'firebird', cde_profile_id: 'firebird-native',
  runtime_verification_state: 'verified', cde_session_authenticated: true, verified_runtime_version: '5.0.4'};
const tableData = {_type: 'cde_resource', cde_resource_kind: 'table', cde_resource_id: 'tbl-1', cde_engine_id: 'firebird',
  cde_database_target_id: 'db-1', label: 'ORDERS', cde_context_actions: []};
const groupData = {_type: 'cde_resource_group', cde_resource_kind: 'table', cde_engine_id: 'firebird', label: 'Tables',
  cde_context_actions: []};
const databaseData = {_type: 'cde_database_target', _id: 'db-1', cde_engine_id: 'firebird', label: 'employee.fdb',
  cde_context_actions: []};

function installTree(items) {
  // items: map of item -> {data, parent}
  pgAdmin.Browser.tree = {
    itemData: (item) => items[item]?.data,
    hasParent: (item) => Boolean(items[item]?.parent),
    parent: (item) => items[item]?.parent,
    selected: () => 'table',
  };
  pgAdmin.Browser.Nodes.server.generate_url = jest.fn(() => '/browser/server/cde_workspace/1/7');
  pgAdmin.Browser.docker.default_workspace.openTab = jest.fn();
  pgAdmin.Browser.docker.default_workspace.close = jest.fn();
}

async function primeBundle(engine) {
  resetDescriptorClient();
  const client = descriptorClient({get: async () => ({data: {success: 1, data: loadEngineBundle(engine)}}), post: async () => ({})});
  await client.bundle(engine, {version: '5.0.4'});
  return client;
}

describe('family editor tree glue', () => {
  beforeEach(() => {
    installTree({server: {data: serverData}, table: {data: tableData, parent: 'server'},
      group: {data: groupData, parent: 'server'}, database: {data: databaseData, parent: 'server'}});
  });

  it('offers a PostgreSQL provider-tree server its server-scope operations only', async () => {
    const pgServer = {_type: 'server', _id: 18, cde_provider_tree: true, connected: true, cde_engine_id: 'postgresql',
      runtime_verification_state: 'legacy', verified_runtime_version: '18.3', cde_context_actions: [], label: 'demo'};
    installTree({pgserver: {data: pgServer}});
    resetDescriptorClient();
    const client = descriptorClient({get: async () => ({data: {success: 1, data: loadEngineBundle('postgresql')}}),
      post: async () => ({})});
    await client.bundle('postgresql', {version: '18.3'});
    const entries = familyEditorContextActions(pgServer, 'pgserver');
    expect(entries.map((entry) => entry.id)).toEqual(expect.arrayContaining([
      'descriptor-op-reload', 'descriptor-op-restore-point', 'descriptor-op-wal-replay-pause',
      'descriptor-op-wal-replay-resume']));
    expect(entries.find((entry) => entry.id === 'descriptor-op-reload').category).toBe('maintenance');
    expect(entries.find((entry) => entry.id === 'descriptor-op-restore-point').category).toBe('backup');
    expect(entries.find((entry) => entry.id === 'family-editor-edit')).toBeUndefined();
    expect(entries.find((entry) => entry.id.startsWith('family-editor-create'))).toBeUndefined();
    // Without the provider-tree choice the inherited server menu stays alone.
    expect(familyEditorContextActions({...pgServer, cde_provider_tree: false}, 'pgserver')).toEqual([]);
  });

  it('offers Edit and Create for kinds the server flags as natively editable (owner decision 2026-11-11)', async () => {
    const column = {_type: 'cde_resource', cde_resource_kind: 'column', cde_resource_id: 'col-1', cde_engine_id: 'postgresql',
      cde_database_target_id: 'db-1', label: 'amount', cde_context_actions: [], cde_native_editor: ['alter', 'create', 'drop']};
    const columns = {_type: 'cde_resource_group', cde_resource_kind: 'column', cde_engine_id: 'postgresql', label: 'Columns',
      cde_context_actions: [], cde_native_editor: ['alter', 'create', 'drop']};
    const pgServer = {_type: 'server', _id: 18, cde_provider_tree: true, connected: true, cde_engine_id: 'postgresql',
      runtime_verification_state: 'legacy', verified_runtime_version: '18.3', cde_context_actions: []};
    installTree({pgserver: {data: pgServer}, column: {data: column, parent: 'pgserver'}, columns: {data: columns, parent: 'pgserver'}});
    resetDescriptorClient();
    const pgBundle = loadEngineBundle('postgresql');
    delete pgBundle.forms['engine_object:column'];
    pgBundle.kinds.column = {...pgBundle.kinds.column, form_status: null};
    const client = descriptorClient({get: async () => ({data: {success: 1, data: pgBundle}}), post: async () => ({})});
    await client.bundle('postgresql', {version: '18.3'});
    expect(familyEditorContextActions(column, 'column').map((entry) => entry.id)).toContain('family-editor-edit');
    expect(familyEditorContextActions(columns, 'columns').map((entry) => entry.id)).toContain('family-editor-create-column');
    // Without the flag and without a bundle form, nothing is offered.
    expect(familyEditorContextActions({...column, cde_native_editor: []}, 'column').map((entry) => entry.id))
      .not.toContain('family-editor-edit');
    // A database node creates the kinds the server flags natively beside the family-form kinds.
    const pgDatabase = {_type: 'cde_database_target', _id: 'postgresql-database:16384', cde_engine_id: 'postgresql',
      label: 'demo', cde_context_actions: [], cde_native_editor_kinds: ['extension', 'schema']};
    installTree({pgserver: {data: pgServer}, db: {data: pgDatabase, parent: 'pgserver'}});
    const create = familyEditorContextActions(pgDatabase, 'db').find((entry) => entry.id === 'family-editor-create');
    expect(create.children.map((child) => child.id)).toEqual(expect.arrayContaining(
      ['family-editor-create-extension', 'family-editor-create-schema', 'family-editor-create-sequence']));
  });

  it('offers a PostgreSQL database node the family editor, which retires its dead-end legacy Alter', async () => {
    const pgServer = {_type: 'server', _id: 18, cde_provider_tree: true, connected: true, cde_engine_id: 'postgresql',
      runtime_verification_state: 'legacy', verified_runtime_version: '18.3', cde_context_actions: [], label: 'pg'};
    const pgDatabase = {_type: 'cde_database_target', _id: 'postgresql-database:16384', cde_engine_id: 'postgresql',
      label: 'demo', cde_context_actions: [], cde_family_database_editor: true};
    installTree({pgserver: {data: pgServer}, db: {data: pgDatabase, parent: 'pgserver'}});
    resetDescriptorClient();
    const client = descriptorClient({get: async () => ({data: {success: 1, data: loadEngineBundle('postgresql')}}),
      post: async () => ({})});
    await client.bundle('postgresql', {version: '18.3'});
    const entries = (data) => familyEditorContextActions(data, 'db').map((entry) => entry.id);
    expect(entries(pgDatabase)).toContain('family-editor-edit');
    expect(entries(pgDatabase)).toContain('family-editor-drop');
    // Engines whose workspace forms work keep them: no flag, no family Edit on the database node.
    expect(entries({...pgDatabase, cde_family_database_editor: false})).not.toContain('family-editor-edit');
  });

  it('builds the workspace endpoint url with the database target', () => {
    expect(providerEndpointUrl(pgAdmin.Browser.Nodes.server, 'server', serverData, 'db 1'))
      .toBe('/browser/server/cde_workspace/1/7?database_target_id=db%201');
    expect(providerEndpointUrl(pgAdmin.Browser.Nodes.server, 'server', serverData, null))
      .toBe('/browser/server/cde_workspace/1/7');
  });

  it('offers nothing until the bundle has arrived, then Edit, Create and tier 2/3 operations', async () => {
    resetDescriptorClient();
    expect(familyEditorContextActions(tableData, 'table')).toEqual([]);
    await primeBundle('firebird');
    const entries = familyEditorContextActions(tableData, 'table');
    expect(entries.find((entry) => entry.id === 'family-editor-edit')).toMatchObject({category: 'common', label: 'Edit...'});
    expect(entries.find((entry) => entry.id === 'family-editor-drop')).toMatchObject({category: 'common', label: 'Drop...', intent: 'destructive'});
    const reorder = entries.find((entry) => entry.id === 'descriptor-op-reorder_columns');
    expect(reorder).toMatchObject({category: 'maintenance', label: 'Reorder columns'});
    // a group node offers create for its kind; a database offers a Create submenu
    expect(familyEditorContextActions(groupData, 'group').map((entry) => entry.id)).toEqual(['family-editor-create-table']);
    const create = familyEditorContextActions(databaseData, 'database').find((entry) => entry.id === 'family-editor-create');
    expect(create.children.map((child) => child.label)).toEqual(expect.arrayContaining(['Table...', 'View...']));
    // database-level descriptor operations land in their categories
    const dbEntries = familyEditorContextActions(databaseData, 'database');
    expect(dbEntries.find((entry) => entry.id === 'descriptor-op-backup_logical').category).toBe('backup');
  });

  it('merges into the Object Explorer menu and retires legacy entries for the same operation', async () => {
    await primeBundle('firebird');
    const legacy = (commandId, label, group) => ({schema: 'cdeadmin.context-action.v1', command_id: commandId,
      command_version: 1, label, handler: 'open_workspace', icon_key: '', menu_group: group, priority: 10,
      mutation_class: 'admin', arguments: {}, enabled: true, macro_callable: true});
    const menu = providerTreeContextActions({...databaseData, cde_context_actions: [
      legacy('resource.firebird.database.backup_logical', 'Legacy backup', 'backup'),
      legacy('resource.firebird.database.something_else', 'Something else', 'maintenance'),
    ]}, 'database');
    const labels = JSON.stringify(menu);
    expect(labels).toContain('Logical backup (gbak)');
    expect(labels).not.toContain('Legacy backup');
    expect(labels).toContain('Something else');
    expect(menu[0].label).toBe('Create');
  });

  it('opens the editor panel for a kind with a declared editor and falls back otherwise', async () => {
    await primeBundle('firebird');
    const panel = await tryOpenFamilyEditor(tableData, 'table');
    expect(panel).toMatch(/^id-object-editor-/);
    expect(pgAdmin.Browser.docker.default_workspace.openTab).toHaveBeenCalledWith(
      expect.objectContaining({id: panel, title: 'Edit — ORDERS'}), 'id-main', 'middle');
    expect(await tryOpenFamilyEditor({...tableData, cde_resource_kind: 'service-operation'}, 'table')).toBe(false);
    expect(await tryOpenFamilyEditor({_type: 'server'}, 'server')).toBe(false);
  });

  it('tells the user and refreshes the tree instead of opening an editor on an object that no longer exists', async () => {
    await primeBundle('firebird');
    pgAdmin.Browser.notifier.alert = jest.fn();
    pgAdmin.Browser.Events = {trigger: jest.fn()};
    const actions = [];
    globalThis.__postOverride = async (url, payload) => {
      actions.push(payload.action);
      if(payload.action === 'resource_inspect') throw new Error('gone');
      return {data: {success: 1, data: {generation: 'g1'}}};
    };
    try {
      expect(await tryOpenFamilyEditor(tableData, 'table')).toBeNull();
    } finally {
      delete globalThis.__postOverride;
    }
    expect(actions).toEqual(['resource_inspect', 'resource_page', 'resource_refresh']);
    expect(pgAdmin.Browser.docker.default_workspace.openTab).not.toHaveBeenCalled();
    expect(pgAdmin.Browser.notifier.alert).toHaveBeenCalledWith('Object not found', expect.stringContaining('ORDERS'));
    expect(pgAdmin.Browser.Events.trigger).toHaveBeenCalledWith('pgadmin:browser:tree:refresh', 'server', expect.anything());
  });

  it('Refresh reloads the server listing for the database, then the tree below the node', async () => {
    await primeBundle('firebird');
    pgAdmin.Browser.Events = {trigger: jest.fn()};
    const sent = [];
    globalThis.__postOverride = async (url, payload) => {
      sent.push([payload.action, payload.request]);
      return {data: {success: 1, data: {generation: 'g7'}}};
    };
    try {
      expect(await refreshProviderListing(tableData, 'table')).toBe(true);
    } finally {
      delete globalThis.__postOverride;
    }
    expect(sent.map((entry) => entry[0])).toEqual(['resource_page', 'resource_refresh']);
    expect(sent[1][1]).toEqual({generation: 'g7', database_target_id: 'db-1'});
    expect(pgAdmin.Browser.Events.trigger).toHaveBeenCalledWith('pgadmin:browser:tree:refresh', 'server', expect.anything());
  });

  it('starts a create form opened under a table on that table', async () => {
    await primeBundle('firebird');
    const triggers = {...groupData, cde_resource_kind: 'trigger', label: 'triggers'};
    installTree({server: {data: serverData}, table: {data: tableData, parent: 'server'},
      group: {data: triggers, parent: 'table'}});
    expect(openFamilyCreate(triggers, 'group', 'trigger')).toMatch(/^id-object-editor-/);
    const content = pgAdmin.Browser.docker.default_workspace.openTab.mock.calls.at(-1)[0].content;
    const props = content.props.children.props;
    expect(props.initialRecord).toEqual({relation: 'ORDERS', navigator_parent_resource_id: 'tbl-1'});
  });

  it('never opens a Server-family form for an inventory resource: it edits the registration', async () => {
    await primeBundle('firebird');
    const serverResource = {...tableData, cde_resource_kind: 'server', cde_resource_id: 'server:Firebird', label: 'Firebird'};
    installTree({server: {data: serverData}, resource: {data: serverResource, parent: 'server'}});
    expect(familyEditorContextActions(serverResource, 'resource').find((entry) => entry.id === 'family-editor-edit')).toBeUndefined();
    expect(await tryOpenFamilyEditor(serverResource, 'resource')).toBe(false);
  });

  it('keeps immudb server operations on its inventory server resource', async () => {
    await primeBundle('immudb');
    const immudbServer = {data: {...serverData, cde_engine_id: 'immudb', cde_profile_id: 'immudb-native'}};  // primeBundle caches under version 5.0.4
    const resource = {...tableData, cde_engine_id: 'immudb', cde_resource_kind: 'server', cde_resource_id: 'server', label: 'immudb'};
    installTree({server: immudbServer, resource: {data: resource, parent: 'server'}});
    const ids = familyEditorContextActions(resource, 'resource').map((entry) => entry.id);
    expect(ids).toEqual(expect.arrayContaining(['descriptor-op-health', 'descriptor-op-load_database']));
    expect(ids).not.toContain('family-editor-edit');
  });

  it('stays out of the way when the endpoint session is not verified', async () => {
    installTree({server: {data: {...serverData, cde_session_authenticated: false}}, table: {data: tableData, parent: 'server'}});
    await primeBundle('firebird');
    expect(familyEditorContextActions(tableData, 'table')).toEqual([]);
    expect(await tryOpenFamilyEditor(tableData, 'table')).toBe(false);
  });
});

describe('operation targets', () => {
  it('resolves a database node to its own row when the page lists every database of the server', async () => {
    const rows = ['postgres', 'g5fx_db', 'template1'].map((name) => ({resource_kind: 'database', resource_id: `id-${name}`, display_name: name}));
    const post = async () => ({items: [...rows, {resource_kind: 'schema', resource_id: 's', display_name: 'public'}]});
    const node = {_type: 'cde_database_target', label: 'g5fx_db', cde_database: 'g5fx_db'};
    expect((await operationTarget(post, node)).resource_id).toBe('id-g5fx_db');
    expect(await operationTarget(post, {...node, label: 'missing', cde_database: 'missing'})).toBeNull();
  });

  it('inspects a tree resource and resolves a database node to its one database resource', async () => {
    const calls = [];
    const post = async (payload) => {
      calls.push(payload.action);
      if(payload.action === 'resource_inspect') return {resource_id: payload.request.resource_id, resource_kind: 'table'};
      return {items: [{resource_id: 'database:main', resource_kind: 'database'}, {resource_id: 'table:t', resource_kind: 'table'}]};
    };
    expect(await operationTarget(post, tableData)).toEqual({resource_id: 'tbl-1', resource_kind: 'table'});
    expect(await operationTarget(post, databaseData)).toEqual({resource_id: 'database:main', resource_kind: 'database'});
    expect(await operationTarget(post, groupData)).toBeNull();
    expect(calls).toEqual(['resource_inspect', 'resource_page']);
  });
});


describe('legacy registration retirement (owner direction 2026-11-12)', () => {
  it('retires the legacy dialog for every engine that has a descriptor package', () => {
    const fs = require('fs');
    const path = require('path');
    const {DESCRIPTOR_ROOT} = require('./familyFixtures');
    const {LEGACY_REGISTRATION_RETIRED} = require('pgbrowser/ProviderObjectEditor');
    const engines = fs.readdirSync(DESCRIPTOR_ROOT).filter((name) =>
      fs.existsSync(path.join(DESCRIPTOR_ROOT, name, 'capabilities.json')));
    expect(engines.length).toBeGreaterThanOrEqual(24);
    for(const engine of engines) expect(LEGACY_REGISTRATION_RETIRED.has(engine)).toBe(true);
    // The OpenSearch SQL/PPL profile registers from the OpenSearch package under its own engine id.
    expect(LEGACY_REGISTRATION_RETIRED.has('opensearch_sql_ppl')).toBe(true);
  });
});
