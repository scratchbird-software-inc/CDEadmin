##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The frame of a view: its header, title and footer, and the shift that keeps the content inside it.

DDN's rendering chapters do not describe the frame; this module follows what the reference scenes show (all 161 conformance scenes agree with it), so every number
here is inferred from the reference drawings and is reported to DDN as unspecified:

* the content is shifted so that its top is at least 64 and its left at least 20 (the smallest left and top of all the items' bounds, relations included);
* the frame is a rectangle 0, 0, W, H in the page colour with a 1-wide ``#94a3b8`` outline, where ``W = max(right + 32, title width at weight 400 + 40)`` and
  ``H = bottom + 62``;
* a header ``DDN / <profile> / <version>`` at (20, 16) (10, weight 600), the title at (20, 40) (24, weight 700), a rule at ``H - 30`` from x 20 to ``W - 20`` and
  the profile name at (20, ``H - 12``).
"""

from __future__ import annotations

from typing import Any, Sequence

from . import fonts

MIN_LEFT, MIN_TOP = 20.0, 64.0
RIGHT, BOTTOM = 32.0, 62.0


def _shift(item: dict[str, Any], dx: float, dy: float) -> dict[str, Any]:
    t = item['transform']
    b = item['bounds']
    return {**item, 'transform': [t[0], t[1], t[2], t[3], t[4] + dx, t[5] + dy], 'bounds': {**b, 'x': b['x'] + dx, 'y': b['y'] + dy},
            **({'clip': {**item['clip'], 'x': item['clip']['x'] + dx, 'y': item['clip']['y'] + dy}} if item.get('clip') else {})}


def finish(items: Sequence[dict[str, Any]], *, title: str, profile: str, version: str, paper: str = '#ffffff', legend: Sequence[tuple[str, str]] = (), legend_width: float = 310.0, fixed: tuple[float, float] | None = None) -> tuple[list[dict[str, Any]], dict[str, float]]:
    """The items of a view with its frame first, the content shifted into place, and the frame's bounds."""
    if fixed is not None:                                            # a view whose profile sets its own size (a chart): nothing is moved
        return _frame(items, fixed[0], fixed[1], title, profile, version, paper)
    left = min((i['bounds']['x'] for i in items), default=MIN_LEFT)
    top = min((i['bounds']['y'] for i in items), default=MIN_TOP)
    dx, dy = max(0.0, MIN_LEFT - left), max(0.0, MIN_TOP - top)
    moved = [_shift(i, dx, dy) for i in items] if dx or dy else list(items)
    right = max((i['bounds']['x'] + i['bounds']['width'] for i in moved), default=MIN_LEFT)
    bottom = max((i['bounds']['y'] + i['bounds']['height'] for i in moved), default=MIN_TOP)
    width = max(right + RIGHT, fonts.text_width(title, 'sans', 24, 400) + 40 if title else 0.0)
    height = bottom + BOTTOM
    return _frame(moved, width, height, title, profile, version, paper, legend, legend_width)


def _frame(moved, width, height, title, profile, version, paper, legend=(), legend_width=310.0):
    ink = '#1f2933'
    key: list[dict[str, Any]] = []
    if legend:                                                       # the relationship key stands to the right of the diagram (view width + 16, 80 down)
        lx, ly = width + 16, 80.0
        key.append({'kind': 'text', 'runs': [{'text': 'RELATIONSHIP KEY', 'x': lx, 'y': ly, 'fontKey': 'sans', 'style': {'font-size': 11, 'fill': ink, 'font-weight': 600}}]})
        cursor = ly + 26
        for text, colour in legend:
            key.append({'kind': 'text', 'runs': [{'text': text, 'x': lx, 'y': cursor, 'fontKey': 'sans', 'style': {'font-size': 11, 'fill': colour}}]})
            cursor += 11 * 1.4 + 10
        width += legend_width + 32
        height = max(height, cursor + 20)
    prims: list[dict[str, Any]] = [
        {'kind': 'rect', 'bounds': {'x': 0, 'y': 0, 'width': width, 'height': height}, 'paint': {'fill': paper, 'stroke': '#94a3b8', 'stroke-width': 1}},
        *key,
        {'kind': 'text', 'runs': [{'text': 'DDN / %s / %s' % (profile, version), 'x': 20, 'y': 16, 'fontKey': 'sans', 'style': {'font-size': 10, 'fill': ink, 'font-weight': 600}}]},
        {'kind': 'text', 'runs': [{'text': title, 'x': 20, 'y': 40, 'fontKey': 'sans', 'style': {'font-size': 24, 'fill': ink, 'font-weight': 700}}]},
        {'kind': 'path', 'd': 'M20,%sH%s' % (_n(height - 30), _n(width - 20)), 'paint': {'fill': 'none', 'stroke': ink, 'stroke-width': 0.5, 'opacity': 0.3}},
        {'kind': 'text', 'runs': [{'text': profile, 'x': 20, 'y': height - 12, 'fontKey': 'sans', 'style': {'font-size': 10, 'fill': ink}}]},
    ]
    frame = {'target': 'view', 'layer': 'views', 'bounds': {'x': 0, 'y': 0, 'width': width, 'height': height}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}
    return [frame, *moved], {'x': 0.0, 'y': 0.0, 'width': width, 'height': height}


def _n(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text or '0'
