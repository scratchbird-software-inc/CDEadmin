##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Architecture decision logs, ``adr.log@1`` (``rendering-adr.md``, ``adrLog`` in ``graph-profiles.ts``, the checks in ``profiles/src/adr.ts``, the rules in ``ADR-RULES.md``).

A header band with the log name and the note, one card for each record (a status chip, the number, the title, the date and the sections Context, Decision, Alternatives, Rationale
and Consequences, each only when written), a flow column to the left of the cards with an arrow and a number badge for each supersession link, the caption and the numbered list of
links, and the notes at the right. It records what the author wrote: nothing here decides or judges a decision. Every number is a fixed constant or the label estimate
(``relations.label_width``). The quality plan (``proc_qplan``) uses the same flow column, band, caption, list and note placement, so its helpers are used here."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, num_text, round2, sized_note, widest_word, wrap_text

STATUSES = ('proposed', 'accepted', 'rejected', 'deprecated', 'superseded')
CAPTION_ORDER = ('accepted', 'proposed', 'rejected', 'deprecated', 'superseded')
CHIPS = {'proposed': '#d97706', 'accepted': '#16a34a', 'rejected': '#dc2626', 'deprecated': '#94a3b8', 'superseded': '#8b5cf6'}
PAD, CARD_PAD, CARD_MIN, CARD_GAP, CHIP_H, CHIP_GAP, TEXT, LINE, SMALL, SMALL_LINE, TITLE, TITLE_LINE, NUM, NUM_LINE, BULLET, SECTION_GAP, MIN_CARD = (
    12.0, 8.0, 520.0, 16.0, 20.0, 10.0, 12.0, 15.0, 11.0, 14.0, 14.0, 18.0, 13.0, 17.0, 14.0, 8.0, 40.0)
LANE0, LANE_STEP, BADGE_R, HEAD, HEAD_HALF, LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE = 16.0, 22.0, 9.0, 10.0, 4.0, 17.0, 6.0, 28.0, 13.0
INK, SLATE, LINE_COLOUR, PALE, BLUE = '#1e293b', '#64748b', '#94a3b8', '#cbd5e1', '#1d4ed8'


