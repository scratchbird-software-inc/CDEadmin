##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Process discovery from events, ``process.discovery@1`` (the rules in ``PROCESS-DISCOVERY-RULES.md``, the drawing in ``rendering-process-discovery.md``).

What an authored event log shows: a directly-follows graph (a box for each activity, an arrow with a count for each pair of activities that stood one after
the other in a case) and the tables of the activities, the observed variants and the cases. It counts what was observed; it builds no model of the process
and looks for no cause. The graph has the fixed arrangement of its chapter: a depth-first walk marks the arrows that go back, and the longest path over the
others gives the rows."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (ACCENT_DARK, DEEP, GAP, GREY, HEAVY, LEFT, MAX_ACTIVITIES, MAX_CASES, MAX_EVENTS, OUTLINE, SLATE, WHITE, Cell, Event, Log,
                                  arrow_head, bottom, caption_strip, event_of, heading, is_dark, lists_and_notes, paragraph, plural, read_log, table, texts,
                                  variants, whole, widest, written)
from .proc_support import make_issue, round2, squash_text, wrap_text

SENTENCE = 'Observed in this log; not a model of the process'
READING = ('An arrow joins an activity to the one that came directly after it in a case; its number is how many times, a thicker line is more times, '
           'and a dashed line goes '
           'back to the activity itself or to one above it.')
WIDTH = 720.0
NODE_MIN, BOX_GAP, ROW_GAP, LANE = 130.0, 72.0, 64.0, 14.0
REASONS = {'time': 'finish time not read', 'start-time': 'start time not read', 'order': 'start time after the finish time',
           'limit-events': 'over the limit of %d events' % MAX_EVENTS,
           'limit-cases': 'over the limit of %d cases' % MAX_CASES, 'limit-activities': 'over the limit of %d activities' % MAX_ACTIVITIES}
ABSENT = {'case': 'no case written', 'activity': 'no activity written', 'at': 'no finish time written'}


@dataclass
class Arrow:
    """A pair of activities that stood one after the other, by their numbers, and how it is drawn: straight, skip, back or self."""
    source: int
    target: int
    count: int
    kind: str = 'straight'
    out_x: float = 0.0
    in_x: float = 0.0
    lane: int = 0


@dataclass
class Graph:
    activities: list[str]
    events: Counter[str]
    starts: Counter[str]
    ends: Counter[str]
    arrows: list[Arrow]
    row: list[int]


