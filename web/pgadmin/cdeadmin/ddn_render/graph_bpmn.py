##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The BPMN types (``bpmn.basic@1``, ``bpmn.process@1``, ``bpmn.choreography@1``, ``bpmn.conversation@1``).

The scope and the rules of the profiles name what is drawn: events of the fourteen triggers as circles (one ring for a start, two for an intermediate or
boundary event, a thick ring for an end; broken rings when the event does not interrupt), six gateway marks, the borders and marks of activities, participant
bands of a choreography task, data with its marks, and the two-line conversation link. Names of events, gateways and data stand under them. Pools and lanes
are regions (``groups.py``). An event with ``x_event.position`` ``boundary`` stands on the lower edge of the activity it names in ``x_event.on``.

Studio's own sizes, as the standard states none: event 48, gateway 56, activity 168 by 84, data object 44 by 56, data store 60 by 48, choreography task 184 by
64 and 24 for a band, conversation 132 by 76, participant 168 by 60; the marks are 13 to 24. The first band of a choreography task is at the top, the second
at the bottom, further ones in turn above and below; the metadata does not say which participant starts, so no band is shaded."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import graph_support as s
from . import parse
from .graph_view import wrap

EVENTS = ('flow.start', 'flow.end', 'flow.intermediate')
GATEWAYS = ('flow.gateway', 'flow.decision')
ACTIVITIES = ('flow.process', 'flow.subprocess')
CONVERSATIONS = ('flow.conversation', 'flow.subconversation', 'flow.callconversation')
DATA = ('flow.dataobject', 'flow.datainput', 'flow.dataoutput')
BAND = 24.0


def size(record: parse.Record, spec: Any, view: parse.Record) -> tuple[float, float] | None:
    role = record.role
    if role in EVENTS:
        return 48.0, 48.0
    if role in GATEWAYS:
        return 56.0, 56.0
    if role in ACTIVITIES:
        return (168.0, 60.0) if s.profile_of(view) == 'bpmn.conversation@1' else (168.0, 84.0 + 18 * max(0, len(wrap(spec.title, 148, 15)) - 2))
    if role in DATA:
        return 44.0, 56.0
    if role == 'flow.datastore':
        return 60.0, 48.0
    if role == 'flow.choreotask':
        return 184.0, 64.0 + BAND * max(2, len(s.listed(s.scalar(record, 'x_bands'))))
    if role in CONVERSATIONS:
        return 132.0, 76.0
    if role == 'flow.annotation':
        return 190.0, max(40.0, 18.0 * len(wrap(spec.title, 166, 13)) + 12)
    return s.card_size(record, spec)


def _pentagon(cx: float, cy: float, r: float) -> list[tuple[float, float]]:
    return [(cx + r * math.sin(2 * math.pi * k / 5), cy - r * math.cos(2 * math.pi * k / 5)) for k in range(5)]


