##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The IEC 61131-3 types: ladder logic (``ladder.basic@1``) and function block diagrams (``fbd.basic@1``).

Ladder: the two power rails, one rung for each group of elements joined by ``ladder.series`` or ``fbd.wire`` (a region with members is a rung as well), in the
order declared; contacts stand in columns by the longest way from the left rail, branches one under the other, and the coil, jump or return at the right rail.
The standard says "one data block per rung", but a text of this form has no such block: a group of joined elements is how Studio reads it. A rung element
without connectors has a rung of its own. Function blocks: inputs on the left, outputs on the right, with the pin's name, its type and a circle for a negated
pin. A pin is a ``core::Port`` member; its ``content.direction`` gives its side, else the end of the wires that use it, else the left.

Studio's own sizes, as the standard states none: contact and coil 84 by 32, jump, return and label 112 by 36, 56 between columns, 44 between branches, 52
between rungs, 40 to the left rail; a block is 150 wide or more, its name band 30 and a pin 24 high."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import fonts, parse
from . import graph_support as s

LADDER = 'ladder.basic@1'
OUTPUTS = ('ladder.coil', 'ladder.jump', 'ladder.return')
WIRES = ('ladder.series', 'fbd.wire')
HEAD, PIN = 30.0, 24.0
COLUMN, BRANCH, RUNG, LEAD = 56.0, 44.0, 52.0, 40.0


# ---- pins ---------------------------------------------------------------------------------------------------------------------------------------------------

def pins(record: parse.Record, records: Mapping[str, parse.Record], used: Mapping[str, str]) -> dict[str, tuple[str, float, parse.Record]]:
    """The side of a block every pin is on, its distance from the top, and the pin. ``used`` is the end (``input`` or ``output``) the wires give a pin."""
    rows = {'west': 0, 'east': 0}
    out = {}
    for pin in s.members(record, records, 'core::Port'):
        way = s.path(pin.props, 'content', 'direction') or used.get(pin.id)
        side = 'east' if way == 'output' else 'west'
        out[pin.id] = (side, HEAD + PIN * (rows[side] + 0.5), pin)
        rows[side] += 1
    return out


def usage(relations: Sequence[parse.Record]) -> dict[str, str]:
    out: dict[str, str] = {}
    for r in relations:
        source, target = s.end_members(r)
        if source:
            out.setdefault(source, 'output')
        if target:
            out.setdefault(target, 'input')
    return out


def _caption(pin: parse.Record) -> str:
    kind = s.meta(pin, 'x_fbd').get('type')
    return s.title(pin) + (' : %s' % kind if kind else '')


def block_size(found: Mapping[str, tuple[str, float, parse.Record]], heading: str) -> tuple[float, float]:
    wide = {side: max([0.0, *(fonts.text_width(_caption(p), 'sans', 11) for at, _y, p in found.values() if at == side)]) for side in ('west', 'east')}
    rows = max([1, *(sum(1 for at, _y, _p in found.values() if at == side) for side in ('west', 'east'))])
    return min(360.0, max(150.0, wide['west'] + wide['east'] + 44, fonts.text_width(heading, 'sans', 14, 600) + 24)), HEAD + PIN * rows + 8


# ---- elements -----------------------------------------------------------------------------------------------------------------------------------------------

def size(record: parse.Record, spec: Any, view: parse.Record) -> tuple[float, float] | None:
    if record.role in ('ladder.contact', 'ladder.coil'):
        return 84.0, 32.0
    if record.role in ('ladder.jump', 'ladder.return', 'ladder.label'):
        return 112.0, 36.0
    if record.role == 'fbd.variable':
        return max(110.0, min(220.0, fonts.text_width(spec.title, 'sans', 14, 600) + 28)), 36.0
    if record.role == 'fbd.block':
        return 150.0, 62.0
    return s.card_size(record, spec)


