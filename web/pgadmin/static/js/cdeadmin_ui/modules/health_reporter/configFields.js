/////////////////////////////////////////////////////////////
//
// CDEadmin - Multi-engine Database Administration
//
// Copyright (C) 2013 - 2026, The pgAdmin Development Team
// This software is released under the PostgreSQL Licence
//
//////////////////////////////////////////////////////////////


import gettext from 'sources/gettext';

// The typed fields of each kind of object (docs/HEALTH_REPORTER.md 5.1). ``pick`` names the kind of object a value must refer to: ``one`` is a single choice,
// ``many`` a list of choices; ``call`` is a command name followed by its arguments (``name!arg1!arg2``). Attributes a kind has no field for stay as rows below the form,
// so nothing written in an imported file is lost. Time periods keep rows until the calendar editor is built.
const T = (name, label, extra = {}) => ({name, label, type: 'text', ...extra});
const N = (name, label, extra = {}) => ({name, label, type: 'number', ...extra});
const ONE = (name, label, pick, extra = {}) => ({name, label, type: 'one', pick, ...extra});
const MANY = (name, label, pick, extra = {}) => ({name, label, type: 'many', pick, ...extra});

const checking = () => [
  {name: 'check_command', label: gettext('Check command'), type: 'call', pick: 'command'},
  ONE('check_period', gettext('Check period'), 'timeperiod'),
  N('check_interval', gettext('Check every (minutes)')), N('retry_interval', gettext('Retry every (minutes)')), N('max_check_attempts', gettext('Attempts before a hard state')),
  ONE('notification_period', gettext('Notification period'), 'timeperiod'),
  MANY('contacts', gettext('Contacts'), 'contact'), MANY('contact_groups', gettext('Contact groups'), 'contactgroup'),
  N('notification_interval', gettext('Remind every (minutes; 0 for never)')), N('first_notification_delay', gettext('First notice after (minutes)')),
  T('notification_options', gettext('Notify for (letters)'), {help: gettext('Hosts: d down, u unreachable, r recovery, f flapping, s downtime. Services: w warning, u unknown, c critical, r recovery, f, s. n for none.')}),
];

