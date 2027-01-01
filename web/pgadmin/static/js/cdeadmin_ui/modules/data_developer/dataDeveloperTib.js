/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Data Developer icon bar and menus (docs/UI_PATTERNS.md sections 5 and 6, docs/UI_DATA_DEVELOPER_SCREENS.md): Home, the surface open, View. Home has the groups Compare, Move data and
// Customise; a control for something planned is shown disabled with its reason (DD-D9). A menu appears only when it has an item that works, so the Source, Compare and Deploy menus of the
// design arrive with their surfaces; today the menus are Data and View. Every control names a registered action with a handler.

import gettext from 'sources/gettext';
import {AREA_BARS, iconFor, splitLabel} from './areaBars';
import {STATUS_PAGES} from './statusPages';
import {T_ACTION_STATUS, T_ACTION_TARGET_KIND} from '../../actions/t_actions';

export const DEVELOPER_APPLICATION = 'data-developer';
export const DEVELOPER_HANDLERS = Object.freeze(['home', 'area', 'testData', 'maskedCopy', 'refresh', 'customise', 'toggleLeftDrawer', 'toggleRightDrawer']);

// The action registry takes small letters and digits only, so a name such as "Applied record" becomes "applied-record".
const slug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

export function buildDataDeveloperTiB({pfx, state: s, handlers: h}) {
  const actions = [];
  const reg = (suffix, icon, text, invoke, {enabled = true, hint} = {}) => {
    const id = `${pfx}.${suffix}`;
    actions.push({id, icon, application: DEVELOPER_APPLICATION, defaultText: text, defaultHint: hint || text, focusScoped: true,
      status: enabled ? T_ACTION_STATUS.ENABLED : T_ACTION_STATUS.DISABLED, target: {kind: T_ACTION_TARGET_KIND.CLIENT, invoke}});
    return id;
  };
  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), {hint: gettext('Go to the Home of Data Developer')});
  const compare = reg('compare.compare', 'tib.cmp_run', gettext('Compare'), () => h.area('compare'), {hint: gettext('Open Compare: files against a database, or two databases')});
  const toGit = reg('compare.git', 'tib.git_sync', gettext('To Git'), () => h.area('source'), {hint: gettext('Open Source control: keep the structure in Git')});
  const plan = reg('compare.plan', 'tib.make_plan', gettext('Make plan'), () => h.area('compare'), {hint: gettext('Open Compare, where a change plan is made from the differences')});
  const importData = reg('move.import', 'tib.import_data', gettext('Import'), () => h.area('move'), {hint: gettext('Open Move data to import a file into a table')});
  const exportData = reg('move.export', 'tib.export_data', gettext('Export'), () => h.area('move'), {hint: gettext('Open Move data to export a table to a file')});
  const transfer = reg('move.transfer', 'tib.tab_transfer', gettext('Transfer'), () => h.area('move'), {hint: gettext('Open Move data to copy a table to another database')});
  const testData = reg('data.testdata', 'tib.test_data', gettext('Test data'), () => h.testData(), {hint: gettext('Make rows that look real in a table, safely')});
  const maskedCopy = reg('data.copy', 'tib.masked_copy', gettext('Masked copy'), () => h.maskedCopy(), {hint: gettext('Copy tables to another database with sensitive columns masked')});
  const customise = reg('customise.page', 'tib.settings', gettext('Customise this Home'), () => h.customise(), {hint: gettext('Show, hide and reorder the bands of the Home; kept in this browser')});
  const refresh = reg('customise.refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), {hint: gettext('Read the streams again')});
  const left = reg('view.left', 'tib.pane_primary', gettext('Streams'), () => h.toggleLeftDrawer(), {hint: gettext('Show or hide the Streams board and the list of surfaces')});
  const right = reg('view.right', 'tib.pane_secondary', gettext('Limits'), () => h.toggleRightDrawer(), {hint: gettext('Show or hide the limits of the selected engine')});
  // Every item of the Surfaces list is its own work area with its own bar (owner direction, 28 December 2026).
  const area = s.tab === 'status' ? AREA_BARS[s.status] : null;
  const areaTab = area ? [{id: `${pfx}.tab.area`, label: area.label, groups: area.groups.map(([name, controls]) => ({id: `area-${name}`, label: gettext(name), controls: controls.map((raw, i) => {
    const {label, req} = splitLabel(raw);
    const id = reg(`area.${s.status}.${slug(name)}.${slug(label)}`, iconFor(label), gettext(label), () => {}, {enabled: false, hint: `${req ? `${req}. ` : ''}${gettext('Not wired to this bar yet; the work area\'s own panel carries the working buttons.')}`});
    return i === 0 ? {id, actionId: id, size: 'large'} : id;
  })}))}] : [];
  const goArea = (id, label, icon, name) => reg(`go.${name}`, icon, label, () => h.area(id), {hint: `${gettext('Open')} ${label}`});
  const goTargets = [home, goArea('testdata', gettext('Test data'), 'tib.test_data', 'testdata'), goArea('copy', gettext('Masked copy'), 'tib.masked_copy', 'copy'),
    ...STATUS_PAGES.map((p) => goArea(p.id, p.label, iconFor(p.label), p.id))];
  const surfaceTab = s.tab === 'testdata' || s.tab === 'copy' ? [{
    id: `${pfx}.tab.surface`, label: s.tab === 'copy' ? gettext('Masked copy') : gettext('Test data'),
    groups: [{id: 'create', label: gettext('Create'), controls: [{id: maskedCopy, actionId: maskedCopy, size: 'large'}, testData]}],
  }] : [];
  const ribbonTabs = [
    {id: `${pfx}.tab.home`, label: gettext('Home'), groups: [
      {id: 'compare', label: gettext('Compare'), controls: [{id: compare, actionId: compare, size: 'large'}, toGit, plan]},
      {id: 'move', label: gettext('Move data'), controls: [{id: importData, actionId: importData, size: 'large'}, exportData, transfer]},
      {id: 'data', label: gettext('Test data'), controls: [{id: testData, actionId: testData, size: 'large'}, maskedCopy]},
      {id: 'customise', label: gettext('Customise'), controls: [{id: customise, actionId: customise, size: 'large'}, refresh]},
    ]},
    ...surfaceTab,
    ...areaTab,
    {id: `${pfx}.tab.view`, label: gettext('View'), groups: [
      {id: 'go', label: gettext('Go to'), controls: goTargets.map((id) => ({id, actionId: id, size: 'large'}))},
      {id: 'drawers', label: gettext('Drawers'), controls: [{id: left, actionId: left, size: 'large'}, right]},
    ]},
  ];
  return {actions, ribbonTabs};
}

export function buildDataDeveloperMenus(pfx) {
  const item = (suffix, label, iconKey, index) => ({id: `${pfx}.${suffix}`, actionId: `${pfx}.${suffix}`, label, iconKey, index});
  return [
    {name: 'data-developer-data', label: gettext('Data'), index: 10, items: [item('data.testdata', gettext('Test data'), 'tib.test_data', 10), item('data.copy', gettext('Masked copy'), 'tib.masked_copy', 20)]},
    {name: 'data-developer-view', label: gettext('View'), index: 20, items: [item('home', gettext('Home'), 'tib.home', 10), item('view.left', gettext('Streams'), 'tib.pane_primary', 20),
      item('view.right', gettext('Limits'), 'tib.pane_secondary', 30), item('customise.page', gettext('Customise this Home'), 'tib.settings', 40), item('customise.refresh', gettext('Refresh'), 'tib.refresh', 50)]},
  ];
}