def share(n: int, d: int) -> str:
    """A number of cases with its share in whole percent, a half rounded up."""
    return '%d (%d%%)' % (n, (200 * n + d) // (2 * d) if d else 0)


def _carried(e: Event) -> str:
    parts = [(name, getattr(e, name)) for name in ('title', 'case', 'activity', 'at', 'start')]
    return (', '.join('%s %s' % p for p in parts if p[1]) or 'nothing else written') + (': ' + e.note if e.note else '')


def analyse(elements: Sequence[parse.Record], relations: Sequence[parse.Record]) -> tuple[Log, list[str], list[dict[str, Any]]]:
    """Read the log; also the lines of what is not drawn and the diagnostics."""
    issues: list[dict[str, Any]] = []
    left_out: list[str] = []
    issue = lambda *args, **flags: issues.append(make_issue('SBN-PDISCOVERY-' + args[0], *args[1:], **flags))
    for what, records in (('container', [e for e in elements if e.role == 'container']), ('relation', relations)):
        for r in records:
            issue('OUTSIDE', 'This type has no %s: it is not read' % what, r.id, error=True)
            left_out.append('Not read (a %s): %s' % (what, written(r.props.get('title')) or 'no title'))
    entries: list[tuple[Event, str]] = []
    for e in elements:
        if e.role != 'object':
            continue
        kind, why = written(s.metadata(e, 'x_pdiscovery').get('kind')), ''
        if not kind:
            why = 'no kind written'
            issue('KIND', 'This object has no kind: it is not read', e.id, incomplete=True)
        elif kind != 'event':
            why = 'kind written: ' + kind
            issue('KIND', 'The kind of an object must be event, not %s: it is not read' % kind, e.id, error=True)
        entries.append((event_of(e, 'x_pdiscovery'), why))
    log = read_log([e for e, why in entries if not why])
    for e, why in entries:
        if why:
            left_out.append('Not read (%s): %s' % (why, _carried(e)))
        elif e.reason == 'missing':
            reasons = ', '.join(ABSENT[name] for name in e.absent)
            issue('EVENT', 'This event is not read: ' + reasons, e.key, incomplete=True)
            left_out.append('Event not read (%s): %s' % (reasons, _carried(e)))
        elif e.reason:
            issue('LIMIT' if e.reason.startswith('limit') else 'EVENT', 'This event is not read: ' + REASONS[e.reason], e.key, error=True)
            left_out.append('Event not read (%s): %s' % (REASONS[e.reason], _carried(e)))
    for what in ('case', 'activity'):
        seen: dict[str, str] = {}
        told: set[str] = set()
        for e in log.events:
            name = getattr(e, what)
            first = seen.setdefault(squash_text(name), name)
            if first != name and name not in told:
                told.add(name)
                issue('SIMILAR', '"%s" and "%s" differ only in capital letters or spacing: they are counted as two' % (first, name), e.key)
    written_before: set[tuple[str, str, int]] = set()
    for e in log.events:
        if (e.case, e.activity, e.finish) in written_before:
            issue('DUPLICATE', 'This event has the same case, activity and finish time as an earlier one: both are counted', e.key)
        written_before.add((e.case, e.activity, e.finish))
    for case in log.cases:
        for a, b in zip(case.events, case.events[1:]):
            if a.finish == b.finish and a.activity != b.activity:
                issue('TIE', 'Two events of case %s have the same finish time: the order written is used' % case.name, b.key)
    if not log.events:
        issue('EMPTY', 'No event is read', None)
    titled, started = sum(1 for e in log.events if e.title), sum(1 for e in log.events if e.start)
    if titled:
        left_out.append('Event titles are not drawn (%s read %s one); an event is read from its case, activity and times'
                        % (plural(titled, 'event'), 'has' if titled == 1 else 'have'))
    if started:
        left_out.append('Start times are not used in this view (%s read %s one)' % (plural(started, 'event'), 'carries' if started == 1 else 'carry'))
    return log, left_out, issues


def graph_of(log: Log) -> Graph:
    """Count the activities and the pairs, find the arrows that go back by a depth-first walk, and give every activity its row by the longest path over the
    others."""
    activities = list(dict.fromkeys(e.activity for e in log.events))
    number = {a: i for i, a in enumerate(activities)}
    pairs: Counter[tuple[int, int]] = Counter()
    for case in log.cases:
        pairs.update((number[a], number[b]) for a, b in zip(case.trace, case.trace[1:]))
    arrows = [Arrow(a, b, n) for (a, b), n in pairs.items()]
    graph = Graph(activities, Counter(e.activity for e in log.events), Counter(c.trace[0] for c in log.cases), Counter(c.trace[-1] for c in log.cases), arrows,
                  [0] * len(activities))
    leaving: dict[int, list[Arrow]] = defaultdict(list)
    for arrow in sorted(arrows, key=lambda w: w.target):
        leaving[arrow.source].append(arrow)
    OPEN, DONE = 1, 2
    state = [0] * len(activities)
    finished: list[int] = []                                                  # each activity after every one it leads forward to
    first = sorted(range(len(activities)), key=lambda i: not graph.starts[activities[i]])
    for root in first:
        if state[root]:
            continue
        state[root] = OPEN
        walk = [(root, iter(leaving[root]))]
        while walk:
            at, rest = walk[-1]
            arrow = next(rest, None)
            if arrow is None:
                state[at] = DONE
                finished.append(at)
                walk.pop()
            elif state[arrow.target] == OPEN:
                arrow.kind = 'self' if arrow.target == at else 'back'
            elif not state[arrow.target]:
                state[arrow.target] = OPEN
                walk.append((arrow.target, iter(leaving[arrow.target])))
    for at in reversed(finished):
        for arrow in leaving[at]:
            if arrow.kind == 'straight':
                graph.row[arrow.target] = max(graph.row[arrow.target], graph.row[at] + 1)
    for arrow in arrows:
        if arrow.kind == 'straight' and graph.row[arrow.target] - graph.row[arrow.source] > 1:
            arrow.kind = 'skip'
    for kind in ('skip', 'back'):
        for k, arrow in enumerate(sorted((w for w in arrows if w.kind == kind), key=lambda w: abs(graph.row[w.target] - graph.row[w.source]))):
            arrow.lane = k
    return graph


def _ports(graph: Graph, x: Sequence[float], width: float) -> None:
    """Spread the arrows that leave an activity along its bottom edge and those that enter it along its top edge, in the order of the activities at the
    other end."""
    for near, far, port in (('source', 'target', 'out_x'), ('target', 'source', 'in_x')):
        sides: dict[int, list[Arrow]] = defaultdict(list)
        for arrow in sorted((w for w in graph.arrows if w.kind != 'self'), key=lambda w: (graph.row[getattr(w, far)], getattr(w, far))):
            sides[getattr(arrow, near)].append(arrow)
        for node, own in sides.items():
            for j, arrow in enumerate(own):
                setattr(arrow, port, x[node] + width * (j + 1) / (len(own) + 1))


def _arrow_item(route: str, tip: tuple[float, float], direction: tuple[float, float], arrow: Arrow, most: int, label: tuple[float, float],
                points: Sequence[tuple[float, float]],
                colour: str) -> dict[str, Any]:
    width = whole(str(arrow.count), 12)
    lx, ly = label
    prims = [s.path(route, 'none', colour, round2(1 + 3 * arrow.count / most), '6 3' if arrow.kind in ('back', 'self') else None),
             arrow_head(tip, direction, colour),
             s.rounded(lx - width / 2, ly - 9, width, 18, WHITE, GREY, 4, 1),
             s.label(str(arrow.count), lx, ly + 4, 12, **{'font-weight': 700, 'text-anchor': 'middle'})]
    xs = [p[0] for p in points] + ([lx + width / 2] if arrow.kind == 'self' else [lx - 20, lx + 20])
    ys = [p[1] for p in points]
    return s.item('view', (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), prims)


def draw_graph(graph: Graph, top: float, dark: bool = False) -> tuple[list[dict[str, Any]], float, float]:
    """The boxes and then the arrows; also the bottom of the graph and its width."""
    small = {a: ['%s %d' % (name, n[a]) for name, n in (('Events', graph.events), ('Starts', graph.starts), ('Ends', graph.ends)) if n[a]]
             for a in graph.activities}
    node_w = max([NODE_MIN, 24 + widest(graph.activities, 13), *(24.0 + whole(t, 11) for own in small.values() for t in own)])
    names = {a: wrap_text(a, node_w - 24, 13) for a in graph.activities}
    node_h = 12 + 17 * max(map(len, names.values())) + 2 + 14 * max(map(len, small.values()))
    backs, skips, selves = (sum(1 for w in graph.arrows if w.kind == kind) for kind in ('back', 'skip', 'self'))
    pad_y, lane_l = (48.0, 40 + LANE * backs) if backs else (0.0, 0.0)
    reserve = max(60 + LANE * skips if skips else 0.0, 56.0 if selves else 0.0)
    rows: dict[int, list[int]] = defaultdict(list)
    for i, r in enumerate(graph.row):
        rows[r].append(i)
    row_width = lambda n: n * node_w + (n - 1) * BOX_GAP
    rows_w = max(row_width(len(own)) for own in rows.values())
    area = LEFT + lane_l
    x, y = [0.0] * len(graph.row), [top + pad_y + r * (node_h + ROW_GAP) for r in graph.row]
    for own in rows.values():
        for j, i in enumerate(own):
            x[i] = area + (rows_w - row_width(len(own))) / 2 + j * (node_w + BOX_GAP)
    items = []
    for i, a in enumerate(graph.activities):
        items.append(s.item('view', (x[i], y[i], node_w, node_h), [
            s.rounded(x[i], y[i], node_w, node_h, DEEP if dark else HEAVY, OUTLINE, 8, 1.5),
            *texts(names[a], x[i] + 12, y[i] + 19, 13, 17, **{'font-weight': 700}),
            *texts(small[a], x[i] + 12, y[i] + 6 + 17 * len(names[a]) + 2 + 11, 11, 14)]))
    _ports(graph, x, node_w)
    colour = ACCENT_DARK if dark else SLATE
    most = max((w.count for w in graph.arrows), default=1)
    straight: Counter[int] = Counter()
    for w in graph.arrows:
        if w.kind == 'self':
            right, ya, yb = x[w.source] + node_w, y[w.source] + 0.3 * node_h, y[w.source] + 0.7 * node_h
            route = 'M%s,%sC%s,%s %s,%s %s,%s' % tuple(map(s._n, (right, ya, right + 34, ya, right + 34, yb, right + 10, yb)))
            label = (right + 30 + whole(str(w.count), 12) / 2, (ya + yb) / 2)
            items.append(_arrow_item(route, (right, yb), (-1.0, 0.0), w, most, label, [(right, ya), (right, yb)], colour))
            continue
        sx, sy, tx, ty = w.out_x, y[w.source] + node_h, w.in_x, y[w.target]
        if w.kind == 'straight':
            length = math.hypot(tx - sx, ty - sy)
            d = ((tx - sx) / length, (ty - sy) / length)
            t = (1 + straight[graph.row[w.source]] % 3) / 4
            straight[graph.row[w.source]] += 1
            route = 'M%s,%sL%s,%s' % tuple(map(s._n, (sx, sy, tx - 10 * d[0], ty - 10 * d[1])))
            items.append(_arrow_item(route, (tx, ty), d, w, most, (sx + (tx - sx) * t, sy + (ty - sy) * t), [(sx, sy), (tx, ty)], colour))
            continue
        lane = area + rows_w + 48 + LANE * w.lane if w.kind == 'skip' else area - 20 - LANE * w.lane
        c1, c2 = sy + 10 + 4 * (w.lane % 8), ty - 10 - 4 * (w.lane % 8)
        route = 'M%s,%sV%sH%sV%sH%sV%s' % tuple(map(s._n, (sx, sy, c1, lane, c2, tx, ty - 10)))
        label = (lane, c1 + (c2 - c1) * (w.lane + 1) / ((skips if w.kind == 'skip' else backs) + 1))
        items.append(_arrow_item(route, (tx, ty), (0.0, 1.0), w, most, label, [(sx, sy), (sx, c1), (lane, c1), (lane, c2), (tx, ty)], colour))
    count = len(rows)
    return items, top + 2 * pad_y + count * node_h + (count - 1) * ROW_GAP, lane_l + rows_w + reserve


def _tables(log: Log, graph: Graph, heavy: str) -> list[tuple[str, list[tuple[str, int, bool]], list[list[Cell]]]]:
    """The tables: a title, the columns (heading, minimum width, whether a number stands in it) and the rows."""
    total = len(log.cases)
    found = variants(log.cases)
    name = {c.name: v.name for v in found for c in v.cases}

    def row(columns: Sequence[tuple[str, int, bool]], cells: Sequence[Any], bold: bool = False, **style: Any) -> list[Cell]:
        """Names at the left are semi-bold, other texts at the left regular; a centred cell has the weight of the view."""
        return [Cell(str(t), 700 if bold else None if columns[i][2] else 400 if i else 600, columns[i][2], **style) for i, t in enumerate(cells)]

    first = [('Activity', 120, False), ('Events', 72, True), ('Starts', 72, True), ('Ends', 72, True)]
    activities = [row(first, (a, graph.events[a], share(graph.starts[a], total), share(graph.ends[a], total))) for a in graph.activities]
    activities.append(row(first, ('All activities', len(log.events), share(total, total), share(total, total)), True, fill=heavy, stroke=OUTLINE, line=1.5))
    second = [('Variant', 72, True), ('Sequence', 240, False), ('Cases', 72, True), ('Share', 72, True)]
    traces = [row(second, (v.name, ' > '.join(v.trace), len(v.cases), share(len(v.cases), total).split('(')[1][:-1])) for v in found]
    third = [('Case', 120, False), ('Variant', 72, True), ('Events', 72, True), ('First event', 72, True), ('Last event', 72, True)]
    cases = [row(third, (c.name, name[c.name], len(c.events), c.events[0].at, c.events[-1].at)) for c in log.cases]
    return [('Activities', first, activities), ('Variants', second, traces), ('Cases', third, cases)]


def caption(log: Log) -> str:
    activities = len({e.activity for e in log.events})
    return ', '.join((plural(len(log.cases), 'case'), plural(len(log.events), 'event'), plural(activities, 'activity', 'activities'),
                      plural(len(variants(log.cases)), 'variant')))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    log, left_out, issues = analyse(elements, relations)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in issues)
    if not elements:
        return [], None
    items = [caption_strip(caption(log)), s.item('view', (LEFT, 100.0, whole(SENTENCE, 12), 15.0), [s.label(SENTENCE, LEFT, 112, 12, **{'font-weight': 600})])]
    wide = max(WIDTH, items[0]['bounds']['width'])
    y = bottom(items[-1])
    if log.events:
        graph = graph_of(log)
        items += [heading('Directly-follows graph', y + GAP), paragraph(READING, y + GAP + 21, WIDTH - 24, WIDTH)]
        dark = is_dark(view)
        drawn, y, graph_width = draw_graph(graph, bottom(items[-1]) + 12, dark)
        items += drawn
        tables = _tables(log, graph, DEEP if dark else HEAVY)
        widths = []
        for _title, columns, rows in tables:
            widths.append([max(float(least), 12 + max([widest([name], 11), widest([r[c].text for r in rows], 12),
                                                       *(whole(r[c].text, 12) for r in rows if number)]))
                           for c, (name, least, number) in enumerate(columns)])
        wide = max(wide, graph_width)
        widths[1][1] += max(0.0, wide - sum(widths[1]))                       # the sequences take what is left beside the graph and the caption
        wide = max([wide, *map(sum, widths)])
        for (title, columns, rows), sizes in zip(tables, widths):
            items += table(y + 24, sizes, title, [c[0] for c in columns], rows, [c[2] for c in columns])
            y = bottom(items[-1])
    notes = ['Case %s, %s: %s' % (e.case, e.activity, e.note) for e in log.events if e.note]
    return items + lists_and_notes(view, elements, (('Notes', notes), ('Not drawn', left_out)), y, wide), None
