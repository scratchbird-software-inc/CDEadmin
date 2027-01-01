##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Emissions inventories, ``emissions.inventory@1`` (``rendering-emissions-inventory.md``, the rules in ``EMISSIONS-INVENTORY-RULES.md``).

The boundary, the table of the activities with the multiplication across each row, the totals of the scopes, the table of the factors and the lists of how the
numbers were computed, what was not computed and what was not counted. All arithmetic is on whole numbers (thousandths of an amount, millionths of a factor,
billionths of a kilogram): a total adds the unrounded kilograms and rounds once. No factor is supplied, no unit is converted and nothing is judged."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .proc_support import clean_text, is_number, js_text, widest_word, wrap_text

MAX_ACTIVITIES, MAX_FACTORS = 40, 20
AMOUNT, VALUE = (12, 3), (6, 6)                                              # digits before and after the point
KG, TONNE = 10 ** 9, 10 ** 12                                                # billionths of a kilogram in a kilogram and in a tonne
PANEL_W, HEAD_STEP = 640.0, 21.0
NOT_WRITTEN, NOT_COMPUTED = 'not written', 'not computed'
HOW = ('Each value is the amount times the factor value, in kg CO2e (kilograms of carbon dioxide equivalent).',
       'Tonnes (t CO2e) are kg CO2e divided by 1000, rounded half away from zero to three decimals.',
       'A total adds the unrounded kg CO2e of its activities and rounds once. Nothing is converted between units.')
ACTIVITY_HEAD = ('No.', 'Activity', 'Scope', 'Amount', 'x Factor', '= kg CO2e', '= t CO2e', 'Evidence')
TOTAL_HEAD = ('Scope', 'Activities', 'Computed', 'kg CO2e', 't CO2e')
FACTOR_HEAD = ('No.', 'Factor', 'Value (kg CO2e)', 'per', 'Source', 'Year', 'Used by')


def raw_text(value: Any) -> str:
    """A value as written; a small number is written plainly, never with an exponent."""
    return format(Decimal(repr(value)), 'f') if isinstance(value, float) and abs(value) < 1 else js_text(value).strip()


def read_decimal(value: Any, digits: tuple[int, int]) -> int | None:
    """The whole number of smallest parts (``digits[1]`` decimals) of a number or a text, None when it is not read."""
    if not is_number(value) and not isinstance(value, str):
        return None
    before, after = digits
    found = re.fullmatch(r'([0-9]{1,%d})(?:\.([0-9]{1,%d}))?' % (before, after), raw_text(value))
    return int(found.group(1)) * 10 ** after + int((found.group(2) or '').ljust(after, '0')) if found else None


def plain(parts: int, decimals: int) -> str:
    """A whole number of smallest parts in full, without trailing zeros."""
    whole, rest = divmod(parts, 10 ** decimals)
    tail = str(rest).rjust(decimals, '0').rstrip('0')
    return '%d.%s' % (whole, tail) if tail else str(whole)


