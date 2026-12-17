##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The column sheets of the Agile ceremonies (``rendering-review.md``, ``rendering-retro.md``, ``rendering-dod.md``): a header band, columns of cards, plain links
between facing card edges, a caption and notes at the right.

The three sheets share every number (columns 224 wide and 24 apart, cards 208 wide, 46 high column heads, 8 between cards); they differ in their words, their kinds,
the fields a card shows and the colour of a card. Each module (``proc_review``, ``proc_retro``, ``proc_dod``) gives a :class:`Sheet` that carries those differences and
calls :func:`build`. Reference: ``reviewSheet``, ``retroBoard`` and ``dodSheet`` in ``graph-profiles.ts``."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from . import fonts, parse
from .card import _words as card_words, cut_lines
from .relations import label_width
from .sequence import _fmt, _label, _line, _path

COL_W, GAP, PAD, CPAD, HEAD, CARD_GAP, MIN_CARD, EMPTY, BAND_GAP = 224.0, 24.0, 10.0, 8.0, 46.0, 8.0, 44.0, 40.0, 20.0
CARD_W = COL_W - 2 * CPAD
INK = '#1f2933'
SLATE, LINE, RED, RULE, PALE = '#64748b', '#94a3b8', '#b91c1c', '#cbd5e1', '#f8fafc'
BLUE, GREEN, AMBER, VIOLET = '#1d4ed8', '#15803d', '#b45309', '#7e22ce'
PALE_BLUE, PALE_GREEN, PALE_AMBER, PALE_VIOLET = '#eff6ff', '#f0fdf4', '#fffbeb', '#faf5ff'
DASH = '4 3'
IDENTITY = [1, 0, 0, 1, 0, 0]


@dataclass
class Entry:
    """One entry of a sheet: its record, its words and the fields that count for its kind."""
    key: str
    record: parse.Record
    title: str
    kind: str
    note: str
    fields: dict[str, str] = field(default_factory=dict)


@dataclass
class Sheet:
    """What differs between the sheets."""
    metadata: str                                                   # the metadata block of an entry: x_review, x_retro, x_dod
    kinds: Sequence[tuple[str, str]]                                # (kind, column heading), in column order
    count_columns: int                                              # the columns of the width of the band, without Unsorted
    fields: Callable[[str, Mapping[str, str]], dict[str, str]]      # the fields that count for a kind
    small: Callable[[Entry], list[str]]                             # the small lines of a card, before the note
    colours: Callable[[Entry], tuple[str, str]]                     # fill and outline of a card
    header: Callable[[float, float, float, Mapping[str, str]], tuple[float, list[dict[str, Any]]]]      # (left, top, width, options) -> (height, primitives)
    caption: Callable[[Sequence[Entry]], str]
    links: Sequence[tuple[str, str]]
    options: Sequence[str]
    mark: Callable[[Entry, float, float], list[dict[str, Any]]] | None = None       # extra primitives of a card (the author's tick)
    mark_room: float = 0.0


def text(value: Any) -> str:
    """A text is trimmed; anything that is not text, or is empty after trimming, is absent."""
    return value.strip() if isinstance(value, str) else ''


def wrap(value: str, limit: float, size: float) -> list[str]:
    """Section 2: a word is added to the line while the estimate of the line is no more than the limit; a text with no words is one empty line."""
    lines: list[str] = []
    current = ''
    for word in value.split():
        if current and label_width(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines or ['']


def cut(value: str, limit: float, size: float) -> str:
    """Remove the last two characters and add an ellipsis while the estimate is more than the limit."""
    shown = value
    while len(shown) > 1 and label_width(shown, size) > limit:
        shown = shown[:-2] + '…'
    return shown


def rounded(x: float, y: float, w: float, h: float, fill: str, stroke: str, radius: float, width: float, dash: str | None = None) -> dict[str, Any]:
    r = min(radius, w / 2, h / 2)
    f = _fmt
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r), f(x), f(y + h), f(x), f(y + h - r),
            f(y + r), f(x), f(y), f(x + r), f(y)))
    return _path(d, stroke, width, fill, dash)


def label(value: str, x: float, y: float, size: float, **style: Any) -> dict[str, Any]:
    """The text primitive of the reference ``label``: size, ink, then the extra style in the order given."""
    prim = _label(value, x, y, size)
    run = prim['runs'][0]
    for name in ('text-anchor', 'font-weight', 'opacity'):
        key = name.replace('-', '_')
        if key in style:
            run['style'][name] = style[key]
    return prim


def count(n: int) -> str:
    return '1 entry' if n == 1 else '%d entries' % n


def _item(target: str, layer: str, bounds: Mapping[str, float], prims: list[dict[str, Any]]) -> dict[str, Any]:
    return {'target': target, 'layer': layer, 'bounds': dict(bounds), 'transform': list(IDENTITY), 'primitives': prims}


