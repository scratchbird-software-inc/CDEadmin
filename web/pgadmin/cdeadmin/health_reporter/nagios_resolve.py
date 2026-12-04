##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Templates, inheritance and the configuration check (HR-NAG-CFG-09, 15).

Takes the definitions read by ``nagios_parse`` and returns the objects as they
would be used: templates applied, every inherited value tagged with the
template it came from (so a form can show "inherited from ..."), and a list of
plain-language findings about what is wrong or missing.

Inheritance as implemented (to verify against the public documentation, see
docs/VERIFY_CHECKLIST.md V-HR-05): an object takes its own values first; for
the templates in ``use``, the first listed has priority and a later one only
fills what is still missing; ``name``, ``use`` and ``register`` are never
inherited; a value starting with ``+`` is added to the inherited list instead
of replacing it; the value ``null`` cancels an inherited value; a definition
with ``register 0`` is a template and is not an object.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .nagios_parse import (
    ERROR, OBJECT_TYPES, WARNING, Definition, Finding, split_command_call,
)

NOT_INHERITED = ('name', 'use', 'register')

# The attribute that names each kind of object (services need two).
NAME_ATTRIBUTE = {
    'host': 'host_name', 'hostgroup': 'hostgroup_name',
    'contact': 'contact_name', 'contactgroup': 'contactgroup_name',
    'timeperiod': 'timeperiod_name', 'command': 'command_name',
    'servicegroup': 'servicegroup_name',
}

_PERIODS = ('check_period', 'notification_period', 'host_notification_period',
            'service_notification_period', 'escalation_period',
            'dependency_period')

# type -> attribute -> (kind it must refer to, is a command call)
REFERENCES = {
    'host': {
        'parents': 'host', 'hostgroups': 'hostgroup', 'contacts': 'contact',
        'contact_groups': 'contactgroup', 'check_command': 'command',
        'event_handler': 'command', 'check_period': 'timeperiod',
        'notification_period': 'timeperiod',
    },
    'service': {
        'host_name': 'host', 'hostgroup_name': 'hostgroup',
        'servicegroups': 'servicegroup', 'contacts': 'contact',
        'contact_groups': 'contactgroup', 'check_command': 'command',
        'event_handler': 'command', 'check_period': 'timeperiod',
        'notification_period': 'timeperiod',
    },
    'hostgroup': {'members': 'host', 'hostgroup_members': 'hostgroup'},
    'servicegroup': {'servicegroup_members': 'servicegroup'},
    'contactgroup': {'members': 'contact',
                     'contactgroup_members': 'contactgroup'},
    'contact': {
        'contactgroups': 'contactgroup',
        'host_notification_period': 'timeperiod',
        'service_notification_period': 'timeperiod',
        'host_notification_commands': 'command',
        'service_notification_commands': 'command',
    },
    'timeperiod': {'exclude': 'timeperiod'},
    'hostdependency': {
        'host_name': 'host', 'hostgroup_name': 'hostgroup',
        'dependent_host_name': 'host',
        'dependent_hostgroup_name': 'hostgroup',
        'dependency_period': 'timeperiod',
    },
    'servicedependency': {
        'host_name': 'host', 'hostgroup_name': 'hostgroup',
        'dependent_host_name': 'host',
        'dependent_hostgroup_name': 'hostgroup',
        'dependency_period': 'timeperiod',
    },
    'hostescalation': {
        'host_name': 'host', 'hostgroup_name': 'hostgroup',
        'contacts': 'contact', 'contact_groups': 'contactgroup',
        'escalation_period': 'timeperiod',
    },
    'serviceescalation': {
        'host_name': 'host', 'hostgroup_name': 'hostgroup',
        'contacts': 'contact', 'contact_groups': 'contactgroup',
        'escalation_period': 'timeperiod',
    },
}
# These hold one command call whose arguments may contain commas; every other
# command attribute is a comma-separated list of commands.
SINGLE_CALL = ('check_command', 'event_handler')
_KIND_WORD = {
    'host': 'host', 'hostgroup': 'host group', 'contact': 'contact',
    'contactgroup': 'contact group', 'command': 'command',
    'timeperiod': 'time period', 'servicegroup': 'service group',
}


