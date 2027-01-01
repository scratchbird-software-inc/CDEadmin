##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Process types that are chains of steps: flowcharts (``flow.basic@1``, ``flow.documented@2``, ``flow.iso5807@1``), data-flow diagrams (``dfd.gane_sarson@1``,
``dfd.yourdon@1``), event-driven process chains (``epc.basic@1``, ``epc.complete@1``), SDL (``sdl.basic@1``, ``sdl.process@1``) and AI agent workflows
(``agent.flow@1``, ``AGENT-RULES.md``).

The shape of each role is the standard's (``graph_view.element``); this module adds what the scope of the type names: the key of a connector and an off-page
marker, the number and the compartments of a data-flow process, the round Yourdon process and its two-line store, the sign of an EPC connector, the marks and
compartments of SDL symbols, the signals of a channel, and the places of an agent workflow (columns by the longest way along flows and hand-offs, each step on
the row of its first predecessor when that is free, a tool, model or memory under the agent that calls it first).

Studio's own sizes, as the standard states none: round process 128, Gane-Sarson process 168 by 104 (bands 24), external 150 by 70, store 180 by 52, EPC
connector 44, connector circle 40, off-page marker 48 by 52, flowchart step 176 by 72, sort, collate, extract and merge 72 by 72, agent column gap 72 and row
gap 56."""

from __future__ import annotations

from collections import Counter, deque
from typing import Any, Mapping, Sequence

from . import graph_support as s
from . import attachment, graph_view, parse

STEPS = ('agent.start', 'agent.agent', 'agent.human', 'flow.decision', 'agent.end')
# the room the slope, point or bars of a shape take from the width of its name
INSET = {'flow.io': 56, 'flow.subprocess': 40, 'flow.preparation': 56, 'flow.display': 56, 'flow.manualop': 56, 'flow.delay': 64, 'epk.event': 56,
         'sdl.input': 56, 'sdl.output': 56,
         'sdl.save': 56, 'sdl.procedure': 40, 'sdl.signal': 48, 'agent.model': 48, 'agent.tool': 40}
NAME_UNDER = ('flow.sort', 'flow.collate', 'flow.isoextract', 'flow.isomerge')      # symbols whose lines leave no room for a name
ROUND_TOP = ('flow.storage', 'agent.memory')
CALLED = ('agent.tool', 'agent.model', 'agent.memory')


def size(record: parse.Record, spec: Any, view: parse.Record) -> tuple[float, float] | None:
    role, profile = record.role, s.profile_of(view)
    lines = len(graph_view.wrap(spec.title, 150, 15))
    if role == 'dfd.process':
        return (128.0, 128.0) if profile == 'dfd.yourdon@1' else (168.0, 68.0 + 18 * max(2, lines))
    if role == 'dfd.store':
        return 180.0, 52.0
    if role == 'dfd.external':
        return 150.0, 70.0
    if role == 'epk.connector':
        return 44.0, 44.0
    if role == 'flow.connector':
        return 40.0, 40.0
    if role == 'flow.offpage':
        return 48.0, 52.0
    if role == 'flow.forkjoin' or role == 'flow.parallelmode':
        return 120.0, 24.0
    if role in NAME_UNDER:
        return 72.0, 72.0
    if role in ('flow.decision', 'state.choice'):
        return 176.0, 96.0
    if role in ('flow.start', 'flow.end', 'agent.start', 'agent.end'):
        return 132.0, 48.0
    if role == 'agent.human':
        return 96.0, 100.0
    if role.startswith('state.') and role != 'state.state':
        return None if role == 'state.choice' else (28.0, 28.0)
    if role == 'state.state':
        return 176.0, 60.0 + 16 * len(_activities(record)) + (8 if _activities(record) else 0)
    if role.startswith('sdl.') and profile == 'sdl.basic@1':
        return (190.0, 80.0) if role in ('sdl.agent', 'sdl.block') else (160.0, 48.0)
    if graph_view.is_marker(role):
        return None
    if '.' in role and spec.table is None:
        return 176.0, 72.0 + 18 * max(0, lines - 2) + (14 if _small(record) else 0)
    return s.card_size(record, spec)


def _activities(record: parse.Record) -> list[str]:
    state = s.meta(record, 'x_state')
    return [*['%s / %s' % (k, state[k]) for k in ('entry', 'do', 'exit') if state.get(k)], *[str(t) for t in s.listed(state.get('internal'))]]


def _small(record: parse.Record) -> str:
    """The small line under the name: what SDL declares on a symbol, or the code of a flowchart step."""
    if record.role.startswith('sdl.'):
        sdl = s.meta(record, 'x_sdl')
        words = ['priority %s' % sdl['priority'] if sdl.get('priority') else '', 'spontaneous' if sdl.get('spontaneous') is True else '',
                 'provided %s' % sdl['continuous'] if sdl.get('continuous') else '', str(sdl.get('duration') or '')]
        return ', '.join(w for w in words if w)
    return str(s.meta(record, 'x_diagram').get('code') or '') if record.role.startswith('flow.') else ''


def _dfd(record: parse.Record, spec: Any, w: float, h: float, yourdon: bool) -> list[dict[str, Any]]:
    ink, diagram = s.ink_of(spec), s.meta(record, 'x_diagram')
    code = str(diagram.get('number') or diagram.get('code') or '')
    if record.role == 'dfd.store':
        if yourdon:                                                              # two parallel lines, open at both ends
            return [s.line([(0, 0), (w, 0)], ink, 1.8), s.line([(0, h), (w, h)], ink, 1.8), *s.name(spec, w / 2, h / 2, w - 16, h - 8)]
        return [s.line([(w, 0), (0, 0), (0, h), (w, h)], ink, 1.8), s.line([(36, 0), (36, h)], ink, 1.4),
                s.label(s.cut(code, 32, 12, 600), 18, h / 2 + 4, 12, anchor='middle', weight=600), *s.name(spec, 36 + (w - 36) / 2, h / 2, w - 48, h - 8)]
    if yourdon:
        number = [s.label(s.cut(code, w * .5, 13, 600), w / 2, h * .24, 13, anchor='middle', weight=600)] if code else []
        return [s.oval(0.0, 0.0, w, h, spec.fill, ink, 1.6), *number, *s.name(spec, w / 2, h * (.55 if code else .5), w * .8, h * .5)]
    foot = str(diagram.get('owner') or '')
    return [s.rounded(0.0, 0.0, w, h, 12, spec.fill, ink, 1.6), s.line([(0, 24), (w, 24)], ink, 1.2), s.line([(0, h - 24), (w, h - 24)], ink, 1.2),
            s.label(s.cut(code, w - 20, 13, 600), w / 2, 17, 13, anchor='middle', weight=600), *s.name(spec, w / 2, h / 2, w - 20, h - 52),
            s.label(s.cut(foot, w - 20, 11), w / 2, h - 8, 11, anchor='middle', colour=s.SMALL_INK)]


def element(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, view: parse.Record) -> dict[str, Any] | None:
    role, profile, ink = record.role, s.profile_of(view), s.ink_of(spec)
    if spec.table is not None and role != 'sdl.block' and role != 'sdl.agent':
        return None
    if role in ('dfd.process', 'dfd.store'):
        return s.item(record, spec, x, y, w, h, _dfd(record, spec, w, h, profile == 'dfd.yourdon@1'))
    if role == 'epk.connector':
        sign, cx, cy = str(s.meta(record, 'x_epc').get('operator') or '').lower(), w / 2, h / 2
        marks = {'and': [s.line([(cx - 9, cy + 8), (cx, cy - 9), (cx + 9, cy + 8)], ink, 2.4)],
                 'or': [s.line([(cx - 9, cy - 8), (cx, cy + 9), (cx + 9, cy - 8)], ink, 2.4)],
                 'xor': [s.label('XOR', cx, cy + 4.5, 12, anchor='middle', weight=700)]}.get(sign, [])
        return s.item(record, spec, x, y, w, h, [s.oval(0.0, 0.0, w, h, spec.fill, ink, 1.6), *marks])
    if role in ('flow.connector', 'flow.offpage'):
        key = str(s.meta(record, 'x_continuation').get('key') or (spec.title if len(spec.title) <= 3 else ''))
        outline = s.oval(0.0, 0.0, w, h, spec.fill, ink) if role == 'flow.connector' else s.line([(0, 0), (w, 0), (w, .65 * h), (w / 2, h), (0, .65 * h)],
                ink, fill_colour=spec.fill, closed=True)
        inside = s.label(s.cut(key, w - 8, 13, 600), w / 2, h * (.5 if role == 'flow.connector' else .36) + 5, 13, anchor='middle', weight=600)
        return s.item(record, spec, x, y, w, h, [outline, inside, *(s.name_under(spec, w, h) if key != spec.title else [])])
    if role == 'state.state':
        rows = _activities(record)
        prims = [s.rounded(0.0, 0.0, w, h, 12, spec.fill, ink, 1.6), *s.name(spec, w / 2, 30 if rows else h / 2, w - 20, 44)]
        if rows:
            prims += [s.line([(0, 54), (w, 54)], ink, 1), *[s.label(s.cut(t, w - 20, 11), 10, 70 + 16 * i, 11) for i, t in enumerate(rows)]]
        return s.item(record, spec, x, y, w, h, prims)
    if role in NAME_UNDER or (graph_view.is_marker(role) and len(graph_view.wrap(spec.title, 160, 15)) > 3):
        found = graph_view.element(record.id, role, spec, x, y, w, h)
        prims = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]
        return s.item(record, spec, x, y, w, h, [*prims, *s.name_under(spec, w, h)])
    small = _small(record)
    if role == 'sdl.timer' and small:
        found = graph_view.element(record.id, role, spec, x, y, w, h)
        prims = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]
        under = s.name_under(spec, w, h)
        return s.item(record, spec, x, y, w, h, [*prims, *under, s.label(small, w / 2, h + 16.25 * (len(under) + 1), 11, anchor='middle', colour=s.SMALL_INK)])
    if small and '.' in role and not graph_view.is_marker(role):
        found = graph_view.element(record.id, role, spec, x, y, w, h)
        if found is not None:
            texts = [p for p in found['primitives'] if p['kind'] == 'text']
            for p in texts:
                for run in p['runs']:
                    run['y'] -= 8
            found['primitives'].insert(-1, s.label(s.cut(small, w - 40, 11), w / 2, h - 10, 11, anchor='middle', colour=s.SMALL_INK))
        return found
    if role in ('flow.decision', 'state.choice'):
        return s.fitted(record, spec, x, y, w, h, across=w * .62, down=h * .55)
    if '.' not in role or role == 'agent.human' or graph_view.is_marker(role):
        return None
    inset = INSET.get(role, 24)
    return s.fitted(record, spec, x, y, w, h, across=w - inset, down=h - (36 if role in ROUND_TOP else 12), lower=10 if role in ROUND_TOP else 0)


# ---- connectors ---------------------------------------------------------------------------------------------------------------------------------------------

def _condition(guard: Any) -> str:
    """A guard in words (``rendering-labels.md`` section 1, item 1)."""
    signs = {'eq': '=', 'ne': '≠', 'gt': '>', 'gte': '≥', 'lt': '<', 'lte': '≤', 'in': 'in'}
    if not isinstance(guard, Mapping):
        return '' if guard is None else str(guard)
    for word, between in (('all', ' and '), ('any', ' or ')):
        if word in guard:
            return between.join(_condition(g) for g in s.listed(guard[word]))
    if 'field' in guard:
        value = guard.get('value')
        return '%s %s %s' % (guard['field'], signs.get(str(guard.get('op')), guard.get('op')),
                             ', '.join(map(str, s.listed(value))) if isinstance(value, Mapping) else value)
    return ' and '.join('%s %s %s' % (k, v.get('op'), v.get('value')) if isinstance(v, Mapping) and 'op' in v else '%s = %s' % (k, v) for k, v in guard.items())


def caption(relation: parse.Record, records: Mapping[str, parse.Record]) -> str:
    text = s.title(relation)
    if relation.role == 'state.transition':
        moved = s.meta(relation, 'x_transition')
        guard = _condition(moved.get('guard'))
        text = ' '.join(t for t in (str(moved.get('event') or ''), '[%s]' % guard if guard else '', '/ %s' % moved['effect'] if moved.get('effect') else '')
                        if t) or text
    sdl = s.meta(relation, 'x_sdl')
    signals = [s.title(records[i]) if i in records else i for i in s.references(sdl.get('signals'))]
    if signals and text != ', '.join(signals):
        text = (text + ' [%s]' % ', '.join(signals)).strip()
    if sdl.get('nodelay') is True:
        text = (text + ' NODELAY').strip()
    key = s.meta(relation, 'x_continuation').get('key')
    return (text + ' [%s]' % key).strip() if key else text


# ---- the agent workflow
# ---------------------------------------------------------------------------------------------------------------------------------------

def _agent_checks(elements: Sequence[parse.Record], flows: Sequence[parse.Record], diagnostics: list[dict[str, Any]]) -> None:
    starts = [r.id for r in elements if r.role == 'agent.start']
    for extra in starts[1:]:
        diagnostics.append({'code': 'SBN-AGENT-START', 'severity': 'error', 'target': extra, 'message': 'A workflow has one start; this is another one.'})
    after: dict[str, list[str]] = {}
    for r in flows:
        after.setdefault(r.endpoints[0], []).append(r.endpoints[1])
    seen, queue = set(starts), deque(starts)
    while queue:
        for other in after.get(queue.popleft(), ()):
            if other not in seen:
                seen.add(other)
                queue.append(other)
    if elements and not any(r.role == 'agent.end' and r.id in seen for r in elements):
        diagnostics.append({'code': 'SBN-AGENT-END', 'severity': 'warning', 'target': starts[0] if starts else elements[0].id,
                            'message': 'No end can be reached from the start along the flows and hand-offs.'})
    leaving = Counter(f.endpoints[0] for f in flows if f.role == 'agent.flow')
    for r in elements:
        if r.role == 'flow.decision' and leaving[r.id] < 2:
            diagnostics.append({'code': 'SBN-AGENT-DECISION', 'severity': 'warning', 'target': r.id,
                                'message': 'A decision should have at least two outgoing flows.'})


def _forward(ids: Sequence[str], links: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    """The links without the ones that lead back to a step on the way to them."""
    after: dict[str, list[str]] = {i: [] for i in ids}
    entered = {b for _a, b in links}
    for a, b in links:
        if a != b and b not in after[a]:
            after[a].append(b)
    state: dict[str, int] = {}
    kept = []
    for root in sorted(ids, key=lambda i: i in entered):
        if root in state:
            continue
        state[root] = 1
        stack = [(root, iter(after[root]))]
        while stack:
            at, rest = stack[-1]
            other = next(rest, None)
            if other is None:
                state[at] = 2
                stack.pop()
            elif state.get(other) != 1:
                kept.append((at, other))
                if other not in state:
                    state[other] = 1
                    stack.append((other, iter(after[other])))
    return kept


def _workflow(elements: Sequence[parse.Record], relations: Sequence[parse.Record], sizes: Mapping[str, tuple[float, float]]) -> dict[str, s.Box]:
    """``AGENT-RULES.md``, Placement."""
    steps = [r.id for r in elements if r.role in STEPS]
    known = set(steps)
    forward = _forward(steps, [(r.endpoints[0], r.endpoints[1]) for r in s.linked(relations, known) if r.role in ('agent.flow', 'agent.handoff')])
    waiting = {i: 0 for i in steps}
    after: dict[str, list[str]] = {i: [] for i in steps}
    before: dict[str, list[str]] = {i: [] for i in steps}
    for a, b in forward:
        after[a].append(b)
        before[b].append(a)
        waiting[b] += 1
    column = {i: 0 for i in steps}
    queue = [i for i in steps if not waiting[i]]
    for i in queue:
        for b in after[i]:
            column[b] = max(column[b], column[i] + 1)
            waiting[b] -= 1
            if not waiting[b]:
                queue.append(b)
    place = {i: n for n, i in enumerate(steps)}
    called: dict[str, list[str]] = {}
    role = {r.id: r.role for r in elements}
    hosted = set()
    for r in s.linked(relations, role):
        if r.role == 'agent.call' and r.endpoints[0] in known and role[r.endpoints[1]] in CALLED and r.endpoints[1] not in hosted:
            hosted.add(r.endpoints[1])
            called.setdefault(r.endpoints[0], []).append(r.endpoints[1])
    taken: dict[int, set[int]] = {}
    spot: dict[str, tuple[int, int]] = {}
    for i in sorted(steps, key=lambda i: (column[i], place[i])):
        busy = taken.setdefault(column[i], set())
        row = spot[before[i][0]][1] if before[i] and before[i][0] in spot else 0
        need = 1 + len(called.get(i, ()))                                        # the step and what it calls stand one under the other
        while any(row + k in busy for k in range(need)):
            row += 1
        busy.update(range(row, row + need))
        spot[i] = (column[i], row)
        for k, tool in enumerate(called.get(i, ()), 1):
            spot[tool] = (column[i], row + k)
    wide: dict[int, float] = {}
    high: dict[int, float] = {}
    for i, (c, r) in spot.items():
        wide[c], high[r] = max(wide.get(c, 0.0), sizes[i][0]), max(high.get(r, 0.0), sizes[i][1])
    left, top, x, y = {}, {}, 32.0, 64.0
    for c in range(max(wide, default=-1) + 1):
        left[c] = x
        x += wide.get(c, 0.0) + 72
    for r in range(max(high, default=-1) + 1):
        top[r] = y
        y += high.get(r, 0.0) + 56
    boxes = {i: (left[c] + (wide[c] - sizes[i][0]) / 2, top[r] + (high[r] - sizes[i][1]) / 2, *sizes[i]) for i, (c, r) in spot.items()}
    edge, x, tall = max([900.0, *(b[0] + b[2] for b in boxes.values())]), 32.0, 0.0
    for r in elements:                                                           # notes, and what no agent calls, in rows under the workflow
        if r.id not in boxes:
            w, h = sizes[r.id]
            if x > 32 and x + w > edge:
                x, y, tall = 32.0, y + tall + 32, 0.0
            boxes[r.id] = (x, y, w, h)
            x, tall = x + w + 32, max(tall, h)
    return boxes


def plan(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
         document: Mapping[str, Any] | None = None, diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = s.start(elements, relations, appearance)
    records = s.by_id(document)
    s.captions(relations, out, lambda r: caption(r, records))
    sizes = s.measure(elements, out, view, document, size)
    if s.profile_of(view) == 'agent.flow@1':
        if diagnostics is not None:
            _agent_checks(elements, [r for r in s.linked(relations, sizes) if r.role in ('agent.flow', 'agent.handoff')], diagnostics)
        if s.own_layout(view):
            s.settle(out, _workflow(elements, relations, sizes))
            role = {r.id: r.role for r in elements}
            hosts: dict[str, str] = {}
            for r in s.linked(relations, role):
                if r.role == 'agent.call' and role[r.endpoints[1]] in CALLED and hosts.setdefault(r.endpoints[1], r.endpoints[0]) == r.endpoints[0]:
                    s.join(out, r.id, ('south', 0.5), ('north', 0.5))
            return out
    boxes = s.place(elements, relations, out, view, sizes)
    s.settle(out, boxes)
    if s.profile_of(view) == 'sdl.basic@1':
        gates = _gates(relations, records, boxes)
        for r in s.linked(relations, sizes):
            s.join(out, r.id, *(gates.get(g) for g in s.end_members(r)))
    return out


def _gates(relations: Sequence[parse.Record], records: Mapping[str, parse.Record],
           boxes: Mapping[str, s.Box]) -> dict[str, tuple[str, float]]:
    """The side of its block every gate in use is on, towards the other end of its first channel, and its place among the gates of that side."""
    side: dict[str, tuple[str, str]] = {}
    for r in s.linked(relations, boxes):
        for gate, own, other in zip(s.end_members(r), r.endpoints, reversed(r.endpoints[:2])):
            if gate and gate in records and gate not in side:
                side[gate] = (own, attachment.automatic_side(boxes[own], boxes[other]))
    rows: dict[tuple[str, str], list[str]] = {}
    for gate, place in side.items():
        rows.setdefault(place, []).append(gate)
    return {gate: (place[1], (k + 1) / (len(row) + 1)) for place, row in rows.items() for k, gate in enumerate(row)}


def finish(nodes: Sequence[Any], relations: Sequence[parse.Record], document: Mapping[str, Any], view: parse.Record) -> list[dict[str, Any]]:
    """The gates of SDL blocks: a small square on the edge where the channel that uses the gate ends, with the gate's name."""
    if s.profile_of(view) != 'sdl.basic@1':
        return []
    records, at, use = s.by_id(document), {n.id: n for n in nodes}, {u['target']: u['props'] for u in view.uses}
    gates = _gates(relations, records, {i: n.box for i, n in at.items()})
    done, out = set(), []
    for r in s.linked(relations, at):
        for name, gate, own in zip(('source', 'target'), s.end_members(r), r.endpoints):
            if gate not in gates or gate in done:
                continue
            done.add(gate)
            side, fraction = gates[gate]
            side = s.path(use.get(r.id), 'route', name + '_side') or side
            written = s.number(s.path(use.get(r.id), 'route', name + '_fraction'))
            x, y = attachment.side_point(at[own].box, side, fraction if written is None else written)
            dx, dy = {'east': (10, 16), 'west': (-10, 16), 'north': (10, -10), 'south': (10, 16)}[side]
            out.append(s.overlay(gate, (x - 5, y - 5, 10, 10), [s.rect(x - 5, y - 5, 10, 10, '#ffffff', '#1f2933', 1.4),
                                                               s.label(s.title(records[gate]), x + dx, y + dy, 11,
                                                                       anchor='end' if side == 'west' else 'start')]))
    return out
