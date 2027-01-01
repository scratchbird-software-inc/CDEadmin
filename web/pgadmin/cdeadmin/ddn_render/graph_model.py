##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Models and plans: ``idef0.basic@1``, ``petri.basic@1``, ``orm.basic@1``, ``vsm.basic@1``, ``pert.cpm@1``, ``network.basic@1``, ``archimate.basic@1`` and
``requirements.basic@1``.

* IDEF0: boxes down a diagonal with their node number; an arrow joins the side its port names (input left, control top, output right, mechanism below); a port
  nothing is connected to has a short arrow of its own; brackets mark a tunnelled end.
* Petri nets: tokens as dots (a number from six on), bars for transitions, the weight of an arc when it is not 1.
* ORM: one box for each role of a fact type, the uniqueness bar over it, the mandatory dot at its line, value lists, objectified and derived facts.
* Value stream: the data of a process, and the time line under the map with its totals.
* PERT: earliest and latest times, slack and the critical path, computed here by the rule of the profile.
* Network: a bus is a long line with what is attached to it above and below.
* ArchiMate: one band for each layer, business at the top. Requirements: identifier, state and owner, name, text and acceptance.

Studio's own sizes, as the standard states none: IDEF0 box 200 by 100 and 72 by 64 between boxes, place 48, transition 14 by 64, role box 36 by 26, entity
type 130 by 56, process 150 by 56 with rows of 20, inventory 76 by 66, PERT task 204 by 100, bus 8 thick, server and switch 210 by 76, 62 between bus and
device, ArchiMate element 190 by 72 (actor 96 by 104), requirement 230 wide. A transition stands upright when the net runs across; the shape table gives the
lying bar, which is used when the net runs down."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import attachment, fonts, parse
from . import graph_support as s
from . import graph_view
from .graph_view import wrap

SIDES = {'input': 'west', 'control': 'north', 'output': 'east', 'mechanism': 'south'}
ROLE_W, ROLE_H = 36.0, 26.0
LAYERS = ('business', 'application', 'technology')


def _down(view: parse.Record) -> bool:
    return s.direction(view) in ('down', 'up')


def _facts(record: parse.Record) -> int:
    return max(1, len(s.references(record.props.get('members'))))


def _words(value: Any) -> str:
    """A property that is a text or a reference: the text, else the identifier of what is named."""
    return value if isinstance(value, str) else (s.reference(value) or '') if isinstance(value, Mapping) else ''


def _requirement(record: parse.Record) -> list[str]:
    """The text of a requirement and what it is accepted by, in lines."""
    if record.role != 'req.requirement':
        return []
    accepted = _words(s.meta(record, 'x_requirement').get('acceptance'))
    texts = [str(record.props.get('description') or ''), 'Acceptance: %s' % accepted if accepted else '']
    return [line for text in texts if text for line in wrap(text, 210, 12)]


def _process_rows(record: parse.Record) -> list[str]:
    data = s.meta(record, 'x_vsm')
    unit = str(data.get('unit') or '')
    return [('%s %s %s' % (k.upper(), s.shown(v), unit)).strip() for k in ('va', 'nva') if (v := s.number(data.get(k))) is not None]


def size(record: parse.Record, spec: Any, view: parse.Record) -> tuple[float, float] | None:
    role = record.role
    if role == 'idef0.activity':
        return 200.0, 100.0
    if role == 'petri.place':
        return 48.0, 48.0
    if role == 'petri.transition':
        return (64.0, 14.0) if _down(view) else (14.0, 64.0)
    if role in ('orm.entitytype', 'orm.valuetype'):
        return max(130.0, min(220.0, fonts.text_width(spec.title, 'sans', 15, 600) + 40)), 56.0
    if role == 'orm.facttype':
        return ROLE_W * _facts(record), ROLE_H
    if role == 'vsm.inventory':
        return 76.0, 66.0
    if role == 'vsm.kaizen':
        return 130.0, 96.0
    if role == 'vsm.operator':
        return 110.0, 96.0
    if role.startswith('vsm.'):
        return 150.0, 56.0 + (6 + 20 * len(_process_rows(record)) if _process_rows(record) else 0)
    if role == 'analysis.task':
        return 204.0, 100.0
    if role == 'network.bus':
        return 420.0, 8.0
    if role in ('network.server', 'network.switch'):
        return 210.0, 76.0
    if role == 'archi.business_actor':
        return 96.0, 104.0
    if role.startswith('archi.'):
        return 190.0, 72.0
    if role.startswith('req.'):
        rows = _requirement(record)
        return 230.0, 66.0 + 18 * max(0, len(wrap(spec.title, 210, 15)) - 1) + (8 + 16 * len(rows) if rows else 0)
    return s.card_size(record, spec)


