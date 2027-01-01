/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////

// The Health Reporter icon bar and menus (docs/visual-specification/health-reporter.md, Status): Home, the Status tab (lists, views, filters), Handle, Detail and View.
// Only controls that carry a written requirement id are built here; a control for something that cannot be done yet (the status map, attachments) is shown disabled with its reason, never hidden and never pretending.

import gettext from 'sources/gettext';
import {makeRibbonKit} from '../shared/ribbonKit';

export const HEALTH_APPLICATION = 'health-reporter';
export const HEALTH_HANDLERS = Object.freeze(['home', 'view', 'refresh', 'toggleUnhandled', 'toggleSoft', 'toggleLeftDrawer', 'run']);

const WAIT_SELECT = gettext('Choose a host or service in a list first');

export function buildHealthTiB({pfx, state: s, available, handlers: h}) {
  const {actions, reg, cmd, wait, group, groupLarge} = makeRibbonKit({pfx, application: HEALTH_APPLICATION, available, run: h.run});

  const home = reg('home', 'tib.home', gettext('Home'), () => h.home(), gettext('Go to the Home of Health Reporter'));
  const refresh = reg('refresh', 'tib.refresh', gettext('Refresh'), () => h.refresh(), gettext('Read the states again'));
  const left = reg('view.left', 'tib.pane_primary', gettext('Navigator'), () => h.toggleLeftDrawer(), gettext('Show or hide the Monitor Navigator'));
  const go = (id, icon, text, hint) => reg(`go.${id}`, icon, text, () => h.view(id), hint);
  const problems = go('problems', 'tib.problems', gettext('Problems'), gettext('Hosts and services that are not well, worst first'));
  const hosts = go('hosts', 'tib.hosts', gettext('Hosts'), gettext('Every host with its state'));
  const services = go('services', 'tib.services', gettext('Services'), gettext('Every service with its state'));
  const tactical = go('tactical', 'tib.tactical_overview', gettext('Tactical overview'), gettext('The totals: what is up, down, unreachable, warning and critical'));
  const groups = go('groups', 'tib.groups', gettext('Groups'), gettext('Host groups and service groups with their worst state'));
  const outages = go('outages', 'tib.outages', gettext('Outages'), gettext('Hosts that are down and hide others behind them'));
  const mapView = wait('go.map', 'tib.status_map', gettext('Status map'), gettext('Waits for the status map (HR-NAG-VIEW-04), drawn by the shared diagram libraries'));
  const unhandled = reg('filter.unhandled', 'tib.unhandled', gettext('Unhandled'), () => h.toggleUnhandled(), gettext('Show only problems nobody has handled (HR-D24); nothing can be handled yet, so this equals all problems'));
  const soft = reg('filter.soft', 'tib.soft_states', gettext('Soft states'), () => h.toggleSoft(), gettext('Show only problems that are still being re-checked (soft states)'));

  const acknowledge = cmd('act.ack', 'tib.acknowledge', gettext('Acknowledge'), 'health.ack', gettext('Say that a person knows about this problem (HR-NAG-CTL-02)'), gettext('Choose a host or service that has a problem first'));
  const downtime = cmd('act.downtime', 'tib.downtime', gettext('Downtime'), 'health.downtime', gettext('Schedule fixed downtime for the host or service chosen (HR-NAG-CTL-01)'), WAIT_SELECT);
  const checkNow = cmd('act.check', 'tib.check_now', gettext('Check now'), 'health.check', gettext('Ask the engine to check the host or service chosen as soon as it can (HR-NAG-CTL-04)'), WAIT_SELECT);
  const comment = cmd('act.comment', 'tib.comment', gettext('Comment'), 'health.comment', gettext('Write a comment on the host or service chosen (HR-NAG-CTL-03)'), WAIT_SELECT);
  const photo = cmd('att.photo', 'tib.photo', gettext('Photo'), 'health.photo', gettext('Attach a photo to the host or service chosen (HR-ATT-01)'), WAIT_SELECT);
  const document = cmd('att.document', 'tib.document', gettext('Document'), 'health.document', gettext('Attach a document or a link to the host or service chosen (HR-ATT-02)'), WAIT_SELECT);

  const hostDetail = cmd('detail.host', 'tib.host_detail', gettext('Host detail'), 'health.detail', gettext('Show the host or service chosen: its state, how it is checked and its recent results'), WAIT_SELECT);
  const stateHistory = cmd('detail.history', 'tib.state_history', gettext('State history'), 'health.detail', gettext('Show the recent results and state changes of the object chosen'), WAIT_SELECT);

  const choose = cmd('imp.choose', 'tib.choose_files', gettext('Choose files'), 'health.import.choose', gettext('Type the path of the main Nagios configuration file'), gettext('Open Import and export first'));
  const reread = cmd('imp.reread', 'tib.re_read', gettext('Re-read'), 'health.import.preview', gettext('Read the file again as a preview; nothing is kept'), gettext('Open Import and export first'));
  const importNow = cmd('imp.apply', 'tib.import', gettext('Import'), 'health.import.apply', gettext('Keep the configuration read; it replaces the one Studio holds'), gettext('Preview a file first'));
  const checkConfig = cmd('imp.check', 'tib.check_config', gettext('Check config'), 'health.import.preview', gettext('Read the file and report what is wrong or not taken; nothing is kept'), gettext('Open Import and export first'));
  const mapMacros = wait('imp.macros', 'tib.map_macros', gettext('Map macros'), gettext('Waits for resource macro import as protected values (HR-NAG-IMP-02); their values are not held, so never written'));
  const exportNow = cmd('exp.export', 'tib.export', gettext('Export'), 'health.export', gettext('Download the configuration Studio holds as Nagios files'), gettext('Open Import and export first'));
  const exportState = wait('exp.state', 'tib.export_state', gettext('Export state'), gettext('Waits for state retention export (HR-NAG-IMP-04)'));
  const importTab = {id: `${pfx}.tab.import`, label: gettext('Import'), groups: [group('import', gettext('Import'), [choose, reread, importNow]), group('check', gettext('Check'), [checkConfig]), group('options', gettext('Options'), [mapMacros])]};
  const exportTab = {id: `${pfx}.tab.export`, label: gettext('Export'), groups: [group('export', gettext('Export'), [exportNow]), group('state', gettext('State'), [exportState])]};
  const add = (kind, icon, text) => cmd(`cfg.add.${kind}`, icon, text, `health.cfg.add.${kind}`, `${gettext('Add')} ${text.toLowerCase()}`, gettext('You need the permission to edit the configuration, and the Configure screen open'));
  const addHost = add('host', 'tib.host', gettext('Host'));
  const addService = add('service', 'tib.service', gettext('Service'));
  const addHostGroup = add('hostgroup', 'tib.host_group', gettext('Host group'));
  const addServiceGroup = add('servicegroup', 'tib.service_group', gettext('Service group'));
  const addTemplate = add('template', 'tib.template', gettext('Template'));
  const cfgEdit = cmd('cfg.edit', 'tib.record_edit', gettext('Edit'), 'health.cfg.edit', gettext('Edit the object chosen in the list'), gettext('Choose an object in the list first'));
  const cfgCheck = cmd('cfg.check', 'tib.check_config', gettext('Check config'), 'health.cfg.check', gettext('Check the whole configuration and list what is wrong or not taken (HR-NAG-CFG-15)'), gettext('Open Configure first'));
  const openConfigure = go('configure', 'tib.configuration_viewer', gettext('Configure'), gettext('Hosts, services, groups and the rest of the configuration, with what each ends up with after templates'));
  const configureTab = {id: `${pfx}.tab.configure`, label: gettext('Objects'), groups: [group('add', gettext('Add'), [addHost, addService, addHostGroup, addServiceGroup, addTemplate]), group('edit', gettext('Edit'), [cfgEdit]), group('check', gettext('Check'), [cfgCheck])]};
  const openNotifications = go('notifications', 'tib.notification_log', gettext('Notifications'), gettext('Who the engine decided to tell about a change, and who it kept quiet and why (only the tray is built)'));
  const openSettings = go('settings', 'tib.engine_settings', gettext('Engine settings'), gettext('The main-configuration options of Nagios Core and what Studio does with each (HR-NAG-CFG-14)'));
  const openControl = go('control', 'tib.control_panel', gettext('Control panel'), gettext('Switch checks, notifications or flap detection off for everything, and see what differs (HR-NAG-CTL-04)'));
  const openEngine = go('engine', 'tib.process_info', gettext('Engine'), gettext('Is the engine running, how much it checks, what is due next, and every comment and downtime (HR-NAG-VIEW-06)'));
  const openReports = go('reports', 'tib.alert_history', gettext('Reports'), gettext('Availability, alert history, alert summary and the event log over a period (HR-NAG-REP)'));
  const openContainment = go('containment', 'tib.hierarchy', gettext('Containment'), gettext('The estate by site, rack and the levels you name, with the worst state below each place (HR-ORG)'));
  const openImport = go('import', 'tib.import', gettext('Import and export'), gettext('Bring a Nagios configuration in and write one back out'));

  const ribbonTabs = [
    {id: `${pfx}.tab.home`, label: gettext('Home'), groups: [groupLarge('start', gettext('Start'), [problems, hosts, services, openNotifications, openConfigure, openSettings, openControl, openEngine, openReports, openContainment, openImport]), group('refresh', gettext('Refresh'), [refresh])]},
    {id: `${pfx}.tab.status`, label: gettext('Status'), groups: [
      group('lists', gettext('Lists'), [problems, hosts, services, tactical]),
      group('views', gettext('Views'), [groups, outages, mapView]),
      group('filter', gettext('Filter'), [unhandled, soft])]},
    ...(s.view === 'import' ? [importTab, exportTab] : []),
    ...(s.view === 'configure' ? [configureTab] : []),
    {id: `${pfx}.tab.handle`, label: gettext('Handle'), groups: [
      group('act', gettext('Act'), [acknowledge, downtime, checkNow, comment]),
      group('attach', gettext('Attach'), [photo, document])]},
    {id: `${pfx}.tab.detail`, label: gettext('Detail'), groups: [group('item', gettext('Item'), [hostDetail]), group('history', gettext('History'), [stateHistory])]},
    {id: `${pfx}.tab.view`, label: gettext('View'), groups: [groupLarge('go', gettext('Go to'), [home, tactical, hosts]), group('drawers', gettext('Drawers'), [left])]},
  ];
  return {actions, ribbonTabs, ids: {openContainment, openReports, openEngine, openControl, openSettings, openNotifications, openConfigure, openImport, home, refresh, left, problems, hosts, services, tactical, groups, outages, unhandled, soft, hostDetail}, state: s};
}

