/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import _ from 'lodash';
import gettext from 'sources/gettext';
import pgAdmin from 'sources/pgadmin';
import getApiInstance from 'sources/api_instance';
import endpointProfiles from 'pgadmin.cdeadmin.endpoint_profiles';
import {
  LEGACY_REGISTRATION_RETIRED, familyEditorContextActions, promptEndpointVerification,
  providerEndpointUrl, refreshProviderListing, reportServerEditorFailure, tryOpenFamilyEditor, tryOpenServerForm,
} from './ProviderObjectEditor';
import {diagramChoices} from 'sources/cdeadmin_ui/integrations/ddn/toDiagramMenu';
import {isTableShortcut, postDesignShortcut, tableShortcutFields} from 'sources/cdeadmin_ui/integrations/ddn/designShortcut';
import {postIntent as postQueryDatasourceIntent} from 'sources/cdeadmin_ui/modules/bi_jobs/queryIntent';
import {isObjectPermissionsSupported} from 'sources/cdeadmin_ui/surfaces/ObjectPropertiesInspector';
import {
  BI_DESIGN_OPEN_EVENT,
  CUBE_OPEN_EVENT,
  ERD_MODEL_OPEN_EVENT,
  SCREEN_MESH_OPEN_EVENT,
  requestERDModelCreate,
} from 'sources/cdeadmin_ui/integrations/ddn';

const ACTION_SCHEMA = 'cdeadmin.context-action.v1';
const SAFE_HANDLERS = new Set([
  'toggle_favourite', 'clear_credentials', 'connector_info', 'edit_endpoint',
  'forget_endpoint', 'open_workspace', 'open_tool', 'open_firebird_fleet', 'open_mysql_fleet', 'open_mysql_dashboard_editor', 'open_postgresql_fleet', 'open_postgresql_dashboard_editor', 'open_postgresql_monitor', 'open_firebird_docker', 'open_firebird_dashboard_editor', 'refresh_node', 'refresh_listing',
  'open_mariadb_fleet', 'open_mariadb_dashboard_editor', 'open_duckdb_fleet', 'open_duckdb_dashboard_editor',
  'open_sqlite_fleet', 'open_sqlite_dashboard_editor',
  'open_mysql_host', 'open_mysql_routers', 'open_mysql_physical', 'open_mysql_local_clone', 'open_mysql_binlogs', 'open_mysql_instance_backups', 'open_mysql_instance_restores', 'open_mysql_topologies', 'open_mysql_sandboxes', 'open_mariadb_binlogs', 'open_mysql_binlog_replay', 'open_mariadb_binlog_replay', 'open_mysql_raw_binlogs',
  'register_endpoint', 'verify_endpoint', 'disconnect_endpoint',
  'add_to_diagram',
  // Inherited PostgreSQL utilities opened from a provider-tree node (M6).
  'open_inherited_tool',
]);

function defineMenuCategory(msgid, priority) {
  return Object.freeze({
    get label() {
      return gettext(msgid);
    },
    priority,
  });
}

export const PROVIDER_MENU_CATEGORIES = Object.freeze({
  register: defineMenuCategory('Registration', 10),
  connection: defineMenuCategory('Connection', 20),
  database: defineMenuCategory('Database workspace', 30),
  'database-lifecycle': defineMenuCategory('Definition and lifecycle', 40),
  backup: defineMenuCategory('Backup', 50),
  restore: defineMenuCategory('Restore', 60),
  diagnostics: defineMenuCategory('Diagnostics and verification', 70),
  maintenance: defineMenuCategory('Maintenance', 80),
  availability: defineMenuCategory('Availability', 90),
  security: defineMenuCategory('Security and authorization', 100),
  object: defineMenuCategory('Object workspace', 110),
  generate_sql: defineMenuCategory('Generate SQL', 115),
  operations: defineMenuCategory('Object operations', 120),
  endpoint: defineMenuCategory('Endpoint registration', 130),
  information: defineMenuCategory('Information', 140),
});

export function registerProviderMenuCategories(browser, actions) {
  if(!browser) return;
  browser.menu_categories ||= {};
  new Set((actions || []).map((item) => item.category).filter(Boolean))
    .forEach((categoryId) => {
      const definition = PROVIDER_MENU_CATEGORIES[categoryId];
      if(!definition || browser.menu_categories[categoryId]) return;
      browser.menu_categories[categoryId] = {
        name: categoryId,
        get label() {
          return definition.label;
        },
        priority: definition.priority,
        single: true,
      };
    });
}

function selectedAction(commandId, itemData) {
  return (itemData?.cde_context_actions || []).find(
    (candidate) => candidate.command_id === commandId
  );
}