# ---- elements
# -------------------------------------------------------------------------------------------------------------------------------------------------

def _tokens(count: int, cx: float, cy: float, ink: str) -> list[dict[str, Any]]:
    spots = {1: ((0, 0),), 2: ((-6, 0), (6, 0)), 3: ((0, -7), (-7, 5), (7, 5)), 4: ((-6, -6), (6, -6), (-6, 6), (6, 6)),
             5: ((-8, -8), (8, -8), (0, 0), (-8, 8), (8, 8))}.get(count)
    if spots:
        return [s.disc(cx + x, cy + y, 3.8, ink, ink, 1) for x, y in spots]
    return [s.label(str(count), cx, cy + 5, 15, anchor='middle', weight=600)] if count > 0 else []


def _fact(record: parse.Record, spec: Any, w: float, h: float, ink: str) -> list[dict[str, Any]]:
    wide = w / _facts(record)
    prims = [s.rect(wide * k, 0.0, wide, h, spec.fill, ink, 1.5) for k in range(_facts(record))]
    nested = s.meta(record, 'x_objectified').get('name')
    lines = s.few(spec.title, 190, 12)
    prims += [s.label(t, w / 2, h + (24 if nested else 15) + 14 * k, 12, anchor='middle') for k, t in enumerate(lines)]
    if nested:
        prims += [s.rounded(-12.0, -12.0, w + 24, h + 24, 10, None, ink, 1.5), s.label('“%s”' % nested, w / 2, -18, 12, anchor='middle', weight=600)]
    rule = s.meta(record, 'x_derive').get('text')
    if rule:
        prims.append(s.label(s.cut('* ' + str(rule), 240, 11), w / 2, h + (26 if nested else 17) + 14 * len(lines), 11, anchor='middle', colour=s.SMALL_INK))
    return prims


