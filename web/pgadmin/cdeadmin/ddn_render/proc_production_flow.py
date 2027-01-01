##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Production and fulfilment flow, ``production.flow@1`` (the rules in ``PRODUCTION-FLOW-RULES.md``, the drawing in ``rendering-production-flow.md``).

A plan as ordered steps, each a column with its constraints and its work records, the observed handoffs between steps with their counts, and a table of the
work records by status with the work in progress. It records what was written and counts it: nothing is scheduled, sequenced, optimised or compared with a
constraint."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (ACCENT_DARK, DEEP, GAP, GREY, HEAVY, LEFT, OUTLINE, SLATE, STRIP, TOP, WHITE, Cell, arrow_head, bottom, caption_strip,
                                  is_dark, is_date, lists_and_notes, member_ids, paragraph, plural, table, texts, whole, widest, written)
from .proc_support import make_issue, num_text, squash_text, wrap_text

STATUSES = ('planned', 'in-progress', 'blocked', 'done')
TYPES = ('capacity', 'material', 'time', 'other')
# fill, fill under a theme marked dark, outline and stripe
COLOURS = {'planned': (HEAVY, DEEP, OUTLINE), 'in-progress': ('#dbeafe', '#1e3a5f', '#3b82f6'), 'blocked': ('#fee2e2', '#5b1f1f', '#dc2626'),
           'done': ('#dcfce7', '#1a3d2b', '#16a34a')}
COLUMN_MIN, GAP_MIN, PAD, CARD_GAP, LANE_STEP = 190.0, 72.0, 12.0, 8.0, 22.0
HEAD = ('Step', *STATUSES, 'Total', 'WIP', 'Handed in', 'Handed out')
_NUMBER = re.compile(r'[0-9]+(?:\.[0-9]+)?')
_COUNT = re.compile(r'[0-9]+')


@dataclass
class Work:
    """A work record: its texts as written."""
    key: str
    item: str
    id: str
    quantity: str
    status: str
    as_of: str

    @property
    def name(self) -> str:
        return self.id or self.item or 'work record'

    @property
    def parts(self) -> tuple[list[str], list[str]]:
        """The lines of the card: the id and the item (12), then the quantity, the status and the date (11)."""
        quantity = 'Quantity not written' if not self.quantity else 'Quantity ' + (amount(self.quantity)
                                                                                   if _NUMBER.fullmatch(self.quantity) else self.quantity + ' (not read)')
        status = 'status not written' if not self.status else self.status if self.status in STATUSES else self.status + ' (not read)'
        date = 'no date' if not self.as_of else 'as of ' + self.as_of + ('' if is_date(self.as_of) else ' (not read)')
        return [self.id or 'no id', self.item or 'no item'], [quantity, status, date]


@dataclass
class Step:
    key: str
    title: str
    constraints: list[str] = field(default_factory=list)
    works: list[Work] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)                     # of its constraints and work records
    counts: Counter[str] = field(default_factory=Counter)
    handed_in: int = 0
    handed_out: int = 0

    @property
    def total(self) -> int:
        return sum(self.counts.values())

    @property
    def wip(self) -> int:
        return self.counts['in-progress'] + self.counts['blocked']


@dataclass
class Handoff:
    key: str
    source: int
    target: int
    count: int


@dataclass
class Plan:
    steps: list[Step] = field(default_factory=list)
    handoffs: list[Handoff] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-PRODUCTION-' + code, message, key, **flags))

    def leave(self, text: str, note: str = '') -> None:
        self.left_out.append(text + (': ' + note if note else ''))


def amount(text: str) -> str:
    """A quantity rounded to two decimals, a half rounded up, without trailing zeros."""
    return num_text(math.floor(float(text) * 100 + 0.5 + 0.000000001) / 100)


def _meta(record: parse.Record, *names: str) -> list[str]:
    meta = s.metadata(record, 'x_production')
    return [written(meta.get(n)) for n in names]


