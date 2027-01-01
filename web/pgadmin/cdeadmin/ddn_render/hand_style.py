##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The hand-drawn look (``style.look`` ``handdrawn``, ``rendering-handdrawn.md``): the outlines of a finished drawing redrawn a little crooked and twice.

It works on the items of a scene and on nothing else: texts, pictures, places, bounds, transforms and clips stay as they are, whatever the diagram type. The wobble is
computed with whole 32-bit numbers from ``style.seed`` and the place of the primitive in the scene, so the same file always gives the same drawing, and its size follows
``style.roughness`` and the size of the shape. The section numbers below are those of the chapter.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from .datascene import js_number

Point = tuple[float, float]
Look = Mapping[str, Any]

LOOK, DEFAULT_SEED, DEFAULT_ROUGHNESS, MAX_ROUGHNESS = 'handdrawn', 42, 1.0, 3.0
K = 0.5522847498                                                     # the control distance of a quarter of an ellipse drawn as a cubic
MASK = 0xFFFFFFFF
SECOND_PASS = 0xA5A5A5A5
NEAR = 1e-6                                                          # far below the three decimals of a drawing
_TOKEN = re.compile(r'[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_SPACE = re.compile(r'[\s,]*')
_COUNTS = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'A': 7, 'Z': 0}


@dataclass
class Segment:
    """A line (no controls), a cubic (two controls) or an arc (its radii, rotation and two flags) to ``end``."""
    end: Point
    controls: tuple[Point, Point] | None = None
    arc: tuple[float, float, float, int, int] | None = None


@dataclass
class Subpath:
    start: Point
    segments: list[Segment] = field(default_factory=list)
    closed: bool = False


# -- the random numbers (sections 3 and 4) ---------------------------------------------------------------------------------------------------------------------
def generator(seed: int) -> Callable[[], int]:
    """mulberry32: each call gives the next unsigned 32-bit number of the seed."""
    state = seed & MASK

    def following() -> int:
        nonlocal state
        state = (state + 0x6D2B79F5) & MASK
        t = ((state ^ (state >> 15)) * (state | 1)) & MASK
        t = ((t + (((t ^ (t >> 7)) * (t | 61)) & MASK)) & MASK) ^ t
        return t ^ (t >> 14)
    return following


def unit_numbers(seed: int) -> Callable[[], float]:
    """Numbers from -1 up to just under 1, in steps of 1/1024."""
    following = generator(seed)
    return lambda: (following() >> 21) / 1024 - 1


def primitive_seed(seed: int, item: int, primitive: int) -> int:
    return (seed + (item + 1) * 0x9E3779B1 + (primitive + 1) * 0x85EBCA6B) & MASK


def _same(a: Point, b: Point) -> bool:
    """The same point. A path of relative commands comes back to its start with the error of a sum of binary fractions, which is not a distance."""
    return abs(a[0] - b[0]) <= NEAR and abs(a[1] - b[1]) <= NEAR


# -- the shape as subpaths (section 5) -------------------------------------------------------------------------------------------------------------------------
def _rectangle(bounds: Mapping[str, float], paint: Mapping[str, Any]) -> list[Subpath]:
    x, y, w, h = (float(bounds[k]) for k in ('x', 'y', 'width', 'height'))
    rx, ry = paint.get('rx'), paint.get('ry')
    rx, ry = (float(v or 0) for v in (ry if rx is None else rx, rx if ry is None else ry))
    rx, ry = min(rx, w / 2), min(ry, h / 2)
    if rx <= 0 or ry <= 0:
        return [Subpath((x, y), [Segment((x + w, y)), Segment((x + w, y + h)), Segment((x, y + h)), Segment((x, y))], True)]
    return [Subpath((x + rx, y), [
        Segment((x + w - rx, y)), Segment((x + w, y + ry), ((x + w - rx + K * rx, y), (x + w, y + ry - K * ry))),
        Segment((x + w, y + h - ry)), Segment((x + w - rx, y + h), ((x + w, y + h - ry + K * ry), (x + w - rx + K * rx, y + h))),
        Segment((x + rx, y + h)), Segment((x, y + h - ry), ((x + rx - K * rx, y + h), (x, y + h - ry + K * ry))),
        Segment((x, y + ry)), Segment((x + rx, y), ((x, y + ry - K * ry), (x + rx - K * rx, y)))], True)]