def _meta(record: parse.Record, key: str) -> Mapping[str, Any]:
    block = record.props.get('metadata')
    value = block.get(key) if isinstance(block, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def _selected(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[parse.Record]]:
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    selection = view.props.get('selection')
    include = selection.get('include') if isinstance(selection, Mapping) else None
    ids = [i.get('id') for i in (include.get('items') if isinstance(include, Mapping) else None) or [] if isinstance(i, Mapping)]
    nodes = [elements[i] for i in ids if i in elements] if ids else list(elements.values())
    relations = [r for r in document['records'] if r.kind == 'relation' and (not ids or r.id in ids)]
    return nodes, relations


def build(sheet: Sheet, view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]
          ) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    nodes, relations = _selected(view, document)
    objects = [n for n in nodes if n.role == 'object']
    notes = [n for n in nodes if n.role == 'note']
    if not nodes:
        return [], None
    projection = view.props.get('projection')
    given = projection.get('options') if isinstance(projection, Mapping) else None
    options = {name: text(given.get(name)) if isinstance(given, Mapping) else '' for name in sheet.options}
    entries: list[Entry] = []
    for node in objects:
        meta = _meta(node, sheet.metadata)
        kind = text(meta.get('kind'))
        if kind not in {k for k, _h in sheet.kinds}:
            kind = ''
        raw = {name: text(meta.get(name)) for name in meta}
        title = node.props.get('title')
        entries.append(Entry(node.id, node, title if isinstance(title, str) else str(node.props.get('name') or node.id), kind, text(meta.get('note')), sheet.fields(kind, raw)))
    columns: list[tuple[str | None, str, list[Entry]]] = [(k, h, [e for e in entries if e.kind == k]) for k, h in sheet.kinds]
    if any(not e.kind for e in entries):
        columns.append((None, 'Unsorted', [e for e in entries if not e.kind]))
    width = sheet.count_columns * COL_W + (sheet.count_columns - 1) * GAP
    left, top = 20.0, 64.0
    header_height, head_prims = sheet.header(left, top, width, options)
    items = [_item('view', 'content', {'x': left, 'y': top, 'width': width, 'height': header_height}, head_prims)]
    cards: dict[str, tuple[Entry, list[str], list[str], float]] = {}
    for _kind, _heading, members in columns:
        for e in members:
            room = CARD_W - 2 * PAD - (sheet.mark_room if sheet.mark is not None and e.fields.get('checked') else 0.0)
            lines = [line for part in [*sheet.small(e), *([e.note] if e.note else [])] for line in wrap(part, CARD_W - 2 * PAD, 11)]
            title_lines = wrap(e.title, room, 14)
            height = max(MIN_CARD, PAD + 18 * len(title_lines) + (4 + 14 * len(lines) if lines else 0) + PAD)
            cards[e.key] = (e, title_lines, lines, height)

    def body(members: Sequence[Entry]) -> float:
        return sum(cards[e.key][3] + CARD_GAP for e in members) if members else EMPTY

    col_h = HEAD + CARD_GAP + max(body(m) for _k, _h, m in columns)
    col_top = top + header_height + BAND_GAP
    boxes: dict[str, tuple[float, float, float, float]] = {}
    column_items: list[dict[str, Any]] = []
    card_items: list[dict[str, Any]] = []
    for index, (kind, heading, members) in enumerate(columns):
        x = left + index * (COL_W + GAP)
        prims = [rounded(x, col_top, COL_W, col_h, PALE, RULE, 8, 1, None if kind else DASH), label(heading, x + PAD, col_top + 21, 13, font_weight=600),
                 label(count(len(members)), x + PAD, col_top + 39, 12, opacity=0.8)]
        if not members:
            prims.append(label('No entries written', x + COL_W / 2, col_top + HEAD + CARD_GAP + 25, 12, text_anchor='middle', opacity=0.7))
        column_items.append(_item('view', 'content', {'x': x, 'y': col_top, 'width': COL_W, 'height': col_h}, prims))
        y = col_top + HEAD + CARD_GAP
        for e in members:
            _e, title_lines, lines, height = cards[e.key]
            cx = x + CPAD
            boxes[e.key] = (cx, y, CARD_W, height)
            fill, stroke = sheet.colours(e)
            cp = [rounded(cx, y, CARD_W, height, fill, stroke, 6, 1.5, None if e.kind else DASH)]
            if sheet.mark is not None:
                cp.extend(sheet.mark(e, cx, y))
            for i, line in enumerate(title_lines):
                if line:
                    cp.append(label(line, cx + PAD, y + PAD + 14 + 18 * i, 14, font_weight=600))
            for i, line in enumerate(lines):
                cp.append(label(line, cx + PAD, y + PAD + 18 * len(title_lines) + 4 + 11 + 14 * i, 11, opacity=0.7))
            card_items.append(_item(e.key, 'content', {'x': cx, 'y': y, 'width': CARD_W, 'height': height}, cp))
            y += height + CARD_GAP
    by_key = {e.key: e for e in entries}
    link_items: list[dict[str, Any]] = []
    for rel in relations:
        if len(rel.endpoints) < 2 or rel.endpoints[0] not in by_key or rel.endpoints[1] not in by_key:
            continue
        a, z = boxes[rel.endpoints[0]], boxes[rel.endpoints[1]]
        allowed = (by_key[rel.endpoints[0]].kind, by_key[rel.endpoints[1]].kind) in set(sheet.links)
        sx = a[0] if a[0] > z[0] else a[0] + a[2] if a[0] < z[0] else a[0] + a[2] / 2
        ex = z[0] + z[2] if a[0] > z[0] else z[0] if a[0] < z[0] else z[0] + z[2] / 2
        sy, ey = a[1] + a[3] / 2, z[1] + z[3] / 2
        if not allowed:
            diagnostics.append({'code': 'DDN-%s-LINK' % sheet.metadata[2:].upper(), 'target': rel.id})
        link_items.append(_item(rel.id, 'relations', {'x': min(sx, ex), 'y': min(sy, ey), 'width': abs(ex - sx), 'height': abs(ey - sy)},
                                [_line((sx, sy), (ex, ey), SLATE if allowed else RED, 1.5, None if allowed else DASH)]))
    caption = sheet.caption(entries)
    cw = label_width(caption, 13) + 16
    cy = col_top + col_h + 24
    caption_item = _item('view', 'content', {'x': left, 'y': cy, 'width': cw, 'height': 28.0},
                         [rounded(left, cy, cw, 28.0, PALE, LINE, 6, 1), label(caption, left + 8, cy + 19, 13, font_weight=600)])
    right = left + len(columns) * COL_W + (len(columns) - 1) * GAP
    note_items = placed_notes(view, nodes, notes, right + 24, top)
    return [*items, *column_items, *link_items, *card_items, caption_item, *note_items], None


