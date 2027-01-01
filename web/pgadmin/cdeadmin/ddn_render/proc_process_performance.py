##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Process performance, ``process.performance@1`` (the rules in ``PROCESS-PERFORMANCE-RULES.md``, the drawing in ``rendering-process-performance.md``).

The times of an authored event log as four tables: the variants with their elapsed times, the cases, the activities with the durations that were measured
and the events as written. It does arithmetic on the times that are written and nothing else: no missing start is estimated, no waiting time is inferred
and no bottleneck is named."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (DEEP, GAP, HEAVY, LEFT, OUTLINE, MAX_ACTIVITIES, MAX_CASES, MAX_EVENTS, Case, Cell, Event, Log, bottom, caption_strip,
                                  event_of, is_dark, lists_and_notes, member_ids, plural, read_log, table, texts, variants, widest, written)
from .proc_support import make_issue, wrap_text

LINES = ('Times are read as UTC. The elapsed time of a case runs from its first start or finish to its last finish; '
         'the duration of an event is its finish minus its start.',
         'An activity with no start written is not measured: nothing is estimated, no waiting or service time is inferred and no bottleneck is named.')
NOT_MEASURED = 'not measured'
VARIANTS = (('Variant', 90), ('Path', 260), ('Cases', 60), ('Min', 120), ('Mean', 120), ('Max', 120))
CASES = (('Case', 100), ('Variant', 70), ('Events', 60), ('From', 150), ('To', 150), ('Elapsed', 120))
ACTIVITIES = (('Activity', 140), ('Events', 60), ('Measured', 80), ('Min', 120), ('Mean', 120), ('Max', 120))
EVENTS = (('Case', 100), ('Activity', 140), ('Start', 150), ('Finish', 150), ('Duration', 120))
MISSING = {'case': ('SBN-PPERF-CASE', 'case not written', 'This event has no case: it is not read'),
           'activity': ('SBN-PPERF-ACTIVITY', 'activity not written', 'This event has no activity: it is not read'),
           'at': ('SBN-PPERF-TIME', 'finish time not written', 'This event has no finish time (at): it is not read')}
LIMITS = {'limit-events': 'past the limit of %d events' % MAX_EVENTS, 'limit-cases': 'past the limit of %d cases' % MAX_CASES,
          'limit-activities': 'past the limit of %d activities' % MAX_ACTIVITIES}


