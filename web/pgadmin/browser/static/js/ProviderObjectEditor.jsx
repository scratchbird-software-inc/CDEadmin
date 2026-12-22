/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

/*
 * Tree-side glue for the family object editor (design phase 2): when a
 * provider resource is activated and its engine's descriptor bundle declares
 * a family editor for that kind, open the editor in a docked panel. Returns
 * false when no editor applies so the caller can fall back to the legacy
 * provider workspace. Holds no engine knowledge.
 */

import pgAdmin from 'sources/pgadmin';
import gettext from 'sources/gettext';
import getApiInstance from 'sources/api_instance';
import ErrorBoundary from 'sources/helpers/ErrorBoundary';
import {
  OperationDialog, ProviderObjectEditorHost, ServerRegistrationHost, descriptorClient, editorAvailable, loadEndpointResources,
  makePost, menuForKind, operationContext, visualAdminCalls,
} from 'sources/cdeadmin_ui/objects';
import {createRoot} from 'react-dom/client';
import Theme from 'sources/Theme';
import {providerEndpointSessionReady} from 'sources/cdeadmin_ui/navigation/providerDatabaseTree';
import {BROWSER_PANELS} from './constants';
import {generateNodeUrl} from './node_ajax';

let editorSequence = 0;

/** Whether a tree resource of this kind opens in the family editor. A Server-family form edits the
 *  endpoint registration (servers-API keys) and opens only through tryOpenServerForm, never as a
 *  provider object editor for an inventory resource. */
function resourceEditorAvailable(bundle, resourceKind) {
  return bundle?.kinds?.[resourceKind]?.family !== 'server' && editorAvailable(bundle, resourceKind);
}

/**
 * Whether a node can open the editor for an operation: a bundle form, or the
 * provider's own form the server flagged on the node (owner decision
 * 2026-11-11, option 1: `cde_native_editor` lists create/alter/drop).
 */
function nodeEditorAvailable(bundle, resourceKind, itemData, operation) {
  if (!bundle || !resourceKind) return false;
  if (operation === 'inspect') {
    return Boolean(bundle?.kinds?.[resourceKind]?.tier1?.includes('inspect')) &&
      resourceEditorAvailable(bundle, resourceKind);
  }
  const tier1SupportsOp = !operation || Boolean(bundle?.kinds?.[resourceKind]?.tier1?.includes(operation));
  return (tier1SupportsOp && resourceEditorAvailable(bundle, resourceKind)) ||
    (Array.isArray(itemData?.cde_native_editor) && itemData.cde_native_editor.includes(operation)) ||
    (operation === 'create' && Array.isArray(itemData?.cde_native_editor_kinds) && itemData.cde_native_editor_kinds.includes(resourceKind));
}

/**
 * Synchronous check for whether a loaded descriptor bundle covers a resource
 * kind with a declarative/native editor. Never returns true when `bundle` is
 * null/undefined so backend context actions are never stripped while loading.
 */
export function familyCoversKind(bundle, resourceKind, itemData = null, operation = 'alter') {
  if (!bundle || !resourceKind) return false;
  return nodeEditorAvailable(bundle, resourceKind, itemData, operation);
}

export function cachedDescriptorBundle(api, engine, version) {
  if (!engine) return null;
  const client = descriptorClient(api);
  return client.cached(engine, {version}) || (version ? client.cached(engine) : null);
}

const TARGET_OPERATION_FIELD_IDS = [
  'table_name',
  'object_name',
  'routine_name',
  'view_name',
  'sequence_name',
  'role_name',
  'name',
];

const CHILD_NAMING_OPERATIONS = new Set([
  'create-partition',
  'create_partition',
  'restore-point',
  'load_database',
]);

export function withTargetOperationDefaults(operation, targetName, resourceKind) {
  if (!operation || !targetName || !Array.isArray(operation.fields) || !operation.fields.length) {
    return operation;
  }
  if (CHILD_NAMING_OPERATIONS.has(operation.operation_id)) {
    return operation;
  }
  let matchedId = null;
  for (const candidate of TARGET_OPERATION_FIELD_IDS) {
    if (candidate === 'table_name' && resourceKind && resourceKind !== 'table') {
      continue;
    }
    const field = operation.fields.find((f) => f.field_id === candidate);
    if (field && field.default === undefined) {
      matchedId = candidate;
      break;
    }
  }
  if (!matchedId) return operation;
  return {
    ...operation,
    fields: operation.fields.map((field) =>
      field.field_id === matchedId && field.default === undefined
        ? {...field, default: targetName}
        : field
    ),
  };
}

export function promptEndpointVerification(endpointItem, databaseTargetId) {
  const serverNode = pgAdmin?.Browser?.Nodes?.server;
  if (!endpointItem || typeof serverNode?.callbacks?.verify_cde_endpoint !== 'function') {
    return Promise.resolve(false);
  }
  return new Promise((resolve) => {
    serverNode.callbacks.verify_cde_endpoint.call(serverNode, {
      item: endpointItem,
      databaseTargetId: databaseTargetId || '__retry__',
      onSuccess: () => resolve(true),
    });
  });
}

