/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The launcher shows the seven modules (docs/MODULE_MAP.md) and a module with no surfaces opens its Home page.

import fs from 'fs';
import path from 'path';
import {render, screen, fireEvent} from '@testing-library/react';
import {DEFAULT_PROJECT_APPLICATIONS} from 'sources/cdeadmin_ui/shell/ProjectShell';
import ModuleHome from 'sources/cdeadmin_ui/shell/ModuleHome';
import {MODULE_IDS, MODULE_MEMBERS, MODULES_WITH_HOME, resolveModuleMembers} from 'sources/cdeadmin_ui/shell/moduleCatalog';
import {listIconDefinitions} from 'sources/cdeadmin_ui/icons/registry';
import uiCatalogs from '../../../pgadmin/static/js/cdeadmin_ui/i18n/ui_catalogs.json';

const MODULES = ['data-navigator', 'analytics', 'project-manager', 'health-reporter', 'reporting', 'data-developer', 'design-planning'];
const NEW_MODULES = ['project-manager', 'health-reporter', 'reporting', 'data-developer', 'design-planning'];
const ROOT = path.resolve(__dirname, '../../../pgadmin');

const mockShell = {locale: 'en', authorizedApps: [], openApplication: jest.fn()};
jest.mock('sources/cdeadmin_ui/shell/ProjectShell', () => ({
  ...jest.requireActual('sources/cdeadmin_ui/shell/ProjectShell'),
  useProjectShell: () => mockShell,
}));

describe('the module launcher', () => {
  const launcher = DEFAULT_PROJECT_APPLICATIONS.filter((a) => a.launcher !== false && a.showInSideMenu !== false);

  it('shows the seven modules in the order of the approved mock-ups, and nothing else', () => {
    expect(launcher.map((a) => a.id)).toEqual(MODULES);
  });

  it('gives each module its own icon, and the icon is registered', () => {
    const keys = launcher.map((a) => a.iconKey);
    expect(new Set(keys).size).toBe(MODULES.length);
    const registered = new Set(listIconDefinitions().map((item) => item.key));
    keys.forEach((key) => {
      expect(key).toMatch(/^tool\.module-/);
      expect(registered.has(key)).toBe(true);
    });
  });

  it('hides the tools the modules absorb, and they stay applications', () => {
    const byId = Object.fromEntries(DEFAULT_PROJECT_APPLICATIONS.map((a) => [a.id, a]));
    ['erd-designer', 'cube-designer', 'screen-mesh-designer', 'schema-compare', 'project-explorer', 'command-line'].forEach((id) => {
      expect(byId[id]).toBeDefined();
      expect(byId[id].launcher).toBe(false);
    });
  });

  it('is the same set and order as the server catalogue, which is what authorizes an application', () => {
    const src = fs.readFileSync(path.join(ROOT, 'cdeadmin/workspace/shell_authority.py'), 'utf8');
    const entries = [...src.matchAll(/\{\n {8}'id': '([^']+)',\n( {8}'launcher': False,\n)? {8}'label': '[^']*',\n {8}'icon': '([^']*)',\n {8}'order': (\d+),/g)]
      .map((m) => ({id: m[1], launcher: !m[2], icon: m[3], order: Number(m[4])}));
    const server = entries.filter((e) => e.launcher && e.id !== 'sql-editor').sort((a, b) => a.order - b.order);
    expect(server.map((e) => e.id)).toEqual(MODULES);
    expect(server.map((e) => e.icon)).toEqual(launcher.map((a) => a.iconKey));
    DEFAULT_PROJECT_APPLICATIONS.forEach((a) => expect(entries.some((e) => e.id === a.id)).toBe(true));
  });

  it('has artwork for every module icon', () => {
    MODULES.forEach((id) => expect(fs.existsSync(path.join(ROOT, 'static/assets/cdeadmin/tools', `module-${id === 'data-navigator' ? 'data-engine-manager' : id}.svg`))).toBe(true));
  });

  it('has a label, a hint and the Home strings in all fifteen locales', () => {
    const keys = [...NEW_MODULES.flatMap((id) => [`app.${id}.label`, `app.${id}.hint`]), 'module.home.planned', 'module.home.nothing', 'module.home.open'];
    expect(Object.keys(uiCatalogs.shell)).toHaveLength(15);
    Object.entries(uiCatalogs.shell).forEach(([locale, table]) => {
      keys.forEach((key) => expect([locale, key, typeof table[key], (table[key] || '').length > 0]).toEqual([locale, key, 'string', true]));
    });
  });
});