def analyse(elements: Sequence[parse.Record]) -> Plan:
    """Read the steps with what they hold and the handoffs, and check them."""
    plan = Plan()
    objects = {e.id: e for e in elements if e.role == 'object'}
    containers = [e for e in elements if e.role == 'container']
    is_step = {e.id for e in containers}
    held: set[str] = set()
    nested = {inner for e in objects.values() for inner in member_ids(e) if inner in objects or inner in is_step}
    for inner in (e.id for e in elements if e.id in nested):
        plan.issue('OUTSIDE', 'An element is written inside an object: it is not part of it', inner, error=True)
    ids: set[str] = set()
    place: dict[str, int] = {}
    notes: list[str] = []
    for c in containers:
        kind, note = _meta(c, 'kind', 'note')
        title = written(c.props.get('title')) or written(c.props.get('name')) or c.id
        if kind not in ('', 'step'):
            plan.issue('STEP', 'The kind of a step must be step, not %s' % kind, c.id, error=True)
        for inner in member_ids(c):
            if inner in is_step:
                plan.issue('OUTSIDE', 'A step is written inside a step: it is read as a step of its own', inner, error=True)
        own = [objects[i] for i in member_ids(c) if i in objects and i not in held]
        held.update(e.id for e in own)
        if not title or squash_text(title) in place:
            if title:
                plan.issue('STEP', 'Two steps have the title %s: the second is left out' % title, c.id)
            else:
                plan.issue('STEP', 'This step has no title: it is left out', c.id, incomplete=True)
            plan.leave('Step left out (%s): %s' % ('same title as another' if title else 'no title written', title or c.id), note)
            for e in own:
                plan.leave('In the step left out: ' + (written(e.props.get('title')) or 'no title'), _meta(e, 'note')[0])
            continue
        step = Step(c.id, title)
        place[squash_text(title)] = len(plan.steps)
        plan.steps.append(step)
        if note:
            notes.append('%s: %s' % (title, note))
        for e in own:
            _read_member(plan, step, e, ids)
    notes += ['%s, %s' % (step.title, text) for step in plan.steps for text in step.notes]
    pairs: set[tuple[int, int]] = set()
    for e in objects.values():
        if e.id in held:
            continue
        title = written(e.props.get('title'))
        kind, note = _meta(e, 'kind', 'note')
        if kind == 'handoff' and e.id not in nested:
            text = _read_handoff(plan, e, place, pairs)
            if text and note:
                notes.append('%s: %s' % (text, note))
        elif kind in ('work', 'constraint', 'handoff'):
            if e.id not in nested:
                plan.issue('OUTSIDE', 'A %s must be written inside a step: this one is not read' % ('work record' if kind == 'work' else kind), e.id,
                           error=True)
            plan.leave('%s, not read as a %s: %s' % ('Inside an object' if kind == 'handoff' else 'Outside every step', kind, title or 'no title'), note)
        else:
            _no_kind(plan, e, 'handoff', kind, title, note)
    if not containers:
        plan.issue('EMPTY', 'No step is written', None)
    plan.notes = notes
    return plan


def _no_kind(plan: Plan, e: parse.Record, allowed: str, kind: str, title: str, note: str) -> None:
    if kind:
        plan.issue('KIND', 'The kind of this element must be %s, not %s: it is not read' % (allowed, kind), e.id, error=True)
        plan.leave('%s (kind written: %s)' % (title or 'no title', kind), note)
    else:
        plan.issue('KIND', 'This element has no kind: it is not read', e.id, incomplete=True)
        plan.leave('No kind written: ' + (title or 'no title'), note)