/*
 * LEGACY REGISTRATION RETIRED (2026-10-28 for the first four engines, 2026-11-12 for every
 * engine, owner direction). Each engine's Server form in ui_descriptors/<engine>/forms/server.form.json
 * is `complete`, and register / edit go only through tryOpenServerForm -> ServerRegistrationHost. The legacy SchemaView dialog
 * (servers/static/js/server.ui.js) is NOT removed, only unreachable for them: the fallback calls
 * in server.js `register_engine_server` and ProviderContextMenu.js `edit_endpoint` are commented
 * out and marked "LEGACY-FALLBACK". Full trace and restore steps: docs/en_US/ui_server_editor_retirement.rst
 * To restore one engine, delete it from this set (the fallback then applies to it again) and
 * uncomment the LEGACY-FALLBACK lines.
 */
export const LEGACY_REGISTRATION_RETIRED = new Set([
  // Owner direction 2026-11-12: one registration path for every engine. The legacy dialog is
  // unreachable for all of them; a host that cannot open reports instead of falling back.
  'postgresql', 'mysql', 'mariadb', 'firebird', 'duckdb', 'sqlite', 'dolt', 'tidb', 'vitess',
  'cockroachdb', 'yugabytedb', 'immudb', 'xtdb', 'apache_ignite', 'cassandra', 'clickhouse',
  'foundationdb', 'influxdb', 'milvus', 'mongodb', 'neo4j', 'opensearch', 'opensearch_sql_ppl',
  'redis', 'tikv',
]);

/** Tell the user the new editor failed and where to look; replaces the retired legacy fallback. */
export function reportServerEditorFailure(engine, reason) {
  pgAdmin.Browser.notifier.errorText(gettext(
    'The %s server editor could not open (%s). See docs ui_server_editor_retirement for how to trace it.', engine, reason));
}

function serverFor(item) {
  const tree = pgAdmin.Browser?.tree;
  if(!tree) return {item: null, data: null};
  let current = item;
  while(current) {
    const data = tree.itemData?.(current);
    if(data?._type === 'server') return {item: current, data};
    current = tree.hasParent?.(current) ? tree.parent(current) : null;
  }
  return {item: null, data: null};
}

export function providerEndpointUrl(serverNode, serverItem, serverData, databaseTargetId) {
  const generated = serverNode.generate_url(serverItem, 'cde_workspace', serverData, true);
  if(!databaseTargetId) return generated;
  return `${generated}${generated.includes('?') ? '&' : '?'}database_target_id=${encodeURIComponent(databaseTargetId)}`;
}

function treeContext(itemData, item) {
  const endpoint = serverFor(item);
  if(!endpoint.data || !providerEndpointSessionReady(endpoint.data)) return null;
  const engine = itemData?.cde_engine_id || endpoint.data.cde_engine_id;
  if(!engine) return null;
  const version =
    itemData?.verified_runtime_version ||
    itemData?.cde_engine_version ||
    endpoint.data.verified_runtime_version ||
    endpoint.data.cde_engine_version;
  return {endpoint, engine, version,
    versionSupport: endpoint.data.version_support, api: getApiInstance()};
}

function refreshNode(item, {parent=false, openIfClosed=false}={}) {
  const tree = pgAdmin?.Browser?.tree;
  if (!tree || !item) return;
  let target = item;
  if (parent && tree.hasParent?.(item)) {
    target = tree.parent(item);
  } else if (tree.itemData?.(item)?._type === 'cde_resource' && tree.hasParent?.(item)) {
    // Leaf SQL objects refresh their owning cde_resource_group / database target.
    target = tree.parent(item);
  }
  if (!target) return;
  pgAdmin.Browser.Events?.trigger?.('pgadmin:browser:tree:refresh', target, {openIfClosed});
}

/**
 * Check that a tree object still exists before anything opens on it. The tree is a snapshot, so an object dropped or
 * renamed elsewhere stays listed until refreshed; opening it then failed with a generic provider error. When the
 * provider cannot read the object, tell the user plainly and refresh the owning group so the tree shows the finding.
 * Resolves true when the object is present.
 */
export async function confirmResourceExists(context, itemData, item) {
  if(itemData?._type !== 'cde_resource' || !itemData.cde_resource_id) return true;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const targetId = resolveDatabaseTargetId(itemData, item);
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data, targetId);
  const onAuthRequired = () => promptEndpointVerification(context.endpoint.item, targetId);
  const post = makePost(context.api, endpointUrl, targetId, {onAuthRequired});
  try {
    const found = await post({action: 'resource_inspect', request: {resource_id: itemData.cde_resource_id}});
    if(found) return true;
  } catch {
    // Fall through: an unreadable object is reported below.
  }
  const name = itemData.label || itemData._label || itemData.cde_resource_id;
  // The server keeps the catalog listing until it is told to reload it, so refreshing the tree alone would list the
  // missing object again: invalidate the server's listing first.
  try {
    const page = await post({action: 'resource_page', request: {}});
    if(page?.generation) {
      await post({action: 'resource_refresh', request: {generation: page.generation,
        ...(targetId ? {database_target_id: targetId} : {})}});
    }
  } catch {
    // The tree still refreshes below; the dialog already explains the object is gone.
  }
  pgAdmin.Browser.notifier.alert(gettext('Object not found'), gettext(
    '%s "%s" no longer exists in the database, or it can no longer be read. It may have been dropped or renamed ' +
    'by another session. The tree has been refreshed to show what is there now.',
    itemData.cde_resource_kind, name));
  refreshNode(item, {parent: true});
  return false;
}