function serverSelection(item) {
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

function hasNavigatorOrProjectShell() {
  if (typeof document === 'undefined' || typeof window === 'undefined') {
    return false;
  }
  return Boolean(
    document.querySelector('[data-cdeadmin-qa-key="data-navigator-work-area"]') ||
    document.querySelector('[data-cdeadmin-qa-key="project-shell-backdrop"]')
  );
}

function focusNavigatorPropertiesTab(tree, targetItem) {
  if (targetItem) {
    void tree?.select?.(targetItem);
    const selectedData = tree?.itemData?.(targetItem);
    pgAdmin.Browser?.Events?.trigger?.('pgadmin-browser:tree:selected', targetItem, selectedData);
  }
  window.dispatchEvent(
    new CustomEvent('scratchrobin:open-app-surface', {
      detail: {appId: 'data-navigator', payload: {tab: 'properties', focusEditor: true}},
    })
  );
  const selectProperties = () => {
    window.dispatchEvent(
      new CustomEvent('scratchrobin:navigator-select-tab', {
        detail: {tab: 'properties', focusEditor: true},
      })
    );
  };
  selectProperties();
  if (typeof window.setTimeout === 'function') {
    window.setTimeout(selectProperties, 0);
  }
}

export function openNodeServerProperties(itemData, item) {
  const tree = pgAdmin.Browser?.tree;
  const targetItem = item || tree?.selected?.();
  const targetData = itemData || (targetItem ? tree?.itemData?.(targetItem) : null);
  const serverNode = pgAdmin.Browser?.Nodes?.server;
  if (hasNavigatorOrProjectShell()) {
    focusNavigatorPropertiesTab(tree, targetItem);
    return true;
  }
  if (targetData?._type === 'localhost_placeholder') {
    return serverNode?.callbacks?.register_engine_server?.call(serverNode, {
      item: targetItem,
      engineId: targetData.engine_id,
      panelTitle: gettext('Server Properties — %s', targetData.label || 'localhost'),
      applyLabel: gettext('Apply Changes'),
      registrationContext: {
        host: 'localhost',
        registration_intent: 'endpoint',
      },
    });
  }
  const endpoint = serverSelection(targetItem);
  const engine = endpoint.data?.cde_engine_id;
  if (endpoint.item && engine) {
    return tryOpenServerForm({
      item: endpoint.item,
      mode: 'alter',
      engine,
      profileId: endpoint.data.cde_profile_id,
      verifyNow: 'auto',
      applyLabel: gettext('Apply Changes'),
      panelTitle: gettext('Server Properties — %s', endpoint.data.label || endpoint.data._label),
    });
  }
  return false;
}

export function openNodeDatabaseProperties(itemData, item, fallbackMenu = null) {
  const tree = pgAdmin.Browser?.tree;
  const targetItem = item || tree?.selected?.();
  if (hasNavigatorOrProjectShell()) {
    focusNavigatorPropertiesTab(tree, targetItem);
    return true;
  }
  if (fallbackMenu) {
    return executeProviderAction(fallbackMenu, itemData, targetItem);
  }
  return false;
}

export function openObjectPermissionsInspector(itemData, item) {
  const tree = pgAdmin.Browser?.tree;
  const targetItem = item || tree?.selected?.();
  focusNavigatorPropertiesTab(tree, targetItem);
  const selectPermissions = () => {
    window.dispatchEvent(
      new CustomEvent('scratchrobin:navigator-dashboard-state', {
        detail: {propertiesSectionFilter: 'permissions'},
      })
    );
  };
  if (typeof window !== 'undefined') {
    selectPermissions();
    if (typeof window.setTimeout === 'function') {
      window.setTimeout(selectPermissions, 0);
    }
  }
  return true;
}

function showConnectorInformation(args, context) {
  const title = context.itemData?.label || context.itemData?._label ||
    gettext('Connector information');
  const body = _.escape(JSON.stringify(args, null, 2));
  pgAdmin.Browser.notifier.alert(
    gettext('%s information', title), `<pre>${body}</pre>`
  );
  return false;
}

// Each shortcut opens its designer application and is then handed to that
// designer's navigator (see integrations/ddn/designShortcut.js), which opens
// the matching create or import dialog filled in from the clicked node.
const DESIGN_SHORTCUT_TARGETS = Object.freeze({
  erd_from_database: {appId: 'erd-designer', shortcut: true},
  where_used: {appId: 'erd-designer', shortcut: true},
  cube_from_table: {appId: 'cube-designer', shortcut: true},
  // The table entry creates a query datasource in an Analytics job (docs/ANALYTICS_MODULE.md section 5, AN-Q-01).
  query_datasource_from_table: {
    appId: 'analytics',
    openEvent: null,
    requestCreate: null,
    postIntent: postQueryDatasourceIntent,
  },
  screen_mesh_from_table: {appId: 'screen-mesh-designer', shortcut: true},
});

const ACTIVITY_APP_SURFACE = Object.freeze({
  'activity.diagrams': 'erd-designer',
  'activity.erd-models': 'erd-designer',
  'activity.cubes': 'cube-designer',
  'activity.bi': 'bi-designer',
  'activity.bi-designs': 'bi-designer',
  'activity.analytics': 'analytics',
  'activity.screen-meshes': 'screen-mesh-designer',
});

const SURFACE_APP_TARGETS = Object.freeze({
  analytics: {appId: 'analytics'},
  'bi.questions': {appId: 'bi-designer', openEvent: BI_DESIGN_OPEN_EVENT},
  'design.bi': {appId: 'bi-designer', openEvent: BI_DESIGN_OPEN_EVENT},
  'erd.models': {appId: 'erd-designer', openEvent: ERD_MODEL_OPEN_EVENT},
  'design.erd': {appId: 'erd-designer', openEvent: ERD_MODEL_OPEN_EVENT},
  'cubes.models': {appId: 'cube-designer', openEvent: CUBE_OPEN_EVENT},
  'design.cube': {appId: 'cube-designer', openEvent: CUBE_OPEN_EVENT},
  'screen.meshes': {appId: 'screen-mesh-designer', openEvent: SCREEN_MESH_OPEN_EVENT},
  'design.screen_mesh': {appId: 'screen-mesh-designer', openEvent: SCREEN_MESH_OPEN_EVENT},
  'security.manager': {appId: 'security-manager', openEvent: 'scratchrobin:open-security-manager'},
});

export function openSecurityManagerSurface(endpoint, itemData = null, args = {}, customTitle = '') {
  const engine =
    args.engine ||
    itemData?.cde_engine_id ||
    endpoint?.data?.cde_engine_id ||
    itemData?.server_type ||
    'postgresql';
  const sid = Number(
    args.sid ??
    endpoint?.data?._id ??
    endpoint?.data?.id ??
    itemData?.cde_endpoint_id ??
    itemData?.server_id ??
    itemData?._id ??
    0
  );
  const databaseTargetId =
    args.database_target_id ||
    itemData?.cde_database_target_id ||
    (itemData?._type === 'cde_database_target' ? itemData._id : '') ||
    '';
  const endpointLabel =
    args.endpointLabel ||
    itemData?.cde_database ||
    (databaseTargetId && itemData?.label) ||
    endpoint?.data?.label ||
    endpoint?.data?._label ||
    '';
  const normalizedEngine = engine === 'pg' ? 'postgresql' : String(engine).toLowerCase();
  const scope =
    args.scope ||
    (normalizedEngine === 'firebird' && databaseTargetId ? 'database' : 'server');
  const initialKind =
    args.kind ||
    args.initialKind ||
    args.resource_kind ||
    (itemData?.cde_resource_kind === 'role' || itemData?.cde_resource_kind === 'user'
      ? itemData.cde_resource_kind
      : normalizedEngine === 'firebird' && scope === 'database'
        ? 'role'
        : 'user');
  const initialPrincipalId =
    args.principal_id ||
    args.resource_id ||
    (itemData?.cde_resource_kind === 'role' || itemData?.cde_resource_kind === 'user'
      ? itemData.cde_resource_id || itemData.label || ''
      : '');
  const title =
    customTitle ||
    (scope === 'database'
      ? gettext('Database Roles & Authorization — %s', endpointLabel || normalizedEngine)
      : gettext('Server Users & Roles — %s', endpointLabel || normalizedEngine));

  // The descriptor-driven manager talks to the provider workspace directly.
  let endpointUrl;
  try {
    const serverNode = pgAdmin.Browser?.Nodes?.server;
    if (serverNode && endpoint?.item) {
      endpointUrl = providerEndpointUrl(serverNode, endpoint.item, endpoint.data, databaseTargetId);
    }
  } catch {
    endpointUrl = undefined;
  }

  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    window.dispatchEvent(
      new CustomEvent('scratchrobin:open-security-manager', {
        detail: {
          api: getApiInstance(),
          endpointUrl,
          version: itemData?.verified_runtime_version || endpoint?.data?.verified_runtime_version,
          sid,
          databaseTargetId,
          engine: normalizedEngine,
          scope,
          initialKind,
          initialPrincipalId,
          endpointLabel,
          title,
        },
      })
    );
    return true;
  }
  return false;
}

