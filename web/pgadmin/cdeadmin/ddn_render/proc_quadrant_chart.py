##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Quadrant chart, ``quadrant.chart@1`` (``QUADRANT-RULES.md``): a square plot divided by two axes into four named quadrants, each item a dot at its two scores with its title
beside it, optional arrows between items, and a list under the plot of the items without both scores.

The rules give no sizes, so these are Studio's: a plot 560 square (larger with more than forty items), dots 12 wide, titles in lines up to 150 wide, the quadrant names in
the middle of the outer edge of each quadrant, the axis labels at the ends of the axes outside the plot. A title stands right of its dot, or left, above or below it where that keeps it off the other titles, the
dots, the names, the axes and the arrows. The rules call a score outside 0 to 1 an error without naming its code: it is given as ``SBN-QUADRANT-POSITION`` and the item is listed."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import edges, nearby, parse, routing
from . import proc_boards_common as b
from . import proc_kit_quality as kit

LEAST_SIDE, ITEMS, DOT = 560.0, 40, 12.0
NAME_SIZE, TITLE_SIZE, AXIS_SIZE = 14.0, 12.0, 12.0
TITLE_ROOM, AXIS_ROOM = 150.0, 110.0
ANCHORS = ('start', 'end', 'middle', 'middle', 'start', 'start', 'end', 'end', 'end', 'start')               # of the places in ``_title_box``, in order of preference
TINTS = {'q1': '#f0fdf4', 'q2': '#eff6ff', 'q3': '#f8fafc', 'q4': '#fffbeb'}
RULE, GRID = '#64748b', '#cbd5e1'


def score(value: Any) -> tuple[float | None, bool]:
    """A score and whether what is written is wrong: not written is not wrong, anything but a number from 0 to 1 is."""
    if value is None:
        return None, False
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        return None, True
    return float(value), False


