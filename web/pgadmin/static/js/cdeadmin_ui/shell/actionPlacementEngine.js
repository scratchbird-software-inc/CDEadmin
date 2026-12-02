/////////////////////////////////////////////////////////////
//
// ScratchRobin — Action, Menu & Tabbed-Notebook-Iconbar Placement Engine
//
// Copyright (C) 2026, The ScratchBird Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

import {
  STANDARD_TIB_ACTIONS,
  STANDARD_TIB_SECTIONS_BY_ID,
  normalizeTiBConfig,
} from './tibStandardConfig';

export const FALLBACK_QUICK_ACCESS_IDS = Object.freeze([
  'shell.quick.new',
  'shell.quick.save',
  'shell.quick.undo',
  'shell.quick.redo',
]);

export const ACTION_PLACEMENTS_CHANGED_EVENT = 'scratchrobin:action-placements-changed';
export const LOCAL_PLACEMENTS_STORAGE_KEY = 'scratchrobin.shell.action_placements.v1';

/**
 * Built-in baseline catalog of actions per application so the Action/Menu/Iconbar
 * editor can inspect and customize every application even before an instance of
 * that application has been opened in the current session.
 */
export const CANONICAL_APPLICATION_SURFACES = Object.freeze({
  'data-navigator': {
    menuName: 'object',
    menuLabel: 'Object',
    menuIndex: 20,
    defaultMenuActions: ['data-navigator.refresh'],
    defaultTabs: [
      {
        id: 'navigator-catalog',
        label: 'Catalog',
        groups: [{id: 'catalog', label: 'Catalog', actions: ['data-navigator.refresh']}],
      },
    ],
  },
  'sql-editor': {
    menuName: 'query',
    menuLabel: 'Query',
    menuIndex: 25,
    defaultMenuActions: ['sql.execute', 'sql.pause', 'sql.cancel', 'sql.limits'],
    defaultTabs: [
      {
        id: 'sql-execution',
        label: 'Execution',
        groups: [
          {
            id: 'run',
            label: 'Execution & Step Fetch',
            actions: ['sql.execute', 'sql.pause', 'sql.cancel', 'sql.limits'],
          },
        ],
      },
    ],
  },
  'erd-designer': {
    menuName: 'design',
    menuLabel: 'Design',
    menuIndex: 30,
    defaultMenuActions: [
      'erd.palette.entities',
      'erd.palette.udt',
      'erd.save_checkpoint',
      'erd.history',
      'erd.where_used',
    ],
    defaultTabs: [
      {
        id: 'erd-modelling',
        label: 'Modelling',
        groups: [
          {
            id: 'tools',
            label: 'Tools & Palettes',
            actions: [
              'erd.palette.entities',
              'erd.palette.udt',
              'erd.save_checkpoint',
              'erd.history',
              'erd.where_used',
            ],
          },
        ],
      },
    ],
  },
  'cube-designer': {
    menuName: 'design',
    menuLabel: 'Cube',
    menuIndex: 30,
    defaultMenuActions: [
      'cube.palette.elements',
      'cube.palette.udt',
      'cube.save_checkpoint',
      'cube.history',
    ],
    defaultTabs: [
      {
        id: 'cube-modelling',
        label: 'Dimensional',
        groups: [
          {
            id: 'tools',
            label: 'Cube Tools',
            actions: [
              'cube.palette.elements',
              'cube.palette.udt',
              'cube.save_checkpoint',
              'cube.history',
            ],
          },
        ],
      },
    ],
  },
  'bi-designer': {
    menuName: 'design',
    menuLabel: 'Analytics',
    menuIndex: 30,
    defaultMenuActions: ['bi.palette.cards', 'bi.save_checkpoint', 'bi.history', 'bi.where_used'],
    defaultTabs: [
      {
        id: 'bi-authoring',
        label: 'BI & Charts',
        groups: [
          {
            id: 'tools',
            label: 'BI Tools',
            actions: ['bi.palette.cards', 'bi.save_checkpoint', 'bi.history', 'bi.where_used'],
          },
        ],
      },
    ],
  },
  'bi-library': {
    menuName: 'design',
    menuLabel: 'Analytics',
    menuIndex: 30,
    defaultMenuActions: ['bi-library.new', 'bi-library.open', 'bi-library.import'],
    defaultTabs: [
      {
        id: 'bi-library-library',
        label: 'Library',
        groups: [
          {id: 'create', label: 'Create', actions: ['bi-library.new', 'bi-library.new_collection']},
          {id: 'open', label: 'Open', actions: ['bi-library.open']},
          {id: 'organise', label: 'Organise', actions: [
            'bi-library.rename', 'bi-library.move_to', 'bi-library.duplicate', 'bi-library.pin',
            'bi-library.bookmark', 'bi-library.tags']},
          {id: 'trash', label: 'Trash', actions: ['bi-library.trash', 'bi-library.restore', 'bi-library.delete', 'bi-library.empty', 'bi-library.trash_limits']},
          {id: 'exchange', label: 'Exchange', actions: ['bi-library.import', 'bi-library.export']},
        ],
      },
      {
        id: 'bi-library-view',
        label: 'View',
        groups: [
          {id: 'presentation', label: 'Presentation', actions: ['bi-library.presentation']},
          {id: 'find', label: 'Find & Filter', actions: [
            'bi-library.search', 'bi-library.filters', 'bi-library.clear_filters', 'bi-library.sort']},
          {id: 'show', label: 'Show', actions: [
            'bi-library.properties', 'bi-library.trash_view', 'bi-library.columns']},
        ],
      },
    ],
  },
  'bi-jobs': {
    menuName: 'design',
    menuLabel: 'Analytics',
    menuIndex: 31,
    defaultMenuActions: ['bi-jobs.new_job', 'bi-jobs.connections', 'bi-jobs.new_datasource'],
    defaultTabs: [
      {
        id: 'bi-jobs-job',
        label: 'Job',
        groups: [
          {id: 'job', label: 'Job', actions: ['bi-jobs.new_job', 'bi-jobs.refresh_jobs', 'bi-jobs.delete_job']},
          {id: 'status', label: 'Status', actions: ['bi-jobs.status']},
          {id: 'import', label: 'Import', actions: ['bi-jobs.import_bundle', 'bi-jobs.export_bundle', 'bi-jobs.convert_legacy']},
          {id: 'project', label: 'Project', actions: ['bi-jobs.attach_project']},
          {id: 'git', label: 'Git', actions: ['bi-jobs.git_history', 'bi-jobs.git_settings', 'bi-jobs.project_git']},
        ],
      },
      {
        id: 'bi-jobs-connections',
        label: 'Connections',
        groups: [{id: 'connections', label: 'Connections', actions: ['bi-jobs.connections']}],
      },
      {
        id: 'bi-jobs-datasources',
        label: 'DataSources',
        groups: [
          {id: 'datasource', label: 'DataSource', actions: [
            'bi-jobs.new_datasource', 'bi-jobs.new_join', 'bi-jobs.edit_datasource', 'bi-jobs.remove_datasource', 'bi-jobs.show_rows']},
          {id: 'cache', label: 'Cache', actions: ['bi-jobs.refresh_data']},
        ],
      },
      {
        id: 'bi-jobs-displays',
        label: 'Displays',
        groups: [
          {id: 'display', label: 'Display', actions: ['bi-jobs.new_display', 'bi-jobs.edit_display', 'bi-jobs.remove_display']},
          {id: 'dashboard', label: 'Dashboard', actions: ['bi-jobs.new_dashboard', 'bi-jobs.edit_dashboard', 'bi-jobs.remove_dashboard']},
        ],
      },
    ],
  },
  'screen-mesh-designer': {
    menuName: 'design',
    menuLabel: 'Wireframe',
    menuIndex: 30,
    defaultMenuActions: ['mesh.palette.controls', 'mesh.save_checkpoint', 'mesh.history'],
    defaultTabs: [
      {
        id: 'mesh-wireframe',
        label: 'Wireframe',
        groups: [
          {
            id: 'tools',
            label: 'Wireframe Stencil',
            actions: ['mesh.palette.controls', 'mesh.save_checkpoint', 'mesh.history'],
          },
        ],
      },
    ],
  },
  'schema-compare': {
    menuName: 'compare',
    menuLabel: 'Compare',
    menuIndex: 35,
    defaultMenuActions: [
      'schema-compare.pick_source',
      'schema-compare.pick_target',
      'schema-compare.run',
      'schema-compare.review_plan',
    ],
    defaultTabs: [
      {
        id: 'schema-compare-main',
        label: 'Schema Comparison',
        groups: [
          {
            id: 'endpoints',
            label: 'Comparison Workflow',
            actions: [
              'schema-compare.pick_source',
              'schema-compare.pick_target',
              'schema-compare.run',
              'schema-compare.review_plan',
            ],
          },
        ],
      },
    ],
  },
  'project-explorer': {
    menuName: 'project',
    menuLabel: 'Project',
    menuIndex: 28,
    defaultMenuActions: ['project.new_asset', 'project.import_ddn', 'project.export_ddn'],
    defaultTabs: [
      {
        id: 'project-assets',
        label: 'Assets',
        groups: [
          {
            id: 'assets',
            label: 'Project Assets',
            actions: ['project.new_asset', 'project.import_ddn', 'project.export_ddn'],
          },
        ],
      },
    ],
  },
});