/**
 * Engine-neutral opener for a surface registered in the workbench tool
 * registry or ProjectShell designer surfaces. The descriptor names the
 * surface or design shortcut; the endpoint comes from the tree selection.
 */
export function openRegisteredTool(surfaceId, endpoint, title, args = {}) {
  const serverNode = pgAdmin.Browser.Nodes?.server;
  const workbench = pgAdmin.Browser?.CDEadminCommandContext?.();
  if(args?.design_shortcut || args?.activity) {
    if(!endpoint?.data) {
      throw new Error(gettext('The workbench tool host is unavailable.'));
    }
    const endpointId = Number(endpoint.data._id ?? endpoint.data.id);
    const label = endpoint.data.label || endpoint.data._label || '';
    const shortcutTarget = DESIGN_SHORTCUT_TARGETS[args.design_shortcut] || null;
    const appId = shortcutTarget?.appId || ACTIVITY_APP_SURFACE[args.activity] || 'erd-designer';
    const payload = {
      ...args,
      title,
      endpointId,
      providerId: endpoint.data.cde_engine_id,
      endpointLabel: label,
    };
    if(isTableShortcut(args.design_shortcut)) {
      Object.assign(payload, tableShortcutFields(args.design_shortcut, args.__itemData));
      // The menu label is not a title for the new design; the designer names it from the table.
      delete payload.title;
      delete payload.__itemData;
    }
    if(args.design_shortcut === 'erd_from_database') {
      // The ERD import reads the live catalog through this endpoint and
      // database (the catalog_model action), whatever the engine.
      const itemData = args.__itemData || {};
      const databaseTargetId = args.database_target_id ||
        itemData.cde_database_target_id ||
        (itemData._type === 'cde_database_target' ? itemData._id : '') || '';
      payload.database_target_id = databaseTargetId;
      payload.databaseLabel = itemData.label || itemData.cde_database || '';
      payload.endpointUrl = typeof serverNode?.generate_url === 'function' && endpoint.item ?
        providerEndpointUrl(serverNode, endpoint.item, endpoint.data, databaseTargetId) : '';
      delete payload.__itemData;
    }
    if(typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
      window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {
        detail: {appId, payload},
      }));
      if(shortcutTarget?.shortcut) postDesignShortcut(payload);
      shortcutTarget?.requestCreate?.();
      shortcutTarget?.postIntent?.(payload);
      if(shortcutTarget?.openEvent) {
        window.dispatchEvent(new CustomEvent(shortcutTarget.openEvent, {detail: payload}));
      }
      return true;
    }
    if(typeof workbench?.showActivity === 'function') {
      workbench.showActivity(args.activity);
      shortcutTarget?.requestCreate?.();
      return true;
    }
    throw new Error(gettext('The workbench tool host is unavailable.'));
  }
  if(typeof surfaceId !== 'string' || !surfaceId) {
    throw new Error(gettext('The tool descriptor does not name a surface.'));
  }
  if(!endpoint?.data) {
    throw new Error(gettext('The workbench tool host is unavailable.'));
  }
  if(surfaceId === 'security.manager') {
    return openSecurityManagerSurface(endpoint, args?.__itemData || null, args, title);
  }
  const endpointId = Number(endpoint.data._id ?? endpoint.data.id);
  const label = endpoint.data.label || endpoint.data._label || '';
  if(SURFACE_APP_TARGETS[surfaceId] && typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    const surfaceTarget = SURFACE_APP_TARGETS[surfaceId];
    const payload = {
      ...args,
      surface: surfaceId,
      title: label ? gettext('%s — %s', title, label) : title,
      endpointId,
      providerId: endpoint.data.cde_engine_id,
      endpointLabel: label,
    };
    window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {
      detail: {appId: surfaceTarget.appId, payload},
    }));
    if(surfaceTarget.openEvent) {
      window.dispatchEvent(new CustomEvent(surfaceTarget.openEvent, {detail: payload}));
    }
    return true;
  }
  if(typeof workbench?.openSurface === 'function') {
    return workbench.openSurface(surfaceId, {
      toolInstanceId: `${surfaceId}:${endpointId}`,
      restoreRef: `${surfaceId}:${endpointId}`,
      title: label ? gettext('%s — %s', title, label) : title,
      context: {providerId: endpoint.data.cde_engine_id, endpointId},
    }, {
      api: getApiInstance(),
      endpointUrl: providerEndpointUrl(serverNode, endpoint.item, endpoint.data),
      endpointLabel: label,
    }).catch((error) => pgAdmin.Browser.notifier.error(error?.message || String(error)));
  }
  const surfaceTarget = SURFACE_APP_TARGETS[surfaceId] || {appId: surfaceId, openEvent: null};
  if(typeof window !== 'undefined' && typeof window.dispatchEvent === 'function') {
    const payload = {
      ...args,
      surface: surfaceId,
      title: label ? gettext('%s — %s', title, label) : title,
      endpointId,
      providerId: endpoint.data.cde_engine_id,
      endpointLabel: label,
    };
    window.dispatchEvent(new CustomEvent('scratchrobin:open-app-surface', {
      detail: {appId: surfaceTarget.appId, payload},
    }));
    if(surfaceTarget.openEvent) {
      window.dispatchEvent(new CustomEvent(surfaceTarget.openEvent, {detail: payload}));
    }
    return true;
  }
  throw new Error(gettext('The workbench tool host is unavailable.'));
}

