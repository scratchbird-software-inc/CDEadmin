/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Reporting icon bar and menus (docs/UI_REPORTING_SCREENS.md, docs/UI_PATTERNS.md sections 5 and 6): Home, then the tab of the screen open (Template, Report, Send or Schedule), then
// View. A control is enabled while its command is registered by the screen showing (reportCommands.jsx); a control for something not built yet is shown disabled with its reason
// (DD-D9), never hidden and never pretending. Every control names a registered action with a handler.

import gettext from 'sources/gettext';
import {makeRibbonKit} from '../shared/ribbonKit';

export const REPORTING_APPLICATION = 'reporting';
export const REPORTING_HANDLERS = Object.freeze(['home', 'templates', 'reports', 'schedules', 'customise', 'refresh', 'toggleLeftDrawer', 'toggleRightDrawer']);

const WAITS = {
  block: gettext('Select a block first: click its title'),
  versions: gettext('Waits for a versions list; the template\'s saved versions are under Git on the template'),
  check: gettext('Waits for a separate check; a template is checked when it is saved and in Preview'),
  save: gettext('Parts of a report are saved as you edit them; there is nothing else to save'),
  part: gettext('Select a part first: click the line above it that names how it was made'),
  signoff: gettext('Approve or ask for changes in the sign-off section of the report'),
  folder: gettext('Choose Folder as the channel in the send section'),
  recipients: gettext('Choose recipients in the send section of the report'),
  schedule: gettext('Choose a schedule in the list first'),
  open: gettext('Open a template first'),
  openReport: gettext('Open a report first'),
};