/**
 * Reload a branch from the database: the server keeps the catalog listing it last read, so objects changed outside
 * this session stay listed (or unlisted) until it is told to reload. Then refresh the tree below the node.
 */
export async function refreshProviderListing(itemData, item) {
  const context = treeContext(itemData, item);
  if(!context) return false;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const targetId = resolveDatabaseTargetId(itemData, item);
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data, targetId);
  const onAuthRequired = () => promptEndpointVerification(context.endpoint.item, targetId);
  const post = makePost(context.api, endpointUrl, targetId, {onAuthRequired});
  try {
    const page = await post({action: 'resource_page', request: {}});
    if(page?.generation) {
      await post({action: 'resource_refresh', request: {generation: page.generation,
        ...(targetId ? {database_target_id: targetId} : {})}});
    }
  } catch(error) {
    pgAdmin.Browser.notifier.error(gettext('The listing could not be reloaded: %s', error?.message || error));
    return false;
  }
  // A leaf object refreshes its owning group; groups and databases refresh themselves.
  refreshNode(item, {});
  return true;
}

function hasProjectShellMounted() {
  return typeof document !== 'undefined' &&
    Boolean(document.querySelector('[data-cdeadmin-qa-key="project-shell-backdrop"]'));
}

function openInlineOrWorkspaceTab(panelId, title, content, workspace) {
  if (hasProjectShellMounted() && typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('scratchrobin:open-inline-tab', {
      detail: {
        instanceId: panelId,
        title,
        supportsLeftDrawer: true,
        supportsRightDrawer: true,
        supportsTabbedIconBar: true,
        renderWorkArea: () => content,
      },
    }));
    return;
  }
  workspace.openTab({
    id: panelId,
    title,
    closable: true,
    floatable: true,
    content,
  }, BROWSER_PANELS.MAIN, 'middle');
}

function closeInlineOrWorkspaceTab(panelId, workspace) {
  if (hasProjectShellMounted() && typeof window !== 'undefined') {
    window.dispatchEvent(new CustomEvent('scratchrobin:close-inline-tab', {
      detail: {instanceId: panelId},
    }));
    return;
  }
  workspace?.close?.(panelId);
}

function resolveAncestorSchemaName(itemData, item) {
  if (itemData?._type === 'cde_resource' && itemData.cde_resource_kind === 'schema') {
    return itemData.label || itemData._label || null;
  }
  const tree = pgAdmin?.Browser?.tree;
  if (!tree || !item) return null;
  let cursor = item;
  for (let depth = 0; depth < 8 && cursor && tree.hasParent?.(cursor); depth++) {
    cursor = tree.parent(cursor);
    const data = tree.itemData?.(cursor);
    if (data?._type === 'cde_resource' && data.cde_resource_kind === 'schema') {
      return data.label || data._label || null;
    }
    if (data?._type === 'cde_database_target' || data?._type === 'server') break;
  }
  return null;
}

/** The table or view a create form was opened under, so its Table field starts on it (a trigger or index group). */
function resolveAncestorRelation(itemData, item) {
  const tree = pgAdmin?.Browser?.tree;
  if (!tree || !item) return null;
  let cursor = item;
  for (let depth = 0; depth < 6 && cursor && tree.hasParent?.(cursor); depth++) {
    cursor = tree.parent(cursor);
    const data = tree.itemData?.(cursor);
    if (data?._type === 'cde_resource' && ['table', 'view'].includes(data.cde_resource_kind)) {
      return {name: data.label || data._label || null, resourceId: data.cde_resource_id || null};
    }
    if (data?._type === 'cde_database_target' || data?._type === 'server') break;
  }
  return null;
}

function resolveDatabaseTargetId(itemData, item) {
  if (itemData?.cde_database_target_id) return itemData.cde_database_target_id;
  if (itemData?._type === 'cde_database_target' && itemData.target_id) return itemData.target_id;
  const tree = pgAdmin?.Browser?.tree;
  if (!tree || !item) return undefined;
  let cursor = item;
  for (let depth = 0; depth < 10 && cursor && tree.hasParent?.(cursor); depth++) {
    cursor = tree.parent(cursor);
    const data = tree.itemData?.(cursor);
    if (data?.cde_database_target_id) return data.cde_database_target_id;
    if (data?._type === 'cde_database_target' && data.target_id) return data.target_id;
    if (data?._type === 'server') break;
  }
  return undefined;
}

