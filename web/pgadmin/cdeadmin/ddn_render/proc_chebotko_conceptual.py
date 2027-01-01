##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Chebotko conceptual models, ``chebotko.conceptual@1`` (``rendering-chebotko-conceptual.md``, which changes the places and sizes of ``rendering-chen.md``).

The entities stand in one row on a common centre line, ordered so that related entities are neighbours; their attributes hang below them as ovals wide enough
for their titles. The first relationship between two neighbours is a diamond on the row; every other one is a diamond above the row, on the lowest level where
it is free, with a line to the top of each of its entities. A view with one entity keeps the sizes of the Chen chapter, and a view with a relationship of more
than two participants (an error of the profile) is drawn by the Chen module."""

from __future__ import annotations

import itertools
import math
from typing import Any, Mapping, Sequence

from . import card as card_module, chen, parse
from . import proc_shared_lii as s
from .glyph import _wrap as wrap_title
from .proc_chebotko_common import card_specs, estimate, framed, members_of, parents, status_dot, title_of
from .proc_support import line_through
from .table import Column, TableSpec

LINE, EDGE = '#475569', '#64748b'
OVAL_W, OVAL_H, OVAL_PAD, OVAL_GAP, MIN_SPAN, HANG = 135.0, 48.0, 30.0, 20.0, 155.0, 70.0
ENTITY_MIN_H, ENTITY_MAX_W, TITLE, TITLE_LINE = 72.0, 280.0, 15.0, 18.0
HALF_W, HALF_H, CAPTION, CAPTION_PAD = 58.0, 32.0, 11.0, 24.0
LEFT, TOP, CLEAR, NEED, DIAMOND_ROOM = 32.0, 64.0, 80.0, 300.0, 150.0
ABOVE, LEVEL, SELF_HALF, PORT, PORT_EDGE, GROW = 80.0, 110.0, 60.0, 34.0, 20.0, 12.0
PLACES = (0.3, 0.4, 0.5, 0.6, 0.7, 0.2, 0.8)                 # where along an arc's line its cardinality is tried
SMALL_MODEL, MAX_DEPTH = 7, 8

Point = tuple[float, float]
Rect = tuple[float, float, float, float]


class Attributes:
    """The attributes of every element (an index, so a large model is read once), with the size of each oval and the span of each row."""

    def __init__(self, elements: Mapping[str, parse.Record], own_width: bool) -> None:
        self.elements, self.own_width = elements, own_width
        self.by_parent = parents(elements)
        self.spans: dict[str, float] = {}

    def of(self, record: parse.Record) -> list[parse.Record]:
        return members_of(record, self.elements, self.by_parent)

    def width(self, record: parse.Record) -> float:
        return max(OVAL_W, math.ceil(estimate(title_of(record), 13)) + OVAL_PAD) if self.own_width else OVAL_W

    def span(self, record: parse.Record, entity: bool = False, seen: tuple[str, ...] = ()) -> float:
        """The width a row of attributes takes: an oval and its gap, or what its own attributes need; an entity has no oval of its own."""
        if len(seen) > MAX_DEPTH or record.id in seen:
            return MIN_SPAN
        if record.id not in self.spans:
            own = MIN_SPAN if entity else self.width(record) + OVAL_GAP
            self.spans[record.id] = max(own, sum(self.span(k, False, (*seen, record.id)) for k in self.of(record)))
        return self.spans[record.id]


def order_of(count: int, pairs: Sequence[tuple[int, int]]) -> list[int]:
    """Section 2: the written numbers in the order of the row; the smallest sum of distances up to seven entities, a walk along the relationships above that."""
    if count <= SMALL_MODEL:
        weights: dict[tuple[int, int], int] = {}
        for a, b in pairs:
            if a != b:
                weights[(min(a, b), max(a, b))] = weights.get((min(a, b), max(a, b)), 0) + 1
        best, chosen = math.inf, tuple(range(count))
        for order in itertools.permutations(range(count)) if weights else ():
            at = {n: i for i, n in enumerate(order)}
            total = sum(abs(at[a] - at[b]) * w for (a, b), w in weights.items())
            if total < best:
                best, chosen = total, order
        return list(chosen)
    joined: list[list[int]] = [[] for _ in range(count)]
    for a, b in pairs:
        joined[a].append(b)
        joined[b].append(a)
    out: list[int] = []
    seen = [False] * count
    for start in range(count):
        stack = [start]
        while stack:
            n = stack.pop()
            if seen[n]:
                continue
            seen[n] = True
            out.append(n)
            stack.extend(reversed([m for m in joined[n] if not seen[m]]))
    return out


def levels_of(arcs: Sequence[tuple[int, float, float]]) -> list[int]:
    """Section 6: arcs as (distance, from, to) in the written order; each takes the lowest level where its range overlaps none already there, the shortest arc
    first."""
    out = [0] * len(arcs)
    used: list[list[tuple[float, float]]] = []
    for i in sorted(range(len(arcs)), key=lambda k: arcs[k][0]):
        _, lo, hi = arcs[i]
        level = next((n for n, ranges in enumerate(used) if all(hi <= a or lo >= b for a, b in ranges)), len(used))
        if level == len(used):
            used.append([])
        used[level].append((lo, hi))
        out[i] = level
    return out


def cardinality(block: Any) -> str:
    if not isinstance(block, Mapping) or (block.get('min') is None and block.get('max') is None):
        return ''
    return '(%s,%s)' % tuple('?' if block.get(k) is None else block.get(k) for k in ('min', 'max'))


def half_size(caption: str) -> Point:
    hw = max(HALF_W, math.ceil(estimate(caption, CAPTION) / 2) + CAPTION_PAD) if caption else HALF_W
    return hw, hw * HALF_H / HALF_W


def _text(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, **{'text-anchor': 'middle', **extra})


def _entity_size(record: parse.Record, kids: Sequence[parse.Record], spec: card_module.CardSpec) -> Point:
    """The box of the card sizing (``rendering-chen.md`` section 1): as high as the card with its members would be, and not wider than 280."""
    spec.show_type, spec.native = False, False
    if kids:
        kinds = [s.deep(k.props, 'properties', 'datatype') for k in kids]
        spec.table = TableSpec([Column('name', 'Name'), Column('type', 'Type'), Column('key', 'Key')],
                               [[title_of(k), t or '', ''] for k, t in zip(kids, kinds)])
    n = card_module.layout(spec)
    return (min(ENTITY_MAX_W, n['width']) if spec.width is None else n['width']), max(ENTITY_MIN_H, n['height'])


def _cardinality_place(a: Point, b: Point, text: str, side: float, lines: Sequence[tuple[Point, Point]], own: int, texts: list[Rect]) -> Point:
    """Section 6, the cardinality of one end of an arc: the first candidate clear of the other lines and of the texts already placed."""
    w = estimate(text, CAPTION) + 4                          # the text box, grown by 2 on each side
    dx, dy = b[0] - a[0], b[1] - a[1]
    shallow = abs(dy) < abs(dx)
    found: list[tuple[Point, Rect]] = []
    for t in PLACES:
        px, py = a[0] + dx * t, a[1] + dy * t
        if shallow:
            at = (px, py - 6 - abs(dy / dx) * w / 2)
        else:
            at = (px + side * (w / 2 + 8), py + 4)
        box = (at[0] - w / 2, at[1] - CAPTION - 2, w, CAPTION + 4)
        found.append((at, box))
        if any(o[0] < box[0] + box[2] and o[0] + o[2] > box[0] and o[1] < box[1] + box[3] and o[1] + o[3] > box[1] for o in texts):
            continue
        for i, (p, q) in enumerate(lines):
            hit = None if i == own else line_through(p, (q[0] - p[0], q[1] - p[1]), box)
            if hit is not None and hit[0] <= 1 and hit[1] >= 0:
                break
        else:
            texts.append(box)
            return at
    texts.append(found[0][1])
    return found[0][0]


def _relation_item(relation: parse.Record, centre: Point, half: Point, lines: Sequence[tuple[Point, Point]],
                   texts: Sequence[tuple[str, Point]], reach: Sequence[Point]) -> dict[str, Any]:
    (cx, cy), (hw, hh) = centre, half
    prims: list[dict[str, Any]] = []
    for (p, q), (text, at) in zip(lines, texts):
        prims.append(s.line(p, q, LINE, 1.5))
        if text:
            prims.append(_text(text, at[0], at[1], CAPTION))
    prims.append(s.polygon([(cx, cy - hh), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)], '#fff', LINE, 1.5))
    if chen._x(relation, 'identifying'):
        iw, ih = hw * 50 / HALF_W, hh * 27 / HALF_H
        prims.append(s.polygon([(cx, cy - ih), (cx + iw, cy), (cx, cy + ih), (cx - iw, cy)], 'none', LINE, 1.5))
    caption = caption_of(relation)
    if caption:
        prims.append(_text(caption, cx, cy + 4, CAPTION))
    xs, ys = [cx - hw, cx + hw, *(p[0] for p in reach)], [cy - hh, cy + hh, *(p[1] for p in reach)]
    return s.item(relation.id, (min(xs) - GROW, min(ys) - GROW, max(xs) - min(xs) + 2 * GROW, max(ys) - min(ys) + 2 * GROW), prims, 'relations')


def caption_of(relation: parse.Record) -> str:
    return str(relation.props.get('title') or relation.props.get('name') or '')


def _arc_ports(arcs: Sequence[tuple[int, int]], centres: Sequence[float], widths: Sequence[float]) -> dict[tuple[int, int], float]:
    """Where each end (arc, end) meets the top of its entity: the lines to the left first (the longest first), a self relationship's two ends, the lines to
    the right (the shortest first)."""
    at: dict[int, list[tuple[int, float, int, int]]] = {}
    for i, (a, b) in enumerate(arcs):
        for end, (here, there) in enumerate(((a, b), (b, a))):
            way = there - here
            at.setdefault(here, []).append((0 if way < 0 else 1 if way == 0 else 2, way, i, end))
    out = {}
    for here, ends in at.items():
        step = min(PORT, (widths[here] - PORT_EDGE) / (len(ends) - 1)) if len(ends) > 1 else 0.0
        for k, (_, _, i, end) in enumerate(sorted(ends)):
            out[(i, end)] = centres[here] + (k - (len(ends) - 1) / 2) * step
    return out


def _relationships(found: Sequence[tuple[parse.Record, int, int]], centres: Sequence[float], sizes: Sequence[Point], middle: float, top: float,
                   arcs: Sequence[int], levels: Sequence[int]) -> list[dict[str, Any]]:
    """The relationship items in the written order. ``found`` holds (relation, place, place) with the places in the row; ``arcs`` the indexes of those drawn
    above it."""
    drawn: dict[int, dict[str, Any]] = {}
    halves = [half_size(caption_of(r)) for r, _, _ in found]
    ports = _arc_ports([(found[i][1], found[i][2]) for i in arcs], centres, [w for w, _ in sizes])
    lines: list[tuple[Point, Point]] = []
    diamonds: list[Point] = []
    for n, i in enumerate(arcs):
        _, a, b = found[i]
        hw, hh = halves[i]
        c = ((centres[a] + centres[b]) / 2, top - ABOVE - LEVEL * levels[n])
        diamonds.append(c)
        for end, place in enumerate((a, b)):
            target = (ports[(n, end)], middle - sizes[place][1] / 2)
            dx, dy = target[0] - c[0], target[1] - c[1]
            k = 1 / (abs(dx) / hw + abs(dy) / hh)
            lines.append(((c[0] + dx * k, c[1] + dy * k), target))
    placed: list[Rect] = []
    for n, i in enumerate(arcs):
        relation, a, b = found[i]
        texts = []
        for end, side in enumerate(('from', 'to')):
            text, own = cardinality(chen._x(relation, side)), 2 * n + end
            p, q = lines[own]
            outside = -1.0 if (end == 0 if a == b else q[0] < diamonds[n][0]) else 1.0
            texts.append((text, _cardinality_place(p, q, text, outside, lines, own, placed) if text else p))
        drawn[i] = _relation_item(relation, diamonds[n], halves[i], lines[2 * n:2 * n + 2], texts, [lines[2 * n][1], lines[2 * n + 1][1]])
    for i, (relation, a, b) in enumerate(found):
        if i in drawn:
            continue
        cx, hw = (centres[a] + centres[b]) / 2, halves[i][0]
        rows, texts = [], []
        for place, side in ((a, 'from'), (b, 'to')):
            way = 1 if centres[place] > cx else -1
            p, q = (cx + way * hw, middle), (centres[place] - way * sizes[place][0] / 2, middle)
            rows.append((p, q))
            texts.append((cardinality(chen._x(relation, side)), ((p[0] + q[0]) / 2, middle - 5)))
        drawn[i] = _relation_item(relation, (cx, middle), halves[i], rows, texts, [(centres[a], middle), (centres[b], middle)])
    return [drawn[i] for i in range(len(found))]


def _attribute_items(parent: parse.Record, box: Rect, attributes: Attributes, diagnostics: list[dict[str, Any]],
                     seen: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    if len(seen) > MAX_DEPTH or parent.id in seen:
        diagnostics.append({'code': 'chen-attribute-depth', 'severity': 'warning', 'target': parent.id,
                            'message': 'The attributes of this element are more than %d levels deep or contain it: they are not drawn' % MAX_DEPTH})
        return []
    out: list[dict[str, Any]] = []
    kids = attributes.of(parent)
    path = (*seen, parent.id)
    spans = [attributes.span(k, False, path) for k in kids]
    middle = (box[0] + box[2] / 2, box[1] + box[3] / 2)
    cursor = middle[0] - sum(spans) / 2
    for k, span in zip(kids, spans):
        w = attributes.width(k)
        x, y = cursor + (span - w) / 2, box[1] + box[3] + HANG
        cursor += span
        oval = (x, y, w, OVAL_H)
        prims = [s.line(chen._exit(box, (x + w / 2, y + OVAL_H / 2)), chen._exit(oval, middle), LINE, 1.5),
                 s.oval(x, y, w, OVAL_H, '#fff', EDGE, 1.3, '5 3' if chen._x(k, 'derived') else None)]
        if chen._x(k, 'multivalued'):
            prims.append(s.oval(x + 4, y + 4, w - 8, OVAL_H - 8, 'none', EDGE, 1.5))
        key = chen._x(k, 'key') or s.deep(k.props, 'content', 'key') == 'primary'
        prims.append(_text(title_of(k), x + w / 2, y + 29, 13, **({'text-decoration': 'underline'} if key else {})))
        if chen._x(k, 'partial_key'):
            prims.append(s.line((x + 18, y + 34), (x + w - 18, y + 34), LINE, 1, '4 3'))
        out.append(s.item(k.id, oval, prims))
        out.extend(_attribute_items(k, oval, attributes, diagnostics, path))
    return out


def _entity_item(record: parse.Record, box: Rect, spec: card_module.CardSpec) -> dict[str, Any]:
    x, y, w, h = box
    prims = [s.box(x, y, w, h, spec.fill, spec.border or spec.symbol, 1.5)]
    lines = wrap_title(title_of(record), w - 20, TITLE)
    rows = [_text(t, x + w / 2, y + h / 2 + 5 + (i - (len(lines) - 1) / 2) * TITLE_LINE, TITLE, **{'font-weight': 600}) for i, t in enumerate(lines)]
    prims.append({'kind': 'text', 'runs': [r for q in rows for r in q['runs']]})
    prims.append(status_dot(spec, x, y, w))
    if chen._x(record, 'weak'):
        prims.append(s.box(x + 5, y + 5, w - 10, h - 10, 'none', LINE, 1.5))
    return s.item(record.id, box, prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    from . import frame
    chosen, relations = s.selection(view, document)
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    ids = {e.id for e in chosen}
    entities = [e for e in chosen if chen._parent_id(e) not in ids]              # an attribute the view also lists stays an attribute
    place = {e.id: i for i, e in enumerate(entities)}
    specs = card_specs(view, entities)
    if any(chen._items(s.metadata(r, 'x_nary').get('ends')) for r in relations):
        def style(record: parse.Record) -> dict[str, Any]:
            spec = specs[record.id]
            return {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'status': spec.status,
                    'status_fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER)}
        layout = view.props.get('layout')
        items = chen.build(entities, relations, elements, layout if isinstance(layout, Mapping) else {}, style, diagnostics)
    else:
        row = len(entities) > 1
        attributes = Attributes(elements, row)
        written = [(r, place[r.endpoints[0]], place[r.endpoints[1]]) for r in relations
                   if row and len(r.endpoints) >= 2 and r.endpoints[0] in place and r.endpoints[1] in place]
        order = order_of(len(entities), [(a, b) for _, a, b in written])
        at = {n: i for i, n in enumerate(order)}
        line_up = [entities[n] for n in order]
        sizes = [_entity_size(e, attributes.of(e), specs[e.id]) for e in line_up]
        found = [(r, at[a], at[b]) for r, a, b in written]
        straight: dict[int, int] = {}                                            # the left place of two neighbours: its first relationship
        for i, (_, a, b) in enumerate(found):
            if abs(a - b) == 1:
                straight.setdefault(min(a, b), i)
        on_row = set(straight.values())
        arcs = [i for i in range(len(found)) if i not in on_row]
        centres: list[float] = []
        before = 0.0
        for i, e in enumerate(line_up):
            foot = max(sizes[i][0], attributes.span(e, True))
            if i == 0:
                centres.append(LEFT + (foot if row else sizes[i][0]) / 2)
            else:
                need = max(NEED, 2 * half_size(caption_of(found[straight[i - 1]][0]))[0] + DIAMOND_ROOM) if i - 1 in straight else NEED
                centres.append(centres[-1] + max((foot + before) / 2 + CLEAR, (sizes[i][0] + sizes[i - 1][0]) / 2 + need))
            before = foot
        ranges = []
        for i in arcs:
            relation, a, b = found[i]
            hw, c = half_size(caption_of(relation))[0], (centres[a] + centres[b]) / 2
            reach = (c - SELF_HALF, c + SELF_HALF) if a == b else (min(centres[a], centres[b]), max(centres[a], centres[b]))
            ranges.append((abs(a - b), min(reach[0], c - hw), max(reach[1], c + hw)))
        levels = levels_of(ranges)
        top = TOP + (ABOVE + max(levels) * LEVEL + max(half_size(caption_of(found[i][0]))[1] for i in arcs) + GROW if arcs else 0.0)
        tallest = max((h for _, h in sizes), default=0.0)
        middle = top + tallest / 2
        boxes = {e.id: (c - w / 2, middle - h / 2, w, h) for e, c, (w, h) in zip(line_up, centres, sizes)}
        items = [_entity_item(e, boxes[e.id], specs[e.id]) for e in entities]
        for e in entities:
            items += _attribute_items(e, boxes[e.id], attributes, diagnostics)
        items += _relationships(found, centres, sizes, middle, top, arcs, levels)
    if not items:
        return None
    left = min(i['bounds']['x'] for i in items)
    return framed([frame._shift(i, LEFT - left, 0.0) for i in items] if left < LEFT else items, view)