def element(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, view: parse.Record) -> dict[str, Any] | None:
    role, ink = record.role, s.ink_of(spec)
    if spec.table is not None and role != 'orm.facttype':
        return None
    if role == 'idef0.activity':
        node = str(s.meta(record, 'x_idef0').get('node') or '')
        prims = [s.rect(0.0, 0.0, w, h, spec.fill, ink, 1.8), *s.name(spec, w / 2, h / 2 - 4, w - 24, h - 36),
                 s.label(node, w - 7, h - 7, 12, anchor='end', weight=600)]
    elif role == 'petri.place':
        prims = [s.oval(0.0, 0.0, w, h, spec.fill, ink, 1.8), *_tokens(int(s.number(s.meta(record, 'x_petri').get('tokens')) or 0), w / 2, h / 2, ink),
                 *s.name_under(spec, w, h)]
    elif role == 'petri.transition':
        prims = [s.rect(0.0, 0.0, w, h, ink, ink, 1), *s.name_under(spec, w, h)]
    elif role in ('orm.entitytype', 'orm.valuetype'):
        prims = [s.oval(0.0, 0.0, w, h, spec.fill, ink, 1.6, '6 4' if role == 'orm.valuetype' else ''), *s.name(spec, w / 2, h / 2, w - 24, h - 12)]
        values = [str(v) for v in s.listed(s.meta(record, 'x_values').get('values'))]
        if values:
            prims.append(s.label(s.cut('{%s}' % ', '.join(values), 220, 12), w / 2, h + 16, 12, anchor='middle', colour=s.SMALL_INK))
    elif role == 'orm.facttype':
        prims = _fact(record, spec, w, h, ink)
    elif role == 'vsm.process':
        rows = _process_rows(record)
        body = h - (6 + 20 * len(rows) if rows else 0)
        prims = [s.rect(0.0, 0.0, w, h, spec.fill, ink, 1.6), *s.name(spec, w / 2, body / 2, w - 16, body - 8)]
        for k, text in enumerate(rows):
            at = body + 3 + 20 * k
            prims += [s.line([(0, at), (w, at)], ink, 1), s.label(s.cut(text, w - 16, 12), 8, at + 14.5, 12)]
    elif role == 'vsm.inventory':
        prims = [s.line([(w / 2, 0), (w, h), (0, h)], ink, 1.6, fill_colour=spec.fill, closed=True),
                 s.label('I', w / 2, h * .72, 18, anchor='middle', weight=700), *s.name_under(spec, w, h)]
    elif role == 'vsm.supermarket':
        prims = [s.line([(w, 0), (0, 0), (0, h), (w, h)], ink, 1.8), s.line([(0, h / 3), (w, h / 3)], ink, 1.4),
                 s.line([(0, h * 2 / 3), (w, h * 2 / 3)], ink, 1.4), *s.name_under(spec, w, h)]
    elif role == 'vsm.customer':                                                  # the factory outline of an outside party
        prims = [s.line([(0, 14), (w / 3, 0), (w / 3, 14), (w * 2 / 3, 0), (w * 2 / 3, 14), (w, 0), (w, h), (0, h)], ink, 1.6, fill_colour=spec.fill,
                        closed=True),
                 *s.name(spec, w / 2, (h + 14) / 2, w - 16, h - 20)]
    elif role == 'analysis.task':
        prims = [s.rounded(0.0, 0.0, w, h, 6, spec.fill, ink, 1.6), s.line([(0, 28), (w, 28)], ink, 1), s.line([(0, h - 28), (w, h - 28)], ink, 1),
                 *[s.line([(w * k / 3, a), (w * k / 3, b)], ink, 1) for k in (1, 2) for a, b in ((0, 28), (h - 28, h))],
                 *s.name(spec, w / 2, h / 2, w - 16, h - 60)]
    elif role == 'network.bus':
        prims = [s.rounded(0.0, 0.0, w, h, min(4.0, h / 2), ink, ink, 1), s.label(spec.title, 4, -8, 13, weight=600)]
    elif role.startswith('archi.') and role != 'archi.business_actor':
        found = graph_view.element(record.id, role, spec, x, y, w, h)
        if found is None:
            return None
        outline = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]
        kind = role.split('.', 1)[1].split('_', 1)[1].replace('_', ' ')
        prims = [*outline, *s.name(spec, w / 2, h / 2 - 7, w - 32, h - 30), s.label(kind, w / 2, h - 10, 11, anchor='middle', colour=s.SMALL_INK)]
    elif role.startswith('req.'):
        required, rows = s.meta(record, 'x_requirement'), _requirement(record)
        found = graph_view.element(record.id, role, spec, x, y, w, h)
        if found is None:
            return None
        outline = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]
        left = 16 if role == 'req.implementation' else 10
        body = 8 + 16 * len(rows) if rows else 0
        prims = [*outline, s.label(s.cut(str(required.get('id') or ''), w * .35, 12, 600), left, 18, 12, weight=600),
                 s.label(s.cut(', '.join(t for k in ('state', 'owner') if (t := _words(required.get(k)))), w * .5, 11), w - 14, 18, 11, anchor='end',
                         colour=s.SMALL_INK), *s.name(spec, w / 2, 22 + (h - body - 22) / 2, w - 30, h - body - 26)]
        if rows:
            prims += [s.line([(0, h - body), (w, h - body)], ink, 1), *[s.label(t, left, h - body + 17 + 16 * k, 12) for k, t in enumerate(rows)]]
    elif role in ('network.server', 'network.switch'):
        return s.fitted(record, spec, x, y, w, h, across=w - 90)
    elif role == 'vsm.kaizen':
        return s.fitted(record, spec, x, y, w, h, across=w * .62, down=h * .5)
    elif role == 'vsm.control':
        return s.fitted(record, spec, x, y, w, h)
    else:
        return None
    return s.item(record, spec, x, y, w, h, prims)


# ---- IDEF0
# ------------------------------------------------------------------------------------------------------------------------------------------------------

