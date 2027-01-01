##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Git history, ``git.history@1`` (``GIT-RULES.md``): one lane per branch, commits in source order from left to right, each joined to the one before it on its branch, tags above
the commits, and branch-off and merge arrows between the lanes.

A connector into the first commit of a branch runs from its base down (or up) to the new lane and along it; any other runs along the lane of its source and then across. The
rules give no sizes, so these are Studio's: lanes 92 apart, commits 14 wide, a column as wide as the title or the tag of its commit and 28 more, the names of the branches left
of the lanes, one colour per branch (eight, used again after that). Where a line crosses a title or a tag, the text stands on a plate in the colour of the page.
Where a commit has a line that leaves and one that arrives on the same side, they stand 8 apart so that they can be told from each other."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import edges, parse
from . import proc_boards_common as b
from . import proc_kit_quality as kit
from .proc_support import clean_text

LANE, DOT, SIZE, TAG_SIZE, NAME_SIZE = 92.0, 14.0, 12.0, 11.0, 13.0
COLUMN_GAP, LEAST_COLUMN, NAME_ROOM = 28.0, 56.0, 180.0
COLOURS = ('#1d4ed8', '#15803d', '#b45309', '#7e22ce', '#be123c', '#0e7490', '#4d7c0f', '#9f1239')


