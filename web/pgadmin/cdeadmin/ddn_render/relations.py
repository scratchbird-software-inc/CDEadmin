##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Relations as lines: the style of a line, its end marks and its label (SBN rendering parts 6a and 6c: ``rendering-relations.md``, ``rendering-labels.md``).

``style`` chooses the colour, width and dash from the relation's role; ``end_marks`` chooses the mark at each end; ``mark_primitives`` draws a mark turned to the
direction the line arrives from; ``label_lines`` breaks a label by the fixed width estimate; ``place_label`` puts it where it keeps clear of boxes, other lines and
other labels. The numbers are the specification's, so the placement equals the reference's.
"""

from __future__ import annotations

import json
import math
import re
import threading
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import nearby
from .card import _fmt
from .roles import REFERENCE_ROOT

Point = tuple[float, float]
Box = tuple[float, float, float, float]            # x, y, width, height
_lock = threading.Lock()
_cache: dict[str, Any] = {}
DASHED = re.compile(r'dependency|realization|include|extend|import|access|merge|manifest|deploy|application|sysml\.(allocate|derive|satisfy|verify|refine|trace|copy|master)|'
                    r'req\.|messageflow|petri\.testarc|bpmn\.association')
NO_MARK = re.compile(r'assoc|uml\.link|commpath|family\.partner|network\.attaches|fbd\.wire|ladder\.series|bpmn\.conversationlink')
MARK_COLOUR = '#475569'                           # the colour the mark reference is drawn in; replaced by the line's colour


def _tables(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    with _lock:
        key = str(root)
        if key not in _cache:
            _cache[key] = (json.loads((root / 'roles.json').read_text(encoding='utf-8'))['relations'],
                           json.loads((root / 'marks.json').read_text(encoding='utf-8'))['marks'])
        return _cache[key]


def relation_role(role: str, root: Path | None = None) -> dict[str, Any] | None:
    """The table row of a relation role (name, colour, width, pattern, start, end) or ``None``."""
    return _tables(root or REFERENCE_ROOT)[0].get(role)


def style(role: str, *, colour: str | None = None, width: float | None = None, dash: Any = None, marks: Sequence[str] = (), reply: bool = False,
          root: Path | None = None) -> dict[str, Any]:
    """Section 2: the line's colour, width and dash. ``colour``, ``width`` and ``dash`` are the relation's own settings and win over the role's."""
    row = relation_role(role, root) or {}
    default_colour = '#b91c1c' if 'forbidden' in marks else '#64748b' if 'tentative' in marks else row.get('colour')
    dashed = bool(DASHED.search(role)) or reply
    chosen = dash if dash is not None else ('6 4' if ('forbidden' in marks or 'tentative' in marks) else row.get('pattern') or ('6 4' if dashed else ''))
    if isinstance(chosen, list):
        chosen = ' '.join(_fmt(float(v)) for v in chosen)
    elif chosen == 'dotted':
        chosen = '2 3'
    elif chosen == 'dashed':
        chosen = '6 4'
    elif chosen in ('solid', None):
        chosen = ''
    return {'stroke': colour or default_colour or MARK_COLOUR, 'width': float(width if width is not None else row.get('width', 1.5)), 'dash': str(chosen)}


def end_marks(role: str, *, source: str = '', target: str = '', root: Path | None = None) -> tuple[str, str]:
    """Section 3: the marks at the source and the target end, from the endpoint's own mark first, then the role's ``start`` and ``end``, then the role's own rule."""
    row = relation_role(role, root) or {}
    rename = {'diamond': 'filled-diamond', 'hollow_diamond': 'diamond', 'filled_triangle': 'filled-triangle'}
    start = source or rename.get(row.get('start') or '', row.get('start') or '')
    end = target or rename.get(row.get('end') or '', row.get('end') or '')
    if not end:
        end = 'triangle' if role in ('uml.generalization', 'uml.realization') else 'filled' if role == 'uml.extension' else 'circle' if role == 'petri.inhibitor' \
            else 'none' if NO_MARK.search(role) else 'open'
    if role == 'sysml.composition' and not start:
        start = 'filled-diamond'
    return start, end


