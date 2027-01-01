##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Helpers shared by the dataset lineage, incident timeline and SIPOC drawings (``proc_lineage``, ``proc_incident``, ``proc_sipoc``).

The sizes of these diagrams are fixed numbers or the label estimate of ``rendering-labels.md`` section 2 (``relations.label_width``); the primitives are the ones
``graph-glyphs.ts`` makes (``label``, ``box``, ``oval``, ``rounded``, ``polygon``, ``line``). Notes are drawn "like any note": the standard card of the note role at the
position the shared graph layout gave it (the reference keeps the card's own primitives and only moves the item's bounds).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import card as card_module, parse
from .relations import label_width

INK = '#1f2933'                       # the view's text colour, as the reference scenes show it (resolvedText)
Prim = dict[str, Any]
CELL = (236.0, 156.0)                 # the cell the reference's generic layout gives every element before these diagrams move it (a grid of 300 by 220)


def num(value: float) -> float:
    """An integral float as an int, so a scene reads the same numbers a program writes."""
    return int(value) if float(value).is_integer() else value


def label(text: str, x: float, y: float, size: float = 14, colour: str = INK, **extra: Any) -> Prim:
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': colour, **extra}}]}


def box(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5, dash: str | None = None) -> Prim:
    paint = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint}


def oval(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5, dash: str | None = None) -> Prim:
    paint = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint}


def path(d: str, fill: str, stroke: str, width: float = 1.5, dash: str | None = None) -> Prim:
    paint = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'path', 'd': d, 'paint': paint}


def _n(value: float) -> str:
    text = ('%.4f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def line(a: tuple[float, float], b: tuple[float, float], stroke: str = '#475569', width: float = 1.5, dash: str | None = None, **extra: Any) -> Prim:
    prim = path('M%s,%sL%s,%s' % (_n(a[0]), _n(a[1]), _n(b[0]), _n(b[1])), 'none', stroke, width, dash)
    prim['paint'].update(extra)
    return prim


def polygon(points: Sequence[tuple[float, float]], fill: str, stroke: str, width: float = 1.5) -> Prim:
    return path('M' + 'L'.join('%s,%s' % (_n(x), _n(y)) for x, y in points) + 'Z', fill, stroke, width)


def rounded(x: float, y: float, w: float, h: float, fill: str, stroke: str, radius: float = 12, width: float = 1.5, dash: str | None = None) -> Prim:
    r = min(radius, w / 2, h / 2)
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (_n(x + r), _n(y), _n(x + w - r), _n(x + w), _n(y), _n(x + w), _n(y + r), _n(y + h - r), _n(x + w), _n(y + h), _n(x + w - r), _n(y + h), _n(x + r),
            _n(x), _n(y + h), _n(x), _n(y + h - r), _n(y + r), _n(x), _n(y), _n(x + r), _n(y)))
    return path(d, fill, stroke, width, dash)


def item(target: str, bounds: tuple[float, float, float, float], prims: Sequence[Prim], layer: str = 'content') -> dict[str, Any]:
    return {'target': target, 'layer': layer, 'bounds': {'x': bounds[0], 'y': bounds[1], 'width': bounds[2], 'height': bounds[3]}, 'transform': [1, 0, 0, 1, 0, 0],
            'primitives': list(prims)}


def estimate(text: str, size: float) -> float:
    return label_width(text, size)


def wrap(text: str, limit: float, size: float) -> list[str]:
    """Section 2 of the chapters: a word joins the line while the estimate of the line with a space and the word is within the limit; no words give one empty line."""
    lines: list[str] = []
    line_ = ''
    for word in text.split():
        if line_ and estimate(line_ + ' ' + word, size) > limit:
            lines.append(line_)
            line_ = word
        else:
            line_ = line_ + ' ' + word if line_ else word
    if line_:
        lines.append(line_)
    return lines or ['']


def deep(props: Any, *keys: str) -> Any:
    for key in keys:
        if not isinstance(props, Mapping):
            return None
        props = props.get(key)
    return props


def metadata(record: parse.Record, key: str) -> Mapping[str, Any]:
    value = deep(record.props, 'metadata', key)
    return value if isinstance(value, Mapping) else {}