function dispatch(action, args, context) {
  const tree = pgAdmin.Browser.tree;
  const item = context.item || tree.selected();
  const serverNode = pgAdmin.Browser.Nodes.server;
  const endpoint = serverSelection(item);
  switch(action.handler) {
  case 'open_mysql_host':
    return serverNode.callbacks.open_mysql_host.call(serverNode,{item:endpoint.item});
  case 'open_mysql_routers':
    return serverNode.callbacks.open_mysql_routers.call(serverNode,{item:endpoint.item});
  case 'open_mysql_physical':
    return serverNode.callbacks.open_mysql_physical.call(serverNode,{item:endpoint.item});
  case 'open_mysql_local_clone':
    return serverNode.callbacks.open_mysql_local_clone.call(serverNode,{item:endpoint.item});
  case 'open_mysql_raw_binlogs':
    return serverNode.callbacks.open_mysql_raw_binlogs.call(serverNode,{item:endpoint.item});
  case 'open_mysql_binlog_replay':
    return serverNode.callbacks.open_mysql_binlog_replay.call(serverNode,{item:endpoint.item});
  case 'open_mariadb_binlog_replay':
    return serverNode.callbacks.open_mariadb_binlog_replay.call(serverNode,{item:endpoint.item});
  case 'open_mysql_binlogs':
    return serverNode.callbacks.open_mysql_binlogs.call(serverNode,{item:endpoint.item});
  case 'open_mysql_instance_backups':
    return serverNode.callbacks.open_mysql_instance_backups.call(serverNode,{item:endpoint.item});
  case 'open_mysql_instance_restores':
    return serverNode.callbacks.open_mysql_instance_restores.call(serverNode,{item:endpoint.item});
  case 'open_mysql_sandboxes':
    return serverNode.callbacks.open_mysql_sandboxes.call(serverNode,{item:endpoint.item});
  case 'open_mysql_topologies':
    return serverNode.callbacks.open_mysql_topologies.call(serverNode,{item:endpoint.item});
  case 'open_mariadb_binlogs':
    return serverNode.callbacks.open_mariadb_binlogs.call(serverNode,{item:endpoint.item});
  case 'open_firebird_dashboard_editor':
    return import('sources/Dialogs').then(({showFirebirdDashboardEditor}) =>
      showFirebirdDashboardEditor(endpoint.data ? Number(endpoint.data._id ?? endpoint.data.id) : undefined,
        args.database_target_id));
  case 'open_firebird_docker':
    return import('sources/Dialogs').then(({showFirebirdDocker}) => showFirebirdDocker(
      registrationContext => serverNode.callbacks.register_engine_server.call(serverNode, {item, registrationContext})));
  case 'open_duckdb_fleet':
    return import('sources/Dialogs').then(({showMySQLFleet}) => showMySQLFleet('duckdb'));
  case 'open_sqlite_fleet':
    return import('sources/Dialogs').then(({showMySQLFleet}) => showMySQLFleet('sqlite'));
  case 'open_duckdb_dashboard_editor':
    return import('sources/Dialogs').then(({showMySQLDashboardEditor}) => showMySQLDashboardEditor(
      endpoint.data ? Number(endpoint.data._id ?? endpoint.data.id) : undefined, args.database_target_id, 'duckdb'));
  case 'open_sqlite_dashboard_editor':
    return import('sources/Dialogs').then(({showMySQLDashboardEditor}) => showMySQLDashboardEditor(
      endpoint.data ? Number(endpoint.data._id ?? endpoint.data.id) : undefined, args.database_target_id, 'sqlite'));
  case 'open_mariadb_fleet':
    return import('sources/Dialogs').then(({showMySQLFleet}) => showMySQLFleet('mariadb'));
  case 'open_mariadb_dashboard_editor':
    return import('sources/Dialogs').then(({showMySQLDashboardEditor}) => showMySQLDashboardEditor(
      endpoint.data ? Number(endpoint.data._id ?? endpoint.data.id) : undefined, args.database_target_id, 'mariadb'));
  case 'open_mysql_fleet':
    return import('sources/Dialogs').then(({showMySQLFleet}) => showMySQLFleet());
  case 'open_mysql_dashboard_editor':
    return import('sources/Dialogs').then(({showMySQLDashboardEditor}) => showMySQLDashboardEditor(
      endpoint.data ? Number(endpoint.data._id ?? endpoint.data.id) : undefined, args.database_target_id));
  case 'open_postgresql_dashboard_editor':
    // Database scope passes its target (M2, 2026-11-10); endpoint scope passes none, as before.
    return import('sources/Dialogs').then(({showPostgresqlDashboardEditor}) =>
      showPostgresqlDashboardEditor(args.database_target_id ? endpoint.data._id : undefined, args.database_target_id));
  case 'open_postgresql_monitor':
    // The PostgreSQL dashboard the inherited database node opened, for a provider database node.
    return import('sources/Dialogs').then(({showPostgresqlMonitor}) => showPostgresqlMonitor(
      endpoint.data._id, args.database_target_id, endpoint.data.label || endpoint.data._label, Boolean(args.policy_mode)));
  case 'open_postgresql_fleet':
    return import('sources/Dialogs').then(({showPostgresqlFleet}) => showPostgresqlFleet());
  case 'open_firebird_fleet':
    return import('sources/Dialogs').then(({showFirebirdFleet}) => showFirebirdFleet());
  case 'register_endpoint':
    return serverNode.callbacks.register_engine_server.call(serverNode, {
      item,
      registrationContext: args,
    });
  case 'connector_info':
    return showConnectorInformation(args, context);
  case 'refresh_node': {
    const target = args.reload_parent && tree.hasParent(item) ?
      tree.parent(item) : item;
    const targetData = tree.itemData(target);
    const node = pgAdmin.Browser.Nodes[targetData?._type];
    return node?.callbacks?.refresh?.call(node, null, target);
  }
  case 'refresh_listing':
    return refreshProviderListing(context.itemData, item);
  case 'verify_endpoint':
    // A preserved registration browsed through the provider tree connects each
    // database through the inherited per-database connect (verification is the
    // inherited server Connect, which this server has already done).
    if (args.database_target_id && endpoint.data?.cde_provider_tree) {
      return connectProviderTreeDatabase(serverNode, endpoint, args.database_target_id, item);
    }
    return serverNode.callbacks.verify_cde_endpoint.call(serverNode, {
      item: endpoint.item,
      databaseTargetId: args.database_target_id,
      ...(args.database_target_id ? {openOnSuccess: true, openOnSuccessItem: item} : {}),
    });
  case 'disconnect_endpoint':
    return serverNode.callbacks.disconnect_server.call(serverNode, {
      item: endpoint.item,
    });
  case 'open_tool':
    return openRegisteredTool(args.surface, endpoint, action.label.replace(/\.\.\.$/, ''), {
      ...args,
      __itemData: context.itemData,
    });
  case 'open_inherited_tool':
    // The registration actions (change password, clear tunnel password, copy)
    // belong to the server registration the endpoint stands for.
    return openInheritedTool(args.tool, SERVER_REGISTRATION_TOOLS.has(args.tool) ? endpoint.item : item);
  case 'add_to_diagram':
    // To Diagram: args.diagram is the submenu choice (see toDiagramEntry).
    return import('sources/cdeadmin_ui/integrations/ddn/toDiagramMenu')
      .then(({addNodeToDiagram}) => addNodeToDiagram({args, endpointUrl: providerEndpointUrl(
        serverNode, endpoint.item, endpoint.data, args.database_target_id)}))
      .catch((error) => pgAdmin.Browser.notifier.error(error?.message || String(error)));
  case 'open_workspace': {
    const engine = endpoint.data?.cde_engine_id;
    if (args?.server_mode === 'edit' && engine && LEGACY_REGISTRATION_RETIRED.has(engine)) {
      return tryOpenServerForm({
        item: endpoint.item,
        mode: 'alter',
        engine,
        profileId: endpoint.data.cde_profile_id,
        verifyNow: 'auto',
        applyLabel: gettext('Apply Changes'),
        panelTitle: gettext('Server Properties — %s', endpoint.data.label || endpoint.data._label),
      });
    }
    if (args?.server_mode === 'remove' && endpoint.item && serverNode?.callbacks?.delete_obj) {
      return serverNode.callbacks.delete_obj.call(serverNode, {
        item: endpoint.item,
        url: 'drop',
      });
    }
    if (
      args?.tab === 'administration' &&
      (args?.resource_kind === 'user' || args?.resource_kind === 'role')
    ) {
      return openSecurityManagerSurface(
        endpoint,
        context.itemData,
        args,
        action.label.replace(/\.\.\.$/, '')
      );
    }
    return serverNode.callbacks.open_cde_workspace.call(
      serverNode, {item: endpoint.item}, args.tab || 'resources', {
        ...args, task_title: action.label.replace(/\.\.\.$/, ''),
      }
    );
  }
  case 'edit_endpoint': {
    const legacy = () => pgAdmin.Browser.Node.callbacks.show_obj_properties.call(
      serverNode, {action: 'edit', item: endpoint.item}
    );
    const engine = endpoint.data?.cde_engine_id;
    if(!engine) return legacy();
    // Retired engines (see LEGACY_REGISTRATION_RETIRED): no legacy fallback, report instead.
    // LEGACY-FALLBACK (restore by uncommenting and removing the engine from the set):
    //   .then((opened) => opened || legacy()).catch(() => legacy());
    const retired = LEGACY_REGISTRATION_RETIRED.has(engine);
    return tryOpenServerForm({item: endpoint.item, mode: 'alter', engine, profileId: endpoint.data.cde_profile_id,
      verifyNow: 'auto', applyLabel: gettext('Apply Changes'),
      panelTitle: gettext('Server Properties — %s', endpoint.data.label || endpoint.data._label)})
      .then((opened) => {
        if(opened) return opened;
        if(retired) return reportServerEditorFailure(engine, gettext('server form unavailable'));
        return legacy();
      }).catch((error) => {
        if(retired) return reportServerEditorFailure(engine, error?.message || String(error));
        return legacy();
      });
  }
  case 'toggle_favourite': {
    // Per user, kept on the registration; the tree is refreshed to show the change.
    const serverId = endpoint.data?._id;
    return getApiInstance().put(`/cdeadmin/connections/${serverId}/favourite`,
      {favourite: args.favourite === true})
      .then(() => window.dispatchEvent(new Event('scratchrobin:connectors-changed')))
      .catch((error) => pgAdmin.Browser.notifier.error(
        error?.response?.data?.errormsg || error?.message || String(error)));
  }
  case 'clear_credentials':
    return serverNode.callbacks.clear_saved_password.call(serverNode, {
      item: endpoint.item,
    });
  case 'forget_endpoint':
    return pgAdmin.Browser.Node.callbacks.delete_obj.call(serverNode, {
      item: endpoint.item, url: 'drop',
    });
  default:
    throw new Error(gettext('The provider context action is not supported.'));
  }
}

