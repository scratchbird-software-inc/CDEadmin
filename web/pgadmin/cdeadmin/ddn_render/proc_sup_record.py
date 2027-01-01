##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Supplier collaboration records, ``sup.record@1`` (``SUP-RULES.md`` and ``rendering-supplier-collaboration.md``).

A band with the record name and the two parties, and a table each for the commitments, the issues and the handoffs as the two sides wrote them. A tick is only a
written record that a side said it agrees: no contract is read, no date is parsed and no supplier is scored."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, wrap_text

KINDS = ('commitment', 'issue', 'handoff')
STATUSES: dict[str, tuple[str, ...]] = {'commitment': ('open', 'delivered', 'accepted', 'disputed'), 'issue': ('open', 'resolved', 'withdrawn'), 'handoff': ()}
COLOURS = {'open': '#2563eb', 'delivered': '#d97706', 'accepted': '#16a34a', 'resolved': '#16a34a', 'disputed': '#dc2626', 'withdrawn': '#64748b'}
AGREED = ('both', 'buyer', 'supplier', 'none')
PARTIES = {'commitment': ('party',), 'issue': ('raised',), 'handoff': ('from', 'to')}
FIELDS = ('id', 'party', 'due', 'status', 'evidence', 'agreed', 'note', 'raised', 'commitment', 'from', 'to', 'time')
FIRST, LAST = (('No.', 44, 'number'),), (('Evidence', 180, 'evidence'), ('Confirmed', 100, 'agreed'))
SECTIONS = {'commitment': ('Commitments', (*FIRST, ('Commitment', 220, 'entry'), ('Party', 110, 'party'), ('Due', 90, 'due'), ('Status', 112, 'status'),
                                           *LAST)),
            'issue': ('Issues', (*FIRST, ('Issue', 220, 'entry'), ('Raised by', 110, 'raised'), ('Concerns', 110, 'concerns'), ('Status', 112, 'status'),
                                 *LAST)),
            'handoff': ('Handoffs', (*FIRST, ('Handoff', 220, 'entry'), ('From', 100, 'from'), ('To', 100, 'to'), ('Time', 90, 'time'),
                                     ('Concerns', 110, 'concerns'), *LAST))}
TICK = ((1.2, 5.2), (2.4, 4.0), (4.2, 5.8), (7.6, 1.8), (8.8, 3.0), (4.2, 8.2))
FAINT = {'opacity': 0.75}


