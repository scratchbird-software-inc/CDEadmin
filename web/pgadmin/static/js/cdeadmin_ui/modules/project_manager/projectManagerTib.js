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
// disabled with its reason (DD-D9), never hidden and never pretending. Work, Plan, Incidents and Runbooks have no screens yet, so they have no controls here.

import gettext from 'sources/gettext';
import {makeRibbonKit} from '../shared/ribbonKit';

export const PM_APPLICATION = 'project-manager';

const WAITS = {
  types: gettext('Asset types are edited in the Work Navigator; a type editor is not built yet'),
  paste: gettext('Paste values into a column of the grid with Ctrl+V on the cell; a paste control is not built yet'),
  fill: gettext('Choose two or more assets, then choose the column in Fill down above the grid'),
  history: gettext('An asset\'s history is in its details; a history list for the whole type is not built yet'),
  checks: gettext('This check has no screen yet (backup proof, access review and version currency are specified, not built)'),
  mapping: gettext('Columns are matched automatically when the file is read; editing the mapping is in the table below'),
  report: gettext('A report of the rows not imported is not built yet; the preview lists them'),
  file: gettext('Choose a spreadsheet file first'),
  type: gettext('Choose an asset type first'),
};

export function buildPmTiB({pfx, state: s, available, handlers: h}) {
  const {actions, reg, cmd, wait, group} = makeRibbonKit({pfx, application: PM_APPLICATION, available, run: h.run});

  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), gettext('Go to the Home of Project Manager'));
  const assets = reg('go.assets', 'tib.accessible_table', gettext('Assets'), () => h.assets(), gettext('Go to the asset registry'));
  const importTab = reg('go.import', 'tib.import_data', gettext('Import'), () => h.importAssets(), gettext('Go to the spreadsheet import'));
  const customise = reg('customise.page', 'tib.settings', gettext('Customise this Home'), () => h.customise(), gettext('Show, hide and reorder the bands of the Home; kept in this browser'));
  const refresh = reg('customise.refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), gettext('Read the lists again'));
  const left = reg('view.left', 'tib.pane_primary', gettext('Navigator'), () => h.toggleLeftDrawer(), gettext('Show or hide the Work Navigator'));

  const right = reg('view.right', 'tib.pane_secondary', gettext('Properties'), () => h.toggleRightDrawer(), gettext('Show or hide the chosen asset with its history and relationships'));

  // Assets tab
  const newAsset = cmd('asset.new', 'tib.record_insert', gettext('New asset'), 'asset.add', gettext('Add the asset named in the New asset name box'), gettext('Type the new asset\'s name above the grid first'));
  const editTypes = wait('asset.types', 'tib.edit_item', gettext('Edit types'), WAITS.types);
  const del = cmd('asset.delete', 'tib.record_delete', gettext('Delete'), 'asset.delete', gettext('Delete the chosen assets; a deleted asset can be restored'), gettext('Tick one or more assets first'));
  const importBtn = reg('asset.import', 'tib.import_data', gettext('Import'), () => h.importAssets(), gettext('Bring in assets from a spreadsheet file'));
  const exportBtn = cmd('asset.export', 'tib.export_data', gettext('Export'), 'asset.export', gettext('Download this asset type as CSV'), WAITS.type);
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

  const surfaceTab = {
    assets: {id: `${pfx}.tab.assets`, label: gettext('Assets'), groups: [
      group('asset', gettext('Asset'), [newAsset, editTypes, del]),
      group('sheet', gettext('Spreadsheet'), [importBtn, exportBtn, paste]),
      group('edit', gettext('Edit'), [bulk, fill, history]),
      group('checks', gettext('Checks'), [backup, access, currency])]},
    import: {id: `${pfx}.tab.import`, label: gettext('Import'), groups: [
      group('import', gettext('Import'), [choose, back, next]),
      group('mapping', gettext('Mapping'), [autoMatch, clear, saveMap]),
      group('report', gettext('Report'), [notImported, exportReport])]},
  }[s.tab] || null;

  const ribbonTabs = [
    {id: `${pfx}.tab.home`, label: gettext('Home'), groups: [
      group('start', gettext('Start'), [assets, importTab]),
      group('customise', gettext('Customise'), [customise, refresh])]},
    ...[surfaceTab].filter(Boolean),
    {id: `${pfx}.tab.view`, label: gettext('View'), groups: [
      group('go', gettext('Go to'), [home, assets, importTab]),
      group('drawers', gettext('Drawers'), [left, right])]},
  ];
  return {actions, ribbonTabs, ids: {home, assets, importTab, customise, refresh, left, right, newAsset, del, importBtn, exportBtn, bulk, choose, back, next}};
}

// A menu is listed only with the items that work on the screen open, so none is greyed without a reason (docs/UI_PATTERNS.md section 5).
export function buildPmMenus(pfx, ids, available) {
  const {item} = makeRibbonKit({pfx, application: PM_APPLICATION, available, run: () => {}});
  const keep = (rows) => rows.filter(Boolean);
  const menus = [
    {name: 'pm-assets', label: gettext('Assets'), index: 10, items: keep([item(ids.assets, gettext('Open the asset registry'), 'tib.accessible_table', 10),
      available.has('asset.add') && item(ids.newAsset, gettext('New asset'), 'tib.record_insert', 20), available.has('asset.delete') && item(ids.del, gettext('Delete'), 'tib.record_delete', 30),
      item(ids.importBtn, gettext('Import from a spreadsheet'), 'tib.import_data', 40), available.has('asset.export') && item(ids.exportBtn, gettext('Export'), 'tib.export_data', 50),
      available.has('asset.bulk.apply') && item(ids.bulk, gettext('Apply bulk change'), 'tib.hybrid_edit', 60)])},
    available.has('import.choose') && {name: 'pm-import', label: gettext('Import'), index: 20, items: keep([item(ids.choose, gettext('Choose file'), 'tib.import_data', 10),
      available.has('import.cancel') && item(ids.back, gettext('Start again'), 'tib.rollback', 20), available.has('import.apply') && item(ids.next, gettext('Import the rows'), 'tib.nav_next_row', 30)])},
    {name: 'pm-view', label: gettext('View'), index: 30, items: [item(ids.home, gettext('Home'), 'tib.home', 10), item(ids.left, gettext('Navigator'), 'tib.pane_primary', 20), item(ids.right, gettext('Properties'), 'tib.pane_secondary', 25),
      item(ids.customise, gettext('Customise this Home'), 'tib.settings', 30), item(ids.refresh, gettext('Refresh'), 'tib.refresh', 40)]},
  ];
  return menus.filter((menu) => menu && menu.items.length);
}