def element(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, view: parse.Record) -> dict[str, Any] | None:
    ink, role, cx, cy = s.ink_of(spec), record.role, w / 2, h / 2
    above = [s.label(s.cut(spec.title, w + COLUMN - 8, 12, 600), cx, -6, 12, anchor='middle', weight=600)]
    if role == 'ladder.contact':
        prims = [s.line([(0, cy), (cx - 9, cy)], ink, 2), s.line([(cx - 9, 2), (cx - 9, h - 2)], ink, 2.4), s.line([(cx + 9, 2), (cx + 9, h - 2)], ink, 2.4),
                 s.line([(cx + 9, cy), (w, cy)], ink, 2),
                 *([s.line([(cx - 14, h - 2), (cx + 14, 2)], ink, 2)] if s.meta(record, 'x_contact').get('form') == 'nc' else []), *above]
    elif role == 'ladder.coil':
        mode = s.meta(record, 'x_coil').get('mode') or 'normal'
        arcs = 'M%s,2Q%s,%s %s,%sM%s,2Q%s,%s %s,%s' % tuple(s.n(v) for v in (cx - 7, cx - 23, cy, cx - 7, h - 2, cx + 7, cx + 23, cy, cx + 7, h - 2))
        inside = {'set': [s.label('S', cx, cy + 5, 14, anchor='middle', weight=700)], 'reset': [s.label('R', cx, cy + 5, 14, anchor='middle', weight=700)],
                  'negated': [s.line([(cx - 8, h - 5), (cx + 8, 5)], ink, 2)]}.get(mode, [])
        prims = [s.line([(0, cy), (cx - 15, cy)], ink, 2), {'kind': 'path', 'd': arcs, 'paint': s.paint(None, ink, 2.4)},
                 s.line([(cx + 15, cy), (w, cy)], ink, 2), *inside, *above]
    elif role == 'ladder.jump':
        prims = [s.rect(0.0, 0.0, w, h, spec.fill, ink), s.line([(8, cy - 6), (14, cy), (8, cy + 6)], ink, 1.8),
                 s.line([(15, cy - 6), (21, cy), (15, cy + 6)], ink, 1.8),
                 *s.name(spec, cx + 11, cy, w - 32, h - 6)]
    elif role == 'ladder.return':
        prims = [s.rounded(0.0, 0.0, w, h, 18, spec.fill, ink), s.line([(8, cy), (14, cy - 5), (14, cy + 5)], ink, 1.2, fill_colour=ink, closed=True),
                 *s.name(spec, cx + 7, cy, w - 34, h - 6)]
    elif role == 'ladder.label':
        prims = [s.line([(0, 0), (w - 14, 0), (w, cy), (w - 14, h), (0, h)], ink, fill_colour=spec.fill, closed=True), *s.name(spec, cx - 6, cy, w - 24, h - 6)]
    elif role == 'fbd.block':
        prims = [s.rect(0.0, 0.0, w, h, spec.fill, ink, 1.6), s.line([(0, HEAD - 4), (w, HEAD - 4)], ink, 1),
                 *s.name(spec, cx, (HEAD - 4) / 2, w - 16, HEAD - 6)]
    elif role == 'fbd.variable':
        prims = [s.rect(0.0, 0.0, w, h, spec.fill, ink), *s.name(spec, cx, cy, w - 16, h - 6)]
    else:
        return None
    return s.item(record, spec, x, y, w, h, prims)


# ---- the rungs ----------------------------------------------------------------------------------------------------------------------------------------------

def rungs(elements: Sequence[parse.Record], relations: Sequence[parse.Record], view: parse.Record) -> list[list[str]]:
    """The elements of every rung, rungs and elements in the order declared."""
    order = [r.id for r in elements]
    root = {i: i for i in order}

    def find(i: str) -> str:
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    sets = [[m for m in s.references(g.get('members')) if m in root] for g in s.listed(view.props.get('regions')) if isinstance(g, Mapping)]
    for group in [*sets, *(r.endpoints[:2] for r in s.linked(relations, root) if r.role in WIRES)]:
        for other in group[1:]:
            root[find(other)] = find(group[0])
    found: dict[str, list[str]] = {}
    for i in order:
        found.setdefault(find(i), []).append(i)
    return list(found.values())


def _columns(ids: Sequence[str], links: Sequence[tuple[str, str]]) -> dict[str, int]:
    """The column of every element of a rung: the longest way from the left rail (a way that comes back is not followed)."""
    column = {i: 0 for i in ids}
    waiting = {i: 0 for i in ids}
    after: dict[str, list[str]] = {i: [] for i in ids}
    for a, b in links:
        after[a].append(b)
        waiting[b] += 1
    queue = [i for i in ids if not waiting[i]]
    for i in queue:
        for b in after[i]:
            column[b] = max(column[b], column[i] + 1)
            waiting[b] -= 1
            if not waiting[b]:
                queue.append(b)
    return column


