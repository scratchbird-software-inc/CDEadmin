##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the engine schedules, built from the resolved configuration: checks, commands, time periods and dependencies.

Anything the engine does not act on yet is said in ``findings`` rather than silently ignored.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field

from .nagios_parse import WARNING, Finding, split_command_call
from .nagios_resolve import ResolveResult

WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _names(value):
    return [part.strip() for part in (value or '').split(',') if part.strip()]


@dataclass
class TimePeriod:
    name: str
    days: dict = field(default_factory=dict)          # weekday name or 'YYYY-MM-DD' -> [(from minute, to minute)]
    exclude: tuple = ()


def _ranges(text):
    found = []
    for part in text.split(','):
        match = re.fullmatch(r'\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*', part)
        if match:
            a, b, c, d = (int(v) for v in match.groups())
            if a * 60 + b < c * 60 + d <= 1440:
                found.append((a * 60 + b, c * 60 + d))
    return found


def in_period(periods, name, when: float, seen=()) -> bool:
    """Whether ``when`` (seconds since 1970, read in this machine's time zone) is inside the period. No period means always."""
    period = periods.get(name)
    if period is None:
        return True
    moment = datetime.datetime.fromtimestamp(when)
    minute = moment.hour * 60 + moment.minute
    ranges = period.days.get(moment.date().isoformat())
    if ranges is None:
        ranges = period.days.get(WEEKDAYS[moment.weekday()], [])
    if not any(start <= minute < end for start, end in ranges):
        return False
    return not any(other in periods and other not in seen and in_period(periods, other, when, seen + (name,)) for other in period.exclude)


