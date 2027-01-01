##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Returns and circular flows, ``circular.returns@1`` (``CIRCULAR-RETURNS-RULES.md``, ``rendering-circular-returns.md``).

A loop of five fixed stages, the table of the products returned, two tables of counts and quantities (by reason, by disposition) and the lists of what has
no place in a table. The record is counted and added one unit at a time, in whole thousandths, so a sum is exact; units are never converted and never added
together. Nothing here decides a credit, certifies a material or scores circularity."""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import make_issue

DISPOSITIONS = ('resell', 'repair', 'refurbish', 'remanufacture', 'recycle', 'dispose')
PARTS = ('kind', 'quantity', 'unit', 'assessment', 'disposition', 'recovered', 'recovered_unit', 'evidence', 'note')
WRITTEN = (('quantity', 'quantity'), ('unit', 'unit'), ('disposition', 'disposition'), ('assessment', 'assessment'), ('recovered', 'recovered'),
           ('recovered_unit', 'recovered unit'), ('evidence', 'evidence'), ('note', 'note'))
NUMBER = re.compile(r'(\d{1,9})(?:\.(\d{1,3}))?', re.ASCII)
LEFT, TOP, GAP = 32.0, 64.0, 16.0
STAGES = ('Product returned', 'Return reason', 'Assessment', 'Disposition', 'Recovery')
STAGE_H, STAGE_GAP, STAGE_MIN, ARROW, ARROW_HALF, DROP = 52.0, 36.0, 120.0, 10.0, 5.0, 28.0
TITLE, CELL, LIST_MIN = 13.0, 12.0, 360.0


def thousandths(text: str) -> int | None:
    """A quantity as whole thousandths, or None when the text is not a number of the allowed form."""
    found = NUMBER.fullmatch(text)
    return int(found.group(1)) * 1000 + int((found.group(2) or '').ljust(3, '0')) if found else None


def amount(value: int) -> str:
    whole, rest = divmod(value, 1000)
    return '%d.%s' % (whole, ('%03d' % rest).rstrip('0')) if rest else str(whole)


def share(part: int, total: int, unit: str) -> str:
    """A whole percent of the total of the same unit, a half rounded up."""
    return '%d%% of %s %s' % ((200 * part + total) // (2 * total), amount(total), unit) if total else 'n/a'


def analyse(reasons_in: Sequence[Mapping[str, Any]], objects_in: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The reasons with their products, the two tables, the lists and the checks. A reason has ``key``, ``title``, ``kind``, ``note`` and ``members``; an
    object also the parts of a product (``quantity``, ``unit``, ``assessment``, ``disposition``, ``recovered``, ``recovered_unit``, ``evidence``)."""
    issues: list[dict[str, Any]] = []

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-RETURNS-' + code, message, key, **flags))
    objects = {o['key']: {'key': o['key'], 'title': c.clean_text(o.get('title')), **{n: c.clean_text(o.get(n)) for n in PARTS}} for o in objects_in}
    reason_keys = {r['key'] for r in reasons_in}
    held: set[str] = set()
    names: set[str] = set()
    reasons: list[dict[str, Any]] = []
    products: list[dict[str, Any]] = []
    inner: set[str] = set()
    for o in objects_in:
        for member in o.get('members') or ():
            if member in objects and member not in inner:
                inner.add(member)
                add('OUTSIDE', 'An object cannot be inside a product; it is not counted', member, error=True)
    if not reasons_in:
        add('EMPTY', 'The record has no reason', None)
    for k, r in enumerate(reasons_in):
        title, kind = c.clean_text(r.get('title')), c.clean_text(r.get('kind'))
        if kind and c.squash_text(kind) != 'reason':
            add('KIND', 'The kind of a reason must be reason, not "%s"' % kind, r['key'], error=True)
        if not title:
            add('REASON', 'This reason has no title', r['key'], incomplete=True)
        elif c.squash_text(title) in names:
            add('DUPLICATE', 'Two reasons have the same title: %s' % title, r['key'])
        names.add(c.squash_text(title))
        own: list[dict[str, Any]] = []
        reason = {'key': r['key'], 'title': title or 'Reason %d' % (k + 1), 'note': c.clean_text(r.get('note')), 'products': own}
        seen: set[str] = set()
        for member in r.get('members') or ():
            if member in reason_keys:
                add('OUTSIDE', 'A reason cannot be inside a reason', member, error=True)
            if member not in objects or member in held:
                continue
            held.add(member)
            product = objects[member]
            if product['kind'] and c.squash_text(product['kind']) != 'product':
                continue
            if not product['title']:
                add('PRODUCT', 'This product has no title', member, incomplete=True)
            elif c.squash_text(product['title']) in seen:
                add('DUPLICATE', 'The product %s is written twice in this reason' % product['title'], member)
            seen.add(c.squash_text(product['title']))
            own.append({**product, 'name': product['title'] or 'Product %d' % (len(products) + 1), 'reason': reason['title']})
            products.append(own[-1])
        if not own:
            add('EMPTY', 'This reason has no product', r['key'])
        reasons.append(reason)
    units: dict[str, str] = {}                                              # the unit in lower case -> as first written
    for p in products:
        value = thousandths(p['quantity'])
        p['value'] = value
        p['same_unit'] = c.squash_text(p['unit'])
        word = c.squash_text(p['disposition'])
        p['word'] = word if word in DISPOSITIONS else ''
        if not p['quantity']:
            add('QUANTITY', 'This product has no quantity', p['key'], incomplete=True)
        elif value is None:
            add('QUANTITY', 'The quantity "%s" is not a number from 0 with at most 9 digits before and 3 after the point' % p['quantity'], p['key'], error=True)
        else:
            if value == 0:
                add('QUANTITY', 'The quantity is 0', p['key'])
            if not p['unit']:
                add('QUANTITY', 'This quantity has no unit', p['key'], incomplete=True)
            else:
                units.setdefault(p['same_unit'], p['unit'])
        if not word:
            add('DISPOSITION', 'This product has no disposition', p['key'], incomplete=True)
        elif not p['word']:
            add('DISPOSITION', 'The disposition "%s" is not one of %s' % (p['disposition'], ', '.join(DISPOSITIONS)), p['key'], error=True)
        if p['recovered'] and thousandths(p['recovered']) is None:
            add('RECOVERY', 'The recovered quantity "%s" is not a number from 0 with at most 9 digits before and 3 after the point' % p['recovered'], p['key'],
                error=True)
        if p['recovered'] and not p['recovered_unit']:
            add('RECOVERY', 'The recovered quantity has no unit', p['key'], incomplete=True)
        if p['recovered'] and not p['evidence']:
            add('RECOVERY', 'The recovered quantity has no evidence', p['key'], incomplete=True)
        if p['recovered_unit'] and not p['recovered']:
            add('RECOVERY', 'The recovered unit has no quantity', p['key'], incomplete=True)
    uncounted: list[str] = []
    for key, o in objects.items():
        name = o['title'] or 'Object with no title'
        if o['kind'] and c.squash_text(o['kind']) != 'product':
            add('KIND', 'The kind of a product must be product, not "%s"; it is not counted' % o['kind'], key, error=True)
            uncounted.append('%s, kind %s: not a product, not counted' % (name, o['kind']))
        elif key not in held:
            if key not in inner:
                add('OUTSIDE', 'A product must be inside a reason; it is not counted', key, error=True)
            uncounted.append(', '.join([name] + ['%s %s' % (label, o[part]) for part, label in WRITTEN if o[part]]) + ': not inside a reason, not counted')
    used = [word for word in DISPOSITIONS if any(p['word'] == word for p in products)]
    return {'reasons': reasons, 'products': products, 'units': units, 'dispositions': used, 'uncounted': uncounted, 'issues': issues,
            'by_reason': _groups([(r['title'], r['products']) for r in reasons], units),
            'by_disposition': _groups([(word, [p for p in products if p['word'] == word]) for word in used], units)}


