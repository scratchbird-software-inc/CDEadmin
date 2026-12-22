##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""AI risk assessment records, ``air.risk@1`` (``rendering-ai-risk.md``, ``airRisk`` in ``graph-profiles.ts``, the checks in ``profiles/src/air.ts``, the rules in ``AIR-RULES.md``).

A header band (system, purpose, note), the strip of lifecycle stages, the stakeholder chips, one table (No., Risk, Stakeholders, Stage, Framework, Evaluation, Response, Action, Status),
the caption and the notes at the right. It records what the author wrote: nothing here judges a system, scores a risk or says that the list is complete. Every number is a fixed
constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, num_text, sized_note, widest_word, wrap_text

RESPONSES = ('mitigate', 'accept', 'transfer', 'avoid', 'monitor')
STATUSES = ('open', 'in progress', 'done')
HEADS = ('No.', 'Risk', 'Stakeholders', 'Stage', 'Framework', 'Evaluation', 'Response', 'Action', 'Status')
BASE = (44.0, 220.0, 140.0, 100.0, 120.0, 200.0, 112.0, 180.0, 96.0)
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP = 12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0
CHIP_MAX, CHIP_PAD, ARROW, RCHIP_H, GAP = 200.0, 8.0, 18.0, 20.0, 8.0
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
DOT = {'mitigate': '#16a34a', 'accept': '#d97706', 'transfer': '#2563eb', 'avoid': '#dc2626', 'monitor': '#8b5cf6'}


def same(text: str) -> str:
    """``airSame``: equal ignoring capital letters, spaces at both ends and repeated spaces."""
    return re.sub(r'\s+', ' ', text.strip().lower())