function openEditorPanel({context, itemData, item, resourceKind, resourceId, mode, displayName}) {
  const serverNode = pgAdmin.Browser.Nodes.server;
  const resolvedDbTargetId = resolveDatabaseTargetId(itemData, item);
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data,
    resolvedDbTargetId);
  const workspace = pgAdmin.Browser.docker.default_workspace;
  const panelId = `id-object-editor-${++editorSequence}`;
  const onClose = () => closeInlineOrWorkspaceTab(panelId, workspace);
  const modeVerb = mode === 'create' ? gettext('Create') : mode === 'inspect' ? gettext('Inspect') : gettext('Edit');
  const title = gettext('%s — %s', modeVerb, displayName);
  const onAuthRequired = () => promptEndpointVerification(context.endpoint.item, resolvedDbTargetId);
  const ancestorSchema = mode === 'create' ? resolveAncestorSchemaName(itemData, item) : null;
  const ancestorRelation = mode === 'create' ? resolveAncestorRelation(itemData, item) : null;
  const initialRecord = {
    ...(ancestorSchema ? {parent: ancestorSchema, schema: ancestorSchema, basensp: ancestorSchema} : {}),
    ...(ancestorRelation?.name ? {relation: ancestorRelation.name} : {}),
    ...(ancestorRelation?.resourceId ? {navigator_parent_resource_id: ancestorRelation.resourceId} : {}),
  };
  const content = <ErrorBoundary>
    <ProviderObjectEditorHost api={context.api} endpointUrl={endpointUrl} engine={context.engine}
      version={context.version} versionSupport={context.versionSupport} resourceId={resourceId} resourceKind={resourceKind}
      databaseTargetId={resolvedDbTargetId} mode={mode} displayName={displayName}
      initialRecord={initialRecord}
      onClose={onClose} onApplied={() => refreshNode(item, {parent: mode === 'alter', openIfClosed: mode === 'create'})}
      onAuthRequired={onAuthRequired}
      onOpenData={() => serverNode.callbacks.open_cde_workspace.call(serverNode, {item: context.endpoint.item}, 'data', {
        database_target_id: resolvedDbTargetId, resource_id: resourceId, resource_kind: resourceKind,
        display_name: displayName, task_title: gettext('Data')})} />
  </ErrorBoundary>;
  openInlineOrWorkspaceTab(panelId, title, content, workspace);
  return panelId;
}

/**
 * Try to open the family editor for a tree resource. Resolves to the panel
 * id when it opened, or false when the legacy workspace should handle it.
 */
export async function tryOpenFamilyEditor(itemData, item, {mode='alter'}={}) {
  if(itemData?._type === 'cde_database_target') {
    return itemData.cde_family_database_editor === true ? tryOpenDatabaseEditor(itemData, item, {mode}) : false;
  }
  if(itemData?._type !== 'cde_resource' || !itemData.cde_resource_kind) return false;
  const context = treeContext(itemData, item);
  if(!context) return false;
  let bundle;
  try {
    bundle = await descriptorClient(context.api).bundle(context.engine, {version: context.version});
  } catch {
    // No descriptors served for this engine: the legacy workspace still works.
    return false;
  }
  if(!nodeEditorAvailable(bundle, itemData.cde_resource_kind, itemData, mode)) return false;
  // The editor is claimed (not handed to the legacy workspace) even when the object turned out to be gone.
  if(!(await confirmResourceExists(context, itemData, item))) return null;
  return openEditorPanel({context, itemData, item, resourceKind: itemData.cde_resource_kind,
    resourceId: itemData.cde_resource_id, mode, displayName: itemData.label || itemData._label});
}

/**
 * A database node carries a registration target id, not a provider resource id, so its editor opens on the one
 * database resource of the page scoped to that target (the same resolution the operations use).
 */
async function tryOpenDatabaseEditor(itemData, item, {mode}) {
  const context = treeContext(itemData, item);
  if(!context) return false;
  let bundle;
  try {
    bundle = await descriptorClient(context.api).bundle(context.engine, {version: context.version});
  } catch {
    return false;
  }
  if(!nodeEditorAvailable(bundle, 'database', itemData, mode)) return false;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const targetId = resolveDatabaseTargetId(itemData, item);
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data, targetId);
  const post = makePost(context.api, endpointUrl, targetId,
    {onAuthRequired: () => promptEndpointVerification(context.endpoint.item, targetId)});
  const database = await operationTarget(post, itemData);
  if(!database?.resource_id) return false;
  return openEditorPanel({context, itemData, item, resourceKind: 'database', resourceId: database.resource_id, mode,
    displayName: database.display_name || itemData.label || itemData._label});
}

/** Drop a database node: the dialog runs on the database's own resource, resolved as the editor does. */
async function openDatabaseDrop(itemData, item) {
  const context = treeContext(itemData, item);
  if(!context) return false;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const targetId = resolveDatabaseTargetId(itemData, item);
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data, targetId);
  const post = makePost(context.api, endpointUrl, targetId,
    {onAuthRequired: () => promptEndpointVerification(context.endpoint.item, targetId)});
  const database = await operationTarget(post, itemData);
  if(!database?.resource_id) return false;
  return openFamilyDrop({...itemData, _type: 'cde_resource', cde_resource_kind: 'database',
    cde_resource_id: database.resource_id, cde_database_target_id: targetId}, item);
}