export const FIELDS = () => ({
  host: [T('host_name', gettext('Host name'), {required: true}), T('alias', gettext('Alias')), T('address', gettext('Address')), MANY('parents', gettext('Parents'), 'host'),
    MANY('hostgroups', gettext('Host groups'), 'hostgroup'), MANY('use', gettext('Templates'), 'template'), ...checking()],
  service: [MANY('host_name', gettext('Hosts'), 'host'), MANY('hostgroup_name', gettext('Host groups'), 'hostgroup'), T('service_description', gettext('Description'), {required: true}),
    MANY('servicegroups', gettext('Service groups'), 'servicegroup'), MANY('use', gettext('Templates'), 'template'), ...checking()],
  hostgroup: [T('hostgroup_name', gettext('Name'), {required: true}), T('alias', gettext('Alias')), MANY('members', gettext('Members'), 'host')],
  servicegroup: [T('servicegroup_name', gettext('Name'), {required: true}), T('alias', gettext('Alias')),
    T('members', gettext('Members (host,service,host,service)'))],
  contact: [T('contact_name', gettext('Name'), {required: true}), T('alias', gettext('Alias')), T('email', gettext('E-mail')), MANY('contactgroups', gettext('Contact groups'), 'contactgroup'),
    ONE('host_notification_period', gettext('Host notification period'), 'timeperiod'), ONE('service_notification_period', gettext('Service notification period'), 'timeperiod'),
    T('host_notification_options', gettext('Host notices for (letters)')), T('service_notification_options', gettext('Service notices for (letters)')),
    MANY('host_notification_commands', gettext('Host notification commands'), 'command'), MANY('service_notification_commands', gettext('Service notification commands'), 'command'),
    T('_robin_user', gettext('Robin user id'), {help: gettext('Notices for this contact go to that user\'s tray.')})],
  contactgroup: [T('contactgroup_name', gettext('Name'), {required: true}), T('alias', gettext('Alias')), MANY('members', gettext('Members'), 'contact')],
  timeperiod: [T('timeperiod_name', gettext('Name'), {required: true}), T('alias', gettext('Alias')), MANY('exclude', gettext('Excludes'), 'timeperiod')],
  hostdependency: [MANY('host_name', gettext('Master hosts'), 'host'), MANY('hostgroup_name', gettext('Master host groups'), 'hostgroup'),
    MANY('dependent_host_name', gettext('Dependent hosts'), 'host'), MANY('dependent_hostgroup_name', gettext('Dependent host groups'), 'hostgroup'),
    T('execution_failure_criteria', gettext('Do not check when master is (letters)'), {help: gettext('o up, d down, u unreachable, p pending; n for never.')}),
    T('notification_failure_criteria', gettext('Do not notify when master is (letters)')), ONE('dependency_period', gettext('Dependency period'), 'timeperiod')],
  servicedependency: [MANY('host_name', gettext('Master hosts'), 'host'), MANY('hostgroup_name', gettext('Master host groups'), 'hostgroup'), T('service_description', gettext('Master services')),
    MANY('dependent_host_name', gettext('Dependent hosts'), 'host'), MANY('dependent_hostgroup_name', gettext('Dependent host groups'), 'hostgroup'), T('dependent_service_description', gettext('Dependent services')),
    T('execution_failure_criteria', gettext('Do not check when master is (letters)'), {help: gettext('o ok, w warning, u unknown, c critical, p pending; n for never.')}),
    T('notification_failure_criteria', gettext('Do not notify when master is (letters)')), ONE('dependency_period', gettext('Dependency period'), 'timeperiod')],
  hostescalation: [MANY('host_name', gettext('Hosts'), 'host'), MANY('hostgroup_name', gettext('Host groups'), 'hostgroup'), MANY('contacts', gettext('Contacts'), 'contact'),
    MANY('contact_groups', gettext('Contact groups'), 'contactgroup'), N('first_notification', gettext('From notice number')), N('last_notification', gettext('To notice number (0 for no end)')),
    N('notification_interval', gettext('Remind every (minutes)')), ONE('escalation_period', gettext('Escalation period'), 'timeperiod'), T('escalation_options', gettext('For (letters: d, u, r)'))],
  serviceescalation: [MANY('host_name', gettext('Hosts'), 'host'), MANY('hostgroup_name', gettext('Host groups'), 'hostgroup'), T('service_description', gettext('Services')),
    MANY('contacts', gettext('Contacts'), 'contact'), MANY('contact_groups', gettext('Contact groups'), 'contactgroup'), N('first_notification', gettext('From notice number')),
    N('last_notification', gettext('To notice number (0 for no end)')), N('notification_interval', gettext('Remind every (minutes)')), ONE('escalation_period', gettext('Escalation period'), 'timeperiod'),
    T('escalation_options', gettext('For (letters: w, u, c, r)'))],
  command: [T('command_name', gettext('Name'), {required: true}), T('command_line', gettext('Command line'), {wide: true})],
});

/** Fields of a kind; a template has the fields of its kind with a name in place of the identifying name. */
export function fieldsFor(kind, template) {
  const all = FIELDS()[kind] || [];
  return template ? [T('name', gettext('Template name'), {required: true}), ...all.filter((f) => !['host_name', 'service_description', 'contact_name', 'hostgroup_name', 'servicegroup_name', 'contactgroup_name', 'command_name', 'timeperiod_name'].includes(f.name))] : all;
}

export const splitList = (text) => String(text || '').split(',').map((s) => s.trim()).filter(Boolean);
export const joinList = (items) => items.join(',');
export const splitCall = (text) => { const [name, ...rest] = String(text || '').split('!'); return [name, rest.join('!')]; };
export const joinCall = (name, args) => (name ? (args ? `${name}!${args}` : name) : '');
