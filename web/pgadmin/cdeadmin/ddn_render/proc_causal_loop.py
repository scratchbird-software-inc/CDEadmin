##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Causal-loop diagrams, ``causal.loop@1`` (``CAUSAL-LOOP-RULES.md``, ``rendering-causal-loop.md``).

The variables stand as boxes on a circle in the order written, each causal link is a curved arrow with the sign the author wrote and, where written, the two
bars of a delay. The only thing derived is the list of loops those links form: reinforcing when the number of negative links is even, balancing when it is
odd. Nothing is simulated and no loop is called good, dominant or stable."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import jsmath, parse
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import make_issue

MAX_VARIABLES, MAX_LOOPS, MAX_MARKERS = 40, 64, 12
NO_NAME = '(no name)'
SIGNS = {'positive': 1, '+': 1, 'negative': -1, '-': -1}
COLOUR = {'reinforcing': '#337DB7', 'balancing': '#AC6538'}
TITLE, TITLE_LINE, SMALL, SMALL_LINE = 13.0, 17.0, 11.0, 14.0
BOX_W, BOX_MIN, BOX_PAD, RADIUS_MIN, MARGIN, MARGIN_SELF = 140.0, 40.0, 16.0, 220.0, 80.0, 150.0
BEND, SELF_TURN, SELF_REACH, HEAD, HEAD_HALF = 0.2, 0.5, 64.0, 10.0, 4.0
SIGN_BACK, SIGN_SIDE, SIGN_SIZE = 26.0, 13.0, 20.0
MARK_R, ARC_R, MARK_SELF, MARK_CLEAR, MARK_BOX, MARK_STEP, MARK_STEPS = 14.0, 20.0, 124.0, 23.0, 24.0, 10.0, 30
ARC_START, ARC_SPAN = -50.0, 280.0
BAR_INK = '#1e293b'
TABLE_MIN, LOOP_W, KIND_W, COUNT_W, ROW = 520.0, 64.0, 112.0, 116.0, 28.0


# ---- what the author wrote ---------------------------------------------------------------------------------------------------------------------------------

def find_loops(count: int, signs: Mapping[tuple[int, int], int], limit: int = MAX_LOOPS) -> tuple[list[list[int]], bool]:
    """The simple directed loops among the variables 0 to ``count - 1``, each starting at its lowest number, in the order of their numbers compared one by
    one (the start of a longer loop first); at most ``limit`` and whether more exist. A step is taken only to a variable from which the start can still be
    reached, so every step leads to a loop."""
    ahead: list[list[int]] = [[] for _ in range(count)]
    behind: list[list[int]] = [[] for _ in range(count)]
    for a, z in sorted(signs):
        ahead[a].append(z)
        behind[z].append(a)
    loops: list[list[int]] = []
    for start in range(count):
        path, on_path = [start], {start}

        def steps() -> list[int]:
            """The variables the last one of the path may go on to, the highest first (they are taken from the end)."""
            reach, queue = {start}, [start]
            while queue:
                for before in behind[queue.pop()]:
                    if before > start and before not in on_path and before not in reach:
                        reach.add(before)
                        queue.append(before)
            return [z for z in reversed(ahead[path[-1]]) if z > start and z in reach]
        todo = [steps()]
        if (start, start) in signs:
            loops.append([start])
        while todo and len(loops) <= limit:
            if not todo[-1]:
                todo.pop()
                on_path.discard(path.pop())
                continue
            step = todo[-1].pop()
            path.append(step)
            on_path.add(step)
            if (step, start) in signs:
                loops.append(list(path))
            todo.append(steps())
        if len(loops) > limit:
            return loops[:limit], True
    return loops, False