/** Open the family editor in create mode for a child kind under a tree node. */
export function openFamilyCreate(itemData, item, resourceKind) {
  const context = treeContext(itemData, item);
  if(!context) return false;
  const bundle = cachedDescriptorBundle(context.api, context.engine, context.version);
  if(!bundle || !nodeEditorAvailable(bundle, resourceKind, itemData, 'create')) return false;
  return openEditorPanel({context, itemData, item, resourceKind, resourceId: null, mode: 'create',
    displayName: `${itemData.label || itemData._label} / ${kindTitle(bundle, resourceKind)}`});
}

/** Open the native OperationDialog modal for dropping a tree resource (typed confirmation + SQL preview). */
export function openFamilyDrop(itemData, item) {
  if(itemData?._type !== 'cde_resource' || !itemData.cde_resource_kind) return false;
  const context = treeContext(itemData, item);
  if(!context) return false;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data,
    itemData.cde_database_target_id);
  const onAuthRequired = () => promptEndpointVerification(context.endpoint.item, itemData.cde_database_target_id);
  const post = makePost(context.api, endpointUrl, itemData.cde_database_target_id, {onAuthRequired});
  const mount = document.createElement('div');
  document.body.appendChild(mount);
  const root = createRoot(mount);
  const close = () => {
    root.unmount();
    mount.remove();
  };
  const run = async () => {
    if(!(await confirmResourceExists(context, itemData, item))) { close(); return; }
    const [target, bundle, nativeForms] = await Promise.all([
      operationTarget(post, itemData),
      descriptorClient(context.api).bundle(context.engine, {version: context.version}).catch(() => null),
      post({action: 'native_forms', request: {resource_kind: itemData.cde_resource_kind}}).catch(() => null),
    ]);
    const dropForm = (nativeForms?.operations || []).find((op) => op.operation_id === 'drop');
    const rawFields = Array.isArray(dropForm?.fields) ? dropForm.fields : [];
    // A drop is destructive, so the object's name is always typed to confirm. Whether the provider's native form
    // lists a `confirmation` field is not a reason to skip it: for a table it lists no form at all while the plan still
    // requires the typed name, so the dialog showed "Confirmation is required" and nothing to enter, and no object
    // could be dropped.
    const targetName = target?.display_name || itemData.label || itemData._label;
    const labelTitle = bundle ? kindTitle(bundle, itemData.cde_resource_kind) : itemData.cde_resource_kind;
    const operation = {
      operation_id: 'drop',
      resource_kind: itemData.cde_resource_kind,
      title: gettext('Drop %s', labelTitle),
      tier: 2,
      confirmation: 'typed_name',
      fields: rawFields,
      form_id: dropForm?.form_id || `${itemData.cde_resource_kind}.drop`,
    };
    const calls = visualAdminCalls(post, {
      resourceKind: itemData.cde_resource_kind,
      operationId: 'drop',
      target,
    });
    root.render(<Theme><OperationDialog open operation={operation} targetName={targetName}
      context={operationContext(bundle, [], target)}
      plan={({draft}) => calls.plan({draft})}
      apply={({plan}) => calls.apply({plan})}
      reasonLookup={calls.reason}
      onClose={close}
      onApplied={() => refreshNode(item, {parent: true})} /></Theme>);
  };
  run();
  return true;
}

/** Run a tier 2/3 descriptor operation on a tree resource in the OperationDialog. */
export function openDescriptorOperation(itemData, item, operation) {
  const context = treeContext(itemData, item);
  if(!context || !operation) return false;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const endpointUrl = providerEndpointUrl(serverNode, context.endpoint.item, context.endpoint.data,
    itemData.cde_database_target_id);
  const onAuthRequired = () => promptEndpointVerification(context.endpoint.item, itemData.cde_database_target_id);
  const post = makePost(context.api, endpointUrl, itemData.cde_database_target_id, {onAuthRequired});
  const mount = document.createElement('div');
  document.body.appendChild(mount);
  const root = createRoot(mount);
  const close = () => {
    root.unmount();
    mount.remove();
  };
  const run = async () => {
    if(itemData._type === 'cde_resource' && !(await confirmResourceExists(context, itemData, item))) { close(); return; }
    // Reference pickers and dialect lists need the same option context the
    // object editor builds; without it every picker in the dialog was empty.
    const [target, bundle, resources] = await Promise.all([
      operationTarget(post, itemData),
      descriptorClient(context.api).bundle(context.engine, {version: context.version}).catch(() => null),
      loadEndpointResources(post),
    ]);
    const calls = visualAdminCalls(post, {resourceKind: itemData.cde_resource_kind, operationId: operation.operation_id, target});
    // Typed confirmations compare against the route database for database
    // nodes and the object name otherwise (what the providers validate).
    const targetName = itemData._type === 'cde_database_target' ?
      (itemData.cde_database || itemData.label || itemData._label) : (itemData.label || itemData._label);
    const effectiveOperation = withTargetOperationDefaults(operation, targetName, itemData.cde_resource_kind);
    root.render(<Theme><OperationDialog open operation={effectiveOperation} targetName={targetName}
      context={operationContext(bundle, resources, target)} plan={({draft}) => calls.plan({draft})} apply={({plan}) => calls.apply({plan})}
      reasonLookup={calls.reason}
      onClose={close} onApplied={() => refreshNode(item, {parent: itemData._type === 'cde_resource' || operation.operation_id === 'drop'})} /></Theme>);
  };
  run();
  return true;
}