def mark_primitives(name: str, tip: Point, towards: Point, stroke: str, root: Path | None = None) -> list[dict[str, Any]]:
    """Section 4: the mark drawn at ``tip`` for a line arriving from ``towards`` (the last interior point). ``none`` and an empty name draw nothing."""
    if name in ('none', ''):
        return []
    marks = _tables(root or REFERENCE_ROOT)[1]
    drawing = marks.get(name) or marks['open']
    dx, dy = tip[0] - towards[0], tip[1] - towards[1]
    length = math.hypot(dx, dy) or 1.0
    c, s = dx / length, dy / length

    def at(u: float, v: float) -> Point:
        return tip[0] + u * c - v * s, tip[1] + u * s + v * c

    out: list[dict[str, Any]] = []
    for p in drawing['primitives']:
        paint = {k: (stroke if v == MARK_COLOUR else v) for k, v in p['paint'].items()}
        if p['kind'] == 'ellipse':
            b = p['bounds']
            cx, cy = at(b['x'] + b['width'] / 2, b['y'] + b['height'] / 2)
            out.append({'kind': 'ellipse', 'bounds': {'x': round(cx - b['width'] / 2, 3), 'y': round(cy - b['height'] / 2, 3), 'width': b['width'], 'height': b['height']}, 'paint': paint})
            continue

        def move(match: re.Match[str]) -> str:
            x, y = at(float(match.group(1)), float(match.group(2)))
            return '%s,%s' % (_fmt(x), _fmt(y))

        out.append({'kind': 'path', 'd': re.sub(r'(-?\d*\.?\d+),(-?\d*\.?\d+)', move, p['d']), 'paint': paint})
    return out


# ---- labels (rendering-labels) ----------------------------------------------------------------------------------------------------------------------------

def _char_factor(ch: str) -> float:
    if ord(ch) > 0x24F:
        return 1.0
    if ch in 'MW@#%':
        return 0.9
    if ch in "il.,' :;":
        return 0.4
    return 0.65


def label_width(value: str, size: float) -> float:
    """Section 2: the fixed estimate, not the font measurement, so every program counts the same boxes."""
    total = 0.0
    for ch in value:                           # a plain left-to-right sum, as the reference adds it: Python 3.12's sum() of floats is compensated and can differ in the last bit (164.00000000000003 against 164)
        total += _char_factor(ch) * size
    return total + 8


def label_box(value: str, x: float, y: float, size: float, anchor: str = 'start') -> Box:
    width = label_width(value, size)
    return x - (width / 2 if anchor == 'middle' else width if anchor == 'end' else 0) - 4, y - size - 3, width, size + 8


def label_lines(value: str, route: Sequence[Point], size: float) -> list[str]:
    """Section 3: words added to a line while its estimated width stays within the allowed width (180, or the route's horizontal span minus 16, held to 48 to 180)."""
    span = abs(route[-1][0] - route[0][0]) if route else 0.0
    available = 180.0 if span < 48 else max(48.0, min(180.0, span - 16))
    lines: list[str] = []
    for word in value.split():
        previous = lines[-1] if lines else None
        candidate = previous + ' ' + word if previous else word
        if previous and label_width(candidate, size) > available:
            lines.append(word)
        elif previous:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def _segment_distance(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length)) if length else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _route_meets(points: Sequence[Point], box: Box) -> bool:
    from .routing import route_intersects
    return route_intersects(points, box)


