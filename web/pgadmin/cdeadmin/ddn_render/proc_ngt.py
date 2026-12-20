##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Nominal group technique records, ``ngt.record@1`` (``rendering-nominal-group.md``, ``ngtRecord`` in ``graph-profiles.ts``, the lists, sums and checks in ``profiles/src/ngt.ts``,
the rules in ``NGT-RULES.md``).

A header band with the question, the scale and the participants as written; under it the four phases left to right: the private lists, the combined (round-robin) cards, the
clarification notes and the ranking table with the plain sum of each idea. Nothing here orders ideas, names a winner or reads the scale."""

from __future__ import annotations

import math
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

IDEA_KIND, PRIVATE_KIND = 'idea', 'private'
_NUMBER = re.compile(r'[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?')


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def same(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def parse_ranks(value: Any) -> dict[str, Any]:
    """``ngtParseRanks``: the parts "Name:number" that read, and the count of those that do not."""
    text, ranks, bad = clean(value), [], 0
    if text:
        for raw in text.split(','):
            part = raw.strip()
            colon = part.rfind(':')
            name, number = part[:colon].strip(), part[colon + 1:].strip()
            ok = colon > 0 and name and _NUMBER.fullmatch(number)
            if ok:
                try:
                    v = float(number)
                except ValueError:
                    v = math.inf
                ok = math.isfinite(v)
            if ok:
                ranks.append({'name': name, 'value': v})
            else:
                bad += 1
    return {'ranks': ranks, 'bad': bad}


def number_text(value: float) -> str:
    """``ngtNumber``: four decimals, trailing zeros and a bare point trimmed, never "-0"."""
    d = Decimal(abs(value)).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    text = ('-' if value < 0 else '') + format(d, 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return '0' if text == '-0' else text


def plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def caption(people: int, ideas: int, ranked: int) -> str:
    return '%s, %s, %d ranked' % (plural(people, 'participant', 'participants'), plural(ideas, 'idea', 'ideas'), ranked)


def count_text(ideas: int) -> str:
    return plural(ideas, 'idea', 'ideas')


def people(result: Mapping[str, Any]) -> int:
    return len({*(same(p['heading']) for p in result['privates'] if same(p['heading'])), *(same(p) for p in result['participants'])})


def _issue(code: str, message: str, key: str | None, error: bool = False, incomplete: bool = False) -> dict[str, Any]:
    out = {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key}
    if incomplete:
        out['incomplete'] = True
    return out


def analyse(privates_in: Sequence[Mapping[str, Any]], ideas_in: Sequence[Mapping[str, Any]], question: Any = None, scale: Any = None) -> dict[str, Any]:
    """``computeNgt``: the private lists, the combined ideas with their sums, the participants and the diagnostics. Inputs have ``key``, ``title``, ``kind``, ``members``
    (and for ideas ``by``, ``clarification``, ``ranks``)."""
    issues: list[dict[str, Any]] = []
    question, scale = clean(question), clean(scale)
    lists = {p['key'] for p in privates_in}
    idea_keys = {i['key'] for i in ideas_in}
    by_key = {i['key']: i for i in ideas_in}
    for p in privates_in:
        kind = clean(p.get('kind'))
        if kind and kind != PRIVATE_KIND:
            issues.append(_issue('DDN-NGT-KIND', 'The kind of a list must be private', p['key'], True))
    for i in ideas_in:
        kind = clean(i.get('kind'))
        if kind and kind != IDEA_KIND:
            issues.append(_issue('DDN-NGT-KIND', 'The kind of an idea must be idea', i['key'], True))
    nested: set[str] = set()

    def flag(m: str, message: str) -> None:
        if m not in nested:
            nested.add(m)
            issues.append(_issue('DDN-NGT-NEST', message, m, True))
    for p in privates_in:
        for m in p['members']:
            if m in lists:
                flag(m, 'A list cannot be inside a list')
    for i in ideas_in:
        for m in i.get('members') or []:
            if m in lists or m in idea_keys:
                flag(m, 'Nothing can be inside an idea')
    holder: dict[str, str] = {}
    for p in privates_in:
        for m in p['members']:
            if m in idea_keys and m not in holder:
                holder[m] = p['key']
    privates = []
    for p in privates_in:
        held = []
        for m in p['members']:
            if holder.get(m) == p['key']:
                i = by_key[m]
                held.append({'key': m, 'text': clean(i['title']), 'by': clean(i.get('by')), 'clarification': clean(i.get('clarification')), 'ranks': clean(i.get('ranks'))})
        privates.append({'key': p['key'], 'heading': clean(p['title']), 'ideas': held})
    participants: list[str] = []
    seen: set[str] = set()
    ideas = []
    for i in (x for x in ideas_in if x['key'] not in holder):
        parsed = parse_ranks(i.get('ranks'))
        ranks, names = parsed['ranks'], set()
        if parsed['bad']:
            issues.append(_issue('DDN-NGT-RANKS', 'Ranks must read Name:number with a finite number', i['key'], True))
        for r in ranks:
            k = same(r['name'])
            if k in names:
                issues.append(_issue('DDN-NGT-RANKS', '%s is named twice: both numbers are drawn and added' % r['name'], i['key']))
            names.add(k)
            if k not in seen:
                seen.add(k)
                participants.append(r['name'])
        total = None
        if ranks:
            total = 0.0
            for r in ranks:
                total += r['value']
        ideas.append({'key': i['key'], 'number': len(ideas) + 1, 'text': clean(i['title']), 'by': clean(i.get('by')), 'clarification': clean(i.get('clarification')), 'ranks': ranks, 'total': total})
    for name in participants:
        k = same(name)
        ranked = sum(1 for i in ideas if any(same(r['name']) == k for r in i['ranks']))
        if ranked < len(ideas):
            issues.append(_issue('DDN-NGT-PARTICIPANT', '%s ranked only %d of %d ideas' % (name, ranked, len(ideas)), None))
    if privates_in:
        written = {same(i['text']) for p in privates for i in p['ideas']}
        for i in ideas:
            if same(i['text']) not in written:
                issues.append(_issue('DDN-NGT-PRIVATE', 'This idea is in no private list', i['key']))
    if not ideas:
        issues.append(_issue('DDN-NGT-EMPTY', 'No idea in the combined list', None))
    if not question:
        issues.append(_issue('DDN-NGT-QUESTION', 'No question is written', None, False, True))
    if not scale and any(clean(by_key[i['key']].get('ranks')) for i in ideas):
        issues.append(_issue('DDN-NGT-SCALE', 'Ranks are written but no ranking_scale', None, False, True))
    return {'privates': privates, 'ideas': ideas, 'participants': participants, 'issues': issues}


LEFT, TOP, PAD, GAP, COL_GAP, COL_PAD, CARD_PAD, ROW_GAP = 32.0, 64.0, 12.0, 16.0, 8.0, 8.0, 8.0, 8.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, HEAD_LINE, HEAD_SIZE = 13.0, 17.0, 11.0, 14.0, 17.0, 13.0
PHASE, PHASE_LINE, PROMPT, PROMPT_LINE, MIN_ROW, BLOCK_GAP, CELL_PAD = 12.0, 16.0, 16.0, 20.0, 40.0, 16.0, 6.0
LINE_, PALE, BLUE, AMBER, GREEN = '#94a3b8', '#cbd5e1', '#1d4ed8', '#b45309', '#047857'


def _widest(text: str, size: float) -> float:
    return max([0.0] + [kit.estimate(w, size) for w in text.split()])


def _details(i: Mapping[str, Any]) -> list[str]:
    return [t for t in ('By: ' + i['by'] if i['by'] else '', 'Clarified: ' + i['clarification'] if i['clarification'] else '', 'Ranks: ' + i['ranks'] if i['ranks'] else '') if t]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    lists_in = [r for r in elements if r.role == 'container']
    notes_in = [r for r in elements if r.role == 'note']
    nodes = [r for r in elements]
    meta = lambda r: kit.section(r.props, 'x_ngt')
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': meta(c).get('kind'), 'members': kit.member_ids(c)} for c in lists_in],
                     [{'key': o.id, 'title': kit.title_of(o), 'kind': meta(o).get('kind'), 'by': meta(o).get('by'), 'clarification': meta(o).get('clarification'),
                       'ranks': meta(o).get('ranks'), 'members': kit.member_ids(o)} for o in objects], kit.option(view, 'question'), kit.option(view, 'ranking_scale'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] or view.id})
    if not nodes:
        return [], None
    question, scale_text, people_text = clean(kit.option(view, 'question')), clean(kit.option(view, 'ranking_scale')), clean(kit.option(view, 'participants'))
    ink = kit.INK
    by_key = {o.id: o for o in objects}
    list_by_key = {c.id: c for c in lists_in}
    wrap, est = kit.wrap, kit.estimate
    ideas, privates, participants = result['ideas'], result['privates'], result['participants']

    def cell(i: Mapping[str, Any], p: str) -> str:
        mine = [r for r in i['ranks'] if same(r['name']) == same(p)]
        return ' + '.join(number_text(r['value']) for r in mine) if mine else '-'
    cell_texts = [[cell(i, p) for p in participants] for i in ideas]
    total_texts = ['-' if i['total'] is None else number_text(i['total']) for i in ideas]
    has_privates, has_clar, has_table = bool(privates), any(i['clarification'] for i in ideas), bool(participants)
    priv_w = 160.0
    for p in privates:
        priv_w = max(priv_w, math.ceil(_widest(p['heading'], HEAD_SIZE)) + 2 * COL_PAD)
        for i in p['ideas']:
            for text, size in [(i['text'], TITLE)] + [(d, SMALL) for d in _details(i)]:
                priv_w = max(priv_w, math.ceil(_widest(text, size)) + 2 * COL_PAD + 2 * CARD_PAD)
    num_w = max(34.0, math.ceil(est('#%d' % len(ideas), SMALL)) + 10)
    comb_w = 240.0
    for i in ideas:
        for text, size in [(i['text'], TITLE)] + ([('By: ' + i['by'], SMALL)] if i['by'] else []):
            comb_w = max(comb_w, math.ceil(_widest(text, size)) + 2 * CARD_PAD + num_w)
    clar_w = 200.0
    for i in ideas:
        if i['clarification']:
            clar_w = max(clar_w, math.ceil(_widest(i['clarification'], SMALL)) + 2 * CARD_PAD)
    col_w = [max(56.0, math.ceil(max([_widest(p, SMALL)] + [est(r[c], TITLE) for r in cell_texts])) + 2 * CELL_PAD) for c, p in enumerate(participants)]
    total_w = max(56.0, math.ceil(max([est('Total', SMALL)] + [est(t, TITLE) for t in total_texts])) + 2 * CELL_PAD)
    table_w = sum(col_w) + total_w if has_table else 0.0
    priv_region_w = len(privates) * priv_w + (len(privates) - 1) * COL_GAP if has_privates else 0.0
    left, top = LEFT, TOP
    x = left
    priv_x = x
    if has_privates:
        x += priv_region_w + GAP
    comb_x = x
    x += comb_w + GAP
    clar_x = x
    if has_clar:
        x += clar_w + GAP
    table_x = x
    if has_table:
        x += table_w + GAP
    content_w = x - GAP - left
    phases: list[tuple[str, float, float]] = []
    if has_privates:
        phases.append(('1. Private idea capture', priv_x, priv_region_w))
    phases.append(('2. Round-robin recording', comb_x, comb_w))
    if has_clar:
        phases.append(('3. Clarification', clar_x, clar_w))
    if has_table:
        phases.append(('4. Individual ranking', table_x, table_w))
    band_w = max(content_w, 360.0)
    limit = band_w - 2 * PAD
    q_lines = wrap(question, limit, PROMPT) if question else []
    s_lines = wrap('Scale: ' + scale_text, limit, TITLE) if scale_text else []
    p_lines = wrap('Participants: ' + people_text, limit, TITLE) if people_text else []
    out: list[dict[str, Any]] = []
    y = top
    if q_lines or s_lines or p_lines:
        prims: list[dict[str, Any]] = []
        cy = top + CARD_PAD
        height = (CARD_PAD + (16 + PROMPT_LINE * len(q_lines) if q_lines else 0) + (4 + TITLE_LINE * len(s_lines) if s_lines else 0)
                  + (4 + TITLE_LINE * len(p_lines) if p_lines else 0) + CARD_PAD)
        prims.append(kit.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5))
        if q_lines:
            prims.append(kit.label('Question', left + PAD, cy + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75}))
            cy += 16
            for j, line in enumerate(q_lines):
                if line:
                    prims.append(kit.label(line, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, {'font-weight': 700}))
            cy += PROMPT_LINE * len(q_lines)
        for lines in (s_lines, p_lines):
            if lines:
                for j, line in enumerate(lines):
                    prims.append(kit.label(line, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE))
                cy += 4 + TITLE_LINE * len(lines)
        out.append(kit.item('view', kit.bounds(left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    phase_lines = [wrap(text, w, PHASE) for text, _px, w in phases]
    phase_h = PHASE_LINE * max(len(lines) for lines in phase_lines) + 6
    for (text, px, w), lines in zip(phases, phase_lines):
        out.append(kit.item('view', kit.bounds(px, y, w, phase_h), [kit.label(l, px, y + PHASE + PHASE_LINE * j, PHASE, {'font-weight': 700}) for j, l in enumerate(lines) if l]))
    region_top = y + phase_h
    # the private columns
    layouts = []
    for p in privates:
        head_lines = wrap(p['heading'], priv_w - 2 * COL_PAD, HEAD_SIZE)
        cards_top = COL_PAD + HEAD_LINE * len(head_lines) + 2 + SMALL_LINE + 8
        cards = []
        for i in p['ideas']:
            title_lines = wrap(i['text'], priv_w - 2 * COL_PAD - 2 * CARD_PAD, TITLE)
            detail_lines = [l for d in _details(i) for l in wrap(d, priv_w - 2 * COL_PAD - 2 * CARD_PAD, SMALL)]
            cards.append((i, title_lines, detail_lines, max(32.0, 2 * CARD_PAD + TITLE_LINE * len(title_lines) + (2 + SMALL_LINE * len(detail_lines) if detail_lines else 0))))
        layouts.append((p, head_lines, cards_top, cards, cards_top + sum(c[3] for c in cards) + ROW_GAP * max(0, len(cards) - 1) + COL_PAD))
    priv_h = max([0.0] + [l[4] for l in layouts])
    list_out: list[dict[str, Any]] = []
    card_out: list[dict[str, Any]] = []
    table_out: list[dict[str, Any]] = []
    for c, (p, head_lines, cards_top, cards, _h) in enumerate(layouts):
        bx = priv_x + c * (priv_w + COL_GAP)
        prims = [kit.rounded(bx, region_top, priv_w, priv_h, '#f8fafc', PALE, 8, 1)]
        for j, l in enumerate(head_lines):
            if l:
                prims.append(kit.label(l, bx + COL_PAD, region_top + COL_PAD + HEAD_SIZE + HEAD_LINE * j, HEAD_SIZE, {'font-weight': 600}))
        prims.append(kit.label(count_text(len(p['ideas'])), bx + COL_PAD, region_top + COL_PAD + HEAD_LINE * len(head_lines) + 2 + SMALL, SMALL, {'opacity': 0.75}))
        list_out.append(kit.item(p['key'] if p['key'] in list_by_key else 'view', kit.bounds(bx, region_top, priv_w, priv_h), prims))
        cy = region_top + cards_top
        for i, title_lines, detail_lines, h in cards:
            cx, cw = bx + COL_PAD, priv_w - 2 * COL_PAD
            here = cy
            cy += h + ROW_GAP
            if i['key'] not in by_key:
                continue
            q = [kit.rounded(cx, here, cw, h, '#ffffff', LINE_, 6, 1)]
            q += [kit.label(l, cx + CARD_PAD, here + CARD_PAD + TITLE + TITLE_LINE * j, TITLE) for j, l in enumerate(title_lines) if l]
            q += [kit.label(l, cx + CARD_PAD, here + CARD_PAD + TITLE_LINE * len(title_lines) + 2 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.7}) for j, l in enumerate(detail_lines)]
            card_out.append(kit.item(i['key'], kit.bounds(cx, here, cw, h), q))
    # the table header
    head_lines_of = [wrap(p, col_w[c] - 2 * CELL_PAD, SMALL) for c, p in enumerate(participants)]
    head_row_h = max(30.0, 2 * CELL_PAD + SMALL_LINE * max([1] + [len(l) for l in head_lines_of])) if has_table else 0.0
    if has_table:
        prims = []
        cx = table_x
        for c, _p in enumerate(participants):
            prims.append(kit.rounded(cx, region_top, col_w[c], head_row_h, '#f1f5f9', PALE, 4, 1))
            for j, l in enumerate(head_lines_of[c]):
                if l:
                    prims.append(kit.label(l, cx + col_w[c] / 2, region_top + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, {'font-weight': 700, 'text-anchor': 'middle'}))
            cx += col_w[c]
        prims += [kit.rounded(cx, region_top, total_w, head_row_h, '#f1f5f9', PALE, 4, 1),
                  kit.label('Total', cx + total_w / 2, region_top + CELL_PAD + SMALL, SMALL, {'font-weight': 700, 'text-anchor': 'middle'})]
        table_out.append(kit.item('view', kit.bounds(table_x, region_top, table_w, head_row_h), prims))
    # the rows
    ry = region_top + (head_row_h + ROW_GAP if has_table else 0.0)
    rows_bottom = region_top
    for j, idea in enumerate(ideas):
        inner = comb_w - 2 * CARD_PAD - num_w
        title_lines = wrap(idea['text'], inner, TITLE)
        by_lines = wrap('By: ' + idea['by'], inner, SMALL) if idea['by'] else []
        clar_lines = wrap(idea['clarification'], clar_w - 2 * CARD_PAD, SMALL) if idea['clarification'] else []
        card_h = 2 * CARD_PAD + TITLE_LINE * len(title_lines) + (2 + SMALL_LINE * len(by_lines) if by_lines else 0)
        clar_h = 2 * CARD_PAD + SMALL_LINE * len(clar_lines) if clar_lines else 0
        height = max(MIN_ROW, card_h, clar_h)
        if idea['key'] in by_key:
            p = [kit.rounded(comb_x, ry, comb_w, height, '#fffbeb', AMBER, 6, 1.5),
                 kit.label('#%d' % idea['number'], comb_x + CARD_PAD, ry + CARD_PAD + SMALL, SMALL, {'font-weight': 700, 'opacity': 0.75})]
            p += [kit.label(l, comb_x + CARD_PAD + num_w, ry + CARD_PAD + TITLE + TITLE_LINE * k, TITLE) for k, l in enumerate(title_lines) if l]
            p += [kit.label(l, comb_x + CARD_PAD + num_w, ry + CARD_PAD + TITLE_LINE * len(title_lines) + 2 + SMALL + SMALL_LINE * k, SMALL, {'opacity': 0.7}) for k, l in enumerate(by_lines)]
            card_out.append(kit.item(idea['key'], kit.bounds(comb_x, ry, comb_w, height), p))
        if clar_lines:
            p = [kit.rounded(clar_x, ry, clar_w, height, '#ecfdf5', GREEN, 6, 1)]
            p += [kit.label(l, clar_x + CARD_PAD, ry + CARD_PAD + SMALL + SMALL_LINE * k, SMALL) for k, l in enumerate(clar_lines) if l]
            table_out.append(kit.item('view', kit.bounds(clar_x, ry, clar_w, height), p))
        if has_table:
            p = []
            cx = table_x
            for c, _n in enumerate(participants):
                text = cell_texts[j][c]
                p += [kit.rounded(cx, ry, col_w[c], height, '#ffffff', PALE, 4, 1),
                      kit.label(text, cx + col_w[c] / 2, ry + height / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', **({'opacity': 0.7} if text == '-' else {})})]
                cx += col_w[c]
            text = total_texts[j]
            p += [kit.rounded(cx, ry, total_w, height, '#f1f5f9', PALE, 4, 1),
                  kit.label(text, cx + total_w / 2, ry + height / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700, **({'opacity': 0.7} if text == '-' else {})})]
            table_out.append(kit.item('view', kit.bounds(table_x, ry, table_w, height), p))
        ry += height + ROW_GAP
        rows_bottom = ry - ROW_GAP
    bottom = max(rows_bottom, region_top + priv_h)
    right = left + max(band_w, content_w)
    text = caption(people(result), len(ideas), sum(1 for i in ideas if i['ranks']))
    sw = est(text, 13) + 16
    strip = kit.item('view', kit.bounds(left, bottom + 24, sw, 28), [kit.rounded(left, bottom + 24, sw, 28, '#f8fafc', LINE_, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})])
    return out + list_out + card_out + table_out + [strip] + kit.note_items(view, document, right + 24, top), None