@dataclass
class ResolvedObject:
    type: str
    name: Optional[str]                    # None for objects with no name
    attrs: Dict[str, str]                  # effective values
    sources: Dict[str, str]                # attribute -> 'own' or template(s)
    templates: List[str]                   # the templates it uses, in order
    definition: Definition

    @property
    def label(self):
        return '%s "%s"' % (self.type, self.name) if self.name else self.type


@dataclass
class ResolveResult:
    objects: List[ResolvedObject] = field(default_factory=list)
    templates: Dict[tuple, Definition] = field(default_factory=dict)
    findings: List[Finding] = field(default_factory=list)

    def of_type(self, kind):
        return [o for o in self.objects if o.type == kind]

    def get(self, kind, name):
        for o in self.objects:
            if o.type == kind and o.name == name:
                return o
        return None

    @property
    def errors(self):
        return [f for f in self.findings if f.severity == ERROR]

    @property
    def warnings(self):
        return [f for f in self.findings if f.severity == WARNING]


def _names(value):
    return [p.strip() for p in (value or '').split(',') if p.strip()]


def _merge(own, inherited, own_label):
    """Effective values and where each came from."""
    attrs, sources = {}, {}
    for key, value in own.items():
        if key in NOT_INHERITED:
            continue
        text = value.strip()
        if text.lower() == 'null':
            continue                      # cancels anything inherited
        if text.startswith('+'):
            before = inherited.get(key)
            extra = text[1:].strip()
            if before:
                attrs[key] = '%s,%s' % (before[0], extra) if extra \
                    else before[0]
                sources[key] = '%s + %s' % (own_label, before[1])
            else:
                attrs[key] = extra
                sources[key] = own_label
        else:
            attrs[key] = value
            sources[key] = own_label
    cancelled = {k for k, v in own.items() if v.strip().lower() == 'null'}
    for key, (value, source) in inherited.items():
        if key not in attrs and key not in cancelled \
                and key not in NOT_INHERITED:
            attrs[key] = value
            sources[key] = source
    return attrs, sources


