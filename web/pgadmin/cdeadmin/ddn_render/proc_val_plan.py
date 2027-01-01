##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Validation plan, ``val.plan@1`` (``rendering-validation-plan.md``, the rules and checks in ``VAL-RULES.md``).

One plan as its author wrote it: the intended use, the stakeholders, and a table of scenarios with their acceptance criteria, what was observed and the result
recorded. A result is only the author's word: nothing here decides that a scenario passed, and there is no percentage and no verdict."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_record_common as r
from . import proc_register_common as g
from . import proc_shared_lii as s

RESULTS = {'not run': '#64748b', 'passed': '#16a34a', 'failed': '#dc2626', 'inconclusive': '#d97706'}
HEADS = ('No.', 'Scenario', 'Stakeholders', 'Acceptance criteria', 'Observed', 'Result')
LEAST = (44.0, 220.0, 150.0, 240.0, 200.0, 120.0)
CHIP_TEXT, CHIP_GAP, MARK, CHIP_HEIGHT = 184.0, 8.0, 16.0, 20.0        # MARK is the room of a criterion's box and the gap after it
TICK = ((1.2, 5.2), (2.4, 4), (4.2, 5.8), (7.6, 1.8), (8.8, 3), (4.2, 8.2))
EXTRA = '%s (not in criteria)'


@dataclass
class Scenario:
    element: r.Element
    stakeholders: list[str] = field(default_factory=list)            # the matched title, or the text as written
    criteria: list[tuple[str, bool]] = field(default_factory=list)   # the text and whether it is ticked
    tally: str = ''


def analyse(record: r.Record) -> list[Scenario]:
    """Match the stakeholders and the criteria of each scenario and add the diagnostics of the rules."""
    for option, what in (('val_plan', 'name of the plan'), ('val_use', 'intended use')):
        if not record.options.get(option):
            record.issue('PLAN', 'No %s is written (%s)' % (what, option), incomplete=True)
    people: dict[str, r.Element] = {}
    for e in record.kinds['stakeholder']:
        people.setdefault(g.same(e.title), e)
    named: set[str] = set()
    out = []
    for e in record.kinds['scenario']:
        row = Scenario(e)
        for item in g.items_of(e['stakeholders']):
            found = people.get(g.same(item))
            row.stakeholders.append(found.title if found else item)
            if found:
                named.add(found.key)
            else:
                record.issue('STAKEHOLDER', 'No stakeholder is called %s' % item, e.key, error=True)
        if not row.stakeholders:
            record.issue('STAKEHOLDER', 'This scenario names no stakeholder', e.key)
        criteria, met = g.items_of(e['criteria']), g.items_of(e['met'])
        ticked, known = {g.same(m) for m in met}, {g.same(c) for c in criteria}
        row.criteria = [(c, g.same(c) in ticked) for c in criteria]
        count = sum(on for _, on in row.criteria)
        row.tally = '%d of %d' % (count, len(criteria)) if criteria else ''
        for m in met:
            if g.same(m) not in known:
                row.criteria.append((EXTRA % m, True))
                record.issue('MET', 'The met item %s is not one of the criteria' % m, e.key)
        if not criteria:
            record.issue('CRITERIA', 'This scenario has no acceptance criteria', e.key)
        result = e['result']
        if result and result not in RESULTS:
            record.issue('RESULT', 'The result %s is not one of not run, passed, failed and inconclusive' % result, e.key, error=True)
        if result == 'passed' and count < len(criteria):
            record.issue('PASSED', 'Passed with criteria outstanding: %s are recorded as met' % row.tally, e.key)
        if result == 'passed' and not e['observed']:
            record.issue('PASSED', 'Passed, but nothing is written as observed', e.key)
        out.append(row)
    for e in record.kinds['stakeholder']:
        if e.key not in named and people[g.same(e.title)] is e:
            record.issue('UNUSED', 'No scenario names this stakeholder', e.key)
    record.repeated('scenario', 'id')
    record.repeated('stakeholder')
    if not out:
        record.issue('EMPTY', 'The plan has no scenario')
    return out


def caption(record: r.Record) -> str:
    scenarios = record.kinds['scenario']
    results = r.counted(tuple(RESULTS), [e['result'] for e in scenarios])
    return '%s%s; %s' % (g.plural(len(scenarios), 'scenario'), ': ' + results if results else '', g.plural(len(record.kinds['stakeholder']), 'stakeholder'))


def _columns(rows: Sequence[Scenario]) -> list[float]:
    needs = ([r.ceiling(str(len(rows)), 13)],
             [w for x in rows for w in (g.widest(x.element['id'], 13), g.widest(x.element.title, 12), g.widest(x.element['note'], 11))],
             [g.widest(t, 12) for x in rows for t in x.stakeholders],
             [w for x in rows for w in (*(MARK + g.widest(t, 12) for t, _ in x.criteria), r.ceiling(x.tally, 11) if x.tally else 0.0)],
             [g.widest(x.element['observed'], 12) for x in rows],
             [r.chip_width(x.element['result']) for x in rows if x.element['result']])
    return [r.column(least, head, need) for least, head, need in zip(LEAST, HEADS, needs)]