export const CANONICAL_ACTION_CATALOG = Object.freeze([
  {id: 'shell.quick.new', label: 'New Item / Tab', icon: 'action.add', scope: 'Quick Access (3b1)'},
  {id: 'shell.quick.save', label: 'Save Active Work', icon: 'action.save', scope: 'Quick Access (3b1)'},
  {id: 'shell.quick.undo', label: 'Undo', icon: 'action.undo', scope: 'Quick Access (3b1)'},
  {id: 'shell.quick.redo', label: 'Redo', icon: 'action.redo', scope: 'Quick Access (3b1)'},
  {id: 'shell.window.toggle_left_drawer', label: 'Toggle Left Side Drawer (3a)', icon: 'navigation.sidebar', scope: 'Global Window'},
  {id: 'shell.window.toggle_right_drawer', label: 'Toggle Right Properties Drawer (3c)', icon: 'action.inspector_drawer', scope: 'Global Window'},
  {id: 'shell.window.toggle_icon_bar', label: 'Toggle Tabbed-Notebook-Bar (3b)', icon: 'view.toolbar', scope: 'Global Window'},
  {id: 'shell.window.toggle_status_bar', label: 'Toggle Status Bar (3d)', icon: 'view.status', scope: 'Global Window'},
  {id: 'shell.window.detach_active', label: 'Float Active Application Window', icon: 'action.external', scope: 'Global Window'},
  {id: 'project.settings.global', label: 'Open Preferences & Settings', icon: 'action.settings', scope: 'Global System'},
  {id: 'project.session.lock', label: 'Lock Session Screen', icon: 'security.lock', scope: 'Global System'},
  {id: 'help.reference.sql', label: 'Multi-Engine SQL Reference', icon: 'help.docs', scope: 'Global Help'},
  {id: 'help.reference.engines', label: 'Database Engine Reference', icon: 'tool.data-explorer', scope: 'Global Help'},
  {id: 'help.reference.glossary', label: 'ScratchRobin Glossary', icon: 'help.info', scope: 'Global Help'},
  {id: 'data-navigator.refresh', label: 'Refresh Catalog Branch', icon: 'action.refresh', scope: 'Data Navigator'},
  {id: 'sql.execute', label: 'Execute SQL Statement', icon: 'action.play', scope: 'SQL Editor'},
  {id: 'sql.pause', label: 'Pause Step Cursor Fetch', icon: 'action.pause', scope: 'SQL Editor'},
  {id: 'sql.cancel', label: 'Cancel Running Statement', icon: 'action.stop', scope: 'SQL Editor'},
  {id: 'sql.limits', label: 'Configure Max Rows & Rows per Step', icon: 'action.tune', scope: 'SQL Editor'},
  {id: 'erd.palette.entities', label: 'Popup Diagram Entity Stencil', icon: 'tool.erd', scope: 'ERD & Data Modelling'},
  {id: 'erd.palette.udt', label: 'Popup User-Defined Data Types & Domains', icon: 'object.domain', scope: 'ERD & Data Modelling'},
  {id: 'erd.save_checkpoint', label: 'Save Design Checkpoint', icon: 'action.save', scope: 'ERD & Data Modelling'},
  {id: 'erd.history', label: 'Checkpoint Version History', icon: 'action.history', scope: 'ERD & Data Modelling'},
  {id: 'erd.where_used', label: 'Inspect Where-Used Bindings', icon: 'action.search', scope: 'ERD & Data Modelling'},
  {id: 'cube.palette.elements', label: 'Popup Cube Measure/Dimension Stencil', icon: 'tool.cube', scope: 'Cube Designer'},
  {id: 'cube.palette.udt', label: 'Popup Dimensional Data Types', icon: 'object.domain', scope: 'Cube Designer'},
  {id: 'cube.save_checkpoint', label: 'Save Cube Checkpoint', icon: 'action.save', scope: 'Cube Designer'},
  {id: 'cube.history', label: 'Cube Version History', icon: 'action.history', scope: 'Cube Designer'},
  {id: 'bi.palette.cards', label: 'Popup BI Chart & Filter Stencil', icon: 'tool.bi', scope: 'BI Questions & Dashboards'},
  {id: 'bi.save_checkpoint', label: 'Save BI Checkpoint', icon: 'action.save', scope: 'BI Questions & Dashboards'},
  {id: 'bi.history', label: 'BI Version History', icon: 'action.history', scope: 'BI Questions & Dashboards'},
  {id: 'bi.where_used', label: 'Inspect BI Data Lineage', icon: 'action.search', scope: 'BI Questions & Dashboards'},
  {id: 'mesh.palette.controls', label: 'Popup Wireframe Control & Region Stencil', icon: 'tool.screen-mesh', scope: 'Screen Mesh Designer'},
  {id: 'mesh.save_checkpoint', label: 'Save Screen Mesh Checkpoint', icon: 'action.save', scope: 'Screen Mesh Designer'},
  {id: 'mesh.history', label: 'Screen Mesh History', icon: 'action.history', scope: 'Screen Mesh Designer'},
  {id: 'schema-compare.pick_source', label: 'Choose Source Endpoint / Design', icon: 'action.source_endpoint', scope: 'Schema Comparison'},
  {id: 'schema-compare.pick_target', label: 'Choose Target Endpoint / Design', icon: 'action.target_endpoint', scope: 'Schema Comparison'},
  {id: 'schema-compare.run', label: 'Run Schema Comparison', icon: 'action.compare_run', scope: 'Schema Comparison'},
  {id: 'schema-compare.review_plan', label: 'Send Plan to Native Operation Review', icon: 'action.send_review', scope: 'Schema Comparison'},
  {id: 'project.new_asset', label: 'New Project Design / Notebook', icon: 'action.add', scope: 'Project Explorer'},
  {id: 'project.import_ddn', label: 'Import DDN File', icon: 'action.import', scope: 'Project Explorer'},
  {id: 'project.export_ddn', label: 'Export DDN Snapshot', icon: 'action.export', scope: 'Project Explorer'},
]);