def resolve(definitions):
    """Apply templates to every object and check the configuration."""
    result = ResolveResult()
    findings = result.findings

    for definition in definitions:
        name = definition.name
        if name is None:
            continue
        key = (definition.type, name)
        if key in result.templates:
            findings.append(Finding(
                ERROR, 'duplicate-template',
                'The template name "%s" is used twice for %s definitions.'
                % (name, definition.type), definition.file, definition.line,
                name))
        else:
            result.templates[key] = definition

    cache = {}

    def effective(definition, stack):
        """(attrs, sources) of a definition with its templates applied."""
        ident = id(definition)
        as_template = bool(stack) or definition.is_template
        if (ident, as_template) in cache:
            return cache[(ident, as_template)]
        inherited = {}
        for template_name in reversed(_names(definition.attrs.get('use'))):
            template = result.templates.get((definition.type, template_name))
            if template is None:
                continue
            if id(template) in stack or template is definition:
                continue
            t_attrs, t_sources = effective(template, stack | {ident})
            for key, value in t_attrs.items():
                inherited[key] = (value, t_sources[key])
        own_label = definition.name if (as_template and definition.name) \
            else 'own'
        attrs, sources = _merge(definition.attrs, inherited, own_label)
        cache[(ident, as_template)] = (attrs, sources)
        return attrs, sources

    # Template loops and unknown templates, reported once per definition.
    for definition in definitions:
        for template_name in _names(definition.attrs.get('use')):
            if (definition.type, template_name) not in result.templates:
                findings.append(Finding(
                    ERROR, 'unknown-template',
                    'The %s%s uses the template "%s", which is not defined.'
                    % (definition.type, _of(definition), template_name),
                    definition.file, definition.lines.get('use', definition.line),
                    definition.name))
        if _loops(definition, result.templates):
            findings.append(Finding(
                ERROR, 'template-loop',
                'The %s%s inherits from itself through its templates.'
                % (definition.type, _of(definition)), definition.file,
                definition.lines.get('use', definition.line), definition.name))

    seen = {}
    for definition in definitions:
        if definition.type not in OBJECT_TYPES:
            continue
        if definition.is_template:
            if definition.name is None:
                findings.append(Finding(
                    ERROR, 'template-without-name',
                    'This %s is marked "register 0" but has no "name", so '
                    'nothing can use it.' % definition.type,
                    definition.file, definition.line))
            continue
        attrs, sources = effective(definition, frozenset())
        identity = _identity(definition.type, attrs)
        if definition.type in NAME_ATTRIBUTE and identity is None:
            findings.append(Finding(
                ERROR, 'missing-name',
                'This %s has no "%s".' % (
                    _KIND_WORD.get(definition.type, definition.type),
                    NAME_ATTRIBUTE[definition.type]),
                definition.file, definition.line))
        elif definition.type == 'service' and identity is None:
            findings.append(Finding(
                ERROR, 'missing-name',
                'This service has no host_name (or hostgroup_name) or no '
                'service_description.', definition.file, definition.line))
        if identity is not None:
            key = (definition.type, identity)
            if key in seen:
                findings.append(Finding(
                    ERROR, 'duplicate-object',
                    'The %s "%s" is defined twice (first at %s:%s).' % (
                        _KIND_WORD.get(definition.type, definition.type),
                        identity, seen[key].file, seen[key].line),
                    definition.file, definition.line, identity))
            else:
                seen[key] = definition
        result.objects.append(ResolvedObject(
            definition.type, identity, attrs, sources,
            _names(definition.attrs.get('use')), definition))

    _check_references(result)
    return result


def _of(definition):
    return ' "%s"' % definition.name if definition.name else ''


def _identity(kind, attrs):
    if kind in NAME_ATTRIBUTE:
        return attrs.get(NAME_ATTRIBUTE[kind]) or None
    if kind == 'service':
        host = attrs.get('host_name') or attrs.get('hostgroup_name')
        description = attrs.get('service_description')
        if host and description:
            return '%s / %s' % (host.strip(), description.strip())
    return None


def _loops(definition, templates):
    seen = set()
    stack = [definition]
    while stack:
        current = stack.pop()
        for name in _names(current.attrs.get('use')):
            template = templates.get((current.type, name))
            if template is None:
                continue
            if template is definition:
                return True
            if id(template) not in seen:
                seen.add(id(template))
                stack.append(template)
    return False


def _check_references(result):
    names = {}
    for obj in result.objects:
        names.setdefault(obj.type, set())
        if obj.type == 'service':
            continue
        if obj.name:
            names[obj.type].add(obj.name)
    for obj in result.objects:
        table = REFERENCES.get(obj.type, {})
        for attribute, kind in table.items():
            value = obj.attrs.get(attribute)
            if not value:
                continue
            items = ([value] if attribute in SINGLE_CALL
                     else _names(value))
            for item in items:
                item = item.strip().lstrip('!').strip()
                if item in ('*', ''):
                    continue
                if kind == 'command':
                    item = split_command_call(item)[0]
                if item not in names.get(kind, set()):
                    d = obj.definition
                    result.findings.append(Finding(
                        ERROR, 'undefined-reference',
                        'The %s "%s" refers to the %s "%s", which is not '
                        'defined.' % (obj.type, obj.name or '(unnamed)',
                                      _KIND_WORD[kind], item),
                        d.file, d.lines.get(attribute, d.line), obj.name))
