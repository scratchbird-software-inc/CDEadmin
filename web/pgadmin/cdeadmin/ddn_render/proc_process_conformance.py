##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Process conformance, ``process.conformance@1`` (the rules in ``PROCESS-CONFORMANCE-RULES.md``, the drawing in ``rendering-process-conformance.md``).

A model the author wrote (states and the steps between them) drawn as a small state diagram, and the cases of an authored event log replayed against it
from the initial state, one event after the other. A case conforms, stops at its first invalid event or is incomplete. Nothing is aligned, repaired,
inferred or scored. The diagram has a fixed arrangement: a state stands in the column of its fewest steps from the initial state."""

from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (ACCENT_DARK, DEEP, GAP, GREY, HEAVY, LEFT, MAX_ACTIVITIES, MAX_CASES, MAX_EVENTS, OUTLINE, SLATE, TOP, WHITE, Case, Cell,
                                  Event, Log, arrow_head, bottom, caption_strip, event_of, heading, is_dark, lists_and_notes, member_ids, paragraph, plural,
                                  read_log, table, whole, widest, written)
from .proc_support import make_issue, squash_text, wrap_text

Point = tuple[float, float]
MAX_STATES, MAX_STEPS = 16, 40
AUTHOR = ("The model and the events are the author's. Each case is replayed from the initial state, one event after the other; "
          "nothing is aligned, repaired or scored.")
LEGEND = 'A dot and an arrow mark the initial state; a double border marks a final state.'
AFTER = 'An activity must match a step from the state the case is in, letter for letter. The result says what the replay found, nothing more.'
CONFORMS, INVALID, INCOMPLETE, NOT_REPLAYED = 'conforms', 'first invalid event', 'incomplete', 'not replayed'
COLUMNS = (('Case', 120, False), ('Events', 70, True), ('Trace', 300, False), ('Result', 150, False), ('Detail', 280, False))
# fill, fill under a theme marked dark, outline, dash
RESULTS = {CONFORMS: ('#dcfce7', '#1a3d2b', '#16a34a', None), INVALID: ('#fee2e2', '#5b1f1f', '#dc2626', None),
           INCOMPLETE: ('#fef3c7', '#4a3410', '#d97706', None),
           NOT_REPLAYED: (HEAVY, DEEP, OUTLINE, '4 3')}
FIELDS = ('case', 'activity', 'at', 'start', 'initial', 'final', 'note')
UNUSED = {'state': ('case', 'activity', 'at', 'start'), 'event': ('initial', 'final')}
STATE_GAP, LOOP_ROOM, LANE_STEP = 48.0, 36.0, 24.0
NO_STATE = 'an element that is not a state'


@dataclass
class State:
    key: str
    title: str
    initial: bool
    final: bool
    note: str


@dataclass
class Step:
    key: str
    source: str
    target: str
    activity: str
    note: str


@dataclass
class Model:
    """The states and steps read, the log, and what is not drawn."""
    states: list[State] = field(default_factory=list)
    steps: list[Step] = field(default_factory=list)
    log: Log = field(default_factory=lambda: Log([], []))
    left_out: list[str] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)

    @property
    def initial(self) -> State | None:
        """The initial state, when the model has exactly one."""
        own = [x for x in self.states if x.initial]
        return own[0] if len(own) == 1 else None

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-PCONFORMANCE-' + code, message, key, **flags))


def _event_reason(e: Event) -> str:
    cannot = 'The time "%s" cannot be read. Use YYYY-MM-DD, YYYY-MM-DDTHH:MM or YYYY-MM-DDTHH:MM:SS.'
    return {'time': cannot % e.at, 'start-time': cannot % e.start, 'order': 'The start time is after the finish time.',
            'limit-events': 'At most %d events are read.' % MAX_EVENTS, 'limit-cases': 'At most %d cases are read.' % MAX_CASES,
            'limit-activities': 'At most %d activities are read.' % MAX_ACTIVITIES}[e.reason]


def _event_name(e: Event) -> str:
    return '%s / %s%s' % (e.case or 'no case', e.activity or 'no activity', ' at ' + e.at if e.at else '')


def analyse(elements: Sequence[parse.Record], relations: Sequence[parse.Record], title: str) -> Model:
    """Read the states, the events and the steps, and check them."""
    model = Model()
    events: list[Event] = []
    seen: set[str] = set()
    objects = [e for e in elements if e.role == 'object']
    if not title:
        model.issue('TITLE', 'The view has no title', None, incomplete=True)
    for e in objects:
        meta = s.metadata(e, 'x_pconformance')
        have = {name: written(meta.get(name)) for name in ('kind', *FIELDS)}
        name, kind = written(e.props.get('title')), have['kind']
        listed = lambda names: ', '.join('%s %s' % (n, have[n]) for n in names if have[n])
        in_brackets = lambda text: ' (%s)' % text if text else ''
        for inner in member_ids(e):
            model.issue('OUTSIDE', 'This element is written inside an element: states and events stand side by side', inner, error=True)
        if kind not in UNUSED:
            if kind:
                model.issue('KIND', 'The kind of an element must be event or state, not %s' % kind, e.id, error=True)
                model.left_out.append('%s (%s)' % (name or 'Untitled', ', '.join(t for t in ('kind written: ' + kind, listed(FIELDS)) if t)))
            else:
                model.issue('KIND', 'This element has no kind: it is not drawn', e.id, incomplete=True)
                model.left_out.append('No kind written: %s%s' % (name or 'Untitled', in_brackets(listed(FIELDS))))
            continue
        for unused in UNUSED[kind]:
            if have[unused]:
                by = 'a state' if kind == 'state' else 'an event'
                model.issue('KIND', 'The field %s is not used by %s' % (unused, by), e.id)
                model.left_out.append('%s: %s %s (not used by %s)' % (name or 'Untitled', unused, have[unused], by))
        if kind == 'event':
            event = event_of(e, 'x_pconformance')
            events.append(event)
            if name:
                model.issue('EVENT', 'The title of an event is not used', e.id)
                model.left_out.append('Event title not drawn: %s (event %s / %s)' % (name, event.case or 'no case', event.activity or 'no activity'))
            continue
        for flag in ('initial', 'final'):
            if have[flag] not in ('', 'yes'):
                model.issue('STATE', 'Write %s yes or leave it out: "%s" is not read' % (flag, have[flag]), e.id, error=True)
        note = in_brackets(listed(['note']))
        if not name:
            model.issue('STATE', 'This state has no title: it is left out', e.id, incomplete=True)
            model.left_out.append('A state with no title' + in_brackets(listed(('initial', 'final', 'note'))))
        elif squash_text(name) in seen:
            model.issue('STATE', 'Two states have the title %s: the second is left out' % name, e.id, error=True)
            model.left_out.append('State left out (same title as another): %s%s' % (name, note))
        elif len(model.states) >= MAX_STATES:
            model.issue('STATE', 'At most %d states are read: this one is left out' % MAX_STATES, e.id, error=True)
            model.left_out.append('State not read (more than %d states): %s%s' % (MAX_STATES, name, note))
        else:
            seen.add(squash_text(name))
            model.states.append(State(e.id, name, have['initial'] == 'yes', have['final'] == 'yes', have['note']))
    _read_events(model, events)
    _read_steps(model, relations)
    initial = sum(1 for x in model.states if x.initial)
    if not objects:
        model.issue('EMPTY', 'Nothing is written', None)
    elif not model.states:
        if events:
            model.issue('MODEL', 'Events are written but no state', None, incomplete=True)
    else:
        if not initial:
            model.issue('MODEL', 'The model has no initial state: no case is replayed', None, incomplete=True)
        elif initial > 1:
            model.issue('MODEL', 'The model has %d initial states: no case is replayed' % initial, None, error=True)
        if not any(x.final for x in model.states):
            model.issue('MODEL', 'The model has no final state', None, incomplete=True)
    return model


def _read_events(model: Model, events: Sequence[Event]) -> None:
    model.log = read_log(events)
    for e in events:
        if not e.reason:
            continue
        note = ': ' + e.note if e.note else ''
        if e.reason == 'missing':
            model.issue('EVENT', 'This event has no %s: it is not read' % ', no '.join('time (at)' if n == 'at' else n for n in e.absent), e.key,
                        incomplete=True)
            model.left_out.append('Event not read (something is not written): %s%s' % (_event_name(e), note))
        else:
            model.issue('EVENT', 'This event is not read: ' + _event_reason(e), e.key, error=True)
            model.left_out.append('Event not read: %s: %s%s' % (_event_name(e), _event_reason(e), note))


def _read_steps(model: Model, relations: Sequence[parse.Record]) -> None:
    titles = {x.key: x.title for x in model.states}
    taken: set[tuple[str, str]] = set()
    for link in relations:
        meta = s.metadata(link, 'x_pconformance')
        kind, activity, note = (written(meta.get(name)) for name in ('kind', 'activity', 'note'))
        a, b = (*link.endpoints, '', '')[:2]
        why, flags = '', {'error': True}
        if link.role != 'assoc' or kind not in ('', 'step'):
            why = 'A step is an assoc connector of the kind step'
        elif a not in titles or b not in titles:
            why = 'A step goes from a state to a state'
        elif not activity:
            why, flags = 'This step has no activity', {'incomplete': True}
        elif (a, activity) in taken:
            why = 'The state %s has two steps with the activity %s' % (titles[a], activity)
        elif len(model.steps) >= MAX_STEPS:
            why = 'At most %d steps are read' % MAX_STEPS
        if why:
            model.issue('STEP', why + ': it is not read', link.id, **flags)
            model.left_out.append('Step not read: %s to %s%s%s' % (titles.get(a, NO_STATE), titles.get(b, NO_STATE),
                                                                   ' (activity %s)' % activity if activity else '', ': ' + note if note else ''))
            continue
        taken.add((a, activity))
        model.steps.append(Step(link.id, a, b, activity, note))


def replay(model: Model) -> list[tuple[Case, str, str]]:
    """Each case with its result and the detail."""
    start = model.initial
    if start is None:
        why = 'No states written' if not model.states else 'More than one initial state' if any(x.initial for x in model.states) else 'No initial state'
        return [(case, NOT_REPLAYED, why) for case in model.log.cases]
    states = {x.key: x for x in model.states}
    moves = {(t.source, t.activity): states[t.target] for t in model.steps}
    out = []
    for case in model.log.cases:
        at = start
        for k, activity in enumerate(case.trace, 1):
            after = moves.get((at.key, activity))
            if after is None:
                out.append((case, INVALID, 'Event %d (%s) in state %s: no step with this activity' % (k, activity, at.title)))
                break
            at = after
        else:
            out.append((case, CONFORMS, 'Ended in ' + at.title) if at.final else (case, INCOMPLETE, 'Ended in %s, which is not a final state' % at.title))
    return out


def caption(model: Model, results: Sequence[tuple[Case, str, str]]) -> str:
    count = lambda word: sum(1 for _c, result, _d in results if result == word)
    text = '%s, %s, %s in %s: ' % (plural(len(model.states), 'state'), plural(len(model.steps), 'step'), plural(len(model.log.events), 'event'),
                                   plural(len(results), 'case'))
    text += ', '.join('%s %d' % (word, count(word)) for word in (CONFORMS, INVALID, INCOMPLETE))
    return text + (', %s %d' % (NOT_REPLAYED, count(NOT_REPLAYED)) if count(NOT_REPLAYED) else '')


# The state diagram ----------------------------------------------------------------------------------------------------------------------------------


@dataclass
class Arrow:
    """The steps between one ordered pair of states."""
    source: str
    target: str
    label: str
    kind: str = ''
    out_track: float = 0.0
    in_track: float = 0.0
    lane: int = 0


@dataclass
class Plan:
    """The arrangement of a model: the columns of states, the arrows and the sizes."""
    columns: list[list[str]]
    arrows: list[Arrow]
    width: float
    height: float
    gap: float
    lines: dict[str, list[str]]

    @property
    def wide(self) -> float:
        return len(self.columns) * (self.width + self.gap)


def ranks(model: Model) -> dict[str, int]:
    """The fewest steps from the initial state, in the order the search reaches the states; a state that is not reached starts a search of its own."""
    after: dict[str, list[str]] = defaultdict(list)
    for t in model.steps:
        if t.source != t.target:
            after[t.source].append(t.target)
    if model.initial is not None:
        starts = [model.initial.key]
    else:
        entered = {b for own in after.values() for b in own}
        starts = [x.key for x in model.states if x.key not in entered] or [x.key for x in model.states[:1]]
    rank: dict[str, int] = {}
    for first in (starts, *([x.key] for x in model.states)):
        queue = deque(k for k in first if k not in rank)
        rank.update((k, 0) for k in queue)
        while queue:
            at = queue.popleft()
            for b in after[at]:
                if b not in rank:
                    rank[b] = rank[at] + 1
                    queue.append(b)
    return rank


def plan(model: Model) -> Plan:
    rank = ranks(model)
    columns: list[list[str]] = [[] for _ in range(max(rank.values()) + 1)]
    for key, r in rank.items():
        columns[r].append(key)
    lines = {x.key: wrap_text(x.title, 132, 12) for x in model.states}
    width = max(96.0, 16.0 + max(whole(t, 12) for own in lines.values() for t in own))
    height = max(40.0, 12.0 + 15 * max(map(len, lines.values())))
    pairs: dict[tuple[str, str], list[str]] = {}
    for t in model.steps:
        pairs.setdefault((t.source, t.target), []).append(t.activity)
    arrows = [Arrow(a, b, ', '.join(own)) for (a, b), own in pairs.items()]
    gap = 88.0
    for w in arrows:
        grows = rank[w.target] - rank[w.source]
        w.kind = 'self' if w.source == w.target else 'forward' if grows == 1 else 'same' if grows == 0 else 'lane'
        if w.kind in ('forward', 'same'):
            gap = max(gap, (24.0 if w.kind == 'forward' else 44.0) + whole(w.label, 11))
    gaps: dict[int, list[tuple[Arrow, str]]] = defaultdict(list)                # the vertical runs in the gap right of each column
    for w in arrows:
        a, b = rank[w.source], rank[w.target]
        if w.kind == 'same':
            gaps[a] += [(w, 'out_track'), (w, 'in_track')]                          # drawn on the first; its end takes a track as well
        elif w.kind == 'lane':
            gaps[a if b > a else a - 1].append((w, 'out_track'))
            gaps[b - 1 if b > a else b].append((w, 'in_track'))
    for column, ends in gaps.items():
        step = min(8.0, (gap - 24) / max(1, len(ends) - 1))
        for j, (w, name) in enumerate(ends):
            setattr(w, name, LEFT + column * (width + gap) + width + 12 + j * step)
    for k, w in enumerate(sorted((w for w in arrows if w.kind == 'lane'), key=lambda w: abs(rank[w.target] - rank[w.source]))):
        w.lane = k
    return Plan(columns, arrows, width, height, gap, lines)


def _route(points: Sequence[Point]) -> str:
    """A path of horizontal and vertical runs."""
    d = 'M%s,%s' % (s._n(points[0][0]), s._n(points[0][1]))
    for (x0, _y0), (x, y) in zip(points, points[1:]):
        d += 'H' + s._n(x) if x != x0 else 'V' + s._n(y)
    return d


def _free(box: tuple[float, float, float, float], placed: Sequence[tuple[float, float, float, float]]) -> bool:
    return all(box[0] >= p[0] + p[2] + 2 or p[0] >= box[0] + box[2] + 2 or box[1] >= p[1] + p[3] + 2 or p[1] >= box[1] + box[3] + 2 for p in placed)


def draw_model(model: Model, own: Plan, top: float, colour: str = SLATE) -> tuple[list[dict[str, Any]], float]:
    """The states, the lines, the labels and the initial dot; also the bottom of the diagram."""
    w, h = own.width, own.height
    lanes = sum(1 for a in own.arrows if a.kind == 'lane')
    loop = LOOP_ROOM if any(a.kind == 'self' for a in own.arrows) else 0.0
    first = top + loop + (31 + LANE_STEP * (lanes - 1) if lanes else 0.0)
    column_h = lambda n: n * h + (n - 1) * STATE_GAP
    model_h = max(column_h(len(c)) for c in own.columns)
    at: dict[str, Point] = {}
    for r, column in enumerate(own.columns):
        for j, key in enumerate(column):
            at[key] = (LEFT + r * (w + own.gap), first + (model_h - column_h(len(column))) / 2 + j * (h + STATE_GAP))
    items = []
    for state in model.states:
        x, y = at[state.key]
        prims = [s.rounded(x, y, w, h, WHITE, colour, 8, 1.5)]
        if state.final:
            prims.append(s.rounded(x + 3, y + 3, w - 6, h - 6, 'none', colour, 6, 1))
        lines = own.lines[state.key]
        prims += [s.label(t, x + w / 2, y + h / 2 + 4 + 15 * (k - (len(lines) - 1) / 2), 12, **{'font-weight': 600, 'text-anchor': 'middle'}) for k,
                  t in enumerate(lines)]
        items.append(s.item('view', (x, y, w, h), prims))
    boxes: dict[int, tuple[float, float, float, float]] = {}
    for i, a in enumerate(own.arrows):
        (x0, y0), (x1, y1) = at[a.source], at[a.target]
        size = whole(a.label, 11)
        if a.kind == 'forward':
            points, direction = [(x0 + w, y0 + h / 2), (x1, y1 + h / 2)], None
        elif a.kind == 'self':
            cx = x0 + w / 2
            points, direction = [(cx - 12, y0), (cx - 12, y0 - 14), (cx + 12, y0 - 14), (cx + 12, y0)], (0.0, 1.0)
            boxes[i] = (cx - size / 2, y0 - 33, size, 16.0)
        else:
            out_y, in_y = y0 + h / 2 + 10, y1 + h / 2 + 10
            grows = x1 > x0
            start, end = x0 + w if a.kind == 'same' or grows else x0, x1 if grows else x1 + w
            direction = (1.0, 0.0) if grows else (-1.0, 0.0)
            if a.kind == 'same':
                points = [(start, out_y), (a.out_track, out_y), (a.out_track, in_y), (end, in_y)]
                boxes[i] = (a.out_track + 6, (out_y + in_y) / 2 - 8, size, 16.0)
            else:
                lane = first - loop - 12 - LANE_STEP * a.lane
                points = [(start, out_y), (a.out_track, out_y), (a.out_track, lane), (a.in_track, lane), (a.in_track, in_y), (end, in_y)]
                boxes[i] = ((a.out_track + a.in_track) / 2 - size / 2, lane - 19, size, 16.0)
        tip = points[-1]
        if direction is None:
            length = math.hypot(tip[0] - points[0][0], tip[1] - points[0][1])
            direction = ((tip[0] - points[0][0]) / length, (tip[1] - points[0][1]) / length)
        neck = (tip[0] - 10 * direction[0], tip[1] - 10 * direction[1])
        if a.kind == 'self':
            neck = (tip[0], tip[1] + 10)                                      # the reference drawings run the line of a loop 10 past the edge, under its head
        line = s.line(points[0], neck, colour, 1.5) if a.kind == 'forward' else s.path(_route([*points[:-1], neck]), 'none', colour, 1.5)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        items.append(s.item('view', (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), [line, arrow_head(tip, direction, colour)]))
    for i, a in enumerate(own.arrows):
        if a.kind != 'forward':
            continue
        (x0, y0), (x1, y1) = at[a.source], at[a.target]
        size = whole(a.label, 11)
        place = lambda t: (x0 + w + (x1 - x0 - w) * t - size / 2, y0 + h / 2 + (y1 - y0) * t - 8, size, 16.0)
        fits = (place(t) for t in (0.5, 0.35, 0.65, 0.2, 0.8))
        boxes[i] = next((b for b in fits if b[0] >= x0 + w + 4 and b[0] + b[2] <= x1 - 4 and _free(b, list(boxes.values()))), place(0.5))
    for i, a in enumerate(own.arrows):
        x, y, width, height = boxes[i]
        items.append(s.item('view', boxes[i], [s.rounded(x, y, width, height, WHITE, GREY, 4, 1),
                                               s.label(a.label, x + width / 2, y + 12, 11, **{'text-anchor': 'middle'})]))
    low = first + model_h
    if model.initial is not None:
        x, y = at[model.initial.key]
        cx, foot = x + w / 2, y + h
        items.append(s.item('view', (cx - 5, foot, 10.0, 31.0), [
            s.oval(cx - 5, foot + 21, 10, 10, colour, colour, 1), s.line((cx, foot + 21), (cx, foot + 10), colour, 1.5),
            arrow_head((cx, foot), (0.0, -1.0), colour)]))
        low += 39
    return items, low


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    title = written(view.props.get('title'))
    model = analyse(elements, relations, title)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in model.issues)
    if not elements:
        return [], None
    results = replay(model)
    dark = is_dark(view)
    rows = []
    for case, result, detail in results:
        light, deep, outline, dash = RESULTS[result]
        rows.append([Cell(case.name, 600), Cell(str(len(case.events)), centre=True), Cell(' > '.join(case.trace)),
                     Cell(result, 600, False, deep if dark else light, outline, 1.5, dash),
                     Cell(detail)])
    sizes = [max(float(least), 12 + max(widest([name], 11), widest([r[c].text for r in rows], 12))) for c, (name, least, _number) in enumerate(COLUMNS)]
    own = plan(model) if model.states else None
    strip = caption(model, results)
    wide = max(760.0, sum(sizes), whole(strip, 13) + 16.0, own.wide if own else 0.0)
    head = wrap_text('Process: ' + (title or 'not written'), wide, 16)
    items = [s.item('view', (LEFT, TOP, wide, 21.0 * len(head)), [s.label(t, LEFT, TOP + 16 + 21 * k, 16, **{'font-weight': 700}) for k, t in enumerate(head)])]
    items.append(caption_strip(strip, bottom(items[-1]) + 8))
    items.append(paragraph(AUTHOR, bottom(items[-1]) + 6, wide, wide))
    y = bottom(items[-1])
    if own:
        items.append(heading('Model', y + GAP))
        drawn, low = draw_model(model, own, bottom(items[-1]) + 6, ACCENT_DARK if dark else SLATE)
        items += [*drawn, paragraph(LEGEND, low + 8, wide, wide)]
        y = bottom(items[-1])
    if rows:
        items += table(y + GAP, sizes, 'Cases replayed against the model', [c[0] for c in COLUMNS], rows, [c[2] for c in COLUMNS], middle=True)
        items.append(paragraph(AFTER, bottom(items[-1]) + 8, wide, wide))
        y = bottom(items[-1])
    names = {x.key: x.title for x in model.states}
    notes = ['State %s: %s' % (x.title, x.note) for x in model.states if x.note]
    notes += ['Step %s from %s to %s: %s' % (t.activity, names[t.source], names[t.target], t.note) for t in model.steps if t.note]
    notes += ['Event %s: %s' % (_event_name(e), e.note) for e in model.log.events if e.note]
    return items + lists_and_notes(view, elements, (('Notes', notes), ('Not drawn', model.left_out)), y, wide), None