def next_in_period(periods, name, when: float, horizon_days: int = 14):
    """The first minute at or after ``when`` inside the period, or None within the horizon."""
    if in_period(periods, name, when):
        return when
    moment = (int(when) // 60 + 1) * 60
    for _ in range(horizon_days * 1440):
        if in_period(periods, name, moment):
            return float(moment)
        moment += 60
    return None


@dataclass
class Check:
    key: str                       # 'host:NAME' or 'service:HOST/DESCRIPTION'
    kind: str                      # 'host' or 'service'
    host: str
    description: str
    command: str
    args: list
    interval: float                # seconds
    retry: float
    max_attempts: int
    period: str
    active: bool
    flap_detection: bool
    low_flap: float
    high_flap: float
    custom: dict
    defined_in: str
    address: str = ''
    alias: str = ''
    parents: tuple = ()
    timeout: float = 60.0
    contacts: tuple = ()               # who is told, groups already opened out
    notify_options: str = ''           # letters from notification_options; empty means every kind the contact takes
    notify_interval: float = 1800.0    # seconds between reminders; 0 for none
    notify_delay: float = 0.0          # seconds a problem must last before the first notice
    notify_period: str = ''
    notify_on: bool = True
    handler: str = ''                  # event_handler command name (HR-NAG-CTL-04); runs only when command execution is on (HR-D9)
    handler_args: list = field(default_factory=list)
    handler_on: bool = True


@dataclass
class Contact:
    name: str
    alias: str = ''
    email: str = ''
    host_options: str = ''
    service_options: str = ''
    host_period: str = ''
    service_period: str = ''
    host_commands: tuple = ()
    service_commands: tuple = ()
    enabled: bool = True
    user: str = ''                     # the Studio user the contact is tied to (custom variable _ROBIN_USER)


@dataclass
class Escalation:
    contacts: tuple
    first: int = 1
    last: int = 0                      # 0: for as long as the problem lasts
    interval: float | None = None      # seconds; None keeps the object's own
    period: str = ''
    options: str = ''


@dataclass
class Configuration:
    checks: dict = field(default_factory=dict)
    commands: dict = field(default_factory=dict)          # name -> (command line, where defined)
    periods: dict = field(default_factory=dict)
    dependencies: dict = field(default_factory=dict)      # dependent key -> [(master key, execution failure letters)]
    findings: list = field(default_factory=list)
    spread: float = 1800.0
    contacts: dict = field(default_factory=dict)
    escalations: dict = field(default_factory=dict)      # check key -> [Escalation]
    contact_groups: dict = field(default_factory=dict)   # name -> contact names, nested groups opened out


STATE_LETTERS = {'o': ('OK', 'UP'), 'w': ('WARNING',), 'u': ('UNKNOWN', 'UNREACHABLE'), 'c': ('CRITICAL',), 'd': ('DOWN',)}


def _letters(value):
    """Notification option letters as written (``d,u,r`` or ``w c r``), as one string; ``n`` alone means none."""
    return ''.join(sorted(set(ch for ch in str(value or '').lower() if ch.isalpha())))


def _number(attrs, names, default):
    for name in names:
        if attrs.get(name) not in (None, ''):
            try:
                return float(attrs[name])
            except ValueError:
                return default
    return default


def _custom(attrs):
    return {key[1:].upper(): value for key, value in attrs.items() if key.startswith('_')}


def build(resolved: ResolveResult, options: dict | None = None) -> Configuration:
    options = options or {}
    config = Configuration()

    def option(name, default):
        try:
            return float(options.get(name, default))
        except (TypeError, ValueError):
            return float(default)

    unit = option('interval_length', 60)
    flap_on = option('enable_flap_detection', 1) != 0
    config.spread = option('max_service_check_spread', 30) * 60

    def warn(code, message, obj=None):
        definition = obj.definition if obj else None
        config.findings.append(Finding(WARNING, code, message, definition and definition.file, definition and definition.line,
                                       obj and obj.name))

    def where(obj):
        return '%s:%s' % (obj.definition.file or '?', obj.definition.line or 0)

    for obj in resolved.of_type('command'):
        if obj.name and obj.attrs.get('command_line'):
            config.commands[obj.name] = (obj.attrs['command_line'], where(obj))

    for obj in resolved.of_type('timeperiod'):
        period = TimePeriod(obj.name, exclude=tuple(_names(obj.attrs.get('exclude'))))
        for key, value in obj.attrs.items():
            if key in WEEKDAYS or DATE.match(key):
                period.days[key] = _ranges(value)
            elif key not in ('timeperiod_name', 'alias', 'exclude'):
                warn('period-exception-not-applied',
                     'The time period "%s" has the date rule "%s", which the engine does not apply yet.' % (obj.name, key), obj)
        config.periods[obj.name] = period

    for obj in resolved.of_type('contact'):
        a = obj.attrs
        config.contacts[obj.name] = Contact(
            obj.name, a.get('alias', obj.name), a.get('email', ''), _letters(a.get('host_notification_options')), _letters(a.get('service_notification_options')),
            a.get('host_notification_period', ''), a.get('service_notification_period', ''), tuple(_names(a.get('host_notification_commands'))),
            tuple(_names(a.get('service_notification_commands'))), _number(a, ('host_notifications_enabled', 'service_notifications_enabled'), 1) != 0,
            str(a.get('_robin_user', '')).strip())
    direct, nested = {}, {}
    for obj in resolved.of_type('contactgroup'):
        direct[obj.name] = set(_names(obj.attrs.get('members')))
        nested[obj.name] = set(_names(obj.attrs.get('contactgroup_members')))
    for obj in resolved.of_type('contact'):
        for group in _names(obj.attrs.get('contactgroups')):
            direct.setdefault(group, set()).add(obj.name)

    def open_group(name, seen=()):
        if name in seen:
            return set()
        found = set(direct.get(name, ()))
        for inner in nested.get(name, ()):
            found |= open_group(inner, seen + (name,))
        return found
    for name in set(direct) | set(nested):
        config.contact_groups[name] = sorted(c for c in open_group(name) if c in config.contacts)

    def contacts_of(attrs):
        names = [c for c in _names(attrs.get('contacts')) if c in config.contacts]
        for group in _names(attrs.get('contact_groups')):
            names.extend(config.contact_groups.get(group, ()))
        return tuple(dict.fromkeys(names))

    def check(kind, obj, host, description, extra):
        attrs = obj.attrs
        name, args = split_command_call(attrs.get('check_command', ''))
        handler, handler_args = split_command_call(attrs.get('event_handler', ''))
        attempts = _number(attrs, ('max_check_attempts',), 0)
        if attempts < 1:
            warn('no-max-attempts', 'The %s "%s" has no max_check_attempts; 3 is used.' % (kind, obj.name), obj)
            attempts = 3
        timeout = option('%s_check_timeout' % kind, 30 if kind == 'host' else 60)
        low = _number(attrs, ('low_flap_threshold',), option('low_%s_flap_threshold' % kind, 20))
        high = _number(attrs, ('high_flap_threshold',), option('high_%s_flap_threshold' % kind, 30))
        key = 'host:%s' % host if kind == 'host' else 'service:%s/%s' % (host, description)
        config.checks[key] = Check(
            key, kind, host, description, name, args,
            _number(attrs, ('check_interval', 'normal_check_interval'), 5) * unit,
            max(1.0, _number(attrs, ('retry_interval', 'retry_check_interval'), 1) * unit), int(attempts), attrs.get('check_period', ''),
            _number(attrs, ('active_checks_enabled',), 1) != 0, flap_on and _number(attrs, ('flap_detection_enabled',), 1) != 0,
            low or 20.0, high or 30.0, _custom(attrs), where(obj), timeout=timeout, contacts=contacts_of(attrs),
            notify_options=_letters(attrs.get('notification_options')), notify_interval=_number(attrs, ('notification_interval',), 30) * unit,
            notify_delay=_number(attrs, ('first_notification_delay',), 0) * unit, notify_period=attrs.get('notification_period', ''),
            notify_on=_number(attrs, ('notifications_enabled',), 1) != 0, handler=handler, handler_args=handler_args,
            handler_on=_number(attrs, ('event_handler_enabled',), 1) != 0, **extra)

    hosts = {obj.name: obj for obj in resolved.of_type('host') if obj.name}
    for name, obj in hosts.items():
        check('host', obj, name, '', {'address': obj.attrs.get('address', name), 'alias': obj.attrs.get('alias', name),
                                      'parents': tuple(p for p in _names(obj.attrs.get('parents')) if p in hosts)})

    groups = {}
    for obj in resolved.of_type('hostgroup'):
        groups[obj.name] = set(_names(obj.attrs.get('members')))
        if '*' in groups[obj.name]:
            groups[obj.name] = set(hosts)
    for name, obj in hosts.items():
        for group in _names(obj.attrs.get('hostgroups')):
            groups.setdefault(group, set()).add(name)

    def host_list(attrs, host_key='host_name', group_key='hostgroup_name'):
        wanted, refused = [], set()
        for item in _names(attrs.get(host_key)):
            if item == '*':
                wanted.extend(hosts)
            elif item.startswith('!'):
                refused.add(item[1:])
            else:
                wanted.append(item)
        for item in _names(attrs.get(group_key)):
            members = sorted(groups.get(item.lstrip('!'), ()))
            refused.update(members) if item.startswith('!') else wanted.extend(members)
        return [h for h in dict.fromkeys(wanted) if h in hosts and h not in refused]

    for obj in resolved.of_type('service'):
        description = obj.attrs.get('service_description', '').strip()
        if not description:
            continue
        for host in host_list(obj.attrs):
            parent = hosts[host].attrs
            check('service', obj, host, description, {'address': parent.get('address', host), 'alias': parent.get('alias', host)})

    for kind in ('host', 'service'):
        for obj in resolved.of_type('%sdependency' % kind):
            letters = set(_names((obj.attrs.get('execution_failure_criteria') or '').replace(' ', ',')))
            if not letters or letters == {'n'}:
                continue
            for master_host in host_list(obj.attrs):
                for dependent_host in host_list(obj.attrs, 'dependent_host_name', 'dependent_hostgroup_name') or [master_host]:
                    if kind == 'host':
                        pairs = [('host:%s' % master_host, 'host:%s' % dependent_host)]
                    else:
                        pairs = [('service:%s/%s' % (master_host, master), 'service:%s/%s' % (dependent_host, dependent))
                                 for master in _names(obj.attrs.get('service_description'))
                                 for dependent in _names(obj.attrs.get('dependent_service_description'))]
                    for master, dependent in pairs:
                        config.dependencies.setdefault(dependent, []).append((master, frozenset(letters)))

    for kind in ('host', 'service'):
        for obj in resolved.of_type('%sescalation' % kind):
            a = obj.attrs
            who = contacts_of(a)
            if not who:
                warn('escalation-without-contacts', 'The %s escalation at %s names no contact that exists, so it escalates to nobody.' % (kind, where(obj)), obj)
                continue
            interval = _number(a, ('notification_interval',), -1)
            made = Escalation(who, max(1, int(_number(a, ('first_notification',), 1))), max(0, int(_number(a, ('last_notification',), 0))),
                              None if interval < 0 else interval * unit, a.get('escalation_period', ''), _letters(a.get('escalation_options')))
            for host in host_list(a):
                if kind == 'host':
                    config.escalations.setdefault('host:%s' % host, []).append(made)
                else:
                    for description in _names(a.get('service_description')):
                        config.escalations.setdefault('service:%s/%s' % (host, description), []).append(made)
    return config


def macros(check: Check, state, host_check: Check | None, host_state_value, resources: dict) -> dict:
    """The macros a check command may use. ``resources`` are the $USERn$ values."""
    found = {'HOSTNAME': check.host, 'HOSTADDRESS': check.address, 'HOSTALIAS': check.alias, 'HOSTSTATE': host_state_value or 'UP'}
    if check.kind == 'service':
        found.update(SERVICEDESC=check.description, SERVICESTATE=state.state or 'OK', SERVICESTATETYPE=state.state_type,
                     SERVICEATTEMPT=str(state.attempt))
    else:
        found.update(HOSTSTATETYPE=state.state_type, HOSTATTEMPT=str(state.attempt))
    prefix = '_HOST' if check.kind == 'host' else '_SERVICE'
    found.update({prefix + key: value for key, value in check.custom.items()})
    if host_check is not None and check.kind == 'service':
        found.update({'_HOST' + key: value for key, value in host_check.custom.items()})
    found.update({'ARG%d' % (index + 1): value for index, value in enumerate(check.args)})
    found.update(resources)
    return found
