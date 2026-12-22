##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Change record logs, ``chg.log@1`` (``rendering-change-enablement.md``, ``chgLog`` in ``graph-profiles.ts``, the checks in ``profiles/src/chg.ts``, the rules in ``CHG-RULES.md``).

A header band (log name and note), one table with the columns No., Change, Type, Affected, Plan, Review criteria, Approval records, Status and Outcome, and a caption with the status
counts; notes stand at the right. It only writes down what was written: an approval record is a written record, never an authorisation. Every number is a fixed constant or the label
estimate (``relations.label_width``). The shared helpers of the quality plan (``proc_qplan``) are used."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, sized_note, widest_word, wrap_text

KIND = 'change'
STATUSES = ('proposed', 'approved', 'scheduled', 'implemented', 'closed', 'cancelled')
OUTCOMES = ('successful', 'partial', 'failed', 'rolled back')
DECISIONS = ('approved', 'rejected', 'deferred')
LATE = ('scheduled', 'implemented', 'closed')
EARLY = ('proposed', 'approved', 'scheduled', 'cancelled')
HEADS = ('No.', 'Change', 'Type', 'Affected', 'Plan', 'Review criteria', 'Approval records', 'Status', 'Outcome')
BASE = (44.0, 200.0, 90.0, 150.0, 200.0, 220.0, 220.0, 110.0, 150.0)
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP = 12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0
BOX, IGAP, RCHIP_H, REC_GAP = 10.0, 6.0, 20.0, 4.0
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
NOT = ' (not in criteria)'
DOT = {'proposed': '#3b82f6', 'approved': '#16a34a', 'scheduled': '#8b5cf6', 'implemented': '#0d9488', 'closed': '#64748b', 'cancelled': '#dc2626', 'successful': '#16a34a',
       'partial': '#d97706', 'failed': '#dc2626', 'rolled back': '#8b5cf6', 'rejected': '#dc2626', 'deferred': '#d97706'}