def _groups(groups: Sequence[tuple[str, Sequence[Mapping[str, Any]]]], units: Mapping[str, str]) -> list[list[str]]:
    """The rows of a table of counts: a line for each unit of a group, in the order the units were first written; the title and the count stand on the first."""
    sums: list[dict[str, int]] = []
    total: dict[str, int] = {}
    for _title, products in groups:
        own: dict[str, int] = {}
        for p in products:
            if p['value'] is not None and p['unit']:
                own[p['same_unit']] = own.get(p['same_unit'], 0) + p['value']
                total[p['same_unit']] = total.get(p['same_unit'], 0) + p['value']
        sums.append(own)
    rows: list[list[str]] = []
    for (title, products), own in zip(groups, sums):
        lines = [[amount(own[u]) + ' ' + units[u], share(own[u], total[u], units[u])] for u in units if u in own] or [['', '']]
        rows += [[title if i == 0 else '', str(len(products)) if i == 0 else '', *line] for i, line in enumerate(lines)]
    return rows


def caption(result: Mapping[str, Any]) -> str:
    return ', '.join((c.plural(len(result['products']), 'product'), c.plural(len(result['reasons']), 'reason'), c.plural(len(result['dispositions']),
            'disposition')))


def product_rows(result: Mapping[str, Any]) -> list[list[str]]:
    out = []
    for p in result['products']:
        quantity = ('not written' if not p['quantity'] else 'not read: ' + p['quantity'] if p['value'] is None
                    else '%s %s' % (amount(p['value']), p['unit']) if p['unit'] else amount(p['value']) + ', no unit')
        out.append([p['name'], p['reason'], quantity, p['word'] or ('not read: ' + p['disposition'] if p['disposition'] else 'not written')])
    return out