/**
 * The provider resource an operation targets. A tree resource inspects
 * itself; a database node carries a registration target id, not a provider
 * resource id, so it resolves to the one database resource of the page
 * scoped to that target (the legacy workspace resolves it the same way).
 */
export async function operationTarget(post, itemData) {
  if(itemData.cde_resource_id) {
    return post({action: 'resource_inspect', request: {resource_id: itemData.cde_resource_id}}).catch(() => null);
  }
  if(itemData._type !== 'cde_database_target') return null;
  const page = await post({action: 'resource_page', request: {}}).catch(() => null);
  const databases = (page?.items || []).filter((row) => row.resource_kind === 'database');
  if(databases.length === 1) return databases[0];
  // A server-wide listing (PostgreSQL) carries every database: the node's own one is the match by name.
  const name = itemData.cde_database || itemData.label || itemData._label;
  const named = databases.filter((row) => row.display_name === name || row.name === name);
  return named.length === 1 ? named[0] : null;
}

function kindTitle(bundle, kind) {
  const title = bundle.kinds[kind]?.title || kind.replace(/-/g, ' ');
  return title.charAt(0).toUpperCase() + title.slice(1);
}

const CATEGORY_MAP = {
  create: 'common', open: 'common', lifecycle: 'database-lifecycle', maintenance: 'maintenance',
  backup_restore: 'backup', replication: 'availability', security: 'security', diagnostics: 'diagnostics',
  refresh: 'common',
};

/**
 * Context-menu entries from the engine's descriptor bundle for a tree node, in
 * the shape ObjectExplorer consumes. Returns [] until the bundle has arrived
 * (the first request starts the fetch) or when the kind declares nothing.
 */
/**
 * Start loading an endpoint's UI descriptors as soon as it is ready. The context menu is built synchronously and
 * adds its Create/Edit/Drop entries only from a loaded bundle, so a bundle that was first requested by the first
 * right-click left that first menu without them (a Firebird database showed no Create at all until an editor had
 * been opened).
 */
export function prefetchEngineDescriptors(itemData, item) {
  const context = treeContext(itemData, item);
  if(context) cachedDescriptorBundle(context.api, context.engine, context.version);
}

