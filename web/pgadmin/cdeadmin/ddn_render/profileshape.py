##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Profile roles drawn as their silhouette (state, decision, actor, use case, store, process, fork bar).

The title is cut into lines as that of a card whose role is drawn centred (rendering-card.md, sections 3 and 4). The SBN rendering
specification does not say which roles are drawn this way, nor the height of the actor's figure; those are inferred from the reference
drawings and reported as findings (``profile-role-drawing-inferred``). Roles not listed are drawn as cards."""

from __future__ import annotations

import dataclasses
from typing import Any

from .card import CardSpec, STATUS_FILL, STATUS_OTHER, _fmt, layout

ROLES = ('state.initial', 'state.state', 'flow.decision', 'flow.forkjoin', 'uml.actor', 'uml.usecase', 'dfd.store', 'dfd.process')
WIDTH, HEIGHT = 150.0, 90.0
INK = '#1e293b'
FIGURE_HEIGHT, FIGURE_TOP = 66.0, 8.0             # the actor's figure: at most this high, less when the title needs the room under it


def _path(d: str, fill: str, stroke: str, width: float) -> dict[str, Any]:
    return {'kind': 'path', 'd': d, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}


def _round(w: float, h: float, r: float) -> str:
    f = _fmt
    return 'M%s,0H%sQ%s,0 %s,%sV%sQ%s,%s %s,%sH%sQ0,%s 0,%sV%sQ0,0 %s,0Z' % (f(r), f(w - r), f(w), f(w), f(r), f(h - r), f(w), f(h), f(w - r), f(h), f(r), f(h), f(h - r), f(r), f(r))


def _line(x0: float, y0: float, x1: float, y1: float, stroke: str, width: float) -> dict[str, Any]:
    return _path('M%s,%sL%s,%s' % (_fmt(x0), _fmt(y0), _fmt(x1), _fmt(y1)), 'none', stroke, width)


def _empty(x: float, y: float, size: float = 15, colour: str = INK, anchor: bool = True) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': colour}
    if anchor:
        style['text-anchor'] = 'middle'
    if size == 15:
        style['font-weight'] = 600
    return {'kind': 'text', 'runs': [{'text': '', 'x': x, 'y': y, 'fontKey': 'sans', 'style': style}]}


def draw(spec: CardSpec, role: str, x: float, y: float, w: float = WIDTH, h: float = HEIGHT) -> dict[str, Any]:
    fill, stroke = spec.fill, spec.border or spec.symbol
    cx, cy = w / 2, h / 2
    width = spec.outline_width or 1.2
    text = layout(dataclasses.replace(spec, centred=True, width=w, height=h, table=None, note='', badges=()))
    lines, size = text['lines'] if spec.title else [], text['size']
    step = size * 1.25
    first_baseline = cy - (len(lines) - 1) / 2 * step
    prims: list[dict[str, Any]]
    if role == 'state.initial':
        prims = [{'kind': 'ellipse', 'bounds': {'x': 0.0, 'y': 0.0, 'width': w, 'height': h}, 'paint': {'fill': stroke, 'stroke': stroke, 'stroke-width': 1.5}}]
        extra: list[dict[str, Any]] = []
    elif role == 'state.state':
        prims, extra = [_path(_round(w, h, 10), fill, stroke, width)], [_empty(cx, cy + 5)]
    elif role == 'flow.decision':
        prims, extra = [_path('M%s,0L%s,%sL%s,%sL0,%sZ' % (_fmt(cx), _fmt(w), _fmt(cy), _fmt(cx), _fmt(h), _fmt(cy)), fill, stroke, width)], [_empty(cx, cy + 5)]
    elif role == 'flow.forkjoin':
        prims = [{'kind': 'rect', 'bounds': {'x': 0.0, 'y': cy - 5, 'width': w, 'height': 10.0}, 'paint': {'fill': stroke, 'stroke': stroke, 'stroke-width': 1.5}}]
        extra = []
    elif role == 'uml.usecase':
        prims = [{'kind': 'ellipse', 'bounds': {'x': 0.0, 'y': 0.0, 'width': w, 'height': h}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}]
        extra = [_empty(cx, cy + 5)]
    elif role == 'uml.actor':
        figure = min(FIGURE_HEIGHT, max(30.0, h - 5 - max(1, len(lines)) * step))
        arms, hip, foot = (FIGURE_TOP + figure * part for part in (0.4, 0.68, 1.0))
        prims = [{'kind': 'ellipse', 'bounds': {'x': cx - 12, 'y': FIGURE_TOP, 'width': 24.0, 'height': 24.0}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}},
                 _line(cx, FIGURE_TOP + 24, cx, hip, stroke, width), _line(cx - 25, arms, cx + 25, arms, stroke, width),
                 _line(cx, hip, cx - 25, foot, stroke, width), _line(cx, hip, cx + 25, foot, stroke, width)]
        extra, first_baseline = [], h - 12 - (len(lines) - 1) * step
    elif role == 'dfd.store':
        prims = [_line(0, 0, w, 0, stroke, 1.5), _line(0, h, w, h, stroke, 1.5)]
        extra = [_empty(40 + (w - 44) / 2, cy + 5)]
    else:                                                                       # dfd.process
        prims = [_path(_round(w, h, 12), fill, stroke, 1.5), _line(0, 22, w, 22, stroke, 1.5), _line(0, h - 22, w, h - 22, stroke, 1.5), _empty(8, 17, 11, stroke, False)]
        extra = [_empty(cx, cy + 5)]
    prims += extra
    for i, line in enumerate(lines or ([''] if role == 'state.initial' else [])):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': cx, 'y': first_baseline + i * step, 'fontKey': spec.font,
                                                 'style': {'font-size': size, 'fill': spec.text_colour, 'text-anchor': 'middle', 'font-weight': 600, **spec.text_style}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 17, 'y': 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
    if h < 61 or text['overflow']:                                   # the type label's header does not fit the declared height: the card chapter's overflow mark
        prims.append({'kind': 'rect', 'bounds': {'x': w - 26, 'y': h - 20, 'width': 24.0, 'height': 18.0}, 'paint': {'fill': fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': '\u2026', 'x': w - 23, 'y': h - 7, 'fontKey': 'sans', 'style': {'font-size': 14, 'fill': '#1f2933'}}]})
    return {'target': '', 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
