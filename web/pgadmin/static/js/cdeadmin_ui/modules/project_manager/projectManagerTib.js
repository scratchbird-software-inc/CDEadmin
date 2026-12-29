/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


// The Project Manager icon bar and menus (docs/UI_PROJECT_MANAGER_SCREENS.md, docs/UI_PATTERNS.md sections 5 and 6): Home, then the tab of the screen open (Assets or
// Import), then View. A control is enabled while the screen showing registers its command (pmCommands.jsx); a control for a screen or step not built yet is shown
// disabled with its reason (DD-D9), never hidden and never pretending. The Incidents, Support, Systems, Plan, Schedule and People screens have their own tabs. Sharing with a team waits for the master (PM-D6), so no control pretends to share.

import gettext from 'sources/gettext';
import {makeRibbonKit} from '../shared/ribbonKit';

export const PM_APPLICATION = 'project-manager';

const WAITS = {
  types: gettext('Asset types are edited in the Work Navigator; a type editor is not built yet'),
  paste: gettext('Paste values into a column of the grid with Ctrl+V on the cell; a paste control is not built yet'),
  fill: gettext('Choose two or more assets, then choose the column in Fill down above the grid'),
  history: gettext('An asset\'s history is in its details; a history list for the whole type is not built yet'),
  checks: gettext('This check has no screen yet (backup proof and access review are specified, not built; version currency is on the Systems tab)'),
  mapping: gettext('Columns are matched automatically when the file is read; editing the mapping is in the table below'),
  report: gettext('A report of the rows not imported is not built yet; the preview lists them'),
  file: gettext('Choose a spreadsheet file first'),
  type: gettext('Choose an asset type first'),
};

