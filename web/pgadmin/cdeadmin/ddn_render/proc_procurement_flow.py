##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Procurement flow, ``procurement.flow@1`` (the rules in ``PROCUREMENT-FLOW-RULES.md``, the drawing in ``rendering-procurement-flow.md``).

A record of a buying flow in five columns: the needs, the sourcing plans, the alternatives with an evaluation matrix, the supplier handoffs and the status
of the orders that came back. Only the weighted score of each alternative and the total of the weights are worked out, in whole hundredths; no alternative
is ranked, chosen or marked, and no date is compared with today."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (GAP, GREY, LEFT, OUTLINE, PALE, TOP, WHITE, Cell, bottom, caption_strip, is_dark, is_date, lists_and_notes, member_ids,
                                  plural, table_row, texts, whole, widest, written)
from .proc_support import make_issue, squash_text, wrap_text

KINDS = ('need', 'plan', 'alternative', 'criterion', 'order')
STAGES = {'planned': 0, 'requested': 20, 'ordered': 40, 'shipped': 60, 'received': 80, 'closed': 100}           # percent of the ramp
STATUSES = (*STAGES, 'cancelled')
RAMP = {False: ((200, 224, 242), (102, 163, 210)), True: ((10, 36, 60), (42, 110, 163))}                        # by a theme marked dark
HEADINGS = ('Need', 'Sourcing plan', 'Alternatives and evaluation', 'Supplier handoff', 'Order status')
BETWEEN, CARD_GAP, CHIP_GAP = 36.0, 8.0, 6.0
FORMULA = ('Weighted score: the sum of weight x score divided by the sum of the weights, to two decimals; n/a when a weight or a score is missing or not read. '
           'No alternative is ranked or chosen.')
NOT_READ, NOT_KNOWN, NO_TITLE = 'not read', 'n/a', '(no title)'
_NUMBER = re.compile(r'([0-9]{1,4})(?:\.([0-9]{1,2}))?')


@dataclass
class Entry:
    """A need, a plan, an alternative, a handoff or an order; ``line`` is the second text of its card or chip."""
    key: str
    title: str
    note: str
    line: str = ''
    status: str = ''
    orders: list['Entry'] = field(default_factory=list)


@dataclass
class Criterion(Entry):
    weight: str = ''
    scores: dict[int, str] = field(default_factory=dict)                       # by the number of the alternative, as written


@dataclass
class Flow:
    needs: list[Entry] = field(default_factory=list)
    plans: list[Entry] = field(default_factory=list)
    alternatives: list[Entry] = field(default_factory=list)
    criteria: list[Criterion] = field(default_factory=list)
    handoffs: list[Entry] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-PROCUREMENT-' + code, message, key, **flags))

    @property
    def orders(self) -> list[Entry]:
        return [o for h in self.handoffs for o in h.orders]


def hundredths(text: str) -> int | None:
    """A weight or a score in whole hundredths: up to four digits, at most two decimals, at most 1000; ``None`` when it does not read."""
    match = _NUMBER.fullmatch(text)
    if match is None:
        return None
    value = int(match.group(1)) * 100 + int((match.group(2) or '').ljust(2, '0'))
    return value if value <= 100000 else None


def shown(value: int) -> str:
    """Hundredths without trailing zeros."""
    return ('%d.%02d' % divmod(value, 100)).rstrip('0').rstrip('.')


def cell_text(text: str) -> str:
    """A weight or a score as drawn: blank when it is not written."""
    value = hundredths(text)
    return '' if not text else NOT_READ if value is None else shown(value)


def total_weight(flow: Flow) -> int | None:
    weights = [hundredths(c.weight) for c in flow.criteria]
    return None if None in weights else sum(weights)