def _ellipse(bounds: Mapping[str, float]) -> list[Subpath]:
    rx, ry = bounds['width'] / 2, bounds['height'] / 2
    cx, cy = bounds['x'] + rx, bounds['y'] + ry
    return [Subpath((cx + rx, cy), [
        Segment((cx, cy + ry), ((cx + rx, cy + K * ry), (cx + K * rx, cy + ry))), Segment((cx - rx, cy), ((cx - K * rx, cy + ry), (cx - rx, cy + K * ry))),
        Segment((cx, cy - ry), ((cx - rx, cy - K * ry), (cx - K * rx, cy - ry))), Segment((cx + rx, cy), ((cx + K * rx, cy - ry), (cx + rx, cy - K * ry)))], True)]


def _commands(d: str) -> list[tuple[str, list[float]]] | None:
    """The commands of a path text with the numbers of each, or None for a text that cannot be read or has a command the chapter does not list."""
    out: list[tuple[str, list[float]]] = []
    at, command, values = _SPACE.match(d).end(), '', []
    while at < len(d):
        if command.upper() == 'A' and len(values) % 7 in (3, 4) and d[at] in '01':       # the two flags of an arc may stand together without a space
            values.append(float(d[at]))
            at = _SPACE.match(d, at + 1).end()
            continue
        found = _TOKEN.match(d, at)
        if found is None:
            return None
        token = found.group()
        at = _SPACE.match(d, found.end()).end()
        if token.isalpha():
            if token.upper() not in _COUNTS:
                return None
            if command:
                out.append((command, values))
            command, values = token, []
        elif not command:
            return None
        elif command in 'Zz':                                       # numbers after a Z: a new subpath at the start point of the last one, its points are lines
            out.append((command, []))
            command, values = 'L' if command == 'Z' else 'l', [float(token)]
        else:
            values.append(float(token))
    if command:
        out.append((command, values))
    for name, numbers in out:
        count = _COUNTS[name.upper()]
        if (count and (not numbers or len(numbers) % count)) or (not count and numbers):
            return None
    return out


def parse_path(d: str) -> list[Subpath] | None:
    """The subpaths of a path text in absolute coordinates, or None when the path stays as it is drawn."""
    commands = _commands(d)
    if not commands or commands[0][0] not in 'Mm':
        return None
    out: list[Subpath] = []
    point: Point = (0.0, 0.0)
    start: Point = point
    mirror: Point | None = None                                      # the last control of the previous cubic
    current: Subpath | None = None
    for name, numbers in commands:
        kind, relative = name.upper(), name.islower()
        if kind == 'Z':
            if current is not None:
                if not _same(point, start):
                    current.segments.append(Segment(start))
                current.closed = True
            point, mirror, current = start, None, None
            continue
        count = _COUNTS[kind]
        for k in range(0, len(numbers), count):
            part = numbers[k:k + count]
            px, py = point
            ox, oy = point if relative else (0.0, 0.0)
            if kind == 'M' and k == 0:
                point = start = (ox + part[0], oy + part[1])
                current, mirror = Subpath(start), None
                out.append(current)
                continue
            if current is None:
                current = Subpath(start)
                out.append(current)
            last: Point | None = None
            if kind == 'H':
                segment = Segment((ox + part[0], py))
            elif kind == 'V':
                segment = Segment((px, oy + part[0]))
            elif kind in 'ML':
                segment = Segment((ox + part[0], oy + part[1]))
            elif kind == 'A':
                segment = Segment((ox + part[5], oy + part[6]), None, (part[0], part[1], part[2], int(part[3] != 0), int(part[4] != 0)))
            else:
                points = [(ox + part[j], oy + part[j + 1]) for j in range(0, count, 2)]
                end = points[-1]
                if kind == 'Q':
                    q = points[0]
                    controls = ((px + 2 / 3 * (q[0] - px), py + 2 / 3 * (q[1] - py)), (end[0] + 2 / 3 * (q[0] - end[0]), end[1] + 2 / 3 * (q[1] - end[1])))
                elif kind == 'S':
                    controls = ((2 * px - mirror[0], 2 * py - mirror[1]) if mirror is not None else point, points[0])
                else:
                    controls = (points[0], points[1])
                segment = Segment(end, controls)
                last = controls[1] if kind != 'Q' else None
            current.segments.append(segment)
            point, mirror = segment.end, last
    return out


