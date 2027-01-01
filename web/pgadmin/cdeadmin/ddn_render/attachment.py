##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Where a connector meets an element (SBN rendering part 6b-2, ``rendering-attachment.md``): the side point and the automatic choice of side.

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
    f = clamp(0.5 if (automatic and not ellipse) else fraction, 0.0, 1.0)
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


def _path_outlines(d: str, tx: float, ty: float) -> list[list[Point]]:
    """The closed outlines of one filled path (absolute M L H V Q C Z only; each sub-path is its own outline; Q sampled at 8 points, C at 16). Another command gives none."""
    import re
    tokens = re.findall(r'[A-Za-z]|-?\d+\.?\d*(?:e[-+]?\d+)?', d)
    found: list[list[Point]] = []
    polygon: list[Point] = []
    i, command, x, y = 0, '', 0.0, 0.0

    def nxt() -> float:
        nonlocal i
        i += 1
        return float(tokens[i - 1])

    try:
        while i < len(tokens):
            if re.match(r'[A-Za-z]', tokens[i]):
                command = tokens[i]
                i += 1
            if command in ('M', 'L'):
                if command == 'M' and polygon:
                    found.append(polygon)
                    polygon = []
                x, y = nxt(), nxt()
                polygon.append((x + tx, y + ty))
                if command == 'M':
                    command = 'L'
            elif command == 'H':
                x = nxt()
                polygon.append((x + tx, y + ty))
            elif command == 'V':
                y = nxt()
                polygon.append((x + tx, y + ty))
            elif command == 'Q':
                c1, c2, e1, e2 = nxt(), nxt(), nxt(), nxt()
                for k in range(1, 9):
                    t = k / 8
                    u = 1 - t
                    polygon.append((u * u * x + 2 * u * t * c1 + t * t * e1 + tx, u * u * y + 2 * u * t * c2 + t * t * e2 + ty))
                x, y = e1, e2
            elif command == 'C':
                c1, c2, d1, d2, e1, e2 = nxt(), nxt(), nxt(), nxt(), nxt(), nxt()
                for k in range(1, 17):
                    t = k / 16
                    u = 1 - t
                    polygon.append((u ** 3 * x + 3 * u * u * t * c1 + 3 * u * t * t * d1 + t ** 3 * e1 + tx, u ** 3 * y + 3 * u * u * t * c2 + 3 * u * t * t * d2 + t ** 3 * e2 + ty))
                x, y = e1, e2
            elif command in ('Z', 'z'):
                command = ''
            else:
                return []
    except (ValueError, IndexError):
        return []
    if polygon:
        found.append(polygon)
    return [p for p in found if len(p) > 2]


def item_outlines(item: dict, box: Box) -> list[list[Point]]:
    """Section 3: the outlines an element draws: its filled paths, and rectangles at least half the box's width and height."""
    t = item.get('transform') or [1, 0, 0, 1, 0, 0]
    tx, ty = t[4], t[5]
    result: list[list[Point]] = []
    for p in item.get('primitives', ()):
        fill = (p.get('paint') or {}).get('fill')
        if p.get('kind') == 'rect' and p['bounds']['width'] >= box[2] / 2 - 0.01 and p['bounds']['height'] >= box[3] / 2 - 0.01 and fill != 'none':
            r = p['bounds']
            result.append([(r['x'] + tx, r['y'] + ty), (r['x'] + r['width'] + tx, r['y'] + ty), (r['x'] + r['width'] + tx, r['y'] + r['height'] + ty), (r['x'] + tx, r['y'] + r['height'] + ty)])
        elif p.get('kind') == 'path' and fill not in ('none', 'transparent'):
            result.extend(_path_outlines(p['d'], tx, ty))
    return result


def draws_ellipse(item: dict, box: Box) -> bool:
    """Section 3: an element is an ellipse when one of its primitives is an ellipse with exactly the box's position and size (an actor's head or a status dot is not)."""
    t = item.get('transform') or [1, 0, 0, 1, 0, 0]
    return any(p.get('kind') == 'ellipse' and abs(p['bounds']['x'] + t[4] - box[0]) <= 0.01 and abs(p['bounds']['y'] + t[5] - box[1]) <= 0.01
               and abs(p['bounds']['width'] - box[2]) <= 0.01 and abs(p['bounds']['height'] - box[3]) <= 0.01 for p in item.get('primitives', ()))


def is_plain_box(item: dict, box: Box) -> bool:
    """A plain box: a drawn rectangle covers the whole port box."""
    t = item.get('transform') or [1, 0, 0, 1, 0, 0]
    return any(p.get('kind') == 'rect' and abs(p['bounds']['width'] - box[2]) < 0.5 and abs(p['bounds']['height'] - box[3]) < 0.5
               and abs(p['bounds']['x'] + t[4] - box[0]) < 0.5 and abs(p['bounds']['y'] + t[5] - box[1]) < 0.5 for p in item.get('primitives', ()))


def straight_side(item: dict, box: Box, side: str) -> bool:
    """rendering-planner.md section 2: the outline runs straight along at least 60 % of the side (a plain box always; a rounded corner counts as cut; a diamond's point, an
    ellipse and a curved side do not)."""
    import re
    if is_plain_box(item, box):
        return True
    t = item.get('transform') or [1, 0, 0, 1, 0, 0]
    vertical = side in ('east', 'west')
    line = {'north': box[1], 'south': box[1] + box[3], 'west': box[0], 'east': box[0] + box[2]}[side]
    length = box[3] if vertical else box[2]
    for p in item.get('primitives', ()):
        if p.get('kind') != 'path' or not re.search(r'Z\s*$', p['d'], re.I) or re.search(r'[CASTcastq]', p['d']):
            continue
        pts: list[Point] = []
        for c in re.finditer(r'([MLHVQ])([^MLHVQZ]*)', p['d']):
            n = [float(v) for v in re.split(r'[\s,]+', c.group(2).strip()) if v]
            last = pts[-1] if pts else None
            if c.group(1) == 'H' and last and n:
                pts.append((n[0] + t[4], last[1]))
            elif c.group(1) == 'V' and last and n:
                pts.append((last[0], n[0] + t[5]))
            elif len(n) >= 2:
                pts.append((n[-2] + t[4], n[-1] + t[5]))
        if len(pts) < 3:
            continue
        covered = 0.0
        for i, q in enumerate(pts):
            r = pts[(i + 1) % len(pts)]
            if (abs(q[0] - line) < 0.75 and abs(r[0] - line) < 0.75) if vertical else (abs(q[1] - line) < 0.75 and abs(r[1] - line) < 0.75):
                covered += abs(r[1] - q[1]) if vertical else abs(r[0] - q[0])
        if covered >= length * 0.6:
            return True
    return False
