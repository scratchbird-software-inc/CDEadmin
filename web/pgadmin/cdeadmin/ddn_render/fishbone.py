##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Fishbone (cause and effect) diagrams (``rendering-fishbone.md``): a spine to the effect, category bones sloping onto it, causes along each bone."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from . import parse, relations
from .sequence import _fmt, _label, _line, _path, _polygon, method_caption

PROFILES = ('fishbone.basic@1',)
ROLES = ('quality.effect', 'quality.category', 'quality.cause')
NOTE = 'Possible causes, not proven causality · branches are source relationships · repeated appearances retain one identity.'
SLOPE, INDENT = 0.5, 28.0
INK_BONE = '#334155'


@dataclass
class Branch:
    record: parse.Record
    edge: parse.Record
    level: int
    children: list['Branch'] = field(default_factory=list)
    rows: int = 1
    row: int = 0
    y: float = 0.0
    width: float = 0.0
    index: int = 0


def note(items: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The view's own footnote (section 4), under everything drawn."""
    return method_caption(items, NOTE)


def _scale(record: parse.Record, appearance: Mapping[str, Any]) -> float:
    for source in (appearance, record.props):
        style = source.get('style') if isinstance(source, Mapping) else None
        size = style.get('font_size') if isinstance(style, Mapping) else None
        if isinstance(size, (int, float)):
            return max(0.25, float(size) / 16)
    return 1.0


def _box(label: str, size: float, x: float, y: float, align: str) -> dict[str, float]:
    bx, by, bw, bh = relations.label_box(label, x, y, size, align)
    return {'x': bx, 'y': by, 'width': bw, 'height': bh}


def build(nodes: Sequence[parse.Record], edges: Sequence[parse.Record], appearance: Mapping[str, Mapping[str, Any]], effect_style: Mapping[str, Any],
          bone_colour: Callable[[parse.Record], str], diagnostics: list[dict[str, Any]], captions: bool = False,
          page: str = '#fff') -> list[dict[str, Any]] | None:
    effect = next((n for n in nodes if n.role == 'quality.effect'), None)
    if effect is None:
        diagnostics.append({'code': 'fishbone-effect-missing'})
        return None
    by_id = {n.id: n for n in nodes}
    incoming: dict[str, list[tuple[parse.Record, parse.Record]]] = {}
    for e in edges:
        if len(e.endpoints) >= 2 and e.endpoints[0] in by_id and e.endpoints[1] in by_id:
            incoming.setdefault(e.endpoints[1], []).append((by_id[e.endpoints[0]], e))
    counter = [0]
    limited = [False]

    def expand(node: parse.Record, edge: parse.Record, level: int, ancestors: frozenset[str]) -> Branch | None:
        if node.id in ancestors or level > 4 or counter[0] >= 250:
            limited[0] = True
            return None
        idx = counter[0]
        counter[0] += 1
        nxt = ancestors | {node.id}
        kids = [b for b in (expand(n, e, level + 1, nxt) for n, e in incoming.get(node.id, [])) if b is not None]
        return Branch(node, edge, level, kids, 1 + sum(k.rows for k in kids), index=idx)

    cats = [b for b in (expand(n, e, 0, frozenset({effect.id})) for n, e in incoming.get(effect.id, [])) if b is not None]
    if limited[0]:
        diagnostics.append({'code': 'fishbone-bounded-traversal'})

    def fs(b: Branch) -> float:
        return _scale(b.record, appearance.get(b.record.id, {}))

    def text_w(b: Branch) -> float:
        return relations.label_width(str(b.record.props.get('title') or b.record.id), (17 if b.level == 0 else 14) * fs(b))

    max_rows = max([1] + [c.rows - 1 for c in cats])
    row_h = max([44.0] + [30 * _scale(n, appearance.get(n.id, {})) for n in nodes])
    half = max(260.0, (max_rows + 1) * row_h)
    top = max([100.0] + [17 * fs(c) + 76 for c in cats])
    spine_y = top + half
    for k, cat in enumerate(cats):
        above = k % 2 == 0
        step = half / max(2, cat.rows)
        first = top if above else spine_y
        row = [1]

        def assign(b: Branch) -> None:
            if above:
                b.row = row[0]
                row[0] += 1
            for ch in (b.children if above else list(reversed(b.children))):
                assign(ch)
            if not above:
                b.row = row[0]
                row[0] += 1
            b.y = first + b.row * step

        for ch in (cat.children if above else list(reversed(cat.children))):
            assign(ch)

        def measure(b: Branch) -> float:
            child_w = max([0.0] + [measure(c) for c in b.children])
            dist = max([0.0] + [abs(c.y - b.y) for c in b.children])
            b.width = max(text_w(b) + 12, INDENT + child_w + dist * SLOPE + 16 if b.children else 0.0)
            return b.width

        for ch in cat.children:
            measure(ch)
        cat.width = max([220.0, text_w(cat) / 2 + 24] + [c.width + 32 for c in cat.children])
    ncols = (len(cats) + 1) // 2
    margins = [max([44.0] + [text_w(c) / 2 + 24 - half * SLOPE for c in cats[i * 2:i * 2 + 2]]) for i in range(ncols)]
    widths = [max(cats[i * 2].width, cats[i * 2 + 1].width if i * 2 + 1 < len(cats) else 0.0) + half * SLOPE + margins[i] for i in range(ncols)]
    ex, ey, ew, eh = 40.0 + sum(widths) + 48, spine_y - 50, 240.0, 100.0
    items: list[dict[str, Any]] = []
    title = _label(str(effect.props.get('title') or effect.id), ex + ew / 2, ey + eh / 2 + 5, 15, 'middle')
    title['runs'][0]['style']['font-weight'] = 600
    items.append({'target': effect.id, 'layer': 'content', 'bounds': {'x': ex, 'y': ey, 'width': ew, 'height': eh}, 'transform': [1, 0, 0, 1, 0, 0],
                  'primitives': [{'kind': 'rect', 'bounds': {'x': ex, 'y': ey, 'width': ew, 'height': eh}, 'paint': {'fill': effect_style['fill'], 'stroke': effect_style['stroke'],
                                                                                                                   'stroke-width': 1.5}}, title]})
    first_edge = cats[0].edge if cats else effect
    colour = bone_colour(first_edge)
    s0, s1 = (40.0, spine_y), (ex, spine_y)
    head = _polygon([s1, (s1[0] - 13, s1[1] + 7), (s1[0] - 13, s1[1] - 7)], colour, colour)
    items.append({'target': effect.id, 'layer': 'relations', 'bounds': {'x': s0[0] - 8, 'y': spine_y - 8, 'width': s1[0] - s0[0] + 16, 'height': 17.0}, 'transform': [1, 0, 0, 1, 0, 0],
                  'primitives': [_line(s0, s1, colour, 2.4), head]})

    def dash_of(edge: parse.Record) -> str | None:
        stroke = edge.props.get('stroke')
        value = stroke.get('dash') if isinstance(stroke, Mapping) else None
        return {'dashed': '6 4', 'dotted': '2 3'}.get(value, value if isinstance(value, str) and value != 'solid' else None)

    def add_label(b: Branch, x: float, y: float, category: bool = False) -> None:
        size = (17 if category else 14)
        text = str(b.record.props.get('title') or b.record.id)
        lab = _label(text, x, y, size, 'middle' if category else 'start')
        if category:
            lab['runs'][0]['style']['font-weight'] = 700
        box = _box(text, size * fs(b), x, y, 'middle' if category else 'start')
        items.append({'target': b.record.id, 'layer': 'content', 'bounds': box, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': [lab]})

    def add_bone(b: Branch, pts: list[tuple[float, float]]) -> None:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        d = 'M' + 'L'.join('%s,%s' % (_fmt(x), _fmt(y)) for x, y in pts)
        bounds = {'x': min(xs) - 4, 'y': min(ys) - 4, 'width': max(xs) - min(xs) + 8, 'height': max(ys) - min(ys) + 8}
        prims = [_path(d, bone_colour(b.edge), 1.8 if b.level == 0 else 1.2, dash=dash_of(b.edge))]
        vis = appearance.get(b.edge.id, {}).get('label')
        shown = captions or (isinstance(vis, Mapping) and vis.get('visible') is True)
        text = str(b.edge.props.get('title') or b.edge.props.get('name') or '') if shown else ''
        if text:
            cx, cy = (pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2 + 17
            tb = _box(text, 11, cx, cy, 'middle')
            prims.append({'kind': 'rect', 'bounds': dict(tb), 'paint': {'fill': page, 'stroke': 'none', 'stroke-width': 0}})
            prims.append(_label(text, cx, cy, 11, 'middle'))
            right, bottom = max(bounds['x'] + bounds['width'], tb['x'] + tb['width']), max(bounds['y'] + bounds['height'], tb['y'] + tb['height'])
            bounds['x'], bounds['y'] = min(bounds['x'], tb['x']), min(bounds['y'], tb['y'])
            bounds['width'], bounds['height'] = right - bounds['x'], bottom - bounds['y']
        items.append({'target': b.edge.id, 'layer': 'relations', 'bounds': bounds, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})

    left_col = 40.0
    for k, cat in enumerate(cats):
        if k and k % 2 == 0:
            left_col += widths[k // 2 - 1]
        above = k % 2 == 0
        col = k // 2
        joint = (left_col + widths[col] - margins[col], spine_y)
        tip = (joint[0] - half * SLOPE, top if above else spine_y + half)
        add_label(cat, tip[0], tip[1] + (-28 if above else 34), True)
        add_bone(cat, [tip, joint])

        def draw(b: Branch, left: float, end: tuple[float, float], span: float | None = None) -> None:
            span = b.width if span is None else span
            start, elbow = (left, b.y), (left + span, b.y)
            add_label(b, left, b.y - 8)
            add_bone(b, [start, end] if b.level == 1 else [start, elbow, end])
            child_span = max([0.0] + [c.width for c in b.children])
            for c in b.children:
                cl = left + INDENT
                draw(c, cl, (cl + child_span + abs(c.y - b.y) * SLOPE, b.y), child_span)

        for b in cat.children:
            frac = (b.y - tip[1]) / (joint[1] - tip[1])
            draw(b, left_col, (tip[0] + (joint[0] - tip[0]) * frac, b.y))
    footnote = note(items)
    if footnote:
        items.append(footnote)
    return items
