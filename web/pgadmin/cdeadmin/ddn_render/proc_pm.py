##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Postmortem records, ``pm.record@1`` (``rendering-postmortem.md``, ``pmRecord`` in ``graph-profiles.ts``, the checks in ``profiles/src/pm.ts``, the rules in ``PM-RULES.md``).

A header band (title, incident, summary, impact, note), then the sections Timeline (time column, rule with a dot for each event, text, source and note), Contributing factors (cards
F1, F2, ...) and Follow-up actions (a table with a status chip), the elements whose kind is missing or unknown, the caption and the notes at the right. It records what the author
wrote: it never infers a cause, names a root cause, assigns blame or says that a follow-up will prevent a recurrence. Every number is a fixed constant or the label estimate."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, num_text, sized_note, widest_word, wrap_text

KINDS = ('event', 'factor', 'action')
STATUSES = ('open', 'in progress', 'done', 'dropped')
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP, RCHIP_H, DOT, HEAD, NUM_W = (
    12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0, 20.0, 10.0, 15.0, 52.0)
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
DOTS = {'open': '#2563eb', 'in progress': '#d97706', 'done': '#16a34a', 'dropped': '#64748b'}
HEADS = ('No.', 'Action', 'Owner', 'Due', 'Addresses', 'Status', 'Evidence')
BASE = (44.0, 220.0, 110.0, 90.0, 100.0, 112.0, 180.0)


def items_of(value: Any) -> list[str]:
    """``pmList``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def _same(text: str) -> str:
    return text.strip().lower()


def analyse(inputs: Sequence[Mapping[str, Any]], title: Any) -> dict[str, Any]:
    """``computePm``. Each input has ``key``, ``title`` and the texts ``kind``, ``time``, ``source``, ``category``, ``evidence``, ``owner``, ``due``, ``status``,
    ``addresses``, ``note``."""
    issues: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    factors: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    raw: list[Mapping[str, Any]] = []
    if not clean_text(title):
        issues.append(make_issue('DDN-PM-TITLE', 'No postmortem title is written (pm_title)', None, incomplete=True))
    for node in inputs:
        key, kind, t = node['key'], clean_text(node.get('kind')), clean_text(node.get('title'))
        if kind == 'event':
            events.append({'key': key, 'title': t, 'time': clean_text(node.get('time')), 'source': clean_text(node.get('source')), 'note': clean_text(node.get('note'))})
            if not clean_text(node.get('time')):
                issues.append(make_issue('DDN-PM-TIME', 'This event has no time', key))
        elif kind == 'factor':
            factors.append({'key': key, 'number': len(factors) + 1, 'title': t, 'category': clean_text(node.get('category')), 'evidence': clean_text(node.get('evidence')),
                            'note': clean_text(node.get('note'))})
            if not clean_text(node.get('evidence')):
                issues.append(make_issue('DDN-PM-EVIDENCE', 'This factor has no evidence', key))
        elif kind == 'action':
            raw.append(node)
        else:
            others.append({'key': key, 'title': t, 'kind': kind})
            if kind:
                issues.append(make_issue('DDN-PM-KIND', 'The kind "%s" is not one of event, factor, action' % kind, key, error=True))
            else:
                issues.append(make_issue('DDN-PM-KIND', 'This element has no kind: write x_pm.kind event, factor or action', key, incomplete=True))
    by_title: dict[str, int] = {}
    for f in factors:
        by_title.setdefault(_same(f['title']), f['number'])                 # an address matches the first factor with the same title
    counts = {w: 0 for w in STATUSES}
    addressed: set[int] = set()
    actions: list[dict[str, Any]] = []
    for i, node in enumerate(raw):
        key = node['key']
        status, owner, evidence = clean_text(node.get('status')), clean_text(node.get('owner')), clean_text(node.get('evidence'))
        known, hit = status in STATUSES, set()
        if status and not known:
            issues.append(make_issue('DDN-PM-STATUS', 'The status "%s" is not one of open, in progress, done, dropped' % status, key, error=True))
        if known:
            counts[status] += 1
        for a in items_of(node.get('addresses')):
            n = by_title.get(_same(a))
            if n is None:
                issues.append(make_issue('DDN-PM-ADDRESS', 'The address "%s" matches no factor' % a, key, error=True))
            else:
                hit.add(n)
        addressed |= hit
        if not hit:
            issues.append(make_issue('DDN-PM-ACTION', 'This action addresses no factor', key))
        if not owner:
            issues.append(make_issue('DDN-PM-ACTION', 'This action has no owner', key))
        if status == 'done' and not evidence:
            issues.append(make_issue('DDN-PM-DONE', 'Done without follow-up evidence', key))
        actions.append({'key': key, 'number': i + 1, 'title': clean_text(node.get('title')), 'owner': owner, 'due': clean_text(node.get('due')), 'status': status, 'known': known,
                        'addresses': sorted(hit), 'evidence': evidence, 'note': clean_text(node.get('note'))})
    for f in factors:
        if f['number'] not in addressed:
            issues.append(make_issue('DDN-PM-UNADDRESSED', 'Factor with no follow-up action', f['key']))
    for lst, word in ((factors, 'factor'), (actions, 'action')):
        seen: set[str] = set()
        for x in lst:
            k = _same(x['title'])
            if not k:
                continue
            if k in seen:
                issues.append(make_issue('DDN-PM-DUPLICATE', 'Two %ss have the title "%s"' % (word, x['title']), x['key']))
            else:
                seen.add(k)
    if not events and not factors and not actions:
        issues.append(make_issue('DDN-PM-EMPTY', 'No event, factor or action is written', None))
    return {'events': events, 'factors': factors, 'actions': actions, 'others': others, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``pmCaption``: "8 events, 5 factors, 6 actions: 2 open, 1 in progress"; the three counts are always written, a status count of zero is left out."""
    def word(n: int, one: str) -> str:
        return '%d %s' % (n, one if n == 1 else one + 's')
    parts = ['%d %s' % (result['counts'][w], w) for w in STATUSES if result['counts'][w]]
    return '%s, %s, %s%s' % (word(len(result['events']), 'event'), word(len(result['factors']), 'factor'), word(len(result['actions']), 'action'),
                             ': ' + ', '.join(parts) if parts else '')


