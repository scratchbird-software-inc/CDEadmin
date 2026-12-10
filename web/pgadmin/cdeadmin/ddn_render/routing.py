##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The geometry of a connector's route (DDN rendering part 6b-1, ``rendering-route-geometry.md``).

Pure functions on points and boxes: cleaning a route, the orthogonal route around obstacles, rounded corners, whether a route meets a box, crossing marks (gap,
bridge, square bridge) and the route of one connector between two attachment points. A point is an ``(x, y)`` tuple; a box is ``(x, y, width, height)``.
"""

from __future__ import annotations

import math
from typing import Sequence

Point = tuple[float, float]
Box = tuple[float, float, float, float]

CLEARANCE = 18.0                  # section 2: the lane clearance of the orthogonal route
BLOCK_MARGIN = 3.0
EPSILON = 0.001


def _num(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def clean(points: Sequence[Point]) -> list[Point]:
    """Section 1: drop repeated points and the middle point of three that are collinear and not folding back."""
    kept: list[Point] = []
    for p in points:
        if kept and kept[-1] == p:
            continue
        while len(kept) >= 2:
            a, b = kept[-2], kept[-1]
            cross = (b[0] - a[0]) * (p[1] - b[1]) - (b[1] - a[1]) * (p[0] - b[0])
            dot = (b[0] - a[0]) * (p[0] - b[0]) + (b[1] - a[1]) * (p[1] - b[1])
            if abs(cross) <= EPSILON and dot >= 0:
                kept.pop()
            else:
                break
        kept.append(p)
    return kept


def _blocked(p: Point, q: Point, r: Box) -> bool:
    x, y, w, h = r
    if p[0] == q[0]:
        return x - BLOCK_MARGIN < p[0] < x + w + BLOCK_MARGIN and max(p[1], q[1]) > y - BLOCK_MARGIN and min(p[1], q[1]) < y + h + BLOCK_MARGIN
    if p[1] == q[1]:
        return y - BLOCK_MARGIN < p[1] < y + h + BLOCK_MARGIN and max(p[0], q[0]) > x - BLOCK_MARGIN and min(p[0], q[0]) < x + w + BLOCK_MARGIN
    return False


def orthogonal(a: Point, b: Point, obstacles: Sequence[Box] = ()) -> list[Point]:
    """Section 2: a route of horizontal and vertical segments from a to b; the candidates in the specified order, the best (fewest blocked, then shortest) first."""
    c = CLEARANCE
    mid = (a[0] + b[0]) / 2
    candidates: list[list[Point]] = [[a, (b[0], a[1]), b], [a, (a[0], b[1]), b], [a, (mid, a[1]), (mid, b[1]), b]]
    top = min([a[1], b[1]] + [o[1] for o in obstacles]) - c
    bottom = max([a[1], b[1]] + [o[1] + o[3] for o in obstacles]) + c
    left = min([a[0], b[0]] + [o[0] for o in obstacles]) - c
    right = max([a[0], b[0]] + [o[0] + o[2] for o in obstacles]) + c
    candidates += [[a, (a[0], y), (b[0], y), b] for y in (top, bottom)]
    candidates += [[a, (x, a[1]), (x, b[1]), b] for x in (left, right)]
    near = [o for o in obstacles if o[0] < max(a[0], b[0]) + c and o[0] + o[2] > min(a[0], b[0]) - c and o[1] < max(a[1], b[1]) + c and o[1] + o[3] > min(a[1], b[1]) - c][:12]
    for o in near:
        candidates += [[a, (a[0], y), (b[0], y), b] for y in (o[1] - c, o[1] + o[3] + c)]
    scored = []
    for index, points in enumerate(candidates):
        deduped = [p for i, p in enumerate(points) if i == 0 or p != points[i - 1]]
        blocked = sum(1 for i in range(1, len(deduped)) for o in obstacles if _blocked(deduped[i - 1], deduped[i], o))
        length = sum(abs(deduped[i][0] - deduped[i - 1][0]) + abs(deduped[i][1] - deduped[i - 1][1]) for i in range(1, len(deduped)))
        scored.append((blocked, length, index, deduped))
    scored.sort(key=lambda s: (s[0], s[1], s[2]))                  # equal scores keep the order above
    return scored[0][3]


def rounded(points: Sequence[Point], radius: float) -> str:
    """Section 3: the path with rounded corners (``M``, ``L``, ``Q``); fewer than two points give the empty path."""
    if len(points) < 2:
        return ''
    out = ['M%s,%s' % (_num(points[0][0]), _num(points[0][1]))]
    for i in range(1, len(points) - 1):
        a, b, c = points[i - 1], points[i], points[i + 1]
        before, after = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(c[0] - b[0], c[1] - b[1])
        r = min(radius, before / 2, after / 2)
        if before == 0 or after == 0:
            out.append('L%s,%s' % (_num(b[0]), _num(b[1])))
            continue
        s = (b[0] - (b[0] - a[0]) / before * r, b[1] - (b[1] - a[1]) / before * r)
        e = (b[0] + (c[0] - b[0]) / after * r, b[1] + (c[1] - b[1]) / after * r)
        out.append('L%s,%sQ%s,%s %s,%s' % (_num(s[0]), _num(s[1]), _num(b[0]), _num(b[1]), _num(e[0]), _num(e[1])))
    last = points[-1]
    out.append('L%s,%s' % (_num(last[0]), _num(last[1])))
    return ''.join(out)


def rounded_points(points: Sequence[Point], radius: float) -> list[Point]:
    """Section 3: sample points of a rounded route (used for labels and crossings): each corner is its start point then eight points of the quadratic curve."""
    if len(points) < 2:
        return list(points)
    out: list[Point] = [points[0]]
    for i in range(1, len(points) - 1):
        a, b, c = points[i - 1], points[i], points[i + 1]
        before, after = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(c[0] - b[0], c[1] - b[1])
        if before == 0 or after == 0:
            continue
        r = min(radius, before / 2, after / 2)
        s = (b[0] - (b[0] - a[0]) / before * r, b[1] - (b[1] - a[1]) / before * r)
        e = (b[0] + (c[0] - b[0]) / after * r, b[1] + (c[1] - b[1]) / after * r)
        out.append(s)
        for step in range(1, 9):
            t = step / 8
            out.append(((1 - t) ** 2 * s[0] + 2 * (1 - t) * t * b[0] + t * t * e[0], (1 - t) ** 2 * s[1] + 2 * (1 - t) * t * b[1] + t * t * e[1]))
    out.append(points[-1])
    return out


def _segment_meets(p: Point, q: Point, box: Box) -> bool:
    """Liang-Barsky: the segment p-q against the closed rectangle."""
    x, y, w, h = box
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - x), (dx, x + w - p[0]), (-dy, p[1] - y), (dy, y + h - p[1])):
        if pk == 0:
            if qk < 0:
                return False
        else:
            t = qk / pk
            if pk < 0:
                if t > t1:
                    return False
                t0 = max(t0, t)
            else:
                if t < t0:
                    return False
                t1 = min(t1, t)
    return t0 <= t1


def route_intersects(points: Sequence[Point], box: Box) -> bool:
    """Section 4: any segment of the route meets the box."""
    if len(points) == 1:
        return box[0] <= points[0][0] <= box[0] + box[2] and box[1] <= points[0][1] <= box[1] + box[3]
    return any(_segment_meets(points[i - 1], points[i], box) for i in range(1, len(points)))


def crossing(points: Sequence[Point], prior: Sequence[Sequence[Point]], mode: str = 'gap') -> str:
    """Section 5: the path of a route with its crossings of earlier routes marked as a gap, a bridge or a square bridge."""
    arc = [0.0]
    for i in range(1, len(points)):
        arc.append(arc[-1] + math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]))
    total = arc[-1]
    found: list[float] = []
    for i in range(1, len(points)):
        p, q = points[i - 1], points[i]
        for other in prior:
            for j in range(1, len(other)):
                u, v = other[j - 1], other[j]
                d1, d2 = (q[0] - p[0], q[1] - p[1]), (v[0] - u[0], v[1] - u[1])
                det = d1[0] * d2[1] - d1[1] * d2[0]
                if abs(det) < EPSILON:
                    continue
                t = ((u[0] - p[0]) * d2[1] - (u[1] - p[1]) * d2[0]) / det
                s = ((u[0] - p[0]) * d1[1] - (u[1] - p[1]) * d1[0]) / det
                if not (0 <= t <= 1 and 0 <= s <= 1):
                    continue
                at = arc[i - 1] + t * (arc[i] - arc[i - 1])
                if 7 < at < total - 7 and all(abs(at - f) >= 14 for f in found):
                    x, y = p[0] + d1[0] * t, p[1] + d1[1] * t
                    shared = any(abs(d1[0] * (w[1] - r[1]) - d1[1] * (w[0] - r[0])) < EPSILON and abs((x - r[0]) * d1[1] - (y - r[1]) * d1[0]) < EPSILON
                                 and min(r[0], w[0]) - 0.01 <= x <= max(r[0], w[0]) + 0.01 and min(r[1], w[1]) - 0.01 <= y <= max(r[1], w[1]) + 0.01
                                 for o2 in prior for r, w in zip(o2, o2[1:]))
                    if not shared:                        # where the routes run together is a junction, not a crossing
                        found.append(at)
    found.sort()

    def at_arc(length: float) -> Point:
        i = 1
        while i < len(arc) - 1 and arc[i] < length:
            i += 1
        f = (length - arc[i - 1]) / max(0.001, arc[i] - arc[i - 1])
        return points[i - 1][0] + (points[i][0] - points[i - 1][0]) * f, points[i - 1][1] + (points[i][1] - points[i - 1][1]) * f

    out = ['M%s,%s' % (_num(points[0][0]), _num(points[0][1]))]
    cursor = 0.0

    def append(end: float) -> None:
        nonlocal cursor
        for i in range(1, len(arc)):
            if cursor < arc[i] < end:
                out.append('L%s,%s' % (_num(points[i][0]), _num(points[i][1])))
        p = at_arc(end)
        out.append('L%s,%s' % (_num(p[0]), _num(p[1])))
        cursor = end

    for hit in found:
        start, end, middle = at_arc(hit - 6), at_arc(hit + 6), at_arc(hit)
        span = math.hypot(end[0] - start[0], end[1] - start[1]) or 1.0
        px, py = -(end[1] - start[1]) / span * 9, (end[0] - start[0]) / span * 9
        append(hit - 6)
        if mode == 'bridge':
            out.append('Q%s,%s %s,%s' % (_num(middle[0] + px), _num(middle[1] + py), _num(end[0]), _num(end[1])))
        elif mode == 'square_bridge':
            out.append('L%s,%sL%s,%sL%s,%s' % (_num(start[0] + px), _num(start[1] + py), _num(end[0] + px), _num(end[1] + py), _num(end[0]), _num(end[1])))
        else:
            out.append('M%s,%s' % (_num(end[0]), _num(end[1])))
        cursor = hit + 6
    append(total)
    return ''.join(out)


def port_route(a: Point, b: Point, source: Point, target: Point, from_box: Box, to_box: Box, obstacles: Sequence[Box] = (), clearance: float = 28.0,
               object_clearance: float = 16.0, radius: float = 0.0, parallel: int = 0, prior: Sequence[Sequence[Point]] = ()) -> list[Point]:
    """Section 6: the route of one connector between attachment points a and b, leaving in the directions ``source`` and ``target`` (unit vectors)."""
    def escape(p: Point, n: Point, body: Box) -> Point:
        if n[0]:
            face = body[0] + body[2] - p[0] if n[0] > 0 else p[0] - body[0]
        else:
            face = body[1] + body[3] - p[1] if n[1] > 0 else p[1] - body[1]
        reach = max(clearance + radius, face + object_clearance + radius + 0.01)
        return p[0] + n[0] * reach, p[1] + n[1] * reach

    s, t = escape(a, source, from_box), escape(b, target, to_box)
    bodies = list(obstacles) + [from_box] + ([] if from_box == to_box else [to_box])
    grown = [(r[0] - object_clearance, r[1] - object_clearance, r[2] + 2 * object_clearance, r[3] + 2 * object_clearance) for r in bodies]
    middle: list[list[Point]] = [orthogonal(s, t, grown)]
    lane = max(clearance, object_clearance, 12) + radius
    xs = [(s[0] + t[0]) / 2, min([s[0], t[0]] + [r[0] for r in grown]) - lane, max([s[0], t[0]] + [r[0] + r[2] for r in grown]) + lane]
    ys = [(s[1] + t[1]) / 2, min([s[1], t[1]] + [r[1] for r in grown]) - lane, max([s[1], t[1]] + [r[1] + r[3] for r in grown]) + lane]
    if parallel:
        xs = [(s[0] + t[0]) / 2 + 48 * parallel, (s[0] + t[0]) / 2 - 48 * parallel] + xs
        ys = [(s[1] + t[1]) / 2 + 48 * parallel, (s[1] + t[1]) / 2 - 48 * parallel] + ys
    middle += [[s, (x, s[1]), (x, t[1]), t] for x in xs]
    middle += [[s, (s[0], y), (t[0], y), t] for y in ys]

    def hits(points: Sequence[Point], boxes: Sequence[Box]) -> int:
        return sum(1 for r in boxes if route_intersects(points, (r[0] + 0.001, r[1] + 0.001, max(0.0, r[2] - 0.002), max(0.0, r[3] - 0.002))))

    scored = []
    for index, points in enumerate(middle):
        path = clean([a] + list(points) + [b])
        length = sum(math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]) for i in range(1, len(path)))
        inner = clean(points)
        first = inner[1] if len(inner) > 1 else t
        last = inner[-2] if len(inner) > 1 else s
        backwards = int((first[0] - s[0]) * source[0] + (first[1] - s[1]) * source[1] < -0.001) + int((last[0] - t[0]) * target[0] + (last[1] - t[1]) * target[1] < -0.001)
        shared = 0.0
        if parallel:
            for i in range(1, len(inner)):
                for old in prior:
                    for j in range(1, len(old)):
                        p, q, u, v = inner[i - 1], inner[i], old[j - 1], old[j]
                        if abs(p[1] - q[1]) < 0.001 and abs(u[1] - v[1]) < 0.001 and abs(p[1] - u[1]) < 0.001:
                            shared += max(0.0, min(max(p[0], q[0]), max(u[0], v[0])) - max(min(p[0], q[0]), min(u[0], v[0])))
                        if abs(p[0] - q[0]) < 0.001 and abs(u[0] - v[0]) < 0.001 and abs(p[0] - u[0]) < 0.001:
                            shared += max(0.0, min(max(p[1], q[1]), max(u[1], v[1])) - max(min(p[1], q[1]), min(u[1], v[1])))
        scored.append((hits(points, bodies), backwards, hits(points, grown), shared, length, index, path))
    scored.sort(key=lambda r: r[:6])
    return scored[0][6]
