##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Interrelationship diagrams, ``irel.diagram@1`` (``rendering-interrelationship.md``): the issues as boxes on a circle in the order written, an arrow for each
influence (a straight line, or an arc when the two issues influence each other), the badges ``out n`` / ``in m`` on each box and a caption.

The helpers at the top (the label estimate, wrapping, the rounded outline, the notes) are shared with ``proc_pdpc``; they follow the same chapters (section 2 of
``rendering-five-whys.md``: the label estimate of ``rendering-labels.md``)."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import jsmath, parse, relations

INK = '#1f2933'
SLATE = '#64748b'
Point = tuple[float, float]


def fmt(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def js_round(value: float) -> float:
    """``Math.round(v * 100) / 100`` (halves go up)."""
    return math.floor(value * 100 + 0.5) / 100


def estimate(text: str, size: float) -> float:
    return relations.label_width(text, size)


def wrap(text: str, limit: float, size: float) -> list[str]:
    """Words are added to a line while its estimate is no more than the limit; a text with no words is one empty line."""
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


def rounded(x: float, y: float, w: float, h: float, r: float, fill: str, stroke: str, width: float) -> dict[str, Any]:
    r = min(r, w / 2, h / 2)
    f = fmt
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h),
            f(x + r), f(x), f(y + h), f(x), f(y + h - r), f(y + r), f(x), f(y), f(x + r), f(y)))
    return {'kind': 'path', 'd': d, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}


def path(d: str, fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'path', 'd': d, 'paint': paint}