def _read_member(plan: Plan, step: Step, e: parse.Record, ids: set[str]) -> None:
    """A constraint or a work record of a step."""
    title = written(e.props.get('title'))
    kind, note = _meta(e, 'kind', 'note')
    if kind == 'handoff':
        plan.issue('OUTSIDE', 'A handoff must be written outside every step: this one is not read', e.id, error=True)
        plan.leave('Inside a step, not read as a handoff: ' + (title or 'no title'), note)
    elif kind == 'constraint':
        type_ = _meta(e, 'type')[0]
        if type_ and type_ not in TYPES:
            plan.issue('CONSTRAINT', 'The type "%s" is not one of %s' % (type_, ', '.join(TYPES)), e.id, error=True)
        for what, value in (('type', type_), ('text', title)):
            if not value:
                plan.issue('CONSTRAINT', 'This constraint has no ' + what, e.id, incomplete=True)
        step.constraints.append(': '.join(t for t in (type_, title) if t) or 'no type and no text')
        if note:
            step.notes.append('%s: %s' % (title or 'constraint', note))
    elif kind == 'work':
        work = Work(e.id, title, *_meta(e, 'id', 'quantity', 'status', 'as_of'))
        step.works.append(work)
        if note:
            step.notes.append('%s: %s' % (work.name, note))
        for what, value in (('id', work.id), ('item (title)', title), ('quantity', work.quantity), ('status', work.status), ('date (as_of)', work.as_of)):
            if not value:
                plan.issue('WORK', 'This work record has no ' + what, e.id, incomplete=True)
        if work.quantity and not _NUMBER.fullmatch(work.quantity):
            plan.issue('WORK', 'The quantity "%s" is not a number that is not negative' % work.quantity, e.id, error=True)
        if work.as_of and not is_date(work.as_of):
            plan.issue('WORK', 'The date "%s" is not a day of the calendar written YYYY-MM-DD' % work.as_of, e.id, error=True)
        if work.status and work.status not in STATUSES:
            plan.issue('WORK', 'The status "%s" is not one of %s' % (work.status, ', '.join(STATUSES)), e.id, error=True)
        same = squash_text(work.id)
        again = bool(same) and same in ids
        ids.add(same)
        if again:
            plan.issue('WORK', 'Another work record has the id %s: this one is not counted' % work.id, e.id, error=True)
        why = 'same id as an earlier record' if again else ''
        if work.status not in STATUSES:
            why = 'status not read: ' + work.status if work.status else 'status not written'
        if why:
            plan.leave('Not counted (%s): %s' % (why, work.name))
        else:
            step.counts[work.status] += 1
    else:
        _no_kind(plan, e, 'work or constraint', kind, title, note)


def _read_handoff(plan: Plan, e: parse.Record, place: Mapping[str, int], pairs: set[tuple[int, int]]) -> str:
    """Read a handoff; its words for the notes when it is drawn, else nothing."""
    a, b, count, note = _meta(e, 'from', 'to', 'count', 'note')
    wrong = False
    for what, value in (('from', a), ('to', b), ('count', count)):
        if not value:
            wrong = True
            plan.issue('HANDOFF', 'This handoff has no %s: it is left out' % what, e.id, incomplete=True)
        elif what != 'count' and squash_text(value) not in place:
            wrong = True
            plan.issue('HANDOFF', 'The step "%s" (%s) is not a step of the plan: this handoff is left out' % (value, what), e.id, error=True)
    if count and not _COUNT.fullmatch(count):
        wrong = True
        plan.issue('HANDOFF', 'The count "%s" is not a whole number that is not negative: this handoff is left out' % count, e.id, error=True)
    pair = (place.get(squash_text(a), -1), place.get(squash_text(b), -1))
    if pair[0] == pair[1] >= 0:
        wrong = True
        plan.issue('HANDOFF', 'A handoff goes from one step to another: this one is left out', e.id, error=True)
    elif not wrong and pair in pairs:
        wrong = True
        plan.issue('HANDOFF', 'There is already a handoff from %s to %s: this one is left out' % (a, b), e.id, error=True)
    if wrong:
        plan.leave('Handoff left out: %s to %s%s' % (a or '?', b or '?', ' (count %s)' % count if count else ''), note)
        return ''
    pairs.add(pair)
    source, target = plan.steps[pair[0]], plan.steps[pair[1]]
    plan.handoffs.append(Handoff(e.id, *pair, int(count)))
    source.handed_out += int(count)
    target.handed_in += int(count)
    return 'Handoff %s to %s' % (source.title, target.title)