describe('a module Home page', () => {
  beforeEach(() => { mockShell.openApplication.mockClear(); });
  const apps = DEFAULT_PROJECT_APPLICATIONS.map((a) => ({...a, authorized: true}));

  it('says the module has no screens of its own and offers the tools that exist for its work', () => {
    mockShell.authorizedApps = apps;
    render(<ModuleHome appId="design-planning" />);
    expect(screen.getByText('Design & Planning')).toBeTruthy();
    expect(screen.getByText(/no screens of its own yet/)).toBeTruthy();
    fireEvent.click(screen.getByLabelText('Open ERD & Data Modelling'));
    expect(mockShell.openApplication).toHaveBeenCalledWith('erd-designer');
    fireEvent.click(screen.getByLabelText('Open Cube Designer'));
    expect(mockShell.openApplication).toHaveBeenCalledWith('cube-designer');
  });

  it('says plainly when nothing in the module is available, and offers only tools the person may use', () => {
    mockShell.authorizedApps = apps;
    render(<ModuleHome appId="health-reporter" />);
    expect(screen.getByText('Nothing in this module is available yet.')).toBeTruthy();
    mockShell.authorizedApps = apps.filter((a) => a.id !== 'schema-compare');
    render(<ModuleHome appId="data-developer" />);
    expect(screen.queryByLabelText('Open Schema Comparison')).toBeNull();
    expect(screen.getByLabelText('Open Screen Mesh Designer')).toBeTruthy();
  });

  it('is defined for exactly the five modules without surfaces', () => {
    expect([...MODULES_WITH_HOME].sort()).toEqual([...NEW_MODULES].sort());
  });

  it('opens a platform module through its action, when the action is registered and visible', () => {
    mockShell.authorizedApps = apps;
    const execute = jest.fn();
    mockShell.actionsRegistry = {list: () => [{id: 'module.open.etl', text: 'ETL Designer', icon: 'tool.etl'}], execute,
      isVisibleForContext: (id) => id === 'module.open.etl'};
    render(<ModuleHome appId="data-developer" />);
    fireEvent.click(screen.getByLabelText('Open ETL Designer'));
    expect(execute).toHaveBeenCalledWith('module.open.etl');
    mockShell.actionsRegistry = undefined;
  });
});

describe('where everything belongs', () => {
  const browser = fs.readFileSync(path.join(ROOT, 'static/js/BrowserComponent.jsx'), 'utf8');
  const slugs = [...browser.matchAll(/\{slug: '([a-z_]+)', moduleId:/g)].map((m) => m[1]);
  const claimed = new Set(MODULE_IDS.flatMap((id) => MODULE_MEMBERS[id].map((m) => m.id)));

  it('claims every platform module, so none is reachable only from a menu that no longer lists it', () => {
    expect(slugs.length).toBeGreaterThan(10);
    slugs.forEach((slug) => expect([slug, claimed.has(slug) || slug === 'schema_compare']).toEqual([slug, true]));
  });

  it('claims every application that is not a launcher entry, and every claimed application exists', () => {
    const ids = new Set(DEFAULT_PROJECT_APPLICATIONS.map((a) => a.id));
    DEFAULT_PROJECT_APPLICATIONS.filter((a) => a.launcher === false)
      .forEach((a) => expect([a.id, claimed.has(a.id)]).toEqual([a.id, true]));
    MODULE_IDS.flatMap((id) => MODULE_MEMBERS[id]).filter((m) => m.kind === 'app').forEach((m) => expect(ids.has(m.id)).toBe(true));
  });

  it('puts each member in one module only', () => {
    const all = MODULE_IDS.flatMap((id) => MODULE_MEMBERS[id].map((m) => m.id));
    expect(new Set(all).size).toBe(all.length);
  });

  it('lists only what the person is authorized to open', () => {
    const apps = DEFAULT_PROJECT_APPLICATIONS.map((a) => ({...a, authorized: true})).filter((a) => a.id !== 'cube-designer');
    const members = resolveModuleMembers('design-planning', {authorizedApps: apps});
    expect(members.map((m) => m.id)).toEqual(['erd-designer']);
  });
});