export function buildReportingTiB({pfx, state: s, available, handlers: h}) {
  const {actions, reg, cmd, wait, group, groupLarge} = makeRibbonKit({pfx, application: REPORTING_APPLICATION, available, run: h.run});

  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), gettext('Go to the Home of Reporting'));
  const templates = reg('go.templates', 'tib.layers', gettext('Templates'), () => h.templates(), gettext('Go to the templates'));
  const reports = reg('go.reports', 'tib.generate_report', gettext('Reports'), () => h.reports(), gettext('Go to the reports, and make one from a template'));
  const schedules = reg('go.schedules', 'tib.new_schedule', gettext('Schedules'), () => h.schedules(), gettext('Go to the schedules and event triggers'));
  const mkStd = (key, icon, text, hint) => reg(`create.${key}`, icon, text, () => h.standard(key), hint);
  const mkIncident = mkStd('incident', 'tib.generate_report', gettext('Incident report'), gettext('Copy the standard incident report template: a timeline filled from what Studio saw'));
  const mkAccess = mkStd('access_review', 'tib.generate_report', gettext('Access review'), gettext('Copy the standard access review and evidence pack template'));
  const mkAssets = mkStd('asset_register', 'tib.generate_report', gettext('Asset register'), gettext('Copy the standard asset register and expiries template'));
  const mkEstate = mkStd('estate_summary', 'tib.generate_report', gettext('Estate summary'), gettext('Copy the standard one-page estate summary for management'));
  const mkHealth = mkStd('availability_health', 'tib.generate_report', gettext('Availability and health'), gettext('Copy the standard availability and health template, by host, service or group'));
  const mkReport = reg('create.report', 'tib.generate_report', gettext('Make a report'), () => h.reports(), gettext('Go to the reports and make one from a template and the data you can read'));
  const customise = reg('customise.page', 'tib.settings', gettext('Customise this Home'), () => h.customise(), gettext('Show, hide and reorder the bands of the Home; kept in this browser'));
  const refresh = reg('customise.refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), gettext('Read the lists again'));
  const left = reg('view.left', 'tib.pane_primary', gettext('Library'), () => h.toggleLeftDrawer(), gettext('Show or hide the Report Library'));
  const right = reg('view.right', 'tib.pane_secondary', gettext('Properties'), () => h.toggleRightDrawer(), gettext('Show or hide the Sources of the report open, or the Properties of the template open'));

  // Template tab
  const addBlock = cmd('tpl.addblock', 'tib.add_block', gettext('Add block'), 'template.blocks', gettext('Show the blocks, where a block is chosen and added'));
  const blockUp = cmd('tpl.up', 'tib.move_up', gettext('Move up'), 'template.block.up', gettext('Move the selected block up'), WAITS.block);
  const blockDown = cmd('tpl.down', 'tib.move_down', gettext('Move down'), 'template.block.down', gettext('Move the selected block down'), WAITS.block);
  const blockRemove = cmd('tpl.remove', 'tib.remove_item', gettext('Remove'), 'template.block.remove', gettext('Remove the selected block'), WAITS.block);
  const tplSave = cmd('tpl.save', 'tib.save', gettext('Save'), 'template.save', gettext('Save this template'), gettext('Nothing to save, or the template cannot be edited now'));
  const tplVersions = wait('tpl.versions', 'tib.history', gettext('Versions'), WAITS.versions);
  const tplCopy = cmd('tpl.copy', 'tib.copy', gettext('Copy'), 'template.copy', gettext('Make a copy of this template to change'));
  const tplExport = cmd('tpl.export', 'tib.export_data', gettext('Export'), 'template.export', gettext('Download this template as a file'));
  const tplPreview = cmd('tpl.preview', 'tib.show_rows', gettext('Preview'), 'template.preview', gettext('Show this template with sample or real data'));
  const tplCheck = wait('tpl.check', 'tib.check_template', gettext('Check'), WAITS.check);
  const tplStatus = cmd('tpl.status', 'tib.job_status', gettext('Status'), 'template.status', gettext('Move this template to its next status'), gettext('No status change is open to you now'));

  // Report tab
  const generate = cmd('rep.generate', 'tib.generate_report', gettext('Generate'), 'report.new', gettext('Make a report from a template'));
  const regenerate = cmd('rep.regenerate', 'tib.refresh', gettext('Regenerate'), 'report.regenerate', gettext('Regenerate from current data; your edits are kept'), gettext('The report cannot be regenerated now'));
  const repSave = wait('rep.save', 'tib.save', gettext('Save'), WAITS.save);
  const repVersions = wait('rep.versions', 'tib.history', gettext('Versions'), gettext('Waits for a versions list for reports'));
  const prompted = cmd('rep.prompted', 'tib.prompted_field', gettext('Prompted field'), 'report.part.answer', gettext('Write or answer the selected part'), WAITS.part);
  const reset = cmd('rep.reset', 'tib.record_revert', gettext('Reset part'), 'report.part.reset', gettext('Put the selected part back as generated'), WAITS.part);
  const addText = cmd('rep.addtext', 'tib.add_text', gettext('Add text'), 'report.addText', gettext('Add a paragraph at the end of the report'), gettext('The report cannot be edited now'));
  const moveBlock = cmd('rep.move', 'tib.move_up', gettext('Move block'), 'report.part.up', gettext('Move the selected part you wrote up; use Down on the part to move it down'), WAITS.part);
  const review = cmd('rep.review', 'tib.gov_in_review', gettext('Review'), 'report.review', gettext('Send this report for sign-off'), gettext('The report is not ready for sign-off, or is already there'));
  const signOff = wait('rep.signoff', 'tib.sign_off', gettext('Sign-off'), WAITS.signoff);
  const exp = (fmt, icon, text) => cmd(`rep.export.${fmt}`, icon, text, `report.export.${fmt}`, `${gettext('Download this report as')} ${text}`, WAITS.openReport);
  const exportPdf = exp('pdf', 'tib.pdf_report', gettext('PDF'));
  const exportWord = exp('docx', 'tib.export_word', gettext('Word'));
  const exportOdt = exp('odt', 'tib.export_odt', gettext('ODT'));
  const exportMd = exp('md', 'tib.export_markdown', gettext('Markdown'));
  const exportHtml = exp('html', 'tib.export_html', gettext('HTML'));

  // Send tab
  const sendPreview = cmd('send.preview', 'tib.send_preview', gettext('Send preview'), 'report.sendPreview', gettext('Show exactly what will be sent, and to whom; nothing is sent'), WAITS.openReport);
  const send = cmd('send.send', 'tib.send_report', gettext('Send'), 'report.send', gettext('Send the report as reviewed in the preview'), gettext('Review the send first with Send preview'));
  const saveFolder = cmd('send.folder', 'tib.save_to_folder', gettext('Save to folder'), 'report.send.folder', gettext('Choose a folder as the way to send'), WAITS.openReport);
  const recipients = cmd('send.recipients', 'tib.recipients', gettext('Recipients'), 'report.send.recipients', gettext('Choose e-mail and name the recipients'), WAITS.openReport);
  const sensitive = cmd('send.sensitive', 'tib.sensitive_flag', gettext('Sensitive'), 'report.send.sensitive', gettext('Include or leave out the sensitive parts'), WAITS.openReport);
  const formats = wait('send.formats', 'tib.export_data', gettext('Formats'), gettext('Choose the formats in the send section of the report'));

  // Schedule tab
  const newSchedule = cmd('sch.new', 'tib.new_schedule', gettext('New schedule'), 'schedule.create', gettext('Create the schedule described in the form'), gettext('Name the schedule and choose a template in the form first'));
  const runNow = cmd('sch.run', 'tib.operation_start', gettext('Run now'), 'schedule.run', gettext('Run the chosen schedule now'), WAITS.schedule);
  const pause = cmd('sch.pause', 'tib.pause_schedule', gettext('Pause'), 'schedule.pause', gettext('Turn the chosen schedule off or on'), WAITS.schedule);
  const del = cmd('sch.delete', 'tib.record_delete', gettext('Delete'), 'schedule.delete', gettext('Delete the chosen schedule'), WAITS.schedule);
  const testRun = wait('sch.test', 'tib.check_template', gettext('Test run'), WAITS.schedule);
  const nextRuns = wait('sch.next', 'tib.next_runs', gettext('Next runs'), WAITS.schedule);
  const history = wait('sch.history', 'tib.history', gettext('History'), WAITS.schedule);

  const surfaceTab = {
    templates: s.templateId ? {id: `${pfx}.tab.template`, label: gettext('Template'), groups: [
      group('blocks', gettext('Blocks'), [addBlock, blockUp, blockDown, blockRemove]),
      group('template', gettext('Template'), [tplSave, tplVersions, tplCopy, tplExport]),
      group('check', gettext('Check'), [tplPreview, tplCheck, tplStatus])]} : null,
    reports: s.reportId ? {id: `${pfx}.tab.report`, label: gettext('Report'), groups: [
      group('report', gettext('Report'), [generate, regenerate, repSave, repVersions]),
      group('edit', gettext('Edit'), [prompted, reset, addText, moveBlock]),
      group('review', gettext('Review'), [review, signOff, sendPreview]),
      group('export', gettext('Export'), [exportPdf, exportWord, exportOdt, exportMd, exportHtml])]} : null,
    schedules: {id: `${pfx}.tab.schedule`, label: gettext('Schedule'), groups: [
      group('schedule', gettext('Schedule'), [newSchedule, runNow, pause, del]),
      group('check', gettext('Check'), [testRun, nextRuns, history])]},
  }[s.tab] || null;
  const sendTab = s.tab === 'reports' && s.reportId ? {id: `${pfx}.tab.send`, label: gettext('Send'), groups: [
    group('send', gettext('Send'), [send, sendPreview, saveFolder]),
    group('check', gettext('Check'), [recipients, sensitive, formats])]} : null;

  const ribbonTabs = [
    {id: `${pfx}.tab.home`, label: gettext('Home'), groups: [
      groupLarge('start', gettext('Start'), [reports, templates, schedules]),
      groupLarge('create', gettext('Create'), [mkIncident, mkAccess, mkAssets, mkEstate, mkHealth, mkReport]),
      group('customise', gettext('Customise'), [customise, refresh])]},
    ...[surfaceTab, sendTab].filter(Boolean),
    {id: `${pfx}.tab.view`, label: gettext('View'), groups: [
      groupLarge('go', gettext('Go to'), [home, templates, reports]),
      group('drawers', gettext('Drawers'), [left, right])]},
  ];
  return {actions, ribbonTabs, ids: {home, templates, reports, schedules, customise, refresh, left, right, tplSave, tplCopy, tplExport, tplPreview, tplStatus, addBlock, generate, regenerate, addText,
    review, exportPdf, exportWord, exportOdt, exportMd, exportHtml, sendPreview, send, newSchedule}};
}