def length_text(seconds: float) -> str:
    """A length of time: whole seconds under a minute, else whole minutes written as days, hours and minutes without a zero unit; a half rounds up."""
    t = math.floor(seconds + 0.5)
    if t < 60:
        return '%d s' % t
    m = math.floor(t / 60 + 0.5)
    parts = ((m // 1440, 'd'), (m % 1440 // 60, 'h'), (m % 60, 'min'))
    return ' '.join('%d %s' % p for p in parts if p[0])


def spread(lengths: Sequence[float]) -> list[str]:
    """The least, the mean and the largest of several lengths as written; ``not measured`` when there is none."""
    if not lengths:
        return [NOT_MEASURED] * 3
    return [length_text(v) for v in (min(lengths), sum(lengths) / len(lengths), max(lengths))]


def began(case: Case) -> tuple[int, str]:
    """When a case began: the earliest start or finish written for it, with its text."""
    times = [t for e in case.events for t in ((e.began, e.start), (e.finish, e.at)) if t[0] is not None]
    return min(times, key=lambda t: t[0])


def elapsed(case: Case) -> int:
    return case.events[-1].finish - began(case)[0]


def _reason(event: Event) -> tuple[str, str]:
    """Why an event is not read, and the code of a wrong value (empty for a missing one)."""
    if event.reason == 'missing':
        return ', '.join(MISSING[name][1] for name in event.absent), ''
    if event.reason == 'time':
        return 'finish time not read: ' + event.at, 'SBN-PPERF-TIME'
    if event.reason == 'start-time':
        return 'start time not read: ' + event.start, 'SBN-PPERF-TIME'
    if event.reason == 'order':
        return 'start is after finish', 'SBN-PPERF-TIME'
    return LIMITS[event.reason], 'SBN-PPERF-LIMIT'


def analyse(elements: Sequence[parse.Record]) -> tuple[Log, list[str], list[dict[str, Any]]]:
    """Read the log; also the lines of what is not drawn and the diagnostics."""
    issues: list[dict[str, Any]] = []
    entries: list[tuple[Event, str]] = []                                     # every object, with the reason it is no event
    for e in elements:
        if e.role != 'object':
            continue
        kind, why = written(s.metadata(e, 'x_pperformance').get('kind')), ''
        if not kind:
            why = 'no kind written'
            issues.append(make_issue('SBN-PPERF-KIND', 'This element has no kind: it is not read', e.id, incomplete=True))
        elif kind != 'event':
            why = 'kind written: ' + kind
            issues.append(make_issue('SBN-PPERF-KIND', 'The kind of an element must be event, not %s: it is not read' % kind, e.id, error=True))
        for inner in member_ids(e):
            issues.append(make_issue('SBN-PPERF-OUTSIDE', 'This element is written inside an object: events stand side by side', inner, error=True))
        entries.append((event_of(e, 'x_pperformance'), why))
    if not entries:
        issues.append(make_issue('SBN-PPERF-EMPTY', 'No event is written', None))
    log = read_log([event for event, why in entries if not why], count_read=True)
    left_out = []
    for event, why in entries:
        if event.reason:
            why, code = _reason(event)
            if code:
                issues.append(make_issue(code, 'This event is not read: ' + why, event.key, error=code == 'SBN-PPERF-TIME'))
            for name in event.absent:
                issues.append(make_issue(MISSING[name][0], MISSING[name][2], event.key, incomplete=True))
        if why:
            label = ', '.join(t for t in (event.title, event.case, event.activity) if t) or 'an event with nothing written'
            left_out.append('Event not read (%s): %s%s' % (why, label, ': ' + event.note if event.note else ''))
    for case in log.cases:
        for a, b in zip(case.events, case.events[1:]):
            if a.finish == b.finish:
                issues.append(make_issue('SBN-PPERF-TIE', 'Two events of case %s have the same finish time: the order written decides which comes first'
                                         % case.name, b.key))
    return log, left_out, issues


def caption(log: Log) -> str:
    return ', '.join((plural(len(log.events), 'event'), plural(len(log.cases), 'case'), plural(len(variants(log.cases)), 'variant')))


def _tables(log: Log, heavy_fill: str) -> list[tuple[str, Sequence[tuple[str, int]], list[list[Cell]]]]:
    found = variants(log.cases)
    times = {c.name: elapsed(c) for c in log.cases}
    plain = lambda *cells: [Cell(str(t)) for t in cells]
    paths = [plain(v.name, ' > '.join(v.trace), len(v.cases), *spread([times[c.name] for c in v.cases])) for v in found]
    paths.append([Cell(t, 700, fill=heavy_fill, stroke=OUTLINE, line=1.5) for t in ('All cases', '', str(len(log.cases)), *spread(list(times.values())))])
    name = {c.name: v.name for v in found for c in v.cases}
    cases = [plain(c.name, name[c.name], len(c.events), began(c)[1], c.events[-1].at, length_text(times[c.name])) for c in log.cases]
    events = [plain(c.name, e.activity, e.start or 'not written', e.at, NOT_MEASURED if e.began is None else length_text(e.finish - e.began))
              for c in log.cases for e in c.events]
    by_activity: dict[str, list[Event]] = {}
    for e in log.events:                                                      # the order written, not the order of time
        by_activity.setdefault(e.activity, []).append(e)
    activities = []
    for activity, own in by_activity.items():
        measured = [e.finish - e.began for e in own if e.began is not None]
        activities.append(plain(activity, len(own), len(measured), *spread(measured)))
    return [('Variants', VARIANTS, paths), ('Cases', CASES, cases), ('Activity durations', ACTIVITIES, activities), ('Events', EVENTS, events)]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    log, left_out, issues = analyse(elements)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in issues)
    if not elements:
        return [], None
    items = [caption_strip(caption(log))]
    tables = _tables(log, DEEP if is_dark(view) else HEAVY) if log.cases else []
    widths = [[max(float(least), 12 + max(widest([name], 11), widest([r[c].text for r in rows], 12))) for c, (name, least) in enumerate(columns)] for _t,
              columns, rows in tables]
    wide = max([items[0]['bounds']['width'], 360.0, *map(sum, widths)])
    top = y = bottom(items[0]) + 8
    prims: list[dict[str, Any]] = []
    for line in LINES:
        rows = wrap_text(line, wide - 24, 11)
        prims += texts(rows, LEFT, y + 11, 11, 14)
        y += 14 * len(rows) + 2
    items.append(s.item('view', (LEFT, top, wide, y - top), prims))
    for (title, columns, rows), sizes in zip(tables, widths):
        items += table(y + GAP, sizes, title, [name for name, _least in columns], rows, least=24)
        y = bottom(items[-1])
    notes = ['%s, %s, %s: %s' % (e.case, e.activity, e.at, ' - '.join(t for t in (e.title, e.note) if t)) for e in log.events if e.title or e.note]
    return items + lists_and_notes(view, elements, (('Notes', notes), ('Not drawn', left_out)), y, wide), None
