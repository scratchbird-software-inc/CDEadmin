##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The C4 types of systems, containers and components (``c4.context@1``, ``c4.container@1``, ``c4.component@1``). ``c4.deployment@1`` and ``c4.dynamic@1`` are
the UML deployment and communication types under another name (``graph_uml``).

Every element has its name, its kind and technology in brackets, its description and its tags (``x_c4tag``); the system or container a region is scoped to is
the dashed boundary of what is inside. The notation has no field called technology: Studio reads ``properties.platform`` (and ``platform_version``) of an
element and ``properties.transport`` of a relation. That, and the boundary's heading at its top left, are Studio's choices. Sizes: see ``graph_parts``."""

from __future__ import annotations

from typing import Any

from .graph_parts import Content, Context, get, hooks, items, meta, ref, title, words

KINDS = {'c4.person': 'Person', 'c4.system': 'Software System', 'c4.container': 'Container', 'c4.component': 'Component', 'c4.store': 'Data store',
        'c4.queue': 'Queue'}


def _bounds(record: Any, ctx: Context) -> bool:
    return any(ref(get(g, 'scope')) == record.id and items(get(g, 'members')) for g in items(ctx.view.props.get('regions')))


def describe(record: Any, ctx: Context) -> Content | None:
    kind = KINDS.get(record.role)
    if kind is None:
        return None
    technology = ' '.join(words(get(record, 'properties', k)) for k in ('platform', 'platform_version') if get(record, 'properties', k))
    line = '[%s%s]' % (kind, ': ' + technology if technology else '')
    if _bounds(record, ctx):
        return Content(title(record), below=[line], outline='dashed', left=True)
    about = record.props.get('description')
    return Content(title(record), below=[line] + ([str(about)] if isinstance(about, str) and about else []), chips=[words(t)
            for t in items(meta(record, 'x_c4tag', 'tags'))])


plan, size, element, finish = hooks(describe)