def icom(record: parse.Record, records: Mapping[str, parse.Record]) -> dict[str, tuple[str, float]]:
    """The side of a box every port is on, and its place along it."""
    by_side: dict[str, list[str]] = {}
    for port in s.members(record, records, 'core::Port'):
        side = SIDES.get(str(s.meta(port, 'x_icom').get('type')))
        if side is None:
            side = 'east' if s.path(port.props, 'content', 'direction') == 'output' else 'west'
        by_side.setdefault(side, []).append(port.id)
    return {p: (side, (k + 1) / (len(ports) + 1)) for side, ports in by_side.items() for k, p in enumerate(ports)}


def _flow_ends(relation: parse.Record, sides: Mapping[str, Mapping[str, tuple[str, float]]]) -> tuple[tuple[str, float], tuple[str, float]]:
    a, b = s.end_members(relation)
    usual = (('south', 0.75), ('north', 0.75)) if relation.role == 'idef0.call' else (('east', 0.5), ('west', 0.5))
    return sides.get(relation.endpoints[0], {}).get(a, usual[0]), sides.get(relation.endpoints[1], {}).get(b, usual[1])


def _staircase(elements: Sequence[parse.Record], sizes: Mapping[str, tuple[float, float]]) -> dict[str, s.Box]:
    """The boxes of a diagram down its diagonal, in the order of their node numbers, then as declared; anything else in a row below."""
    boxes, x, y = {}, 110.0, 140.0
    steps = [r for r in elements if r.role == 'idef0.activity']
    for r in sorted(steps, key=lambda r: (len(str(s.meta(r, 'x_idef0').get('node') or '~~~~~~')), str(s.meta(r, 'x_idef0').get('node') or '~'))):
        w, h = sizes[r.id]
        boxes[r.id] = (x, y, w, h)
        x, y = x + w + 72, y + h + 64
    left = 110.0
    for r in elements:
        if r.id not in boxes:
            boxes[r.id] = (left, y + 40, *sizes[r.id])
            left += sizes[r.id][0] + 64
    return boxes


def _point(box: s.Box, end: tuple[str, float]) -> tuple[float, float]:
    return attachment.side_point(box, end[0], end[1])


AWAY = {'west': (-1.0, 0.0), 'east': (1.0, 0.0), 'north': (0.0, -1.0), 'south': (0.0, 1.0)}


def _arrows(nodes: Sequence[Any], relations: Sequence[parse.Record], records: Mapping[str, parse.Record], view: parse.Record) -> list[dict[str, Any]]:
    from . import relations as lines
    at = {n.id: n for n in nodes if n.role == 'idef0.activity' and n.id in records}
    sides = {i: icom(records[i], records) for i in at}
    use = {u['target']: u['props'] for u in view.uses}
    out, busy = [], set()
    look = lines.style('idef0.flow')
    for r in s.linked(relations, at):
        busy.update(m for m in s.end_members(r) if m)
        tunnel = s.meta(r, 'x_tunnel')
        for key, end, own, name in zip(('start', 'end'), _flow_ends(r, sides), r.endpoints, ('source', 'target')):
            if tunnel.get(key) is not True:
                continue
            written = s.path(use.get(r.id), 'route', name + '_side')
            if written:
                end = (written, s.number(s.path(use.get(r.id), 'route', name + '_fraction')) or 0.5)
            px, py = _point(at[own].box, end)
            dx, dy = AWAY[end[0]]
            cx, cy = px + dx * 14, py + dy * 14
            out.append(s.overlay(r.id, (cx - 12, cy - 12, 24, 24), [{'kind': 'path', 'd': 'M%s,%sQ%s,%s %s,%s' % tuple(s.n(v) for v in (
                cx + dy * k * 9 - dx * 7, cy + dx * k * 9 - dy * 7, cx + dy * k * 14, cy + dx * k * 14, cx + dy * k * 9 + dx * 7, cy + dx * k * 9 + dy * 7)),
                'paint': s.paint(None, look['stroke'], 2)} for k in (-1, 1)]))
    for i, found in sides.items():
        for port, end in found.items():
            if port in busy:
                continue
            (px, py), (dx, dy) = _point(at[i].box, end), AWAY[end[0]]
            reach = 46.0
            far = (px + dx * reach, py + dy * reach)
            tip, tail = (far, (px, py)) if end[0] == 'east' else ((px, py), far)
            words = s.title(records[port])
            wide = fonts.text_width(words, 'sans', 12)
            if dx:
                text = s.label(words, far[0] + dx * 6, far[1] + 4, 12, anchor='start' if dx > 0 else 'end')
                box = (min(px, far[0] + dx * (6 + wide)), py - 10, reach + 6 + wide, 20)
            else:
                text = s.label(words, px, far[1] + (-6 if dy < 0 else 15), 12, anchor='middle')
                box = (px - wide / 2, min(py, far[1] + dy * 18), wide, reach + 18)
            out.append(s.overlay(port, box,
                                 [s.line([tail, tip], look['stroke'], look['width']), *lines.mark_primitives('filled', tip, tail, look['stroke']), text],
                                 'relations'))
    return out


