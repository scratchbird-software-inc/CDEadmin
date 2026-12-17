##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Profile roles drawn as their silhouette (state, decision, actor, use case, store, process, fork bar).

The DDN rendering specification does not say which roles are drawn this way, nor how the title is cut; the rules here are
inferred from conformance cases 034 to 044 and reported as findings (``profile-role-drawing-inferred``). Roles not listed are
drawn as cards."""

from __future__ import annotations

from typing import Any

from . import fonts
from .card import CardSpec, STATUS_FILL, STATUS_OTHER, _fmt

ROLES = ('state.initial', 'state.state', 'flow.decision', 'flow.forkjoin', 'uml.actor', 'uml.usecase', 'dfd.store', 'dfd.process')
WIDTH, HEIGHT = 150.0, 90.0
INK = '#1e293b'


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


def _cut(title: str, room: float, size: float = 16, narrow: bool = False) -> str:
    """The title cut to the room it has, closed with an ellipsis. DDN measures the cut at the weight the title is drawn in (600) with the ellipsis counted; the
    earlier character-count rule (0.56 x size per character) was inferred from the cases and is retired (DDN 2026-12-11, conformance builder measures to a fixed point)."""
    measure = lambda text: fonts.text_width(text, 'sans', size, 600)
    if measure(title) <= room:
        return title
    out = title
    while len(out) > 1 and measure(out.rstrip() + '…') > room:
        out = out[:-1]
    return out.rstrip() + '…'


def draw(spec: CardSpec, role: str, x: float, y: float, w: float = WIDTH, h: float = HEIGHT) -> dict[str, Any]:
    fill, stroke = spec.fill, spec.border or spec.symbol
    cx, cy = w / 2, h / 2
    width = spec.outline_width or 1.2
    title_at, room = (cx, cy), w - 24
    prims: list[dict[str, Any]]
    if role == 'state.initial':
        prims = [{'kind': 'ellipse', 'bounds': {'x': 0.0, 'y': 0.0, 'width': w, 'height': h}, 'paint': {'fill': stroke, 'stroke': stroke, 'stroke-width': 1.5}}]
        extra: list[dict[str, Any]] = []
    elif role == 'state.state':
        prims, extra = [_path(_round(w, h, 10), fill, stroke, width)], [_empty(cx, cy + 5)]
    elif role == 'flow.decision':
        prims, extra, room = [_path('M%s,0L%s,%sL%s,%sL0,%sZ' % (_fmt(cx), _fmt(w), _fmt(cy), _fmt(cx), _fmt(h), _fmt(cy)), fill, stroke, width)], [_empty(cx, cy + 5)], w / 4
    elif role == 'flow.forkjoin':
        prims = [{'kind': 'rect', 'bounds': {'x': 0.0, 'y': cy - 5, 'width': w, 'height': 10.0}, 'paint': {'fill': stroke, 'stroke': stroke, 'stroke-width': 1.5}}]
        extra, room = [], w / 4
    elif role == 'uml.usecase':
        prims = [{'kind': 'ellipse', 'bounds': {'x': 0.0, 'y': 0.0, 'width': w, 'height': h}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}]
        extra, room = [_empty(cx, cy + 5)], w / 4
    elif role == 'uml.actor':
        k = h / 90.0
        prims = [{'kind': 'ellipse', 'bounds': {'x': cx - 12, 'y': 8 * k, 'width': 24.0, 'height': 24 * k}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}},
                 _line(cx, 32 * k, cx, 52.2 * k, stroke, width), _line(cx - 25, 34 * k, cx + 25, 34 * k, stroke, width),
                 _line(cx, 52.2 * k, cx - 25, 73 * k, stroke, width), _line(cx, 52.2 * k, cx + 25, 73 * k, stroke, width)]
        extra, title_at, room = [], (cx, h - 12), w
    elif role == 'dfd.store':
        prims = [_line(0, 0, w, 0, stroke, 1.5), _line(0, h, w, h, stroke, 1.5)]
        extra = [_empty(40 + (w - 44) / 2, cy + 5)]
    else:                                                                       # dfd.process
        prims = [_path(_round(w, h, 12), fill, stroke, 1.5), _line(0, 22, w, 22, stroke, 1.5), _line(0, h - 22, w, h - 22, stroke, 1.5), _empty(8, 17, 11, stroke, False)]
        extra, room = [_empty(cx, cy + 5)], w / 4
    title = _cut(spec.title, room, narrow=room < w / 2) if spec.title else ''
    prims += extra
    if title or extra == [] and role == 'state.initial':
        prims.append({'kind': 'text', 'runs': [{'text': title, 'x': title_at[0], 'y': title_at[1], 'fontKey': 'sans',
                                                 'style': {'font-size': 16, 'fill': '#1f2933', 'text-anchor': 'middle', 'font-weight': 600}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 17, 'y': 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if h < 61:                                   # the type label's header does not fit the declared height: the card chapter's overflow mark
        prims.append({'kind': 'rect', 'bounds': {'x': w - 26, 'y': h - 20, 'width': 24.0, 'height': 18.0}, 'paint': {'fill': fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': '\u2026', 'x': w - 23, 'y': h - 7, 'fontKey': 'sans', 'style': {'font-size': 14, 'fill': '#1f2933'}}]})
    return {'target': '', 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