def route(a: tuple[float, float], z: tuple[float, float], opens: bool, aside: float = 0.0) -> list[tuple[float, float]]:
    """The line of a connector from commit ``a`` to commit ``z``; ``opens``: ``z`` is the first commit of its branch. ``aside`` moves the part across the lanes."""
    r = DOT / 2
    deep = math.sqrt(r * r - aside * aside)
    way = lambda p, q: (q > p) - (q < p)
    if a[1] == z[1]:
        side = way(a[0], z[0])
        return [(a[0] + side * r, a[1]), (z[0] - side * r, z[1])]
    if opens:
        return [(a[0] + aside, a[1] + way(a[1], z[1]) * deep), (a[0] + aside, z[1]), (z[0] - way(a[0], z[0]) * r, z[1])]
    return [(a[0] + way(a[0], z[0]) * r, a[1]), (z[0] + aside, a[1]), (z[0] + aside, z[1] - way(a[1], z[1]) * deep)]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    found = b.chosen(view, document)
    main = b.option_text(view, 'main_branch') or 'main'
    setting = {r.id: kit.section(r.props, 'x_git') for r in found.elements}
    branch = {ident: clean_text(s.get('branch')) or main for ident, s in setting.items()}
    lanes = list(dict.fromkeys(branch.values()))
    if main in lanes:
        lanes = [main, *(name for name in lanes if name != main)]
    page = b.page_of(view)
    names = {name: b.cut(name, NAME_ROOM, NAME_SIZE, 700) for name in lanes}
    name_w = max([0.0] + [b.width_of(t, NAME_SIZE, 700) for t in names.values()])
    lane_y = {name: b.TOP + 42 + n * LANE for n, name in enumerate(lanes)}
    colour = {name: COLOURS[n % len(COLOURS)] for n, name in enumerate(lanes)}

    items, commits, nodes, taken = [], [], [], []
    at: dict[str, tuple[float, float]] = {}
    column: dict[str, int] = {}
    first: dict[str, str] = {}
    last: dict[str, tuple[float, float]] = {}
    joins: dict[str, list[dict[str, Any]]] = {name: [] for name in lanes}
    x = b.LEFT + name_w + 16
    for n, record in enumerate(found.elements):
        spec, lane = b.card_spec(record, found, view), branch[record.id]
        size = SIZE * spec.size / 16
        title, tag = ' '.join(spec.title.split()), clean_text(setting[record.id].get('tag'))
        title_w, tag_w = b.width_of(title, size, 400, spec.font), b.width_of(tag, TAG_SIZE, 600) + 14 if tag else 0.0
        wide = max(LEAST_COLUMN, title_w + COLUMN_GAP, tag_w + COLUMN_GAP)
        cx, cy, r = x + wide / 2, lane_y[lane], DOT / 2
        x += wide
        at[record.id], column[record.id] = (cx, cy), n
        if lane in last:
            joins[lane].append(kit.line((last[lane][0] + r, cy), (cx - r, cy), colour[lane], 2.5))
        first.setdefault(lane, record.id)
        last[lane] = (cx, cy)
        authored = any(isinstance(s.get('background'), Mapping) and 'color' in s['background'] for s in (record.props, found.appearance.get(record.id, {})))
        prims = [kit.oval(cx - r, cy - r, DOT, DOT, spec.fill if authored else colour[lane], spec.border or '#ffffff', 1.5)]
        reach = [cy - r, cy + r]
        if title:
            plate = (cx - title_w / 2 - 3, cy + r + 13, title_w + 6, size + 6)
            prims += [kit.box(*plate, page, 'none', 0), *b.text_lines([title], cx, plate[1] + size + 0.5, size, 0, spec.font, fill=spec.text_colour, **{'text-anchor': 'middle'})]
            taken.append(plate)
            reach[1] = plate[1] + plate[3]
        if tag:
            plate = (cx - tag_w / 2, cy - r - 29, tag_w, 19.0)
            prims += [kit.line((cx, plate[1] + 19), (cx, cy - r), '#a16207', 1), kit.rounded(*plate, '#fef9c3', '#a16207', 5, 1),
                      *b.text_lines([tag], cx, plate[1] + 13.5, TAG_SIZE, 0, **{'text-anchor': 'middle', 'font-weight': 600})]
            taken.append(plate)
            reach[0] = plate[1]
        half = max(DOT, title_w + 6 if title else 0.0, tag_w) / 2
        commits.append(kit.item(record.id, kit.bounds(cx - half, reach[0], 2 * half, reach[1] - reach[0]), prims))
        nodes.append(edges.Node(record.id, record.role, (cx - r, cy - r, DOT, DOT), plain=False, ellipse=True))
    for name in lanes:
        cy = lane_y[name]
        prims = [*b.text_lines([names[name]], b.LEFT, cy + 4.5, NAME_SIZE, 0, fill=colour[name], **{'font-weight': 700}), *joins[name]]
        taken.append((b.LEFT, cy - 10, b.width_of(names[name], NAME_SIZE, 700), 20))
        items.append(kit.item('view', kit.bounds(b.LEFT, cy - 10, max(last[name][0] - b.LEFT, name_w), 20), prims))

    routes, courses = {}, []
    for relation in found.relations:
        ends = b.ends_of(relation)
        if ends is None or ends[0] not in at or ends[1] not in at:
            continue
        if column[ends[1]] < column[ends[0]]:
            titles = [next(kit.title_of(r) for r in found.elements if r.id == e) for e in ends]
            diagnostics.append(b.issue('SBN-GIT-ORDER', 'warning', 'The connector from "%s" to "%s" points back in time' % tuple(titles), relation.id))
        if ends[0] != ends[1]:
            a, z = at[ends[0]], at[ends[1]]
            opens = first[branch[ends[1]]] == ends[1]
            courses.append((relation.id, a, z, opens, (ends[0] if opens else ends[1], (z[1] > a[1]) == opens)))
    leaving = {c[4] for c in courses if c[3] and c[1][1] != c[2][1]}
    arriving = {c[4] for c in courses if not c[3] and c[1][1] != c[2][1]}
    for ident, a, z, opens, side in courses:                                    # a commit with both on one side: the line that leaves it stands 4 right, the one that arrives 4 left
        routes[ident] = route(a, z, opens, (4.0 if opens else -4.0) if side in leaving and side in arriving else 0.0)
    taken += [(min(p[0], q[0]), min(p[1], q[1]), abs(q[0] - p[0]), abs(q[1] - p[1])) for line in routes.values() for p, q in zip(line, line[1:])]
    drawn = b.arrows(view, found, nodes, diagnostics, {'routing': 'straight'}, routes, taken)
    return b.finished(view, found, [*items, *drawn, *commits])