export function familyEditorContextActions(itemData, item) {
  // A provider-tree server node offers the engine's server-scope operations
  // (reload configuration, restore points, WAL replay control) from the
  // descriptor; its edit and create entries stay with the server dialog.
  const providerServer = itemData?._type === 'server' && Boolean(itemData.cde_provider_tree);
  if(!providerServer && !['cde_resource', 'cde_resource_group', 'cde_database_target'].includes(itemData?._type)) return [];
  const context = treeContext(itemData, item);
  if(!context) return [];
  const bundle = cachedDescriptorBundle(context.api, context.engine, context.version);
  if(!bundle) return [];
  const entries = [];
  const resourceKind = providerServer ? 'server' :
    itemData._type === 'cde_database_target' ? 'database' : itemData.cde_resource_kind;
  // A database node opens the family editor only where the server says its workspace form set is not served.
  const databaseEditor = itemData._type === 'cde_database_target' && itemData.cde_family_database_editor === true;
  if((itemData._type === 'cde_resource' || databaseEditor) && nodeEditorAvailable(bundle, resourceKind, itemData, 'alter')) {
    entries.push({category: 'common', id: 'family-editor-edit', label: gettext('Edit...'), iconKey: 'action.edit',
      intent: 'default', enabled: true, execute: () => tryOpenFamilyEditor(itemData, item, {mode: 'alter'})});
  } else if(itemData._type === 'cde_resource' && nodeEditorAvailable(bundle, resourceKind, itemData, 'inspect')) {
    entries.push({category: 'common', id: 'family-editor-inspect', label: gettext('Inspect...'), iconKey: 'action.properties',
      intent: 'default', enabled: true, execute: () => tryOpenFamilyEditor(itemData, item, {mode: 'inspect'})});
  }
  if(databaseEditor && bundle.kinds.database?.tier1?.includes('drop')) {
    entries.push({category: 'common', id: 'family-editor-drop', label: gettext('Drop...'), iconKey: 'action.delete',
      intent: 'destructive', enabled: true, execute: () => openDatabaseDrop(itemData, item)});
  }
  if(itemData._type === 'cde_resource' && resourceKind !== 'server' && (
    bundle.kinds[resourceKind]?.tier1?.includes('drop') ||
    (Array.isArray(itemData?.cde_native_editor) && itemData.cde_native_editor.includes('drop'))
  )) {
    entries.push({category: 'common', id: 'family-editor-drop', label: gettext('Drop...'), iconKey: 'action.delete',
      intent: 'destructive', enabled: true, execute: () => openFamilyDrop(itemData, item)});
  }
  // Create entries: a group node creates its own kind; a database creates any top-level kind.
  // A database node also creates the engine-object kinds the server flags as
  // natively creatable (owner decision 2026-11-11, option 1).
  // Firebird SQL roles (RDB$ROLES) are database-scoped whereas PostgreSQL / MySQL / MariaDB
  // roles are server-scoped, so 'role' is allowed on Firebird database nodes.
  const DATABASE_NON_CHILD_KINDS = new Set([
    'database', 'server', ...(context.engine === 'firebird' ? [] : ['role']), 'user',
    'tablespace', 'pgagent-job', 'replica-node',
    'column', 'constraint', 'index', 'partitioned-index', 'trigger', 'rule',
    'row-policy', 'partition', 'global-authentication-mapping', 'service-operation',
  ]);
  const SCHEMA_CHILD_KINDS = new Set([
    'table', 'foreign-table', 'view', 'materialized-view', 'sequence',
    'domain', 'type', 'function', 'procedure', 'macro', 'collation',
    'fts-configuration', 'fts-dictionary', 'fts-parser', 'fts-template',
  ]);
  const nativeKinds = (Array.isArray(itemData.cde_native_editor_kinds) ? itemData.cde_native_editor_kinds : [])
    .filter((kind) => !['database', 'server'].includes(kind));
  const childKinds = itemData._type === 'cde_resource_group' ? (
    itemData.cde_resource_kind === 'firebird-folder' && itemData.virtual_branch === 'programming'
      ? ['domain', 'sequence', 'procedure', 'function', 'package', 'exception']
      : [itemData.cde_resource_kind]
  ) : itemData._type === 'cde_resource' && itemData.cde_resource_kind === 'schema' ?
    Object.values(bundle.kinds).filter((kind) =>
      kind.tier1.includes('create') && SCHEMA_CHILD_KINDS.has(kind.resource_kind)
    ).map((kind) => kind.resource_kind) :
    itemData._type === 'cde_database_target' ?
      [...new Set([...Object.values(bundle.kinds).filter((kind) =>
        kind.tier1.includes('create') &&
        (kind.family !== 'engine_object' || editorAvailable(bundle, kind.resource_kind)) &&
        !DATABASE_NON_CHILD_KINDS.has(kind.resource_kind)
      ).map((kind) => kind.resource_kind), ...nativeKinds])] : [];
  const creatable = childKinds.filter((kind) => bundle.kinds[kind]?.tier1.includes('create') &&
    (nodeEditorAvailable(bundle, kind, itemData, 'create') || nativeKinds.includes(kind)));
  if(creatable.length === 1) {
    entries.push({category: 'common', id: `family-editor-create-${creatable[0]}`,
      label: gettext('Create %s...', kindTitle(bundle, creatable[0])), iconKey: 'action.create',
      intent: 'default', enabled: true, execute: () => openFamilyCreate(itemData, item, creatable[0])});
  } else if(creatable.length > 1) {
    entries.push({category: 'common', id: 'family-editor-create', label: gettext('Create'), iconKey: 'action.create',
      intent: 'default', enabled: true, children: creatable.map((kind) => ({
        id: `family-editor-create-${kind}`, label: `${kindTitle(bundle, kind)}...`, iconKey: 'action.create',
        intent: 'default', enabled: true, execute: () => openFamilyCreate(itemData, item, kind)}))});
  }
  if(itemData._type !== 'cde_resource_group') {
    // The endpoint's provider decides per runtime (version and proof).
    // A server node lists its descriptor operations only (no family editor).
    const unsupported = new Set(itemData.cde_unsupported_operations || []);
    for(const group of menuForKind(bundle, resourceKind)) {
      for(const entry of group.items) {
        if(!entry.tier || entry.tier === 1) continue; // tier 1 is the editor; legacy items cover the rest for now
        const providerSupported = !unsupported.has(entry.operation_id);
        entries.push({category: CATEGORY_MAP[group.category] || 'operations', id: `descriptor-op-${entry.operation_id}`,
          label: entry.label, iconKey: 'action.operation', intent: entry.tier === 3 ? 'default' : 'default',
          enabled: entry.enabled !== false && providerSupported,
          disabledReason: providerSupported ? entry.disabled_reason : gettext('Not supported by this engine version.'),
          execute: () => openDescriptorOperation(itemData, item,
            bundle.kinds[resourceKind].operations.find((op) => op.operation_id === entry.operation_id))});
      }
    }
  }
  return entries;
}

/**
 * Open the descriptor Server editor for registering ('create', under a server group item) or
 * editing ('alter', on a server item) a provider endpoint. Resolves true when it opened and false
 * when the legacy dialog must handle it: no bundle, or the engine's server form is not complete.
 */
/*
 * Engines whose registration changes the servers API refuses and routes through the provider's
 * lifecycle admission (servers/__init__.py update guard); their editor saves through the
 * endpoint's workspace action instead.
 */