def weighted(flow: Flow, alternative: int) -> str:
    """The sum of weight x score divided by the sum of the weights, a half hundredth rounded up; ``n/a`` unless every weight and score reads."""
    total = total_weight(flow)
    scores = [hundredths(c.scores.get(alternative, '')) for c in flow.criteria]
    if not total or None in scores:
        return NOT_KNOWN
    top = sum(hundredths(c.weight) * v for c, v in zip(flow.criteria, scores))
    return '%d.%02d' % divmod((2 * top + total) // (2 * total), 100)


def _article(kind: str) -> str:
    return ('an ' if kind[0] in 'aeiou' else 'a ') + kind


def analyse(elements: Sequence[parse.Record]) -> Flow:
    """Read the elements by their kinds, the weights and the scores, and check them."""
    flow = Flow()
    objects = {e.id: e for e in elements if e.role == 'object'}
    handoffs = {e.id: e for e in elements if e.role == 'container'}
    nested = {inner for e in objects.values() for inner in member_ids(e)}
    holder: dict[str, str] = {}
    raw: dict[str, dict[str, str]] = {}
    for e in (*handoffs.values(), *objects.values()):
        meta = s.metadata(e, 'x_procurement')
        raw[e.id] = {n: written(meta.get(n)) for n in ('kind', 'need', 'alternative', 'weight', 'scores', 'status', 'as_of', 'note')}
        raw[e.id]['title'] = written(e.props.get('title'))

    def leave(key: str, why: str) -> None:
        flow.left_out.append('%s: %s%s' % (raw[key]['title'] or NO_TITLE, why, ': ' + raw[key]['note'] if raw[key]['note'] else ''))

    def entry(key: str, line: str = '') -> Entry:
        if not raw[key]['title']:
            flow.issue('TITLE', 'This element has no title', key, incomplete=True)
        return Entry(key, raw[key]['title'] or NO_TITLE, raw[key]['note'], line)

    for key, e in handoffs.items():
        own = raw[key]
        if own['kind'] not in ('', 'handoff'):
            flow.issue('KIND', 'The kind of a handoff must be handoff, not %s' % own['kind'], key, error=True)
            flow.left_out.append('%s: kind %s is not read' % (own['title'] or NO_TITLE, own['kind']))
        for inner in member_ids(e):
            if inner in handoffs:
                flow.issue('OUTSIDE', 'A handoff is written inside a handoff: it is read as one of its own', inner, error=True)
            elif inner in objects:
                holder.setdefault(inner, key)
        flow.handoffs.append(entry(key, 'Follows: ' + own['alternative'] if own['alternative'] else 'alternative not written'))
    by_key = {h.key: h for h in flow.handoffs}
    for key in objects:
        own = raw[key]
        kind = own['kind']
        if key in nested:
            flow.issue('OUTSIDE', 'An object is written inside an object: it is not read', key, error=True)
            leave(key, 'inside an object, so it is not read')
        elif not kind:
            flow.issue('KIND', 'This object has no kind: it is not read', key, incomplete=True)
            leave(key, 'no kind written, so it is not read')
        elif kind not in KINDS:
            flow.issue('KIND', 'The kind %s is not one of %s' % (kind, ', '.join(KINDS)), key, error=True)
            leave(key, 'kind %s is not read' % kind)
        elif (kind == 'order') != (key in holder):
            where = 'inside a handoff' if kind == 'order' else 'outside every handoff'
            flow.issue('OUTSIDE', '%s must be written %s: this one is not read' % (_article(kind).capitalize(), where), key, error=True)
            leave(key, '%s %s is not read' % (_article(kind), 'outside every handoff' if kind == 'order' else 'inside a handoff'))
        elif kind == 'order':
            by_key[holder[key]].orders.append(_order(flow, entry(key), own))
        elif kind == 'plan':
            flow.plans.append(entry(key, 'For need: ' + own['need'] if own['need'] else 'need not written'))
        elif kind == 'criterion':
            x = entry(key)
            flow.criteria.append(Criterion(x.key, x.title, x.note, weight=own['weight']))
        else:
            (flow.needs if kind == 'need' else flow.alternatives).append(entry(key))
    for handoff in flow.handoffs:                                             # the orders of a handoff stand in the order it lists them
        place = {inner: i for i, inner in enumerate(member_ids(handoffs[handoff.key]))}
        handoff.orders.sort(key=lambda o: place[o.key])
    _links(flow, flow.plans, {squash_text(raw[n.key]['title']) for n in flow.needs}, raw, 'plan', 'need')
    _links(flow, flow.handoffs, {squash_text(raw[a.key]['title']) for a in flow.alternatives}, raw, 'handoff', 'alternative')
    _evaluation(flow, raw)
    for what, own in (('needs', flow.needs), ('plans', flow.plans), ('alternatives', flow.alternatives), ('criteria', flow.criteria),
                      ('handoffs', flow.handoffs),
                      ('orders', flow.orders)):
        seen: set[str] = set()
        for x in own:
            same = squash_text(raw[x.key]['title'])
            if same and same in seen:
                flow.issue('DUPLICATE', 'Two %s have the title %s' % (what, x.title), x.key)
            seen.add(same)
    if not objects and not handoffs:
        flow.issue('EMPTY', 'Nothing is written', None)
    if flow.criteria and not flow.alternatives:
        flow.issue('EMPTY', 'Criteria are written but no alternative', None)
    if flow.alternatives and not flow.criteria:
        flow.issue('EMPTY', 'Alternatives are written but no criterion', None)
    for h in flow.handoffs:
        if not h.orders:
            flow.issue('EMPTY', 'This handoff has no order', h.key)
    return flow


def _order(flow: Flow, order: Entry, own: Mapping[str, str]) -> Entry:
    status, as_of = own['status'], own['as_of']
    if not status:
        flow.issue('STATUS', 'This order has no status', order.key, incomplete=True)
    elif status not in STATUSES:
        flow.issue('STATUS', 'The status "%s" is not one of %s' % (status, ', '.join(STATUSES)), order.key, error=True)
    if not as_of:
        flow.issue('ASOF', 'This order has no date (as_of)', order.key, incomplete=True)
    elif not is_date(as_of):
        flow.issue('ASOF', 'The date "%s" is not a day of the calendar written YYYY-MM-DD' % as_of, order.key, error=True)
    order.status = status
    order.line = '%s, %s' % ('status not written' if not status else status if status in STATUSES else 'status not read: ' + status,
                             'date not written' if not as_of else 'as of ' + as_of if is_date(as_of) else 'date not read: ' + as_of)
    return order


def _links(flow: Flow, entries: Sequence[Entry], titles: Iterable[str], raw: Mapping[str, Mapping[str, str]], what: str, to: str) -> None:
    known = set(titles) - {''}
    for x in entries:
        name = raw[x.key][to]
        if not name:
            flow.issue('LINK', 'This %s names no %s' % (what, to), x.key, incomplete=True)
        elif squash_text(name) not in known:
            flow.issue('LINK', 'The %s "%s" of this %s is not written' % (to, name, what), x.key, error=True)


def _evaluation(flow: Flow, raw: Mapping[str, Mapping[str, str]]) -> None:
    """The weights and the scores of the criteria."""
    number: dict[str, int] = {}
    for i, a in enumerate(flow.alternatives):
        title = raw[a.key]['title']
        if title:
            number.setdefault(squash_text(title), i)
        if ',' in title or '=' in title:
            flow.issue('SCORE', 'The title of an alternative holds a comma or an equals sign: it cannot be named in scores', a.key, error=True)
    for c in flow.criteria:
        if not c.weight:
            flow.issue('WEIGHT', 'This criterion has no weight', c.key, incomplete=True)
        elif hundredths(c.weight) is None:
            flow.issue('WEIGHT', 'The weight "%s" is not a number from 0 to 1000 with at most two decimals' % c.weight, c.key, error=True)
            flow.left_out.append('%s: weight %s is not read' % (c.title, c.weight))
        for part in filter(None, map(str.strip, raw[c.key]['scores'].split(','))):
            name, equals, value = (t.strip() for t in part.partition('='))
            at = number.get(squash_text(name))
            why = ''
            if not equals:
                why = 'score part %s is not read' % part
            elif at is None:
                why = 'score %s, which is not for an alternative, is not read' % part
            elif at in c.scores:
                why = 'the second score %s is not read (written twice)' % part
            else:
                c.scores[at] = value
                if hundredths(value) is None:
                    why = 'score %s for %s is not read' % (value or '(empty)', flow.alternatives[at].title)
                    c.scores[at] = value or NOT_READ
            if why:
                flow.issue('SCORE', why[0].upper() + why[1:], c.key, error=True)
                flow.left_out.append('%s: %s' % (c.title, why))
        missing = [a.title for i, a in enumerate(flow.alternatives) if i not in c.scores]
        if missing:
            flow.issue('SCORE', 'This criterion has no score for ' + ', '.join(missing), c.key, incomplete=True)
    if flow.criteria and total_weight(flow) == 0:
        flow.issue('WEIGHT', 'Every weight is 0: no weighted score can be worked out', None)


def caption(flow: Flow) -> str:
    return ', '.join((plural(len(flow.needs), 'need'), plural(len(flow.alternatives), 'alternative'), plural(len(flow.criteria), 'criterion', 'criteria'),
                      plural(len(flow.orders), 'order')))


def _headings(xs: Sequence[float], widths: Sequence[float], y: float) -> tuple[list[dict[str, Any]], float]:
    """The headings of the columns with an arrow in each gap; also their height."""
    lines = [wrap_text(t, w - 12, 13) for t, w in zip(HEADINGS, widths)]
    height = 12.0 + 17 * max(map(len, lines))
    items = []
    for i, (x, w, own) in enumerate(zip(xs, widths, lines)):
        items.append(s.item('view', (x, y, w, height), [s.rounded(x, y, w, height, PALE, GREY, 4, 1),
                                                        *texts(own, x + 6, y + 19, 13, 17, **{'font-weight': 700})]))
        if i + 1 < len(xs):
            ax, bx, my = x + w + 8, x + w + BETWEEN - 8, y + height / 2
            items.append(s.item('view', (ax, my - 4, bx - ax, 8.0), [s.line((ax, my), (bx - 5, my)),
                                                                     s.polygon([(bx - 6, my - 4), (bx, my), (bx - 6, my + 4)], '#475569', '#475569', 1)]))
    return items, height


def _cards(entries: Sequence[Entry], x: float, y: float, width: float) -> list[dict[str, Any]]:
    out = []
    for e in entries:
        title, line = wrap_text(e.title, width - 12, 13), wrap_text(e.line, width - 12, 11)
        height = max(32.0, 12.0 + 17 * len(title) + 14 * len(line))
        out.append(s.item('view', (x, y, width, height), [
            s.rounded(x, y, width, height, WHITE, OUTLINE, 4, 1), *texts(title, x + 6, y + 19, 13, 17, **{'font-weight': 700}),
            *texts(line, x + 6, y + 6 + 17 * len(title) + 11, 11, 14)]))
        y += height + CARD_GAP
    return out


def _matrix_widths(flow: Flow) -> list[float]:
    total = total_weight(flow)
    names = max(110.0, 12 + widest(['Criterion', 'Weighted score', *(c.title for c in flow.criteria)], 12))
    weight = max(60.0, 12.0 + max([whole('Weight', 12), whole(NOT_KNOWN if total is None else shown(total), 12),
                                   *(whole(cell_text(c.weight), 12) for c in flow.criteria)]))
    cells = [cell_text(t) for c in flow.criteria for t in c.scores.values()] + [weighted(flow, i) for i in range(len(flow.alternatives))]
    each = max([76.0, 12 + widest([a.title for a in flow.alternatives], 12), *(12.0 + whole(t, 12) for t in cells)])
    return [names, weight, *[each] * len(flow.alternatives)]


def _matrix(flow: Flow, widths: Sequence[float], x: float, y: float, width: float) -> list[dict[str, Any]]:
    """The evaluation matrix and the line that says how the weighted score is worked out. Every alternative is drawn the same way."""
    each = range(len(flow.alternatives))
    rows = [table_row(y, widths, [Cell('Criterion', 700, fill=PALE), *(Cell(t, 700, True, PALE) for t in ('Weight', *(a.title for a in flow.alternatives)))],
                      x=x)]
    for c in flow.criteria:
        cells = [Cell(c.title, 600, fill=PALE), *(Cell(t, None, True) for t in (cell_text(c.weight), *(cell_text(c.scores.get(i, '')) for i in each)))]
        rows.append(table_row(bottom(rows[-1]), widths, cells, middle=True, x=x))
    if flow.criteria:
        total = total_weight(flow)
        values = ['Weighted score', NOT_KNOWN if total is None else shown(total), *(weighted(flow, i) for i in each)]
        rows.append(table_row(bottom(rows[-1]), widths, [Cell(t, 700, i > 0, PALE, OUTLINE, 1.5, middle=True, one_line=True) for i, t in enumerate(values)], 32,
                              x=x))
    for row in rows:                                                          # the boxes of the first two columns stand before their texts
        prims = row['primitives']
        second = next(i for i, p in enumerate(prims) if i and p['kind'] == 'path')
        prims.insert(1, prims.pop(second))
    if not flow.criteria:
        return rows
    lines = wrap_text(FORMULA, width - 12, 11)
    top = bottom(rows[-1]) + 6
    return [*rows, s.item('view', (x, top, width, 14.0 * len(lines) + 8), texts(lines, x, top + 13, 11, 14))]


def _fill(status: str, dark: bool) -> str:
    """The shade of a chip: a straight line between the two ends of the ramp, by stage."""
    if status not in STAGES:
        return WHITE
    return '#%02x%02x%02x' % tuple(math.floor(a + (b - a) * STAGES[status] / 100 + 0.5) for a, b in zip(*RAMP[dark]))


def _orders(flow: Flow, x: float, y: float, width: float, dark: bool) -> tuple[list[dict[str, Any]], float]:
    out = []
    for h in flow.handoffs:
        lines = wrap_text(h.title, width - 12, 11)
        out.append(s.item('view', (x, y, width, 14.0 * len(lines) + 4), texts(lines, x + 6, y + 11, 11, 14, **{'font-weight': 700})))
        y = bottom(out[-1])
        for o in h.orders:
            title, line = wrap_text(o.title, width - 12, 12), wrap_text(o.line, width - 12, 11)
            height = max(36.0, 12.0 + 15 * len(title) + 14 * len(line))
            out.append(s.item('view', (x, y, width, height), [
                s.rounded(x, y, width, height, _fill(o.status, dark), OUTLINE, 8, 1, '4 3' if o.status == 'cancelled' else None),
                *texts(title, x + 6, y + 18, 12, 15, **{'font-weight': 700}), *texts(line, x + 6, y + 6 + 15 * len(title) + 11, 11, 14)]))
            y += height + CHIP_GAP
        y += CHIP_GAP
    return out, y


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    flow = analyse(elements)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in flow.issues)
    if not elements:
        return [], None
    matrix = _matrix_widths(flow) if flow.criteria or flow.alternatives else []
    card_width = lambda own: max(150.0, 12 + max(widest([e.title for e in own], 13), widest([e.line for e in own], 11)))
    widths = [card_width(flow.needs), card_width(flow.plans), max(240.0, sum(matrix)), card_width(flow.handoffs),
              max(190.0, 12 + max(widest([h.title for h in flow.handoffs], 11), widest([o.title for o in flow.orders], 12),
                                  widest([o.line for o in flow.orders], 11)))]
    xs = [LEFT + sum(widths[:k]) + BETWEEN * k for k in range(5)]
    wide = xs[4] + widths[4] - LEFT
    items = [caption_strip(caption(flow))]
    drawn, head = _headings(xs, widths, TOP + 28 + GAP)
    items += drawn
    top = low = TOP + 28 + GAP + head + 12
    for k, own in ((0, flow.needs), (1, flow.plans), (3, flow.handoffs)):
        if own:
            items += _cards(own, xs[k], top, widths[k])
            low = max(low, bottom(items[-1]) + CARD_GAP)
    drawn, y = _orders(flow, xs[4], top, widths[4], is_dark(view))
    items += drawn
    if matrix:
        items += _matrix(flow, matrix, xs[2], top, widths[2])
        low = max(low, bottom(items[-1]))
    noted = [(kind, x) for kind, own in (('Need', flow.needs), ('Plan', flow.plans), ('Alternative', flow.alternatives), ('Criterion', flow.criteria))
             for x in own]
    noted += [pair for h in flow.handoffs for pair in (('Handoff', h), *(('Order', o) for o in h.orders))]
    notes = ['%s %s: %s' % (kind, x.title, x.note) for kind, x in noted if x.note]
    return items + lists_and_notes(view, elements, (('Notes', notes), ('Not drawn', flow.left_out)), max(low, y), wide), None