def tonnes(parts: int) -> str:
    """Billionths of a kilogram as tonnes, rounded half away from zero to three decimals."""
    thousandths = (parts + KG // 2) // KG
    return '%d.%03d' % divmod(thousandths, 1000)


def read_date(value: Any) -> str | None:
    """A year-month-day text that is a real calendar day, else None."""
    return s.text_of(value) if p.day_number(value) is not None else None


def _written(value: Any) -> str:
    return NOT_WRITTEN if value is None else 'not read: ' + raw_text(value)


def analyse(elements: Sequence[parse.Record], relations: Sequence[parse.Record], options: Mapping[str, Any], issues: p.Issues) -> dict[str, Any]:
    """The counted activities and factors, the totals, and the lines of what was not computed and not counted."""
    meta = {e.id: p.setting(e, 'x_emissions') for e in elements}
    activities: dict[str, dict[str, Any]] = {}
    factors: dict[str, dict[str, Any]] = {}
    not_counted: list[str] = []
    things = [e for e in elements if e.role != 'note']
    if not things:
        issues.warn('EMPTY', 'No activity and no factor is written')
    for e in things:
        x, title = meta[e.id], s.text_of(e.props.get('title'))
        kind = clean_text(x.get('kind'))
        name = title or 'An element with no title'
        if not kind:
            issues.missing('KIND', 'This element has no kind: it is not counted', e.id)
            not_counted.append('%s: no kind written, not counted' % name)
            continue
        if p.fold(kind) not in ('activity', 'factor'):
            issues.wrong('KIND', 'The kind of an element must be activity or factor: this one is not counted', e.id)
            not_counted.append('%s, kind %s: not an activity or a factor, not counted' % (name, kind))
            continue
        kind = p.fold(kind)
        into, limit, word = (activities, MAX_ACTIVITIES, 'activities') if kind == 'activity' else (factors, MAX_FACTORS, 'factors')
        if len(into) >= limit:
            issues.wrong('LIMIT', 'More than %d %s: this one is not counted' % (limit, word), e.id)
            not_counted.append('%s, %s: more than %d %s, not counted' % (name, kind, limit, word))
            continue
        if not title:
            issues.missing('NAME', 'This %s has no title' % kind, e.id)
        number = len(into) + 1
        item: dict[str, Any] = {'key': e.id, 'written_title': title, 'title': title or '%s %d' % (kind.capitalize(), number), 'number': number}
        if kind == 'activity':
            scope, amount = p.given(x, 'scope'), p.given(x, 'amount')
            read = clean_text(scope) if clean_text(scope) in ('1', '2', '3') else None
            item.update(scope=read, scope_text=read or _written(scope), amount=read_decimal(amount, AMOUNT), unit=clean_text(x.get('unit')),
                        evidence=clean_text(x.get('evidence')), factor=None)
            item['amount_text'] = plain(item['amount'], AMOUNT[1]) if item['amount'] is not None else _written(amount)
            if scope is None:
                issues.missing('SCOPE', 'This activity has no scope', e.id)
            elif read is None:
                issues.wrong('SCOPE', 'The scope must be 1, 2 or 3', e.id)
            if amount is None:
                issues.missing('AMOUNT', 'This activity has no amount', e.id)
            elif item['amount'] is None:
                issues.wrong('AMOUNT', 'The amount must be a number that is not negative, with at most 12 digits before the point and 3 after it', e.id)
            if not item['unit']:
                issues.missing('UNIT', 'This activity has no unit', e.id)
            if not item['evidence']:
                issues.missing('EVIDENCE', 'This activity has no evidence', e.id)
        else:
            value, year = p.given(x, 'value'), p.given(x, 'year')
            item.update(value=read_decimal(value, VALUE), per=clean_text(x.get('per')), source=clean_text(x.get('source')), used=0)
            item['value_text'] = plain(item['value'], VALUE[1]) if item['value'] is not None else _written(value)
            year_ok = re.fullmatch(r'[0-9]{4}', clean_text(year)) is not None
            item['year_text'] = clean_text(year) if year_ok else _written(year)
            for part, what in ((value, 'value'), (item['per'] or None, 'unit (per)'), (item['source'] or None, 'source'), (year, 'year')):
                if part is None:
                    issues.missing('FACTOR', 'This factor has no %s' % what, e.id)
            if value is not None and item['value'] is None:
                issues.wrong('FACTOR', 'The value must be a number that is not negative, with at most 6 digits before the point and 6 after it', e.id)
            if year is not None and not year_ok:
                issues.wrong('FACTOR', 'The year must be 4 digits', e.id)
        into[e.id] = item
    inside = {key for e in elements for key in p.member_ids(e)}
    for key in [*activities, *factors]:
        if key in inside:
            issues.wrong('OUTSIDE', 'An activity or a factor cannot be inside another element; it is still counted', key)
    for group, word in ((activities, 'activities'), (factors, 'factors')):
        for key, title in p.repeated_titles((i['key'], i['written_title']) for i in group.values()):
            issues.warn('DUPLICATE', 'Two %s have the same title: %s' % (word, title), key)
    for r in relations:
        if r.role != 'assoc':
            continue
        kind = clean_text(p.setting(r, 'x_emissions').get('kind'))
        if kind and p.fold(kind) != 'uses':
            issues.wrong('KIND', 'The kind of a use link must be uses: this link is not counted', r.id)
            not_counted.append('Link of kind %s: not a use link, not counted' % kind)
            continue
        a, f = (activities.get(r.endpoints[0]), factors.get(r.endpoints[1])) if len(r.endpoints) >= 2 else (None, None)
        if a is None or f is None:
            issues.wrong('LINK', 'A use link must run from a counted activity to a counted factor', r.id)
            not_counted.append('Use link not counted: it does not run from an activity to a factor')
        elif a['factor'] is not None:
            issues.wrong('LINK', 'This activity already uses a factor: the first link written is used', r.id)
            not_counted.append('%s to %s: the activity already uses %s, not counted' % (a['title'], f['title'], a['factor']['title']))
        else:
            a['factor'] = f
            f['used'] += 1
    not_computed: list[str] = []
    sums: dict[str | None, list[int]] = {k: [0, 0, 0] for k in ('1', '2', '3', None)}
    for a in activities.values():
        f = a['factor']
        reason, a['kg'] = '', None
        if f is None:
            reason = 'no factor'
            issues.warn('NOFACTOR', 'This activity uses no factor: no emissions are computed for it', a['key'])
        elif a['unit'] and f['per'] and p.fold(a['unit']) != p.fold(f['per']):
            reason = "the unit %s differs from the factor's %s, no conversion" % (a['unit'], f['per'])
            issues.wrong('MISMATCH', 'The unit %s differs from the unit %s of the factor: nothing is converted' % (a['unit'], f['per']), a['key'])
        elif a['amount'] is None:
            reason = 'the amount is not read'
        elif f['value'] is None:
            reason = 'the factor value is not read'
        else:
            a['kg'] = a['amount'] * f['value']
        if reason:
            not_computed.append('A%d %s: %s' % (a['number'], a['title'], reason))
        of_scope = sums[a['scope']]
        of_scope[0] += 1
        of_scope[1] += a['kg'] is not None
        of_scope[2] += a['kg'] or 0
    return {'activities': list(activities.values()), 'factors': list(factors.values()), 'sums': sums, 'not_computed': not_computed, 'not_counted': not_counted,
            'boundary': _boundary(options, issues),
            'caption': '%s, %s' % (p.count_text(len(activities), 'activity', 'activities'), p.count_text(len(factors), 'factor', 'factors'))}


def _boundary(options: Mapping[str, Any], issues: p.Issues) -> list[str]:
    texts = {}
    for name in ('organisation', 'approach'):
        texts[name] = clean_text(options.get(name)) or NOT_WRITTEN
        if texts[name] == NOT_WRITTEN:
            issues.missing('BOUNDARY', 'No %s is written' % name)
    dates = []
    for name in ('period_start', 'period_end'):
        raw = p.given(options, name)
        dates.append(read_date(raw))
        texts[name] = dates[-1] or _written(raw)
        if raw is None:
            issues.missing('PERIOD', 'No %s is written' % name)
        elif dates[-1] is None:
            issues.wrong('PERIOD', '%s must be a real date written year-month-day' % name)
    if dates[0] and dates[1] and dates[1] < dates[0]:
        issues.wrong('PERIOD', 'The period ends before it starts')
    return ['Organisation: ' + texts['organisation'], 'Period: %s to %s' % (texts['period_start'], texts['period_end']), 'Approach: ' + texts['approach']]


def _rows(result: Mapping[str, Any]) -> list[tuple[str, Sequence[str], list[tuple[str, ...]], bool]]:
    """The three tables: heading, header cells, rows, and whether the last row is a total."""
    activities = []
    for a in result['activities']:
        f = a['factor']
        factor = 'F%d: %s kg CO2e per %s' % (f['number'], f['value_text'], f['per'] or NOT_WRITTEN) if f else 'no factor'
        numbers = (NOT_COMPUTED, NOT_COMPUTED) if a['kg'] is None else (plain(a['kg'], 9), tonnes(a['kg']))
        activities.append(('A%d' % a['number'], a['title'], a['scope_text'], '%s %s' % (a['amount_text'], a['unit'] or '(no unit written)'), factor, *numbers,
                           a['evidence']))
    sums = result['sums']
    lines = [('Scope ' + k, sums[k]) for k in ('1', '2', '3')] + ([('No valid scope', sums[None])] if sums[None][1] else [])
    lines.append(('Total', [sum(v[i] for v in sums.values()) for i in range(3)]))
    totals = [(name, str(n), str(done), plain(kg, 9), tonnes(kg)) for name, (n, done, kg) in lines]
    factors = [('F%d' % f['number'], f['title'], f['value_text'], f['per'] or NOT_WRITTEN, f['source'] or NOT_WRITTEN, f['year_text'], str(f['used']))
               for f in result['factors']]
    return [t for t in (('Activities', ACTIVITY_HEAD, activities, False), ('Totals', TOTAL_HEAD, totals, True), ('Factors', FACTOR_HEAD, factors, False))
            if t[2]]


def _widths(head: Sequence[str], rows: Sequence[Sequence[str]]) -> list[float]:
    out = []
    for k, title in enumerate(head):
        column = [r[k] for r in rows]
        longest = max(widest_word(title, 11), *(widest_word(c, 12) for c in column))
        out.append(float(max(64, 12 + longest, min(240, 12 + max(p.whole(title, 11), *(p.whole(c, 12) for c in column))))))
    return out


def _heading(text: str, y: float) -> dict[str, Any]:
    return s.item('view', (p.LEFT, y, p.whole(text, 15), 19.0), [s.label(text, p.LEFT, y + 15, 15, **p.BOLD)])


def _row(texts: Sequence[str], widths: Sequence[float], y: float, least: float, size: float, step: float, fill: str,
         style: Mapping[str, Any]) -> tuple[dict[str, Any], float]:
    lines = [wrap_text(t, w - 12, size) for t, w in zip(texts, widths)]
    h = max(least, 12.0 + step * max(len(ln) for ln in lines))
    x, prims = p.LEFT, []
    for ln, w in zip(lines, widths):
        prims += [p.cell(x, y, w, h, fill), *p.rows(ln, x + 6, y + 6, size, step, **style)]
        x += w
    return s.item('view', (p.LEFT, y, sum(widths), h), prims), y + h


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    result = analyse(elements, relations, s.options(view), p.Issues('SBN-EMISSIONS-', view.id, diagnostics))
    if not elements:
        return None
    caption, caption_w = p.caption(result['caption'])
    y = p.TOP + p.CAPTION_H + p.GAP
    out = [caption, _heading('Boundary', y)]
    y += HEAD_STEP
    lines = [ln for text in result['boundary'] for ln in wrap_text(text, PANEL_W - 24, 12)]
    h = 12.0 + 15 * len(lines)
    out.append(s.item('view', (p.LEFT, y, PANEL_W, h), [p.cell(p.LEFT, y, PANEL_W, h), *p.rows(lines, p.LEFT + 12, y + 6, 12, 15)]))
    y += h + 4
    out.append(s.item('view', (p.LEFT, y, PANEL_W, 14.0), [s.label("Documentation of the author's arithmetic.", p.LEFT, y + 11, 11, opacity=0.85)]))
    y += 14
    wide = max(caption_w, PANEL_W)
    for title, head, rows, total in _rows(result):
        y += p.GAP
        out.append(_heading(title, y))
        y += HEAD_STEP
        widths = _widths(head, rows)
        wide = max(wide, sum(widths))
        item, y = _row(head, widths, y, 24.0, 11, 14, p.HEAD_FILL, p.BOLD)
        out.append(item)
        for k, texts in enumerate(rows, 1):
            last = total and k == len(rows)
            item, y = _row(texts, widths, y, 28.0, 12, 15, p.HEAD_FILL if last else p.PLAIN, p.BOLD if last else {})
            out.append(item)
    items, _bottom = p.listings((('How it is computed', HOW), ('Not computed', result['not_computed']), ('Not counted', result['not_counted'])), y, wide)
    return [*out, *items, *p.notes(view, elements, wide)], None