export const EXTENDED_ACTION_CATALOG = Object.freeze([
  ...CANONICAL_ACTION_CATALOG,
  ...STANDARD_TIB_ACTIONS.map((act) => ({
    id: act.id,
    label: act.label,
    hint: act.hint,
    icon: act.icon,
    scope: act.scope,
    sectionId: act.sectionId,
    slotKind: act.slotKind,
    handlerId: act.handlerId,
  })),
]);

export function readLocalPlacements() {
  if (typeof window === 'undefined') return {};
  try {
    return JSON.parse(window.localStorage?.getItem(LOCAL_PLACEMENTS_STORAGE_KEY) || '{}') || {};
  } catch {
    return {};
  }
}

export function writeLocalPlacements(patch = {}) {
  if (typeof window === 'undefined') return patch;
  const merged = {...readLocalPlacements(), ...patch};
  try {
    window.localStorage?.setItem(LOCAL_PLACEMENTS_STORAGE_KEY, JSON.stringify(merged));
  } catch {
    // Ignore quota errors.
  }
  window.dispatchEvent(new CustomEvent(ACTION_PLACEMENTS_CHANGED_EVENT, {detail: merged}));
  return merged;
}

/**
 * Resolves live global Area 1 menus by applying `global.menu_placements`
 * (visibility, index ordering, custom labels, custom icons, and extra placed action items).
 */
