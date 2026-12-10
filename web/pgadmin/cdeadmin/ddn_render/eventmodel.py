##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Event models (``rendering-trees.md``, part B): lanes, columns and the waypoints of the flow arrows."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse, relations
from .sequence import _label, _line

PROFILES = ('event.model@1',)
GAP, LANE_GAP = 64.0, 34.0
BACKDROP = ('#f8fafc', '#eff6ff', '#fff7ed')


def _lane_name(rec: parse.Record) -> str:
    md = rec.props.get('metadata')
    block = md.get('x_em') if isinstance(md, Mapping) else None
    lane = block.get('lane') if isinstance(block, Mapping) else None
    if isinstance(lane, str) and lane:
        return lane
    return {'em.screen': 'User', 'em.automation': 'Automation', 'em.event': 'Events'}.get(rec.role, 'Commands and read models')


def _band(rec: parse.Record) -> int:
    return 0 if rec.role in ('em.screen', 'em.automation') else 2 if rec.role == 'em.event' else 1


def plan(nodes: Sequence[parse.Record], edges: Sequence[parse.Record]) -> dict[str, Any]:
    """Lanes, columns, sizes, places and the waypoints of every flow (the chapter's sections 5 to 7)."""
    items = [n for n in nodes if n.role.startswith('em.')]
    notes = [n for n in nodes if not n.role.startswith('em.')]
    lanes: list[str] = []
    for b in (0,):
        lanes += list(dict.fromkeys(_lane_name(i) for i in items if _band(i) == b))
    n_top = len(lanes)
    if any(_band(i) == 1 for i in items):
        lanes.append('Commands and read models')
    lanes += list(dict.fromkeys(_lane_name(i) for i in items if _band(i) == 2))

    def lane_of(i: parse.Record) -> int:
        return lanes.index('Commands and read models') if _band(i) == 1 else lanes.index(_lane_name(i))

    pred: dict[str, str] = {}
    for e in edges:
        if len(e.endpoints) >= 2 and e.endpoints[1] not in pred:
            pred[e.endpoints[1]] = e.endpoints[0]
    column: dict[str, int] = {}
    used: set[tuple[int, int]] = set()
    nxt = 0
    for i in items:
        p = column.get(pred.get(i.id, ''))
        c = p if p is not None and (p, lane_of(i)) not in used else nxt
        column[i.id] = c
        used.add((c, lane_of(i)))
        nxt = max(nxt, c + 1)

    def size(i: parse.Record) -> tuple[float, float]:
        w = max(130.0, relations.label_width(str(i.props.get('title') or i.id), 13) + 30) + (36 if i.role == 'em.automation' else 0)
        return w, 70.0 if i.role == 'em.screen' else 52.0

    ncols = max(1, nxt)
    label_w = max([90.0] + [relations.label_width(l, 12) + 16 for l in lanes])
    col_w = [max([130.0] + [size(i)[0] for i in items if column[i.id] == c]) for c in range(ncols)]
    lane_h = [max([52.0] + [size(i)[1] for i in items if lane_of(i) == l]) for l in range(len(lanes))]
    left, channel = 20.0 + label_w, 70.0
    top = channel + 30
    col_x, x = [], left + 20
    for w in col_w:
        col_x.append(x)
        x += w + GAP
    lane_y, y = [], top
    for h in lane_h:
        lane_y.append(y)
        y += h + LANE_GAP
    right = col_x[-1] + col_w[-1] + 20
    boxes: dict[str, tuple[float, float, float, float]] = {}
    for i in items:
        c, l = column[i.id], lane_of(i)
        w, h = size(i)
        boxes[i.id] = (col_x[c] + (col_w[c] - w) / 2, lane_y[l] + (lane_h[l] - h) / 2, w, h)
    # routes
    sides: dict[str, tuple[str, str]] = {}
    slots: dict[tuple[str, str], int] = {}
    live = []
    for e in edges:
        if len(e.endpoints) < 2:
            continue
        s, t = e.endpoints[0], e.endpoints[1]
        if s not in boxes or t not in boxes or s == t:
            continue
        cs, ct = column[s], column[t]
        if cs == ct:
            sd = ('south', 'north') if boxes[t][1] > boxes[s][1] else ('north', 'south')
        else:
            sd = ('east', 'west') if ct > cs else ('east', 'east')
        sides[e.id] = sd
        live.append(e)
        for who, side in ((s, sd[0]), (t, sd[1])):
            slots[(who, side)] = slots.get((who, side), 0) + 1
    seen: dict[tuple[str, str], int] = {}

    def at(who: str, side: str) -> tuple[float, float]:
        k = seen.get((who, side), 0) + 1
        seen[(who, side)] = k
        f = k / (slots.get((who, side), 1) + 1)
        bx, by, bw, bh = boxes[who]
        return {'east': (bx + bw, by + bh * f), 'west': (bx, by + bh * f), 'south': (bx + bw * f, by + bh), 'north': (bx + bw * f, by)}[side]

    def blocked(y: float, x0: float, x1: float, skip: tuple[str, str]) -> bool:
        return any(k not in skip and r[0] < max(x0, x1) and r[0] + r[2] > min(x0, x1) and r[1] < y < r[1] + r[3] for k, r in boxes.items())

    used_lane: dict[str, int] = {}

    def lane_slot(key: str, start: float, step: float) -> float:
        k = used_lane.get(key, 0)
        used_lane[key] = k + 1
        return start + step * k

    def end_of(c: int) -> float:
        return col_x[c] + col_w[c]

    captioned = lambda e: e.props.get('title') is not None
    ordered = [e for e in live if not captioned(e)] + [e for e in live if captioned(e)]
    routes: dict[str, dict[str, Any]] = {}
    for e in ordered:
        s, t = e.endpoints[0], e.endpoints[1]
        source, target = at(s, sides[e.id][0]), at(t, sides[e.id][1])
        cs, ct = column[s], column[t]
        if cs == ct:
            ym = (source[1] + target[1]) / 2
            via = [(source[0], ym), (target[0], ym)]
        elif ct > cs:
            xv = lane_slot('gap:%d' % (ct - 1), end_of(ct - 1) + 14, 8)
            if ct == cs + 1 or not blocked(source[1], end_of(cs), xv, (s, t)):
                via = [(xv, source[1]), (xv, target[1])]
            else:
                x0 = lane_slot('gap:%d' % cs, end_of(cs) + 14, 8)
                yc = lane_slot('channel', channel, -8)
                via = [(x0, source[1]), (x0, yc), (xv, yc), (xv, target[1])]
        else:
            xv = lane_slot('right:%d' % cs, end_of(cs) + 14, 8)
            via = [(xv, source[1]), (xv, target[1])]
        routes[e.id] = {'ends': (source, target), 'via': via}
    return {'items': items, 'notes': notes, 'lanes': lanes, 'n_top': n_top, 'boxes': boxes, 'left': left, 'right': right, 'top': top, 'lane_y': lane_y, 'lane_h': lane_h,
            'routes': routes, 'order': [e.id for e in ordered]}


