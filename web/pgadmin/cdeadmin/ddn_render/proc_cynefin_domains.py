##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Cynefin framework, ``cynefin.domains@1`` (``CYNEFIN-RULES.md``): complex top left, complicated top right, chaotic bottom left, clear bottom right and confusion in the
centre, each with its response pattern, the cliff between clear and chaotic, each item a chip inside its domain, and a list under the canvas of the items without a domain.

The rules give no sizes, so these are Studio's: chips 200 wide, 14 apart, and a canvas that grows with them. The chips of a domain start at its outer edge (the top edge of
the two upper domains, the bottom edge of the two lower ones, where the name of the domain also stands) and come nearer to the middle in source order; more than eight are set
in several columns. The confusion domain is a rounded box no chip of another domain reaches. The rules call an unknown domain an error without naming its code: it is given as
``SBN-CYNEFIN-DOMAIN`` and the item is listed."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import edges, parse
from . import proc_boards_common as b
from . import proc_kit_quality as kit

CHIP, GAP, PAD, SIZE = 200.0, 14.0, 16.0, 12.0
HEAD, CENTRE_HEAD, CLEAR = 48.0, 30.0, 28.0
ONE_COLUMN, LEAST_HALF = 8, 210.0
# the name, the response pattern, the fill, and whether the domain is left and upper
DOMAINS = {'complex': ('Complex', 'probe – sense – respond', '#f5f3ff', True, True), 'complicated': ('Complicated', 'sense – analyse – respond', '#eff6ff', False, True),
           'chaotic': ('Chaotic', 'act – sense – respond', '#fef2f2', True, False), 'clear': ('Clear', 'sense – categorise – respond', '#f0fdf4', False, False)}
CONFUSION = 'confusion'
RULE, CLIFF = '#94a3b8', '#334155'