export function applyGlobalMenuPlacements(
  menus = [],
  globalSettings = {},
  actionsRegistry = null,
  focusedAppSettings = null
) {
  const local = readLocalPlacements();
  const globalPlacements = globalSettings?.menu_placements || local.menu_placements || {};
  const appPlacements = focusedAppSettings?.menu_placements || {};
  const placements = {...globalPlacements, ...appPlacements};
  const iconAssignments = globalSettings?.icon_assignments || local.icon_assignments || {};
  if (!placements || typeof placements !== 'object') return menus;

  const result = [];
  for (const menu of menus) {
    if (menu.isSystemIcon) {
      result.push(menu);
      continue;
    }
    const cfg = placements[menu.name];
    if (cfg && cfg.visible === false) {
      continue;
    }
    const extraActions = Array.isArray(cfg?.added_actions) ? cfg.added_actions : [];
    const hiddenItems = new Set(Array.isArray(cfg?.hidden_items) ? cfg.hidden_items : []);
    const itemOrder = Array.isArray(cfg?.item_order) ? cfg.item_order : null;

    let items = (menu.items || [])
      .filter((it) => !hiddenItems.has(it.actionId || it.id))
      .map((it) => {
        const aid = it.actionId || it.id;
        const assignedIcon = iconAssignments[aid] || iconAssignments[it.iconKey];
        return assignedIcon ? {...it, iconKey: assignedIcon} : it;
      });

    for (const actionId of extraActions) {
      if (items.some((it) => (it.actionId || it.id) === actionId)) continue;
      const catEntry = EXTENDED_ACTION_CATALOG.find((c) => c.id === actionId);
      const regAction = actionsRegistry?.has?.(actionId) ? actionsRegistry.resolve(actionId) : null;
      items.push({
        id: `placed_${actionId}`,
        owner: 'user_placement',
        actionId,
        label: regAction?.text || catEntry?.label || actionId,
        iconKey: iconAssignments[actionId] || regAction?.icon || catEntry?.icon || 'command.default',
        index: 900 + items.length,
      });
    }

    if (itemOrder && itemOrder.length > 0) {
      const rank = new Map(itemOrder.map((id, idx) => [id, idx]));
      items = [...items].sort((a, b) => {
        const ra = rank.has(a.actionId || a.id) ? rank.get(a.actionId || a.id) : 999;
        const rb = rank.has(b.actionId || b.id) ? rank.get(b.actionId || b.id) : 999;
        return ra - rb;
      });
    }

    result.push({
      ...menu,
      label: cfg?.label?.trim() || menu.label,
      index: Number.isFinite(Number(cfg?.index)) ? Number(cfg.index) : menu.index,
      iconKey: cfg?.iconKey !== undefined && cfg.iconKey !== '' ? cfg.iconKey : menu.iconKey,
      items,
    });
  }

  // Append any custom top-level menus defined in `placements.__custom_menus`
  const customMenus = Array.isArray(placements.__custom_menus) ? placements.__custom_menus : [];
  for (const cm of customMenus) {
    if (!cm?.name || cm.visible === false) continue;
    if (result.some((m) => m.name === cm.name)) continue;
    const items = (cm.actions || []).map((actionId, idx) => {
      const catEntry = EXTENDED_ACTION_CATALOG.find((c) => c.id === actionId);
      const regAction = actionsRegistry?.has?.(actionId) ? actionsRegistry.resolve(actionId) : null;
      return {
        id: `custom_${cm.name}_${actionId}`,
        owner: cm.name,
        actionId,
        label: regAction?.text || catEntry?.label || actionId,
        iconKey: iconAssignments[actionId] || regAction?.icon || catEntry?.icon || 'command.default',
        index: (idx + 1) * 10,
      };
    });
    result.push({
      name: cm.name,
      label: cm.label || cm.name,
      index: Number.isFinite(Number(cm.index)) ? Number(cm.index) : 65,
      iconKey: cm.iconKey || '',
      items,
    });
  }

  return result.sort((a, b) => (a.index ?? 50) - (b.index ?? 50));
}

