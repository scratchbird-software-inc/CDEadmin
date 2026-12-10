##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Where a connector meets an element (DDN rendering part 6b-2, ``rendering-attachment.md``): the side point and the automatic choice of side.

Not here yet: the terminals of standalone symbols, wireframe regions and the sides of members and ports (rules 1, 3 and 4 of the chapter's section 2).
"""

from __future__ import annotations

import math
from typing import Sequence

Point = tuple[float, float]
Box = tuple[float, float, float, float]
SIDES = ('north', 'south', 'west', 'east')


def clamp(value: float, low: float, high: float) -> float:
    return min(max(value, low), high)


def automatic_side(box: Box, other: Box) -> str:
    """Rule 5: the side facing the other element: east or west when the offset is wider than tall in box units, otherwise south or north."""
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    dx, dy = other[0] + other[2] / 2 - cx, other[1] + other[3] / 2 - cy
    if abs(dx) / box[2] >= abs(dy) / box[3]:
        return 'east' if dx >= 0 else 'west'
    return 'south' if dy >= 0 else 'north'


def automatic_fraction(box: Box, other: Box, side: str, shaped: bool) -> float:
    """Rule 5: 0.5 for an element that is not shaped; for a shaped one the transverse offset ``0.5 + d / (2 size)`` held to 0.25 to 0.75."""
    if not shaped:
        return 0.5
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    dx, dy = other[0] + other[2] / 2 - cx, other[1] + other[3] / 2 - cy
    if side in ('east', 'west'):
        return clamp(0.5 + dy / (2 * box[3]), 0.25, 0.75)
    return clamp(0.5 + dx / (2 * box[2]), 0.25, 0.75)


def _edges(outline: Sequence[Point]) -> list[tuple[Point, Point]]:
    return [(outline[i], outline[(i + 1) % len(outline)]) for i in range(len(outline))]


def side_point(box: Box, side: str, fraction: float, *, ellipse: bool = False, outlines: Sequence[Sequence[Point]] | None = None, automatic: bool = False) -> Point:
    """Section 3: the point on a side. An ellipse keeps the point on its curve; a shaped element with outlines follows the outermost cut of the line through the box at
    the fraction; an automatic point uses the middle of the side."""
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    f = clamp(0.5 if (automatic and outlines) else fraction, 0.0, 1.0)
    if outlines and not ellipse:
        cuts: list[float] = []
        horizontal = side in ('east', 'west')
        line = y + h * f if horizontal else x + w * f
        for outline in outlines:
            for p, q in _edges(outline):
                a, b = (p[1], q[1]) if horizontal else (p[0], q[0])
                if a == b or not (min(a, b) - 1e-9 <= line <= max(a, b) + 1e-9):
                    continue
                t = (line - a) / (b - a)
                cuts.append(p[0] + t * (q[0] - p[0]) if horizontal else p[1] + t * (q[1] - p[1]))
        if cuts:
            along = {'east': max, 'south': max, 'west': min, 'north': min}[side](cuts)
            return (along, line) if horizontal else (line, along)
    t = 2 * (f - 0.5)
    k = math.sqrt(max(0.0, 1 - t * t)) if ellipse else 1.0
    if side == 'east':
        return cx + w / 2 * k, y + h * f
    if side == 'west':
        return cx - w / 2 * k, y + h * f
    if side == 'south':
        return x + w * f, cy + h / 2 * k
    return x + w * f, cy - h / 2 * k


def end_point(box: Box, other: Box, *, side: str | None = None, fraction: float | None = None, ellipse: bool = False, shaped: bool = False,
              outlines: Sequence[Sequence[Point]] | None = None) -> tuple[Point, str]:
    """Rules 2 and 5: the end point and its side, from an authored side (and fraction, standard 0.5) or automatically."""
    if side in SIDES:
        return side_point(box, side, 0.5 if fraction is None else fraction, ellipse=ellipse, outlines=outlines if shaped else None), side
    chosen = automatic_side(box, other)
    f = automatic_fraction(box, other, chosen, shaped)
    return side_point(box, chosen, f, ellipse=ellipse, outlines=outlines if shaped else None, automatic=True), chosen