def items_of(value: Any) -> list[str]:
    """``airList``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def analyse(inputs: Sequence[Mapping[str, Any]], system: Any, purpose: Any, stages_text: Any) -> dict[str, Any]:
    """``computeAir``. Each input has ``key``, ``title`` and the texts ``kind``, ``interest``, ``stakeholders``, ``stage``, ``framework``, ``evaluation``, ``response``, ``action``,
    ``status``, ``note``."""
    issues: list[dict[str, Any]] = []
    stages = items_of(stages_text)
    names = [same(n) for n in stages]
    if not clean_text(system):
        issues.append(make_issue('DDN-AIR-SYSTEM', 'No system name is written (air_system)', None, incomplete=True))
    if not clean_text(purpose):
        issues.append(make_issue('DDN-AIR-SYSTEM', 'No purpose is written (air_purpose)', None, incomplete=True))
    if len(set(names)) < len(names):
        issues.append(make_issue('DDN-AIR-STAGES', 'air_stages names a stage twice', None, error=True))
    stakeholders: list[dict[str, Any]] = []
    risks_in: list[Mapping[str, Any]] = []
    for node in inputs:
        kind = clean_text(node.get('kind'))
        if kind == 'stakeholder':
            stakeholders.append({'key': node['key'], 'title': clean_text(node.get('title')), 'interest': clean_text(node.get('interest'))})
        else:
            if kind and kind != 'risk':
                issues.append(make_issue('DDN-AIR-KIND', 'The kind of an object must be stakeholder or risk', node['key'], error=True))
            risks_in.append(node)
    lookup = lambda text: text.strip().lower()
    known = {lookup(st['title']) for st in stakeholders if lookup(st['title'])}
    seen_s: set[str] = set()
    seen_r: set[str] = set()
    counts = {w: 0 for w in RESPONSES}
    for st in stakeholders:
        ident = same(st['title'])
        if ident:
            if ident in seen_s:
                issues.append(make_issue('DDN-AIR-DUPLICATE', 'Two stakeholders have the same title: %s' % st['title'], st['key']))
            else:
                seen_s.add(ident)
    risks: list[dict[str, Any]] = []
    for i, node in enumerate(risks_in):
        key = node['key']
        listed, stage, response, status = items_of(node.get('stakeholders')), clean_text(node.get('stage')), clean_text(node.get('response')), clean_text(node.get('status'))
        evaluation, action, title = clean_text(node.get('evaluation')), clean_text(node.get('action')), clean_text(node.get('title'))
        ok = response in RESPONSES
        if not listed:
            issues.append(make_issue('DDN-AIR-STAKEHOLDER', 'This risk names no stakeholder', key))
        for n in listed:
            if lookup(n) not in known:
                issues.append(make_issue('DDN-AIR-STAKEHOLDER', 'The stakeholder "%s" is not a stakeholder of this view' % n, key, error=True))
        if not stage:
            issues.append(make_issue('DDN-AIR-STAGE', 'This risk has no stage', key))
        elif stages and same(stage) not in names:
            issues.append(make_issue('DDN-AIR-STAGE', 'The stage "%s" is not one of air_stages' % stage, key, error=True))
        if not response:
            issues.append(make_issue('DDN-AIR-RESPONSE', 'This risk has no response', key, incomplete=True))
        elif not ok:
            issues.append(make_issue('DDN-AIR-RESPONSE', 'The response "%s" is not one of mitigate, accept, transfer, avoid, monitor' % response, key, error=True))
        else:
            counts[response] += 1
        if response in ('accept', 'monitor') and not evaluation:
            issues.append(make_issue('DDN-AIR-EVALUATION', 'A response was chosen without an evaluation', key))
        if response in ('mitigate', 'transfer', 'avoid') and not action:
            issues.append(make_issue('DDN-AIR-ACTION', 'The response %s has no action' % response, key))
        if status and status not in STATUSES:
            issues.append(make_issue('DDN-AIR-STATUS', 'The status "%s" is not one of open, in progress, done' % status, key, error=True))
        ident = same(title)
        if ident:
            if ident in seen_r:
                issues.append(make_issue('DDN-AIR-DUPLICATE', 'Two risks have the same title: %s' % title, key))
            else:
                seen_r.add(ident)
        risks.append({'key': key, 'number': i + 1, 'title': title, 'stakeholders': listed, 'stage': stage, 'framework': clean_text(node.get('framework')), 'evaluation': evaluation,
                      'response': response, 'known': ok, 'action': action, 'status': status, 'note': clean_text(node.get('note'))})
    if not risks:
        issues.append(make_issue('DDN-AIR-EMPTY', 'No risk is written', None))
    return {'stages': stages, 'stakeholders': stakeholders, 'risks': risks, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    n, st = len(result['risks']), len(result['stakeholders'])
    parts = ['%d %s' % (result['counts'][w], w) for w in RESPONSES if result['counts'][w]]
    return '%d %s%s; %d %s' % (n, 'risk' if n == 1 else 'risks', ': ' + ', '.join(parts) if parts else '', st, 'stakeholder' if st == 1 else 'stakeholders')


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def _bold(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_air')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'interest', 'stakeholders', 'stage', 'framework', 'evaluation', 'response', 'action', 'status', 'note')}})
    result = analyse(inputs, opts.get('air_system'), opts.get('air_purpose'), opts.get('air_stages'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    trimmed = lambda v: v.strip() if isinstance(v, str) else ''
    system, purpose, note = trimmed(opts.get('air_system')), trimmed(opts.get('air_purpose')), trimmed(opts.get('air_note'))
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    arrow_ink = theme.accent if theme is not None and theme.dark else INK
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    risks, stages = result['risks'], result['stages']
    left, top = 32.0, 64.0
    need = lambda w: w + 2 * CELL_PAD
    chip_w = lambda word: _whole(word, SMALL) + 26
    col_max = lambda c, *widths: max([BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths]])
    col_w = [
        col_max(0, _whole(str(len(risks)), TITLE)),
        col_max(1, *[w for r in risks for w in (widest_word(r['title'], TEXT), widest_word(r['note'], SMALL))]),
        col_max(2, *[widest_word(t, TEXT) for r in risks for t in r['stakeholders']]),
        col_max(3, *[widest_word(r['stage'], TEXT) for r in risks]),
        col_max(4, *[widest_word(r['framework'], TEXT) for r in risks]),
        col_max(5, *[widest_word(r['evaluation'], TEXT) for r in risks]),
        max([BASE[6], need(widest_word('Response', SMALL)), *[need(chip_w(r['response'])) for r in risks if r['response']]]),
        col_max(7, *[widest_word(r['action'], TEXT) for r in risks]),
        col_max(8, _whole('in progress', TEXT), *[widest_word(r['status'], TEXT) for r in risks]),
    ]
    table_w = sum(col_w)
    table_x = left
    col_x = [table_x + sum(col_w[:c]) for c in range(9)]
    boxes = []
    for name in stages:
        lines = wrap_text(name, CHIP_MAX - 2 * CHIP_PAD, TEXT)
        boxes.append({'lines': lines, 'width': max(_whole(ln, TEXT) for ln in lines) + 2 * CHIP_PAD, 'height': max(24.0, 10 + LINE * len(lines))})
    chips = []
    for st in result['stakeholders']:
        t, i = wrap_text(st['title'], CHIP_MAX - 2 * CHIP_PAD, TEXT), wrap_text(st['interest'], CHIP_MAX - 2 * CHIP_PAD, SMALL)
        chips.append({'s': st, 't': t, 'i': i, 'width': max([0.0, *[_whole(ln, TEXT) for ln in t], *[_whole(ln, SMALL) for ln in i]]) + 2 * CHIP_PAD,
                      'height': max(28.0, 2 * CARD_PAD + LINE * len(t) + (2 + SMALL_LINE * len(i) if i else 0))})
    band_w = max([table_w, 360.0, widest_word(system, 16) + 2 * PAD, widest_word(purpose, TITLE) + 2 * PAD, widest_word(note, SMALL) + 2 * PAD,
                  *[b['width'] for b in boxes], *[c['width'] for c in chips]])
    band_text = band_w - 2 * PAD
    sys_lines = wrap_text(system, band_text, 16) if system else []
    pur_lines = wrap_text(purpose, band_text, TITLE) if purpose else []
    note_lines = wrap_text(note, band_text, SMALL) if note else []
    out: list[dict[str, Any]] = []
    y = top
    if sys_lines or pur_lines or note_lines:
        parts = [h for h in (20.0 * len(sys_lines), TITLE_LINE * len(pur_lines), SMALL_LINE * len(note_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * (len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(sys_lines):
            prims.append(_bold(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(sys_lines) + 4 if sys_lines else 0
        for j, ln in enumerate(pur_lines):
            prims.append(_bold(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        by += TITLE_LINE * len(pur_lines) + 4 if pur_lines else 0
        for j, ln in enumerate(note_lines):
            prims.append(_bold(ln, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    if boxes:
        places: list[tuple[float, float, dict[str, Any], bool]] = []
        cx = cy = line_h = 0.0
        for i, c in enumerate(boxes):
            if i > 0 and cx + ARROW + c['width'] > band_w:
                cy += line_h + 6
                cx = 0.0
                line_h = 0.0
                places.append((0.0, cy, c, False))
            elif i > 0:
                cx += ARROW
                places.append((cx, cy, c, True))
            else:
                places.append((0.0, 0.0, c, False))
            cx += c['width']
            line_h = max(line_h, c['height'])
        strip_h = cy + line_h
        by = y + SMALL_LINE + 4
        height = SMALL_LINE + 4 + strip_h
        prims = [_bold('Lifecycle stages', left, y + SMALL, SMALL, **{'font-weight': 700})]
        for px, py, box, arrow in places:
            bx = left + px
            prims.append(s.rounded(bx, by + py, box['width'], box['height'], '#ffffff', BLUE, 6, 1.5))
            for j, ln in enumerate(box['lines']):
                prims.append(_bold(ln, bx + CHIP_PAD, by + py + 5 + TEXT + LINE * j, TEXT))
            if arrow:
                ay = by + py + box['height'] / 2
                prims.append(s.path('M%s,%sH%s' % (num_text(bx - ARROW + 3), num_text(ay), num_text(bx - 3)), 'none', arrow_ink, 1.5))
                prims.append(s.polygon([(bx - 2, ay), (bx - 7, ay - 3), (bx - 7, ay + 3)], arrow_ink, arrow_ink, 1))
        out.append(s.item('view', (left, y, band_w, height), prims))
        y += height + BLOCK_GAP
    if chips:
        out.append(s.item('view', (left, y, band_w, SMALL_LINE), [_bold('Stakeholders', left, y + SMALL, SMALL, **{'font-weight': 700})]))
        cx, cy, line_h = 0.0, y + SMALL_LINE + 4, 0.0
        for i, c in enumerate(chips):
            if cx > 0 and cx + GAP + c['width'] > band_w:
                cy += line_h + GAP
                cx = 0.0
                line_h = 0.0
            elif cx > 0:
                cx += GAP
            bx = left + cx
            p = [s.rounded(bx, cy, c['width'], c['height'], '#ffffff', PALE, 6, 1)]
            for j, ln in enumerate(c['t']):
                p.append(_bold(ln, bx + CHIP_PAD, cy + CARD_PAD + TEXT + LINE * j, TEXT, **{'font-weight': 600}))
            for j, ln in enumerate(c['i']):
                p.append(_bold(ln, bx + CHIP_PAD, cy + CARD_PAD + LINE * len(c['t']) + 2 + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
            e = by_key.get(c['s']['key'])
            out.append(s.item(e.id if e is not None else 'view', (bx, cy, c['width'], c['height']), p))
            cx += c['width']
            line_h = max(line_h, c['height'])
        y = cy + line_h + BLOCK_GAP
    head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    head_prims: list[dict[str, Any]] = []
    for c in range(9):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_bold(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    body_out = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    for r in risks:
        inner = lambda c: col_w[c] - 2 * CELL_PAD
        title_l, note_l = wrap_text(r['title'], inner(1), TEXT), wrap_text(r['note'], inner(1), SMALL)
        stake_l = [ln for t in r['stakeholders'] for ln in wrap_text(t, inner(2), TEXT)]
        cells = [(c, wrap_text(t, inner(c), TEXT)) for c, t in ((3, r['stage']), (4, r['framework']), (5, r['evaluation']), (7, r['action']), (8, r['status']))]
        height = max(MIN_ROW, 2 * CELL_PAD + LINE * len(title_l) + SMALL_LINE * len(note_l), 2 * CELL_PAD + LINE * len(stake_l), *[2 * CELL_PAD + LINE * len(ln) for _, ln in cells],
                     2 * CELL_PAD + RCHIP_H if r['response'] else 0)
        p: list[dict[str, Any]] = [s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1) for c in range(9)]
        p.append(_bold(str(r['number']), col_x[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
        for j, ln in enumerate(title_l):
            p.append(_bold(ln, col_x[1] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        for j, ln in enumerate(note_l):
            p.append(_bold(ln, col_x[1] + CELL_PAD, ry + CELL_PAD + LINE * len(title_l) + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        for j, ln in enumerate(stake_l):
            p.append(_bold(ln, col_x[2] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        for c, lines in cells:
            for j, ln in enumerate(lines):
                p.append(_bold(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        if r['response']:
            colour = DOT[r['response']] if r['known'] else LINE_COLOUR
            cx0, cy0 = col_x[6] + CELL_PAD, ry + CELL_PAD
            p.append(s.rounded(cx0, cy0, chip_w(r['response']), RCHIP_H, '#ffffff', colour, 10, 1.5))
            p.append(s.oval(cx0 + 6, cy0 + 6, 8, 8, colour, colour, 1))
            p.append(_bold(r['response'], cx0 + 18, cy0 + 14, SMALL, **{'font-weight': 700}))
        e = by_key.get(r['key'])
        body_out.append(s.item(e.id if e is not None else 'view', (table_x, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    strip_w, strip_y = s.estimate(cap, 13) + 16, ry + 24
    out.extend(body_out)
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _bold(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    note_out: list[dict[str, Any]] = []
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, table_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        note_out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return [*out, *note_out], None
