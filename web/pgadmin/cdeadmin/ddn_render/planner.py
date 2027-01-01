##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The view-wide connector planner (SBN rendering part 6b-3, ``rendering-planner.md``): the router of section 3 and the nudging and side ordering of section 4.

``route_connectors(boxes, connectors)`` is pure geometry. The router grows each box by a margin, builds a grid from the obstacle edges, the gap middles and the stub
lines, finds every connector by a cheapest-path search over (grid point, heading), routes shortest first and then once more with the others in place, then spreads
lines that share a corridor and places free ends among the fixed ones. The cost constants and tie rules are the specification's, so the lines equal the reference's.

Two things keep it fast without changing a result. The search looks only at the routed segments on the grid line of a step and keeps the cost of a step for the whole
search. A trial arrangement is judged by the crossings of the lines it moves, looked up from a table: every other crossing is the same in each trial.
The search itself also exists as native code (``kernel.py``), used when it has been built; the Python search here gives the same routes.
"""

from __future__ import annotations

import bisect
import heapq
import itertools
import math
from dataclasses import dataclass
from typing import Optional, Sequence

from . import kernel, nearby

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
        # past the end of a span, the gap reaches to the lowest start among the spans that end later; any of them starting sooner would cover it
        nearest, ends_later = math.inf, math.inf
        for end, group in itertools.groupby(sorted(((hi(g), lo(g)) for g in grown), reverse=True), key=lambda s: s[0]):
            if ends_later > end and ends_later != math.inf:
                into.add((end + ends_later) / 2)
            nearest = min(nearest, min(start for _, start in group))
            ends_later = nearest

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

    def open_segment(x0: float, y0: float, x1: float, y1: float) -> bool:
        lx, hx, ly, hy = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return not any(lx < g[0] + g[2] - TOLERANCE and hx > g[0] + TOLERANCE and ly < g[1] + g[3] - TOLERANCE and hy > g[1] + TOLERANCE for g in grown)

    free = [[True] * W for _ in Y]
    for g in grown:
        first, last = bisect.bisect_right(X, g[0] + TOLERANCE), bisect.bisect_left(X, g[0] + g[2] - TOLERANCE)
        for j in range(bisect.bisect_right(Y, g[1] + TOLERANCE), bisect.bisect_left(Y, g[1] + g[3] - TOLERANCE)):
            if last > first:
                free[j][first:last] = [False] * (last - first)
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
        n = bisect.bisect_right(values, v - 0.02)
        while n < len(values) and values[n] < v + 0.02:
            if abs(values[n] - v) < 0.02:
                return n
            n += 1
        return -1

    placed: list[tuple[Point, Point, int]] = []

    def hugs(a: Point, b: Point) -> bool:
        for g in grown:
            if abs(a[1] - b[1]) < TOLERANCE:
                if (abs(a[1] - g[1]) < TOLERANCE or abs(a[1] - g[1] - g[3]) < TOLERANCE) and max(a[0], b[0]) > g[0] + TOLERANCE and min(a[0], b[0]) < g[0] + g[2] - TOLERANCE:
                    return True
            elif (abs(a[0] - g[0]) < TOLERANCE or abs(a[0] - g[0] - g[2]) < TOLERANCE) and max(a[1], b[1]) > g[1] + TOLERANCE and min(a[1], b[1]) < g[1] + g[3] - TOLERANCE:
                return True
        return False

    hugged: dict[tuple[int, int, int], bool] = {}

    def by_line(others: Sequence[tuple[Point, Point, int]], axis: int, values: list[float]) -> list[list[tuple]]:
        """For each grid line across ``axis``, the segments that reach it, in routing order, as (what a step there can meet, place or start, end).

        A step along the line crosses a segment that runs across it (``CROSS``), shares a stretch with one that runs along it (``SHARE``), or only touches it
        at its far point; a crossing segment that the step does not cross can still be touched."""
        found: list[list[tuple]] = [[] for _ in values]
        other = 1 - axis
        for p, q, _ in others:
            lo, hi = (p[axis], q[axis]) if p[axis] <= q[axis] else (q[axis], p[axis])
            start, end = (p[other], q[other]) if p[other] <= q[other] else (q[other], p[other])
            runs_along = abs(p[axis] - q[axis]) < TOLERANCE
            for n in range(bisect.bisect_left(values, lo - 2 * TOLERANCE), bisect.bisect_right(values, hi + 2 * TOLERANCE)):
                v = values[n]
                crosses = not runs_along and lo + TOLERANCE < v < hi - TOLERANCE
                shares = runs_along and abs(p[other] - q[other]) >= TOLERANCE and abs(v - p[axis]) < TOLERANCE
                touches = lo - TOLERANCE <= v <= hi + TOLERANCE
                if crosses or shares or touches:
                    found[n].append((crosses, shares, touches, p[other], start, end))
        return found

    def search(k: int) -> Optional[list[Point]]:
        s, t = ends[k]
        si, sj, ti, tj = index(s['stub'][0], X), index(s['stub'][1], Y), index(t['stub'][0], X), index(t['stub'][1], Y)
        if min(si, sj, ti, tj) < 0:
            return None
        start_dir, end_dir = DIRECTION[s['side']], (DIRECTION[t['side']] + 2) % 4
        others = [p for p in placed if p[2] != k]
        rows, columns = by_line(others, 1, Y), by_line(others, 0, X)
        steps: dict[int, tuple[float, tuple[float, ...]]] = {}

        def step_cost(i: int, j: int, d: int, a: Point, b: Point) -> tuple[float, tuple[float, ...]]:
            """The length of a step and what it adds for margins and routed lines, each amount apart so that they are summed in the same order every time."""
            length = abs(b[0] - a[0]) + abs(b[1] - a[1])
            extra = []
            key = (i, j, d)
            if key not in hugged:
                hugged[key] = hugs(a, b)
            if hugged[key]:
                extra.append(length * 0.5)
            along = d & 1                                            # a step east or west runs along a row
            begin, far = a[along], b[along]
            lo, hi = (begin, far) if begin <= far else (far, begin)
            for crosses, shares, touches, place, start, end in (columns[i] if along else rows[j]):
                if crosses and (begin + TOLERANCE < place <= far + TOLERANCE if far > begin else begin - TOLERANCE > place >= far - TOLERANCE):
                    extra.append(crossing_cost)
                    continue
                if shares:
                    shared = (hi if hi < end else end) - (lo if lo > start else start)
                    if shared > 0:
                        extra.append(shared * 0.5)
                        continue
                if touches and start - TOLERANCE <= far <= end + TOLERANCE:
                    extra.append(crossing_cost / 2)
            return length, tuple(extra)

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
                at = node * 4 + d
                known = steps.get(at)
                if known is None:
                    known = steps[at] = step_cost(i, j, d, (X[i], Y[j]), (X[ni], Y[nj]))
                c = cost + known[0] + (0 if d == direction else bend_cost)
                for amount in known[1]:
                    c += amount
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

    found = kernel.route(X, Y, grown, [(index(s['stub'][0], X), index(s['stub'][1], Y), DIRECTION[s['side']], index(t['stub'][0], X), index(t['stub'][1], Y),
                                         (DIRECTION[t['side']] + 2) % 4) for s, t in ends], [(*s['at'], *t['at']) for s, t in ends], order, bend_cost, crossing_cost)
    if found is not None:
        routes = found
    else:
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

    drawn = _Drawn(lines)
    _nudge(lines, drawn, [(pair[0]['fixed'], pair[1]['fixed']) for pair in ends], grown, spacing)
    _order_sides(lines, drawn, [[{'box': connectors[k].source.box, 'side': ends[k][0]['side'], 'fixed': ends[k][0]['fixed']},
                          {'box': connectors[k].target.box, 'side': ends[k][1]['side'], 'fixed': ends[k][1]['fixed']}] for k in range(len(connectors))], boxes, spacing)
    return [Routed(routes[k] is not None, lines[k], ends[k][0]['side'], ends[k][1]['side']) for k in range(len(connectors))]


Segment = tuple[float, float, float, float, Point, Point]


def _segments(line: Sequence[Point]) -> list[Segment]:
    """The segments of a line with their bounds, a hair wider than they are."""
    return [(min(p[0], q[0]) - 1e-6, max(p[0], q[0]) + 1e-6, min(p[1], q[1]) - 1e-6, max(p[1], q[1]) + 1e-6, p, q) for p, q in zip(line, line[1:])]


def _crossings(one: Sequence[Segment], two: Sequence[Segment]) -> int:
    """How often the segments of one set properly cross those of the other."""
    count = 0
    for lx, hx, ly, hy, p, q in one:
        dx, dy = q[0] - p[0], q[1] - p[1]
        for ax, bx, ay, by, r, u in two:
            if ax > hx or bx < lx or ay > hy or by < ly:
                continue
            side_r = dx * (r[1] - p[1]) - dy * (r[0] - p[0])
            side_u = dx * (u[1] - p[1]) - dy * (u[0] - p[0])
            if not (side_r > 0 > side_u or side_r < 0 < side_u):
                continue
            ex, ey = u[0] - r[0], u[1] - r[1]
            side_p = ex * (p[1] - r[1]) - ey * (p[0] - r[0])
            side_q = ex * (q[1] - r[1]) - ey * (q[0] - r[0])
            if side_p > 0 > side_q or side_p < 0 < side_q:
                count += 1
    return count


def _crossing_count(lines: Sequence[Sequence[Point]]) -> int:
    """How often the lines of a set cross each other."""
    known = _Drawn(())
    count = 0
    for line in lines:
        count += known.crossings(_segments(line), ())
        known.add(line)
    return count


class _Drawn:
    """Lines by number, and the crossings of a few segments with them. A line that changes is added again; its old segments stay in the index and are passed over."""

    def __init__(self, lines: Sequence[Sequence[Point]]):
        native = kernel.library()
        self.native = kernel.Drawn(native) if native is not None else None
        self.squares = nearby._Squares()
        self.segments: list[tuple[int, int, Segment]] = []          # the line, which version of it, the segment
        self.version: list[int] = []
        for line in lines:
            self.add(line)

    def _index(self, number: int, line: Sequence[Point]) -> None:
        if self.native is not None:
            self.native.set(number, line)
            return
        for s in _segments(line):
            self.squares.add(s[0], s[2], s[1], s[3])
            self.segments.append((number, self.version[number], s))

    def add(self, line: Sequence[Point]) -> None:
        self.version.append(0)
        self._index(len(self.version) - 1, line)

    def change(self, number: int, line: Sequence[Point]) -> None:
        self.version[number] += 1
        self._index(number, line)

    def crossings(self, one: Sequence[Segment], without: Sequence[int]) -> int:
        if not one:
            return 0
        if self.native is not None:                                 # the segments of one line follow each other, so its points are enough
            return self.native.crossings([one[0][4], *(s[5] for s in one)], tuple(without))
        count = 0
        segments, version = self.segments, self.version
        for s in one:
            near = []
            for n in self.squares.near(s[0], s[2], s[1], s[3]):
                number, made, other = segments[n]
                if made == version[number] and number not in without:
                    near.append(other)
            count += _crossings((s,), near)
        return count


class _Trials:
    """The crossings of a few lines, each of which may take one of several shapes, among themselves and with all the lines that stay as they are."""

    def __init__(self, drawn: _Drawn, moved: Sequence[int]):
        self.drawn, self.moved = drawn, frozenset(moved)
        self.shapes: dict[tuple[int, object], list[Segment]] = {}
        self.alone: dict[tuple[int, object], int] = {}
        self.pairs: dict[tuple, int] = {}

    def add(self, member: int, place: object, line: Sequence[Point]) -> None:
        self.shapes[member, place] = _segments(line)

    def count(self, places: Sequence[object]) -> int:
        """The crossings when member ``n`` takes ``places[n]``."""
        keys = list(enumerate(places))
        total = 0
        for n, key in enumerate(keys):
            total += self._alone(key)
            for other in keys[:n]:
                total += self._between(other, key)
        return total

    def _alone(self, key: tuple[int, object]) -> int:
        if key not in self.alone:
            self.alone[key] = self.drawn.crossings(self.shapes[key], self.moved)
        return self.alone[key]

    def _between(self, one: tuple[int, object], two: tuple[int, object]) -> int:
        if (one, two) not in self.pairs:
            self.pairs[one, two] = _crossings(self.shapes[one], self.shapes[two])
        return self.pairs[one, two]


    def fewest(self, places: Sequence[Sequence[object]], best: int) -> Optional[tuple[int, ...]]:
        """The first choice of different places, one for each member, with fewer than ``best`` crossings and the fewest of all; None when there is none.
        ``places[n]`` holds the places member ``n`` may take. The choices are tried as combinations of place numbers and then the orders of each."""
        members = range(len(places))
        alone = [[self._alone((n, place)) for place in places[n]] for n in members]
        least = sum(min(row) for row in alone)
        between: dict[tuple[int, int, int, int], int] = {}
        chosen = None
        for pick in itertools.combinations(range(len(places[0])), len(places)):
            if best <= least:
                break
            for order in itertools.permutations(pick):
                count = 0
                for n in members:
                    count += alone[n][order[n]]
                if count >= best:
                    continue
                for n in members:
                    for m in range(n):
                        key = (m, order[m], n, order[n])
                        if key not in between:
                            between[key] = self._between((m, places[m][order[m]]), (n, places[n][order[n]]))
                        count += between[key]
                if count < best:
                    best, chosen = count, order
        return chosen


def _nudge(lines: list[list[Point]], drawn: _Drawn, fixed: Sequence[tuple[bool, bool]], grown: Sequence[Box], spacing: float) -> None:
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

                def shifted(r: dict, offset: float) -> list[Point]:
                    pts = list(lines[r['line']])
                    for idx in (r['i'], r['i'] + 1):
                        p = pts[idx]
                        pts[idx] = (p[0] + offset, p[1]) if axis == 0 else (p[0], p[1] + offset)
                    return pts

                chosen, chosen_slots = members, slot_set
                if len(members) <= 5:
                    best = math.inf
                    trials = _Trials(drawn, [r['line'] for r in members])
                    for mirror in ((False, True) if pinned_here and len(members) % 2 else (False,)):
                        offsets = slots(len(members), mirror)
                        for n, r in enumerate(members):
                            for offset in offsets:
                                trials.add(n, offset, shifted(r, offset))
                        for candidate in itertools.permutations(range(len(members))):
                            places = [0.0] * len(members)
                            for slot, n in enumerate(candidate):
                                places[n] = offsets[slot]
                            count = trials.count(places)
                            if count < best:
                                best, chosen, chosen_slots = count, [members[n] for n in candidate], offsets
                for r, offset in zip(chosen, chosen_slots):
                    lines[r['line']][:] = shifted(r, offset)
                    drawn.change(r['line'], lines[r['line']])


def _order_sides(lines: list[list[Point]], drawn: _Drawn, info: Sequence[Sequence[dict]], boxes: Sequence[Box], spacing: float) -> None:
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

        def moved(pts: Sequence[Point], end: int, to: float) -> list[Point]:
            out = list(pts)
            i, j = (0, 1) if end == 0 else (len(out) - 1, len(out) - 2)
            origin = out[i][along]
            for idx in (i, j):
                p = out[idx]
                out[idx] = (p[0], p[1] - origin + to) if along else (p[0] - origin + to, p[1])
            return out

        # the members of one trial: a line, with one free end here or both
        trial_lines = list(dict.fromkeys(m[0] for m in free))
        ends_of = [[n for n, m in enumerate(free) if m[0] == line] for line in trial_lines]
        trials = _Trials(drawn, trial_lines)
        for member, line in enumerate(trial_lines):
            trials.add(member, None, lines[line])

        def shape(member: int, order: Sequence[float] | dict[int, float]) -> tuple[float, ...]:
            place = tuple(order[n] for n in ends_of[member])
            if (member, place) not in trials.shapes:
                pts = lines[trial_lines[member]]
                for n, to in zip(ends_of[member], place):
                    pts = moved(pts, free[n][1], to)
                trials.add(member, place, pts)
            return place

        best, chosen = trials.count([None] * len(trial_lines)), None
        if best and len(trial_lines) == len(free):                    # every line has one end here: the order of its members is that of the free ends
            order = trials.fewest([[shape(n, {n: v}) for v in slots] for n in range(len(free))], best)
            best, chosen = 0, [slots[n] for n in order] if order else None
        for pick in itertools.combinations(slots, len(free)):
            if best == 0:
                break
            for order in itertools.permutations(pick):
                count = trials.count([shape(member, order) for member in range(len(trial_lines))])
                if count < best:
                    best, chosen = count, order
        if chosen:
            for n, m in enumerate(free):
                lines[m[0]][:] = moved(lines[m[0]], m[1], chosen[n])
                drawn.change(m[0], lines[m[0]])