def subpaths(primitive: Mapping[str, Any]) -> list[Subpath] | None:
    kind = primitive.get('kind')
    if kind == 'rect':
        return _rectangle(primitive['bounds'], primitive['paint'])
    if kind == 'ellipse':
        return _ellipse(primitive['bounds'])
    return parse_path(str(primitive.get('d') or '')) if kind == 'path' else None


# -- the drawing pass (sections 6 to 8) ------------------------------------------------------------------------------------------------------------------------
def extent(paths: Sequence[Subpath]) -> float:
    points = [p for path in paths for p in (path.start, *(q for s in path.segments for q in (*(s.controls or ()), s.end)))]
    if not points:
        return 0.0
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def _chord(a: Point, b: Point) -> float:
    return math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)


def _pair(x: float, y: float) -> str:
    return '%s,%s' % tuple(js_number((math.floor(v * 100 + 0.5) / 100) or 0.0) for v in (x, y))


def _single_line(paths: Sequence[Subpath]) -> bool:
    if len(paths) != 1 or paths[0].closed or len(paths[0].segments) != 1:
        return False
    segment = paths[0].segments[0]
    return segment.controls is None and segment.arc is None and not _same(segment.end, paths[0].start)


def draw_pass(paths: Sequence[Subpath], seed: int, amplitude: float, lengthen: bool) -> str:
    """The path text of one pass. ``lengthen`` is True for a single straight line that is not a connector: it is drawn a little too long at both ends."""
    unit = unit_numbers(seed)
    if lengthen:
        a, b = paths[0].start, paths[0].segments[0].end
        length = _chord(a, b)
        dx, dy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        back, on = (unit() + 1) / 2 * amplitude, (unit() + 1) / 2 * amplitude
        paths = [Subpath((a[0] - dx * back, a[1] - dy * back), [Segment((b[0] + dx * on, b[1] + dy * on))])]
    out: list[str] = []
    for path in paths:
        points = [path.start, *(s.end for s in path.segments)]
        chords = [_chord(points[i], points[i + 1]) for i in range(len(path.segments))]
        vertex = [0 if _same(points[i], path.start) else i for i in range(len(points))]        # a segment that ends on the start point ends on the start vertex
        shortest = [math.inf] * len(points)
        for i, c in enumerate(chords):
            if c > NEAR:
                shortest[vertex[i]] = min(shortest[vertex[i]], c)
                shortest[vertex[i + 1]] = min(shortest[vertex[i + 1]], c)
        offsets: list[Point] = [(0.0, 0.0)] * len(points)

        def move(i: int) -> None:
            size = min(0.6 * amplitude, shortest[i] / 4)
            ux = unit()
            offsets[i] = (ux * size, unit() * size)
        move(0)
        at = (path.start[0] + offsets[0][0], path.start[1] + offsets[0][1])
        out.append('M' + _pair(*at))
        for i, segment in enumerate(path.segments):
            p, q, c = points[i], points[i + 1], chords[i]
            if vertex[i + 1]:
                move(i + 1)
            before, after = offsets[vertex[i]], offsets[vertex[i + 1]]
            to = (q[0] + after[0], q[1] + after[1])
            if segment.arc is not None:
                rx, ry, turn, large, sweep = segment.arc
                out.append('A%s %s %d,%d %s' % (_pair(rx, ry), js_number(turn), large, sweep, _pair(*to)))
            elif segment.controls is not None:
                numbers = [unit() for _ in range(4)]
                size = min(0.6 * amplitude, c / 4)
                (x1, y1), (x2, y2) = segment.controls
                out.append('C%s %s %s' % (_pair(x1 + before[0] + numbers[0] * size, y1 + before[1] + numbers[1] * size),
                                          _pair(x2 + after[0] + numbers[2] * size, y2 + after[1] + numbers[3] * size), _pair(*to)))
            else:
                first, second = unit(), unit()
                if c > NEAR:
                    bow = min(0.8 * amplitude, c / 5)
                    nx, ny = -(q[1] - p[1]) / c, (q[0] - p[0]) / c
                    wx, wy = to[0] - at[0], to[1] - at[1]
                    out.append('C%s %s %s' % (_pair(at[0] + wx / 3 + nx * first * bow, at[1] + wy / 3 + ny * first * bow),
                                              _pair(at[0] + 2 * wx / 3 + nx * second * bow, at[1] + 2 * wy / 3 + ny * second * bow), _pair(*to)))
                else:
                    out.append('L' + _pair(*to))
            at = to
        if path.closed:
            out.append('Z')
    return ''.join(out)