def caption(plan: Plan) -> str:
    return ', '.join((plural(len(plan.steps), 'step'), plural(sum(len(x.works) for x in plan.steps), 'work record'), plural(len(plan.handoffs), 'handoff')))


def _card(work: Work, x: float, y: float, width: float, dark: bool) -> dict[str, Any]:
    big, small = ([t for part in own for t in wrap_text(part, width - 18, size)] for own, size in zip(work.parts, (12, 11)))
    height = 12 + 15 * len(big) + 4 + 14 * len(small)
    light, deep, line = COLOURS.get(work.status, (WHITE, WHITE, OUTLINE))
    first = len(wrap_text(work.parts[0][0], width - 18, 12))                     # the lines of the id are bold
    return s.item('view', (x, y, width, height), [
        s.rounded(x, y, width, height, deep if dark else light, line, 4, 1.5, None if work.status in COLOURS else '4 3'),
        s.box(x, y + 1, 6, height - 2, line, line, 1),
        *texts(big[:first], x + 12, y + 18, 12, 15, **{'font-weight': 700}), *texts(big[first:], x + 12, y + 18 + 15 * first, 12, 15),
        *texts(small, x + 12, y + 6 + 15 * len(big) + 4 + 11, 11, 14)])


def _columns(plan: Plan, top: float, width: float, gap: float, dark: bool) -> tuple[list[dict[str, Any]], float, float]:
    """The columns and then the cards; also the height of a column and of its header."""
    inner = width - 2 * PAD
    titles = [wrap_text(x.title, inner, 13) for x in plan.steps]
    head = max(40.0, 12.0 + 17 * max(map(len, titles)))
    rules = [[wrap_text(c, width - 36, 11) for c in x.constraints] for x in plan.steps]
    heights = [12 + 14 * sum(map(len, own)) + 2 * (len(own) - 1) if own else 0 for own in rules]
    band = max(heights)
    first = top + head + 8 + (band + 8 if band else 0)
    cards, low = [], first
    for i, step in enumerate(plan.steps):
        y = first
        for work in step.works:
            cards.append(_card(work, LEFT + i * (width + gap) + PAD, y, inner, dark))
            low = max(low, bottom(cards[-1]))
            y = bottom(cards[-1]) + CARD_GAP
    height = low - top + PAD
    columns = []
    for i, step in enumerate(plan.steps):
        x = LEFT + i * (width + gap)
        prims = [s.rounded(x, top, width, height, STRIP, OUTLINE, 8, 1.5), s.rounded(x, top, width, head, DEEP if dark else HEAVY, OUTLINE, 8, 1.5),
                 *texts(titles[i], x + PAD, top + 19, 13, 17, **{'font-weight': 700})]
        if rules[i]:
            y = top + head + 8
            prims.append(s.rounded(x + PAD, y, inner, heights[i], WHITE, GREY, 4, 1))
            y += 6 + 11
            for lines in rules[i]:
                prims += texts(lines, x + PAD + 6, y, 11, 14)
                y += 14 * len(lines) + 2
        columns.append(s.item('view', (x, top, width, height), prims))
    return columns + cards, height, head


def _count_label(count: int, x: float, y: float) -> list[dict[str, Any]]:
    width = whole(str(count), 12)
    return [s.rounded(x - width / 2, y - 9, width, 18, WHITE, GREY, 4, 1), s.label(str(count), x, y + 4, 12, **{'font-weight': 700, 'text-anchor': 'middle'})]