export const LIFECYCLE_EDIT_ENGINES = new Set(['mysql']);

/**
 * Reload the engine_type connector branch under a server_group after a server is registered so
 * localhost_placeholder is replaced and the new server appears immediately under Connectors › <Engine>.
 */
export async function refreshConnectorAfterServerSave(engine, serverGroupItem, createdServerId) {
  const tree = pgAdmin.Browser.tree;
  if (!tree || !serverGroupItem || !engine) return false;
  const navEngineId = engine === 'opensearch_sql_ppl' ? 'opensearch' : engine;
  if (typeof tree.isOpen === 'function' && !tree.isOpen(serverGroupItem)) {
    await tree.open?.(serverGroupItem);
  }
  const connectors = tree.children?.(serverGroupItem) || [];
  const engineItem = connectors.find(
    (c) =>
      c?._metadata?.data?.engine_id === navEngineId ||
      c?._metadata?.data?._id === navEngineId ||
      c?.fileName === `engine_type_${navEngineId}`
  );
  if (!engineItem) return false;
  try {
    await tree.unload?.(engineItem);
    engineItem._children = null;
    await tree.open?.(engineItem);
    if (createdServerId != null) {
      const serverChildren = tree.children?.(engineItem) || [];
      const createdChild = serverChildren.find(
        (s) => String(s?._metadata?.data?._id ?? s?._metadata?.data?.id) === String(createdServerId)
      );
      if (createdChild) {
        await tree.select?.(createdChild, true, 'center');
        if (createdChild._metadata?.data?.has_children) {
          await tree.open?.(createdChild);
        }
      }
    }
    return true;
  } catch {
    pgAdmin.Browser.Events?.trigger?.('pgadmin:browser:tree:refresh', engineItem, {openIfClosed: true});
    return true;
  }
}

export async function tryOpenServerForm({item, mode='create', engine, profileId, initialData={}, intent='endpoint',
  verifyNow='auto', panelTitle, applyLabel}) {
  if(!engine || !item) return false;
  const api = getApiInstance();
  let bundle;
  try {
    bundle = await descriptorClient(api).bundle(engine);
  } catch {
    return false;
  }
  const form = bundle?.forms?.server;
  if(!form || form.status !== 'complete' || !editorAvailable(bundle, 'server')) return false;
  const tree = pgAdmin.Browser.tree;
  const serverNode = pgAdmin.Browser.Nodes.server;
  const nodeData = tree.itemData(item);
  const treeNodeInfo = tree.getTreeNodeHierarchy(item);
  const base = generateNodeUrl.call(serverNode, treeNodeInfo, mode === 'create' ? 'create' : 'edit', nodeData, false,
    serverNode.url_jump_after_node);
  const urlFor = (isNew) => base + (isNew ? '' : nodeData._id);
  const lifecycleUrl = mode !== 'create' && LIFECYCLE_EDIT_ENGINES.has(engine) ?
    urlFor(false).replace('/obj/', '/cde_workspace/') : undefined;
  const workspace = pgAdmin.Browser.docker.default_workspace;
  const panelId = mode === 'create' ? `id-server-register-${++editorSequence}` : `id-server-edit-${nodeData._id}`;
  const onClose = () => closeInlineOrWorkspaceTab(panelId, workspace);
  const onSaved = (response) => {
    setTimeout(() => serverNode.clear_cache?.(item), 0);
    if(mode !== 'create' && !response?.node) {
      // A lifecycle update returns the endpoint, not a tree node: reload the node instead.
      tree.refresh?.(item);
      onClose();
      return;
    }
    if(mode === 'create') {
      const createdId = response?.node?._id ?? response?.node?.id;
      void refreshConnectorAfterServerSave(engine, item, createdId).then((refreshed) => {
        if (!refreshed && response?.node) {
          pgAdmin.Browser.Events.trigger('pgadmin:browser:tree:add', {...response.node}, {...treeNodeInfo});
        }
      });
    } else {
      pgAdmin.Browser.Events.trigger('pgadmin:browser:tree:update', nodeData, response.node, treeNodeInfo, {
        success: (updated, next, previous) => {
          pgAdmin.Browser.Events.trigger('pgadmin:browser:node:updated', updated, next, previous);
          pgAdmin.Browser.Events.trigger('pgadmin:browser:node:server:updated', updated, next, previous);
        },
      });
    }
    onClose();
  };
  const title = panelTitle || gettext('Register server');
  const content = <ErrorBoundary>
    <ServerRegistrationHost api={api} engine={engine} version={nodeData.verified_runtime_version}
      versionSupport={nodeData.version_support}
      mode={mode === 'create' ? 'create' : 'alter'} urlFor={urlFor} initialData={initialData} profileId={profileId}
      intent={intent} verifyNow={verifyNow} displayName={panelTitle} applyLabel={applyLabel}
      onClose={onClose} onSaved={onSaved}
      lifecycleUrl={lifecycleUrl} />
  </ErrorBoundary>;
  openInlineOrWorkspaceTab(panelId, title, content, workspace);
  return true;
}
