##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The SysML 1.6 types: block definition, internal block, parametric, requirements and package diagrams. The SysML use case, activity and state machine types
are the UML ones under another name (``graph_uml``).

Blocks have the keyword of their kind and a headed compartment for each ``x_block.compartment``; ports stand on the border (``x_port``); a constraint block
shows its equation in braces, from ``properties.definition`` (Studio's reading: the standard says the block carries formula text, not where), else from its
description; a requirement shows its id and text (``x_diagram.code`` and ``x_diagram.text``, else ``x_requirement.id`` and the description). Sizes: see
``graph_parts``."""

from __future__ import annotations

from typing import Any

from . import graph_uml
from .graph_parts import PORT_ROLES, Content, Context, Row, get, hooks, member_name, member_row, meta, port_text, title, words

KEYWORDS = {'sysml.block': 'block', 'sysml.constraint': 'constraint', 'sysml.flowspec': 'flowSpecification', 'sysml.interfaceblock': 'interfaceBlock',
            'sysml.testcase': 'testCase', 'sysml.valuetype': 'valueType', 'req.requirement': 'requirement', 'req.test': 'testCase'}
ORDER = ('constraints', 'operations', 'parts', 'references', 'values', 'properties')
INTERNAL = ('sysml.ibd@1', 'sysml.ibd@2')


def _row(member: Any, ctx: Context) -> Row:
    row = member_row(member, ctx)
    unit = meta(member, 'x_unit', 'unit')
    return Row(row.text + (' {unit = %s}' % words(unit) if unit else ''), row.underline, row.italic)


def block(record: Any, ctx: Context) -> Content:
    groups: dict[str, list[Row]] = {}
    parts: list[str] = []
    for member in ctx.fields(record):
        if ctx.profile in INTERNAL and meta(member, 'x_part') is not None:
            parts.append(member_name(member, ctx))
            continue
        usual = 'operations' if meta(member, 'x_member', 'kind') == 'operation' else 'parts' if meta(member, 'x_part') is not None else 'properties'
        usual = 'parameters' if record.role == 'sysml.constraint' else usual
        groups.setdefault(str(meta(member, 'x_block', 'compartment') or usual), []).append(_row(member, ctx))
    if record.role in ('sysml.flowspec', 'sysml.interfaceblock'):
        flows = [m for m in ctx.members(record) if m.role in PORT_ROLES]
        way = {'input': 'in ', 'output': 'out ', 'inout': 'inout '}
        if flows:
            groups['flow properties'] = [Row(way.get(str(get(m, 'content', 'direction')), '') + port_text(m, ctx)) for m in flows]
    rows = [(name, groups[name]) for name in (*ORDER, *(g for g in groups if g not in ORDER)) if name in groups]
    if record.role == 'sysml.constraint':
        formula = get(record, 'properties', 'definition') or record.props.get('description')
        if formula:
            rows.insert(0, ('constraints', [Row('{%s}' % words(formula))]))
    return Content(title(record), above=graph_uml.stereotypes(record, KEYWORDS.get(record.role)), rows=rows)


def requirement(record: Any, ctx: Context) -> Content:
    code = meta(record, 'x_diagram', 'code') or meta(record, 'x_requirement', 'id')
    wording = meta(record, 'x_diagram', 'text') or record.props.get('description')
    rows = [Row('%s = "%s"' % (name, words(value))) for name, value in (('id', code), ('text', wording)) if value]
    if meta(record, 'x_requirement', 'state'):
        rows.append(Row('state = %s' % words(meta(record, 'x_requirement', 'state'))))
    return Content(title(record), above=graph_uml.stereotypes(record, 'requirement'), rows=[('', rows)] if rows else [])


def describe(record: Any, ctx: Context) -> Content | None:
    if record.role == 'req.requirement':
        return requirement(record, ctx)
    if record.role in KEYWORDS:
        return block(record, ctx)
    if record.role == 'req.implementation':
        return Content(title(record), above=graph_uml.stereotypes(record, 'implementation'))
    return graph_uml.describe(record, ctx)


plan, size, element, finish = hooks(describe)
