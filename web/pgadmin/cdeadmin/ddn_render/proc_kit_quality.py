##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Shared helpers of the why-tree, A3 sheet and force-field drawings (``rendering-five-whys.md``, ``rendering-a3.md``, ``rendering-force-field.md``).

The three chapters count text by the label estimate (``rendering-labels.md``, section 2), wrap it the same way and build the same small primitives
(``graph-glyphs.ts``: ``label``, ``box``, ``oval``, ``line``, ``path``, ``polygon``, ``rounded``); the notes of the three stand to the right of the drawing as the
note card the generic layout would have drawn, moved to their place (``changed(note, b, note.item.primitives)``)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse, relations
from .card import absolute, card_item, layout as card_layout

INK = '#1f2933'                       # the text colour the reference resolves '#1e293b' to
IDENTITY = [1, 0, 0, 1, 0, 0]


def fmt(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def estimate(text: str, size: float) -> float:
    """The label estimate: the width of the text at the size, as every program counts it."""
    return relations.label_width(text, size)


def wrap(value: str, limit: float, size: float) -> list[str]:
    """Words added to a line while its estimate stays within the limit; a word is never split; no words is one empty line."""
    lines: list[str] = []
    current = ''
    for word in value.split():
        if current and estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines or ['']


def number_text(value: Any) -> str | None:
    """A number as the shortest decimal that reads back as the same number (None for anything that is not a number)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    return repr(value)


def text_of(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def section(props: Mapping[str, Any], key: str) -> dict[str, Any]:
    """The ``metadata.<key>`` block of a record as a dictionary."""
    meta = props.get('metadata')
    value = meta.get(key) if isinstance(meta, Mapping) else None
    return dict(value) if isinstance(value, Mapping) else {}


def option(view: parse.Record, name: str) -> Any:
    options = view.props.get('projection')
    options = options.get('options') if isinstance(options, Mapping) else None
    return options.get(name) if isinstance(options, Mapping) else None


def member_ids(record: parse.Record) -> list[str]:
    members = record.props.get('members')
    out: list[str] = []
    for item in (members.get('items') if isinstance(members, Mapping) else None) or []:
        ident = item.get('id') if isinstance(item, Mapping) else item
        if isinstance(ident, str):
            out.append(ident)
    return out


def title_of(record: parse.Record) -> str:
    title = record.props.get('title')
    return title if isinstance(title, str) and title else (record.props.get('name') if isinstance(record.props.get('name'), str) else record.id)


def selected_records(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[parse.Record]]:
    """The elements and the relations the view includes, in the order the document writes them (all of them when the view lists none)."""
    selection = view.props.get('selection')
    include = selection.get('include') if isinstance(selection, Mapping) else None
    ids = {i.get('id') for i in (include.get('items') if isinstance(include, Mapping) else None) or [] if isinstance(i, Mapping)}
    records = document['records']
    elements = [r for r in records if r.kind == 'element' and (not ids or r.id in ids)]
    links = [r for r in records if r.kind == 'relation' and (not ids or r.id in ids)]
    return elements, links


# ---- primitives (graph-glyphs.ts) -------------------------------------------------------------------------------------------------------------------------

def label(value: str, x: float, y: float, size: float = 14, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': INK}
    if extra:
        style.update(extra)
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': 'sans', 'style': style}]}


def path(d: str, fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'path', 'd': d, 'paint': paint}


def line(a: tuple[float, float], b: tuple[float, float], stroke: str, width: float) -> dict[str, Any]:
    return path('M%s,%sL%s,%s' % (fmt(a[0]), fmt(a[1]), fmt(b[0]), fmt(b[1])), 'none', stroke, width)


def polygon(points: Sequence[tuple[float, float]], fill: str, stroke: str, width: float = 1.5) -> dict[str, Any]:
    return path('M' + 'L'.join('%s,%s' % (fmt(x), fmt(y)) for x, y in points) + 'Z', fill, stroke, width)


def box(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5, dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint}


def oval(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5) -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}


def rounded(x: float, y: float, w: float, h: float, fill: str, stroke: str, radius: float = 12, width: float = 1.5, dash: str | None = None) -> dict[str, Any]:
    r = min(radius, w / 2, h / 2)
    f = fmt
    d = 'M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ' % (
        f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r),
        f(x), f(y + h), f(x), f(y + h - r), f(y + r), f(x), f(y), f(x + r), f(y))
    return path(d, fill, stroke, width, dash)


def item(target: str, bounds: Mapping[str, float], primitives: list[dict[str, Any]], layer: str = 'content') -> dict[str, Any]:
    return {'target': target, 'layer': layer, 'bounds': dict(bounds), 'transform': list(IDENTITY), 'primitives': primitives}


def bounds(x: float, y: float, w: float, h: float) -> dict[str, float]:
    return {'x': x, 'y': y, 'width': w, 'height': h}


# ---- the notes ----------------------------------------------------------------------------------------------------------------------------------------------
#
# A note of a process or Agile diagram stands beside the drawing at x = right + 24, 220 wide and as high as the note card of the reference's own projection. That card is
# not the note shape of the generic view: it is the plain card the reference measures for a role the profile does not draw (a rectangle without icon or type text, the
# type column still reserved: 26 wide), at the cell its element takes in the 3-column grid of 236 x 156 elements (cells 300 x 220). Only its height is used here; the
# reference keeps its primitives, drawn where that grid puts it, so the note's primitives are those of the card at that cell (DDN findings: the scene of a note is the
# projection's card, not a drawing of the profile).

NOTE_TYPE_COLUMN = 26.0
CELL_W, CELL_H = 236.0, 156.0


def _note_card(record: parse.Record, appearance: Mapping[str, Any], view: parse.Record, x: float, y: float) -> dict[str, Any]:
    from . import fonts, roles, scene as host
    from .card import STATUS_FILL, STATUS_OTHER, cut_lines, _words
    title = record.props.get('title')
    spec = host._card_spec(record, appearance, view.props, None)
    text = str(title) if isinstance(title, str) else record.id
    size = float(spec.size)
    measure = lambda t: fonts.text_width(t, spec.font, size, 600)
    role_width = NOTE_TYPE_COLUMN + 12                  # the reference's width is the text's plus 86: the 26 wide type column and 12, plus 48 (not the card chapter's 30 minimum)
    widest = measure(text)
    width = max(248.0, min(360.0, widest + role_width + 48))
    longest_word = max((measure(w) for w in _words(text)), default=0.0)
    width = max(width, longest_word + role_width + 48)
    if spec.width is not None:
        width = float(spec.width)
    offset = 14 + NOTE_TYPE_COLUMN + 12
    title_width = max(8.0, width - 14 - offset)
    lines = cut_lines(text, title_width, measure, 64, width >= spec.widest or spec.width is not None)[0]
    header = max(48.0, 18 + len(lines) * size * 1.25)
    height = float(spec.height) if spec.height is not None else max(60.0, header + 8)
    stroke = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [box(x, y, width, height, spec.fill, stroke, spec.outline_width)]
    for i, line in enumerate(lines):
        prims.append(label(line, x + offset, y + 18 + 0.8 * size + 1.25 * size * i, size, {'font-weight': 600}))
        prims[-1]['runs'][0]['style']['fill'] = spec.text_colour
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    return item(record.id, bounds(x, y, width, height), prims)


def note_items(view: parse.Record, document: Mapping[str, Any], x: float, top: float) -> list[dict[str, Any]]:
    """The notes stand at ``x``, the first at ``top`` and each 20 below the one above, 220 wide and as high as their card (80 when it has none)."""
    from . import scene as host
    elements, _links = selected_records(view, document)
    if not any(r.role == 'note' for r in elements):
        return []
    selection = view.props.get('selection')
    include = selection.get('include') if isinstance(selection, Mapping) else None
    order = [i.get('id') for i in (include.get('items') if isinstance(include, Mapping) else None) or [] if isinstance(i, Mapping)]
    by_id = {r.id: r for r in elements}
    chosen = [by_id[i] for i in order if i in by_id] if order else elements
    appearance = {u['target']: u['props'] for u in view.uses}
    settings = host._layout_settings(view.props, str(view.props.get('profile') or view.role))
    columns = max(1, settings.columns)
    out: list[dict[str, Any]] = []
    y = top
    for index, record in enumerate(chosen):
        if record.role != 'note':
            continue
        cx = 32.0 + (index % columns) * (CELL_W + settings.gap)
        cy = 64.0 + (index // columns) * (CELL_H + settings.row_gap)
        card = _note_card(record, appearance.get(record.id, {}), view, cx, cy)
        height = card['bounds']['height'] or 80
        b = bounds(x, y, 220.0, height)
        y += height + 20
        out.append({**card, 'bounds': b})
    return out


def note_cards(view: parse.Record, chosen: Sequence[parse.Record], appearance: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """The card of every note of a view, at the cell its element takes in the generic grid of the selection (finding 133): the reference keeps this card as the
    note's drawing in every diagram type, while the item's box stands where the diagram's own chapter puts it."""
    from . import scene as host
    settings = host._layout_settings(view.props, str(view.props.get('profile') or view.role))
    columns = max(1, settings.columns)
    out: dict[str, dict[str, Any]] = {}
    for index, record in enumerate(chosen):
        if record.role == 'note':
            out[record.id] = _note_card(record, appearance.get(record.id, {}), view, 32.0 + (index % columns) * (CELL_W + settings.gap), 64.0 + (index // columns) * (CELL_H + settings.row_gap))
    return out
