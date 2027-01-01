##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The first text of a new diagram, in any type of the notation.

A type Studio can fill from a database starts empty ("To Diagram" adds the tables). Every other type starts with a small filled example from
``ddn_render/starters``, because an empty view of most types gives nothing to work on; the person changes or deletes what is in it."""

from functools import lru_cache
import re

from ..ddn_render import graph_view
from . import ddn_source as ddn

STARTERS = graph_view.TABLE.parents[2] / 'starters'
ENTRY = 'diagram.sbnd'
# The types a database's tables can be put in, with the layout a new one starts with
CATALOG = {
    'erd.crowfoot@1': {'algorithm': 'organic', 'gap': 80},
    'sbn@1': {'algorithm': 'layered', 'gap': 240},
}
_VIEW = re.compile(r'^view (?:"(?:[^"]|"")*"|\S+) as ', re.M)


@lru_cache(maxsize=1)
def types():
    """Every diagram type, sorted by method and name: what it is called, where it is filed, and whether a database can be added to it."""
    rows = [{'id': name, 'label': about['label'], 'method': about['method'], 'kind': about['kind'], 'catalog': name in CATALOG}
            for name, about in graph_view.types().items()]
    return sorted(rows, key=lambda row: (not row['catalog'], row['method'] != 'SBN', row['method'].lower(), row['kind'], row['label'].lower()))


def snapshot(diagram_type, title):
    """A workspace holding the new diagram."""
    title = str(title or '').strip()
    if not title:
        raise ValueError('A diagram needs a name.')
    if len(title) > 256:
        raise ValueError('Diagram names are limited to 256 characters.')
    if re.search(r'[\r\n\0]', title):
        raise ValueError('Diagram names cannot contain line breaks.')
    if diagram_type not in graph_view.types():
        raise ValueError('There is no diagram type %s.' % diagram_type)
    if diagram_type in CATALOG:
        view, layout = 'diagram', CATALOG[diagram_type]
        text = '\n'.join(['version sbnd_v1.00', '', 'view "diagram" as %s' % ddn.quoted(diagram_type), '    with', '        id "diagram"',
                          '        title ' + ddn.quoted(title), '        selection', '            include empty list', '        layout',
                          '            algorithm ' + ddn.quoted(layout['algorithm']), '            gap %d' % layout['gap'], ''])
    else:
        text = (STARTERS / (diagram_type + '.sbnd')).read_text(encoding='utf-8')
        at = _VIEW.search(text).start()
        view = re.match(r'view ("(?:[^"]|"")*"|\S+)', text[at:])[1].strip('"').replace('""', '"')
        text = text[:at] + re.sub(r'^        title .*$', lambda _: '        title ' + ddn.quoted(title), text[at:], count=1, flags=re.M)
    return {'format': 'ddn-source-workspace@1', 'entry': ENTRY, 'view': view, 'files': {ENTRY: text}}