def items_of(value: Any) -> list[str]:
    """``pmList``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def _same(text: str) -> str:
    """``pmSame``: trimmed and lower case."""
    return text.strip().lower()


def analyse(inputs: Sequence[Mapping[str, Any]], log: Any) -> dict[str, Any]:
    """``computeChg``. Each input has ``key``, ``title`` and the values ``kind``, ``id``, ``type``, ``affected``, ``plan``, ``criteria``, ``met``, ``approvals``, ``status``,
    ``outcome``, ``result``, ``note``."""
    issues: list[dict[str, Any]] = []
    counts = [0] * len(STATUSES)
    seen: set[str] = set()
    if not clean_text(log):
        issues.append(make_issue('DDN-CHG-LOG', 'No log name is written (chg_log)', None, incomplete=True))
    rows: list[dict[str, Any]] = []
    for i, n in enumerate(inputs):
        key = n['key']
        kind, status, outcome = clean_text(n.get('kind')), clean_text(n.get('status')), clean_text(n.get('outcome'))
        ident, plan, affected = clean_text(n.get('id')), clean_text(n.get('plan')), items_of(n.get('affected'))

        def bad(code: str, message: str) -> None:
            issues.append(make_issue(code, message, key, error=True))

        def warn(code: str, message: str) -> None:
            issues.append(make_issue(code, message, key))

        if kind and kind != KIND:
            bad('DDN-CHG-KIND', 'The kind of a change must be change')
        status_known, outcome_known = status in STATUSES, outcome in OUTCOMES
        if status and not status_known:
            bad('DDN-CHG-STATUS', 'The status "%s" is not one of %s' % (status, ', '.join(STATUSES)))
        if outcome and not outcome_known:
            bad('DDN-CHG-OUTCOME', 'The outcome "%s" is not one of %s' % (outcome, ', '.join(OUTCOMES)))
        if status_known:
            counts[STATUSES.index(status)] += 1
        met_items, listed = items_of(n.get('met')), items_of(n.get('criteria'))
        have, wanted = {_same(t) for t in met_items}, {_same(t) for t in listed}
        criteria = [{'text': t, 'met': _same(t) in have} for t in listed]
        extras = [t for t in met_items if _same(t) not in wanted]
        for t in extras:
            warn('DDN-CHG-MET', 'The met item "%s" matches no criteria item' % t)
        approvals = []
        for text in items_of(n.get('approvals')):
            at = text.rfind(':')
            who = '' if at < 0 else text[:at].strip()
            decision = '' if at < 0 else text[at + 1:].strip()
            parsed = bool(who) and bool(decision)
            known = parsed and decision in DECISIONS
            if not parsed:
                bad('DDN-CHG-APPROVAL', 'The approval record "%s" is not of the form Who: decision' % text)
            elif not known:
                bad('DDN-CHG-APPROVAL', 'The decision "%s" is not one of %s' % (decision, ', '.join(DECISIONS)))
            approvals.append({'text': text, 'who': who, 'decision': decision, 'parsed': parsed, 'known': known})

        def decided(word: str) -> bool:
            return any(a['known'] and a['decision'] == word for a in approvals)

        if status in LATE and not decided('approved'):
            warn('DDN-CHG-NOAPPROVAL', 'Status %s with no recorded approval' % status)
        if status in LATE and decided('rejected'):
            warn('DDN-CHG-REJECTED', 'Status %s with a rejected record' % status)
        if outcome and status in EARLY:
            warn('DDN-CHG-OUTCOMEEARLY', 'An outcome on a change whose status is %s' % status)
        if status == 'closed' and not outcome:
            warn('DDN-CHG-CLOSED', 'Closed with no outcome')
        if not plan:
            warn('DDN-CHG-PLAN', 'This change has no plan')
        if not affected:
            warn('DDN-CHG-AFFECTED', 'This change has no affected objects')
        if ident:
            k = _same(ident)
            if k in seen:
                warn('DDN-CHG-DUPLICATE', 'The change identifier %s is used twice' % ident)
            else:
                seen.add(k)
        rows.append({'key': key, 'number': i + 1, 'title': clean_text(n.get('title')), 'id': ident, 'type': clean_text(n.get('type')), 'affected': affected, 'plan': plan,
                     'criteria': criteria, 'extras': extras, 'met': sum(1 for c in criteria if c['met']), 'approvals': approvals, 'status': status, 'statusKnown': status_known,
                     'outcome': outcome, 'outcomeKnown': outcome_known, 'result': clean_text(n.get('result')), 'note': clean_text(n.get('note'))})
    if not rows:
        issues.append(make_issue('DDN-CHG-EMPTY', 'No change is written', None))
    return {'rows': rows, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``chgCaption``: "8 changes: proposed 1, approved 1, ...": one count for each status in the fixed order, zero counts left out."""
    n = len(result['rows'])
    parts = ['%s %d' % (st, result['counts'][i]) for i, st in enumerate(STATUSES) if result['counts'][i]]
    return '%d %s%s' % (n, 'change' if n == 1 else 'changes', ': ' + ', '.join(parts) if parts else '')


