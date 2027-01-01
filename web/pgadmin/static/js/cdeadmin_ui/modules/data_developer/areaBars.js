/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The tabbed icon bar of each Data Developer work area (docs/DATA_DEVELOPER.md; the planned bars of the visual specification). Every item in the Surfaces list is its
// own work area with its own bar: a tab named for the area, holding the groups below. A control is a label, optionally followed by its requirement id in square brackets.
// A control with no back-end command wired to the bar yet is shown disabled with its reason, never hidden (DD-D9); the work area's own panel still carries the working
// buttons until each is moved onto the bar.

import gettext from 'sources/gettext';

export const AREA_BARS = Object.freeze({
  source: {label: gettext('Source control'), groups: [
    ['Commit', ['Commit [DD-GIT-06]', 'Stage all', 'Discard']], ['Branch', ['Branch', 'Switch', 'Merge', 'Tag']], ['Remote', ['Push [DD-GIT-07]', 'Pull']],
    ['Structure', ['Save structure [DD-GIT-01]', 'Compare to files [DD-GIT-02]', 'Seed data [DD-GIT-09]']], ['Log', ['History', 'Resolve conflicts [DD-GIT-07]']]]},
  compare: {label: gettext('Compare'), groups: [
    ['Compare', ['Compare [DD-CMP-01]', 'Swap sides', 'To Git']], ['Sides', ['Live to live', 'Live to files', 'Files to files']], ['Options', ['Options [DD-CMP-02]', 'Filter kinds']],
    ['Plan', ['Make plan [DD-CMP-04]', 'Export SQL [DD-CMP-05]', 'Export migration']], ['Mapping', ['Review renames [DD-CMP-03]', 'Confirm moves']]]},
  deploy: {label: gettext('Deploy'), groups: [
    ['Deploy', ['Deploy [DD-DEP-01]', 'Stop', 'Re-plan']], ['Plan', ['Change plan', 'Reverse plan [DD-DEP-06]', 'Export']], ['Record', ['Receipt [DD-DEP-05]', 'Differences']],
    ['Checks', ['Drift check [DD-DEP-02]', 'Snapshot [DD-DEP-03]', 'Window check [DD-DEP-04]']], ['Promote', ['Promote [DD-DEP-07]', 'Re-plan per target', 'Environments [DD-D4]']]]},
  migrations: {label: gettext('Migrations'), groups: [
    ['Migration', ['New [DD-GIT-04]', 'Generate [DD-GIT-03]', 'Run pending']], ['Record', ['Applied record', 'Mirror check']], ['Drift', ['Drift check [DD-GIT-05]', 'Show drift']]]},
  move: {label: gettext('Move data'), groups: [
    ['Move', ['Import [DD-IO-01]', 'Export [DD-IO-02]', 'Transfer [DD-IO-03]']], ['Format', ['CSV', 'JSON', 'Excel', 'ODS', 'SQL']], ['Progress', ['Pause [DD-IO-04]', 'Resume', 'Cancel']],
    ['Mapping', ['Auto-map', 'Conversions', 'Skipped rows']], ['Preview', ['What will change [DD-IO-05]']]]},
  pipelines: {label: gettext('Pipelines'), groups: [
    ['Pipeline', ['Run [DD-ETL]', 'Stop']], ['Run', ['Settle unknown run [DD-ETL]', 'Run history [DD-ETL]', 'Lineage [DD-ETL]']],
    ['Schedule', ['Schedule [DD-D7]', 'Authorise per server [DD-D7]', 'Pause', 'Resume', 'Run once now', 'Revoke', 'Remove [DD-D7]']], ['Nodes', ['Add node', 'Mapping', 'Preview']]]},
  capture: {label: gettext('Change capture'), groups: [
    ['Capture', ['New capture [DD-D2]', 'Capture now [DD-CDC]']], ['Method', ['Compare snapshots [DD-CDC]', 'Follow the server']], ['Flow', ['Start [DD-D28]', 'Stop [DD-D28]', 'Settle unknown run']]]},
  replication: {label: gettext('Replication'), groups: [
    ['Topology', ['Read topology [DD-REP]', 'Lag history']], ['Events', ['Conflicts [DD-D20]', 'Failover plan']], ['Observe', ['Schedule observation', 'Pause', 'Resume']]]},
  environments: {label: gettext('Environments'), groups: [
    ['Path', ['Set path [DD-D4]', 'Tag connection', 'Order']], ['Rules', ['Safeguards [DD-D8]', 'Windows [DD-DEP-04]']]]},
});

// A sensible existing icon for a control, by what it does; the visual specification lists the icons still to draw.
const ICONS = [
  [/commit|save|seed/i, 'tib.save'], [/branch|switch|merge|tag|promote/i, 'tib.git_sync'], [/push|pull|remote|export|share/i, 'tib.export_data'], [/import|clone/i, 'tib.import_data'],
  [/transfer/i, 'tib.tab_transfer'], [/compare|diff|differences|conflict/i, 'tib.cmp_run'], [/plan|migration|generate|new|add/i, 'tib.make_plan'], [/history|log|record|receipt|lineage/i, 'tib.history'],
  [/run|deploy|capture|apply|resume/i, 'tib.run'], [/stop|pause|cancel|revoke|remove|discard/i, 'tib.stop'], [/schedule|window|freeze/i, 'tib.new_schedule'], [/check|drift|verify|validate|snapshot|safeguard/i, 'tib.checklist'],
  [/refresh|read/i, 'tib.refresh'], [/path|environment|tag|order|topology/i, 'tib.settings'],
];
export const iconFor = (label) => (ICONS.find(([re]) => re.test(label)) || [null, 'tib.settings'])[1];
export const splitLabel = (raw) => { const m = raw.match(/^(.*?)\s*\[([^\]]*)\]\s*$/); return m ? {label: m[1], req: m[2]} : {label: raw, req: ''}; };