def text_of(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def title_of(record: parse.Record) -> str:
    title = record.props.get('title')
    return str(title) if isinstance(title, str) and title != '' else record.id


def selection(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[parse.Record]]:
    """The elements and relations of the view, in the order written (all of them when the view selects nothing)."""
    chosen = [i.get('id') for i in (deep(view.props, 'selection', 'include', 'items') or []) if isinstance(i, Mapping)]
    records, wanted = document['records'], set(chosen)
    elements = [r for r in records if r.kind == 'element' and (not chosen or r.id in wanted)]
    relations = [r for r in records if r.kind == 'relation' and (not chosen or r.id in wanted)]
    if chosen:                                                              # the elements in the order the view lists them
        by_id = {r.id: r for r in elements}
        elements = [by_id[i] for i in chosen if i in by_id]
    return elements, relations


def options(view: parse.Record) -> Mapping[str, Any]:
    value = deep(view.props, 'projection', 'options')
    return value if isinstance(value, Mapping) else {}


def ink_of(record: parse.Record | None, view: parse.Record) -> str:
    """The text colour of the entry's drawing (``text.color``), else the default."""
    for source in (record.props if record is not None else None, view.props):
        colour = deep(source, 'text', 'color')
        if isinstance(colour, str):
            return colour
    return INK


def _note_size(spec: Any) -> dict[str, Any]:
    """The size of a note in these diagrams: the card rules without the type column (the text starts 38 after the left edge), 60 high at the least."""
    size = float(spec.size)
    measure = card_module._measure(spec.font, size, 600)
    widest = max((measure(row) for row in spec.title.split(card_module.LINE_BREAK)), default=0.0)
    longest = max((measure(w) for w in card_module._words(spec.title.replace(card_module.LINE_BREAK, ' '))), default=0.0)
    width = max(248.0, min(360.0, widest + 38 + 48))
    width = max(width, longest + 38 + 48)
    rows = card_module.cut_lines(spec.title, max(20.0, width - 38 - 44), measure, 64, False)[0]
    header = max(40.0, 18 + len(rows) * size * 1.25)
    return {'width': width, 'height': max(60.0, header + 8), 'rows': rows, 'size': size}


def note_cards(view: parse.Record, elements: Sequence[parse.Record], relations: Sequence[parse.Record], at: Mapping[str, tuple[float, float]] | None = None
               ) -> dict[str, tuple[list[Prim], float]]:
    """The primitives and the height of each note's card. The card is drawn where the view's shared graph layout puts it among every element of the view (``at`` gives
    the place instead, for a program that moves the note), as the reference does."""
    from . import scene
    from .layout import LayoutLink, LayoutNode, graph_layout
    notes = [r for r in elements if r.role == 'note']
    if not notes:
        return {}
    appearance = {u['target']: u['props'] for u in view.uses}
    specs = {r.id: scene._card_spec(r, appearance.get(r.id, {}), view.props, None) for r in elements}
    sizes = {r.id: (_note_size(specs[r.id]) if r.role == 'note' else card_module.layout(specs[r.id])) for r in elements}
    placed: dict[str, tuple[float, float]] = {}
    nodes = []
    for r in elements:
        position = scene._path(appearance.get(r.id, {}), 'position')
        if isinstance(position, Mapping) and scene._num(position.get('x')) is not None and scene._num(position.get('y')) is not None:
            placed[r.id] = (float(position['x']), float(position['y']))
        nodes.append(LayoutNode(r.id, (*placed[r.id], CELL[0], CELL[1]) if r.id in placed else (0.0, 0.0, CELL[0], CELL[1]),
                                pinned=r.id in placed, group=scene._group_of(r, appearance.get(r.id, {}), None)))
    links = [LayoutLink(r.endpoints[0], r.endpoints[1], None) for r in relations if len(r.endpoints) >= 2]
    result = graph_layout(nodes, links, scene._layout_settings(view.props, str(view.props.get('profile') or view.role)))
    out: dict[str, tuple[list[Prim], float]] = {}
    for note in notes:
        spec, n = specs[note.id], sizes[note.id]
        gx, gy = (at or {}).get(note.id) or placed.get(note.id) or (result[note.id][0], result[note.id][1])
        w, h = n['width'], n['height']
        prims: list[Prim] = [box(gx, gy, w, h, spec.fill, spec.border or spec.symbol, spec.outline_width)]
        for i, row in enumerate(n['rows']):
            prims.append(label(row, gx + 52, gy + 18 + 0.8 * n['size'] + 1.25 * n['size'] * i, n['size'], spec.text_colour, **{'font-weight': 600}))
        prims.append({'kind': 'ellipse', 'bounds': {'x': gx + w - 17, 'y': gy + 9, 'width': 7, 'height': 7},
                      'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
        out[note.id] = (prims, h)
    return out