export function isProviderContextNode(itemData) {
  return Array.isArray(itemData?.cde_context_actions);
}

// An engine node's query tool is its provider's SQL workspace: the
// open_workspace action whose tab is 'studio'. Chosen by handler and tab,
// never by engine.
const isQueryToolAction = (action) => action?.handler === 'open_workspace' &&
  action?.arguments?.tab === 'studio';

/**
 * The query tool for a Data Explorer node of a CDE engine, with the closest
 * connection context: the node's own SQL workspace, else its nearest
 * ancestor's (object, database), else its server's at server scope. Returns
 * null for nodes that are not CDE engine nodes (PostgreSQL keeps the pgAdmin
 * Query Tool) and {enabled: false} when no connected context exists.
 */
export function providerQueryTool(itemData, item) {
  if(!isProviderContextNode(itemData) && !itemData?.cde_endpoint) return null;
  const tree = pgAdmin.Browser.tree;
  let current = item;
  let data = itemData;
  while(data) {
    const action = (data.cde_context_actions || []).find(isQueryToolAction);
    if(action) {
      const node = current;
      const nodeData = data;
      return {enabled: action.enabled !== false,
        disabledReason: action.disabled_reason || '',
        open: () => {
          const menu = providerContextMenuItems(nodeData, node)
            ?.find((candidate) => candidate.commandId === action.command_id);
          return menu ? executeProviderAction(menu, nodeData, node) : false;
        }};
    }
    if(data._type === 'server') {
      if(!data.cde_endpoint) return null;
      const serverItem = current;
      return {enabled: data.runtime_verification_state === 'verified',
        disabledReason: gettext('Connect to this server to open its Query Tool.'),
        open: () => pgAdmin.Browser.Nodes.server.callbacks.open_cde_workspace.call(
          pgAdmin.Browser.Nodes.server, {item: serverItem}, 'studio',
          {task_title: gettext('Query Tool')})};
    }
    current = current && tree?.hasParent(current) ? tree.parent(current) : null;
    data = current ? tree.itemData(current) : null;
  }
  return {enabled: false, disabledReason: gettext(
    'Select a server, database or object to open its Query Tool.'), open: () => false};
}