def items_of(value: Any) -> list[str]:
    """``adrItems``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def _same(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def analyse(inputs: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]], log: Any, known: Sequence[str] = ()) -> dict[str, Any]:
    """``computeAdr``. Each input has ``key``, ``title`` and ``number``, ``status``, ``date``, ``context``, ``decision``, ``alternatives``, ``rationale``, ``consequences``;
    each link has ``key`` (or None), ``from`` (the newer record) and ``to`` (the older record it replaces); ``known`` holds the keys of every element of the view."""
    issues: list[dict[str, Any]] = []
    records: list[dict[str, Any]] = []
    for node in inputs:
        key = node['key']
        number, status = clean_text(node.get('number')), clean_text(node.get('status'))
        r = {'key': key, 'title': node['title'], 'number': number, 'status': status, 'date': clean_text(node.get('date')), 'context': clean_text(node.get('context')),
             'decision': clean_text(node.get('decision')), 'alternatives': items_of(node.get('alternatives')), 'rationale': clean_text(node.get('rationale')),
             'consequences': clean_text(node.get('consequences')), 'name': number or node['title']}
        if not status:
            issues.append(make_issue('DDN-ADR-STATUS', 'This record has no status', key, incomplete=True))
        elif status not in STATUSES:
            issues.append(make_issue('DDN-ADR-STATUS', 'The status "%s" is not one of proposed, accepted, rejected, deprecated, superseded' % status, key, error=True))
        if status in ('accepted', 'rejected', 'deprecated', 'superseded') and not r['decision']:
            issues.append(make_issue('DDN-ADR-FIELD', 'A %s record with no decision text' % status, key))
        if not r['context']:
            issues.append(make_issue('DDN-ADR-FIELD', 'A record with no context', key))
        records.append(r)
    seen: dict[str, str] = {}
    for r in records:
        if r['number']:
            n = _same(r['number'])
            if n in seen:
                issues.append(make_issue('DDN-ADR-DUPLICATE', 'The record number %s is used twice' % r['number'], r['key']))
            else:
                seen[n] = r['key']
    ids = {r['key'] for r in records}
    pairs: set[tuple[str, str]] = set()
    nxt: dict[str, list[str]] = {}
    kept: list[dict[str, Any]] = []

    def reaches(a: str, b: str) -> bool:
        todo, visited = [a], set()
        while todo:
            x = todo.pop()
            if x == b:
                return True
            if x in visited:
                continue
            visited.add(x)
            todo.extend(nxt.get(x, []))
        return False

    for link in links:
        at = link.get('key') or link['from']
        a, z = link['from'], link['to']

        def bad(message: str) -> None:
            issues.append(make_issue('DDN-ADR-SUPERSEDE', message + ': this link is not drawn and not counted', at, error=True))

        if a not in ids or z not in ids:
            if a in known and z in known:
                bad('A supersession link must join two records')
            continue
        if a == z:
            bad('A record cannot supersede itself')
            continue
        if (a, z) in pairs:
            issues.append(make_issue('DDN-ADR-DUPLICATE', 'This link is written twice; it is drawn and counted once', at))
            continue
        if reaches(z, a):
            bad('This link closes a cycle of supersessions')
            continue
        pairs.add((a, z))
        nxt[a] = [*nxt.get(a, []), z]
        kept.append({'key': link.get('key') or a + '\u0000' + z, 'from': a, 'to': z, 'number': len(kept) + 1})
    old = {link['to'] for link in kept}
    for r in records:
        if r['key'] in old and r['status'] and r['status'] != 'superseded':
            issues.append(make_issue('DDN-ADR-SUPERSEDE', 'This record is superseded by a link but its status is %s, not superseded' % r['status'], r['key']))
        if r['status'] == 'superseded' and r['key'] not in old:
            issues.append(make_issue('DDN-ADR-SUPERSEDE', 'The status is superseded but no link supersedes this record', r['key']))
    if not records:
        issues.append(make_issue('DDN-ADR-EMPTY', 'No record is written', None))
    if not clean_text(log):
        issues.append(make_issue('DDN-ADR-LOG', 'No log name is written', None, incomplete=True))
    return {'records': records, 'links': kept, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``adrCaption``: "6 records: 3 accepted, 1 proposed"; a count of zero is left out."""
    n = len(result['records'])
    parts = ['%d %s' % (c, st) for st in CAPTION_ORDER for c in [sum(1 for r in result['records'] if r['status'] == st)] if c]
    return '%d %s%s' % (n, 'record' if n == 1 else 'records', ': ' + ', '.join(parts) if parts else '')