export function buildPmTiB({pfx, state: s, available, handlers: h}) {
  const {actions, reg, cmd, wait, group, groupLarge} = makeRibbonKit({pfx, application: PM_APPLICATION, available, run: h.run});

  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), gettext('Go to the Home of Project Manager'));
  const assets = reg('go.assets', 'tib.accessible_table', gettext('Assets'), () => h.assets(), gettext('Go to the asset registry'));
  const importTab = reg('go.import', 'tib.import_data', gettext('Import'), () => h.importAssets(), gettext('Go to the spreadsheet import'));
  const customise = reg('customise.page', 'tib.settings', gettext('Customise this Home'), () => h.customise(), gettext('Show, hide and reorder the bands of the Home; kept in this browser'));
  const refresh = reg('customise.refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), gettext('Read the lists again'));
  const left = reg('view.left', 'tib.pane_primary', gettext('Navigator'), () => h.toggleLeftDrawer(), gettext('Show or hide the Work Navigator'));

  const incidentsTab = reg('go.incidents', 'tib.problems', gettext('Incidents'), () => h.incidents(), gettext('Go to your incidents'));
  const supportTab = reg('go.support', 'tib.checklist', gettext('Support'), () => h.support(), gettext('Go to on call, handover, runbooks and work items'));
  const planTab = reg('go.plan', 'tib.checklist', gettext('Plan'), () => h.plan(), gettext('Go to the plan: tasks, milestones, releases, windows and their views'));
  const systemsTab = reg('go.systems', 'tib.checklist', gettext('Systems'), () => h.systems(), gettext('Go to the systems checks: database version currency'));
  const scheduleTab = reg('go.schedule', 'tib.history', gettext('Schedules'), () => h.schedule(), gettext('Go to the schedules of the Project Manager\'s chores'));
  const peopleTab = reg('go.people', 'tib.user_new', gettext('People'), () => h.people(), gettext('Go to the people, teams and management tree'));
  // Home: the shortcuts the Home page used to show as cards in the work area
  const mkAsset = reg('create.asset', 'tib.record_insert', gettext('New asset'), () => h.assets(), gettext('Go to the asset registry to add a server, certificate, licence or anything else'));
  const mkImport = reg('create.import', 'tib.import_data', gettext('Import assets'), () => h.importAssets(), gettext('Bring in assets from a spreadsheet (CSV, XLSX or ODS)'));
  const mkIncident = reg('create.incident', 'tib.problems', gettext('Start an incident'), () => h.incidents(), gettext('Go to your incidents to start one with a timeline'));
  const mkItem = reg('create.item', 'tib.link_tasks', gettext('New work item'), () => h.support(), gettext('Go to the work items, with links to objects'));
  const mkRunbook = reg('create.runbook', 'tib.link_runbook', gettext('Link a runbook'), () => h.support(), gettext('Go to the runbooks, steps for an alert'));
  const mkHandover = reg('create.handover', 'tib.handover_to', gettext('Write a handover'), () => h.support(), gettext('Go to the handover log for the next person on call'));
  const right = reg('view.right', 'tib.pane_secondary', gettext('Properties'), () => h.toggleRightDrawer(), gettext('Show or hide the chosen asset with its history and relationships'));

  // Assets tab
  const newAsset = cmd('asset.new', 'tib.record_insert', gettext('New asset'), 'asset.add', gettext('Add the asset named in the New asset name box'), gettext('Type the new asset\'s name above the grid first'));
  const editTypes = wait('asset.types', 'tib.edit_item', gettext('Edit types'), WAITS.types);
  const del = cmd('asset.delete', 'tib.record_delete', gettext('Delete'), 'asset.delete', gettext('Delete the chosen assets; a deleted asset can be restored'), gettext('Tick one or more assets first'));
  const importBtn = reg('asset.import', 'tib.import_data', gettext('Import'), () => h.importAssets(), gettext('Bring in assets from a spreadsheet file'));
  const exportBtn = cmd('asset.export', 'tib.export_data', gettext('Export'), 'asset.export', gettext('Download this asset type as CSV'), WAITS.type);
  const exportXlsxBtn = cmd('asset.exportxlsx', 'tib.export_data', gettext('Export Excel'), 'asset.export.xlsx', gettext('Download this asset type as an Excel workbook'), WAITS.type);
  const paste = wait('asset.paste', 'tib.paste', gettext('Paste'), WAITS.paste);
  const bulk = cmd('asset.bulk', 'tib.hybrid_edit', gettext('Bulk change'), 'asset.bulk.apply', gettext('Apply the previewed bulk change to all the chosen assets'), WAITS.fill);
  const fill = wait('asset.fill', 'tib.copy_insert', gettext('Fill down'), WAITS.fill);
  const history = wait('asset.history', 'tib.history', gettext('History'), WAITS.history);
  const backup = wait('check.backup', 'tib.ops_backup', gettext('Backup proof'), WAITS.checks);
  const access = wait('check.access', 'tib.gov_in_review', gettext('Access review'), WAITS.checks);
  const currency = wait('check.currency', 'tib.gov_accept_version', gettext('Currency'), WAITS.checks);

  // Import tab
  const choose = cmd('import.choose', 'tib.import_data', gettext('Choose file'), 'import.choose', gettext('Choose a CSV, XLSX or ODS file to read'), WAITS.type);
  const back = cmd('import.back', 'tib.rollback', gettext('Back'), 'import.cancel', gettext('Drop the file and its preview and start again'), WAITS.file);
  const next = cmd('import.next', 'tib.nav_next_row', gettext('Next'), 'import.apply', gettext('Import the rows the preview shows'), gettext('Choose a file and resolve what the preview asks first'));
  const autoMatch = wait('import.auto', 'tib.cmp_map_rename', gettext('Auto-match'), WAITS.mapping);
  const clear = wait('import.clear', 'tib.clear_filters', gettext('Clear'), WAITS.mapping);
  const saveMap = wait('import.savemap', 'tib.save', gettext('Save mapping'), WAITS.mapping);
  const notImported = wait('import.rows', 'tib.show_rows', gettext('Rows not imported'), WAITS.report);
  const exportReport = wait('import.report', 'tib.export_data', gettext('Export report'), WAITS.report);

  // Incidents tab
  const WHY_START = gettext('Say what happened first');
  const WHY_CHOSEN = gettext('Open an incident from the list first');
  const startInc = cmd('incident.start', 'tib.record_insert', gettext('Start incident'), 'incident.start', gettext('Start the incident described above'), WHY_START);
  const earlier = cmd('incident.earlier', 'tib.history', gettext('Add earlier activity'), 'incident.earlier', gettext('Move the start earlier so your activity from then joins the timeline'), gettext('Open an incident and give the earlier start time first'));
  const noteInc = cmd('incident.note', 'tib.edit_item', gettext('Add note'), 'incident.note', gettext('Add the note to the incident timeline'), gettext('Open an incident and write the note first'));
  const followInc = cmd('incident.followup', 'tib.link_incident', gettext('Add follow-up'), 'incident.followup', gettext('Add the follow-up action to this incident'), gettext('Open an incident and name the follow-up first'));
  const reportInc = cmd('incident.report', 'tib.export_data', gettext('Draft report'), 'incident.report', gettext('Make a draft incident report in Reporting; nothing is sent'), WHY_CHOSEN);
  const refreshInc = cmd('incident.refresh', 'tib.refresh', gettext('Refresh'), 'incident.refresh', gettext('Read the incidents again'), WHY_CHOSEN);

  // Support tab
  const shiftBtn = cmd('support.shift', 'tib.user_new', gettext('Add shift'), 'support.shift', gettext('Add the on-call shift described below'), gettext('Give the person and the start and end first'));
  const handoverBtn = cmd('support.handover', 'tib.handover_to', gettext('Write handover'), 'support.handover', gettext('Write the handover entry for the next person on call'), gettext('Give your name and write something first'));
  const linkBtn = cmd('support.runbook', 'tib.link_runbook', gettext('Link runbook'), 'support.runbook', gettext('Link the runbook to the alert type, connection or asset'), gettext('Fill in what it is linked to and which document first'));
  const itemBtn = cmd('support.item', 'tib.link_tasks', gettext('Add work item'), 'support.item', gettext('Add the work item'), gettext('Name the work item first'));
  const refreshSup = cmd('support.refresh', 'tib.refresh', gettext('Refresh'), 'support.refresh', gettext('Read the rota, log, runbooks and work items again'), gettext('Open the Support tab first'));

  // People tab
  const addPersonBtn = cmd('people.add', 'tib.user_new', gettext('Add person'), 'people.add', gettext('Add the person named below'), gettext('Give the name first'));
  const addTeamBtn = cmd('people.team', 'tib.record_insert', gettext('Add team'), 'people.team', gettext('Add the team named below'), gettext('Give the team a name first'));
  const addSourceBtn = cmd('people.source', 'tib.import_data', gettext('Add source'), 'people.source', gettext('Add the source described below (a file or a database table)'), gettext('Give the source a name first'));
  const refreshPeople = cmd('people.refresh', 'tib.refresh', gettext('Refresh'), 'people.refresh', gettext('Read the directory again'), gettext('Open the People tab first'));

  const addPlanBtn = cmd('plan.add', 'tib.record_insert', gettext('Add to plan'), 'plan.add', gettext('Add the item described below to the plan'), gettext('Give the item a title and a day first'));
  const refreshSystems = cmd('systems.refresh', 'tib.refresh', gettext('Refresh'), 'systems.refresh', gettext('Read the database versions again'), gettext('Open the Systems tab first'));
  const refreshPlan = cmd('plan.refresh', 'tib.refresh', gettext('Refresh'), 'plan.refresh', gettext('Read the plan again'), gettext('Open the Plan tab first'));
  const addScheduleBtn = cmd('schedule.add', 'tib.record_insert', gettext('Add schedule'), 'schedule.add', gettext('Add the schedule described below'), gettext('Choose how often first'));
  const refreshSchedules = cmd('schedule.refresh', 'tib.refresh', gettext('Refresh'), 'schedule.refresh', gettext('Read the schedules again'), gettext('Open the Schedules tab first'));

  const surfaceTab = {
    systems: {id: `${pfx}.tab.systems`, label: gettext('Systems'), groups: [group('list', gettext('List'), [refreshSystems])]},
    plan: {id: `${pfx}.tab.plan`, label: gettext('Plan'), groups: [
      group('plan', gettext('Plan'), [addPlanBtn]),
      group('list', gettext('List'), [refreshPlan])]},
    schedule: {id: `${pfx}.tab.schedule`, label: gettext('Schedules'), groups: [
      group('schedule', gettext('Schedules'), [addScheduleBtn]),
      group('list', gettext('List'), [refreshSchedules])]},
    people: {id: `${pfx}.tab.people`, label: gettext('People'), groups: [
      group('people', gettext('People'), [addPersonBtn, addTeamBtn]),
      group('sources', gettext('Sources'), [addSourceBtn]),
      group('list', gettext('List'), [refreshPeople])]},
    incidents: {id: `${pfx}.tab.incidents`, label: gettext('Incidents'), groups: [
      group('incident', gettext('Incident'), [startInc, noteInc, earlier]),
      group('after', gettext('After'), [followInc, reportInc]),
      group('list', gettext('List'), [refreshInc])]},
    support: {id: `${pfx}.tab.support`, label: gettext('Support'), groups: [
      group('oncall', gettext('On call'), [shiftBtn, handoverBtn]),
      group('runbooks', gettext('Runbooks and work'), [linkBtn, itemBtn]),
      group('list', gettext('List'), [refreshSup])]},
    assets: {id: `${pfx}.tab.assets`, label: gettext('Assets'), groups: [
      group('asset', gettext('Asset'), [newAsset, editTypes, del]),
      group('sheet', gettext('Spreadsheet'), [importBtn, exportBtn, exportXlsxBtn, paste]),
      group('edit', gettext('Edit'), [bulk, fill, history]),
      group('checks', gettext('Checks'), [backup, access, currency])]},
    import: {id: `${pfx}.tab.import`, label: gettext('Import'), groups: [
      group('import', gettext('Import'), [choose, back, next]),
      group('mapping', gettext('Mapping'), [autoMatch, clear, saveMap]),
      group('report', gettext('Report'), [notImported, exportReport])]},
  }[s.tab] || null;

  const ribbonTabs = [
    {id: `${pfx}.tab.home`, label: gettext('Home'), groups: [
      groupLarge('start', gettext('Start'), [assets, importTab, incidentsTab, supportTab, peopleTab, planTab, systemsTab, scheduleTab]),
      groupLarge('create', gettext('Create'), [mkAsset, mkImport, mkIncident, mkItem, mkRunbook, mkHandover]),
      group('customise', gettext('Customise'), [customise, refresh])]},
    ...[surfaceTab].filter(Boolean),
    {id: `${pfx}.tab.view`, label: gettext('View'), groups: [
      groupLarge('go', gettext('Go to'), [home, assets, importTab, incidentsTab, supportTab, peopleTab, planTab, systemsTab, scheduleTab]),
      group('drawers', gettext('Drawers'), [left, right])]},
  ];
  return {actions, ribbonTabs, ids: {home, assets, importTab, incidentsTab, supportTab, peopleTab, planTab, systemsTab, scheduleTab, addPersonBtn, startInc, reportInc, shiftBtn, handoverBtn, customise, refresh, left, right, newAsset, del, importBtn, exportBtn, exportXlsxBtn, bulk, choose, back, next}};
}