def analyse(variables_in: Sequence[Mapping[str, Any]], links_in: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The variables, the links drawn and not drawn, the loops and the checks. A variable has ``key``, ``title``, ``kind``, ``note`` and ``members``; a link
    ``key``, ``from``, ``to``, ``kind``, ``polarity``, ``delay`` and ``note``."""
    issues: list[dict[str, Any]] = []
    index = {v['key']: i for i, v in enumerate(variables_in)}
    variables: list[dict[str, Any]] = []
    names: set[str] = set()
    linked: set[int] = set()
    links: list[dict[str, Any]] = []
    left_out: list[dict[str, Any]] = []
    signs: dict[tuple[int, int], int] = {}
    seen: set[tuple[int, int]] = set()

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue(code, message, key, **flags))
    if not variables_in:
        add('SBN-CAUSAL-EMPTY', 'The diagram has no variable', None)
    for v in variables_in:
        title, kind = c.clean_text(v.get('title')), c.squash_text(c.clean_text(v.get('kind')))
        if kind == 'link':
            add('SBN-CAUSAL-OUTSIDE', 'A variable cannot have the kind link; a link is a connector', v['key'], error=True)
        elif kind and kind != 'variable':
            add('SBN-CAUSAL-KIND', 'The kind of a variable must be variable, not "%s"' % c.clean_text(v.get('kind')), v['key'], error=True)
        for member in v.get('members') or ():
            if member in index:
                add('SBN-CAUSAL-OUTSIDE', 'A variable cannot be written inside another variable', member, error=True)
        if not title:
            add('SBN-CAUSAL-VARIABLE', 'This variable has no title', v['key'], incomplete=True)
        elif c.squash_text(title) in names:
            add('SBN-CAUSAL-VARIABLE', 'Two variables have the same title: %s' % title, v['key'])
        names.add(c.squash_text(title))
        variables.append({'key': v['key'], 'title': title or NO_NAME, 'note': c.clean_text(v.get('note'))})
    for link in links_in:
        kind, polarity = c.squash_text(c.clean_text(link.get('kind'))), c.clean_text(link.get('polarity'))
        if kind == 'variable':
            add('SBN-CAUSAL-OUTSIDE', 'A link cannot have the kind variable; a variable is an object', link['key'], error=True)
        elif kind and kind != 'link':
            add('SBN-CAUSAL-KIND', 'The kind of a link must be link, not "%s"' % c.clean_text(link.get('kind')), link['key'], error=True)
        a, z = index.get(link.get('from')), index.get(link.get('to'))
        entry = {'key': link['key'], 'from': a, 'to': z, 'polarity': polarity, 'sign': SIGNS.get(c.squash_text(polarity)),
                 'delay': c.clean_text(link.get('delay')),
                 'note': c.clean_text(link.get('note'))}
        if not polarity:
            add('SBN-CAUSAL-POLARITY', 'This link has no polarity (positive or negative)', link['key'], incomplete=True)
        elif entry['sign'] is None:
            add('SBN-CAUSAL-POLARITY', 'The polarity "%s" is not positive, negative, + or -' % polarity, link['key'], error=True)
        if a is None or z is None:
            add('SBN-CAUSAL-LINK', 'Each end of a link must be a variable; this link is not drawn', link['key'], error=True)
            left_out.append(entry)
            continue
        if (a, z) in seen:
            add('SBN-CAUSAL-LINK', 'The link %s to %s is written twice; the second is not drawn' % (variables[a]['title'], variables[z]['title']), link['key'])
            left_out.append(entry)
            continue
        seen.add((a, z))
        linked.update((a, z))
        links.append(entry)
        if entry['sign'] is not None and a < MAX_VARIABLES and z < MAX_VARIABLES:
            signs[a, z] = entry['sign']
    for i, v in enumerate(variables):
        if i not in linked:
            add('SBN-CAUSAL-VARIABLE', 'No link leads to or from this variable', v['key'])
    if len(variables) > MAX_VARIABLES:
        add('SBN-CAUSAL-LIMIT', 'Loops are searched among the first %d variables; %d more are drawn and are in no loop' % (MAX_VARIABLES,
                len(variables) - MAX_VARIABLES), None)
    found, more = find_loops(min(len(variables), MAX_VARIABLES), signs)
    if more:
        add('SBN-CAUSAL-LIMIT', 'More than %d loops exist; the first %d are listed' % (MAX_LOOPS, MAX_LOOPS), None)
    loops: list[dict[str, Any]] = []
    counted = {'reinforcing': 0, 'balancing': 0}
    for path in found:
        negative = sum(1 for a, z in zip(path, path[1:] + path[:1]) if signs[a, z] < 0)
        kind = 'balancing' if negative % 2 else 'reinforcing'
        counted[kind] += 1
        loops.append({'name': '%s%d' % (kind[0].upper(), counted[kind]), 'kind': kind, 'path': path, 'negative': negative})
    return {'variables': variables, 'links': links, 'left_out': left_out, 'loops': loops, 'more': more, 'counts': counted, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    n = len(result['loops'])
    loops = '%d loops listed' % n if result['more'] else c.plural(n, 'loop')
    return '%s, %s, %s (%d reinforcing, %d balancing)' % (c.plural(len(result['variables']), 'variable'), c.plural(len(result['links']), 'link'), loops,
                                                          result['counts']['reinforcing'], result['counts']['balancing'])


def remarks(result: Mapping[str, Any]) -> list[str]:
    """The lines under the table: the notes, the links that are in no loop, the links that are not drawn and the variables that were not searched."""
    variables = result['variables']
    out = ['%s: %s' % (v['title'], v['note']) for v in variables if v['note']]
    way = lambda link: '%s to %s' % (variables[link['from']]['title'], variables[link['to']]['title'])
    for link in result['links']:
        if link['note']:
            out.append('%s: %s' % (way(link), link['note']))
        if link['sign'] is None:
            out.append('Link not in any loop, %s: %s' % ('polarity %s is not positive, negative, + or -' % link['polarity'] if link['polarity']
                                                         else 'no polarity written', way(link)))
    for link in result['left_out']:
        text = 'Link not drawn, an end is not a variable' if link['from'] is None or link['to'] is None else 'Link written twice, not drawn: ' + way(link)
        text += ''.join(', %s %s' % (name, link[name]) for name in ('polarity', 'delay') if link[name])
        out.append(text + (': ' + link['note'] if link['note'] else ''))
    if len(variables) > MAX_VARIABLES:
        out.append('Not searched for loops (limit %d variables): %s' % (MAX_VARIABLES, ', '.join(v['title'] for v in variables[MAX_VARIABLES:])))
    return out


# ---- the drawing -------------------------------------------------------------------------------------------------------------------------------------------

def _turned(v: c.Point, angle: float) -> c.Point:
    cos, sin = jsmath.cos(angle), jsmath.sin(angle)
    return v[0] * cos - v[1] * sin, v[0] * sin + v[1] * cos


def _link(link: Mapping[str, Any], boxes: Sequence[Mapping[str, Any]], middle: c.Point) -> dict[str, Any]:
    """Sections 6 to 9: the curve, its arrowhead, its sign and its delay."""
    a, z = boxes[link['from']], boxes[link['to']]
    near = lambda p: (c.half_up(p[0]), c.half_up(p[1]))
    if link['from'] == link['to']:
        side = a['out']
        r0, r1 = _turned(side, -SELF_TURN), _turned(side, SELF_TURN)
        at = a['centre']
        p0 = c.edge_point(at, a['width'], a['height'], (at[0] + r0[0], at[1] + r0[1]))
        p1 = c.edge_point(at, a['width'], a['height'], (at[0] + r1[0], at[1] + r1[1]))
        c0, c1 = near((p0[0] + SELF_REACH * r0[0], p0[1] + SELF_REACH * r0[1])), near((p1[0] + SELF_REACH * r1[0], p1[1] + SELF_REACH * r1[1]))
        mid = near(((p0[0] + 3 * c0[0] + 3 * c1[0] + p1[0]) / 8, (p0[1] + 3 * c0[1] + 3 * c1[1] + p1[1]) / 8))
        d = 'M%s,%sC%s,%s %s,%s %s,%s' % tuple(s._n(v) for v in (*p0, *c0, *c1, *p1))
        along, run, top = c.unit(c1, p1), c.unit(c0, c1), ((c0[0] + c1[0]) / 2, (c0[1] + c1[1]) / 2)
    else:
        A, Z = a['centre'], z['centre']
        u, far = c.unit(A, Z), math.hypot(Z[0] - A[0], Z[1] - A[1])
        top = near(((A[0] + Z[0]) / 2 - BEND * far * u[1], (A[1] + Z[1]) / 2 + BEND * far * u[0]))
        p0, p1 = c.edge_point(A, a['width'], a['height'], top), c.edge_point(Z, z['width'], z['height'], top)
        mid = near((p0[0] / 4 + top[0] / 2 + p1[0] / 4, p0[1] / 4 + top[1] / 2 + p1[1] / 4))
        d = 'M%s,%sQ%s,%s %s,%s' % tuple(s._n(v) for v in (*p0, *top, *p1))
        along, run, side = c.unit(top, p1), c.unit(p0, p1), (u[1], -u[0])
    prims = [s.path(d, 'none', c.SLATE, 1.5), c.arrow_head(p1, along, HEAD, HEAD_HALF, c.SLATE)]
    n = (-along[1], along[0])
    if n[0] * (p0[0] - p1[0]) + n[1] * (p0[1] - p1[1]) > 0:
        n = (-n[0], -n[1])
    sx, sy = near((p1[0] - SIGN_BACK * along[0] + SIGN_SIDE * n[0], p1[1] - SIGN_BACK * along[1] + SIGN_SIDE * n[1]))
    sign = '?' if link['sign'] is None else '+' if link['sign'] > 0 else '-'
    prims.append(s.label(sign, sx, sy + 6, SIGN_SIZE, **{'text-anchor': 'middle', 'font-weight': 700}))
    points = [p0, p1, top, (sx - 6, sy - 12), (sx + 6, sy + 8)]
    if link['delay']:
        across = (-run[1], run[0])
        for g in (-3.0, 3.0):
            at = (mid[0] + g * run[0], mid[1] + g * run[1])
            ends = [near((at[0] - 6 * k * across[0], at[1] - 6 * k * across[1])) for k in (1, -1)]
            prims.append(s.line(ends[0], ends[1], BAR_INK, 2))
            points += ends
        if c.squash_text(link['delay']) != 'delay':
            rows = s.wrap(link['delay'], 110.0, SMALL)
            x, high = c.half_up(mid[0] + 14 * side[0]), SMALL_LINE * len(rows)
            anchor = 'middle' if abs(side[0]) < 0.35 else 'start' if side[0] > 0 else 'end'
            y = c.half_up(mid[1] - 12 - high if side[1] < -0.35 else mid[1] + 12 if side[1] > 0.35 else mid[1] - high / 2)
            wide = max(s.estimate(row, SMALL) for row in rows)
            prims += [s.label(row, x, y + 9 + SMALL_LINE * j, SMALL, **{'text-anchor': anchor}) for j, row in enumerate(rows)]
            left = x - wide / 2 if anchor == 'middle' else x if anchor == 'start' else x - wide
            points += [(left, y), (left + wide, y + high)]
    return s.item(link['key'], c.extent(points), prims, 'relations')


def _marker_place(loop: Mapping[str, Any], boxes: Sequence[Mapping[str, Any]], middle: c.Point, placed: Sequence[c.Point]) -> c.Point:
    """Section 10: beyond the box for a loop of one link, else the mean of the variables, moved towards the centre of the circle until it is clear."""
    own = [boxes[i] for i in loop['path']]
    if len(own) == 1:
        at, out = own[0]['centre'], own[0]['out']
        edge = c.edge_point(at, own[0]['width'], own[0]['height'], (at[0] + out[0], at[1] + out[1]))
        return c.half_up(edge[0] + MARK_SELF * out[0]), c.half_up(edge[1] + MARK_SELF * out[1])
    mean = (sum(b['centre'][0] for b in own) / len(own), sum(b['centre'][1] for b in own) / len(own))
    toward = c.unit(mean, middle)                                           # the steps go on beyond the centre of the circle

    def clear(p: c.Point) -> bool:
        if any(abs(p[0] - b['centre'][0]) < b['width'] / 2 + MARK_CLEAR and abs(p[1] - b['centre'][1]) < b['height'] / 2 + MARK_CLEAR for b in boxes):
            return False                                                    # a box is kept clear by the same distance at its corners as at its sides
        return all(math.hypot(p[0] - q[0], p[1] - q[1]) >= 2 * MARK_CLEAR for q in placed)
    place = mean
    for step in range(MARK_STEPS + 1):
        place = (mean[0] + toward[0] * MARK_STEP * step, mean[1] + toward[1] * MARK_STEP * step)
        if clear(place):
            break
    return c.half_up(place[0]), c.half_up(place[1])


def _marker(loop: Mapping[str, Any], at: c.Point, boxes: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    x, y = at
    colour = COLOUR[loop['kind']]
    ring = [boxes[i]['centre'] for i in loop['path']]
    clock = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(ring, ring[1:] + ring[:1])) >= 0
    a0, a1 = math.radians(ARC_START), math.radians(ARC_START + (ARC_SPAN if clock else -ARC_SPAN))
    start = (c.half_up(x + ARC_R * jsmath.cos(a0)), c.half_up(y + ARC_R * jsmath.sin(a0)))
    end = (c.half_up(x + ARC_R * jsmath.cos(a1)), c.half_up(y + ARC_R * jsmath.sin(a1)))
    along = (-jsmath.sin(a1), jsmath.cos(a1)) if clock else (jsmath.sin(a1), -jsmath.cos(a1))
    arc = 'M%s,%sA20,20 0 1 %d %s,%s' % (s._n(start[0]), s._n(start[1]), 1 if clock else 0, s._n(end[0]), s._n(end[1]))
    return s.item('view', (x - MARK_BOX, y - MARK_BOX, 2 * MARK_BOX, 2 * MARK_BOX), [
        s.oval(x - MARK_R, y - MARK_R, 2 * MARK_R, 2 * MARK_R, '#ffffff', colour, 1.5), s.label(loop['name'], x, y + 4, SMALL, **{'text-anchor': 'middle',
                'font-weight': 700}),
        s.path(arc, 'none', colour, 1.5), c.arrow_head(end, along, 7.0, 3.5, colour)])


def _table(result: Mapping[str, Any], left: float, top: float, width: float) -> tuple[dict[str, Any], float]:
    path_w = width - LOOP_W - KIND_W - COUNT_W
    spans = [(left, LOOP_W), (left + LOOP_W, path_w), (left + LOOP_W + path_w, KIND_W), (left + width - COUNT_W, COUNT_W)]
    prims: list[dict[str, Any]] = []

    def row(y: float, height: float, cells: Sequence[Sequence[str]], fill: str, size: float, head: bool) -> None:
        for i, (rows, (x, w)) in enumerate(zip(cells, spans)):
            prims.append(s.rounded(x, y, w, height, fill, c.RULE, 4, 1))
            extra: dict[str, Any] = {'font-weight': 700} if head or i == 0 else {}
            if i == 3:
                extra['text-anchor'] = 'end'
            for j, text in enumerate(rows):
                base = y + 5 + size + TITLE_LINE * j if i == 1 and not head else y + height / 2 + size / 3
                prims.append(s.label(text, x + w - 6 if i == 3 else x + 6, base, size, **extra))
    row(top, ROW, [['Loop'], ['Path'], ['Kind'], ['Negative links']], c.PALE, SMALL, True)
    y = top + ROW
    for loop in result['loops']:
        names = [result['variables'][i]['title'] for i in loop['path'] + loop['path'][:1]]
        rows = s.wrap(' to '.join(names), path_w - 12, TITLE)
        height = max(ROW, TITLE_LINE * len(rows) + 13)
        row(y, height, [[loop['name']], rows, [loop['kind']], [str(loop['negative'])]], '#ffffff', TITLE, False)
        y += height
    return s.item('view', (left, top, width, y - top), prims), y


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    objects = [e for e in elements if e.role == 'object']
    setting = lambda record: s.metadata(record, 'x_causal')
    links_in = []
    for r in relations:
        if r.role == 'assoc':
            a, z = c.ends_of(r)
            links_in.append({'key': r.id, 'from': a, 'to': z, **{n: setting(r).get(n) for n in ('kind', 'polarity', 'delay', 'note')}})
    result = analyse([{'key': o.id, 'title': c.written_title(o), 'kind': setting(o).get('kind'), 'note': setting(o).get('note'), 'members': member_ids(o)}
                      for o in objects], links_in)
    c.report(result['issues'], view, diagnostics)
    variables = result['variables']
    if not variables:
        return c.grid_notes(view, elements), None
    # the boxes on the circle (sections 4 and 5)
    boxes: list[dict[str, Any]] = []
    for v in variables:
        word = c.widest_word(v['title'], TITLE)
        width = BOX_W if word <= BOX_W - BOX_PAD else math.ceil(word + BOX_PAD)
        rows = s.wrap(v['title'], width - BOX_PAD, TITLE)
        boxes.append({'width': width, 'height': max(BOX_MIN, BOX_PAD + TITLE_LINE * len(rows)), 'rows': rows})
    n = len(boxes)
    wide, tall = max(b['width'] for b in boxes), max(b['height'] for b in boxes)
    radius = 0.0 if n == 1 else max(RADIUS_MIN, math.ceil((math.hypot(wide, tall) + 40) / (2 * jsmath.sin(math.pi / n))))
    margin = MARGIN_SELF if any(link['from'] == link['to'] for link in result['links']) else MARGIN
    middle = (margin + radius + wide / 2, margin + radius + tall / 2)
    content: list[dict[str, Any]] = []
    for i, (v, b) in enumerate(zip(variables, boxes)):
        angle = -math.pi / 2 + 2 * math.pi * i / n
        x, y = c.half_up(middle[0] + radius * jsmath.cos(angle)), c.half_up(middle[1] + radius * jsmath.sin(angle))
        b.update(centre=(x, y), out=c.unit(middle, (x, y)) if n > 1 else (0.0, -1.0))
        bx, by, first = x - b['width'] / 2, y - b['height'] / 2, y - TITLE_LINE * len(b['rows']) / 2 + TITLE - 1
        content.append(s.item(v['key'], (bx, by, b['width'], b['height']), [s.rounded(bx, by, b['width'], b['height'], '#ffffff', c.SLATE, 8, 1.5)]
                              + [s.label(row, x, first + TITLE_LINE * j, TITLE, **{'text-anchor': 'middle', 'font-weight': 600})
                                 for j, row in enumerate(b['rows'])]))
    content += [_link(link, boxes, middle) for link in result['links']]
    placed: list[c.Point] = []
    for loop in result['loops'][:MAX_MARKERS]:
        placed.append(_marker_place(loop, boxes, middle, placed))
        content.append(_marker(loop, placed[-1], boxes))
    # the table and what stands under it (section 11)
    right = max(i['bounds']['x'] + i['bounds']['width'] for i in content)
    left, y = 32.0, max(i['bounds']['y'] + i['bounds']['height'] for i in content) + 40
    width = max(TABLE_MIN, right - left)
    content.append(s.item('view', (left, y, s.estimate('Loops', 14) + 4, 18.0), [s.label('Loops', left, y + 14, 14, **{'font-weight': 700})]))
    y += 26
    if result['loops']:
        table, y = _table(result, left, y, width)
        content.append(table)
    else:
        content.append(s.item('view', (left, y, s.estimate('no loops', TITLE) + 4, 18.0), [s.label('no loops', left, y + 14, TITLE, opacity=0.75)]))
        y += 24
    if result['more']:
        text = 'more loops exist than are listed (limit %d)' % MAX_LOOPS
        content.append(s.item('view', (left, y + 4, s.estimate(text, TITLE) + 4, 20.0), [s.label(text, left, y + 19, TITLE, **{'font-weight': 600})]))
        y += 28
    rows = c.wrapped(remarks(result), width, SMALL)
    if rows:
        content.append(c.line_block(rows, left, y + 16, width, opacity=0.85))
        y += 16 + SMALL_LINE * len(rows) + 4
    content.append(c.caption_strip(caption(result), left, y + 24, exact=True))
    return content + c.moved_notes(view, elements, max(right, left + width) + 24, margin), None