export function buildHealthMenus(pfx, ids, available) {
  const {item} = makeRibbonKit({pfx: '', application: HEALTH_APPLICATION, available, run: () => {}});
  return [
    {name: 'health-status', label: gettext('Status'), index: 10, items: [item(ids.tactical, gettext('Tactical overview'), 'tib.tactical_overview', 10), item(ids.problems, gettext('Problems'), 'tib.problems', 20),
      item(ids.hosts, gettext('Hosts'), 'tib.hosts', 30), item(ids.services, gettext('Services'), 'tib.services', 40), item(ids.groups, gettext('Groups'), 'tib.groups', 50), item(ids.outages, gettext('Outages'), 'tib.outages', 60), item(ids.openNotifications, gettext('Notifications'), 'tib.notification_log', 64), item(ids.openContainment, gettext('Containment'), 'tib.hierarchy', 55), item(ids.openReports, gettext('Reports'), 'tib.alert_history', 69), item(ids.openEngine, gettext('Engine'), 'tib.process_info', 68), item(ids.openControl, gettext('Control panel'), 'tib.control_panel', 67), item(ids.openSettings, gettext('Engine settings'), 'tib.engine_settings', 66), item(ids.openConfigure, gettext('Configure'), 'tib.configuration_viewer', 65), item(ids.openImport, gettext('Import and export'), 'tib.import', 70)]},
    {name: 'health-view', label: gettext('View'), index: 20, items: [item(ids.home, gettext('Home'), 'tib.home', 10), item(ids.left, gettext('Navigator'), 'tib.pane_primary', 20), item(ids.refresh, gettext('Refresh'), 'tib.refresh', 30)]},
  ];
}
