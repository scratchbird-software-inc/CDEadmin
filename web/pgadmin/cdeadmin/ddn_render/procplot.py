##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Shared drawing helpers of the burndown, flow-metrics and resource-load modules.

They follow the drawing helpers of the reference (``graph-glyphs.ts``: ``line``, ``label``, ``box``, ``oval``, ``path``, ``rounded``; ``data-common.ts``:
``numberLabel``, ``pointsPath``), the label estimate of ``rendering-labels.md`` section 2, the text colour rule of ``resolvedText`` (``graph-common.ts``) and the
notes of the process diagrams, which keep the primitives of the card the generic layout gave them (``note.item.primitives``).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from .datascene import js_number, number_label
from .relations import label_width

INK = '#1e293b'                      # the reference's ink; the view's text colour replaces it (resolvedText)
TEXT = '#1f2933'                     # the standard theme's text colour
IDENTITY = [1, 0, 0, 1, 0, 0]
Prim = dict[str, Any]


def n(value: float) -> str:
    """A number in path text: JavaScript's ``String(value)``."""
    return js_number(value)


def estimate(text: str, size: float) -> float:
    """``graphLabelBounds(text, 0, 0, size).width``."""
    return label_width(text, size)


def cut(text: str, limit: float, size: float) -> str:
    """Remove the last two characters and add an ellipsis while the estimate is above the limit and more than one character is left."""
    shown = text
    while len(shown) > 1 and estimate(shown, size) > limit:
        shown = shown[:-2] + '…'
    return shown


def wrap(text: str, limit: float, size: float) -> list[str]:
    """Words added to a line while the estimate of the line stays within the limit; a text with no words is one empty line."""
    lines: list[str] = []
    current = ''
    for word in text.split():
        if current and estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines or ['']


def label(text: str, x: float, y: float, size: float = 14, colour: str = INK, **extra: Any) -> Prim:
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': colour, **extra}}]}


def line(a: Sequence[float], b: Sequence[float], stroke: str = '#475569', width: float = 1.5, dash: str | None = None) -> Prim:
    return {'kind': 'path', 'd': 'M%s,%sL%s,%s' % (n(a[0]), n(a[1]), n(b[0]), n(b[1])),
            'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': width, **({'stroke-dasharray': dash} if dash else {})}}


def path(d: str, fill: str = '#fff', stroke: str = '#475569', width: float = 1.5, dash: str | None = None) -> Prim:
    return {'kind': 'path', 'd': d, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width, **({'stroke-dasharray': dash} if dash else {})}}


def box(bounds: Mapping[str, float], fill: str = '#fff', stroke: str = '#475569', width: float = 1.5, dash: str | None = None) -> Prim:
    return {'kind': 'rect', 'bounds': dict(bounds), 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width, **({'stroke-dasharray': dash} if dash else {})}}


def oval(bounds: Mapping[str, float], fill: str = '#fff', stroke: str = '#475569', width: float = 1.5) -> Prim:
    return {'kind': 'ellipse', 'bounds': dict(bounds), 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}


def polygon(points: Sequence[Sequence[float]], fill: str = '#fff', stroke: str = '#475569', width: float = 1.5) -> Prim:
    return path('M' + 'L'.join('%s,%s' % (n(p[0]), n(p[1])) for p in points) + 'Z', fill, stroke, width)


def points_path(points: Sequence[Sequence[float]]) -> str:
    return 'M' + 'L'.join('%s,%s' % (n(p[0]), n(p[1])) for p in points) if points else ''


def rounded(b: Mapping[str, float], fill: str, stroke: str, radius: float = 12, width: float = 1.5, dash: str | None = None) -> Prim:
    x, y, w, h = b['x'], b['y'], b['width'], b['height']
    r = min(radius, w / 2, h / 2)
    d = 'M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ' % (
        n(x + r), n(y), n(x + w - r), n(x + w), n(y), n(x + w), n(y + r), n(y + h - r), n(x + w), n(y + h), n(x + w - r), n(y + h), n(x + r), n(x), n(y + h), n(x), n(y + h - r),
        n(y + r), n(x), n(y), n(x + r), n(y))
    return path(d, fill, stroke, width, dash)


def mark(target: str, bounds: Mapping[str, float], primitives: Sequence[Prim]) -> dict[str, Any]:
    """One item of the scene: ``target`` is a record id, or ``view`` for a drawing that belongs to the view."""
    return {'target': target, 'layer': 'content', 'bounds': {k: bounds[k] for k in ('x', 'y', 'width', 'height')}, 'transform': list(IDENTITY), 'primitives': list(primitives)}


def option(view: parse.Record, key: str) -> Any:
    projection = view.props.get('projection')
    options = projection.get('options') if isinstance(projection, Mapping) else None
    return options.get(key) if isinstance(options, Mapping) else None