def _bold(text: str, x: float, y: float, size: float, colour: str = s.INK, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, colour, **extra)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    traces = [r for r in relations if r.role == 'sysml.trace' and len(r.endpoints) >= 2]
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_adr')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('number', 'status', 'date', 'context', 'decision', 'alternatives', 'rationale', 'consequences')}})
    result = analyse(inputs, [{'key': r.id, 'from': r.endpoints[0], 'to': r.endpoints[1]} for r in traces], opts.get('adr_log'), [e.id for e in elements])
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    log, note = s.text_of(opts.get('adr_log')), s.text_of(opts.get('adr_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    records = result['records']
    left, top = 32.0, 64.0

    def chip_w(status: str) -> float:
        return math.ceil(s.estimate(status, SMALL)) + 26.0 if status else 0.0

    def sections(r: Mapping[str, Any]) -> list[tuple[str, str]]:
        return [(name, text) for name, text in (('Context', r['context']), ('Decision', r['decision']), ('Alternatives', ''), ('Rationale', r['rationale']),
                                                ('Consequences', r['consequences'])) if (r['alternatives'] if name == 'Alternatives' else text)]

    def need(r: Mapping[str, Any]) -> float:
        return max(chip_w(r['status']) + (CHIP_GAP if r['status'] else 0) + widest_word(r['number'], NUM), widest_word(r['title'], TITLE), widest_word(r['date'], TEXT),
                   widest_word(r['context'], TEXT), widest_word(r['decision'], TEXT), widest_word(r['rationale'], TEXT), widest_word(r['consequences'], TEXT),
                   *[BULLET + widest_word(a, TEXT) for a in r['alternatives']], 90.0) + 2 * PAD

    card_w = max([CARD_MIN, *[need(r) for r in records]])
    text_w = card_w - 2 * PAD
    n_links = len(result['links'])
    flow_w = LANE0 + LANE_STEP * (n_links - 1) + BADGE_R + 12 if n_links else 0.0
    total_w = flow_w + card_w
    card_x = left + flow_w
    band_w = max(total_w, 360.0, widest_word(log, 16) + 2 * PAD, widest_word(note, NUM) + 2 * PAD)
    band_text = band_w - 2 * PAD
    log_lines = wrap_text(log, band_text, 16) if log else []
    note_lines = wrap_text(note, band_text, NUM) if note else []
    out: list[dict[str, Any]] = []
    y = top
    if log_lines or note_lines:
        height = CARD_PAD + 20 * len(log_lines) + (4 if log_lines and note_lines else 0) + NUM_LINE * len(note_lines) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        for j, ln in enumerate(log_lines):
            prims.append(_bold(ln, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, **{'font-weight': 700}))
        sy = top + CARD_PAD + 20 * len(log_lines) + (4 if log_lines else 0)
        for j, ln in enumerate(note_lines):
            prims.append(_bold(ln, left + PAD, sy + NUM + NUM_LINE * j, NUM))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + CARD_GAP
    card_out: list[dict[str, Any]] = []
    blocks: dict[str, tuple[float, float]] = {}
    for r in records:
        x0 = card_x + PAD
        cw = chip_w(r['status'])
        ox = cw + CHIP_GAP if cw else 0.0
        num_lines = wrap_text(r['number'], text_w - ox, NUM) if r['number'] else []
        title_lines = wrap_text(r['title'], text_w, TITLE) if r['title'] else []
        date_lines = wrap_text(r['date'], text_w, TEXT) if r['date'] else []
        head_h = max(CHIP_H if cw else 0.0, NUM_LINE * len(num_lines))
        cy = y + PAD
        body: list[dict[str, Any]] = []
        if cw:
            colour = CHIPS.get(r['status'], '#94a3b8')
            body += [s.rounded(x0, cy, cw, CHIP_H, '#ffffff', colour, 10, 1.5), s.oval(x0 + 6, cy + 6, 8, 8, colour, colour, 1),
                     _bold(r['status'], x0 + 18, cy + 14, SMALL, **{'font-weight': 700})]
        for j, ln in enumerate(num_lines):
            body.append(_bold(ln, x0 + ox, cy + 15 + NUM_LINE * j, NUM, **{'font-weight': 700}))
        cy += head_h
        if title_lines:
            cy += 6 if head_h else 0
            for j, ln in enumerate(title_lines):
                body.append(_bold(ln, x0, cy + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 600}))
            cy += TITLE_LINE * len(title_lines)
        if date_lines:
            cy += 2 if head_h or title_lines else 0
            for j, ln in enumerate(date_lines):
                body.append(_bold(ln, x0, cy + TEXT + LINE * j, TEXT))
            cy += LINE * len(date_lines)
        for name, text in sections(r):
            cy += SECTION_GAP if cy > y + PAD else 0
            body.append(_bold(name, x0, cy + SMALL, SMALL, **{'font-weight': 700}))
            cy += SMALL_LINE
            if name == 'Alternatives':
                for a in r['alternatives']:
                    for j, ln in enumerate(wrap_text(a, text_w - BULLET, TEXT)):
                        if not j:
                            body.append(s.oval(x0 + 1.5, cy + TEXT - 8.5, 5, 5, LINE_COLOUR, LINE_COLOUR, 1))
                        body.append(_bold(ln, x0 + BULLET, cy + TEXT, TEXT))
                        cy += LINE
            else:
                for ln in wrap_text(text, text_w, TEXT):
                    body.append(_bold(ln, x0, cy + TEXT, TEXT))
                    cy += LINE
        height = max(cy + PAD - y, MIN_CARD)
        blocks[r['key']] = (y, height)
        card_out.append(s.item(r['key'], (card_x, y, card_w, height), [s.rounded(card_x, y, card_w, height, '#ffffff', PALE, 8, 1.5), *body]))
        y += height + CARD_GAP
    cards_bottom = y - CARD_GAP if records else y
    link_out: list[dict[str, Any]] = []
    badge_out: list[dict[str, Any]] = []
    drawn: set[tuple[str, str]] = set()
    by_pair = {(link['from'], link['to']): link for link in result['links']}
    for edge in traces:
        pair = (edge.endpoints[0], edge.endpoints[1])
        link = by_pair.get(pair)
        a, z = blocks.get(pair[0]), blocks.get(pair[1])
        if link is None or a is None or z is None or pair in drawn or pair[0] not in by_key or pair[1] not in by_key:
            continue
        drawn.add(pair)

        def spread(side: str) -> float:
            group = [lk for lk in result['links'] if lk[side] == link[side]]
            return (group.index(link) - (len(group) - 1) / 2) * 8

        lane = left + LANE0 + LANE_STEP * (link['number'] - 1)
        ya = round2(a[0] + a[1] / 2 + spread('from'))
        yz = round2(z[0] + z[1] / 2 + spread('to'))
        base = card_x - HEAD
        d = 'M%s,%sH%sV%sH%s' % (num_text(card_x), num_text(ya), num_text(lane), num_text(yz), num_text(base))
        prims = [s.path(d, 'none', SLATE, 1.5), s.polygon([(card_x, yz), (base, yz - HEAD_HALF), (base, yz + HEAD_HALF)], SLATE, SLATE, 1)]
        link_out.append(s.item(edge.id, (lane, min(ya, yz), card_x - lane, abs(yz - ya)), prims, 'relations'))
        mid = round2((ya + yz) / 2)
        badge_out.append(s.item('view', (lane - BADGE_R, mid - BADGE_R, 2 * BADGE_R, 2 * BADGE_R),
                                [s.oval(lane - BADGE_R, mid - BADGE_R, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', INK, 1.5),
                                 _bold(str(link['number']), lane, round2(mid + 4), SMALL, **{'font-weight': 600, 'text-anchor': 'middle'})]))
    cap = caption(result)
    strip_w, strip_y = s.estimate(cap, 13) + 16, cards_bottom + 24
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1),
                                                                _bold(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    named = {r['key']: r['name'] for r in records}
    list_w = max([total_w, *[LIST_INDENT + widest_word(named.get(k, ''), LIST_SIZE) for link in result['links'] for k in (link['from'], link['to'])]])
    ly = strip_y + 28.0 + 20
    for link in result['links']:
        lines = wrap_text('%s supersedes %s' % (named.get(link['from']), named.get(link['to'])), list_w - LIST_INDENT, LIST_SIZE)
        out.append(s.item('view', (left, ly, list_w, LIST_LINE * len(lines)),
                          [_bold('%d.' % link['number'], left, ly + 13, LIST_SIZE, **{'font-weight': 600}),
                           *[_bold(ln, left + LIST_INDENT, ly + 13 + LIST_LINE * i, LIST_SIZE) for i, ln in enumerate(lines)]]))
        ly += LIST_LINE * len(lines) + LIST_GAP
    note_out: list[dict[str, Any]] = []
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)      # the declared size of a note: the shared note card ignores it (open issue with the DDN team)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, total_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        note_out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return [*out, *card_out, *link_out, *badge_out, *note_out], None