def trigger(kind: str, cx: float, cy: float, ink: str, solid: bool) -> list[dict[str, Any]]:
    """The mark of an event's trigger, about 24 wide and centred on (cx, cy). ``solid`` is the filled form of an event that throws."""
    full = ink if solid else None
    at = lambda *points: [(cx + x, cy + y) for x, y in points]
    if kind == 'message':
        flap = '#ffffff' if solid else ink
        return [s.rect(cx - 11, cy - 7.5, 22, 15, full, ink, 1.3), s.line(at((-11, -7.5), (0, 1.5), (11, -7.5)), flap, 1.3)]
    if kind == 'timer':
        ticks = [s.line([(cx + 8.5 * math.sin(a), cy - 8.5 * math.cos(a)), (cx + 11 * math.sin(a), cy - 11 * math.cos(a))], ink, 1)
                 for a in (math.pi / 6 * k for k in range(12))]
        return [s.disc(cx, cy, 11.5, None, ink, 1.3), *ticks, s.line(at((2.5, -7.5), (0, 0), (6, 1)), ink, 1.3)]
    if kind == 'signal':
        return [s.line(at((0, -10), (10.5, 7.5), (-10.5, 7.5)), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'error':
        return [s.line(at((-10, 9), (-4, -8), (3, 2), (10, -9), (4, 8), (-3, -2)), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'escalation':
        return [s.line(at((0, -10), (8, 9), (0, 1.5), (-8, 9)), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'compensation':
        return [s.line(at((-11, 0), (-1, -7), (-1, 7)), ink, 1.3, fill_colour=full, closed=True),
                s.line(at((-1, 0), (9, -7), (9, 7)), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'conditional':
        return [s.rect(cx - 8, cy - 10, 16, 20, None, ink, 1.3), *[s.line(at((-5, y), (5, y)), ink, 1.2) for y in (-6, -2, 2, 6)]]
    if kind == 'link':
        return [s.line(at((-10, -4), (2, -4), (2, -9), (11, 0), (2, 9), (2, 4), (-10, 4)), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'terminate':
        return [s.disc(cx, cy, 12, ink, ink, 1)]
    if kind == 'cancel':
        return [s.line(at((-10, -7), (-7, -10), (0, -3), (7, -10), (10, -7), (3, 0), (10, 7), (7, 10), (0, 3), (-7, 10), (-10, 7), (-3, 0)), ink, 1.2,
                       fill_colour=full, closed=True)]
    if kind == 'multiple':
        return [s.line(_pentagon(cx, cy, 11), ink, 1.3, fill_colour=full, closed=True)]
    if kind == 'parallel_multiple':
        return [s.line(at((-3, -10), (3, -10), (3, -3), (10, -3), (10, 3), (3, 3), (3, 10), (-3, 10), (-3, 3), (-10, 3), (-10, -3), (-3, -3)), ink, 1.3,
                       fill_colour=full, closed=True)]
    return []


def _event(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    event = s.meta(record, 'x_event')
    ink = s.ink_of(spec)
    position = event.get('position') or {'flow.start': 'start', 'flow.end': 'end'}.get(record.role, 'intermediate')
    dash = '5 3' if event.get('interrupting') is False else ''
    prims = [s.oval(0.0, 0.0, w, h, spec.fill, ink, 4.0 if position == 'end' else 1.6, dash)]
    if position in ('intermediate', 'boundary'):
        prims.append(s.oval(4.0, 4.0, w - 8, h - 8, None, ink, 1.4, dash))
    mark = trigger(str(event.get('type') or 'none'), w / 2, h / 2, ink, position == 'end')
    if position == 'boundary':                                                   # its flow leaves downwards, so the name stands beside that line
        return [*prims, *mark, *[s.label(t, w + 4, h - 2 + 15 * i, 12, weight=600) for i, t in enumerate(s.few(spec.title, 130, 12))]]
    return [*prims, *mark, *s.name_under(spec, w, h)]


def _gateway(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    kind = s.meta(record, 'x_gateway').get('type') or ''
    ink, cx, cy = s.ink_of(spec), w / 2, h / 2
    prims = [s.line([(cx, 0), (w, cy), (cx, h), (0, cy)], ink, 1.6, fill_colour=spec.fill, closed=True)]
    strokes = {'exclusive': ((-7, -8, 7, 8), (-7, 8, 7, -8)), 'parallel': ((0, -12, 0, 12), (-12, 0, 12, 0)),
               'complex': ((0, -12, 0, 12), (-12, 0, 12, 0), (-8, -8, 8, 8), (-8, 8, 8, -8))}.get(kind, ())
    prims += [s.line([(cx + a, cy + b), (cx + c, cy + d)], ink, 3.4) for a, b, c, d in strokes]
    if kind == 'inclusive':
        prims.append(s.disc(cx, cy, 11, None, ink, 3))
    if kind in ('event', 'event_exclusive'):
        prims += [s.disc(cx, cy, 14, None, ink, 1.2), *([s.disc(cx, cy, 11.5, None, ink, 1.2)] if kind == 'event' else []),
                  s.line(_pentagon(cx, cy, 8), ink, 1.3, closed=True)]
    return [*prims, *s.name_under(spec, w, h)]


def _mark(kind: str, cx: float, cy: float, ink: str) -> list[dict[str, Any]]:
    """One of the marks at the foot of an activity, 14 wide."""
    if kind == 'collapsed':
        return [s.rect(cx - 6.5, cy - 6.5, 13, 13, None, ink, 1.2), s.line([(cx - 4, cy), (cx + 4, cy)], ink, 1.3),
                s.line([(cx, cy - 4), (cx, cy + 4)], ink, 1.3)]
    if kind == 'loop':
        return [{'kind': 'path', 'd': 'M%s,%sC%s,%s %s,%s %s,%sC%s,%s %s,%s %s,%s' % tuple(s.n(v) for v in (
            cx - 3, cy + 5.5, cx - 11, cy, cx - 4, cy - 9, cx + 2, cy - 6, cx + 9, cy - 3, cx + 7, cy + 5, cx + 1, cy + 5.5)),
                 'paint': s.paint(None, ink, 1.4)},
            s.line([(cx - 7.5, cy + 6), (cx - 3, cy + 5.5), (cx - 3.5, cy + 1)], ink, 1.4)]
    if kind == 'parallel':
        return [s.line([(cx + d, cy - 6), (cx + d, cy + 6)], ink, 2) for d in (-4.5, 0, 4.5)]
    if kind == 'sequential':
        return [s.line([(cx - 6, cy + d), (cx + 6, cy + d)], ink, 2) for d in (-4.5, 0, 4.5)]
    if kind == 'compensation':
        return [s.line([(cx - 7, cy), (cx, cy - 5), (cx, cy + 5)], ink, 1.2, closed=True),
                s.line([(cx, cy), (cx + 7, cy - 5), (cx + 7, cy + 5)], ink, 1.2, closed=True)]
    return [{'kind': 'path', 'd': 'M%s,%sC%s,%s %s,%s %s,%s' % tuple(s.n(v) for v in (cx - 7, cy + 2, cx - 3, cy - 8, cx + 3, cy + 8, cx + 7, cy - 2)),
             'paint': s.paint(None, ink, 2)}]


def _marks(record: parse.Record, subprocess: bool, cx: float, cy: float, ink: str) -> list[dict[str, Any]]:
    activity = s.meta(record, 'x_activity')
    kinds = [str(k) for k in s.listed(activity.get('markers')) if k in ('loop', 'parallel', 'sequential', 'compensation')]
    if activity.get('adhoc') is True:
        kinds.append('adhoc')
    if activity.get('collapsed') is True or subprocess and activity.get('collapsed') is not False:
        kinds.append('collapsed')
    return [p for i, kind in enumerate(kinds) for p in _mark(kind, cx + (i - (len(kinds) - 1) / 2) * 20, cy, ink)]


def _activity(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    activity, ink = s.meta(record, 'x_activity'), s.ink_of(spec)
    prims = [s.rounded(0.0, 0.0, w, h, 10, spec.fill, ink, 4.0 if activity.get('call') is True else 1.6,
                       '2 3' if activity.get('event_subprocess') is True else '')]
    if activity.get('transaction') is True:
        prims.append(s.rounded(4.0, 4.0, w - 8, h - 8, 7, None, ink, 1.2))
    marks = _marks(record, record.role == 'flow.subprocess', w / 2, h - 12, ink)
    foot = 20.0 if marks else 0.0
    return [*prims, *s.name(spec, w / 2, (h - foot) / 2, w - 20, h - foot - 10), *marks]


def _choreography(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    bands = [str(b) for b in s.listed(s.scalar(record, 'x_bands'))]
    ink = s.ink_of(spec)
    above, below = bands[0::2], bands[1::2]
    prims = [s.rounded(0.0, 0.0, w, h, 8, spec.fill, ink, 1.6)]
    for i, text in enumerate(above):
        prims += [s.line([(0, BAND * (i + 1)), (w, BAND * (i + 1))], ink, 1.2), s.label(s.cut(text, w - 16, 12), w / 2, BAND * i + 16.5, 12, anchor='middle')]
    for i, text in enumerate(below):
        y = h - BAND * (i + 1)
        prims += [s.line([(0, y), (w, y)], ink, 1.2), s.label(s.cut(text, w - 16, 12), w / 2, y + 16.5, 12, anchor='middle')]
    top, bottom = BAND * len(above), h - BAND * len(below)
    marks = _marks(record, False, w / 2, bottom - 11, ink)
    bottom -= 18 if marks else 0
    return [*prims, *s.name(spec, w / 2, (top + bottom) / 2, w - 20, bottom - top - 6), *marks]


def _data(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    ink = s.ink_of(spec)
    if record.role == 'flow.datastore':
        d = 'M0,8C0,-2.67 %s,-2.67 %s,8V%sC%s,%s 0,%s 0,%sZ' % (s.n(w), s.n(w), s.n(h - 8), s.n(w), s.n(h + 2.67), s.n(h + 2.67), s.n(h - 8))
        rings = [{'kind': 'path', 'd': 'M0,%sC0,%s %s,%s %s,%s' % (s.n(8 + k), s.n(18.67 + k), s.n(w), s.n(18.67 + k), s.n(w), s.n(8 + k)),
                  'paint': s.paint(None, ink, 1.2)} for k in (0, 5)]
        return [{'kind': 'path', 'd': d, 'paint': s.paint(spec.fill, ink, 1.5)}, *rings, *s.name_under(spec, w, h)]
    prims = [s.line([(0, 0), (w - 12, 0), (w, 12), (w, h), (0, h)], ink, 1.5, fill_colour=spec.fill, closed=True),
             s.line([(w - 12, 0), (w - 12, 12), (w, 12)], ink, 1.2)]
    if record.role != 'flow.dataobject':
        solid = ink if record.role == 'flow.dataoutput' else None
        prims.append(s.line([(5, 9), (14, 9), (14, 5), (23, 12), (14, 19), (14, 15), (5, 15)], ink, 1.2, fill_colour=solid, closed=True))
    if s.meta(record, 'x_io').get('set') is True:                                # a collection has the three bars of a repeated item
        prims += _mark('parallel', w / 2, h - 10, ink)
    return [*prims, *s.name_under(spec, w, h)]


def _conversation(record: parse.Record, spec: Any, w: float, h: float) -> list[dict[str, Any]]:
    ink = s.ink_of(spec)
    prims = [s.line([(20, 0), (w - 20, 0), (w, h / 2), (w - 20, h), (20, h), (0, h / 2)], ink, 4.0 if record.role == 'flow.callconversation' else 1.6,
                    fill_colour=spec.fill, closed=True)]
    marks = _mark('collapsed', w / 2, h - 11, ink) if record.role == 'flow.subconversation' else []
    return [*prims, *s.name(spec, w / 2, h / 2 - (8 if marks else 0), w - 36, h - (26 if marks else 10)), *marks]


def element(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, view: parse.Record) -> dict[str, Any] | None:
    role = record.role
    if spec.table is not None:
        return None
    if role in EVENTS:
        prims = _event(record, spec, w, h)
    elif role in GATEWAYS:
        prims = _gateway(record, spec, w, h)
    elif role in ACTIVITIES:
        if s.profile_of(view) == 'bpmn.conversation@1':                          # a participant is a plain box (a pool)
            prims = [s.rect(0.0, 0.0, w, h, spec.fill, s.ink_of(spec), 1.6), *s.name(spec, w / 2, h / 2, w - 20, h - 10)]
        else:
            prims = _activity(record, spec, w, h)
    elif role == 'flow.choreotask':
        prims = _choreography(record, spec, w, h)
    elif role in DATA or role == 'flow.datastore':
        prims = _data(record, spec, w, h)
    elif role in CONVERSATIONS:
        prims = _conversation(record, spec, w, h)
    elif role == 'flow.annotation':
        lines = wrap(spec.title, w - 24, 13)
        prims = [s.line([(14, 0), (0, 0), (0, h), (14, h)], s.ink_of(spec), 1.4),
                 *[s.label(t, 10, h / 2 + 4.5 + (i - (len(lines) - 1) / 2) * 18, 13) for i, t in enumerate(lines)]]
    elif role == 'flow.group':                                                   # the group never covers what lies in it
        prims = [s.rounded(0.0, 0.0, w, h, 8, None, s.ink_of(spec), 1.4, '8 3 2 3'), s.label(s.cut(spec.title, w - 20, 12, 600), 10, 17, 12, weight=600)]
    else:
        return None
    return s.item(record, spec, x, y, w, h, prims)


def plan(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
         document: Mapping[str, Any] | None = None, diagnostics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    out = s.start(elements, relations, appearance)
    s.captions(relations, out)
    for r in relations:
        if r.role == 'bpmn.messageflow':                                         # ``rendering-relations.md`` section 3: a circle at the source as well
            s.fill(out, r.id, {'stroke': {'source_mark': 'circle'}}, r.props)
        # a broad line under the thin page-coloured one ``finish`` draws makes the double line
        elif r.role == 'bpmn.conversationlink':
            s.fill(out, r.id, {'stroke': {'weight': 5}}, r.props)
            if s.path(out.get(r.id), 'route') is None:
                s.fill(out, r.id, {'route': {'routing': 'straight'}})
    known = {r.id: r for r in elements}
    sizes = s.measure(elements, out, view, document, size)
    hosts = {r.id: host for r in elements if r.role in EVENTS and s.meta(r, 'x_event').get('position') == 'boundary'
             and (host := s.reference(s.meta(r, 'x_event').get('on'))) in known and known[host].role in (*ACTIVITIES, 'flow.choreotask')}
    groups = {r.id: inside for r in elements
              if r.role == 'flow.group' and (inside := [m for m in s.references(r.props.get('members')) if m in known and m != r.id])}
    free = [r for r in elements if r.id not in hosts and r.id not in groups]
    # a boundary event's flow starts at its activity, so that what follows stands after the activity
    ends = [parse.Record('relation', r.id, r.role, {}, [hosts.get(r.endpoints[0], r.endpoints[0]), hosts.get(r.endpoints[1], r.endpoints[1])])
            for r in relations if len(r.endpoints) >= 2]
    boxes = s.place(free, ends, out, view, sizes)
    on: dict[str, list[str]] = {}
    for event, host in hosts.items():
        on.setdefault(host, []).append(event)
    for host, events in on.items():
        x, y, w, h = boxes[host]
        for k, event in enumerate(events):
            ew, eh = sizes[event]
            boxes[event] = (x + w * (k + 1) / (len(events) + 1) - ew / 2, y + h - eh / 2, ew, eh)
    for event in hosts:
        for r in relations:
            if r.endpoints[:1] == [event] and r.role != 'bpmn.association':
                s.join(out, r.id, ('south', 0.5), None)
    for group, inside in groups.items():
        found = [boxes[m] for m in inside if m in boxes]
        if found:
            x0, y0 = min(b[0] for b in found) - 20, min(b[1] for b in found) - 28
            boxes[group] = (x0, y0, max(b[0] + b[2] for b in found) + 20 - x0, max(b[1] + b[3] for b in found) + 34 - y0)
            s.fill(out, group, {'size': {'width': boxes[group][2], 'height': boxes[group][3]}})
    s.settle(out, boxes)
    return out


def finish(nodes: Sequence[Any], relations: Sequence[parse.Record], document: Mapping[str, Any], view: parse.Record) -> list[dict[str, Any]]:
    """The thin line in the page colour that makes a conversation link a double line."""
    from . import edges
    at = {n.id: n for n in nodes}
    page = s.path(view.props, 'background', 'color')
    use = {u['target']: u['props'] for u in view.uses}
    out = []
    for r in s.linked(relations, at):
        if r.role == 'bpmn.conversationlink' and r.endpoints[0] != r.endpoints[1] and s.path(use.get(r.id), 'route') is None:
            a, _side = edges._end_point(at[r.endpoints[0]], at[r.endpoints[1]])
            b, _side = edges._end_point(at[r.endpoints[1]], at[r.endpoints[0]])
            out.append(s.overlay(r.id, (min(a[0], b[0]), min(a[1], b[1]), abs(a[0] - b[0]), abs(a[1] - b[1])),
                                 [s.line([a, b], page if isinstance(page, str) else '#ffffff', 2)], 'relations'))
    return out