def _handoffs(plan: Plan, brackets: Sequence[Handoff], top: float, width: float, gap: float, head: float, colour: str) -> list[dict[str, Any]]:
    """An arrow in the gap between neighbours going right; any other handoff is a bracket over the steps, the shortest span lowest."""
    over = sorted(brackets, key=lambda h: abs(h.target - h.source))
    lane = {h.key: k for k, h in enumerate(over)}
    left = lambda i: LEFT + i * (width + gap)
    items = []
    for h in [*(h for h in plan.handoffs if h.key not in lane), *over]:
        if h.key not in lane:
            x0, x1, y = left(h.source) + width, left(h.target), top + head / 2
            items.append(s.item('view', (x0, y - 9, x1 - x0, 18.0), [s.line((x0, y), (x1 - 10, y), colour, 1.5), arrow_head((x1, y), (1.0, 0.0), colour),
                                                                     *_count_label(h.count, (x0 + x1) / 2, y - 14)]))
            continue
        k = lane[h.key]
        shift = width / 2 + 10 * (k - (len(brackets) - 1) / 2)
        y, sx, ex = top - 19 - LANE_STEP * k, left(h.source) + shift, left(h.target) + shift
        route = 'M%s,%sV%sH%sV%s' % tuple(map(s._n, (sx, top, y, ex, top - 10)))
        items.append(s.item('view', (min(sx, ex), y - 9, abs(ex - sx), top - y + 9),
                            [s.path(route, 'none', colour, 1.5), arrow_head((ex, top), (0.0, 1.0), colour),
                                                                                     *_count_label(h.count, (sx + ex) / 2, y)]))
    return items


def _table(plan: Plan, y: float, heavy: str) -> list[dict[str, Any]]:
    """The work records by status for each step, the sums and the work in progress."""
    numbers = [[*(x.counts[w] for w in STATUSES), x.total, x.wip, x.handed_in, x.handed_out] for x in plan.steps]
    sums = [sum(column) for column in zip(*numbers)]
    name_w = max(120.0, 12 + max(widest([*(x.title for x in plan.steps), 'All steps'], 12), widest(['Step'], 11)))
    number_w = max(56.0, 12 + max(widest(HEAD[1:], 11), *(whole(str(n), 12) for row in (*numbers, sums) for n in row)))
    rows = [[Cell(x.title, 600), *(Cell(str(n), 700 if i in (4, 5) else None, True) for i, n in enumerate(own))] for x, own in zip(plan.steps, numbers)]
    rows.append([Cell(str(n), 700, i > 0, heavy, OUTLINE, 1.5) for i, n in enumerate(['All steps', *sums])])
    out = table(y, [name_w, *[number_w] * 8], 'Work records by status', HEAD, rows, [False, *[True] * 8], middle=True)
    wide = max(name_w + 8 * number_w, 360.0)
    text = 'Work in progress: %d (%d in-progress + %d blocked)' % (sums[5], sums[1], sums[2])
    return [*out, paragraph(text, bottom(out[-1]) + 8, wide - 12, wide, 12, 15, **{'font-weight': 700})]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    plan = analyse(elements)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in plan.issues)
    if not elements:
        return [], None
    dark = is_dark(view)
    items = [caption_strip(caption(plan))]
    y, wide = bottom(items[0]) + GAP + PAD, max(items[0]['bounds']['width'], 360.0)       # with no step the row of columns is only its margin
    if plan.steps:
        works = [w.parts for x in plan.steps for w in x.works]
        width = max(COLUMN_MIN, 24 + widest([x.title for x in plan.steps], 13), 36 + widest([c for x in plan.steps for c in x.constraints], 11),
                    42 + max(widest([t for big, _small in works for t in big], 12), widest([t for _big, small in works for t in small], 11)))
        brackets = [h for h in plan.handoffs if h.target != h.source + 1]
        gap = max([GAP_MIN, *(whole(str(h.count), 12) + 16.0 for h in plan.handoffs if h.target == h.source + 1)])
        top = TOP + 28 + GAP + (LANE_STEP * len(brackets) + 8 if brackets else 0)
        drawn, height, head = _columns(plan, top, width, gap, dark)
        items += drawn + _handoffs(plan, brackets, top, width, gap, head, ACCENT_DARK if dark else SLATE)
        items += _table(plan, top + height + 24, DEEP if dark else HEAVY)
        y = bottom(items[-1])
        wide = max(wide, len(plan.steps) * (width + gap) - gap, items[-1]['bounds']['width'])
    return items + lists_and_notes(view, elements, (('Notes', plan.notes), ('Not drawn', plan.left_out)), y, wide), None