def backdrop(p: Mapping[str, Any], owner: str) -> dict[str, Any]:
    prims: list[dict[str, Any]] = []
    for l, name in enumerate(p['lanes']):
        band = 0 if l < p['n_top'] else 1 if name == 'Commands and read models' else 2
        prims.append({'kind': 'rect', 'bounds': {'x': p['left'], 'y': p['lane_y'][l] - LANE_GAP / 2 + 2, 'width': p['right'] - p['left'], 'height': p['lane_h'][l] + LANE_GAP - 4},
                      'paint': {'fill': BACKDROP[band], 'stroke': '#e2e8f0', 'stroke-width': 1}})
        lab = _label(name, p['left'] - 10, p['lane_y'][l] + p['lane_h'][l] / 2 + 4, 12, 'end')
        lab['runs'][0]['style']['font-weight'] = 600
        prims.append(lab)
    last = len(p['lanes']) - 1
    y0 = p['top'] - LANE_GAP / 2
    height = p['lane_y'][last] + p['lane_h'][last] + LANE_GAP / 2 - p['top'] + LANE_GAP / 2
    return {'target': owner, 'layer': 'content', 'bounds': {'x': 20.0, 'y': y0, 'width': p['right'] - 20.0, 'height': height}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def element_item(rec: parse.Record, box: tuple[float, float, float, float], fill: str, stroke: str) -> dict[str, Any]:
    x, y, w, h = box
    if rec.role == 'em.automation':
        rect: dict[str, Any] = {'kind': 'path', 'd': _rounded(x, y, w, h, 12), 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': 1.5}}
    else:
        rect = {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': 1.5}}
    title = _label(str(rec.props.get('title') or rec.id), x + w / 2, y + h / 2 + 5, 15, 'middle')
    title['runs'][0]['style']['font-weight'] = 600
    prims = [rect, title]
    if rec.role == 'em.screen':
        prims.append(_line((x, y + 14), (x + w, y + 14), '#94a3b8', 1))
    if rec.role == 'em.automation':
        prims.append(_label('⚙', x + 8, y + 19, 13))
    return {'target': rec.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def _rounded(x: float, y: float, w: float, h: float, r: float) -> str:
    f = lambda v: ('%.3f' % v).rstrip('0').rstrip('.')
    return ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
            % (f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r), f(x), f(y + h), f(x), f(y + h - r),
               f(y + r), f(x), f(y), f(x + r), f(y)))


def note_items(p: Mapping[str, Any], heights: Mapping[str, float]) -> list[dict[str, Any]]:
    out, y = [], p['top']
    for n in p['notes']:
        h = heights.get(n.id) or 80.0
        x = p['right'] + 30
        out.append({'target': n.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': 220.0, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0],
                    'primitives': [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': 220.0, 'height': h}, 'paint': {'fill': '#fff7d6', 'stroke': '#d4b84a', 'stroke-width': 1}}]})
        y += h + 20
    return out