def _people(elements: Sequence[r.Element], y: float, wide: float) -> list[r.Item]:
    """The stakeholder chips from left to right; one that would pass the width starts a new line."""
    out: list[r.Item] = []
    x, lowest = r.LEFT, y
    for e in elements:
        title, concern = r.para(e.title, CHIP_TEXT, 12, r.SEMI), r.para(e['concern'], CHIP_TEXT, 11, r.FAINT)
        w, h = _chip_size(title, concern)
        if x > r.LEFT and x + w > r.LEFT + wide:
            x, y = r.LEFT, lowest + CHIP_GAP
        prims = [s.rounded(x, y, w, h, r.WHITE, r.PALE, 6, 1), *r.stack([title], x + 8, y + 8), *r.stack([concern], x + 8, y + 10 + title.height)]
        out.append(s.item(e.key, (x, y, w, h), prims))
        lowest = max(lowest, y + h)
        x += w + CHIP_GAP
    return out


def _chip_size(title: r.Para, concern: r.Para) -> tuple[float, float]:
    width = max([0.0, *(r.ceiling(ln, t.size) for t in (title, concern) for ln in t.lines)]) + 16
    return width, max(28.0, 16 + title.height + (2 + concern.height if concern.lines else 0.0))


def _row(row: Scenario, y: float, widths: Sequence[float], box: str, tick: str) -> r.Item:
    e = row.element
    inner = [w - 2 * r.PAD for w in widths]
    at = r.starts(widths)
    top = y + r.PAD
    columns = [[r.para(str(e.number), inner[0], 13, r.BOLD)],
               [r.para(e['id'], inner[1], 13, r.BOLD), r.para(e.title, inner[1], 12), r.para(e['note'], inner[1], 11, r.FAINT)],
               [r.para(t, inner[2], 12) for t in row.stakeholders]]
    criteria = [(r.para(t, inner[3] - MARK, 12), on) for t, on in row.criteria]
    observed = r.para(e['observed'], inner[4], 12)
    listed = r.height_of(t for t, _ in criteria)
    height = max(r.ROW_LEAST, 2 * r.PAD + max(*map(r.height_of, columns), listed + (18 if row.tally else 0),
                                              observed.height, CHIP_HEIGHT if e['result'] else 0))
    prims = [q for x, paras in zip(at, columns) for q in r.stack(paras, x, top)]
    line = top
    for text, on in criteria:
        bx, by = at[3], line + 3
        prims.append(s.rounded(bx, by, 10, 10, box if on else 'none', box, 1, 1))
        if on:
            prims.append(s.polygon([(bx + dx, by + dy) for dx, dy in TICK], tick, 'none', 0))
        prims += r.stack([text], bx + MARK, line)
        line += text.height
    if row.tally:
        prims.append(s.label(row.tally, at[3], line + 15, 11, **r.FAINT))
    prims += r.stack([observed], at[4], top)
    if e['result']:
        prims += r.chip(e['result'], at[5], top, CHIP_HEIGHT, RESULTS.get(e['result'], r.GREY))
    return r.row(e.key, y, widths, height, 2, prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    record = r.read(view, elements, 'x_val', 'SBN-VAL', ('stakeholder', 'scenario'))
    rows = analyse(record)
    diagnostics.extend(record.issues)
    if not elements:
        return None
    people = record.kinds['stakeholder']
    plan, use, note = (record.options.get(k, '') for k in ('val_plan', 'val_use', 'val_note'))
    widths = _columns(rows)
    chips = [_chip_size(r.para(e.title, CHIP_TEXT, 12), r.para(e['concern'], CHIP_TEXT, 11))[0] for e in people]
    wide = max(sum(widths), 360.0, g.widest(plan, 16) + 24, g.widest(use, 13) + 24, g.widest(note, 11) + 24, *chips)
    items: list[r.Item] = []
    y = r.TOP
    head = r.band([[r.para(plan, wide - 24, 16, r.BOLD)], [r.para('Intended use' if use else '', wide, 11, r.BOLD), r.para(use, wide - 24, 13)],
                   [r.para(note, wide - 24, 11, r.FAINT)]], wide)
    if head:
        items.append(head)
        y = g.bottom(head) + r.GAP
    if people:
        items.append(r.heading('Stakeholders', y, wide))
        items += _people(people, y + 18, wide)
        y = max(map(g.bottom, items)) + r.GAP
    items.append(r.head_row(HEADS, widths, y))
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box, tick = (theme.accent, theme.surface) if theme is not None and theme.dark else ('#1e293b', r.WHITE)
    for row in rows:
        items.append(_row(row, g.bottom(items[-1]), widths, box, tick))
    return items + r.closing(view, elements, record, caption(record), g.bottom(items[-1]), wide), None