# ---- ORM
# ----------------------------------------------------------------------------------------------------------------------------------------------------------

def _role_end(box: s.Box, other: s.Box, k: int, count: int) -> tuple[str, float]:
    """Where the line of role ``k`` leaves its fact type: the free end of the row when the player lies beyond it, else above the role's own box."""
    middle = other[0] + other[2] / 2
    if k == 0 and middle < box[0]:
        return 'west', 0.5
    if k == count - 1 and middle > box[0] + box[2]:
        return 'east', 0.5
    return 'north', (k + 0.5) / count                                            # the name of the fact stands below


def _role_ends(relations: Sequence[parse.Record], records: Mapping[str, parse.Record], boxes: Mapping[str, s.Box]) -> dict[str, tuple[str, tuple[str, float]]]:
    out = {}
    for r in s.linked(relations, boxes):
        fact = records.get(r.endpoints[0])
        role = s.end_members(r)[0]
        row = s.references(fact.props.get('members')) if fact is not None and fact.role == 'orm.facttype' else []
        if r.role == 'orm.plays' and role in row:
            out[r.id] = (role, _role_end(boxes[fact.id], boxes[r.endpoints[1]], row.index(role), len(row)))
    return out


# ---- PERT
# ---------------------------------------------------------------------------------------------------------------------------------------------------------

def schedule(days: Mapping[str, float], links: Sequence[tuple[str, str]]) -> dict[str, tuple[float, float, float, float, float]] | None:
    """The rule of ``pert.cpm@1``: ES is the largest EF before a task, EF = ES + duration; LF is the smallest LS after it or the length of the plan, LS = LF
    - duration; the
    slack is LS - ES. Returns ES, EF, LS, LF and slack, or None when the tasks wait for each other in a circle."""
    after: dict[str, set[str]] = {i: set() for i in days}
    before: dict[str, set[str]] = {i: set() for i in days}
    for a, b in links:
        after[a].add(b)
        before[b].add(a)
    left = {i: len(before[i]) for i in days}
    order = [i for i in days if not left[i]]
    early: dict[str, tuple[float, float]] = {}
    for i in order:
        es = max((early[p][1] for p in before[i]), default=0.0)
        early[i] = (es, es + days[i])
        for b in after[i]:
            left[b] -= 1
            if not left[b]:
                order.append(b)
    if len(order) < len(days):
        return None
    end = max((ef for _es, ef in early.values()), default=0.0)
    late: dict[str, tuple[float, float]] = {}
    for i in reversed(order):
        lf = min((late[b][0] for b in after[i]), default=end)
        late[i] = (lf - days[i], lf)
    zero = lambda v: 0.0 if abs(v) < 1e-9 else v
    return {i: (*early[i], *late[i], zero(late[i][0] - early[i][0])) for i in days}


def _plan_of(tasks: Sequence[parse.Record], relations: Sequence[parse.Record]) -> tuple[dict[str, Any] | None, list[parse.Record], list[str]]:
    """The computed plan, the dependencies it used and the tasks that have no usable estimate."""
    days = {r.id: s.number(s.scalar(r, 'x_estimate')) for r in tasks}
    missing = [i for i, d in days.items() if d is None or d < 0]
    used = [r for r in s.linked(relations, days) if r.role == 'analysis.precedes']
    return (None if missing else schedule(days, [(r.endpoints[0], r.endpoints[1]) for r in used])), used, missing


def _critical(found: Mapping[str, Any], r: parse.Record) -> bool:
    a, b = found[r.endpoints[0]], found[r.endpoints[1]]
    return a[4] == 0 and b[4] == 0 and abs(a[1] - b[0]) < 1e-9


