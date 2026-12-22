##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Risk response plans, ``rrp.plan@1`` (``rendering-risk-response.md``, ``rrpPlan`` in ``graph-profiles.ts``, the checks in ``profiles/src/rrp.ts``, the rules in ``RRP-RULES.md``).

A header band with the plan name, the ladder of assessment level names and the note; one table (No., Risk, Response, Owner, Trigger, Actions, Before, After, Change, Accepted by,
Evidence, Status) with one row for each plan; a caption with the counts; the notes at the right. It records what the author wrote: it never accepts a risk, schedules a
remedy, scores a risk or says that a plan is adequate. Every number is a fixed constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, sized_note, widest_word, wrap_text

KIND = 'plan'
RESPONSES = ('mitigate', 'avoid', 'transfer', 'accept', 'escalate')
STATUSES = ('planned', 'active', 'closed')
HEADS = ('No.', 'Risk', 'Response', 'Owner', 'Trigger', 'Actions', 'Before', 'After', 'Change', 'Accepted by', 'Evidence', 'Status')
BASE = (44.0, 220.0, 112.0, 110.0, 160.0, 200.0, 120.0, 120.0, 72.0, 130.0, 180.0, 90.0)
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP = 12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0
BOX, BOX_GAP, CHIP_MAX, CHIP_PAD, ARROW, RCHIP_H, BULLET = 10.0, 2.0, 200.0, 8.0, 18.0, 20.0, 10.0
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
DOTS = {'mitigate': '#16a34a', 'avoid': '#dc2626', 'transfer': '#2563eb', 'accept': '#d97706', 'escalate': '#8b5cf6'}


def same(text: str) -> str:
    """``rrpSame``: equal ignoring capitals, spaces at both ends and repeated spaces."""
    return re.sub(r'\s+', ' ', text.strip().lower())


