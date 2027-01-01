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
LEFT_TITLE_PROFILES = ('bpmn.basic@1', 'bpmn.process@1', 'bpmn.choreography@1')


def _num(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _explicit(group: Mapping[str, Any]) -> bool:
    b = group.get('bounds')
    return isinstance(b, Mapping) and all(_num(b.get(k)) is not None for k in ('x', 'y', 'width', 'height'))


def _member_ids(group: Mapping[str, Any]) -> list[Any]:
    members = group.get('members')
    return [i.get('id') if isinstance(i, Mapping) else i for i in ((members.get('items') if isinstance(members, Mapping) else None) or [])]


def title_side(group: Mapping[str, Any], view_side: str | None = None, profile: str = '') -> str:
    """The side of the title: the group's own, else the view's, else the diagram type's (left for the BPMN types), else the top."""
    title = group.get('title') if isinstance(group.get('title'), Mapping) else {}
    side = title.get('side') or view_side or ('left' if profile in LEFT_TITLE_PROFILES else 'top')
    return side if side in SIDES else 'top'


def band_edges(groups: Sequence[Any], boxes: Mapping[str, Sequence[float]], view_side: str | None = None, profile: str = '') -> dict[int, tuple[str, float]]:
    """Room for the band: a named top-level group without bounds whose title is on the left or right has its edge on that side 28 (the band) plus 30 beyond the
    outermost element of every such group in the view, so all lanes share one edge. Returns the side and the edge by the group's index. (An event's label also counts
    by the chapter; no event role is drawn here, so there is none to add.)"""
    named = {g['id'] for g in groups if isinstance(g, Mapping) and isinstance(g.get('id'), str)}
    inner = {m for g in groups if isinstance(g, Mapping) for m in _member_ids(g) if isinstance(m, str) and m in named}
    found: dict[str, list[tuple[int, float]]] = {'left': [], 'right': []}
    for index, group in enumerate(groups):
        if not isinstance(group, Mapping) or not group.get('name') or _explicit(group) or group.get('parent') in named or group.get('id') in inner:
            continue
        side = title_side(group, view_side, profile)
        plain = frame_bounds(group, boxes) if side in found else None
        if plain is not None:
            found[side].append((index, plain[0] + 30 if side == 'left' else plain[0] + plain[2] - 30))
    out: dict[int, tuple[str, float]] = {}
    for side, entries in found.items():
        if entries:
            edge = min(v for _i, v in entries) - 30 - BAND if side == 'left' else max(v for _i, v in entries) + 30 + BAND
            out.update({i: (side, edge) for i, _v in entries})
    return out


def with_edge(box: tuple[float, float, float, float], edge: tuple[str, float] | None) -> tuple[float, float, float, float]:
    """The frame with its band edge moved out to the shared one."""
    if edge is None:
        return box
    x, y, w, h = box
    return (edge[1], y, x + w - edge[1], h) if edge[0] == 'left' else (x, y, edge[1] - x, h)


def frame_bounds(group: Mapping[str, Any], boxes: Mapping[str, Sequence[float]]) -> tuple[float, float, float, float] | None:
    """Explicit ``bounds`` as written; otherwise the members' boxes grown by 30 on every side and 40 at the top."""
    b = group.get('bounds')
    if _explicit(group):
        return float(b['x']), float(b['y']), float(b['width']), float(b['height'])
    ids = _member_ids(group)
    scope = group.get('scope')
    if isinstance(scope, Mapping) and isinstance(scope.get('id'), str):
        ids.append(scope['id'])
    rects = [boxes[i] for i in ids if i in boxes]
    if not rects:
        return None
    x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
    x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
    return x0 - 30, y0 - 40, x1 - x0 + 60, y1 - y0 + 70


def nested_bounds(groups: Sequence[Any], boxes: Mapping[str, Sequence[float]]) -> dict[int, tuple[float, float, float, float]]:
    """The frame of every group by its index. The contents of a group are its members and the frames of the groups inside it (``parent``, or a group listed as a
    member), so a group that holds only groups has a frame too."""
    at = {g['id']: n for n, g in enumerate(groups) if isinstance(g, Mapping) and isinstance(g.get('id'), str)}
    inside: dict[int, list[int]] = {}
    for n, group in enumerate(groups):
        if isinstance(group, Mapping):
            if group.get('parent') in at:
                inside.setdefault(at[group['parent']], []).append(n)
            for member in _member_ids(group):
                if member in at and member not in boxes and n not in (at[member],) and at[member] not in inside.get(n, ()):
                    inside.setdefault(n, []).append(at[member])
    found: dict[int, tuple[float, float, float, float]] = {}

    def measure(n: int, above: frozenset[int]) -> tuple[float, float, float, float] | None:
        if n in found:
            return found[n]
        inner = {} if _explicit(groups[n]) else {'group:%d' % c: box for c in inside.get(n, ()) if c not in above and (box := measure(c, above | {n})) is not None}
        group = groups[n] if not inner else {**groups[n], 'members': {'items': [*_member_ids(groups[n]), *inner]}}
        box = frame_bounds(group, {**boxes, **inner} if inner else boxes)
        if box is not None:
            found[n] = box
        return box

    for n, group in enumerate(groups):
        if isinstance(group, Mapping):
            measure(n, frozenset((n,)))
    return found


def _cut_title(title: str, room: float) -> str:
    if relations.label_width(title, 13) - 8 <= room:
        return title
    out = title
    while len(out) > 1 and relations.label_width(out.rstrip() + '…', 13) - 8 > room:
        out = out[:-1]
    return out.rstrip() + '…'


def group_item(group: Mapping[str, Any], box: tuple[float, float, float, float], view_side: str | None = None, view_align: str | None = None,
               role: str | None = None, profile: str = '') -> dict[str, Any]:
    x, y, w, h = box
    title_props = group.get('title') if isinstance(group.get('title'), Mapping) else {}
    side = title_side(group, view_side, profile)
    align = title_props.get('align') or view_align or 'start'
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