def line(a: Point, b: Point, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    return path('M%s,%sL%s,%s' % (fmt(a[0]), fmt(a[1]), fmt(b[0]), fmt(b[1])), 'none', stroke, width, dash)


def polygon(points: Sequence[Point], fill: str, stroke: str, width: float) -> dict[str, Any]:
    return path('M' + 'L'.join('%s,%s' % (fmt(x), fmt(y)) for x, y in points) + 'Z', fill, stroke, width)


def text(value: str, x: float, y: float, size: float, extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': INK}
    if extra:
        style.update(extra)
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': 'sans', 'style': style}]}


def item(target: str, layer: str, bounds: Mapping[str, float], primitives: list[dict[str, Any]]) -> dict[str, Any]:
    return {'target': target, 'layer': layer, 'bounds': {k: bounds[k] for k in ('x', 'y', 'width', 'height')}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': primitives}


def members(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[parse.Record]]:
    """The elements (in the order of the view's selection, or as written) and the relations the view shows."""
    selection = ((view.props.get('selection') or {}).get('include') or {}) if isinstance(view.props.get('selection'), Mapping) else {}
    selected = [i.get('id') for i in (selection.get('items') or []) if isinstance(i, Mapping)] if isinstance(selection, Mapping) else []
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    chosen = [elements[i] for i in selected if i in elements] if selected else list(elements.values())
    relations_ = [r for r in document['records'] if r.kind == 'relation' and (not selected or r.id in selected)]
    return chosen, relations_


def setting(record: parse.Record, key: str) -> Mapping[str, Any]:
    meta = record.props.get('metadata')
    value = meta.get(key) if isinstance(meta, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def _note_layout(spec: Any) -> dict[str, Any]:
    """The size of a note the reference draws in these diagrams: the card rules without the type column (the text starts 38 after the left edge), the same
    widths and line breaks, 60 at the least, and a plain rectangle in the picture's own coordinates."""
    from . import card
    size = float(spec.size)
    measure = lambda t: card._measure(spec.font, size, 600)(t)
    widest = max((measure(row) for row in spec.title.split(card.LINE_BREAK)), default=0.0)
    longest = max((measure(w) for w in card._words(spec.title.replace(card.LINE_BREAK, ' '))), default=0.0)
    width = max(248.0, min(360.0, widest + 38 + 48))
    width = max(width, longest + 38 + 48)
    rows = card.cut_lines(spec.title, max(20.0, width - 38 - 44), measure, 64, False)[0]
    header = max(40.0, 18 + len(rows) * size * 1.25)
    return {'width': width, 'height': max(60.0, header + 8), 'rows': rows, 'size': size}


def note_items(view: parse.Record, document: Mapping[str, Any], notes: Sequence[parse.Record], right: float, top: float) -> list[dict[str, Any]]:
    """Each note stands at ``x = right + 24``, ``y = top``, 220 wide and as high as its own card; the next is 20 below. The note keeps the primitives of the card
    the reference gives it: a plain rectangle in the grid cell of the view's generic layout (cells 300 by 220 from (32, 64), three columns, by the note's place among the
    elements; the cell size and the 38 text offset are inferred from the reference scenes, not stated in the chapters)."""
    if not notes:
        return []
    from . import card, scene
    chosen, _relations = members(view, document)
    appearance = {u['target']: u['props'] for u in view.uses}
    specs = {r.id: scene._card_spec(r, appearance.get(r.id, {}), view.props, None) for r in chosen}
    sizes = {r.id: _note_layout(specs[r.id]) for r in chosen if r.role == 'note'}
    slot = {r.id: i for i, r in enumerate(chosen)}
    out: list[dict[str, Any]] = []
    y = top
    for note in notes:
        spec, n = specs[note.id], sizes[note.id]
        gx, gy = 32.0 + (slot[note.id] % 3) * 300.0, 64.0 + (slot[note.id] // 3) * 220.0       # the reference's own cell (236 by 156 and a gap of 64) in three columns
        w, h = n['width'], n['height']
        prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': gx, 'y': gy, 'width': w, 'height': h}, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': spec.outline_width}}]
        for i, row in enumerate(n['rows']):
            prims.append({'kind': 'text', 'runs': [{'text': row, 'x': gx + 52, 'y': gy + 18 + 0.8 * n['size'] + 1.25 * n['size'] * i, 'fontKey': spec.font,
                                                    'style': {'font-size': n['size'], 'fill': spec.text_colour, 'font-weight': 600}}]})
        prims.append({'kind': 'ellipse', 'bounds': {'x': gx + w - 17, 'y': gy + 9, 'width': 7, 'height': 7},
                      'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
        out.append(item(note.id, 'content', {'x': right + 24, 'y': y, 'width': 220.0, 'height': h}, prims))
        y += h + 20
    return out


# ---- the diagram ---------------------------------------------------------------------------------------------------------------------------------------

W, PAD, TITLE, TITLE_LINE, NOTE, NOTE_LINE = 168.0, 10.0, 13.0, 17.0, 11.0, 14.0
BADGE_W, BADGE_H, MIN_H, OFFSET, HEAD, HEAD_HALF, LABEL_H = 52.0, 18.0, 64.0, 64.0, 10.0, 4.0, 18.0


def _edge_point(box: Mapping[str, float], toward: Point) -> Point:
    mx, my = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    dx, dy = toward[0] - mx, toward[1] - my
    t = min(box['width'] / 2 / abs(dx) if dx else math.inf, box['height'] / 2 / abs(dy) if dy else math.inf)
    return js_round(mx + dx * t), js_round(my + dy * t)


def _plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def _issue(code: str, message: str, key: str | None) -> dict[str, Any]:
    """``completeProfileDiagnostics``: DDN-IREL-SELF is an error, the others are warnings; nothing is only missing, so nothing is marked ``incomplete``."""
    return {'code': code, 'severity': 'error' if code == 'DDN-IREL-SELF' else 'warning', 'message': message, 'target': key}


def _diagnose(view: parse.Record, issues: list[parse.Record], relation_records: list[parse.Record], diagnostics: list[dict[str, Any]]) -> None:
    """``computeIrel`` (irel.ts): the issues of the diagram, in the order the reference finds them."""
    keys = [r.id for r in issues]
    known = set(keys)
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    degree = {k: 0 for k in keys}
    for rel in relation_records:
        if rel.role != 'sysml.trace' or len(rel.endpoints) < 2:
            continue
        a, z = rel.endpoints[0], rel.endpoints[1]
        if a not in known or z not in known:
            continue
        if a == z:
            out.append(_issue('DDN-IREL-SELF', 'An issue cannot influence itself: this influence is not drawn and not counted', rel.id))
            continue
        if (a, z) in seen:
            out.append(_issue('DDN-IREL-DUPLICATE', 'This influence is written twice; it is drawn and counted once', rel.id))
            continue
        seen.add((a, z))
        degree[a] += 1
        degree[z] += 1
    if len(keys) < 2:
        out.append(_issue('DDN-IREL-SMALL', 'An interrelationship diagram needs at least two issues', keys[0] if keys else None))
    if len(keys) > 12:
        out.append(_issue('DDN-IREL-LARGE', 'A circle of %d issues is hard to read; 12 or fewer read well' % len(keys), keys[12]))
    if len(keys) >= 2:
        for k in keys:
            if not degree[k]:
                out.append(_issue('DDN-IREL-ORPHAN', 'This issue has no influence at all: connect it to another issue or remove it', k))
    for issue in out:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen, relation_records = members(view, document)
    issues = [r for r in chosen if r.role == 'object']
    _diagnose(view, issues, relation_records, diagnostics)
    notes = [r for r in chosen if r.role == 'note']
    by_id = {r.id: r for r in issues}
    links: list[tuple[parse.Record, str, str]] = []          # the influences drawn, in the order written
    seen: set[tuple[str, str]] = set()
    for rel in relation_records:
        if rel.role != 'sysml.trace' or len(rel.endpoints) < 2:
            continue
        a, z = rel.endpoints[0], rel.endpoints[1]
        if a not in by_id or z not in by_id or a == z or (a, z) in seen:
            continue
        seen.add((a, z))
        links.append((rel, a, z))
    out_count = {r.id: 0 for r in issues}
    in_count = {r.id: 0 for r in issues}
    for _rel, a, z in links:
        out_count[a] += 1
        in_count[z] += 1
    if not issues:
        return [*note_items(view, document, notes, 0.0, 0.0)], None
    placed = []
    for r in issues:
        title = str(r.props.get('title') or '')
        note = setting(r, 'x_irel').get('note')
        title_lines = wrap(title, W - 2 * PAD, TITLE)
        note_lines = wrap(str(note), W - 2 * PAD, NOTE) if isinstance(note, str) and note else []
        height = max(MIN_H, PAD + TITLE_LINE * len(title_lines) + (4 + NOTE_LINE * len(note_lines) if note_lines else 0) + 8 + BADGE_H + PAD)
        placed.append((r, title_lines, note_lines, height))
    n = len(placed)
    max_h = max(p[3] for p in placed)
    radius = 0.0 if n < 2 else max(120.0, math.ceil((math.sqrt(W * W + max_h * max_h) + 40) / (2 * jsmath.sin(math.pi / n))))
    cx, cy = radius + W / 2, radius + max_h / 2
    boxes: dict[str, dict[str, float]] = {}
    for i, (r, _tl, _nl, height) in enumerate(placed):
        a = -math.pi / 2 + 2 * math.pi * i / n
        px, py = js_round(cx + radius * jsmath.cos(a)), js_round(cy + radius * jsmath.sin(a))
        boxes[r.id] = {'x': js_round(px - W / 2), 'y': js_round(py - height / 2), 'width': W, 'height': height}
    items: list[dict[str, Any]] = []
    pairs = {(a, z) for _rel, a, z in links}
    for rel, a_id, z_id in links:
        a, z = boxes[a_id], boxes[z_id]
        ca, cz = (a['x'] + W / 2, a['y'] + a['height'] / 2), (z['x'] + W / 2, z['y'] + z['height'] / 2)
        length = math.hypot(cz[0] - ca[0], cz[1] - ca[1])
        ux, uy = (cz[0] - ca[0]) / length, (cz[1] - ca[1]) / length
        q: Point | None = None
        if (z_id, a_id) in pairs:
            q = (js_round((ca[0] + cz[0]) / 2 - OFFSET * uy), js_round((ca[1] + cz[1]) / 2 + OFFSET * ux))
            p0, p1 = _edge_point(a, q), _edge_point(z, q)
            mid = (js_round(p0[0] / 4 + q[0] / 2 + p1[0] / 4), js_round(p0[1] / 4 + q[1] / 2 + p1[1] / 4))
            span = math.hypot(p1[0] - q[0], p1[1] - q[1])
            d = ((p1[0] - q[0]) / span, (p1[1] - q[1]) / span)
        else:
            p0, p1 = _edge_point(a, cz), _edge_point(z, ca)
            mid = (js_round((p0[0] + p1[0]) / 2), js_round((p0[1] + p1[1]) / 2))
            span = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            d = ((p1[0] - p0[0]) / span, (p1[1] - p0[1]) / span)
        base = (p1[0] - HEAD * d[0], p1[1] - HEAD * d[1])
        shape = ('M%s,%sQ%s,%s %s,%s' % (fmt(p0[0]), fmt(p0[1]), fmt(q[0]), fmt(q[1]), fmt(p1[0]), fmt(p1[1])) if q
                 else 'M%s,%sL%s,%s' % (fmt(p0[0]), fmt(p0[1]), fmt(p1[0]), fmt(p1[1])))
        prims = [path(shape, 'none', SLATE, 1.5),
                 polygon([p1, (js_round(base[0] - HEAD_HALF * d[1]), js_round(base[1] + HEAD_HALF * d[0])),
                          (js_round(base[0] + HEAD_HALF * d[1]), js_round(base[1] - HEAD_HALF * d[0]))], SLATE, SLATE, 1)]
        points = [p0, p1] + ([q] if q else [])
        left, top = min(p[0] for p in points), min(p[1] for p in points)
        right, bottom = max(p[0] for p in points), max(p[1] for p in points)
        label = rel.props.get('title')
        if isinstance(label, str) and label:
            tw = estimate(label, NOTE)
            px, py, pw = js_round(mid[0] - (tw + 10) / 2), js_round(mid[1] - LABEL_H / 2), js_round(tw + 10)
            prims += [rounded(px, py, pw, LABEL_H, 4, '#ffffff', '#cbd5e1', 1), text(label, mid[0], mid[1] + 4, NOTE, {'text-anchor': 'middle'})]
            left, top, right, bottom = min(left, px), min(top, py), max(right, px + pw), max(bottom, py + LABEL_H)
        items.append(item(rel.id, 'relations', {'x': left, 'y': top, 'width': right - left, 'height': bottom - top}, prims))
    for r, title_lines, note_lines, height in placed:
        b = boxes[r.id]
        prims = [rounded(b['x'], b['y'], W, height, 8, '#ffffff', SLATE, 1.5)]
        c = b['y'] + PAD
        for j, row in enumerate(title_lines):
            if row:
                prims.append(text(row, b['x'] + PAD, c + TITLE + TITLE_LINE * j, TITLE))
        c += TITLE_LINE * len(title_lines)
        for j, row in enumerate(note_lines):
            prims.append(text(row, b['x'] + PAD, c + 4 + NOTE + NOTE_LINE * j, NOTE, {'opacity': 0.7}))
        by = b['y'] + height - PAD - BADGE_H
        for label, bx in (('out %d' % out_count[r.id], b['x'] + PAD), ('in %d' % in_count[r.id], b['x'] + W - PAD - BADGE_W)):
            prims += [rounded(bx, by, BADGE_W, BADGE_H, 9, '#f1f5f9', SLATE, 1), text(label, bx + BADGE_W / 2, by + 13, NOTE, {'text-anchor': 'middle', 'font-weight': 600})]
        items.append(item(r.id, 'content', b, prims))
    every = list(boxes.values())
    left, right = min(b['x'] for b in every), max(b['x'] + b['width'] for b in every)
    top, bottom = min(b['y'] for b in every), max(b['y'] + b['height'] for b in every)
    caption = '%s, %s' % (_plural(len(placed), 'issue', 'issues'), _plural(len(links), 'influence', 'influences'))
    strip = {'x': left, 'y': bottom + 24, 'width': estimate(caption, 13) + 16, 'height': 28.0}
    items.append(item('view', 'content', strip, [rounded(strip['x'], strip['y'], strip['width'], 28, 6, '#f8fafc', '#94a3b8', 1), text(caption, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})]))
    items.extend(note_items(view, document, notes, right, top))
    return items, None
