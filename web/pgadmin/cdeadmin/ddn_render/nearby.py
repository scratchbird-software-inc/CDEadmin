##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What lies near a place: boxes and routes kept by the squares of a coarse grid, so a large diagram is not compared item by item with all of itself.

A search returns every item that can matter and sometimes a few that do not, in the order the items were added. The caller applies its own exact test, so a drawing
is the same with and without the index. ``Boxes`` and ``Lines`` are lists and can be given wherever a plain list is taken."""

from __future__ import annotations

import heapq
import math
from typing import Any, Iterable, Iterator, Optional, Sequence

Point = tuple[float, float]
Box = tuple[float, float, float, float]
CELL = 256.0
FEW = 12                                     # with so few items the index costs more than it saves
WIDE = 400                                   # an item or a search over more squares than this is not kept or looked up by square


class _Squares:
    def __init__(self) -> None:
        self.cells: dict[tuple[int, int], list[int]] = {}
        self.wide: list[int] = []
        self.bounds: list[tuple[float, float, float, float]] = []
        self.count = 0

    @staticmethod
    def _span(x0: float, y0: float, x1: float, y1: float) -> Optional[tuple[int, int, int, int]]:
        if not (math.isfinite(x0) and math.isfinite(y0) and math.isfinite(x1) and math.isfinite(y1)):
            return None
        i0, j0, i1, j1 = math.floor(x0 / CELL), math.floor(y0 / CELL), math.floor(x1 / CELL), math.floor(y1 / CELL)
        return None if (i1 - i0 + 1) * (j1 - j0 + 1) > WIDE else (i0, j0, i1, j1)

    def add(self, x0: float, y0: float, x1: float, y1: float) -> int:
        number = self.count
        self.count += 1
        self.bounds.append((x0, y0, x1, y1))
        span = self._span(x0, y0, x1, y1)
        if span is None:
            self.wide.append(number)
        else:
            for i in range(span[0], span[2] + 1):
                for j in range(span[1], span[3] + 1):
                    self.cells.setdefault((i, j), []).append(number)
        return number

    def near(self, x0: float, y0: float, x1: float, y1: float) -> Iterable[int]:
        if self.count <= FEW:
            return range(self.count)
        span = self._span(x0, y0, x1, y1)
        if span is None:
            return range(self.count)
        cells, bounds = self.cells, self.bounds
        seen = set(self.wide)
        for i in range(span[0], span[2] + 1):
            for j in range(span[1], span[3] + 1):
                seen.update(cells.get((i, j), ()))
        return sorted([n for n in seen if not (bounds[n][0] > x1 or bounds[n][2] < x0 or bounds[n][1] > y1 or bounds[n][3] < y0)])


class Boxes(list):
    """A list of boxes (x, y, width, height), each with an optional owner."""

    def __init__(self, boxes: Iterable[Box] = (), owners: Optional[Iterable[Any]] = None) -> None:
        super().__init__()
        self.squares = _Squares()
        self.owners: list[Any] = []
        self._grown: dict[float, tuple[list[Box], tuple[list[int], ...]]] = {}
        for box, owner in zip(boxes, owners) if owners is not None else ((b, None) for b in boxes):
            self.append(box, owner)

    def append(self, box: Box, owner: Any = None) -> None:
        super().append(box)
        self.owners.append(owner)
        self.squares.add(box[0], box[1], box[0] + box[2], box[1] + box[3])
        self._grown.clear()

    def near(self, x0: float, y0: float, x1: float, y1: float) -> list[Box]:
        return [self[n] for n in self.squares.near(x0, y0, x1, y1)]

    def without(self, *owners: Any) -> 'Around':
        return Around(self, owners)

    def grown(self, margin: float) -> tuple[list[Box], tuple[list[int], ...]]:
        """All boxes grown by ``margin``, and those that reach furthest to each side: three are enough, since a search leaves out two at most."""
        if margin not in self._grown:
            boxes = [(b[0] - margin, b[1] - margin, b[2] + 2 * margin, b[3] + 2 * margin) for b in self] if margin else list(self)
            whole = range(len(boxes))
            self._grown[margin] = boxes, (heapq.nsmallest(3, whole, key=lambda n: boxes[n][0]), heapq.nsmallest(3, whole, key=lambda n: boxes[n][1]),
                                          heapq.nlargest(3, whole, key=lambda n: boxes[n][0] + boxes[n][2]), heapq.nlargest(3, whole, key=lambda n: boxes[n][1] + boxes[n][3]))
        return self._grown[margin]


class Around:
    """Some boxes of an index: without those of one or two owners, with a few more after them, each grown by a margin."""

    def __init__(self, index: Boxes, skip: Sequence[Any] = (), more: Sequence[Box] = (), margin: float = 0.0) -> None:
        self.index, self.skip, self.margin = index, tuple(skip), margin
        self.more = [(b[0] - margin, b[1] - margin, b[2] + 2 * margin, b[3] + 2 * margin) for b in more] if margin else list(more)
        self.boxes = index.grown(margin)[0] if margin else index

    def _kept(self, numbers: Iterable[int]) -> list[Box]:
        owners, skip, boxes = self.index.owners, self.skip, self.boxes
        return [boxes[n] for n in numbers if owners[n] not in skip] if skip else [boxes[n] for n in numbers]

    def __iter__(self) -> Iterator[Box]:
        return iter(self._kept(range(len(self.index))) + self.more)

    def near(self, x0: float, y0: float, x1: float, y1: float) -> list[Box]:
        m = self.margin
        return self._kept(self.index.squares.near(x0 - m, y0 - m, x1 + m, y1 + m)) + self.more

    def along(self, points: Sequence[Point]) -> list[Box]:
        """The boxes near any segment of a route."""
        if self.index.squares.count <= FEW or len(points) < 2:
            return list(self)
        m, found = self.margin + 4, set()                         # a line is blocked up to 3 from a box (routing.BLOCK_MARGIN)
        for p, q in zip(points, points[1:]):
            found.update(self.index.squares.near(min(p[0], q[0]) - m, min(p[1], q[1]) - m, max(p[0], q[0]) + m, max(p[1], q[1]) + m))
        return self._kept(sorted(found)) + self.more

    def extent(self) -> Optional[tuple[float, float, float, float]]:
        """The left, top, right and bottom of them all, or None when there are none."""
        sides = self.index.grown(self.margin)[1]
        reach = [(self._kept(side) if len(self.skip) < 3 else self._kept(range(len(self.index)))) + self.more for side in sides]
        if not reach[0]:
            return None
        return min(b[0] for b in reach[0]), min(b[1] for b in reach[1]), max(b[0] + b[2] for b in reach[2]), max(b[1] + b[3] for b in reach[3])


class Together:
    """Several sets of boxes searched as one, in their order."""

    def __init__(self, *parts: Any) -> None:
        self.parts = parts

    def __iter__(self) -> Iterator[Box]:
        return (box for part in self.parts for box in part)

    def __bool__(self) -> bool:
        return True

    def first(self) -> Optional[Box]:
        return next(iter(self), None)

    def near(self, x0: float, y0: float, x1: float, y1: float) -> list[Box]:
        return [box for part in self.parts for box in part.near(x0, y0, x1, y1)]


class Lines(list):
    """A list of routes; its segments are found by place and its routes by where they end."""

    def __init__(self, routes: Iterable[Sequence[Point]] = ()) -> None:
        super().__init__()
        self.squares = _Squares()
        self.segments: list[tuple[int, Point, Point]] = []
        self.starts = _Squares()
        for route in routes:
            self.append(route)

    def append(self, route: Sequence[Point]) -> None:
        number = len(self)
        super().append(route)
        first = route[0] if route else (math.nan, math.nan)
        self.starts.add(first[0], first[1], first[0], first[1])
        self._index(number, route)

    def _index(self, number: int, route: Sequence[Point]) -> None:
        for p, q in zip(route, route[1:]):
            self.squares.add(min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))
            self.segments.append((number, p, q))

    def near(self, x0: float, y0: float, x1: float, y1: float, skip: Any = None) -> list[tuple[Point, Point]]:
        """The segments near an area, without those of the route ``skip`` (the route itself, not its number)."""
        segments = self.segments
        return [(p, q) for number, p, q in (segments[n] for n in self.squares.near(x0, y0, x1, y1)) if skip is None or self[number] is not skip]

    def starting(self, *points: Point) -> list[Sequence[Point]]:
        """The routes that start within 1 of one of the points."""
        found: set[int] = set()
        for x, y in points:
            found.update(self.starts.near(x - 1, y - 1, x + 1, y + 1))
        return [self[n] for n in sorted(found)]


def boxes(given: Any, x0: float, y0: float, x1: float, y1: float) -> Iterable[Box]:
    """The boxes of ``given`` near an area; all of them when it is a plain list."""
    return given.near(x0, y0, x1, y1) if hasattr(given, 'near') else given


def segments(given: Any, x0: float, y0: float, x1: float, y1: float) -> Iterable[tuple[Point, Point]]:
    """The segments of the routes ``given`` near an area; all of them when it is a plain list."""
    return given.near(x0, y0, x1, y1) if hasattr(given, 'near') else ((p, q) for route in given for p, q in zip(route, route[1:]))


class Others:
    """The routes of an index without one of them."""

    def __init__(self, lines: Lines, skip: Any) -> None:
        self.lines, self.skip = lines, skip

    def near(self, x0: float, y0: float, x1: float, y1: float) -> list[tuple[Point, Point]]:
        return self.lines.near(x0, y0, x1, y1, self.skip)
