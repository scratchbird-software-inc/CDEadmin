/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The Project Manager icon bar and menus (docs/UI_PROJECT_MANAGER_SCREENS.md): the tabs and groups the specification names for the screens that are built, a control
// enabled only while its command is registered, planned controls disabled with a reason, and every icon in the three-tone catalog.

jest.mock('sources/cdeadmin_ui/attachments/AttachmentsPanel', () => ({__esModule: true, default: ({ownerKind, ownerId}) => <div data-testid="attachments">{ownerKind}:{ownerId}</div>}));
import {buildPmMenus, buildPmTiB} from 'sources/cdeadmin_ui/modules/project_manager/projectManagerTib';
import {pmCommands} from 'sources/cdeadmin_ui/modules/project_manager/pmCommands';
import {TIB_THREE_TONE_COMPONENTS} from 'sources/cdeadmin_ui/icons/tibThreeToneCatalog';

const handlers = {home() {}, assets() {}, importAssets() {}, incidents() {}, support() {}, people() {}, plan() {}, systems() {}, schedule() {}, customise() {}, refresh() {}, toggleLeftDrawer() {}, toggleRightDrawer() {}, run: jest.fn()};
const build = (tab, names = []) => buildPmTiB({pfx: 'p.1', state: {tab}, available: new Set(names), handlers});
const label = (b, c) => b.actions.find((a) => a.id === (typeof c === 'string' ? c : c.actionId || c.id)).defaultText;
const tabs = (b) => Object.fromEntries(b.ribbonTabs.map((t) => [t.label, t.groups.map((g) => `${g.label} (${g.controls.map((c) => label(b, c)).join(', ')})`)]));