class Stack:
    """The chips of one domain in columns: ``rows[c]`` are the chips of column ``c`` with their heights, in source order from the outer edge."""

    def __init__(self, chips: Sequence[tuple[parse.Record, Any, float]]) -> None:
        columns = 1 if len(chips) <= ONE_COLUMN else math.ceil(math.sqrt(len(chips) * 50 / (CHIP + GAP)))
        each = math.ceil(len(chips) / columns)
        self.columns = [chips[n:n + each] for n in range(0, len(chips), each)] if chips else []
        self.width = max(1, len(self.columns)) * (CHIP + GAP) - GAP
        self.height = max([0.0] + [sum(c[2] + GAP for c in column) - GAP for column in self.columns])

    def places(self, edge: float, start: float, left: bool, upper: bool) -> list[tuple[parse.Record, Any, b.Box]]:
        """Each chip at its place. ``edge`` is the outer side of the domain, ``start`` the line the columns begin at."""
        out = []
        for n, column in enumerate(self.columns):
            x = edge + n * (CHIP + GAP) if left else edge - CHIP - n * (CHIP + GAP)
            y = start
            for record, spec, height in column:
                out.append((record, spec, (x, y if upper else y - height, CHIP, height)))
                y += height + GAP if upper else -height - GAP
        return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    found = b.chosen(view, document)
    inside: dict[str, list[tuple[parse.Record, Any, float]]] = {name: [] for name in (*DOMAINS, CONFUSION)}
    unplaced = []
    for record in found.elements:
        domain = kit.section(record.props, 'x_cynefin').get('domain')
        if isinstance(domain, str) and domain in inside:
            spec = b.card_spec(record, found, view)
            size = SIZE * spec.size / 16
            inside[domain].append((record, spec, max(36.0, 18 + size * 1.25 * len(b.lines_of(spec.title, CHIP - 24, size, 600, spec.font)))))
        elif domain is None:
            diagnostics.append(b.issue('SBN-CYNEFIN-DOMAIN', 'warning', '"%s" has no domain, so it is listed under the canvas' % kit.title_of(record), record.id))
            unplaced.append((record, 'no domain', False))
        else:
            diagnostics.append(b.issue('SBN-CYNEFIN-DOMAIN', 'error', 'The domain of "%s" is not one of clear, complicated, complex, chaotic and confusion' % kit.title_of(record),
                                       record.id))
            unplaced.append((record, 'unknown domain: %s' % b.cut(str(domain), 160, b.LIST_SIZE), True))
    stacks = {name: Stack(chips) for name, chips in inside.items()}
    core = stacks[CONFUSION]
    core_w, core_h = core.width + 2 * PAD, CENTRE_HEAD + max(36.0, core.height) + PAD
    half = lambda a, c, name: max(getattr(stacks[a], name), getattr(stacks[c], name))
    wide_left = PAD + half('complex', 'chaotic', 'width') + CLEAR + core_w / 2
    wide_right = PAD + half('complicated', 'clear', 'width') + CLEAR + core_w / 2
    high_up = max(LEAST_HALF, HEAD + half('complex', 'complicated', 'height') + PAD, core_h / 2 + PAD)
    high_down = max(LEAST_HALF, HEAD + half('chaotic', 'clear', 'height') + PAD, core_h / 2 + CLEAR + PAD)
    left, top = b.LEFT, b.TOP
    cx, cy = left + wide_left, top + high_up
    right, bottom = cx + wide_right, cy + high_down

    prims, heads, places = [], [], []
    for name, (title, pattern, fill, is_left, upper) in DOMAINS.items():
        x, y, w, h = left if is_left else cx, top if upper else cy, wide_left if is_left else wide_right, high_up if upper else high_down
        ground = kit.box(x, y, w, h, fill, 'none', 0)
        ground['paint'].update(rx=0, ry=0)
        prims.append(ground)
        edge = left + PAD if is_left else right - PAD
        line = top + 22 if upper else bottom - 30
        anchor = {} if is_left else {'text-anchor': 'end'}
        heads += b.text_lines([title], edge, line, 16, 0, **{'font-weight': 700, **anchor}) + b.text_lines([pattern], edge, line + 17, 11.5, 0, fill=b.MUTED, **anchor)
        places += stacks[name].places(edge, top + HEAD if upper else bottom - HEAD, is_left, upper)
    fold = 26.0
    prims += [kit.line((left, cy), (right, cy), RULE, 1.2), kit.line((cx, top), (cx, cy), RULE, 1.2)]
    outline = kit.box(left, top, right - left, bottom - top, 'none', RULE, 1.5)
    outline['paint'].update(rx=0, ry=0)
    f = kit.fmt
    prims += [outline,
              kit.path('M%s,%sC%s,%s %s,%s %s,%sH%sZ' % (f(cx), f(bottom - fold), f(cx), f(bottom - 9), f(cx - 9), f(bottom), f(cx - fold), f(bottom), f(cx)), '#cbd5e1', 'none', 0),
              kit.path('M%s,%sV%sC%s,%s %s,%s %s,%s' % (f(cx), f(cy), f(bottom - fold), f(cx), f(bottom - 9), f(cx - 9), f(bottom), f(cx - fold), f(bottom)), 'none', CLIFF, 4),
              kit.rounded(cx - core_w / 2, cy - core_h / 2, core_w, core_h, '#f8fafc', RULE, 28, 1.5)]
    heads += b.text_lines(['Confusion'], cx, cy - core_h / 2 + 20, 16, 0, **{'font-weight': 700, 'text-anchor': 'middle'})
    canvas, names_on_top = (kit.item('view', kit.bounds(left, top, right - left, bottom - top), part) for part in (prims, heads))
    places += core.places(cx - core.width / 2, cy - core_h / 2 + CENTRE_HEAD, True, True)

    listed, nodes, _ = b.listing(view, found, unplaced, left, bottom + 16, right - left)
    chips = []
    for record, spec, box in places:
        nodes.append(edges.Node(record.id, record.role, box))
        chips.append(kit.item(record.id, kit.bounds(*box), b.text_block(spec, box, SIZE * spec.size / 16, 10)))
    names = [(left + PAD if is_left else right - PAD - CHIP, top + 4 if upper else bottom - HEAD + 2, CHIP, HEAD - 8) for _t, _p, _f, is_left, upper in DOMAINS.values()]
    drawn = b.arrows(view, found, nodes, diagnostics, {'routing': 'straight'},
                     taken=[*names, *b.around((left, top, right - left, bottom - top)), (cx - core_w / 2, cy - core_h / 2, core_w, core_h)])
    return b.finished(view, found, [canvas, *drawn, names_on_top, *chips, *listed])