def _text(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _whole(text: str, size: float) -> int:
    return math.ceil(s.estimate(text, size))


def _chip_w(word: str) -> int:
    return _whole(word, SMALL) + 26


def _chip(x: float, y: float, word: str) -> list[dict[str, Any]]:
    colour = DOT.get(word, LINE_COLOUR)
    return [s.rounded(x, y, _chip_w(word), RCHIP_H, '#ffffff', colour, 10, 1.5), s.oval(x + 6, y + 6, 8, 8, colour, colour, 1), _text(word, x + 18, y + 14, SMALL, **{'font-weight': 700})]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    keys = ('kind', 'id', 'type', 'affected', 'plan', 'criteria', 'met', 'approvals', 'status', 'outcome', 'result', 'note')
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_chg')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in keys}})
    result = analyse(inputs, opts.get('chg_log'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    log, note = s.text_of(opts.get('chg_log')).strip(), s.text_of(opts.get('chg_note')).strip()
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box_ink = theme.accent if theme is not None and theme.dark else INK
    tick_ink = theme.surface if theme is not None and theme.dark else '#ffffff'
    rows = result['rows']
    left, top = 32.0, 64.0

    def crit_of(r: Mapping[str, Any]) -> list[dict[str, Any]]:
        return [*[{'text': c['text'], 'on': c['met']} for c in r['criteria']], *[{'text': t + NOT, 'on': True} for t in r['extras']]]

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def col_max(c: int, *widths: float) -> float:
        return max([BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths]])

    col_w = [
        col_max(0, _whole(str(len(rows)), TITLE)),
        col_max(1, *[w for r in rows for w in (widest_word(r['id'], TITLE), widest_word(r['title'], TEXT), widest_word(r['note'], SMALL))]),
        col_max(2, *[widest_word(r['type'], TEXT) for r in rows]),
        col_max(3, *[widest_word(a, TEXT) for r in rows for a in r['affected']]),
        col_max(4, *[widest_word(r['plan'], TEXT) for r in rows]),
        col_max(5, *[BOX + IGAP + widest_word(x['text'], TEXT) for r in rows for x in crit_of(r)], *[_whole('%d of %d' % (r['met'], len(r['criteria'])), SMALL) for r in rows if r['criteria']]),
        col_max(6, *[max(widest_word(a['who'], TEXT), _chip_w(a['decision'])) if a['parsed'] else widest_word(a['text'], TEXT) for r in rows for a in r['approvals']]),
        col_max(7, *[_chip_w(r['status']) for r in rows if r['status']]),
        col_max(8, *[w for r in rows for w in (_chip_w(r['outcome']) if r['outcome'] else 0, widest_word(r['result'], TEXT))]),
    ]
    table_w, table_x = sum(col_w), left
    col_x = [table_x + sum(col_w[:c]) for c in range(9)]
    band_w = max(table_w, 360.0, widest_word(log, 16) + 2 * PAD, widest_word(note, TITLE) + 2 * PAD)
    band_text = band_w - 2 * PAD
    log_lines = wrap_text(log, band_text, 16) if log else []
    note_lines = wrap_text(note, band_text, TITLE) if note else []
    out: list[dict[str, Any]] = []
    y = top
    if log_lines or note_lines:
        parts = [h for h in (20.0 * len(log_lines), TITLE_LINE * len(note_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(log_lines):
            prims.append(_text(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(log_lines) + 4 if log_lines else 0
        for j, ln in enumerate(note_lines):
            prims.append(_text(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    head_prims: list[dict[str, Any]] = []
    for c in range(9):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_text(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    body = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    for r in rows:
        def inner(c: int) -> float:
            return col_w[c] - 2 * CELL_PAD

        id_l = wrap_text(r['id'], inner(1), TITLE) if r['id'] else []
        title_l, note_l = wrap_text(r['title'], inner(1), TEXT), wrap_text(r['note'], inner(1), SMALL)
        crit_l = [{'on': x['on'], 'lines': wrap_text(x['text'], inner(5) - BOX - IGAP, TEXT)} for x in crit_of(r)]
        crit_n = sum(len(x['lines']) for x in crit_l)
        tally = '%d of %d' % (r['met'], len(r['criteria'])) if r['criteria'] else ''
        aff_l = [wrap_text(a, inner(3), TEXT) for a in r['affected']]
        aff_n = sum(len(x) for x in aff_l)
        plain = [(c, wrap_text(t, inner(c), TEXT)) for c, t in ((2, r['type']), (4, r['plan']))]
        recs = []
        for a in r['approvals']:
            if not a['parsed']:
                lines = wrap_text(a['text'], inner(6), TEXT)
                recs.append({'a': a, 'lines': lines, 'single': False, 'height': LINE * len(lines)})
                continue
            lines = wrap_text(a['who'], inner(6), TEXT)
            single = len(lines) == 1 and _whole(lines[0], TEXT) + IGAP + _chip_w(a['decision']) <= inner(6)
            recs.append({'a': a, 'lines': lines, 'single': single, 'height': RCHIP_H if single else LINE * len(lines) + 4 + RCHIP_H})
        rec_h = sum(x['height'] for x in recs) + REC_GAP * max(0, len(recs) - 1)
        res_l = wrap_text(r['result'], inner(8), TEXT)
        out_h = (RCHIP_H + (4 if res_l else 0) if r['outcome'] else 0) + LINE * len(res_l)
        height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(id_l) + LINE * len(title_l) + SMALL_LINE * len(note_l), 2 * CELL_PAD + LINE * aff_n,
                     2 * CELL_PAD + LINE * crit_n + (4 + SMALL_LINE if tally else 0), 2 * CELL_PAD + rec_h, 2 * CELL_PAD + (RCHIP_H if r['status'] else 0), 2 * CELL_PAD + out_h,
                     *[2 * CELL_PAD + LINE * len(ls) for _, ls in plain])
        p = [s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1) for c in range(9)]
        p.append(_text(str(r['number']), col_x[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
        ty = ry + CELL_PAD
        for j, ln in enumerate(id_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE * len(id_l)
        for j, ln in enumerate(title_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(title_l)
        for j, ln in enumerate(note_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        for c, lines in plain:
            for j, ln in enumerate(lines):
                p.append(_text(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        ai = 0
        for lines in aff_l:
            for ln in lines:
                p.append(_text(ln, col_x[3] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * ai, TEXT))
                ai += 1
        ii = 0
        for x in crit_l:
            top_ = ry + CELL_PAD + LINE * ii
            bx, by = col_x[5] + CELL_PAD, top_ + 3
            p.append(s.rounded(bx, by, BOX, BOX, box_ink if x['on'] else 'none', box_ink, 1, 1))
            if x['on']:
                p.append(s.polygon([(bx + 1.2, by + 5.2), (bx + 2.4, by + 4), (bx + 4.2, by + 5.8), (bx + 7.6, by + 1.8), (bx + 8.8, by + 3), (bx + 4.2, by + 8.2)], tick_ink, 'none', 0))
            for j, ln in enumerate(x['lines']):
                p.append(_text(ln, bx + BOX + IGAP, top_ + TEXT + LINE * j, TEXT))
            ii += len(x['lines'])
        if tally:
            p.append(_text(tally, col_x[5] + CELL_PAD, ry + CELL_PAD + LINE * crit_n + 4 + SMALL, SMALL, opacity=0.75))
        qy = ry + CELL_PAD
        for x in recs:
            qx = col_x[6] + CELL_PAD
            if not x['a']['parsed']:
                for j, ln in enumerate(x['lines']):
                    p.append(_text(ln, qx, qy + TEXT + LINE * j, TEXT))
            elif x['single']:
                p.append(_text(x['lines'][0], qx, qy + 14, TEXT))
                p.extend(_chip(qx + _whole(x['lines'][0], TEXT) + IGAP, qy, x['a']['decision']))
            else:
                for j, ln in enumerate(x['lines']):
                    p.append(_text(ln, qx, qy + TEXT + LINE * j, TEXT))
                p.extend(_chip(qx, qy + LINE * len(x['lines']) + 4, x['a']['decision']))
            qy += x['height'] + REC_GAP
        if r['status']:
            p.extend(_chip(col_x[7] + CELL_PAD, ry + CELL_PAD, r['status']))
        if r['outcome']:
            p.extend(_chip(col_x[8] + CELL_PAD, ry + CELL_PAD, r['outcome']))
        rs = ry + CELL_PAD + (RCHIP_H + 4 if r['outcome'] else 0)
        for j, ln in enumerate(res_l):
            p.append(_text(ln, col_x[8] + CELL_PAD, rs + TEXT + LINE * j, TEXT))
        body.append(s.item(r['key'], (table_x, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    strip_w, strip_y = s.estimate(cap, 13) + 16, ry + 24
    out += body
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _text(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)      # the declared size of a note: the shared note card ignores it (open issue with the DDN team)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, table_w) + 24
        first_rect = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first_rect['bounds']['x'], note_y - first_rect['bounds']['y']) if first_rect else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return out, None