function isDatabaseConnectAction(action) {
  const suffix = String(action?.command_id || '').split('.').at(-1);
  if (suffix === 'connect' || suffix === 'connect_database') return true;
  const normalizedLabel = String(action?.label || '').trim().toLowerCase().replace(/\.+$/, '');
  return normalizedLabel === 'connect database' || normalizedLabel === 'connect to database';
}

export function providerContextMenuItems(itemData, item=null) {
  if(!isProviderContextNode(itemData)) return null;
  const rt = (txt) =>
    typeof gettext.retranslate === 'function' ? gettext.retranslate(txt) : gettext(txt);
  const seenCommandIds = new Set();
  const isDbNode =
    itemData?._type === 'cde_database_target' || itemData?.cde_resource_kind === 'database';
  let seenDbConnect = false;
  return itemData.cde_context_actions.filter((action) => {
    if (
      action?.schema !== ACTION_SCHEMA ||
      typeof action.command_id !== 'string' ||
      typeof action.label !== 'string' ||
      !SAFE_HANDLERS.has(action.handler)
    ) {
      return false;
    }
    if (seenCommandIds.has(action.command_id)) return false;
    if (isDbNode && isDatabaseConnectAction(action)) {
      if (seenDbConnect) return false;
      seenDbConnect = true;
    }
    seenCommandIds.add(action.command_id);
    return true;
  }).map((action) => ({
    name: action.command_id.replace(/[^a-zA-Z0-9_]+/g, '_'),
    commandId: action.command_id,
    commandVersion: action.command_version || 1,
    label: rt(action.label),
    description: action.description ? rt(action.description) : '',
    disabledReason: action.disabled_reason ? rt(action.disabled_reason) : '',
    iconKey: action.icon_key || 'command.default',
    category: action.menu_group || 'common',
    priority: action.priority ?? 100,
    intent: action.mutation_class || 'read',
    applies: ['object', 'context'],
    enable: () => selectedAction(action.command_id, itemData)?.enabled !==
      false,
    commandArguments: () => ({
      ...(selectedAction(action.command_id, itemData)?.arguments || {}),
    }),
    commandHandler: (args, context) => dispatch(action, args, {
      ...context, item: item || context.item, itemData,
    }),
    handler: action.handler,
    requiresConfirmation: Boolean(action.requires_confirmation),
    macroCallable: action.macro_callable !== false,
  }));
}

/**
 * Open an inherited PostgreSQL utility on a provider-tree item (M6,
 * 2026-11-11). The utilities read the item through the tree hierarchy and
 * legacyNodeData, which turn a provider database target or resource into
 * the inherited node they stand for, so they run unchanged.
 */
const SERVER_REGISTRATION_TOOLS = new Set(['change_password', 'clear_tunnel_password', 'copy_server']);

export function openInheritedTool(tool, item) {
  const browser = pgAdmin.Browser;
  const serverNode = browser.Nodes?.server;
  switch(tool) {
  case 'change_password':
    return serverNode.callbacks.change_password.call(serverNode, {item});
  case 'clear_tunnel_password':
    return serverNode.callbacks.clear_sshtunnel_password.call(serverNode, {item});
  case 'copy_server':
    return serverNode.callbacks.show_obj_properties.call(serverNode, {action: 'copy', item});
  case 'backup':
    return browser.Backup.backupObjects(null, item);
  case 'restore':
    return browser.Restore.restoreObjects(null, item);
  case 'import_export':
    return pgAdmin.Tools.import_utility.callback_import_export({}, item);
  case 'psql':
    return pgAdmin.Tools.Psql.openPsqlTool({}, item);
  case 'grant_wizard':
    return browser.GrantWizard.start_grant_wizard(null, item);
  case 'search_objects':
    return pgAdmin.Tools.SearchObjects.show_search_objects(null, item);
  case 'maintenance':
    return pgAdmin.Tools.maintenance.callback_maintenance({}, item);
  case 'debugger':
    // Direct debugging of the function or procedure the node stands for.
    return pgAdmin.Tools.Debugger.getFunctionInformation({data: {debug_type: 'direct'}}, item);
  case 'debugger_indirect':
    return pgAdmin.Tools.Debugger.checkFuncDebuggable({data: {debug_type: 'indirect'}}, item);
  case 'schema_diff':
    return pgAdmin.Tools.SchemaDiff.launchSchemaDiff();
  default:
    throw new Error(gettext('The inherited tool "%s" is not known.', String(tool)));
  }
}

function isCredentialRequiredError(error) {
  const status = error?.response?.status ?? error?.status;
  const data = error?.response?.data;
  const code =
    error?.code ||
    data?.code ||
    data?.data?.code ||
    data?.result?.code ||
    data?.error?.code;
  if (code === 'CREDENTIAL_REQUIRED') return true;
  if (
    status === 401 &&
    /credential|verify|password/i.test(String(data?.errormsg || error?.message || ''))
  ) {
    return true;
  }
  return false;
}

/**
 * Connect one database of a preserved registration that the provider tree
 * browses, then open its node. The server endpoint owns the check; the browser
 * only reports the outcome.
 */
export function connectProviderTreeDatabase(serverNode, endpoint, databaseTargetId, item) {
  const tree = pgAdmin.Browser.tree;
  const url = serverNode.generate_url(endpoint.item, 'cde_database_connect', endpoint.data, true);
  return getApiInstance().post(url, {database_target_id: databaseTargetId}).then((response) => {
    pgAdmin.Browser.notifier.success(response.data?.info || gettext('Database connected.'));
    if (item) {
      // Selecting the node before it was connected cached a refusal; reload it.
      const node = pgAdmin.Browser.Nodes[tree.itemData(item)?._type];
      Promise.resolve(node?.callbacks?.refresh?.call(node, null, item)).finally(() => {
        tree.select(item);
        tree.open(item);
      });
    }
    return true;
  }).catch((error) => {
    const message = error?.response?.data?.errormsg || error?.message || String(error);
    pgAdmin.Browser.notifier.error(message);
    return false;
  });
}

