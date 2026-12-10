##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The view-wide connector planner (DDN rendering part 6b-3, ``rendering-planner.md``): the router of section 3 and the nudging and side ordering of section 4.

``route_connectors(boxes, connectors)`` is pure geometry. The router grows each box by a margin, builds a grid from the obstacle edges, the gap middles and the stub
lines, finds every connector by a cheapest-path search over (grid point, heading), routes shortest first and then once more with the others in place, then spreads
lines that share a corridor and places free ends among the fixed ones. The cost constants and tie rules are the specification's, so the lines equal the reference's.
"""

from __future__ import annotations

import heapq
import itertools
import math
from dataclasses import dataclass
from typing import Optional, Sequence

Point = tuple[float, float]
Box = tuple[float, float, float, float]
NORMAL = {'north': (0, -1), 'south': (0, 1), 'east': (1, 0), 'west': (-1, 0)}
STEP = ((1, 0), (0, 1), (-1, 0), (0, -1))                    # headings: 0 east, 1 south, 2 west, 3 north
DIRECTION = {'east': 0, 'south': 1, 'west': 2, 'north': 3}
TOLERANCE = 0.01


@dataclass
class End:
    box: int
    point: Optional[Point] = None            # a fixed end has a point (and a side); a free end has only its box
    side: Optional[str] = None


@dataclass
class Connector:
    source: End
    target: End


@dataclass
class Routed:
    routed: bool
    points: list[Point]
    source_side: str
    target_side: str


def _centre(b: Box) -> Point:
    return b[0] + b[2] / 2, b[1] + b[3] / 2


def facing_side(a: Box, b: Box) -> str:
    ca, cb = _centre(a), _centre(b)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    if abs(dx) / max(1, a[2]) >= abs(dy) / max(1, a[3]):
        return 'east' if dx >= 0 else 'west'
    return 'south' if dy >= 0 else 'north'


def side_mid(b: Box, side: str) -> Point:
    return {'north': (b[0] + b[2] / 2, b[1]), 'south': (b[0] + b[2] / 2, b[1] + b[3]), 'east': (b[0] + b[2], b[1] + b[3] / 2), 'west': (b[0], b[1] + b[3] / 2)}[side]


def side_of_point(b: Box, p: Point) -> str:
    distance = [('north', abs(p[1] - b[1])), ('south', abs(p[1] - b[1] - b[3])), ('west', abs(p[0] - b[0])), ('east', abs(p[0] - b[0] - b[2]))]
    return sorted(distance, key=lambda d: d[1])[0][0]             # a stable sort: a tie keeps this order


def simplify(points: Sequence[Point]) -> list[Point]:
    """Merge collinear runs and drop repeated points."""
    out: list[Point] = []
    for p in points:
        if out and abs(out[-1][0] - p[0]) < TOLERANCE and abs(out[-1][1] - p[1]) < TOLERANCE:
            continue
        if len(out) >= 2:
            a, b = out[-2], out[-1]
            if (abs(a[0] - b[0]) < TOLERANCE and abs(b[0] - p[0]) < TOLERANCE) or (abs(a[1] - b[1]) < TOLERANCE and abs(b[1] - p[1]) < TOLERANCE):
                out.pop()
        out.append(p)
    return out


def _rounded(v: float) -> float:
    return round(v * 100) / 100


def route_connectors(boxes: Sequence[Box], connectors: Sequence[Connector], *, margin: float = 16.0, spacing: float = 16.0, bend_cost: float = 30.0,
                     crossing_cost: float = 400.0, max_grid: int = 40000) -> Optional[list[Routed]]:
    """Route all connectors together; ``None`` when the grid is over the budget (no plan)."""
    def contains(o: Box, i: Box) -> bool:
        return o is not i and i[0] >= o[0] - 0.5 and i[1] >= o[1] - 0.5 and i[0] + i[2] <= o[0] + o[2] + 0.5 and i[1] + i[3] <= o[1] + o[3] + 0.5

    container = [any(contains(o, i) for i in boxes) for o in boxes]
    grown_all = [(b[0] - margin, b[1] - margin, b[2] + 2 * margin, b[3] + 2 * margin) for b in boxes]
    grown = [g for g, c in zip(grown_all, container) if not c]
    ends: list[list[dict]] = []
    for c in connectors:
        pair = []
        for k, end in enumerate((c.source, c.target)):
            other_end = c.target if k == 0 else c.source
            box, other = boxes[end.box], boxes[other_end.box]
            same = end.box == other_end.box
            other_side = other_end.side or (side_of_point(box, other_end.point) if other_end.point else None)
            side = end.side or (side_of_point(box, end.point) if end.point else other_side if same and other_side else facing_side(box, other))
            at = end.point if end.point else side_mid(box, side)
            n = NORMAL[side]
            g = grown_all[end.box]
            reach = {'north': at[1] - g[1], 'south': g[1] + g[3] - at[1], 'east': g[0] + g[2] - at[0], 'west': at[0] - g[0]}[side]
            far = max(reach, margin / 2)
            pair.append({'at': at, 'side': side, 'stub': (at[0] + n[0] * far, at[1] + n[1] * far), 'fixed': end.point is not None})
        ends.append(pair)

    xs: set[float] = set()
    ys: set[float] = set()
    for g in grown:
        xs.update((g[0], g[0] + g[2]))
        ys.update((g[1], g[1] + g[3]))

    def gaps(lo, hi, into: set[float]) -> None:
        spans = sorted(((lo(g), hi(g)) for g in grown), key=lambda s: s[0])
        for i in range(len(spans)):
            for j in range(len(spans)):
                gap = spans[j][0] - spans[i][1]
                if gap > 0 and not any(s[0] < spans[j][0] and s[1] > spans[i][1] for s in spans):
                    into.add((spans[i][1] + spans[j][0]) / 2)

    gaps(lambda g: g[0], lambda g: g[0] + g[2], xs)
    gaps(lambda g: g[1], lambda g: g[1] + g[3], ys)
    for pair in ends:
        for e in pair:
            xs.add(e['stub'][0])
            ys.add(e['stub'][1])
    if grown:
        x0, y0 = min(g[0] for g in grown), min(g[1] for g in grown)
        x1, y1 = max(g[0] + g[2] for g in grown), max(g[1] + g[3] for g in grown)
        xs.update((x0 - spacing, x1 + spacing))
        ys.update((y0 - spacing, y1 + spacing))

    def lattice(values: set[float]) -> list[float]:
        out: list[float] = []
        for v in sorted(_rounded(v) for v in values):
            if not out or v - out[-1] > TOLERANCE:
                out.append(v)
        return out

    X, Y = lattice(xs), lattice(ys)
    if len(X) * len(Y) > max_grid:
        return None
    W = len(X)

    def inside(x: float, y: float) -> bool:
        return any(g[0] + TOLERANCE < x < g[0] + g[2] - TOLERANCE and g[1] + TOLERANCE < y < g[1] + g[3] - TOLERANCE for g in grown)

    def open_segment(x0: float, y0: float, x1: float, y1: float) -> bool:
        lx, hx, ly, hy = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return not any(lx < g[0] + g[2] - TOLERANCE and hx > g[0] + TOLERANCE and ly < g[1] + g[3] - TOLERANCE and hy > g[1] + TOLERANCE for g in grown)

    free = [[not inside(X[i], Y[j]) for i in range(W)] for j in range(len(Y))]
    link: dict[tuple[int, int, int], bool] = {}

    def can_move(i: int, j: int, d: int) -> bool:
        ni, nj = i + STEP[d][0], j + STEP[d][1]
        if ni < 0 or nj < 0 or ni >= W or nj >= len(Y) or not free[nj][ni]:
            return False
        key = (i, j, d)
        if key not in link:
            link[key] = open_segment(X[i], Y[j], X[ni], Y[nj])
        return link[key]

    def index(v: float, values: list[float]) -> int:
        for n, x in enumerate(values):
            if abs(x - v) < 0.02:
                return n
        return -1

    placed: list[tuple[Point, Point, int]] = []

    def seg_cross(a: Point, b: Point, s: tuple[Point, Point, int]) -> bool:
        step_h = abs(a[1] - b[1]) < TOLERANCE
        seg_h = abs(s[0][1] - s[1][1]) < TOLERANCE
        if step_h == seg_h:
            return False
        if step_h:
            along, fixed_step, lo, hi, at = s[0][0], a[1], min(s[0][1], s[1][1]), max(s[0][1], s[1][1]), (a[0], b[0])
        else:
            along, fixed_step, lo, hi, at = s[0][1], a[0], min(s[0][0], s[1][0]), max(s[0][0], s[1][0]), (a[1], b[1])
        if not (lo + TOLERANCE < fixed_step < hi - TOLERANCE):
            return False
        start, end = at
        return start + TOLERANCE < along <= end + TOLERANCE if end > start else start - TOLERANCE > along >= end - TOLERANCE

    def shares(a: Point, b: Point, s: tuple[Point, Point, int]) -> float:
        if abs(a[1] - b[1]) < TOLERANCE and abs(s[0][1] - s[1][1]) < TOLERANCE and abs(a[1] - s[0][1]) < TOLERANCE:
            return max(0.0, min(max(a[0], b[0]), max(s[0][0], s[1][0])) - max(min(a[0], b[0]), min(s[0][0], s[1][0])))
        if abs(a[0] - b[0]) < TOLERANCE and abs(s[0][0] - s[1][0]) < TOLERANCE and abs(a[0] - s[0][0]) < TOLERANCE:
            return max(0.0, min(max(a[1], b[1]), max(s[0][1], s[1][1])) - max(min(a[1], b[1]), min(s[0][1], s[1][1])))
        return 0.0

    def hugs(a: Point, b: Point) -> bool:
        for g in grown:
            if abs(a[1] - b[1]) < TOLERANCE:
                if (abs(a[1] - g[1]) < TOLERANCE or abs(a[1] - g[1] - g[3]) < TOLERANCE) and max(a[0], b[0]) > g[0] + TOLERANCE and min(a[0], b[0]) < g[0] + g[2] - TOLERANCE:
                    return True
            elif (abs(a[0] - g[0]) < TOLERANCE or abs(a[0] - g[0] - g[2]) < TOLERANCE) and max(a[1], b[1]) > g[1] + TOLERANCE and min(a[1], b[1]) < g[1] + g[3] - TOLERANCE:
                return True
        return False

    def touches(p: Point, o: tuple[Point, Point, int]) -> bool:
        lx, hx = min(o[0][0], o[1][0]) - TOLERANCE, max(o[0][0], o[1][0]) + TOLERANCE
        ly, hy = min(o[0][1], o[1][1]) - TOLERANCE, max(o[0][1], o[1][1]) + TOLERANCE
        return lx <= p[0] <= hx and ly <= p[1] <= hy

    def search(k: int) -> Optional[list[Point]]:
        s, t = ends[k]
        si, sj, ti, tj = index(s['stub'][0], X), index(s['stub'][1], Y), index(t['stub'][0], X), index(t['stub'][1], Y)
        if min(si, sj, ti, tj) < 0:
            return None
        start_dir, end_dir = DIRECTION[s['side']], (DIRECTION[t['side']] + 2) % 4
        others = [p for p in placed if p[2] != k]
        best: dict[int, float] = {}
        origin: dict[int, int] = {}
        start = (sj * W + si) * 4 + start_dir
        best[start] = 0.0
        heap = [(0.0, start)]
        goal = -1
        while heap:
            cost, st = heapq.heappop(heap)
            if cost > best.get(st, math.inf):
                continue
            node, direction = st >> 2, st & 3
            i, j = node % W, node // W
            if i == ti and j == tj and direction == end_dir:
                goal = st
                break
            for d in range(4):
                if d == (direction + 2) % 4 or not can_move(i, j, d):
                    continue
                ni, nj = i + STEP[d][0], j + STEP[d][1]
                a, b = (X[i], Y[j]), (X[ni], Y[nj])
                length = abs(b[0] - a[0]) + abs(b[1] - a[1])
                c = cost + length + (0 if d == direction else bend_cost)
                if hugs(a, b):
                    c += length * 0.5
                for o in others:
                    if seg_cross(a, b, o):
                        c += crossing_cost
                    elif shares(a, b, o) > 0:
                        c += shares(a, b, o) * 0.5
                    elif touches(b, o):
                        c += crossing_cost / 2
                nst = (nj * W + ni) * 4 + d
                if c < best.get(nst, math.inf):
                    best[nst] = c
                    origin[nst] = st
                    heapq.heappush(heap, (c, nst))
            if i == ti and j == tj and direction != end_dir:
                nst = node * 4 + end_dir
                c = cost + bend_cost
                if c < best.get(nst, math.inf):
                    best[nst] = c
                    origin[nst] = st
                    heapq.heappush(heap, (c, nst))
        if goal < 0:
            return None
        path: list[Point] = []
        st = goal
        while st in origin or st == start:
            node = st >> 2
            p = (X[node % W], Y[node // W])
            if not path or path[0] != p:
                path.insert(0, p)
            if st == start:
                break
            st = origin[st]
        return path

    def stub_length(k: int) -> float:
        return abs(ends[k][0]['stub'][0] - ends[k][1]['stub'][0]) + abs(ends[k][0]['stub'][1] - ends[k][1]['stub'][1])

    order = sorted(range(len(connectors)), key=lambda k: (stub_length(k), k))
    routes: list[Optional[list[Point]]] = [None] * len(connectors)

    def record(k: int) -> None:
        nonlocal placed
        placed = [p for p in placed if p[2] != k]
        if routes[k] is None:
            return
        r = simplify([ends[k][0]['at'], *routes[k], ends[k][1]['at']])
        placed.extend((r[i - 1], r[i], k) for i in range(1, len(r)))

    for k in order:
        routes[k] = search(k)
        record(k)
    for k in order:
        again = search(k)
        if again:
            routes[k] = again
            record(k)

    lines: list[list[Point]] = []
    for k, r in enumerate(routes):
        s, t = ends[k]
        raw = [s['at'], *r, t['at']] if r else [s['at'], s['stub'], t['stub'], t['at']]
        line = simplify(raw)
        if s['fixed'] and len(line) >= 2 and math.hypot(line[1][0] - s['at'][0], line[1][1] - s['at'][1]) > math.hypot(s['stub'][0] - s['at'][0], s['stub'][1] - s['at'][1]) + 0.5:
            line[1:1] = [s['stub'], s['stub']]
        if t['fixed'] and len(line) >= 2 and math.hypot(line[-2][0] - t['at'][0], line[-2][1] - t['at'][1]) > math.hypot(t['stub'][0] - t['at'][0], t['stub'][1] - t['at'][1]) + 0.5:
            line[len(line) - 1:len(line) - 1] = [t['stub'], t['stub']]
        lines.append(line)

    _nudge(lines, [(pair[0]['fixed'], pair[1]['fixed']) for pair in ends], grown, spacing)
    _order_sides(lines, [[{'box': connectors[k].source.box, 'side': ends[k][0]['side'], 'fixed': ends[k][0]['fixed']},
                          {'box': connectors[k].target.box, 'side': ends[k][1]['side'], 'fixed': ends[k][1]['fixed']}] for k in range(len(connectors))], boxes, spacing)
    return [Routed(routes[k] is not None, lines[k], ends[k][0]['side'], ends[k][1]['side']) for k in range(len(connectors))]


def _crossing_count(lines: Sequence[Sequence[Point]]) -> int:
    def t(p: Point, q: Point, r: Point) -> int:
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)

    count = 0
    for a in range(len(lines)):
        for b in range(a + 1, len(lines)):
            for i in range(1, len(lines[a])):
                for k in range(1, len(lines[b])):
                    p, q, r, u = lines[a][i - 1], lines[a][i], lines[b][k - 1], lines[b][k]
                    if t(p, q, r) * t(p, q, u) < 0 and t(r, u, p) * t(r, u, q) < 0:
                        count += 1
    return count


def _nudge(lines: list[list[Point]], fixed: Sequence[tuple[bool, bool]], grown: Sequence[Box], spacing: float) -> None:
    """Section 4: spread segments of different connectors that lie on one line and overlap."""
    for axis in (0, 1):
        refs = []
        for line, pts in enumerate(lines):
            for k in range(len(pts) - 1):
                a, b = pts[k], pts[k + 1]
                same = (abs(a[0] - b[0]) < TOLERANCE and abs(a[1] - b[1]) > TOLERANCE) if axis == 0 else (abs(a[1] - b[1]) < TOLERANCE and abs(a[0] - b[0]) > TOLERANCE)
                if not same:
                    continue
                first, last = k == 0, k == len(pts) - 2
                pinned = (first and fixed[line][0]) or (last and fixed[line][1])
                o = 1 - axis
                refs.append({'line': line, 'i': k, 'lo': min(a[o], b[o]), 'hi': max(a[o], b[o]), 'key': a[axis], 'pinned': pinned})
        groups: dict[float, list[dict]] = {}
        for r in refs:
            groups.setdefault(round(r['key'] * 100) / 100, []).append(r)
        for key, members_all in groups.items():
            members_all.sort(key=lambda r: (r['lo'], r['line']))
            clusters: list[list[dict]] = []
            for r in members_all:
                c = clusters[-1] if clusters else None
                if c is not None and any(x['hi'] > r['lo'] + 0.5 and x['line'] != r['line'] for x in c):
                    c.append(r)
                else:
                    clusters.append([r])
            for cluster in clusters:
                if len({r['line'] for r in cluster}) < 2:
                    continue

                def lean(r: dict) -> int:
                    pts = lines[r['line']]
                    before = pts[r['i'] - 1] if r['i'] - 1 >= 0 else None
                    after = pts[r['i'] + 2] if r['i'] + 2 < len(pts) else None
                    sign = lambda p: ((p[axis] - key > 0) - (p[axis] - key < 0)) if p is not None else 0
                    return sign(after) - sign(before)

                unique = list({r['line']: r for r in cluster}.values())
                pinned_here = any(r['pinned'] for r in unique)
                members = sorted((r for r in unique if not r['pinned']), key=lambda r: (lean(r), r['line']))
                if not members or (len(members) == 1 and not pinned_here):
                    continue
                lo, hi = min(r['lo'] for r in members), max(r['hi'] for r in members)
                room = (len(members) - 1) * spacing / 2 + spacing
                for g in grown:
                    near = (g[1] < hi and g[1] + g[3] > lo) if axis == 0 else (g[0] < hi and g[0] + g[2] > lo)
                    if not near:
                        continue
                    edge_lo = g[0] if axis == 0 else g[1]
                    edge_hi = edge_lo + (g[2] if axis == 0 else g[3])
                    if edge_hi <= key + 0.01:
                        room = min(room, key - edge_hi + spacing * 2)
                    if edge_lo >= key - 0.01:
                        room = min(room, edge_lo - key + spacing * 2)
                gap = max(4.0, min(spacing, room * 2 / max(1, len(members) - 1)))

                def slots(count: int, mirror: bool) -> list[float]:
                    if not pinned_here:
                        return [(n - (count - 1) / 2) * gap for n in range(count)]
                    out: list[float] = []
                    n = 1
                    while len(out) < count:
                        out.append((-1 if mirror else 1) * math.ceil(n / 2) * gap * (1 if n % 2 else -1))
                        n += 1
                    return sorted(out)

                slot_set = slots(len(members), False)

                def apply(order: list[dict], sign: int, offsets: list[float]) -> None:
                    for n, r in enumerate(order):
                        offset = sign * offsets[n]
                        pts = lines[r['line']]
                        for idx in (r['i'], r['i'] + 1):
                            p = pts[idx]
                            pts[idx] = (p[0] + offset, p[1]) if axis == 0 else (p[0], p[1] + offset)

                chosen, chosen_slots = members, slot_set
                if len(members) <= 5:
                    best = math.inf
                    for mirror in ((False, True) if pinned_here and len(members) % 2 else (False,)):
                        offsets = slots(len(members), mirror)
                        for candidate in itertools.permutations(members):
                            apply(list(candidate), 1, offsets)
                            count = _crossing_count(lines)
                            apply(list(candidate), -1, offsets)
                            if count < best:
                                best, chosen, chosen_slots = count, list(candidate), offsets
                apply(list(chosen), 1, chosen_slots)


def _order_sides(lines: list[list[Point]], info: Sequence[Sequence[dict]], boxes: Sequence[Box], spacing: float) -> None:
    """Section 4, side ordering: free ends of a box side are placed among its fixed ends in the order that gives the fewest crossings (at most four free ends)."""
    groups: dict[tuple[int, str], list[tuple[int, int]]] = {}
    for line, pair in enumerate(info):
        for end, e in enumerate(pair):
            groups.setdefault((e['box'], e['side']), []).append((line, end))

    def end_point(pts: Sequence[Point], end: int) -> Point:
        return pts[0] if end == 0 else pts[-1]

    for (box_index, side), members in groups.items():
        box = boxes[box_index]
        along = 0 if side in ('north', 'south') else 1
        free = [m for m in members if not info[m[0]][m[1]]['fixed']]
        fixed_at = [end_point(lines[m[0]], m[1])[along] for m in members if info[m[0]][m[1]]['fixed']]
        if not free or len(members) < 2 or len(free) > 4 or (not fixed_at and len(free) < 2):
            continue
        lo = (box[1] if along else box[0]) + spacing / 2
        hi = (box[1] + box[3] if along else box[0] + box[2]) - spacing / 2
        slots: list[float] = []
        v = lo
        while v <= hi + 0.01:
            if all(abs(f - v) >= spacing for f in fixed_at):
                slots.append(v)
            v += spacing
        if len(slots) > 12:
            slots = [slots[round(n * (len(slots) - 1) / 11)] for n in range(12)]
        if len(slots) < len(free):
            continue

        def move(m: tuple[int, int], to: float) -> float:
            pts = lines[m[0]]
            i = 0 if m[1] == 0 else len(pts) - 1
            j = 1 if m[1] == 0 else len(pts) - 2
            origin = pts[i][along]
            for idx in (i, j):
                p = pts[idx]
                pts[idx] = (p[0], p[1] - origin + to) if along else (p[0] - origin + to, p[1])
            return origin

        original = [end_point(lines[m[0]], m[1])[along] for m in free]
        best, chosen = _crossing_count(lines), None
        for pick in itertools.combinations(slots, len(free)):
            for order in itertools.permutations(pick):
                for n, m in enumerate(free):
                    move(m, order[n])
                count = _crossing_count(lines)
                if count < best:
                    best, chosen = count, order
                for n, m in enumerate(free):
                    move(m, original[n])
        if chosen:
            for n, m in enumerate(free):
                move(m, chosen[n])