# -- primitives and items (sections 1, 2 and 9) ----------------------------------------------------------------------------------------------------------------
def _width(paint: Mapping[str, Any]) -> float:
    try:
        return float(paint.get('stroke-width', 1))
    except (TypeError, ValueError):
        return 1.0


def redraw(primitive: Mapping[str, Any], layer: str, seed: int, roughness: float) -> list[Mapping[str, Any]]:
    """The one or two paths that replace a primitive, or the primitive itself when it stays. ``seed`` is that of :func:`primitive_seed`."""
    paint = primitive.get('paint')
    if primitive.get('kind') not in ('rect', 'ellipse', 'path') or not isinstance(paint, Mapping) or 'sbn-decoration' in paint:
        return [primitive]
    stroked = paint.get('stroke') not in (None, 'none') and _width(paint) != 0
    if not stroked and paint.get('fill') == 'none':
        return [primitive]
    paths = subpaths(primitive)
    if not paths:
        return [primitive]
    amplitude = roughness * min(2.5, extent(paths) / 50)
    lengthen = layer != 'relations' and _single_line(paths)
    drawn = {k: v for k, v in paint.items() if k not in ('rx', 'ry')}
    drawn['stroke-linejoin'] = 'round'
    if paint.get('stroke-dasharray') in (None, '', 'none'):
        drawn['stroke-linecap'] = 'round'
    rest = {k: v for k, v in primitive.items() if k not in ('kind', 'bounds', 'd', 'paint')}
    out = [{**rest, 'kind': 'path', 'd': draw_pass(paths, seed, amplitude, lengthen), 'paint': drawn}]
    if stroked:
        out.append({**rest, 'kind': 'path', 'd': draw_pass(paths, seed ^ SECOND_PASS, amplitude, lengthen), 'paint': {**drawn, 'fill': 'none'}})
    return out


def own_look(props: Any) -> dict[str, Any]:
    """The values of the look that a record, an appearance or a view writes itself."""
    style = props.get('style') if isinstance(props, Mapping) else None
    return {k: style[k] for k in ('look', 'seed', 'roughness') if k in style and style[k] is not None} if isinstance(style, Mapping) else {}


def _settings(look: Look) -> tuple[int, float] | None:
    """The seed and the roughness of a look, or None for the plain drawing."""
    if look.get('look') != LOOK:
        return None
    seed, roughness = look.get('seed'), look.get('roughness')
    numeric = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)                                               # noqa: E731
    size = min(MAX_ROUGHNESS, max(0.0, float(roughness))) if numeric(roughness) else DEFAULT_ROUGHNESS
    return (int(seed) if numeric(seed) else DEFAULT_SEED, size) if size > 0 else None


def apply(items: Sequence[dict[str, Any]], view: Look, own: Mapping[str, Look]) -> list[dict[str, Any]]:
    """The items of a finished scene with their look. ``view`` is the look of the view, ``own`` what the elements and relations write themselves, by their id; an item that
    a panel took from another view carries that view's own values in ``look`` (see :func:`mark`)."""
    out = []
    for index, item in enumerate(items):
        embedded = item.get('look')
        if embedded is not None:
            item = {k: v for k, v in item.items() if k != 'look'}
        look = _settings({**view, **(embedded if embedded is not None else own.get(str(item.get('target')), {}))})
        if look is not None and item.get('layer') != 'views':
            layer = str(item.get('layer'))
            item = {**item, 'primitives': [p for j, primitive in enumerate(item['primitives']) for p in redraw(primitive, layer, primitive_seed(look[0], index, j), look[1])]}
        out.append(item)
    return out


def mark(items: Sequence[dict[str, Any]], view: Look, own: Mapping[str, Look]) -> list[dict[str, Any]]:
    """The items of a view that is drawn inside another one: they keep what the view and its elements write, and are redrawn with the page that holds them."""
    return [{**item, 'look': {**view, **own.get(str(item.get('target')), {})}} for item in items]
