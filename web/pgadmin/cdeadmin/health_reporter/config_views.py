##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The configuration the engine holds, for the Configure surface (docs/HEALTH_REPORTER.md 5.1, HR-NAG-CFG-01 to 04, CFG-15, HR-NAG-VIEW-07).

Pure functions over the definitions and what resolving them says; the routes keep and change the definitions. A change is refused when it adds an error
the configuration did not have before (a plain-language list is returned), so a form cannot leave the engine with something it cannot read.
"""

from __future__ import annotations

import json
import os

from . import model, nagios_resolve

TYPES = ('host', 'service', 'hostgroup', 'servicegroup', 'contact', 'contactgroup', 'timeperiod', 'command', 'servicedependency', 'hostdependency',
         'serviceescalation', 'hostescalation')
ERROR = 'error'


def label_of(definition):
    attrs = definition.attrs
    if definition.type == 'service':
        where = attrs.get('host_name') or attrs.get('hostgroup_name') or ''
        return '%s / %s' % (where, attrs.get('service_description', '')) if attrs.get('service_description') else (attrs.get('name') or '')
    field = nagios_resolve.NAME_ATTRIBUTE.get(definition.type)
    return attrs.get(field) or attrs.get('name') or ''


def finding_dict(finding):
    return {'severity': finding.severity, 'code': finding.code, 'message': finding.message, 'file': finding.file, 'line': finding.line, 'object': finding.object}


def all_findings(definitions, options=None):
    resolved = nagios_resolve.resolve(definitions)
    built = model.build(resolved, options or {})
    return resolved, list(resolved.findings) + list(built.findings)


def counts(definitions):
    found = {kind: 0 for kind in TYPES}
    templates = 0
    for definition in definitions:
        if definition.is_template:
            templates += 1
        elif definition.type in found:
            found[definition.type] += 1
    return {'by_type': found, 'templates': templates, 'total': len(definitions)}


def rows(definitions, kind=None, templates=False):
    out = []
    for index, definition in enumerate(definitions):
        if (kind and definition.type != kind) or definition.is_template != bool(templates):
            continue
        out.append({'index': index, 'type': definition.type, 'label': label_of(definition), 'name': definition.attrs.get('name', ''), 'uses': definition.attrs.get('use', ''),
                    'address': definition.attrs.get('address', ''), 'command': definition.attrs.get('check_command', ''), 'file': definition.file or '', 'line': definition.line or 0})
    return out


def describe(definitions, resolved, index):
    """One object: what is written on it, what it ends up with after templates, and where each value came from."""
    if not 0 <= index < len(definitions):
        return None
    definition = definitions[index]
    found = next((o for o in resolved.objects if o.definition is definition), None)
    return {'index': index, 'type': definition.type, 'label': label_of(definition), 'template': definition.is_template, 'attrs': dict(definition.attrs),
            'effective': dict(found.attrs) if found else {}, 'sources': dict(found.sources) if found else {}, 'templates': list(found.templates) if found else [],
            'file': definition.file or '', 'line': definition.line or 0}


def clean_attrs(attrs):
    """Names and values as text, without blank values or line breaks (a value cannot hold a newline in a Nagios file)."""
    out = {}
    for name, value in (attrs or {}).items():
        name = str(name).strip()
        text = str(value).replace('\r', ' ').replace('\n', ' ').strip()
        if name and text != '' and ' ' not in name and '{' not in name and '}' not in name:
            out[name] = text
    return out


def new_errors(before, after):
    """Errors in ``after`` that ``before`` did not have."""
    seen = {(f.code, f.message) for f in before if f.severity == ERROR}
    return [f for f in after if f.severity == ERROR and (f.code, f.message) not in seen]


# The options the engine reads today (model.build), and what each must be. Everything else is shown, with its fate from the table in section 5.11, and kept as it is.
IN_EFFECT = {'interval_length': ('number', 1, 3600), 'enable_flap_detection': ('flag', 0, 1), 'max_service_check_spread': ('number', 1, 1440),
             'service_check_timeout': ('number', 1, 3600), 'host_check_timeout': ('number', 1, 3600), 'low_service_flap_threshold': ('number', 0, 100),
             'high_service_flap_threshold': ('number', 0, 100), 'low_host_flap_threshold': ('number', 0, 100), 'high_host_flap_threshold': ('number', 0, 100)}


def catalogue():
    with open(os.path.join(os.path.dirname(__file__), 'main_options.json'), encoding='utf-8') as handle:
        return json.load(handle)


def options_view(main):
    """Every main-configuration option with its fate, what is set, and whether the engine reads it. Options in the file that the table does not know are listed last."""
    set_values = {}
    for name, value, _line in (main.options if main else []):
        set_values.setdefault(name, []).append(value)
    known = set()
    out = []
    for row in catalogue():
        known.add(row['name'])
        values = set_values.get(row['name'], [])
        out.append({**row, 'value': values[-1] if values else None, 'repeats': len(values) > 1, 'in_effect': row['name'] in IN_EFFECT, 'editable': row['name'] in IN_EFFECT,
                    'kind': IN_EFFECT[row['name']][0] if row['name'] in IN_EFFECT else None})
    for name, values in set_values.items():
        if name not in known:
            out.append({'name': name, 'default': '', 'disposition': 'Unknown', 'field': '', 'note': 'Not in the table of main-configuration options; kept as written.',
                        'value': values[-1], 'repeats': len(values) > 1, 'in_effect': False, 'editable': False, 'kind': None})
    return out


def check_option(name, value):
    """The cleaned value, or ``(None, why)``."""
    rule = IN_EFFECT.get(name)
    if rule is None:
        return None, 'The engine does not use %s yet, so it cannot be changed here.' % name
    text = str(value).strip()
    try:
        number = float(text)
    except ValueError:
        return None, '%s is a number.' % name
    if not rule[1] <= number <= rule[2]:
        return None, '%s must be between %g and %g.' % (name, rule[1], rule[2])
    if rule[0] == 'flag' and number not in (0, 1):
        return None, '%s is 0 or 1.' % name
    return ('%d' % number if number == int(number) else '%g' % number), None


def names(definitions):
    """The names that other objects can point at, for pick-lists: ``{'host': [...], 'command': [...], 'template:host': [...]}``."""
    out = {}
    for definition in definitions:
        if definition.is_template:
            if definition.attrs.get('name'):
                out.setdefault('template:%s' % definition.type, []).append(definition.attrs['name'])
            continue
        field = nagios_resolve.NAME_ATTRIBUTE.get(definition.type)
        if field and definition.attrs.get(field):
            out.setdefault(definition.type, []).append(definition.attrs[field])
    return {kind: sorted(set(values)) for kind, values in out.items()}


def period_problem(kind, attrs):
    """Why a time period's ranges cannot be kept, or None. Weekday and YYYY-MM-DD rules must be ``HH:MM-HH:MM`` lists that end after they start."""
    if kind != 'timeperiod':
        return None
    for name, value in attrs.items():
        if name in model.WEEKDAYS or model.DATE.match(name):
            parts = [p for p in str(value).split(',') if p.strip()]
            if any(len(model._ranges(p)) != 1 for p in parts):
                return 'The ranges of %s must be like 09:00-17:00, each ending after it starts and by 24:00.' % name
    return None