def items_of(value: Any) -> list[str]:
    """``rrpList``: split at every semicolon, each item trimmed, empty items dropped (the levels and the actions)."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def analyse(inputs: Sequence[Mapping[str, Any]], plan: Any, levels_text: Any) -> dict[str, Any]:
    """``computeRrp``. Each input has ``key``, ``title`` and ``kind``, ``id``, ``response``, ``owner``, ``trigger``, ``actions``, ``before``, ``after``, ``accepted_by``,
    ``evidence``, ``status``, ``note``."""
    issues: list[dict[str, Any]] = []
    levels = items_of(levels_text)
    names = [same(x) for x in levels]
    if not clean_text(plan):
        issues.append(make_issue('DDN-RRP-PLAN', 'No plan name is written (rrp_plan)', None, incomplete=True))
    if not levels:
        issues.append(make_issue('DDN-RRP-LEVELS', 'No levels are written (rrp_levels): no assessment can be read', None, incomplete=True))
    elif len(set(names)) < 2:
        issues.append(make_issue('DDN-RRP-LEVELS', 'rrp_levels needs at least two different names', None, error=True))
    elif len(set(names)) < len(names):
        issues.append(make_issue('DDN-RRP-LEVELS', 'rrp_levels names a level twice: the first one is used', None, error=True))
    seen: set[str] = set()
    counts = {w: 0 for w in RESPONSES}
    change_counts = {'lower': 0, 'same': 0, 'higher': 0}
    rows: list[dict[str, Any]] = []
    for i, node in enumerate(inputs):
        key = node['key']
        kind = clean_text(node.get('kind'))
        if kind and kind != KIND:
            issues.append(make_issue('DDN-RRP-KIND', 'The kind of a plan must be plan', key, error=True))
        response, status = clean_text(node.get('response')), clean_text(node.get('status'))
        known = response in RESPONSES
        if not response:
            issues.append(make_issue('DDN-RRP-RESPONSE', 'This plan has no response', key, incomplete=True))
        elif not known:
            issues.append(make_issue('DDN-RRP-RESPONSE', 'The response "%s" is not one of avoid, mitigate, transfer, accept, escalate' % response, key, error=True))
        else:
            counts[response] += 1
        if status and status not in STATUSES:
            issues.append(make_issue('DDN-RRP-STATUS', 'The status "%s" is not one of planned, active, closed' % status, key, error=True))
        before, after = clean_text(node.get('before')), clean_text(node.get('after'))

        def at(text: str) -> int:
            return names.index(same(text)) if levels and text and same(text) in names else -1

        bl, al = at(before), at(after)
        for word, text, level in (('before', before, bl), ('after', after, al)):
            if not text:
                issues.append(make_issue('DDN-RRP-STATE', 'The %s assessment is missing' % word, key))
            elif levels and level < 0:
                issues.append(make_issue('DDN-RRP-STATE', 'The %s assessment "%s" is not one of the levels' % (word, text), key, error=True))
        change = '' if bl < 0 or al < 0 else 'lower' if al < bl else 'higher' if al > bl else 'same'
        if change:
            change_counts[change] += 1
        actions = items_of(node.get('actions'))
        owner, trigger, accepted, evidence, ident = (clean_text(node.get(n)) for n in ('owner', 'trigger', 'accepted_by', 'evidence', 'id'))
        if response == 'accept' and not accepted:
            issues.append(make_issue('DDN-RRP-ACCEPT', 'Residual risk accepted by no named person', key))
        if actions and not owner:
            issues.append(make_issue('DDN-RRP-OWNER', 'This plan has actions and no owner', key))
        if not trigger:
            issues.append(make_issue('DDN-RRP-TRIGGER', 'This plan has no trigger', key))
        if change == 'higher':
            issues.append(make_issue('DDN-RRP-HIGHER', 'Residual assessment above the starting assessment', key))
        if status == 'closed' and not evidence:
            issues.append(make_issue('DDN-RRP-CLOSED', 'Closed without follow-up evidence', key))
        if ident:
            k = same(ident)
            if k in seen:
                issues.append(make_issue('DDN-RRP-DUPLICATE', 'The plan identifier %s is used twice' % ident, key))
            else:
                seen.add(k)
        rows.append({'key': key, 'number': i + 1, 'title': clean_text(node.get('title')), 'id': ident, 'response': response, 'known': known, 'owner': owner, 'trigger': trigger,
                     'actions': actions, 'before': before, 'after': after, 'before_level': bl, 'after_level': al, 'change': change, 'accepted_by': accepted,
                     'evidence': evidence, 'status': status, 'note': clean_text(node.get('note'))})
    if not rows:
        issues.append(make_issue('DDN-RRP-EMPTY', 'No plan is written', None))
    return {'levels': levels, 'rows': rows, 'counts': counts, **change_counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``rrpCaption``: "8 plans: 3 mitigate, 1 avoid; 4 lower, 2 same, 1 higher"; zero counts are left out."""
    n = len(result['rows'])
    parts = ['%d %s' % (result['counts'][w], w) for w in RESPONSES if result['counts'][w]]
    changes = ['%d %s' % (result[w], w) for w in ('lower', 'same', 'higher') if result[w]]
    return '%d %s%s%s' % (n, 'plan' if n == 1 else 'plans', ': ' + ', '.join(parts) if parts else '', '; ' + ', '.join(changes) if changes else '')