export function executeProviderAction(menu, itemData, item) {
  const invokeOnce = () => menu.commandHandler(
    menu.commandArguments({itemData, item}), {itemData, item}
  );
  const invoke = () => {
    const result = invokeOnce();
    if (!result || typeof result.then !== 'function') {
      return result;
    }
    return result.catch(async (error) => {
      if (isCredentialRequiredError(error)) {
        const endpoint = serverSelection(item || pgAdmin.Browser?.tree?.selected?.());
        const args = menu.commandArguments({itemData, item});
        const databaseTargetId = args?.database_target_id || itemData?.cde_database_target_id;
        if (endpoint.item) {
          const verified = await promptEndpointVerification(endpoint.item, databaseTargetId);
          if (verified) {
            return invokeOnce();
          }
        }
        return false;
      }
      throw error;
    });
  };
  if(!menu.requiresConfirmation) return invoke();
  return pgAdmin.Browser.notifier.confirm(
    gettext('Confirm provider action'),
    gettext('Are you sure you want to continue with “%s”?', menu.label),
    invoke,
    ()=>true,
    gettext('Continue'),
    gettext('Cancel')
  );
}

export async function openProviderObject(itemData, item) {
  if (itemData?.cde_resource_kind === 'user' || itemData?.cde_resource_kind === 'role') {
    const endpoint = serverSelection(item || pgAdmin.Browser?.tree?.selected?.());
    if (openSecurityManagerSurface(endpoint, itemData)) {
      return true;
    }
  }
  // Descriptor-driven family editor first (design phase 2); the legacy
  // provider workspace remains the fallback until every kind has an editor.
  const opened = await tryOpenFamilyEditor(itemData, item);
  if (opened) return opened;
  // null: the object no longer exists and the user was told; do not fall through to other surfaces.
  if (opened === null) return false;
  const inspected = await tryOpenFamilyEditor(itemData, item, {mode: 'inspect'});
  if (inspected) return inspected;
  const menu = providerContextMenuItems(itemData, item)?.find(
    (candidate) => candidate.commandId.endsWith('.browse')
  );
  if (menu?.enable()) return executeProviderAction(menu, itemData, item);
  pgAdmin.Browser.notifier.error(
    gettext('The provider has not made an object browser available for this object.')
  );
  return false;
}

// To Diagram opens a submenu of the diagrams the user can edit (kept from
// the last listing; the first opening may still be loading) and New diagram.
function toDiagramEntry(menu, itemData, item) {
  const choices = diagramChoices();
  const listed = choices === null ? [{id: `${menu.commandId}.loading`,
    label: gettext('Loading diagrams…'), enabled: false, execute: () => false}] :
    choices.map(({project, asset}) => ({
      id: `${menu.commandId}.${asset.asset_id}`, label: asset.name, iconKey: 'tool.erd',
      enabled: true, execute: () => menu.commandHandler({
        ...menu.commandArguments({itemData, item}), diagram: {project, asset},
      }, {itemData, item}),
    }));
  return {
    id: menu.commandId, label: menu.label, description: menu.description,
    iconKey: menu.iconKey, enabled: menu.enable(itemData, item),
    disabledReason: menu.disabledReason,
    providerId: itemData?.cde_provider_id || '', objectTypes: [itemData?._type || 'object'],
    children: [...listed, {id: `${menu.commandId}.new`, label: gettext('New diagram…'),
      iconKey: 'action.new', enabled: true, execute: () => {
        // A new diagram of the clicked database (or table's database): the ERD
        // designer opens its catalog import for this endpoint.
        const endpoint = serverSelection(item);
        if(endpoint?.data) {
          return openRegisteredTool('', endpoint, gettext('New diagram'), {
            ...menu.commandArguments({itemData, item}),
            design_shortcut: 'erd_from_database',
          });
        }
        requestERDModelCreate();
        return true;
      }}],
  };
}

const SERVER_PROMOTED_SUFFIXES = new Set([
  'verify',
  'disconnect',
  'create_database',
  'register_database',
  'forget',
]);

const DATABASE_PROMOTED_SUFFIXES = new Set([
  'properties',
  'studio',
  'connect',
  'edit',
  'alter',
  'drop',
]);

const UNVERIFIED_ENDPOINT_REASONS = new Set([
  'Verify this endpoint before using it.',
  'Endpoint is not verified.',
]);

/**
 * Server-level database registration and creation actions (`open_workspace`)
 * automatically invoke `verify_cde_endpoint` first when the server session is
 * unverified, so they remain directly selectable on `server` nodes.
 */
export function canLaunchServerMenu(menu, itemData, item) {
  if (!menu) return false;
  if (menu.enable?.(itemData, item)) return true;
  if (
    itemData?._type !== 'server' ||
    (menu.handler !== 'open_workspace' && menu.handler !== 'open_tool') ||
    !UNVERIFIED_ENDPOINT_REASONS.has(menu.disabledReason)
  ) {
    return false;
  }
  if (menu.handler === 'open_tool') {
    const args = typeof menu.commandArguments === 'function' ? menu.commandArguments({itemData, item}) : {};
    return args?.surface === 'security.manager';
  }
  const suffix = String(menu.commandId).split('.').at(-1);
  if (suffix !== 'register_database' && suffix !== 'create_database') {
    return false;
  }
  if (suffix === 'create_database' && itemData?.cde_profile_id) {
    const profile = endpointProfiles?.get?.(itemData.cde_profile_id);
    if (profile?.form_contract?.database?.forms?.create?.supported === false) {
      return false;
    }
  }
  return true;
}

