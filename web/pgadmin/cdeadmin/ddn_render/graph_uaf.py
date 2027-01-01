##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Unified Architecture Framework types (``uaf.*@1``): every element in the shape of its role with its keyword, its number or code, its name, its
description, its owner and the view it refers to; every connector with the keyword of its role (``rendering-labels.md``).

The standard gives the domains, the roles and the verbs, not how an element looks inside its shape; the keyword over the name is the role's own name, as UAF's
keywords are, and the order of the lines is Studio's. Sizes: see ``graph_parts``."""

from __future__ import annotations

from typing import Any

from . import graph_uml, roles
from .graph_parts import Content, Context, hooks, meta, title, words


def describe(record: Any, ctx: Context) -> Content | None:
    if not record.role.startswith('uaf.'):
        return graph_uml.describe(record, ctx)
    kind = (roles.element_role(record.role, None) or {}).get('name') or record.role.split('.', 1)[1]
    parts = str(kind).split()
    about = meta(record, 'x_diagram') or {}
    number = ' '.join(words(about[k]) for k in ('number', 'code') if about.get(k))
    below = [str(t) for t in (record.props.get('description'), about.get('text')) if isinstance(t, str) and t]
    if about.get('owner'):
        below.append('Owner: ' + words(about['owner']))
    if meta(record, 'x_subdiagram', 'view'):
        below.append('View: ' + ctx.name(meta(record, 'x_subdiagram', 'view')))
    return Content((number + ' ' if number else '') + title(record), above=graph_uml.stereotypes(record, parts[0].lower() + ''.join(w.capitalize()
            for w in parts[1:])), below=below)


plan, size, element, finish = hooks(describe)