// A menu is listed only with the items that work on the screen open, so none is greyed without a reason (docs/UI_PATTERNS.md section 5).
export function buildReportingMenus(pfx, ids, available, s) {
  const {item} = makeRibbonKit({pfx: '', application: REPORTING_APPLICATION, available, run: () => {}});
  const keep = (rows) => rows.filter(Boolean);
  const menus = [
    {name: 'reporting-report', label: gettext('Report'), index: 10, items: keep([item(ids.generate, gettext('Generate'), 'tib.generate_report', 10),
      available.has('report.regenerate') && item(ids.regenerate, gettext('Regenerate'), 'tib.refresh', 20), available.has('report.review') && item(ids.review, gettext('Review'), 'tib.gov_in_review', 30),
      available.has('report.export.pdf') && item(ids.exportPdf, gettext('Export as PDF'), 'tib.pdf_report', 40), available.has('report.export.docx') && item(ids.exportWord, gettext('Export as Word'), 'tib.export_word', 50),
      available.has('report.export.odt') && item(ids.exportOdt, gettext('Export as ODT'), 'tib.export_odt', 60), available.has('report.export.md') && item(ids.exportMd, gettext('Export as Markdown'), 'tib.export_markdown', 70),
      available.has('report.export.html') && item(ids.exportHtml, gettext('Export as HTML'), 'tib.export_html', 80)])},
    s.templateId && {name: 'reporting-template', label: gettext('Template'), index: 20, items: keep([available.has('template.save') && item(ids.tplSave, gettext('Save'), 'tib.save', 10),
      available.has('template.preview') && item(ids.tplPreview, gettext('Preview'), 'tib.show_rows', 20), available.has('template.copy') && item(ids.tplCopy, gettext('Copy'), 'tib.copy', 30),
      available.has('template.export') && item(ids.tplExport, gettext('Export'), 'tib.export_data', 40), available.has('template.status') && item(ids.tplStatus, gettext('Status'), 'tib.job_status', 50)])},
    available.has('report.addText') && {name: 'reporting-edit', label: gettext('Edit'), index: 30, items: [item(ids.addText, gettext('Add text'), 'tib.add_text', 10)]},
    s.reportId && {name: 'reporting-send', label: gettext('Send'), index: 40, items: keep([available.has('report.sendPreview') && item(ids.sendPreview, gettext('Send preview'), 'tib.send_preview', 10),
      available.has('report.send') && item(ids.send, gettext('Send'), 'tib.send_report', 20)])},
    {name: 'reporting-view', label: gettext('View'), index: 50, items: [item(ids.home, gettext('Home'), 'tib.home', 10), item(ids.left, gettext('Library'), 'tib.pane_primary', 20),
      item(ids.customise, gettext('Customise this Home'), 'tib.settings', 30), item(ids.refresh, gettext('Refresh'), 'tib.refresh', 40)]},
  ];
  return menus.filter((menu) => menu && menu.items.length);
}