export function providerTreeContextActions(itemData, item=null) {
  const menus = providerContextMenuItems(itemData, item);
  if(menus === null) return null;
  const nodeType = itemData?._type;
  const grouped = new Map();
  const pushCommon = (entry) => {
    if (!grouped.has('common')) grouped.set('common', []);
    grouped.get('common').push(entry);
  };

  if (nodeType === 'localhost_placeholder') {
    return [{
      id: 'localhost-server-properties',
      label: gettext('Properties...'),
      description: gettext('Edit server connection settings, port, and credentials'),
      iconKey: 'action.properties',
      intent: 'default',
      enabled: true,
      requiresConfirmation: false,
      execute: () => openNodeServerProperties(itemData, item),
      providerId: itemData?.cde_provider_id || itemData?.engine_id || itemData?.cde_engine_id || '',
      objectTypes: [nodeType],
    }];
  }

  if (nodeType === 'server') {
    pushCommon({
      id: 'server-endpoint-properties',
      label: gettext('Properties...'),
      description: gettext('Edit server connection settings, port, and credentials'),
      iconKey: 'action.properties',
      intent: 'default',
      enabled: true,
      requiresConfirmation: false,
      execute: () => openNodeServerProperties(itemData, item),
      providerId: itemData?.cde_provider_id || itemData?.engine_id || itemData?.cde_engine_id || '',
      objectTypes: [nodeType],
    });
  }

  // Descriptor-driven entries (family editor, create, tier 2/3 operations)
  // merge into the same categories; legacy entries with the same operation
  // id yield to them.
  const descriptorEntries = familyEditorContextActions(itemData, item);
  const descriptorOperationIds = new Set(descriptorEntries.map((entry) => entry.id.replace(/^descriptor-op-/, '')));
  if (descriptorOperationIds.has('family-editor-edit')) descriptorOperationIds.add('alter');
  if (descriptorOperationIds.has('family-editor-inspect')) descriptorOperationIds.add('inspect');
  if (descriptorOperationIds.has('family-editor-drop')) descriptorOperationIds.add('drop');
  // A database node edited with the family editor has no separate connection form to open.
  if (descriptorOperationIds.has('family-editor-edit') && itemData?._type === 'cde_database_target' &&
      itemData.cde_family_database_editor === true) descriptorOperationIds.add('edit');
  if (nodeType === 'cde_resource_group' &&
      descriptorEntries.some((entry) => String(entry.id || '').startsWith('family-editor-create'))) {
    descriptorOperationIds.add('create');
  }
  descriptorEntries.forEach((entry) => {
    if(!grouped.has(entry.category)) grouped.set(entry.category, []);
    grouped.get(entry.category).push({providerId: itemData?.cde_provider_id || '', objectTypes: [nodeType || 'object'],
      ...entry});
  });

  let hasServerRemove = false;
  let hasDatabaseProperties = false;

  menus.forEach((menu)=>{
    const suffix = String(menu.commandId).split('.').at(-1);
    const menuArgs = typeof menu.commandArguments === 'function' ?
      menu.commandArguments({itemData, item}) : null;
    if(descriptorOperationIds.has(suffix) ||
        (menuArgs?.operation_id && descriptorOperationIds.has(String(menuArgs.operation_id)))) return;

    if ((nodeType === 'server' || nodeType === 'cde_database_target') && menu.handler === 'register_endpoint') {
      return;
    }
    if (nodeType === 'server' && suffix === 'properties') {
      return;
    }
    if (nodeType === 'cde_database_target' && suffix === 'remove') {
      return;
    }

    let category = menu.category || 'object';
    let label = menu.label;
    let execute = () => executeProviderAction(menu, itemData, item);

    if (nodeType === 'engine_type' && category === 'register') {
      category = 'common';
    } else if (nodeType === 'server' && SERVER_PROMOTED_SUFFIXES.has(suffix)) {
      category = 'common';
      if (suffix === 'forget') {
        hasServerRemove = true;
        label = gettext('Remove Server...');
      }
    } else if (nodeType === 'cde_database_target' && DATABASE_PROMOTED_SUFFIXES.has(suffix)) {
      category = 'common';
      if (suffix === 'properties') {
        hasDatabaseProperties = true;
        label = gettext('Properties...');
        execute = () => openNodeDatabaseProperties(itemData, item, menu);
      }
    }

    if(!grouped.has(category)) grouped.set(category, []);
    if(menu.handler === 'add_to_diagram') {
      grouped.get(category).push(toDiagramEntry(menu, itemData, item));
      return;
    }
    const launchable = canLaunchServerMenu(menu, itemData, item);
    grouped.get(category).push({
      id: menu.commandId,
      label,
      description: menu.description,
      iconKey: menu.iconKey,
      intent: menu.intent === 'destructive' ? 'destructive' : 'default',
      enabled: launchable,
      disabledReason: launchable ? '' : menu.disabledReason,
      requiresConfirmation: menu.requiresConfirmation,
      execute,
      providerId: itemData?.cde_provider_id || '',
      objectTypes: [nodeType || 'object'],
    });
  });

  if (nodeType === 'cde_database_target' && !hasDatabaseProperties) {
    pushCommon({
      id: 'database-target-properties',
      label: gettext('Properties...'),
      description: gettext('View and edit settings for this database'),
      iconKey: 'action.properties',
      intent: 'default',
      enabled: true,
      requiresConfirmation: false,
      execute: () => openNodeDatabaseProperties(itemData, item),
      providerId: itemData?.cde_provider_id || itemData?.cde_engine_id || '',
      objectTypes: [nodeType],
    });
  }

  if (
    nodeType &&
    nodeType !== 'server' &&
    !itemData?.cde_section &&
    isObjectPermissionsSupported(itemData)
  ) {
    if (!grouped.has('security')) grouped.set('security', []);
    grouped.get('security').unshift({
      id: 'object-permissions-grants',
      label: gettext('Permissions & Grants...'),
      description: gettext('View and manage user/role grants on this object'),
      iconKey: 'tib.security_grants',
      intent: 'default',
      enabled: true,
      requiresConfirmation: false,
      execute: () => openObjectPermissionsInspector(itemData, item),
      providerId: itemData?.cde_provider_id || itemData?.cde_engine_id || '',
      objectTypes: [nodeType],
    });
  }

  if (nodeType === 'server' && !hasServerRemove) {
    pushCommon({
      id: 'server-endpoint-remove',
      label: gettext('Remove Server...'),
      description: gettext('Remove this server registration from ScratchBird Studio'),
      iconKey: 'action.delete',
      intent: 'destructive',
      enabled: true,
      requiresConfirmation: false,
      execute: () => {
        const serverNode = pgAdmin.Browser?.Nodes?.server;
        return serverNode?.callbacks?.delete_obj?.call(serverNode, {
          item,
          url: 'drop',
        });
      },
      providerId: itemData?.cde_provider_id || itemData?.cde_engine_id || '',
      objectTypes: [nodeType],
    });
  }

  return [...grouped.entries()].sort(([left], [right])=>{
    if (left === 'common') return -1;
    if (right === 'common') return 1;
    const a = PROVIDER_MENU_CATEGORIES[left]?.priority ?? 1000;
    const b = PROVIDER_MENU_CATEGORIES[right]?.priority ?? 1000;
    return a - b || left.localeCompare(right);
  }).flatMap(([category, children])=>category === 'common' ? children : [{
    id: `provider-category-${category}`,
    label: PROVIDER_MENU_CATEGORIES[category]?.label || category,
    iconKey: '',
    enabled: true,
    children,
  }]);
}

export default providerContextMenuItems;