// A menu is listed only with the items that work on the screen open, so none is greyed without a reason (docs/UI_PATTERNS.md section 5).
export function buildPmMenus(pfx, ids, available) {
  const {item} = makeRibbonKit({pfx, application: PM_APPLICATION, available, run: () => {}});
  const keep = (rows) => rows.filter(Boolean);
  const menus = [
    {name: 'pm-assets', label: gettext('Assets'), index: 10, items: keep([item(ids.assets, gettext('Open the asset registry'), 'tib.accessible_table', 10),
      available.has('asset.add') && item(ids.newAsset, gettext('New asset'), 'tib.record_insert', 20), available.has('asset.delete') && item(ids.del, gettext('Delete'), 'tib.record_delete', 30),
      item(ids.importBtn, gettext('Import from a spreadsheet'), 'tib.import_data', 40), available.has('asset.export') && item(ids.exportBtn, gettext('Export'), 'tib.export_data', 50), available.has('asset.export.xlsx') && item(ids.exportXlsxBtn, gettext('Export Excel'), 'tib.export_data', 55),
      available.has('asset.bulk.apply') && item(ids.bulk, gettext('Apply bulk change'), 'tib.hybrid_edit', 60)])},
    available.has('import.choose') && {name: 'pm-import', label: gettext('Import'), index: 20, items: keep([item(ids.choose, gettext('Choose file'), 'tib.import_data', 10),
      available.has('import.cancel') && item(ids.back, gettext('Start again'), 'tib.rollback', 20), available.has('import.apply') && item(ids.next, gettext('Import the rows'), 'tib.nav_next_row', 30)])},
    {name: 'pm-incidents', label: gettext('Incidents'), index: 25, items: keep([item(ids.incidentsTab, gettext('Open your incidents'), 'tib.problems', 10), available.has('incident.start') && item(ids.startInc, gettext('Start incident'), 'tib.record_insert', 20),
      available.has('incident.report') && item(ids.reportInc, gettext('Draft report'), 'tib.export_data', 30), item(ids.supportTab, gettext('Open on call and handover'), 'tib.checklist', 40),
      available.has('support.shift') && item(ids.shiftBtn, gettext('Add shift'), 'tib.user_new', 50), available.has('support.handover') && item(ids.handoverBtn, gettext('Write handover'), 'tib.handover_to', 60)])},
    {name: 'pm-people', label: gettext('People'), index: 26, items: keep([item(ids.peopleTab, gettext('Open people and teams'), 'tib.user_new', 10), available.has('people.add') && item(ids.addPersonBtn, gettext('Add person'), 'tib.user_new', 20)])},
    {name: 'pm-view', label: gettext('View'), index: 30, items: [item(ids.home, gettext('Home'), 'tib.home', 10), item(ids.left, gettext('Navigator'), 'tib.pane_primary', 20), item(ids.right, gettext('Properties'), 'tib.pane_secondary', 25),
      item(ids.customise, gettext('Customise this Home'), 'tib.settings', 30), item(ids.refresh, gettext('Refresh'), 'tib.refresh', 40)]},
  ];
  return menus.filter((menu) => menu && menu.items.length);
}