/**
 * Resolves live `3b1` Quick-Access action IDs and `3b` `ribbonTabs` for the focused
 * application instance, merging instance defaults with persisted user placements.
 */
export function resolveGlobalTiBState(settings = {}) {
  const local = readLocalPlacements();
  const globalCfg = settings?.global || {};
  const tibConfig = normalizeTiBConfig({
    ...(globalCfg.tib_config || {}),
    ...(local.tib_config || {}),
  });
  const tibSections = {
    ...(globalCfg.tib_sections || {}),
    ...(local.tib_sections || {}),
  };
  const actionDefinitions = {
    ...(globalCfg.action_definitions || {}),
    ...(local.action_definitions || {}),
  };
  const iconAssignments = {
    ...(globalCfg.icon_assignments || {}),
    ...(local.icon_assignments || {}),
  };
  return {tibConfig, tibSections, actionDefinitions, iconAssignments};
}

/**
 * Resolves live `3b1` Quick-Access action IDs and `3b` `ribbonTabs` for the focused
 * application instance, merging instance defaults with persisted user placements
 * and global TiB settings.
 */
export function resolveInstanceNotebookBarSpec(instance, settings = {}) {
  const {tibConfig, tibSections, actionDefinitions, iconAssignments} =
    resolveGlobalTiBState(settings);
  if (!instance) {
    return {
      ribbonTabs: [],
      quickAccess: tibConfig.show_quick_access ? [...FALLBACK_QUICK_ACCESS_IDS] : [],
      iconAssignments,
      tibConfig,
      tibSections,
      actionDefinitions,
    };
  }
  const local = readLocalPlacements();
  const globalCfg = settings?.global || {};
  const appCfg = settings?.applications?.[instance.appId] || local.applications?.[instance.appId] || {};

  const rawQuickAccess =
    Array.isArray(appCfg.quick_access) && appCfg.quick_access.length > 0
      ? appCfg.quick_access
      : Array.isArray(globalCfg.quick_access) && globalCfg.quick_access.length > 0
        ? globalCfg.quick_access
        : Array.isArray(local.quick_access) && local.quick_access.length > 0
          ? local.quick_access
          : instance.quickAccess || FALLBACK_QUICK_ACCESS_IDS;
  const quickAccess = tibConfig.show_quick_access ? rawQuickAccess : [];

  const baseTabs = Array.isArray(instance.ribbonTabs) ? instance.ribbonTabs : [];
  const nbPlacements = appCfg.notebookbar_placements;
  if (!nbPlacements || !Array.isArray(nbPlacements.tabs) || nbPlacements.tabs.length === 0) {
    return {
      ribbonTabs: baseTabs,
      quickAccess,
      iconAssignments,
      tibConfig,
      tibSections,
      actionDefinitions,
    };
  }

  // Map canonical base action IDs to instance-scoped dynamic action IDs when applicable
  const instanceActionIds = [];
  const collectIds = (items = []) => {
    items.forEach((a) => {
      if (!a) return;
      if (a.type === 'stack' && Array.isArray(a.controls)) {
        collectIds(a.controls);
        return;
      }
      const id = typeof a === 'string' ? a : a?.actionId || a?.command || a?.id;
      if (id) instanceActionIds.push(id);
    });
  };
  baseTabs.forEach((t) =>
    (t.groups || []).forEach((g) => collectIds(g.actions || g.controls || []))
  );

  const mapToLiveControl = (item) => {
    if (typeof item !== 'string') return item;
    if (instanceActionIds.includes(item)) return item;
    const prefixed = instanceActionIds.find((liveId) => liveId.startsWith(`${item}.`));
    return prefixed || item;
  };

  const mergedTabs = nbPlacements.tabs
    .filter((t) => t && t.hidden !== true)
    .map((tab, tIdx) => {
      const baseMatch = baseTabs.find((bt) => bt.id === tab.id) || baseTabs[tIdx] || null;
      return {
        ...(baseMatch || {}),
        id: tab.id || baseMatch?.id || `custom-tab-${tIdx}`,
        label: tab.label || baseMatch?.label || 'Commands',
        isUnderTab: nbPlacements.tabs.length > 1 || Boolean(baseMatch?.isUnderTab),
        groups: (tab.groups || [])
          .filter((g) => g && g.hidden !== true)
          .map((grp, gIdx) => {
            const stdSec = grp.sectionId ? STANDARD_TIB_SECTIONS_BY_ID[grp.sectionId] : null;
            const baseGrp =
              baseMatch?.groups?.find(
                (bg) => bg.id === grp.id || (grp.sectionId && bg.sectionId === grp.sectionId)
              ) || null;
            const rawList = grp.actions || grp.controls || baseGrp?.controls || [];
            const mapped = rawList.map(mapToLiveControl);
            return {
              ...(baseGrp || {}),
              id: grp.id || stdSec?.id || `group-${gIdx}`,
              sectionId: grp.sectionId || baseGrp?.sectionId || stdSec?.id || '',
              sectionIcon: grp.sectionIcon || baseGrp?.sectionIcon || stdSec?.sectionIcon || '',
              label: grp.label || stdSec?.title || baseGrp?.label || 'Actions',
              actions: mapped,
              controls: mapped,
            };
          }),
      };
    });

  return {
    ribbonTabs: mergedTabs.length > 0 ? mergedTabs : baseTabs,
    quickAccess: quickAccess.map((id) =>
      typeof id === 'string' ? mapToLiveControl(id) : id
    ),
    iconAssignments,
    tibConfig,
    tibSections,
    actionDefinitions,
  };
}