def lists(result: Mapping[str, Any]) -> list[tuple[str, list[str]]]:
    """The lists under the tables that have an entry."""
    recovery: list[str] = []
    for p in result['products']:
        parts = []
        value = thousandths(p['recovered'])
        unit = ' ' + p['recovered_unit'] if p['recovered_unit'] else ''
        if p['recovered']:
            parts.append(amount(value) + unit + ' recovered' if value is not None else 'recovered not read: ' + p['recovered'] + unit)
        elif unit:
            parts.append('recovered unit%s, no quantity' % unit)
        if p['evidence']:
            parts.append('Evidence: ' + p['evidence'])
        if parts:
            recovery.append('%s: %s' % (p['name'], '. '.join(parts)))
    notes: list[str] = []
    for r in result['reasons']:
        notes += ['%s: %s' % (r['title'], r['note'])] if r['note'] else []
        notes += ['%s: %s' % (p['name'], p['note']) for p in r['products'] if p['note']]
    every = [('Assessment', ['%s: %s' % (p['name'], p['assessment']) for p in result['products'] if p['assessment']]), ('Recovery evidence', recovery),
             ('Notes', notes),
             ('Not counted', result['uncounted'])]
    return [(title, entries) for title, entries in every if entries]


# ---- the drawing -------------------------------------------------------------------------------------------------------------------------------------------

def _loop(result: Mapping[str, Any], top: float) -> tuple[list[dict[str, Any]], float]:
    """Section 4: the five stages, the arrows between them and the dashed way back. Returns the items and the width of a stage."""
    products = result['products']
    counts = (c.plural(len(products), 'product'), c.plural(len(result['reasons']), 'reason'), '%d assessed' % sum(1 for p in products if p['assessment']),
              c.plural(len(result['dispositions']), 'disposition'), '%d with evidence' % sum(1 for p in products if p['evidence']))
    width = max(STAGE_MIN, 24 + max([c.whole(t, TITLE) for t in STAGES] + [c.whole(t, CELL) for t in counts]))
    xs = [LEFT + k * (width + STAGE_GAP) for k in range(len(STAGES))]
    items = [s.item('view', (x, top, width, STAGE_H), [
        s.rounded(x, top, width, STAGE_H, c.PALE, c.LINE_GREY, 8, 1.5), s.label(title, x + width / 2, top + 22, TITLE, **{'text-anchor': 'middle',
                'font-weight': 700}),
        s.label(count, x + width / 2, top + 40, CELL, **{'text-anchor': 'middle'})]) for x, title, count in zip(xs, STAGES, counts)]
    middle, bottom = top + STAGE_H / 2, top + STAGE_H
    for x in xs[1:]:
        items.append(s.item('view', (x - STAGE_GAP, middle - ARROW_HALF, STAGE_GAP, ARROW), [
            s.line((x - STAGE_GAP, middle), (x - ARROW, middle), c.SLATE, 2), c.arrow_head((x, middle), (1.0, 0.0), ARROW, -ARROW_HALF, c.SLATE)]))
    first, last, low = xs[0] + width / 2, xs[-1] + width / 2, bottom + DROP
    way = [((last, bottom), (last, low)), ((last, low), (first, low)), ((first, low), (first, bottom + ARROW))]
    items.append(s.item('view', (first - ARROW_HALF, bottom, last - first + ARROW, DROP), [s.line(a, z, c.SLATE, 2, '6 4') for a, z in way] + [
        c.arrow_head((first, bottom), (0.0, -1.0), ARROW, -ARROW_HALF, c.SLATE), s.label('next cycle', (first + last) / 2, low - 6, CELL,
                                                                                         **{'text-anchor': 'middle', 'opacity': 0.8})]))
    return items, width


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    setting = lambda record: s.metadata(record, 'x_returns')
    row = lambda record: {'key': record.id, 'title': c.written_title(record), 'members': member_ids(record), **{n: setting(record).get(n) for n in PARTS}}
    result = analyse([row(e) for e in elements if e.role == 'container'], [row(e) for e in elements if e.role == 'object'])
    c.report(result['issues'], view, diagnostics)
    if not elements:
        return None
    text = caption(result)
    strip = c.whole(text, TITLE) + 16
    content = [c.caption_strip(text, LEFT, TOP)]
    top = TOP + 28 + GAP
    loop, stage = _loop(result, top)
    content += loop
    y, wide = top + STAGE_H + DROP, max(5 * stage + 4 * STAGE_GAP, strip, LIST_MIN)
    for title, heads, rows in (('Products returned', ('Product', 'Reason', 'Quantity', 'Disposition'), product_rows(result)),
                               ('By reason', ('Reason', 'Returns', 'Quantity', 'Share'), result['by_reason']),
                               ('By disposition', ('Disposition', 'Returns', 'Quantity', 'Share'), result['by_disposition'])):
        if rows:
            items, width, y = c.sheet_table(title, heads, rows, LEFT, y + GAP)
            content += items
            wide = max(wide, width)
    for title, entries in lists(result):
        content.append(c.sheet_list(title, entries, LEFT, y + GAP, wide))
        y = content[-1]['bounds']['y'] + content[-1]['bounds']['height']
    return content + c.moved_notes(view, elements, LEFT + wide + 24, TOP), None
