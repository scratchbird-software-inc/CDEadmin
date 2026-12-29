/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Reporting icon bar and menus (docs/UI_REPORTING_SCREENS.md): the tabs and groups the specification names, a control enabled only while its command is registered,
// planned controls disabled with a reason, every control a registered action, and the icons all exist in the three-tone catalog.

import {buildReportingMenus, buildReportingTiB} from 'sources/cdeadmin_ui/modules/reporting/reportingTib';
import {reportCommands} from 'sources/cdeadmin_ui/modules/reporting/reportCommands';
import {TIB_THREE_TONE_COMPONENTS} from 'sources/cdeadmin_ui/icons/tibThreeToneCatalog';

const handlers = {home() {}, templates() {}, reports() {}, schedules() {}, customise() {}, refresh() {}, toggleLeftDrawer() {}, toggleRightDrawer() {}, run: jest.fn()};
const build = (state, names = []) => buildReportingTiB({pfx: 'r.1', state: {tab: 'home', templateId: null, reportId: null, ...state}, available: new Set(names), handlers});
const tabs = (b) => Object.fromEntries(b.ribbonTabs.map((t) => [t.label, t.groups.map((g) => `${g.label} (${g.controls.map((c) => b.actions.find((a) => a.id === (c.actionId || c)).defaultText).join(', ')})`)]));

describe('Reporting icon bar', () => {
  it('has Home and View on the Home, with Start and Customise', () => {
    expect(tabs(build({}))).toEqual({Home: ['Start (Reports, Templates, Schedules)', 'Create (Incident report, Access review, Asset register, Estate summary, Availability and health, Make a report)', 'Customise (Customise this Home, Refresh)'], View: ['Go to (Home, Templates, Reports)', 'Drawers (Library, Properties)']});
  });
  it('adds the Template tab with the specified groups when a template is open', () => {
    expect(tabs(build({tab: 'templates', templateId: 't1'})).Template).toEqual(['Blocks (Add block, Move up, Move down, Remove)', 'Template (Save, Versions, Copy, Export)', 'Check (Preview, Check, Status)']);
  });
  it('adds the Report and Send tabs when a report is open', () => {
    const t = tabs(build({tab: 'reports', reportId: 'r1'}));
    expect(t.Report).toEqual(['Report (Generate, Regenerate, Save, Versions)', 'Edit (Prompted field, Reset part, Add text, Move block)', 'Review (Review, Sign-off, Send preview)', 'Export (PDF, Word, ODT, Markdown, HTML)']);
    expect(t.Send).toEqual(['Send (Send, Send preview, Save to folder)', 'Check (Recipients, Sensitive, Formats)']);
  });
  it('adds the Schedule tab on the schedules screen', () => {
    expect(tabs(build({tab: 'schedules'})).Schedule).toEqual(['Schedule (New schedule, Run now, Pause, Delete)', 'Check (Test run, Next runs, History)']);
  });
  it('enables a control only while its command is registered, and gives a reason when it is not', () => {
    const state = {tab: 'templates', templateId: 't1'};
    const off = build(state).actions.find((a) => a.id === 'r.1.tpl.save');
    expect(off.status).toBe('disabled');
    expect(off.defaultHint).toMatch(/Nothing to save/);
    expect(build(state, ['template.save']).actions.find((a) => a.id === 'r.1.tpl.save').status).toBe('enabled');
    const planned = build(state).actions.find((a) => a.id === 'r.1.tpl.versions');
    expect(planned.status).toBe('disabled');
    expect(planned.defaultHint.length).toBeGreaterThan(20);
    const up = build(state).actions.find((a) => a.id === 'r.1.tpl.up');
    expect(up.status).toBe('disabled');
    expect(up.defaultHint).toMatch(/Select a block/);
    expect(build(state, ['template.block.up']).actions.find((a) => a.id === 'r.1.tpl.up').status).toBe('enabled');
  });
  it('runs the command named by an enabled control', () => {
    const ran = jest.fn();
    const off = reportCommands.register('template.export', ran);
    build({tab: 'templates', templateId: 't1'}, ['template.export']).actions.find((a) => a.id === 'r.1.tpl.export').target.invoke();
    expect(handlers.run).toHaveBeenCalledWith('template.export');
    expect(reportCommands.run('template.export')).toBe(true);
    expect(ran).toHaveBeenCalled();
    off();
    expect(reportCommands.has('template.export')).toBe(false);
  });
  it('uses only icons that exist, and every control id is unique within its tab', () => {
    const b = build({tab: 'reports', reportId: 'r1'});
    b.actions.forEach((a) => expect(TIB_THREE_TONE_COMPONENTS[a.icon.replace(/^tib\./, '')]).toBeTruthy());
    b.ribbonTabs.forEach((tab) => {
      const ids = tab.groups.flatMap((g) => g.controls.map((c) => c.actionId || c));
      expect(new Set(ids).size).toBe(ids.length);
    });
  });
  it('lists a menu only with items that work on the screen open', () => {
    const state = {tab: 'reports', templateId: null, reportId: 'r1'};
    const b = build(state, ['report.regenerate', 'report.export.pdf']);
    const menus = buildReportingMenus('r.1', b.ids, new Set(['report.regenerate', 'report.export.pdf']), state);
    expect(menus.map((m) => m.label)).toEqual(['Report', 'Send', 'View'].filter((l) => l !== 'Send'));
    expect(menus[0].items.map((i) => i.label)).toEqual(['Generate', 'Regenerate', 'Export as PDF']);
  });
});