describe('Project Manager icon bar', () => {
  it('has Home and View on the Home', () => {
    expect(tabs(build('home'))).toEqual({Home: ['Start (Assets, Import, Incidents, Support, People, Plan, Systems, Schedules)', 'Create (New asset, Import assets, Start an incident, New work item, Link a runbook, Write a handover)', 'Customise (Customise this Home, Refresh)'], View: ['Go to (Home, Assets, Import, Incidents, Support, People, Plan, Systems, Schedules)', 'Drawers (Navigator, Properties)']});
  });
  it('adds the Assets tab with the specified groups', () => {
    expect(tabs(build('assets')).Assets).toEqual(['Asset (New asset, Edit types, Delete)', 'Spreadsheet (Import, Export, Export Excel, Paste)', 'Edit (Bulk change, Fill down, History)',
      'Checks (Backup proof, Access review, Currency)']);
  });
  it('adds the Import tab with the specified groups', () => {
    expect(tabs(build('import')).Import).toEqual(['Import (Choose file, Back, Next)', 'Mapping (Auto-match, Clear, Save mapping)', 'Report (Rows not imported, Export report)']);
  });
  it('adds the Incidents and Support tabs with their groups', () => {
    expect(tabs(build('incidents')).Incidents).toEqual(['Incident (Start incident, Add note, Add earlier activity)', 'After (Add follow-up, Draft report)', 'List (Refresh)']);
    expect(tabs(build('support')).Support).toEqual(['On call (Add shift, Write handover)', 'Runbooks and work (Link runbook, Add work item)', 'List (Refresh)']);
  });
  it('adds the People tab', () => {
    expect(tabs(build('people')).People).toEqual(['People (Add person, Add team)', 'Sources (Add source)', 'List (Refresh)']);
  });
  it('adds the Plan tab', () => {
    expect(tabs(build('plan')).Plan).toEqual(['Plan (Add to plan)', 'List (Refresh)']);
  });
  it('adds the Systems tab', () => {
    expect(tabs(build('systems')).Systems).toEqual(['List (Refresh)']);
  });
  it('adds the Schedules tab', () => {
    expect(tabs(build('schedule')).Schedules).toEqual(['Schedules (Add schedule)', 'List (Refresh)']);
  });
  it('enables an incident control only while its command is registered, and says why not otherwise', () => {
    const off = build('incidents').actions.find((a) => a.id === 'p.1.incident.report');
    expect(off.status).toBe('disabled');
    expect(off.defaultHint).toMatch(/Open an incident from the list first/);
    expect(build('incidents', ['incident.report']).actions.find((a) => a.id === 'p.1.incident.report').status).not.toBe('disabled');
  });
  it('enables a command control only while its command is registered, and says why when it is not', () => {
    const off = build('assets').actions.find((a) => a.id === 'p.1.asset.delete');
    expect(off.status).toBe('disabled');
    expect(off.defaultHint).toMatch(/Tick one or more assets/);
    const on = build('assets', ['asset.delete']).actions.find((a) => a.id === 'p.1.asset.delete');
    expect(on.status).toBe('enabled');
    on.target.invoke();
    expect(handlers.run).toHaveBeenCalledWith('asset.delete');
  });
  it('keeps controls for screens not built disabled with a reason', () => {
    const b = build('assets', ['asset.delete', 'asset.add', 'asset.export']);
    ['asset.types', 'asset.paste', 'asset.fill', 'asset.history', 'check.backup', 'check.access', 'check.currency'].forEach((id) => {
      const a = b.actions.find((x) => x.id === `p.1.${id}`);
      expect(a.status).toBe('disabled');
      expect(a.defaultHint.length).toBeGreaterThan(10);
    });
  });
  it('lists in a menu only what works on the screen open', () => {
    const none = build('assets');
    const menus = buildPmMenus('p.1', none.ids, new Set());
    expect(menus.find((m) => m.name === 'pm-assets').items.map((i) => i.label)).toEqual(['Open the asset registry', 'Import from a spreadsheet']);
    expect(menus.find((m) => m.name === 'pm-import')).toBeUndefined();
    const some = buildPmMenus('p.1', none.ids, new Set(['asset.add', 'asset.export']));
    expect(some.find((m) => m.name === 'pm-assets').items.map((i) => i.label)).toEqual(['Open the asset registry', 'New asset', 'Import from a spreadsheet', 'Export']);
  });
  it('uses only icons that are drawn, and registers a handler for every action', () => {
    ['home', 'assets', 'import'].forEach((tab) => {
      build(tab).actions.forEach((a) => {
        expect(TIB_THREE_TONE_COMPONENTS[a.icon.replace('tib.', '')]).toBeDefined();
        expect(typeof a.target.invoke).toBe('function');
      });
    });
  });
  it('runs a registered command and reports a missing one', () => {
    const fn = jest.fn();
    const off = pmCommands.register('x.test', fn);
    expect(pmCommands.run('x.test', 1)).toBe(true);
    expect(fn).toHaveBeenCalledWith(1);
    off();
    expect(pmCommands.run('x.test')).toBe(false);
  });
});

describe('Project Manager right drawer', () => {
  const React = require('react');
  const {render, screen, act} = require('@testing-library/react');
  const ProjectManagerRightDrawer = require('sources/cdeadmin_ui/modules/project_manager/ProjectManagerRightDrawer').default;
  const {workSelection} = require('sources/cdeadmin_ui/modules/project_manager/workSelection');
  it('says no asset is chosen, then shows the one chosen with Details', async () => {
    workSelection.reset();
    const client = {asset: jest.fn().mockResolvedValue({id: 'a1', name: 'Web cert', version: 1, values: {}}), history: jest.fn().mockResolvedValue([]), relationships: jest.fn().mockResolvedValue({links: [], linked_from: []})};
    render(React.createElement(ProjectManagerRightDrawer, {client}));
    expect(screen.getByRole('note')).toHaveTextContent('No asset is chosen');
    await act(async () => { workSelection.set({asset: {id: 'a1', name: 'Web cert', version: 1, values: {}}}); });
    expect(await screen.findByTestId('pm-right-drawer')).toBeInTheDocument();
    expect(client.history).toHaveBeenCalledWith('a1');
    await act(async () => { workSelection.reset(); });
  });
});
