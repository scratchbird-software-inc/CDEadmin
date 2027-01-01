##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Chebotko logical models, ``chebotko.logical@1`` (``rendering-chebotko-logical.md``).

A table is a card: its header (icon, ``TBL`` and title), one row for each column with the name and type and the mark of its key (K, C with the sort direction,
S for static), and the queries the table serves as the author wrote them. The card is as wide and as high as its text needs, so nothing is cut. Queries are
plain text: none is parsed or checked. Key and sort mistakes are reported by ``review_rules``."""

from __future__ import annotations

from typing import Any, Mapping

from . import card as card_module, edges, glyph, parse
from . import proc_shared_lii as s
from .layout import LayoutLink, LayoutNode, graph_layout
from .proc_chebotko_common import card_specs, estimate, framed, members_of, parents, status_dot, title_of
from .proc_support import wrap_text

MIN_W, MIN_MARK, CELL_PAD, WIDEN, TITLE_SIDE = 280.0, 44.0, 20.0, 20.0, 52.0                # TITLE_SIDE: the card less the type column and its margins
TITLE, TITLE_LINE, HEADER, TEXT, ROW, ROW_TOP = 15.0, 18.0, 59.0, 12.0, 22.0, 5.0
QUERY_GAP, QUERY_HEAD, QUERY_LINE, QUERY_SPACE, QUERY_INDENT, QUERY_ROOM, END = 8.0, 14.0, 15.0, 4.0, 24.0, 42.0, 8.0
SHAPES = {'set': 'set', 'array': 'list', 'map': 'map'}
LAYOUT_AUTO = (None, '', 'auto')


def type_text(column: parse.Record) -> str:
    """The declared type, a collection with its kind around it unless the type already shows one."""
    written = s.deep(column.props, 'properties', 'datatype') or s.deep(column.props, 'content', 'datatype')
    kind = SHAPES.get(str(s.deep(column.props, 'properties', 'shape')))
    text = str(written) if written is not None else ''
    return text if kind is None or '<' in text else '%s<%s>' % (kind, text) if text else kind


def mark_text(column: parse.Record) -> str:
    key = s.deep(column.props, 'properties', 'key')
    if key == 'partition':
        return 'K'
    if key == 'clustering':
        return 'C↓' if s.deep(column.props, 'properties', 'sort') == 'desc' else 'C↑'
    return 'S' if s.metadata(column, 'x_member').get('static') is True else ''


def queries_of(table: parse.Record) -> list[str]:
    value = s.metadata(table, 'x_chebotko').get('queries')
    items = value.get('items') if isinstance(value, Mapping) else value if isinstance(value, list) else [value]
    return [q for q in items or () if isinstance(q, str) and q.strip()]


def table_card(title: str, columns: list[tuple[str, str]], queries: list[str]) -> dict[str, Any]:
    """Section 3: the sizes of a card from its texts. ``columns`` holds the name cell and the marker of every row."""
    mark = max([MIN_MARK, *(estimate(m, TEXT) + CELL_PAD for _, m in columns if m)])
    name = max([0.0, *(estimate(n, TEXT) + CELL_PAD for n, _ in columns)])
    width = max([MIN_W, name + mark, *(estimate(w, TEXT) + QUERY_ROOM for q in queries for w in q.split())])
    lines = glyph._wrap(title, width - TITLE_SIDE, TITLE)
    while any(estimate(t, TITLE) > width - TITLE_SIDE for t in lines):
        width += WIDEN
        lines = glyph._wrap(title, width - TITLE_SIDE, TITLE)
    header = max(HEADER, TITLE_LINE * len(lines) + 20)
    rows_end = header + ROW * len(columns) + ROW_TOP
    wrapped = [wrap_text(q, width - QUERY_ROOM + 8, TEXT) for q in queries]                  # the wrap counts the 8 of a label's box
    height = rows_end + 10
    if queries:
        height = rows_end + QUERY_GAP + QUERY_HEAD + QUERY_LINE * sum(map(len, wrapped)) + QUERY_SPACE * (len(queries) - 1) + END
    return {'width': width, 'height': height, 'mark': mark, 'lines': lines, 'header': header, 'rows_end': rows_end, 'queries': wrapped}


def _table_item(record: parse.Record, spec: card_module.CardSpec, columns: list[tuple[str, str]], n: Mapping[str, Any], x: float, y: float) -> dict[str, Any]:
    w, h, colour = n['width'], n['height'], spec.border or spec.symbol
    spec.title = ''                                                              # the header's own lines follow, at the top of the card and not in its middle
    prims = glyph.core_card(spec, x, y, w, h)
    middle = x + TITLE_SIDE - 10 + (w - TITLE_SIDE) / 2
    prims += [s.label(t, middle, y + 20 + TITLE_LINE * i, TITLE, **{'text-anchor': 'middle', 'font-weight': 600}) for i, t in enumerate(n['lines'])]
    prims.append(s.line((x, y + n['header']), (x + w, y + n['header']), colour, 0.8))
    cell, top = x + w - n['mark'], y + n['header']
    for i, (name, mark) in enumerate(columns):
        slot = top + ROW * i
        prims += [s.box(x, slot + ROW_TOP, w, ROW, 'none', colour, 0.7), s.line((cell, slot + ROW_TOP), (cell, slot + ROW_TOP + ROW), colour, 0.7),
                  s.label(name, x + 8, slot + ROW, TEXT), s.label(mark, cell + 8, slot + ROW, TEXT)]
    if n['queries']:
        rule = y + n['rows_end'] + QUERY_GAP
        prims += [s.line((x, rule), (x + w, rule), colour, 0.8), s.label('QUERIES', x + 8, rule + QUERY_HEAD, 10)]
        base = rule + QUERY_HEAD + QUERY_LINE
        for lines in n['queries']:
            prims.append(s.label('•', x + 10, base, TEXT))
            prims += [s.label(t, x + QUERY_INDENT, base + QUERY_LINE * i, TEXT) for i, t in enumerate(lines)]
            base += QUERY_LINE * len(lines) + QUERY_SPACE
    prims.append(status_dot(spec, x, y, w))
    return s.item(record.id, (x, y, w, h), prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    from . import scene
    chosen, relations = s.selection(view, document)
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    by_parent = parents(elements)
    inside = {m.id for e in chosen if e.role == 'table' for m in members_of(e, elements, by_parent)}
    nodes = [e for e in chosen if e.id not in inside]                             # a column the view also lists stays a row of its table
    if not nodes:
        return None
    specs = card_specs(view, nodes)
    columns: dict[str, list[tuple[str, str]]] = {}
    sizes: dict[str, dict[str, Any]] = {}
    for e in nodes:
        if e.role != 'table':
            sizes[e.id] = card_module.layout(specs[e.id])
            continue
        fields = members_of(e, elements, by_parent)
        columns[e.id] = [(': '.join(p for p in (title_of(c), type_text(c)) if p), mark_text(c)) for c in fields]
        sizes[e.id] = table_card(title_of(e), columns[e.id], queries_of(e))
    looks = {u['target']: u['props'] for u in view.uses}
    links = [r for r in relations if len(r.endpoints) >= 2]
    settings = scene._layout_settings(view.props)
    if s.deep(view.props, 'layout', 'algorithm') in LAYOUT_AUTO:
        settings.algorithm = 'layered'
    laid = []
    for e in nodes:
        x, y = (scene._num(s.deep(looks.get(e.id, {}), 'position', k)) for k in ('x', 'y'))
        pinned = x is not None and y is not None
        laid.append(LayoutNode(e.id, (x if pinned else 0.0, y if pinned else 0.0, sizes[e.id]['width'], sizes[e.id]['height']), pinned=pinned,
                               group=scene._group_of(e, looks.get(e.id, {}), settings.group_by)))
    placed = graph_layout(laid, [LayoutLink(r.endpoints[0], r.endpoints[1], None) for r in links], settings)
    cards = []
    for e, node in zip(nodes, laid):
        x, y = node.bounds[:2] if node.pinned else placed[e.id][:2]
        cards.append(_table_item(e, specs[e.id], columns[e.id], sizes[e.id], x, y) if e.role == 'table' else card_module.card_item(specs[e.id], x, y))
    drawn: list[dict[str, Any]] = []
    if links:
        page = s.deep(view.props, 'background', 'color')
        boxes = [edges.Node(e.id, e.role, tuple(c['bounds'][k] for k in ('x', 'y', 'width', 'height')), item=c) for e, c in zip(nodes, cards)]
        drawn, notes = edges.draw_relations(boxes, [edges.Relation(r.id, r.role, r.endpoints[0], r.endpoints[1], r.props, looks.get(r.id, {})) for r in links],
                                            profile='chebotko.logical@1', view=view.props, page=page if isinstance(page, str) else '#ffffff')
        diagnostics.extend(notes)
    return framed([*drawn, *cards], view)