def _ladder(elements: Sequence[parse.Record], relations: Sequence[parse.Record], sizes: Mapping[str, tuple[float, float]], view: parse.Record,
            line_at: Mapping[str, float]) -> dict[str, s.Box]:
    """The place of every element on its rung. ``line_at`` is the height of the power line within an element (half its height for a contact)."""
    role = {r.id: r.role for r in elements}
    links = [(r.endpoints[0], r.endpoints[1]) for r in s.linked(relations, sizes) if r.role in WIRES and r.endpoints[0] != r.endpoints[1]]
    of_rung = rungs(elements, relations, view)
    home = {i: k for k, rung in enumerate(of_rung) for i in rung}
    by_rung: list[list[tuple[str, str]]] = [[] for _ in of_rung]
    for a, b in links:
        by_rung[home[a]].append((a, b))
    columns = [_columns(rung, by_rung[k]) for k, rung in enumerate(of_rung)]
    width: dict[int, float] = {}
    for rung, column in zip(of_rung, columns):
        for i in rung:
            if role[i] not in OUTPUTS:
                width[column[i]] = max(width.get(column[i], 0.0), sizes[i][0])
    left = {}
    x = LEAD
    for c in range(max(width, default=-1) + 1):
        left[c] = x
        x += width.get(c, 0.0) + COLUMN
    wide = max((sizes[i][0] for i in sizes if role.get(i) in OUTPUTS), default=0.0)
    boxes: dict[str, s.Box] = {}
    top = 64.0
    for rung, column, own in zip(of_rung, columns, by_rung):
        before: dict[str, list[str]] = {}
        for a, b in own:
            before.setdefault(b, []).append(a)
        row: dict[str, int] = {}
        taken: dict[int, set[int]] = {}
        for i in sorted(rung, key=lambda i: column[i]):                         # an element stands on the row of what feeds it, or on the next free one
            c = -1 if role[i] in OUTPUTS else column[i]
            wanted = min((row[p] for p in before.get(i, ()) if p in row), default=0)
            busy = taken.setdefault(c, set())
            while wanted in busy:
                wanted += 1
            busy.add(wanted)
            row[i] = wanted
        over: dict[int, float] = {}
        under: dict[int, float] = {}
        for i in rung:
            over[row[i]] = max(over.get(row[i], 0.0), line_at[i])
            under[row[i]] = max(under.get(row[i], 0.0), sizes[i][1] - line_at[i])
        y = top
        axis = {}
        for k in sorted(over):
            axis[k] = y + over[k]
            y = axis[k] + under[k] + BRANCH
        for i in rung:
            w, h = sizes[i]
            at = x + wide - w if role[i] in OUTPUTS else left[column[i]]
            boxes[i] = (at, axis[row[i]] - line_at[i], w, h)
        top = y - BRANCH + RUNG
    return boxes


def _corners(a: s.Box, b: s.Box, leaves: tuple[str, float], enters: tuple[str, float]) -> list[tuple[float, float]] | None:
    """The corners of a wire of a rung: branches leave and join half way between two columns. None when the wire does not run from left to right."""
    start = (a[0] + (a[2] if leaves[0] == 'east' else 0), a[1] + a[3] * leaves[1])
    stop = (b[0] + (b[2] if enters[0] == 'east' else 0), b[1] + b[3] * enters[1])
    if leaves[0] != 'east' or enters[0] != 'west' or start[0] >= stop[0]:
        return None
    turn = start[0] + COLUMN / 2 if start[1] < stop[1] else stop[0] - COLUMN / 2
    return [] if abs(start[1] - stop[1]) < 0.5 else [(turn, start[1]), (turn, stop[1])]


def _pin_height(found: Mapping[str, tuple[str, float, parse.Record]], member: str | None) -> float | None:
    return found[member][1] if member in found else None


