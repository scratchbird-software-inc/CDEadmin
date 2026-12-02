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
  hasDatasourceAny: true, hasDisplay: true, hasDisplayAny: true, hasDashboard: true};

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
    expect(DEFAULT_PROJECT_APPLICATIONS.filter((a) => a.iconKey === 'tool.bi' && a.launcher !== false)).toHaveLength(1);
  });

  it('has the tabs Library, Job, Data and Display (3 to 4 per surface)', () => {
    const {handlers} = handlerSet();
    const {ribbonTabs} = buildJobsTiB({pfx: 'analytics.i1', state: ALL_ON, handlers});
    expect(ribbonTabs.map((t) => t.label)).toEqual(['Library', 'Job', 'Data', 'Display']);
  });

  it('gives every control a registered action with a handler that exists, and uses only analytics ids', () => {
    const {handlers, calls} = handlerSet();
    const {actions, ribbonTabs} = buildJobsTiB({pfx: 'analytics.i1', state: ALL_ON, handlers});
    const byId = new Map(actions.map((a) => [a.id, a]));
    const controls = ribbonTabs.flatMap((t) => t.groups.flatMap((g) => g.controls.map((c) => (typeof c === 'string' ? c : c.actionId))));
    expect(controls.length).toBeGreaterThan(20);
    controls.forEach((id) => {
      expect(byId.has(id)).toBe(true);
      expect(id).toMatch(/^analytics\.i1\.(library|job|data|display|dashboard)\./);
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