def _bold(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_rrp')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'id', 'response', 'owner', 'trigger', 'actions', 'before', 'after', 'accepted_by', 'evidence', 'status', 'note')}})
    result = analyse(inputs, opts.get('rrp_plan'), opts.get('rrp_levels'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    plan, note = s.text_of(opts.get('rrp_plan')), s.text_of(opts.get('rrp_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box_ink = theme.accent if theme is not None and theme.dark else INK
    rows, levels = result['rows'], result['levels']
    n = len(levels)
    left, top = 32.0, 64.0
    strip_w = n * BOX + (n - 1) * BOX_GAP if n else 0.0

    def state_name(r: Mapping[str, Any], which: str) -> str:
        level = r[which + '_level']
        return levels[level] if level >= 0 else r[which]

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def chip_w(word: str) -> float:
        return _whole(word, SMALL) + 26.0

    def col_max(c: int, *widths: float) -> float:
        return max(BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths])

    col_w = [
        col_max(0, _whole(str(len(rows)), TITLE)),
        col_max(1, *[w for r in rows for w in (widest_word(r['id'], TITLE), widest_word(r['title'], TEXT), widest_word(r['note'], SMALL))]),
        max(BASE[2], need(widest_word('Response', SMALL)), *[need(chip_w(r['response'])) for r in rows if r['response']]),
        col_max(3, *[widest_word(r['owner'], TEXT) for r in rows]),
        col_max(4, *[widest_word(r['trigger'], TEXT) for r in rows]),
        col_max(5, *[BULLET + widest_word(a, TEXT) for r in rows for a in r['actions']]),
        col_max(6, strip_w, *[widest_word(state_name(r, 'before'), TEXT) for r in rows]),
        col_max(7, strip_w, *[widest_word(state_name(r, 'after'), TEXT) for r in rows]),
        col_max(8, _whole('higher', TEXT)),
        col_max(9, *[widest_word(r['accepted_by'], TEXT) for r in rows]),
        col_max(10, *[widest_word(r['evidence'], TEXT) for r in rows]),
        col_max(11, *[widest_word(r['status'], TEXT) for r in rows]),
    ]
    table_w = sum(col_w)
    table_x = left
    col_x = [table_x + sum(col_w[:c]) for c in range(12)]
    chips = []
    for name in levels:
        lines = wrap_text(name, CHIP_MAX - 2 * CHIP_PAD, TEXT)
        chips.append({'name': name, 'lines': lines, 'width': max(_whole(ln, TEXT) for ln in lines) + 2 * CHIP_PAD, 'height': max(24.0, 10 + LINE * len(lines))})
    band_w = max(table_w, 360.0, widest_word(plan, 16) + 2 * PAD, widest_word(note, TITLE) + 2 * PAD, *[c['width'] + 2 * PAD for c in chips])
    band_text = band_w - 2 * PAD
    plan_lines = wrap_text(plan, band_text, 16) if plan else []
    note_lines = wrap_text(note, band_text, TITLE) if note else []
    places: list[tuple[float, float, dict[str, Any], bool]] = []
    cx = cy = line_h = ladder_h = 0.0
    for i, c in enumerate(chips):
        if i > 0 and cx + ARROW + c['width'] > band_text:
            cy += line_h + 6
            cx = 0.0
            line_h = 0.0
            places.append((cx, cy, c, False))
        elif i > 0:
            cx += ARROW
            places.append((cx, cy, c, True))
        else:
            places.append((0.0, 0.0, c, False))
        cx += c['width']
        line_h = max(line_h, c['height'])
        ladder_h = cy + line_h
    out: list[dict[str, Any]] = []
    y = top
    if plan_lines or chips or note_lines:
        parts = [h for h in (20.0 * len(plan_lines), ladder_h, TITLE_LINE * len(note_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(plan_lines):
            prims.append(_bold(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(plan_lines) + 4 if plan_lines else 0
        for px, py, c, arrow in places:
            bx = left + PAD + px
            prims.append(s.rounded(bx, by + py, c['width'], c['height'], '#ffffff', PALE, 6, 1))
            for j, ln in enumerate(c['lines']):
                prims.append(_bold(ln, bx + CHIP_PAD, by + py + 5 + TEXT + LINE * j, TEXT))
            if arrow:
                ay = by + py + c['height'] / 2
                prims.append(s.path('M%s,%sH%s' % (s._n(bx - ARROW + 3), s._n(ay), s._n(bx - 3)), 'none', box_ink, 1.5))
                prims.append(s.polygon([(bx - 2, ay), (bx - 7, ay - 3), (bx - 7, ay + 3)], box_ink, box_ink, 1))
        by += ladder_h + 4 if ladder_h else 0
        for j, ln in enumerate(note_lines):
            prims.append(_bold(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    head_prims: list[dict[str, Any]] = []
    for c in range(12):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_bold(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    body_out = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    for r in rows:
        def inner(c: int) -> float:
            return col_w[c] - 2 * CELL_PAD

        id_l = wrap_text(r['id'], inner(1), TITLE) if r['id'] else []
        title_l = wrap_text(r['title'], inner(1), TEXT)
        note_l = wrap_text(r['note'], inner(1), SMALL)
        act_l = [wrap_text(a, inner(5) - BULLET, TEXT) for a in r['actions']]
        act_n = sum(len(x) for x in act_l)
        plain = [(c, wrap_text(t, inner(c), TEXT)) for c, t in ((3, r['owner']), (4, r['trigger']), (9, r['accepted_by']), (10, r['evidence']), (11, r['status']))]
        bef_l, aft_l = wrap_text(state_name(r, 'before'), inner(6), TEXT), wrap_text(state_name(r, 'after'), inner(7), TEXT)

        def state_h(lines: list[str]) -> float:
            return 2 * CELL_PAD + LINE * len(lines) + (4 if lines else 0) + BOX if n else 2 * CELL_PAD + LINE * len(lines)

        height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(id_l) + LINE * len(title_l) + SMALL_LINE * len(note_l), 2 * CELL_PAD + RCHIP_H if r['response'] else 0,
                     2 * CELL_PAD + LINE * act_n, state_h(bef_l), state_h(aft_l), *[2 * CELL_PAD + LINE * len(lines) for _, lines in plain])
        p: list[dict[str, Any]] = []
        for c in range(12):
            p.append(s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1))
        p.append(_bold(str(r['number']), col_x[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
        ty = ry + CELL_PAD
        for j, ln in enumerate(id_l):
            p.append(_bold(ln, col_x[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE * len(id_l)
        for j, ln in enumerate(title_l):
            p.append(_bold(ln, col_x[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(title_l)
        for j, ln in enumerate(note_l):
            p.append(_bold(ln, col_x[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        if r['response']:
            colour = DOTS[r['response']] if r['known'] else LINE_COLOUR
            cbx, cby = col_x[2] + CELL_PAD, ry + CELL_PAD
            p.append(s.rounded(cbx, cby, chip_w(r['response']), RCHIP_H, '#ffffff', colour, 10, 1.5))
            p.append(s.oval(cbx + 6, cby + 6, 8, 8, colour, colour, 1))
            p.append(_bold(r['response'], cbx + 18, cby + 14, SMALL, **{'font-weight': 700}))
        for c, lines in plain:
            for j, ln in enumerate(lines):
                p.append(_bold(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        ai = 0
        for lines in act_l:
            p.append(_bold('•', col_x[5] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * ai, TEXT))
            for j, ln in enumerate(lines):
                p.append(_bold(ln, col_x[5] + CELL_PAD + BULLET, ry + CELL_PAD + TEXT + LINE * (ai + j), TEXT))
            ai += len(lines)
        for c, lines, level in ((6, bef_l, r['before_level']), (7, aft_l, r['after_level'])):
            for j, ln in enumerate(lines):
                p.append(_bold(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
            sy = ry + CELL_PAD + LINE * len(lines) + (4 if lines else 0)
            for k in range(n):
                p.append(s.rounded(col_x[c] + CELL_PAD + k * (BOX + BOX_GAP), sy, BOX, BOX, box_ink if k <= level else 'none', box_ink, 1, 1))
        if r['change']:
            p.append(_bold(r['change'], col_x[8] + CELL_PAD, ry + CELL_PAD + TEXT, TEXT, **{'font-weight': 600}))
        body_out.append(s.item(r['key'] if r['key'] in by_key else 'view', (table_x, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    cap_w, cap_y = s.estimate(cap, 13) + 16, ry + 24
    out += [*body_out, s.item('view', (left, cap_y, cap_w, 28.0), [s.rounded(left, cap_y, cap_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _bold(cap, left + 8, cap_y + 19, 13, **{'font-weight': 600})])]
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
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return out, None