# ---- network and layers
# ----------------------------------------------------------------------------------------------------------------------------------------------

def _along_bus(elements: Sequence[parse.Record], relations: Sequence[parse.Record], sizes: dict[str, tuple[float, float]], out: dict[str, Any]) -> dict[str,
        s.Box]:
    """Every bus is a row: what it joins stands above and below it in turn, at its own place along the line."""
    role = {r.id: r.role for r in elements}
    buses = [r.id for r in elements if r.role == 'network.bus']
    known = {r.id: r for r in elements}
    on: dict[str, list[str]] = {b: [] for b in buses}
    home: dict[str, str] = {}
    for r in s.linked(relations, role):
        for bus, other in (r.endpoints[:2], r.endpoints[1::-1]):
            if role[bus] == 'network.bus' and role[other] != 'network.bus' and other not in home:
                home[other] = bus
                on[bus].append(other)
    boxes: dict[str, s.Box] = {}
    y = 64.0
    for bus in buses:
        ups, downs = on[bus][0::2], on[bus][1::2]
        cell = max([150.0, *(sizes[i][0] for i in on[bus])]) + 50
        high, low = (max([0.0, *(sizes[i][1] for i in row)]) for row in (ups, downs))
        w, h = s.written_size(known[bus], out.get(bus, {}))
        w, h = w or max(sizes[bus][0], cell * max(1, len(ups), len(downs) + 0.5) + 30), h or sizes[bus][1]
        line = y + (high + 62 if ups else 20)
        for row, shift, above in ((ups, 30.0, True), (downs, 30.0 + cell / 2, False)):
            for k, i in enumerate(row):
                dw, dh = sizes[i]
                boxes[i] = (32 + shift + cell * k + (cell - 50 - dw) / 2, line - 62 - dh if above else line + h + 62, dw, dh)
        boxes[bus] = (32.0, line, w, h)
        y = line + h + (62 + low if downs else 20) + 90
    x = 32.0
    for r in elements:
        if r.id not in boxes:
            boxes[r.id] = (x, y, *sizes[r.id])
            x += sizes[r.id][0] + 64
    return boxes


def _layer(role: str) -> str:
    return role.split('.', 1)[-1].split('_', 1)[0]


# ---- the hooks
# -------------------------------------------------------------------------------------------------------------------------------------------------------