def _title_box(dot: tuple[float, float], width: float, height: float, place: int) -> b.Box:
    x, y = dot
    away = DOT / 2 + 5
    return ((x + away, y - height / 2, width, height), (x - away - width, y - height / 2, width, height),
            (x - width / 2, y - away - height, width, height), (x - width / 2, y + away, width, height),
            (x + away, y - away - height, width, height), (x + away, y + away, width, height),
            (x - away - width, y - away - height, width, height), (x - away - width, y + away, width, height),
            (x - away - width, y + away + 40, width, height), (x + away, y - away - 40 - height, width, height))[place]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    found = b.chosen(view, document)
    side = LEAST_SIDE * max(1.0, math.sqrt(len(found.elements) / ITEMS))
    option = lambda name: b.option_text(view, name)
    y_labels = {n: b.lines_of(option(n), AXIS_ROOM, AXIS_SIZE, 400, most=4) for n in ('y_low', 'y_high')}
    left_room = max([0.0] + [b.width_of(t, AXIS_SIZE) for ls in y_labels.values() for t in ls])
    left, top = b.LEFT + (left_room + 10 if left_room else 0.0), b.TOP
    middle, centre, right, bottom = left + side / 2, top + side / 2, left + side, top + side
    half = side / 2
    prims = [kit.box(x, y, half, half, TINTS[q], 'none', 0) for q, x, y in (('q1', middle, top), ('q2', left, top), ('q3', left, centre), ('q4', middle, centre))]
    for shape in prims:
        shape['paint'].update(rx=0, ry=0)
    prims.append({**kit.box(left, top, side, side, 'none', RULE, 1.5)})
    prims[-1]['paint'].update(rx=0, ry=0)
    prims += [kit.line((middle, top), (middle, bottom), RULE, 1.2), kit.line((left, centre), (right, centre), RULE, 1.2)]
    taken = nearby.Boxes()
    for q, x, upper in (('q1', middle + half / 2, True), ('q2', left + half / 2, True), ('q3', left + half / 2, False), ('q4', middle + half / 2, False)):
        names = b.lines_of(option(q), half - 32, NAME_SIZE, 700, most=2)
        if names:
            first = top + 22 if upper else bottom - 12 - (len(names) - 1) * 18
            prims += b.text_lines(names, x, first, NAME_SIZE, 18, fill=b.MUTED, **{'text-anchor': 'middle', 'font-weight': 700})
            wide = max(b.width_of(t, NAME_SIZE, 700) for t in names)
            taken.append((x - wide / 2 - 2, first - NAME_SIZE, wide + 4, len(names) * 18.0 + 2))
    low = {n: b.lines_of(option(n), half - 16, AXIS_SIZE, 400, most=3) for n in ('x_low', 'x_high')}
    prims += b.text_lines(low['x_low'], left, bottom + 18, AXIS_SIZE, 15)
    prims += b.text_lines(low['x_high'], right, bottom + 18, AXIS_SIZE, 15, **{'text-anchor': 'end'})
    prims += b.text_lines(y_labels['y_high'], left - 10, top + 12, AXIS_SIZE, 15, **{'text-anchor': 'end'})
    prims += b.text_lines(y_labels['y_low'], left - 10, bottom - 4 - 15 * (len(y_labels['y_low']) - 1), AXIS_SIZE, 15, **{'text-anchor': 'end'})
    under = bottom + (10 + 15 * max(len(t) for t in low.values()) if any(low.values()) else 0)
    plot = kit.item('view', kit.bounds(b.LEFT, top, right - b.LEFT, under - top), prims)

    placed, unplaced = [], []
    for record in found.elements:
        written = kit.section(record.props, 'x_quadrant')
        (x, wrong_x), (y, wrong_y) = score(written.get('x')), score(written.get('y'))
        if wrong_x or wrong_y:
            diagnostics.append(b.issue('SBN-QUADRANT-POSITION', 'error', 'A score of "%s" is not a number from 0 to 1' % kit.title_of(record), record.id))
            unplaced.append((record, 'score outside 0 to 1', True))
        elif x is None or y is None:
            diagnostics.append(b.issue('SBN-QUADRANT-POSITION', 'warning', '"%s" has no x and y score, so it is listed under the plot' % kit.title_of(record), record.id))
            unplaced.append((record, 'no position', False))
        else:
            placed.append((record, (left + x * side, bottom - y * side)))
    listed, nodes, _ = b.listing(view, found, unplaced, b.LEFT, under + 16, right - b.LEFT)
    at = {}
    for record, (x, y) in placed:
        at[record.id] = (x, y)
        nodes.append(edges.Node(record.id, record.role, (x - DOT / 2, y - DOT / 2, DOT, DOT), plain=False, ellipse=True))
        taken.append((x - DOT / 2 - 1, y - DOT / 2 - 1, DOT + 2, DOT + 2), record.id)
    lines = nearby.Lines([((middle, top), (middle, bottom)), ((left, centre), (right, centre))]
                         + [(at[e[0]], at[e[1]]) for e in map(b.ends_of, found.relations) if e and e[0] in at and e[1] in at])

    dots, titles = [], []
    for record, dot in placed:
        spec = b.card_spec(record, found, view)
        size = TITLE_SIZE * spec.size / 16
        text = b.lines_of(spec.title, TITLE_ROOM, size, 600, spec.font, most=4)
        wide, high = max([0.0] + [b.width_of(t, size, 600, spec.font) for t in text]), len(text) * size * 1.25
        best, least = 0, math.inf
        for place in range(len(ANCHORS)):
            x, y, w, h = _title_box(dot, wide, high, place)
            cost = place * 0.1 + 20 * (x < left + 2 or x + w > right - 2 or y < top + 2 or y + h > bottom - 2)
            if cost < least:
                cost += 10 * sum(1 for o in taken.near(x, y, x + w, y + h) if o[0] < x + w and o[0] + o[2] > x and o[1] < y + h and o[1] + o[3] > y)
            if cost < least:
                cost += 4 * any(routing.route_intersects((p, q), (x, y, w, h)) for p, q in lines.near(x, y, x + w, y + h))
            if cost < least:
                best, least = place, cost
            if least < 1:
                break
        box = _title_box(dot, wide, high, best)
        taken.append(box)
        titles.append(box)
        anchor = ANCHORS[best]
        tx = box[0] + {'start': 0.0, 'middle': wide / 2, 'end': wide}[anchor]
        r = DOT / 2
        reach = (min(box[0], dot[0] - r), min(box[1], dot[1] - r), max(box[0] + wide, dot[0] + r), max(box[1] + high, dot[1] + r))
        dots.append(kit.item(record.id, kit.bounds(reach[0], reach[1], reach[2] - reach[0], reach[3] - reach[1]),
                             [kit.oval(dot[0] - r, dot[1] - r, DOT, DOT, spec.border or spec.symbol, '#ffffff', 1.5),
                              *b.text_lines(text, tx, box[1] + size * 0.98, size, size * 1.25, spec.font, fill=spec.text_colour, **{'font-weight': 600, 'text-anchor': anchor})]))
    drawn = b.arrows(view, found, nodes, diagnostics, {'routing': 'straight'}, taken=[*titles, *b.around((left, top, side, side))])
    return b.finished(view, found, [plot, *drawn, *dots, *listed])
