##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Sequence diagrams (``rendering-sequence.md``): lifelines, activations, messages, invariants and combined fragments.

There is no layout search: every coordinate is a fixed formula of the order of the participants and of the messages. The frame is (0, 0); the view's final shift
(``frame.py``) moves the drawing into place.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Mapping, Sequence

from . import parse

PROFILES = ('uml.sequence@1', 'uml.sequence@2', 'sysml.sequence@1', 'msc.basic@1')
INK = '#1f2933'
LINE = '#475569'


def _items(value: Any) -> list[Any]:
    if isinstance(value, Mapping) and 'items' in value:
        return list(value['items'] or [])
    return list(value) if isinstance(value, list) else []


def _id(value: Any) -> str | None:
    if isinstance(value, Mapping):
        return value.get('id') if isinstance(value.get('id'), str) else None
    return value if isinstance(value, str) else None


def _meta(record: parse.Record, key: str) -> Any:
    md = record.props.get('metadata')
    return md.get(key) if isinstance(md, Mapping) else None


def _fmt(v: float) -> str:
    text = ('%.3f' % v).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def _path(d: str, stroke: str, width: float, fill: str = 'none', dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'path', 'd': d, 'paint': paint}


def _line(a: tuple[float, float], b: tuple[float, float], stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    return _path('M%s,%sL%s,%s' % (_fmt(a[0]), _fmt(a[1]), _fmt(b[0]), _fmt(b[1])), stroke, width, dash=dash)


def _box(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5) -> dict[str, Any]:
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': width}}


def _label(text: str, x: float, y: float, size: float, anchor: str | None = None) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': INK}
    if anchor:
        style['text-anchor'] = anchor
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': 'sans', 'style': style}]}


def _polygon(points: Sequence[tuple[float, float]], fill: str, stroke: str = LINE) -> dict[str, Any]:
    d = 'M' + 'L'.join('%s,%s' % (_fmt(x), _fmt(y)) for x, y in points) + 'Z'
    return _path(d, stroke, 1.5, fill)


def _head(tip: tuple[float, float], source: tuple[float, float], filled: bool) -> list[dict[str, Any]]:
    dx, dy = tip[0] - source[0], tip[1] - source[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    back, half = (13.0, 7.0) if filled else (12.0, 6.0)
    bx, by = tip[0] - ux * back, tip[1] - uy * back
    a, b = (bx + px * half, by + py * half), (bx - px * half, by - py * half)
    if filled:
        return [_polygon([tip, a, b], LINE, LINE)]
    return [_line(a, tip, LINE, 1.5), _line(tip, b, LINE, 1.5)]


def _bounds(points: Sequence[tuple[float, float]], grow: float) -> dict[str, float]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return {'x': min(xs) - grow, 'y': min(ys) - grow, 'width': max(xs) - min(xs) + 2 * grow, 'height': max(ys) - min(ys) + 2 * grow}


def method_caption(items: Sequence[dict[str, Any]], text: str) -> dict[str, Any] | None:
    """The note under a method diagram (the reference's ``methodCaption``): at the left of the drawing, 28 below it, wrapped at width / 6.4 characters."""
    if not items:
        return None
    left = min(i['bounds']['x'] for i in items)
    right = max(i['bounds']['x'] + i['bounds']['width'] for i in items)
    top = max(i['bounds']['y'] + i['bounds']['height'] for i in items) + 28
    width = max(480.0, right - left)
    limit = max(35, int(width / 6.4))
    lines: list[str] = []
    for word in text.split():
        if lines and len(lines[-1]) + len(word) + 1 <= limit:
            lines[-1] += ' ' + word
        else:
            lines.append(word)
    return {'target': 'view', 'layer': 'annotations', 'bounds': {'x': left, 'y': top, 'width': width, 'height': len(lines) * 17 + 8}, 'transform': [1, 0, 0, 1, 0, 0],
            'primitives': [_label(t, left, top + 13 + 17 * i, 12) for i, t in enumerate(lines)]}


def build(participants: Sequence[parse.Record], messages: Sequence[parse.Record], card_for: Callable[[parse.Record, float, float], dict[str, Any]],
          diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The scene items (before the frame): the participants, each message with its fragments, then the method caption."""
    lifelines = [p for p in participants if p.role != 'msc.hmscref']
    refs = [p for p in participants if p.role == 'msc.hmscref']
    index = {p.id: k for k, p in enumerate(lifelines)}
    y_of = {m.id: 170.0 + 65 * i for i, m in enumerate(messages)}
    y_end = 210.0 + 65 * max(1, len(messages))
    sort_of: dict[str, str] = {}
    for m in messages:
        meta = _meta(m, 'x_message')
        sort = meta.get('sort') if isinstance(meta, Mapping) else None
        sort_of[m.id] = sort if isinstance(sort, str) else ('reply' if _meta(m, 'x_return') is True else 'synch')

    def ends(m: parse.Record) -> tuple[str | None, str | None]:
        e = m.endpoints
        return (e[0] if len(e) > 0 else None, e[1] if len(e) > 1 else None)

    items: list[dict[str, Any]] = []
    box_of: dict[str, tuple[float, float]] = {}
    for p in lifelines:
        k = index[p.id]
        x0, top = 45.0 + 245 * k, 60.0
        create = next((m for m in messages if sort_of[m.id] == 'create' and ends(m)[1] == p.id), None)
        if create is not None:
            top = y_of[create.id] - 30
        delete = next((m for m in messages if sort_of[m.id] == 'delete' and ends(m)[1] == p.id), None)
        end = y_of[delete.id] if delete is not None else y_end
        cx = x0 + 90
        box_of[p.id] = (x0, top)
        card = card_for(p, x0, top)
        prims = list(card['primitives'])
        for n, constraint in enumerate(_items(_meta(p, 'x_timeconstraint'))):
            prims.append(_label(str(constraint), x0 + 4, top + 60 + 15 + 14 * n, 10))
        prims.append(_line((cx, top + 60), (cx, end), '#64748b', 1, '6 5'))
        if delete is not None:
            prims += [_line((cx - 9, end - 9), (cx + 9, end + 9), '#334155', 2), _line((cx + 9, end - 9), (cx - 9, end + 9), '#334155', 2)]
        declared = _items(_meta(p, 'x_activation'))
        if declared:
            for n, act in enumerate(declared):
                if not isinstance(act, Mapping):
                    continue
                a, b = y_of.get(_id(act.get('from')) or ''), y_of.get(_id(act.get('to')) or '')
                if a is not None and b is not None:
                    prims.append(_box(cx - 6 + 3 * n, min(a, b), 12, max(15, abs(b - a)), '#e2e8f0', LINE))
        else:
            calls = [m for m in messages if ends(m)[1] == p.id and sort_of[m.id] not in ('reply', 'delete', 'create', 'lost')]
            for m in calls:
                start, caller = y_of[m.id], ends(m)[0]
                reply = next((c for c in messages if y_of[c.id] > start and ends(c)[0] == p.id and ends(c)[1] == caller
                              and (sort_of[c.id] == 'reply' or _meta(c, 'x_return') is True)), None)
                stop = y_of[reply.id] if reply is not None else max([start + 32] + [y_of[c.id] for c in messages if ends(c)[0] == p.id])
                prims.append(_box(cx - 6, start, 12, max(24, stop - start), '#e2e8f0', LINE))
        for inv in _items(_meta(p, 'x_invariant')):
            if not isinstance(inv, Mapping):
                continue
            after = y_of.get(_id(inv.get('after')) or '')
            yy = (after if after else top + 60) + 20
            if inv.get('role'):
                prims.append(_label(str(inv['role']), cx - 70, yy - 3, 9))
            prims.append(_polygon([(cx - 70, yy), (cx + 70, yy), (cx + 80, yy + 12), (cx + 70, yy + 24), (cx - 70, yy + 24), (cx - 80, yy + 12)], '#fff'))
            prims.append(_label(str(inv.get('label', '')), cx, yy + 16, 11, 'middle'))
        items.append({'target': p.id, 'layer': 'content', 'bounds': {'x': x0, 'y': top, 'width': 180.0, 'height': end - top + 10}, 'transform': [1, 0, 0, 1, 0, 0],
                      'primitives': prims})
    for j, p in enumerate(refs):
        x0, y0 = 45.0 + 380 * j, y_end + 30
        title = str(p.props.get('title') or p.id)
        params = _items((_meta(p, 'x_hmscref') or {}).get('params')) if isinstance(_meta(p, 'x_hmscref'), Mapping) else []
        prims = [_box(x0, y0, 350, 95, '#fff', LINE), _path('M%s,%sH%sL%s,%sV%s' % (_fmt(x0), _fmt(y0 + 25), _fmt(x0 + 40), _fmt(x0 + 50), _fmt(y0 + 15), _fmt(y0)), LINE, 1.5),
                 _label('ref', x0 + 8, y0 + 17, 11), _label(title, x0 + 15, y0 + 48, 14), _label('(%s)' % ', '.join(map(str, params)) if params else '', x0 + 15, y0 + 73, 12)]
        items.append({'target': p.id, 'layer': 'content', 'bounds': {'x': x0, 'y': y0, 'width': 350.0, 'height': 95.0}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})

    def draw_fragment(owner: parse.Record, data: Mapping[str, Any], level: int) -> None:
        if level > 12:
            diagnostics.append({'code': 'sequence-fragment-depth', 'target': owner.id})
            return
        operands = [o for o in _items(data.get('operands')) if isinstance(o, Mapping)]
        ys = [y_of[i] for o in operands for i in (_id(r) for r in _items(o.get('messages'))) if i in y_of]
        if not ys:
            return
        fx, fy = 18.0 + level * 8, min(ys) - 27
        fw, fh = max(260.0, len(lifelines) * 245 - 8 - level * 16), max(ys) - min(ys) + 65
        prims = [{'kind': 'rect', 'bounds': {'x': fx, 'y': fy, 'width': fw, 'height': fh}, 'paint': {'fill': 'none', 'stroke': '#64748b', 'stroke-width': 1.5}},
                 _polygon([(fx, fy), (fx + 70, fy), (fx + 70, fy + 14), (fx + 60, fy + 24), (fx, fy + 24)], '#f8fafc', '#64748b'),
                 _label(str(data.get('operator', '')), fx + 6, fy + 16, 11)]
        for n, o in enumerate(operands):
            pts = [y_of[i] for i in (_id(r) for r in _items(o.get('messages'))) if i in y_of]
            yy = min(pts) - 24 if pts else fy
            if n:
                prims.append(_line((fx, yy), (fx + fw, yy), '#64748b', 1, '5 4'))
            if o.get('guard'):
                prims.append(_label('[%s]' % o['guard'], fx + 80, yy + 16, 11))
            for nested in _items(o.get('fragments')):
                if isinstance(nested, Mapping):
                    draw_fragment(owner, nested, level + 1)
        frames.append({'target': owner.id, 'layer': 'relations', 'bounds': {'x': fx, 'y': fy, 'width': fw, 'height': fh}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})

    for n, m in enumerate(messages):
        a, b = ends(m)
        if a not in box_of or b not in box_of:
            diagnostics.append({'code': 'sequence-participant-required', 'target': m.id})
            continue
        y, sort = y_of[m.id], sort_of[m.id]
        x1, x2 = box_of[a][0] + 90, box_of[b][0] + 90
        if sort == 'create':
            x2 = box_of[b][0]
        if sort == 'lost':
            x2 = x1 + (110 if x2 >= x1 else -110)
        if sort == 'found':
            x1 = x2 + (110 if x1 > x2 else -110)
        self_ = a == b and sort not in ('lost', 'found')
        dash = '6 4' if sort == 'reply' else None
        if self_:
            prims = [_path('M%s,%sH%sV%sH%s' % (_fmt(x1), _fmt(y), _fmt(x1 + 70), _fmt(y + 25), _fmt(x1)), LINE, 1.5, dash=dash), *_head((x1, y + 25), (x1 + 70, y + 25), sort == 'synch')]
        else:
            prims = [_line((x1, y), (x2, y), LINE, 1.5, dash), *_head((x2, y), (x1, y), sort == 'synch')]
        if sort in ('lost', 'found'):
            cx = x2 if sort == 'lost' else x1
            prims.append({'kind': 'ellipse', 'bounds': {'x': cx - 5, 'y': y - 5, 'width': 10, 'height': 10}, 'paint': {'fill': '#334155', 'stroke': '#334155', 'stroke-width': 1.5}})
        meta = _meta(m, 'x_message')
        has_seq = isinstance(meta, Mapping) and meta.get('seq') is not None
        title = str(m.props.get('title') or m.props.get('name') or m.id)
        if sort in ('create', 'delete') and '«' not in title:
            title = '«%s» %s' % (sort, title)
        text = ('%s: ' % meta['seq'] if has_seq else '%d: ' % (n + 1)) + title
        prims.append(_label(text, (x1 + x2) / 2 + (35 if self_ else 0), y - 8, 12, 'middle'))
        items.append({'target': m.id, 'layer': 'relations', 'bounds': _bounds([(min(x1, x2), y), (max(x1, x2) + (70 if self_ else 0), y + 25)], 12), 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
        frames: list[dict[str, Any]] = []
        fragment = _meta(m, 'x_fragment')
        if isinstance(fragment, Mapping) and fragment.get('operator'):
            draw_fragment(m, fragment, 0)
        items.extend(frames)
    caption_text = ('Declaration order, not a verified protocol · %d participants · %d messages · dashed arrows are returns · bars are receiver activations.'
                    % (len(lifelines), len(messages)))
    note = method_caption(items, caption_text)
    if note:
        items.append(note)
    return items