def plan(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
         document: Mapping[str, Any] | None = None, diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = s.start(elements, relations, appearance)
    profile, records = s.profile_of(view), s.by_id(document)
    sizes = s.measure(elements, out, view, document, size)
    signs = {'orm.subset': '⊆', 'orm.equality': '='}                             # an exclusion has its sign at the end of the line

    def words(r: parse.Record) -> str:
        text = s.title(r)
        weight = s.number(s.meta(r, 'x_petri').get('weight'))
        if r.role in ('petri.arc', 'petri.testarc') and weight not in (None, 1.0):
            return (text + ' ' + s.shown(weight)).strip()
        if r.role in ('req.satisfies', 'req.verifies'):                          # the stereotype is the text when the author gives none
            return text or ' '
        return text or signs.get(r.role, '')

    s.captions(relations, out, words)
    if profile == 'idef0.basic@1':
        sides = {r.id: icom(r, records) for r in elements if r.role == 'idef0.activity'}
        s.settle(out, _staircase(elements, sizes) if s.own_layout(view) else s.place(elements, relations, out, view, sizes))
        for r in s.linked(relations, sizes):
            s.join(out, r.id, *_flow_ends(r, sides))
        return out
    if profile == 'network.basic@1' and s.own_layout(view) and any(r.role == 'network.bus' for r in elements):
        boxes = _along_bus(elements, relations, sizes, out)
        for r in elements:
            if r.role == 'network.bus':
                s.fill(out, r.id, {'size': {'width': boxes[r.id][2], 'height': boxes[r.id][3]}}, r.props)
        s.settle(out, boxes)
        boxes = {i: (*(s.written_place(out, i) or b[:2]), *b[2:]) for i, b in boxes.items()}
        role = {r.id: r.role for r in elements}
        for r in s.linked(relations, role):                                      # a drop is straight: it meets the line over or under the device
            ends = []
            for own, other in (r.endpoints[:2], r.endpoints[1::-1]):
                a, b = boxes[own], boxes[other]
                fraction = (b[0] + b[2] / 2 - a[0]) / a[2] if role[own] == 'network.bus' else 0.5
                fits = (role[own] == 'network.bus') != (role[other] == 'network.bus') and 0 <= (fraction
                        if role[own] == 'network.bus' else (a[0] + a[2] / 2 - b[0]) / b[2]) <= 1
                ends.append((('south' if b[1] > a[1] else 'north'), fraction) if fits else None)
            s.join(out, r.id, *ends)
        return out
    if profile == 'pert.cpm@1':
        tasks = [r for r in elements if r.role == 'analysis.task']
        found, used, missing = _plan_of(tasks, relations)
        if diagnostics is not None:
            for i in missing:
                diagnostics.append({'code': 'SBN-PJ125', 'severity': 'error', 'target': i,
                                    'message': 'A task needs an estimate in days (zero or more); no times are computed.'})
            if tasks and not missing and found is None:
                diagnostics.append({'code': 'SBN-PJ124', 'severity': 'error', 'target': view.id,
                                    'message': 'The tasks wait for each other in a circle; no times are computed.'})
        for r in used if found else ():
            if _critical(found, r):
                s.fill(out, r.id, {'stroke': {'color': s.CRITICAL, 'weight': 3}}, r.props)
    bands = {r.id: _layer(r.role) for r in elements if r.role.startswith('archi.')} if profile == 'archimate.basic@1' else {}
    ordered = sorted(elements, key=lambda r: LAYERS.index(bands[r.id]) if bands.get(r.id) in LAYERS else len(LAYERS)) if bands else elements
    boxes = s.place(ordered, relations, out, view, sizes, bands)
    s.settle(out, boxes)
    if profile == 'orm.basic@1':
        for key, (_role, end) in _role_ends(relations, records, boxes).items():
            s.join(out, key, end, None)
    # ``rendering-relations.md`` section 3: electronic information has a zigzag in the middle
    if profile == 'vsm.basic@1':
        for r in s.linked(relations, boxes):
            if r.role == 'vsm.einfo' and s.path(out.get(r.id), 'route') is None and r.endpoints[0] != r.endpoints[1]:
                a, b = boxes[r.endpoints[0]], boxes[r.endpoints[1]]
                p, _side = attachment.end_point(a, b)
                q, _side = attachment.end_point(b, a)
                mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
                s.fill(out, r.id, {'route': {'routing': 'straight', 'via': {'items': [{'x': mx - 12, 'y': my + 10}, {'x': mx + 12, 'y': my - 10}]}}})
    return out


def _time_line(nodes: Sequence[Any], records: Mapping[str, parse.Record]) -> list[dict[str, Any]]:
    """The time line of a value stream: for each process, from left to right, the waiting time on the upper step and the working time on the lower one, then
    the totals."""
    steps = []
    for node in sorted((n for n in nodes if n.role == 'vsm.process' and n.id in records), key=lambda n: n.box[0]):
        data = s.meta(records[node.id], 'x_vsm')
        va, nva = s.number(data.get('va')), s.number(data.get('nva'))
        if va is not None or nva is not None:
            steps.append((node, va or 0.0, nva or 0.0, str(data.get('unit') or '')))
    if not steps:
        return []
    top = max(n.box[1] + n.box[3] + (24 if n.role == 'vsm.inventory' else 0) for n in nodes) + 56
    low, ink, prims = top + 34, '#334155', []
    points: list[tuple[float, float]] = []
    x = first = min(min(n.box[0] for n in nodes), steps[0][0].box[0] - 70)
    for node, va, nva, unit in steps:
        left, right = max(x, node.box[0]), max(x, node.box[0]) + node.box[2]
        points += [(x, top), (left, top), (left, low), (right, low), *([(right, top)] if node is not steps[-1][0] else [])]
        if left - x >= 24:
            prims.append(s.label(s.cut(('%s %s' % (s.shown(nva), unit)).strip(), left - x, 12), (x + left) / 2, top - 7, 12, anchor='middle'))
        prims.append(s.label(s.cut(('%s %s' % (s.shown(va), unit)).strip(), node.box[2], 12), (left + right) / 2, low - 7, 12, anchor='middle'))
        x = right
    units = {unit for _n, _va, _nva, unit in steps}
    if len(units) == 1:                                                          # times in different units are not added up
        unit = units.pop()
        for k, (word, total) in enumerate((('Waiting', sum(t[2] for t in steps)), ('Work', sum(t[1] for t in steps)))):
            prims.append(s.label(('%s: %s %s' % (word, s.shown(total), unit)).strip(), x + 18, top + 4 + 26 * k, 12, weight=600))
    return [s.overlay('view', (first, top - 22, x - first + 190, low - top + 34), [s.line(points, ink, 2), *prims], 'content')]


def finish(nodes: Sequence[Any], relations: Sequence[parse.Record], document: Mapping[str, Any], view: parse.Record) -> list[dict[str, Any]]:
    profile, records, out = s.profile_of(view), s.by_id(document), []
    at = {n.id: n for n in nodes}
    if profile == 'idef0.basic@1':
        return _arrows(nodes, relations, records, view)
    if profile == 'vsm.basic@1':
        return _time_line(nodes, records)
    if profile == 'pert.cpm@1':
        tasks = [records[n.id] for n in nodes if n.role == 'analysis.task' and n.id in records]
        found, _used, _missing = _plan_of(tasks, relations)
        for r in tasks:
            x, y, w, h = at[r.id].box
            days = s.number(s.scalar(r, 'x_estimate'))
            cells = [(1, 0, '%s d' % s.shown(days) if days is not None else '?')]
            if found:
                es, ef, ls, lf, slack = found[r.id]
                cells = [(0, 0, 'ES %s' % s.shown(es)), *cells, (2, 0, 'EF %s' % s.shown(ef)), (0, 1, 'LS %s' % s.shown(ls)),
                         (1, 1, 'slack %s' % s.shown(slack)), (2, 1, 'LF %s' % s.shown(lf))]
            prims = [s.label(s.cut(text, w / 3 - 6, 12), x + w * (c + .5) / 3, y + (18 if not row else h - 10), 12, anchor='middle') for c, row, text in cells]
            if found and found[r.id][4] == 0:
                prims.append(s.rounded(x, y, w, h, 6, None, s.CRITICAL, 3))
            out.append(s.overlay(r.id, at[r.id].box, prims))
    if profile == 'orm.basic@1':
        for node in nodes:                                                       # the uniqueness bar over the roles that have one, drawn across neighbours
            if node.role != 'orm.facttype' or node.id not in records:
                continue
            row = s.references(records[node.id].props.get('members'))
            x, y, w, _h = node.box
            wide, prims, k = w / max(1, len(row)), [], 0
            unique = [i in records and s.meta(records[i], 'x_role').get('uniqueness') is True for i in row]
            while k < len(row):
                if unique[k]:
                    stop = k
                    while stop + 1 < len(row) and unique[stop + 1]:
                        stop += 1
                    prims.append(s.line([(x + wide * k + 3, y - 5), (x + wide * (stop + 1) - 3, y - 5)], '#7e22ce', 2.2))
                    k = stop
                k += 1
            if prims:
                out.append(s.overlay(node.id, (x, y - 7, w, 4), prims))
        boxes, facts = {n.id: n.box for n in nodes}, {r.id: r.endpoints[0] for r in s.linked(relations, at)}
        for key, (role, end) in _role_ends(relations, records, boxes).items():
            if role in records and s.meta(records[role], 'x_role').get('mandatory') is True:
                fact = facts[key]
                (px, py), (dx, dy) = _point(boxes[fact], end), AWAY[end[0]]
                out.append(s.overlay(key, (px - 5, py - 5, 10, 10), [s.disc(px + dx * 5, py + dy * 5, 4.5, '#7e22ce', '#7e22ce', 1)]))
    if profile == 'archimate.basic@1' and nodes:
        names = {'business': 'Business layer', 'application': 'Application layer', 'technology': 'Technology layer'}
        left = min(n.box[0] for n in nodes)
        for layer in LAYERS:
            row = [n.box for n in nodes if n.role.startswith('archi.') and _layer(n.role) == layer]
            if row:
                out.append(s.overlay('view', (left, min(b[1] for b in row) - 30, 130, 16),
                                     [s.label(names[layer], left, min(b[1] for b in row) - 18, 12, colour=s.SMALL_INK, weight=600)]))
    return out