def plan(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
         document: Mapping[str, Any] | None = None, diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = s.start(elements, relations, appearance)
    s.captions(relations, out)
    records, used = s.by_id(document), usage(relations)
    found = {r.id: pins(r, records, used) for r in elements if r.role in ('fbd.block', 'fbd.variable')}
    for r in elements:
        if r.role == 'fbd.block' and found[r.id]:
            w, h = block_size(found[r.id], s.title(r))
            s.fill(out, r.id, {'size': {'width': w, 'height': h}}, r.props)
    sizes = s.measure(elements, out, view, document, size)
    wires = s.linked(relations, sizes)
    ladder = s.profile_of(view) == LADDER
    if ladder:
        line_at = {i: h / 2 for i, (_w, h) in sizes.items()}
        for r in wires:                                                          # the power line of a block is at the first pin the rung uses
            for at, member in zip(r.endpoints, s.end_members(r)):
                height = _pin_height(found.get(at, {}), member)
                if height is not None:
                    line_at[at] = min(height, line_at[at])
        boxes = _ladder(elements, relations, sizes, view, line_at) if s.path(view.props, 'layout', 'algorithm') in (None, 'auto',
                'ladder') else s.place(elements, relations, out, view, sizes)
    else:
        boxes = s.place(elements, relations, out, view, sizes)
    boxes = {i: (*(s.written_place(out, i) or box[:2]), *box[2:]) for i, box in boxes.items()}
    for r in wires:
        ends = []
        for at, member, usual in zip(r.endpoints, s.end_members(r), ('east', 'west')):
            pin = found.get(at, {}).get(member)
            h = sizes[at][1]
            ends.append((pin[0], pin[1] / h) if pin else (usual, 0.5))
        s.join(out, r.id, *ends)
        if ladder and s.path(out.get(r.id), 'route', 'via') is None:
            corners = _corners(boxes[r.endpoints[0]], boxes[r.endpoints[1]], *ends)
            if corners is not None:
                s.fill(out, r.id, {'route': {'routing': 'straight', **({'via': {'items': [{'x': x, 'y': y} for x, y in corners]}} if corners else {})}})
    s.settle(out, boxes)
    return out


def finish(nodes: Sequence[Any], relations: Sequence[parse.Record], document: Mapping[str, Any], view: parse.Record) -> list[dict[str, Any]]:
    """The pins of the blocks, and for a ladder the rails, the leads to them and the numbers of the rungs."""
    records, used, at = s.by_id(document), usage(relations), {n.id: n for n in nodes}
    out = []
    for node in nodes:
        if node.role not in ('fbd.block', 'fbd.variable') or node.id not in records:
            continue
        ink, prims = '#1f2933', []
        x, y, w, _h = node.box
        for side, height, pin in pins(records[node.id], records, used).values():
            west, py = side == 'west', y + height
            edge = x if west else x + w
            if node.role == 'fbd.block':
                prims.append(s.label(s.cut(_caption(pin), w / 2 - 12 if len(_caption(pin)) > 14 else w - 24, 11), edge + (12 if west else -12), py + 4, 11,
                                     anchor='start' if west else 'end'))
            if s.meta(pin, 'x_fbd').get('negated') is True:
                prims.append(s.disc(edge + (5 if west else -5), py, 4.5, '#ffffff', ink, 1.3))
        if prims:
            out.append(s.overlay(node.id, node.box, prims))
    if s.profile_of(view) != LADDER or not nodes:
        return out
    left = min(n.box[0] for n in nodes) - LEAD
    right = max(n.box[0] + n.box[2] for n in nodes) + (0 if any(n.role in OUTPUTS for n in nodes) else LEAD)
    top, bottom = min(n.box[1] for n in nodes) - 26, max(n.box[1] + n.box[3] for n in nodes) + 20
    ink, chosen = '#1f2933', [records[n.id] for n in nodes if n.id in records]
    prims = [s.line([(x, top), (x, bottom)], ink, 3) for x in (left, right)]
    joined = [r for r in s.linked(relations, at) if r.role in WIRES]
    use = {u['target']: u['props'] for u in view.uses}
    for r in joined:                                                             # a branch is joined to its rung where the lines meet
        if s.path(use.get(r.id), 'route') is None:
            ends = []
            for i, member, usual in zip(r.endpoints, s.end_members(r), ('east', 'west')):
                pin = pins(records[i], records, used).get(member) if member and i in records and at[i].role == 'fbd.block' else None
                ends.append((pin[0], pin[1] / at[i].box[3]) if pin else (usual, 0.5))
            corners = _corners(at[r.endpoints[0]].box, at[r.endpoints[1]].box, *ends)
            if corners:
                (x, y0), (_x, y1) = corners
                meets = y0 if y0 < y1 else y1
                prims += [s.line([(x, meets), (x, meets + 10)], '#006D77', 3.6), s.disc(x, meets, 4, '#006D77', '#006D77', 1)]
    fed, feeds = {r.endpoints[1] for r in joined}, {r.endpoints[0] for r in joined}
    count = 0
    for rung in rungs(chosen, relations, view):
        if all(at[i].role not in (*OUTPUTS, 'ladder.contact', 'fbd.block') for i in rung):
            continue
        count += 1
        first = min((at[i].box for i in rung), key=lambda b: b[1])
        prims.append(s.label(str(count), left - 10, first[1] + first[3] / 2 + 4, 12, anchor='end', colour=s.SMALL_INK, weight=600))
        for i in rung:
            x, y, w, h = at[i].box
            if i not in fed and at[i].role in ('ladder.contact', *OUTPUTS):
                prims.append(s.line([(left, y + h / 2), (x, y + h / 2)], '#006D77', 3.6))
            if i not in feeds and at[i].role in ('ladder.contact', *OUTPUTS) and x + w < right:
                prims.append(s.line([(x + w, y + h / 2), (right, y + h / 2)], '#006D77', 3.6))
    out.append(s.overlay('view', (left - 30, top, right - left + 32, bottom - top), prims, 'frames'))
    return out
