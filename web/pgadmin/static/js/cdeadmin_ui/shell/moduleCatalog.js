/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Which module each application and platform module belongs to (docs/MODULE_MAP.md; the placement table is in
// docs/MODULE_INTEGRATION_NOTES.md, where the choices the specifications do not make are marked as assumptions). The launcher
// shows the seven modules; everything else is reached from its module: the Applications menu lists each module's members, and a
// module without surfaces of its own opens a Home page that lists them.

const app = (id) => Object.freeze({kind: 'app', id});
// A platform module (BrowserComponent's PLATFORM_MODULE_DEFINITIONS) is opened by its action `module.open.<slug>`.
const mod = (slug) => Object.freeze({kind: 'module', id: slug, actionId: `module.open.${slug}`});

export const MODULE_IDS = Object.freeze([
  'data-navigator', 'analytics', 'project-manager', 'health-reporter', 'reporting', 'data-developer', 'design-planning',
]);

export const MODULE_MEMBERS = Object.freeze({
  'data-navigator': Object.freeze([
    app('sql-editor'), app('command-line'), app('estate'), app('environments'), mod('discovery_intelligence'), mod('quality'), mod('ml_vector'), mod('ai'),
    mod('ai_interface'),
  ]),
  analytics: Object.freeze([app('bi-designer'), app('bi-library'), app('bi-jobs')]),
  'project-manager': Object.freeze([app('project-explorer')]),
  'health-reporter': Object.freeze([mod('tracing')]),
  reporting: Object.freeze([]),
  'data-developer': Object.freeze([
    app('schema-compare'), mod('etl'), mod('cdc'), mod('replication'), mod('migration'), mod('data_contract'), mod('lineage'),
    mod('api'),
  ]),
  // The screen mesh designer is a Design & Planning surface (docs/DESIGN_PLANNING.md); it moved here from Data Developer.
  'design-planning': Object.freeze([app('erd-designer'), app('cube-designer'), app('screen-mesh-designer')]),
});

// The modules that open their own surface from a Home page (ModuleHome) rather than from a member application.
export const MODULES_WITH_HOME = Object.freeze(['project-manager', 'health-reporter', 'reporting', 'data-developer', 'design-planning']);

/**
 * The members of a module that this person can open now, as {id, kind, label, hint, iconKey, open()}. An application is listed if
 * it is authorized; a platform module if its action is registered and visible (permission and AI gating are the action's).
 */
export function resolveModuleMembers(moduleId, {authorizedApps = [], actionsRegistry = null, openApplication = () => undefined, translate = (_k, t) => t}) {
  const actions = actionsRegistry?.list?.() || [];
  return (MODULE_MEMBERS[moduleId] || []).map((member) => {
    if (member.kind === 'app') {
      const found = authorizedApps.find((a) => a.id === member.id);
      if (!found) return null;
      return {id: member.id, kind: 'app', iconKey: found.iconKey, label: translate(`app.${found.id}.label`, found.label),
        hint: translate(`app.${found.id}.hint`, ''), open: () => openApplication(found.id)};
    }
    const action = actions.find((a) => a.id === member.actionId);
    const visible = action && (typeof actionsRegistry?.isVisibleForContext !== 'function' || actionsRegistry.isVisibleForContext(action.id));
    if (!visible) return null;
    return {id: member.id, kind: 'module', iconKey: action.icon || 'command.default', label: action.text || action.defaultText || member.id,
      hint: action.hint || action.defaultHint || '', open: () => actionsRegistry.execute(action.id)};
  }).filter(Boolean);
}
