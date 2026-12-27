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