def analyse(objects: Sequence[Mapping[str, Any]], record: Any, buyer: Any, supplier: Any) -> dict[str, Any]:
    """The entries of each kind (with ``number``, ``concerns`` and whether the ``known`` status is a word of the kind), the objects of no known kind and the
    checks. An object has ``key``, ``title`` and its fields as written."""
    issues: list[dict[str, Any]] = []

    def issue(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-SUP-' + code, message, key, **flags))

    for value, what in ((record, 'record name is written (sup_record)'), (buyer, 'buyer is written (sup_buyer)'),
                        (supplier, 'supplier is written (sup_supplier)')):
        if not clean_text(value):
            issue('RECORD', 'No ' + what, None, incomplete=True)
    parties = {r.same(clean_text(value)) for value in (buyer, supplier)} - {''}
    by_kind: dict[str, list[dict[str, Any]]] = {kind: [] for kind in KINDS}
    unread, entries = [], []
    for o in objects:
        x = {'key': o['key'], 'title': clean_text(o.get('title')), 'kind': clean_text(o.get('kind')), **{n: clean_text(o.get(n)) for n in FIELDS}}
        kind = x['kind']
        if kind not in by_kind:
            unread.append(x)
            if kind:
                issue('KIND', 'The kind "%s" is not one of %s' % (kind, ', '.join(KINDS)), x['key'], error=True)
            else:
                issue('KIND', 'This element has no kind (%s)' % ', '.join(KINDS), x['key'], incomplete=True)
            continue
        by_kind[kind].append(x)
        entries.append(x)
        x.update(number='%s%d' % (kind[0].upper(), len(by_kind[kind])), known=x['status'] in STATUSES[kind])
    commitments: dict[str, dict[str, Any]] = {}
    for x in by_kind['commitment']:
        if x['id']:
            commitments.setdefault(r.same(x['id']), x)
    seen: set[tuple[str, str]] = set()
    for x in entries:
        kind, key = x['kind'], x['key']
        match = commitments.get(r.same(x['commitment'])) if kind != 'commitment' else None
        x['concerns'] = '%s %s' % (match['number'], match['id']) if match else x['commitment']
        if x['status'] and STATUSES[kind] and not x['known']:
            issue('STATUS', 'The status "%s" is not one of %s' % (x['status'], ', '.join(STATUSES[kind])), key, error=True)
        if x['agreed'] and x['agreed'] not in AGREED:
            issue('AGREED', 'The agreed word "%s" is not one of %s' % (x['agreed'], ', '.join(AGREED)), key, error=True)
        for name in PARTIES[kind]:
            if x[name] and r.same(x[name]) not in parties:
                issue('PARTY', '"%s" (%s) is neither the buyer nor the supplier' % (x[name], name), key)
        if kind == 'handoff' and x['from'] and r.same(x['from']) == r.same(x['to']):
            issue('PARTY', 'This handoff goes from a party to itself', key)
        if kind != 'commitment' and x['commitment'] and match is None:
            issue('COMMITMENT', '"%s" is not the id of a commitment' % x['commitment'], key)
        if kind == 'commitment' and x['status'] == 'disputed' and x['agreed'] == 'both':
            issue('DISPUTED', 'Disputed but confirmed by both', key)
        if kind == 'commitment' and x['status'] in ('delivered', 'accepted') and not x['evidence']:
            issue('EVIDENCE', 'The status is %s and no evidence is written' % x['status'], key)
        if kind != 'handoff' and x['id']:
            name = (kind, r.same(x['id']))
            if name in seen:
                issue('DUPLICATE', 'Two %ss have the id "%s"' % (kind, x['id']), key)
            seen.add(name)
    if not entries:
        issue('EMPTY', 'No commitment, issue or handoff is written', None)
    return {**by_kind, 'unread': unread, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    parts = []
    for kind, prefix in (('commitment', ''), ('issue', 'issue ')):
        for word in STATUSES[kind]:
            count = sum(x['status'] == word for x in result[kind])
            if count:
                parts.append('%s%s %d' % (prefix, word, count))
    both = '%d confirmed by both' % sum(x['agreed'] == 'both' for kind in KINDS for x in result[kind])
    return '%s: %s%s' % (', '.join(r.plural(len(result[kind]), kind) for kind in KINDS), ', '.join(parts) + '; ' if parts else '', both)


def _confirmed(agreed: str, ink: str, tick: str) -> r.Part:
    """The two boxes with their letters, and the word as written under them."""
    second = 10 + 3 + r.whole('B', 11) + 8

    def draw(x: float, y: float, width: float) -> list[dict[str, Any]]:
        prims = []
        for letter, left, ticked in (('B', x, agreed in ('both', 'buyer')), ('S', x + second, agreed in ('both', 'supplier'))):
            prims.append(s.rounded(left, y + 3, 10, 10, ink if ticked else 'none', ink, 1, 1))
            if ticked:
                prims.append(s.polygon([(left + dx, y + 3 + dy) for dx, dy in TICK], tick, 'none', 0))
            prims.append(s.label(letter, left + 13, y + 12, 11))
        return prims + r.lines_at(wrap_text(agreed, width, 12), x, y + 28, 12)
    return r.Part(max(second + 10 + 3 + r.whole('S', 11), r.widest(agreed, 12)), lambda w: 16 + 15.0 * len(wrap_text(agreed, w, 12)), draw)


def _parties(buyer: str, supplier: str) -> r.Part:
    """The two boxes of the parties side by side, 12 apart."""
    def texts(width: float) -> tuple[int, list[list[str]], float]:
        box = math.floor((width - 12) / 2)
        lines = [wrap_text(name, box - 16, 13) for name in (buyer, supplier)]
        return box, lines, 8 + 14 + 17.0 * max(1, *(len(ls) for ls in lines)) + 8

    def draw(x: float, y: float, width: float) -> list[dict[str, Any]]:
        box, lines, height = texts(width)
        prims = []
        for word, ls, left in (('Buyer', lines[0], x), ('Supplier', lines[1], x + box + 12)):
            prims += [s.rounded(left, y, box, height, r.WHITE, r.PALE, 6, 1), s.label(word, left + 8, y + 19, 11, **r.BOLD, **FAINT),
                      *r.lines_at(ls, left + 8, y + 35, 13)]
        return prims
    least = max(r.widest(buyer, 13), r.widest(supplier, 13), r.widest('Supplier', 11)) + 16
    return r.Part(2 * least + 12, lambda w: texts(w)[2], draw)


def _cell(x: Mapping[str, Any], field: str, box_inks: tuple[str, str]) -> list[r.Part]:
    if field == 'number':
        return [r.text_part(x['number'], 13, **r.BOLD)]
    if field == 'entry':
        return [r.text_part(x['id'], 13, **r.BOLD), r.text_part(x['title'], 12), r.text_part(x['note'], 11, **FAINT)]
    if field == 'status':
        return [r.chip_part(x['status'], COLOURS[x['status']] if x['known'] else r.LINE_COLOUR, 20.0)] if x['status'] else []
    return [_confirmed(x['agreed'], *box_inks)] if field == 'agreed' else [r.text_part(x[field], 12)]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    options = s.options(view)
    record, buyer, supplier, note = (clean_text(options.get(name)) for name in ('sup_record', 'sup_buyer', 'sup_supplier', 'sup_note'))
    result = analyse([{**s.metadata(o, 'x_sup'), 'key': o.id, 'title': r.title_written(o)} for o in elements if o.role == 'object'], record, buyer, supplier)
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    inks = (theme.accent, theme.surface) if theme is not None and theme.dark else (r.INK, r.WHITE)
    tables = []
    for kind, (title, columns) in SECTIONS.items():
        rows = [[_cell(x, field, inks) for _, _, field in columns] for x in result[kind]]
        widths = [float(max(least, r.widest(head, 11) + 12, *(r.stack_width(row[c]) for row in rows))) for c, (head, least, _) in enumerate(columns)]
        tables.append((title, [head for head, _, _ in columns], widths, list(zip(result[kind], rows))))
    boxes = _parties(buyer, supplier)
    wide = max(360.0, *(sum(widths) for _, _, widths, _ in tables), r.widest(record, 16) + 24.0, r.widest(note, 13) + 24.0, boxes.least + 24.0)
    blocks = [[r.text_part(record, 16, **r.BOLD)] if record else [], [boxes], [r.text_part(note, 13)] if note else []]
    out = [r.band_item([block for block in blocks if block], wide)]

    def heading(text: str, empty: bool = False) -> None:
        y = r.bottom(out[-1]) + 16
        prims = [s.label(text, r.LEFT, y + 15, 15, **r.BOLD), *([s.label('none written', r.LEFT + 12, y + 38, 12, **FAINT)] if empty else [])]
        out.append(s.item('view', (r.LEFT, y, wide, 46.0 if empty else 24.0), prims))

    for title, heads, widths, rows in tables:
        heading(title, not rows)
        if rows:
            out.append(r.head_item(r.LEFT, r.bottom(out[-1]), widths, heads, least=28.0))
        for x, cells in rows:
            out.append(r.stack_row(r.LEFT, r.bottom(out[-1]), widths, cells, 2, x['key']))
    if result['unread']:
        heading('Kind missing or unknown')
    for x in result['unread']:
        out.append(r.entry_item(r.unread(x['title'], x['kind']), r.bottom(out[-1]), wide, x['key']))
    out.append(r.strip(caption(result), r.bottom(out[-1]) + 24, exact=True))
    return [*out, *r.note_items(view, elements, wide)], None