def placed_notes(view: parse.Record, nodes: Sequence[parse.Record], notes: Sequence[parse.Record], x: float, top: float) -> list[dict[str, Any]]:
    """Notes stand 24 right of the last column, 220 wide, 20 apart and as high as the note is; each keeps the drawing the view's generic card gives it."""
    out: list[dict[str, Any]] = []
    y = top
    for note in notes:
        prims, height = generic_note(view, nodes.index(note), note)
        height = height or 80.0
        b = {'x': x, 'y': y, 'width': 220.0, 'height': height}
        out.append(_item(note.id, 'content', b, prims or [{'kind': 'rect', 'bounds': dict(b), 'paint': {'fill': '#fff7d6', 'stroke': '#d4b84a', 'stroke-width': 1}}]))
        y += height + 20
    return out


STATUS_DOT = {'accepted': '#15803d', 'in-review': '#7c3aed', 'in-progress': '#2563eb'}


def generic_note(view: parse.Record, index: int, note: parse.Record) -> tuple[list[dict[str, Any]], float]:
    """The card a note has in a view that is not a native one (``project-core.ts``: the standard card), placed where the view puts the ``index``-th element before any layout
    (32 + 300 a column, 64 + 220 a row, three columns). The reference keeps those primitives where they were drawn and moves only the item, so they are not moved."""
    from .scene import _card_spec, _num, _path as _prop
    appearance = {u['target']: u['props'] for u in view.uses}.get(note.id, {})
    spec = _card_spec(note, appearance, view.props, None)
    pos = _prop(appearance, 'position') or note.props.get('position')
    px, py = (_num(pos.get('x')), _num(pos.get('y'))) if isinstance(pos, Mapping) else (None, None)
    x = float(px) if px is not None else 32.0 + (index % 3) * 300
    y = float(py) if py is not None else 64.0 + (index // 3) * 220
    size = float(spec.size)
    measure = lambda value: fonts.text_width(value, spec.font, size, 600)
    role_width = min(130.0, max(38.0, fonts.text_width(note.role, 'monospace', 9, 400) + 12))
    widest = max((measure(line) for line in spec.title.split('\u2028')), default=0.0)
    longest = max((measure(w) for w in card_words(spec.title)), default=0.0)
    width = min(spec.widest, max(max(248.0, min(360.0, widest + role_width + 48)), longest + role_width + 48, spec.min_width))
    if spec.width is not None:
        width = float(spec.width)
    lines, _dropped, _cut = cut_lines(spec.title, max(20.0, width - role_width - 44), measure, 64, spec.width is not None or width >= spec.widest)
    header = max(40.0, 18 + len(lines) * size * 1.25)
    height = float(spec.height) if spec.height is not None else min(spec.tallest, max(60.0, header + 8))
    fill, stroke = spec.fill, spec.border or spec.symbol
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': spec.outline_width}}]
    for i, line in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': x + 14 + role_width, 'y': y + 18 + size * 0.8 + i * size * 1.25, 'fontKey': spec.font,
                                                'style': {'font-size': size, 'fill': spec.text_colour, 'font-weight': 600}}]})
    status = str(note.props.get('status') or spec.status or 'draft')
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7.0, 'height': 7.0},
                  'paint': {'fill': STATUS_DOT.get(status, '#d97706'), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': status}})
    return prims, height
