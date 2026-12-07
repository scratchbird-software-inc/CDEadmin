/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// Analytics phase 1 (docs/ANALYTICS_MODULE.md section 9 and 15): one application, one set of controls, and no control without a handler.

import fs from 'fs';
import path from 'path';
import {buildJobsTiB, buildAnalyticsMenus, TIB_HANDLERS, JOBS_APPLICATION} from 'sources/cdeadmin_ui/modules/bi_jobs/jobsTib';
import {DEFAULT_PROJECT_APPLICATIONS} from 'sources/cdeadmin_ui/shell/ProjectShell';

const ALL_ON = {hasJob: true, hasProject: true, frozen: false, hasConnection: true, hasDatasource: true, joinable: true, cached: true,
  hasDatasourceAny: true, hasDisplay: true, hasDisplayAny: true, hasDashboard: true, aiAvailable: true};      // with AI available every action is a ribbon control; without it the AI action is registered for its menu item only

function handlerSet() {
  const calls = [];
  const handlers = Object.fromEntries(TIB_HANDLERS.map((n) => [n, () => calls.push(n)]));
  return {handlers, calls};
}

describe('Analytics application', () => {
  it('is one application with one launcher; the three earlier ones are hidden launchers', () => {
    const byId = Object.fromEntries(DEFAULT_PROJECT_APPLICATIONS.map((a) => [a.id, a]));
    expect(byId.analytics.label).toBe('Analytics');
    expect(byId.analytics.launcher).not.toBe(false);
    ['bi-designer', 'bi-library', 'bi-jobs'].forEach((id) => expect(byId[id].launcher).toBe(false));
    // the launcher icon is the module's own (the earlier BI entries keep the tool.bi glyph, hidden)
    expect(byId.analytics.iconKey).toBe('tool.module-analytics');
    expect(DEFAULT_PROJECT_APPLICATIONS.filter((a) => a.iconKey === 'tool.bi' && a.launcher !== false)).toHaveLength(0);
  });

  it('has the tabs Library, Job, Data, Display and Monitor', () => {
    const {handlers} = handlerSet();
    const {ribbonTabs} = buildJobsTiB({pfx: 'analytics.i1', state: ALL_ON, handlers});
    expect(ribbonTabs.map((t) => t.label)).toEqual(['Library', 'Job', 'Data', 'Display', 'Monitor']);
  });

  it('gives every control a registered action with a handler that exists, and uses only analytics ids', () => {
    const {handlers, calls} = handlerSet();
    const {actions, ribbonTabs} = buildJobsTiB({pfx: 'analytics.i1', state: ALL_ON, handlers});
    const byId = new Map(actions.map((a) => [a.id, a]));
    const controls = ribbonTabs.flatMap((t) => t.groups.flatMap((g) => g.controls.map((c) => (typeof c === 'string' ? c : c.actionId))));
    expect(controls.length).toBeGreaterThan(20);
    controls.forEach((id) => {
      expect(byId.has(id)).toBe(true);
      expect(id).toMatch(/^analytics\.i1\.(library|job|data|display|dashboard|monitor|admin)\./);
      expect(byId.get(id).application).toBe(JOBS_APPLICATION);
    });
    actions.forEach((a) => a.target.invoke());
    expect(new Set(calls).size).toBeGreaterThan(20);
    expect(actions.length).toBe(controls.length);
  });

  it('the surface defines every handler the bar uses', () => {
    const src = fs.readFileSync(path.resolve(__dirname, '../../../pgadmin/static/js/cdeadmin_ui/modules/bi_jobs/BIJobsSurface.jsx'), 'utf8');
    const block = src.slice(src.indexOf('const handlers = {'), src.indexOf('const handlersRef'));
    TIB_HANDLERS.forEach((name) => expect(block).toMatch(new RegExp(`\\b${name}\\b`)));
  });

  it('no earlier BI launcher id remains in the server catalogue as a visible launcher', () => {
    const src = fs.readFileSync(path.resolve(__dirname, '../../../pgadmin/cdeadmin/workspace/shell_authority.py'), 'utf8');
    ['bi-designer', 'bi-library', 'bi-jobs'].forEach((id) => {
      expect(src).toMatch(new RegExp(`'id': '${id}',\\s*'launcher': False`));
    });
    expect(src).toMatch(/'id': 'analytics',/);
  });

  it('has the menu set of the specification, and every menu item names a registered action', () => {
    const {handlers} = handlerSet();
    const {actions} = buildJobsTiB({pfx: 'analytics.i1', state: ALL_ON, handlers});
    const ids = new Set(actions.map((a) => a.id));
    const menus = buildAnalyticsMenus('analytics.i1');
    expect(menus.map((m) => [m.index, m.label])).toEqual([[10, 'Library'], [20, 'Edit'], [30, 'View'], [45, 'Dashboard'], [50, 'Share & Deliver']]);
    menus.flatMap((m) => m.items).forEach((it) => expect(ids.has(it.actionId)).toBe(true));
  });

  it('every engine offers one Analytics context menu entry on its connection', () => {
    const dir = path.resolve(__dirname, '../../../pgadmin/cdeadmin/ui_descriptors');
    const engines = fs.readdirSync(dir).filter((d) => fs.existsSync(path.join(dir, d, 'tools.json')));
    expect(engines.length).toBe(13);
    engines.forEach((engine) => {
      const tools = JSON.parse(fs.readFileSync(path.join(dir, engine, 'tools.json'), 'utf8')).tools;
      const entry = tools.filter((t) => t.command_id === 'endpoint.{engine_id}.analytics');
      expect(entry).toHaveLength(1);
      expect(entry[0].label).toBe('Analytics...');
      expect(entry[0].arguments.surface).toBe('analytics');
      expect(tools.filter((t) => t.label === 'BI questions...')).toHaveLength(0);
    });
  });
});

describe('Analytics ribbon icons (QA defect U4)', () => {
  it('gives the organise, trash, share and inspect commands a glyph each, not one shared glyph', () => {
    const {buildJobsTiB, TIB_HANDLERS} = require('sources/cdeadmin_ui/modules/bi_jobs/jobsTib');
    const handlers = Object.fromEntries(TIB_HANDLERS.map((n) => [n, () => {}]));
    const {actions} = buildJobsTiB({pfx: 'a', state: {hasJob: true, level: 'manage', hasConnection: true}, handlers});
    const own = actions.filter((a) => /^a\.(library\.(move|rename|edit_collection|tags|pin|bookmark|duplicate|restore|delete_permanently|empty_trash|new_collection)|job\.(usage|compare|share|git_history))$/.test(a.id));
    expect(own.length).toBe(15);
    const byIcon = {};
    own.forEach((a) => { (byIcon[a.icon] = byIcon[a.icon] || []).push(a.id); });
    // rename and collection rename are the same verb on different things, and the two trash deletions share the delete glyph
    const shared = Object.values(byIcon).filter((ids) => ids.length > 1).map((ids) => ids.sort()).sort();
    expect(shared).toEqual([['a.library.delete_permanently', 'a.library.empty_trash'], ['a.library.edit_collection', 'a.library.rename']].sort());
  });
});