def place_label(value: str, points: Sequence[Point], obstacles: Sequence[Box], reserved: list[Box], size: float, avoid_route: bool = False, *, start: bool = False,
                end: bool = False, routes: Sequence[Sequence[Point]] = ()) -> dict[str, Any]:
    """Section 4: where a label goes. ``obstacles[0]`` is the title band. Returns the box, the baseline start point and an optional leader (``from``, ``to``).
    The box is appended to ``reserved``."""
    lines = value.split('\n')
    measured = [label_box(line, 0, 0, size) for line in lines]
    width = max(m[2] for m in measured)
    height = measured[0][3] + (len(lines) - 1) * size * 1.25

    def meets(a: Box, b: Box) -> bool:
        return a[0] < b[0] + b[2] + 4 and a[0] + a[2] + 4 > b[0] and a[1] < b[1] + b[3] + 4 and a[1] + a[3] + 4 > b[1]

    def free(b: Box) -> bool:
        area = (b[0] - 5, b[1] - 5, b[0] + b[2] + 5, b[1] + b[3] + 5)
        return all(not meets(b, o) for o in nearby.boxes(obstacles, *area)) and all(not meets(b, o) for o in nearby.boxes(reserved, *area))

    segments = [{'a': points[i], 'b': points[i + 1], 'length': math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1])} for i in range(len(points) - 1)]
    longest = sorted(segments, key=lambda s: -s['length'])[:16]
    anchors: list[dict[str, Any]] = []
    total = sum(s['length'] for s in segments)
    for fraction in (0.5, 0.4, 0.6, 0.25, 0.75):
        remaining = total * fraction
        for s in segments:
            if remaining > s['length']:
                remaining -= s['length']
                continue
            t = remaining / s['length'] if s['length'] else 0.0
            anchors.append({'point': (s['a'][0] + (s['b'][0] - s['a'][0]) * t, s['a'][1] + (s['b'][1] - s['a'][1]) * t),
                            'horizontal': abs(s['b'][0] - s['a'][0]) >= abs(s['b'][1] - s['a'][1]), 'cost': abs(fraction - 0.5) * 20})
            break
    for rank, s in enumerate(longest):
        for fraction in (0.5, 0.25, 0.75):
            anchors.append({'point': (s['a'][0] + (s['b'][0] - s['a'][0]) * fraction, s['a'][1] + (s['b'][1] - s['a'][1]) * fraction),
                            'horizontal': abs(s['b'][0] - s['a'][0]) >= abs(s['b'][1] - s['a'][1]), 'cost': 3 + rank * 3 + abs(fraction - 0.5) * s['length'] * 0.1})
    first, last = (segments[0] if segments else None), (segments[-1] if segments else None)
    for a in anchors:
        if start and first and len(segments) > 1 and _segment_distance(a['point'], first['a'], first['b']) < 1:
            a['cost'] += 60
        if end and last and len(segments) > 1 and _segment_distance(a['point'], last['a'], last['b']) < 1:
            a['cost'] += 60
        x, y = a['point']
        if any(_segment_distance((x, y), p, q) < 3 for p, q in nearby.segments(routes, x - 4, y - 4, x + 4, y + 4)):
            a['cost'] += 40
    candidates: list[dict[str, Any]] = []
    for a in anchors:
        point = a['point']
        for vertical in (a['horizontal'], not a['horizontal']):
            for gap in (8, 24, 40, 64, 88, 120, 160):
                for side in (-1, 1):
                    if vertical:
                        box = (point[0] - width / 2, point[1] - gap - height if side < 0 else point[1] + gap, width, height)
                    else:
                        box = (point[0] - gap - width if side < 0 else point[0] + gap, point[1] - height / 2, width, height)
                    candidates.append({'box': box, 'point': point, 'cost': gap + a['cost'] + (0 if vertical == a['horizontal'] else 4)})
    band = next(iter(obstacles), (0, 0, 0, 0))
    chosen = None
    for c in sorted(candidates, key=lambda c: c['cost']):                       # a stable sort: ties keep the order made
        b = c['box']
        if b[1] >= band[1] + band[3] and free(b) and \
                (not avoid_route or not _route_meets(points, (b[0] - 5, b[1] - 5, b[2] + 10, b[3] + 10))):
            chosen = c
            break
    on_line = None
    if chosen is None or chosen['cost'] >= 40:
        for s in sorted(((i, s) for i, s in enumerate(segments)), key=lambda t: (-t[1]['length'], t[0])):
            seg = s[1]
            horizontal = abs(seg['b'][0] - seg['a'][0]) >= abs(seg['b'][1] - seg['a'][1])
            if seg['length'] < (width if horizontal else height) + 24:
                break
            point = ((seg['a'][0] + seg['b'][0]) / 2, (seg['a'][1] + seg['b'][1]) / 2)
            box = (point[0] - width / 2, point[1] - height / 2, width, height)
            if free(box):
                on_line = {'box': box, 'point': point}
                break
    pick = on_line or chosen
    point = pick['point'] if pick else (points[0] if points else (0.0, 0.0))
    if pick:
        box = pick['box']
    else:
        bottom = max([point[1], *[o[1] + o[3] for o in obstacles], *[o[1] + o[3] for o in reserved], *([p[1] for p in points] if avoid_route else [])])
        box = (point[0] - width / 2, bottom + 16, width, height)
    reserved.append(box)
    closest = (max(box[0], min(box[0] + box[2], point[0])), max(box[1], min(box[1] + box[3], point[1])))
    out: dict[str, Any] = {'box': box, 'text_at': (box[0] + 4, box[1] + size + 3)}
    if math.hypot(point[0] - closest[0], point[1] - closest[1]) > 18:
        out['leader'] = (point, closest)
    return out
