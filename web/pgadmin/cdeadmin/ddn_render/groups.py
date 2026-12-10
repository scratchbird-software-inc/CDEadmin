##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Groups: the frame of a region of a view and its title (``group-titles.md``)."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import relations

BAND = 28.0
DASHED_ROLES = ('region', 'interruptible', 'parallel')
BAND_LINE_ROLES = ('pool', 'lane', 'partition')
SIDES = ('top', 'left', 'right', 'bottom')


def _num(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def frame_bounds(group: Mapping[str, Any], boxes: Mapping[str, Sequence[float]]) -> tuple[float, float, float, float] | None:
    """Explicit ``bounds`` as written; otherwise the members' boxes grown by 30 on every side and 40 at the top."""
    b = group.get('bounds')
    if isinstance(b, Mapping) and all(_num(b.get(k)) is not None for k in ('x', 'y', 'width', 'height')):
        return float(b['x']), float(b['y']), float(b['width']), float(b['height'])
    members = group.get('members')
    ids = [i.get('id') if isinstance(i, Mapping) else i for i in ((members.get('items') if isinstance(members, Mapping) else None) or [])]
    scope = group.get('scope')
    if isinstance(scope, Mapping) and isinstance(scope.get('id'), str):
        ids.append(scope['id'])
    rects = [boxes[i] for i in ids if i in boxes]
    if not rects:
        return None
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
    return x0 - 30, y0 - 40, x1 - x0 + 60, y1 - y0 + 70


def _cut_title(title: str, room: float) -> str:
    if relations.label_width(title, 13) - 8 <= room:
        return title
    out = title
    while len(out) > 1 and relations.label_width(out.rstrip() + '…', 13) - 8 > room:
        out = out[:-1]
    return out.rstrip() + '…'


def group_item(group: Mapping[str, Any], box: tuple[float, float, float, float], view_side: str | None = None, view_align: str | None = None,
               role: str | None = None) -> dict[str, Any]:
    x, y, w, h = box
    title_props = group.get('title') if isinstance(group.get('title'), Mapping) else {}
    side = title_props.get('side') or view_side or 'top'
    align = title_props.get('align') or view_align or 'start'
    side = side if side in SIDES else 'top'
    name = group.get('name')
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h},
                                    'paint': {'fill': 'none', 'stroke': '#64748b', 'stroke-width': 1.2, **({'stroke-dasharray': '7 5'} if role in DASHED_ROLES else {})}}]
    if isinstance(name, str) and name != '':
        along = {'top': w, 'bottom': w, 'left': h, 'right': h}[side]
        text = name if side in ('top', 'bottom') else _cut_title(name, h - 18)
        anchor = {'start': 'start', 'center': 'middle', 'end': 'end'}.get(align, 'start')
        if side in ('top', 'bottom'):
            tx = {'start': x + 9, 'center': x + w / 2, 'end': x + w - 9}.get(align, x + 9)
            ty = y + 20 if side == 'top' else y + h - 8
            style: dict[str, Any] = {'font-size': 13, 'fill': '#334155', 'font-weight': 600, 'text-anchor': anchor}
        elif side == 'left':
            tx = x + 20
            ty = {'start': y + h - 9, 'center': y + h / 2, 'end': y + 9}.get(align, y + h - 9)
            style = {'font-size': 13, 'fill': '#334155', 'font-weight': 600, 'text-anchor': anchor, 'rotate': -90}
        else:
            tx = x + w - 20
            ty = {'start': y + 9, 'center': y + h / 2, 'end': y + h - 9}.get(align, y + 9)
            style = {'font-size': 13, 'fill': '#334155', 'font-weight': 600, 'text-anchor': anchor, 'rotate': 90}
        del along
        prims.append({'kind': 'text', 'runs': [{'text': text, 'x': tx, 'y': ty, 'fontKey': 'sans', 'style': style}]})
        if role in BAND_LINE_ROLES or side != 'top':
            line = {'top': 'M%s,%sL%s,%s' % (_n(x + 25), _n(y + BAND), _n(x + w), _n(y + BAND)),
                    'bottom': 'M%s,%sL%s,%s' % (_n(x), _n(y + h - BAND), _n(x + w), _n(y + h - BAND)),
                    'left': 'M%s,%sL%s,%s' % (_n(x + BAND), _n(y), _n(x + BAND), _n(y + h)),
                    'right': 'M%s,%sL%s,%s' % (_n(x + w - BAND), _n(y), _n(x + w - BAND), _n(y + h))}[side]
            prims.append({'kind': 'path', 'd': line, 'paint': {'fill': 'none', 'stroke': '#94a3b8', 'stroke-width': 1}})
    return {'target': 'view', 'layer': 'frames', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def _n(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text or '0'