def setting(record: parse.Record, key: str) -> Mapping[str, Any]:
    meta = record.props.get('metadata')
    value = meta.get(key) if isinstance(meta, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def trimmed(value: Any) -> str:
    """A text trimmed; anything that is not text is absent."""
    return value.strip() if isinstance(value, str) else ''


def chosen(view: parse.Record, document: Mapping[str, Any]) -> list[parse.Record]:
    """The elements of the view in the order written (all of them when the view selects none)."""
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    include = view.props.get('selection')
    include = include.get('include') if isinstance(include, Mapping) else None
    ids = [i.get('id') for i in (include.get('items') if isinstance(include, Mapping) else None) or [] if isinstance(i, Mapping)]
    return [elements[i] for i in ids if i in elements] if ids else list(elements.values())


def text_style(view: parse.Record) -> tuple[str, float]:
    """The view's text colour and its font size ratio (``resolvedText``)."""
    text = view.props.get('text')
    colour = text.get('color') if isinstance(text, Mapping) else None
    style = view.props.get('style')
    size = style.get('font_size') if isinstance(style, Mapping) else None
    ratio = float(size) / 16 if isinstance(size, (int, float)) and not isinstance(size, bool) and size == size else 1.0
    return (colour if isinstance(colour, str) else TEXT), ratio


def resolved(items: Sequence[dict[str, Any]], view: parse.Record) -> list[dict[str, Any]]:
    """All the text of the drawing takes the view's text colour and its font size ratio (``resolvedText``). The reference scenes show this for the slate
    text as well (the flow tiles' meaning lines and the tick dates), against the chapter's wording."""
    colour, ratio = text_style(view)
    out = []
    for item in items:
        prims = []
        for p in item['primitives']:
            if p['kind'] == 'text' and not item.get('_card'):
                runs = [{**r, 'style': {**r['style'], 'font-size': r['style'].get('font-size', 14) * ratio, 'fill': colour}} for r in p['runs']]
                p = {**p, 'runs': runs}
            prims.append(p)
        out.append({k: v for k, v in item.items() if k != '_card'} | {'primitives': prims})
    return out


# ---- notes -------------------------------------------------------------------------------------------------------------------------------------------------

TILE_COLUMN, TILE_ROW, TILE_LEFT, TILE_TOP = 300.0, 220.0, 32.0, 64.0     # the generic layout: three columns of cards (248 wide, 52 apart), 220 between rows
TILE_PAD, TILE_TEXT, TILE_MAX = 86.0, 52.0, 360.0                          # width = text + 86 up to 360, the text 52 from the left edge


def _tile_lines(title: str, limit: float) -> list[str]:
    from . import fonts
    lines: list[str] = []
    current = ''
    for word in title.split():
        if current and fonts.text_width(current + ' ' + word, 'sans', 16, 600) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines or ['']


def note_cards(view: parse.Record, document: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """The plain tile the generic layout gives each note of the view: ``{id: item}`` with the primitives at their place in the scene (``note.item``).

    The reference lays every element of the view out as an ordinary card first (three columns, ``(32 + 300 c, 64 + 220 r)`` for the element written k-th), and a process
    diagram keeps a note's own primitives, so they stand where that layout put them and are drawn again, unmoved, inside the note's box. A note's tile is a rectangle in
    the role colours, its title (16, weight 600) 52 from the left edge, wrapped to the width less 86 (at most 360 wide) and 20 apart, and the status dot at the top right
    corner (17 from the right edge, 9 down; 7 across). This is read from the conformance scenes (open point: DDN does not describe the tile).
    """
    from . import fonts, scene as S                            # imported late: scene imports the process modules
    from .card import STATUS_FILL, STATUS_OTHER

    records = chosen(view, document)
    appearance = {u['target']: u['props'] for u in view.uses}
    out: dict[str, dict[str, Any]] = {}
    for k, r in enumerate(records):
        if r.role != 'note':
            continue
        spec = S._card_spec(r, appearance.get(r.id, {}), view.props, None)
        x, y = TILE_LEFT + TILE_COLUMN * (k % 3), TILE_TOP + TILE_ROW * (k // 3)
        title = str(r.props.get('title') or r.id) if r.props.get('title') != '' else ''
        lines = _tile_lines(title, TILE_MAX - TILE_PAD)
        width = min(TILE_MAX, fonts.text_width(lines[0], 'sans', 16, 600) + TILE_PAD) if len(lines) == 1 else TILE_MAX
        height = max(60.0, 26.0 + 20.0 * len(lines))
        colour = spec.text_colour if getattr(spec, 'text_colour', None) else TEXT
        prims: list[Prim] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height},
                              'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': spec.outline_width}}]
        for j, text in enumerate(lines):
            prims.append(label(text, x + TILE_TEXT, y + 30.8 + 20 * j, 16, colour, **{'font-weight': 600}))
        status = spec.status
        prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                      'paint': {'fill': STATUS_FILL.get(status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': status}})
        out[r.id] = {'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'primitives': prims}
    return out


def notes(view: parse.Record, document: Mapping[str, Any], records: Sequence[parse.Record], x: float, y: float) -> list[dict[str, Any]]:
    """The notes stand at ``x`` from ``y`` down: 220 wide and as high as the note's own card (80 when it has none), 20 apart; the box when it has no primitives."""
    cards = note_cards(view, document)
    out = []
    for note in records:
        card = cards.get(note.id)
        height = (card['bounds']['height'] if card else 0) or 80
        b = {'x': x, 'y': y, 'width': 220, 'height': height}
        y += height + 20
        prims = list(card['primitives']) if card and card['primitives'] else [box(b, '#fff7d6', '#d4b84a', 1)]
        item = mark(note.id, b, prims)
        item['_card'] = True
        out.append(item)
    return out


def num(value: Any) -> float | None:
    """A finite number that is not a boolean."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if value == value and abs(value) != float('inf') else None


__all__ = ['number_label']