def _lab(text: str, x: float, y: float, size: float, colour: str = INK, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_pm')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'time', 'source', 'category', 'evidence', 'owner', 'due', 'status', 'addresses', 'note')}})
    result = analyse(inputs, opts.get('pm_title'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    title, incident, summary, impact, note = (s.text_of(opts.get(n)) for n in ('pm_title', 'pm_incident', 'pm_summary', 'pm_impact', 'pm_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    dot_ink = theme.accent if theme is not None and theme.dark else INK
    events, factors, actions, others = result['events'], result['factors'], result['actions'], result['others']
    left, top = 32.0, 64.0

    def whole(text: str, size: float) -> float:
        return math.ceil(s.estimate(text, size))

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def chip_w(word: str) -> float:
        return whole(word, SMALL) + 26.0

    def col_max(c: int, *widths: float) -> float:
        return max(BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths])

    def address_text(a: Mapping[str, Any]) -> str:
        return ', '.join('F%d' % n for n in a['addresses'])

    col_w = [col_max(0, whole('A%d' % len(actions), TITLE)),
             col_max(1, *[w for a in actions for w in (widest_word(a['title'], TEXT), widest_word(a['note'], SMALL))]),
             col_max(2, *[widest_word(a['owner'], TEXT) for a in actions]),
             col_max(3, *[widest_word(a['due'], TEXT) for a in actions]),
             col_max(4, *[widest_word(address_text(a), TEXT) for a in actions]),
             max(BASE[5], need(widest_word('Status', SMALL)), *[need(chip_w(a['status'])) for a in actions if a['status']]),
             col_max(6, *[widest_word(a['evidence'], TEXT) for a in actions])]
    table_w = sum(col_w)
    col_x = [left + sum(col_w[:c]) for c in range(len(col_w))]
    tw = max(90.0, 2 * CELL_PAD + max([0.0, *[widest_word(e['time'], TEXT) for e in events]]))
    rule, ev = tw + 8, tw + 26
    wide = max([table_w, 360.0, widest_word(title, 16) + 2 * PAD, widest_word(incident, TITLE) + 2 * PAD, widest_word(summary, TITLE) + 2 * PAD, widest_word(impact, TITLE) + 2 * PAD,
                widest_word(note, TITLE) + 2 * PAD,
                *[ev + CELL_PAD + max(widest_word(e['title'], TITLE), widest_word('Source: ' + e['source'], SMALL), widest_word(e['note'], SMALL)) for e in events],
                *[NUM_W + CARD_PAD + max(widest_word(f['title'], TITLE), widest_word(f['category'], SMALL), widest_word('Evidence: ' + f['evidence'], TEXT), widest_word(f['note'], SMALL))
                  for f in factors]])
    band_text = wide - 2 * PAD
    out: list[dict[str, Any]] = []
    y = top
    blocks = [b for b in (('', wrap_text(title, band_text, 16) if title else [], 16.0, 20.0, 700), ('', wrap_text(incident, band_text, TITLE) if incident else [], TITLE, TITLE_LINE, 600),
                          ('Summary', wrap_text(summary, band_text, TITLE) if summary else [], TITLE, TITLE_LINE, 400),
                          ('Impact', wrap_text(impact, band_text, TITLE) if impact else [], TITLE, TITLE_LINE, 400),
                          ('', wrap_text(note, band_text, TITLE) if note else [], TITLE, TITLE_LINE, 400)) if b[1]]
    if blocks:
        height = CARD_PAD + sum((SMALL_LINE if b[0] else 0) + b[3] * len(b[1]) for b in blocks) + 4 * (len(blocks) - 1) + CARD_PAD
        prims = [s.rounded(left, top, wide, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for i, (name, lines, size, step, weight) in enumerate(blocks):
            if name:
                prims.append(_lab(name, left + PAD, by + SMALL, SMALL, **{'font-weight': 700, 'opacity': .75}))
                by += SMALL_LINE
            for j, ln in enumerate(lines):
                prims.append(_lab(ln, left + PAD, by + size + step * j, size, **({} if weight == 400 else {'font-weight': weight})))
            by += step * len(lines) + (4 if i < len(blocks) - 1 else 0)
        out.append(s.item('view', (left, top, wide, height), prims))
        y = top + height

    def heading(text: str, empty: bool) -> None:
        nonlocal y
        y += 0 if y == top else BLOCK_GAP
        h = HEAD + 9 + (22 if empty else 0)
        prims = [_lab(text, left, y + HEAD, HEAD, **{'font-weight': 700})]
        if empty:
            prims.append(_lab('none written', left + PAD, y + HEAD + 9 + 14, TEXT, **{'opacity': .75}))
        out.append(s.item('view', (left, y, wide, h), prims))
        y += HEAD + 9 + (22 if empty else 0)

    heading('Timeline', not events)
    if events:
        ev_w = wide - ev - CELL_PAD
        centres: list[float] = []
        rows: list[tuple[Mapping[str, Any], float, float, list[dict[str, Any]]]] = []
        for e in events:
            time_l, title_l = wrap_text(e['time'], tw - CELL_PAD, TEXT), wrap_text(e['title'], ev_w, TITLE)
            source_l = wrap_text('Source: ' + e['source'], ev_w, SMALL) if e['source'] else []
            note_l = wrap_text(e['note'], ev_w, SMALL)
            height = max(MIN_ROW, 2 * CARD_PAD + TITLE_LINE * len(title_l) + SMALL_LINE * (len(source_l) + len(note_l)), 2 * CARD_PAD + LINE * len(time_l))
            p: list[dict[str, Any]] = []
            for j, ln in enumerate(time_l):
                p.append(_lab(ln, left, y + CARD_PAD + TEXT + LINE * j, TEXT, **{'font-weight': 600}))
            for j, ln in enumerate(title_l):
                p.append(_lab(ln, left + ev, y + CARD_PAD + TITLE + TITLE_LINE * j, TITLE))
            ty = y + CARD_PAD + TITLE_LINE * len(title_l)
            for j, ln in enumerate(source_l):
                p.append(_lab(ln, left + ev, ty + SMALL + SMALL_LINE * j, SMALL, **{'opacity': .75}))
            ty += SMALL_LINE * len(source_l)
            for j, ln in enumerate(note_l):
                p.append(_lab(ln, left + ev, ty + SMALL + SMALL_LINE * j, SMALL, **{'opacity': .75}))
            centres.append(y + CARD_PAD + DOT / 2 + 3)
            p.append(s.oval(left + rule - DOT / 2, centres[-1] - DOT / 2, DOT, DOT, dot_ink, dot_ink, 1))
            rows.append((e, y, height, p))
            y += height
        if len(events) > 1:
            out.append(s.item('view', (left + rule - 1, centres[0], 2.0, centres[-1] - centres[0]),
                              [s.path('M%s,%sV%s' % (num_text(left + rule), num_text(centres[0]), num_text(centres[-1])), 'none', LINE_COLOUR, 2)]))
        for e, ry, height, p in rows:
            out.append(s.item(e['key'] if e['key'] in by_key else 'view', (left, ry, wide, height), p))
    heading('Contributing factors', not factors)
    for i, f in enumerate(factors):
        f_w = wide - NUM_W - CARD_PAD
        cat_l, title_l = wrap_text(f['category'], f_w, SMALL), wrap_text(f['title'], f_w, TITLE)
        ev_l = wrap_text('Evidence: ' + f['evidence'], f_w, TEXT) if f['evidence'] else []
        note_l = wrap_text(f['note'], f_w, SMALL)
        height = max(MIN_ROW, 2 * CARD_PAD + SMALL_LINE * len(cat_l) + TITLE_LINE * len(title_l) + LINE * len(ev_l) + SMALL_LINE * len(note_l))
        p = [s.rounded(left, y, wide, height, '#f8fafc', PALE, 6, 1), _lab('F%d' % f['number'], left + CARD_PAD, y + CARD_PAD + TITLE, TITLE, **{'font-weight': 700})]
        ty = y + CARD_PAD
        for j, ln in enumerate(cat_l):
            p.append(_lab(ln, left + NUM_W, ty + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700, 'opacity': .75}))
        ty += SMALL_LINE * len(cat_l)
        for j, ln in enumerate(title_l):
            p.append(_lab(ln, left + NUM_W, ty + TITLE + TITLE_LINE * j, TITLE))
        ty += TITLE_LINE * len(title_l)
        for j, ln in enumerate(ev_l):
            p.append(_lab(ln, left + NUM_W, ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(ev_l)
        for j, ln in enumerate(note_l):
            p.append(_lab(ln, left + NUM_W, ty + SMALL + SMALL_LINE * j, SMALL, **{'opacity': .75}))
        out.append(s.item(f['key'], (left, y, wide, height), p))
        y += height + (CARD_PAD if i < len(factors) - 1 else 0)
    heading('Follow-up actions', not actions)
    if actions:
        head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
        head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
        hp: list[dict[str, Any]] = []
        for c in range(len(HEADS)):
            hp.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
            for j, ln in enumerate(head_lines[c]):
                hp.append(_lab(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
        out.append(s.item('view', (left, y, table_w, head_h), hp))
        y += head_h
        for a in actions:
            def inner(c: int) -> float:
                return col_w[c] - 2 * CELL_PAD
            title_l, note_l = wrap_text(a['title'], inner(1), TEXT), wrap_text(a['note'], inner(1), SMALL)
            plain = [(c, wrap_text(t, inner(c), TEXT)) for c, t in ((2, a['owner']), (3, a['due']), (4, address_text(a)), (6, a['evidence']))]
            height = max(MIN_ROW, 2 * CELL_PAD + LINE * len(title_l) + SMALL_LINE * len(note_l), 2 * CELL_PAD + RCHIP_H if a['status'] else 0.0,
                         *[2 * CELL_PAD + LINE * len(lines) for _, lines in plain])
            p = [s.rounded(col_x[c], y, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1) for c in range(len(HEADS))]
            p.append(_lab('A%d' % a['number'], col_x[0] + CELL_PAD, y + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
            for j, ln in enumerate(title_l):
                p.append(_lab(ln, col_x[1] + CELL_PAD, y + CELL_PAD + TEXT + LINE * j, TEXT))
            for j, ln in enumerate(note_l):
                p.append(_lab(ln, col_x[1] + CELL_PAD, y + CELL_PAD + LINE * len(title_l) + SMALL + SMALL_LINE * j, SMALL, **{'opacity': .75}))
            if a['status']:
                colour = DOTS[a['status']] if a['known'] else LINE_COLOUR
                cx, cy, cw = col_x[5] + CELL_PAD, y + CELL_PAD, chip_w(a['status'])
                p += [s.rounded(cx, cy, cw, RCHIP_H, '#ffffff', colour, 10, 1.5), s.oval(cx + 6, cy + 6, 8, 8, colour, colour, 1),
                      _lab(a['status'], cx + 18, cy + 14, SMALL, **{'font-weight': 700})]
            for c, lines in plain:
                for j, ln in enumerate(lines):
                    p.append(_lab(ln, col_x[c] + CELL_PAD, y + CELL_PAD + TEXT + LINE * j, TEXT))
            out.append(s.item(a['key'], (left, y, table_w, height), p))
            y += height
    if others:
        heading('Kind missing or unknown', False)
        for o in others:
            lines = wrap_text(o['title'] + (' (kind written: %s)' % o['kind'] if o['kind'] else ' (no kind written)'), wide - 2 * PAD, TEXT)
            height = 4 + LINE * len(lines)
            out.append(s.item(o['key'], (left, y, wide, height), [_lab(ln, left + PAD, y + 2 + TEXT + LINE * j, TEXT) for j, ln in enumerate(lines)]))
            y += height
    cap = caption(result)
    strip_w, strip_y = s.estimate(cap, 13) + 16, y + 24
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1),
                                                                _lab(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)      # the declared size of a note: the shared note card ignores it (open issue with the DDN team)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + wide + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return out, None
