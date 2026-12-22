##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Service-level reviews, ``slr.review@1`` (``rendering-service-level-review.md``, ``slrReview`` in ``graph-profiles.ts``, the checks in ``profiles/src/slr.ts``, the rules in ``SLR-RULES.md``).

A header band (name of the review, agreement, note) over one table (No., Objective, Window, Target, Observed, Gauge, Result, Margin, Note), a caption with the counts and the notes at the right.
The review only records and compares the numbers the author gives: it reads no contract, computes no penalty and says nothing beyond the words met and missed. A number or goal word that cannot be
used is drawn as written. Every number is a fixed constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_burndown import axis as _axis
from .proc_support import bold_label, clean_text, js_text, make_issue, move_prim, range_fraction, round12, shown_number, sized_note, widest_word, wrap_text

KIND = 'objective'
GOALS = ('atleast', 'atmost')
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP, RCHIP_H, BAR, MARK_ROW, LABEL_GAP = (
    12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0, 20.0, 10.0, 14.0, 6.0)
INK, LINE_COLOUR, PALE, BLUE, TICK = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8', '#8b5cf6'
DOTS = {'met': '#16a34a', 'missed': '#dc2626'}
HEADS, BASE = ('No.', 'Objective', 'Window', 'Target', 'Observed', 'Gauge', 'Result', 'Margin', 'Note'), (44.0, 210.0, 120.0, 110.0, 140.0, 240.0, 100.0, 90.0, 180.0)
COMPUTED = 'computed from good / total'


def _num(value: Any) -> float | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def _given(value: Any) -> bool:
    return value is not None


def margin_text(m: float) -> str:
    """``slrMargin``: an explicit sign and at most 4 decimals ("0" when the two numbers are equal at 12 significant digits)."""
    return '0' if m == 0 else ('-' if m < 0 else '+') + shown_number(abs(m))


def analyse(inputs: Sequence[Mapping[str, Any]], review: Any) -> dict[str, Any]:
    """``computeSlr``. Each input has ``key``, ``title`` and ``kind``, ``id``, ``service``, ``window``, ``measure``, ``unit``, ``target``, ``goal``, ``observed``, ``good``, ``total``, ``min``, ``max``, ``note``."""
    issues: list[dict[str, Any]] = []
    seen: set[str] = set()
    if not clean_text(review):
        issues.append(make_issue('DDN-SLR-REVIEW', 'No review name is written (slr_review)', None, incomplete=True))
    rows: list[dict[str, Any]] = []
    for i, node in enumerate(inputs):
        key = node['key']

        def bad(code: str, message: str) -> None:
            issues.append(make_issue(code, message, key, error=True))

        kind, goal, ident = clean_text(node.get('kind')), clean_text(node.get('goal')), clean_text(node.get('id'))
        goal_known = goal in GOALS
        if kind and kind != KIND:
            bad('DDN-SLR-KIND', 'The kind of an objective must be objective')

        def numeric(name: str, v: Any) -> float | None:
            if not _given(v):
                return None
            n = _num(v)
            if n is None:
                bad('DDN-SLR-VALUE', '%s must be a finite number, and "%s" is not one' % (name, js_text(v)))
            return n

        target, observed = numeric('target', node.get('target')), numeric('observed', node.get('observed'))
        good, total = numeric('good', node.get('good')), numeric('total', node.get('total'))
        lo, hi = numeric('min', node.get('min')), numeric('max', node.get('max'))
        usable = True
        if good is not None and good < 0:
            bad('DDN-SLR-VALUE', 'good must not be negative')
            usable = False
        if total is not None and total <= 0:
            bad('DDN-SLR-VALUE', 'total must be greater than 0')
            usable = False
        raw = [node.get('observed'), node.get('good'), node.get('total')]
        written = any(_given(v) for v in raw)
        bad_number = any(_given(w) and n is None for w, n in ((node.get('observed'), observed), (node.get('good'), good), (node.get('total'), total)))
        if _given(node.get('observed')) and (_given(node.get('good')) or _given(node.get('total'))):
            bad('DDN-SLR-OBSERVATION', 'observed is written together with good or total: write only one of the two ways')
            usable = False
        elif _given(node.get('good')) != _given(node.get('total')):
            bad('DDN-SLR-OBSERVATION', 'good and total must be written together')
            usable = False
        elif good is not None and total is not None and usable and good > total:
            bad('DDN-SLR-GOOD', 'good (%s) is greater than total (%s)' % (shown_number(good), shown_number(total)))
            usable = False
        if bad_number:
            usable = False
        computed = usable and observed is None and good is not None and total is not None
        observation = None if not usable else round12(round12(good) / round12(total) * 100) if computed else observed
        if goal and not goal_known:
            bad('DDN-SLR-GOAL', 'The goal "%s" is not atleast or atmost' % goal)
        elif not goal and _given(node.get('target')):
            issues.append(make_issue('DDN-SLR-GOAL', 'This objective has a target and no goal (atleast or atmost)', key))
        if _given(node.get('target')) and not written:
            issues.append(make_issue('DDN-SLR-OBSERVATION', 'This objective has a target and no observation', key))
        if not clean_text(node.get('window')):
            issues.append(make_issue('DDN-SLR-WINDOW', 'This objective has no measurement window', key))
        if ident:
            k = ident.strip().lower()
            if k in seen:
                issues.append(make_issue('DDN-SLR-DUPLICATE', 'The objective identifier %s is used twice' % ident, key))
            else:
                seen.add(k)
        largest = max([0, *[v for v in (target, observation) if v is not None]])
        lo = 0 if lo is None else lo
        hi = _axis(round12(largest))[1] if hi is None else hi
        rng = None
        if round12(lo) < round12(hi):
            rng = {'min': lo, 'max': hi}
        elif _given(node.get('min')) or _given(node.get('max')):
            bad('DDN-SLR-RANGE', 'min (%s) must be less than max (%s)' % (shown_number(lo), shown_number(hi)))
        off = '' if observation is None or rng is None else 'low' if round12(observation) < round12(rng['min']) else 'high' if round12(observation) > round12(rng['max']) else ''
        result = '' if target is None or not goal_known or observation is None else 'met' if (round12(observation) >= round12(target) if goal == 'atleast' else round12(observation) <= round12(target)) else 'missed'
        margin = None if target is None or observation is None else round12(round12(observation) - round12(target))

        def text(v: Any, n: float | None) -> str:
            return js_text(v) if n is None and _given(v) else ''

        def kept(v: Any) -> str:
            return js_text(v) if observation is None and _given(v) else ''

        rows.append({'key': key, 'number': i + 1, 'title': clean_text(node.get('title')), 'id': ident, 'service': clean_text(node.get('service')), 'window': clean_text(node.get('window')),
                     'measure': clean_text(node.get('measure')), 'note': clean_text(node.get('note')), 'unit': clean_text(node.get('unit')) or ('%' if computed else ''), 'target': target,
                     'target_written': text(node.get('target'), target), 'goal': goal, 'goal_known': goal_known, 'observation': observation, 'observed_written': kept(node.get('observed')),
                     'good_written': kept(node.get('good')), 'total_written': kept(node.get('total')), 'computed': computed, 'good': good if computed else None, 'total': total if computed else None,
                     'result': result, 'margin': margin, 'range': rng, 'off': off, 'scale': any(_given(node.get(n)) for n in ('target', 'observed', 'good', 'min', 'max'))})
    if not rows:
        issues.append(make_issue('DDN-SLR-EMPTY', 'No objective is written', None))
    return {'rows': rows, 'met': sum(1 for r in rows if r['result'] == 'met'), 'missed': sum(1 for r in rows if r['result'] == 'missed'), 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``slrCaption``: "8 objectives: 5 met, 2 missed"; zero counts left out."""
    n = len(result['rows'])
    parts = [p for p in ('%d met' % result['met'] if result['met'] else '', '%d missed' % result['missed'] if result['missed'] else '') if p]
    return '%d %s%s' % (n, 'objective' if n == 1 else 'objectives', ': ' + ', '.join(parts) if parts else '')


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def _chip_w(word: str) -> float:
    return _whole(word, SMALL) + 26.0


def _chip(x: float, y: float, word: str) -> list[dict[str, Any]]:
    colour = DOTS.get(word, LINE_COLOUR)
    return [s.rounded(x, y, _chip_w(word), RCHIP_H, '#ffffff', colour, 10, 1.5), s.oval(x + 6, y + 6, 8, 8, colour, colour, 1), bold_label(word, x + 18, y + 14, SMALL, **{'font-weight': 700})]


def _with_unit(n: str, r: Mapping[str, Any]) -> str:
    return ' '.join(p for p in (n, r['unit']) if p)


def _target_text(r: Mapping[str, Any]) -> str:
    if r['target'] is None:
        return r['target_written']
    goal = '>=' if r['goal'] == 'atleast' else '<=' if r['goal'] == 'atmost' else r['goal']
    return ' '.join(p for p in (goal, _with_unit(shown_number(r['target']), r)) if p)


def _observed_text(r: Mapping[str, Any]) -> str:
    return _with_unit(shown_number(r['observation']), r) if r['observation'] is not None else r['observed_written']


def _good_text(r: Mapping[str, Any]) -> str:
    return 'good %s' % shown_number(r['good']) if r['computed'] else 'good %s' % r['good_written'] if r['good_written'] else ''


def _total_text(r: Mapping[str, Any]) -> str:
    return 'total %s' % shown_number(r['total']) if r['computed'] else 'total %s' % r['total_written'] if r['total_written'] else ''


def _margin_text(r: Mapping[str, Any]) -> str:
    return _with_unit(margin_text(r['margin']), r) if r['margin'] is not None else ''


def _labels_of(r: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The labels under a gauge: the minimum, the maximum (or ``no scale``), then the target; one for a target outside the range starts or ends at the bar and says (off scale)."""
    rng = r['range']
    items: list[dict[str, Any]] = []
    if rng:
        items += [{'text': shown_number(rng['min']), 'v': rng['min'], 'at': 'start'}, {'text': shown_number(rng['max']), 'v': rng['max'], 'at': 'end'}]
    else:
        items.append({'text': 'no scale', 'v': 0, 'at': 'start'})
    if r['target'] is not None:
        t = r['target']
        out = rng and ('low' if t < rng['min'] else 'high' if t > rng['max'] else '')
        items.append({'text': 'target %s%s' % (shown_number(t), ' (off scale)' if out else ''), 'v': t, 'at': 'start' if not rng or out == 'low' else 'end' if out == 'high' else 'tick',
                      **({'tick': True} if rng and not out else {})})
    return items


def _place_labels(r: Mapping[str, Any], bar_w: float) -> list[dict[str, Any]]:
    """Each label goes on the first line (from the top) where it keeps at least 6 from every label already there."""
    placed: list[dict[str, Any]] = []
    for it in _labels_of(r):
        w = _whole(it['text'], SMALL)
        x0 = 0.0 if it['at'] == 'start' else bar_w - w if it['at'] == 'end' else min(max(range_fraction(it['v'], r['range']) * bar_w - w / 2, 0.0), bar_w - w)
        row = 0
        while any(q['row'] == row and x0 < q['x1'] + LABEL_GAP and x0 + w > q['x0'] - LABEL_GAP for q in placed):
            row += 1
        placed.append({'text': it['text'], 'x0': x0, 'x1': x0 + w, 'row': row, 'v': it['v'], **({'tick': True} if it.get('tick') else {})})
    return placed


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_slr')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'id', 'service', 'window', 'measure', 'unit', 'target', 'goal', 'observed', 'good', 'total', 'min', 'max', 'note')}})
    result = analyse(inputs, opts.get('slr_review'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    review, agreement, note = (v.strip() if isinstance(v, str) else '' for v in (opts.get('slr_review'), opts.get('slr_agreement'), opts.get('slr_note')))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box_ink = theme.accent if theme is not None and theme.dark else INK
    rows = result['rows']
    left, top = 32.0, 64.0

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def service_text(r: Mapping[str, Any]) -> str:
        return 'Service: ' + r['service'] if r['service'] else ''

    def measure_text(r: Mapping[str, Any]) -> str:
        return 'Measure: ' + r['measure'] if r['measure'] else ''

    def col_max(c: int, *widths: float) -> float:
        return max(BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths])

    col_w = [
        col_max(0, _whole(str(len(rows)), TITLE)),
        col_max(1, *[w for r in rows for w in (widest_word(r['id'], TITLE), widest_word(r['title'], TEXT), widest_word(service_text(r), SMALL), widest_word(measure_text(r), SMALL))]),
        col_max(2, *[widest_word(r['window'], TEXT) for r in rows]),
        col_max(3, *[widest_word(_target_text(r), TEXT) for r in rows]),
        col_max(4, *[w for r in rows for w in (widest_word(_observed_text(r), TEXT), _whole(COMPUTED, SMALL) if r['computed'] else 0.0, widest_word(_good_text(r), SMALL), widest_word(_total_text(r), SMALL))]),
        col_max(5, *[_whole(l['text'], SMALL) for r in rows if r['scale'] for l in _labels_of(r)]),
        col_max(6, *[_chip_w(r['result']) for r in rows if r['result']]),
        col_max(7, *[widest_word(_margin_text(r), TEXT) for r in rows]),
        col_max(8, *[widest_word(r['note'], TEXT) for r in rows]),
    ]
    col_x = [left + sum(col_w[:c]) for c in range(len(col_w))]
    table_w = sum(col_w)
    agreement_text = 'Agreement: ' + agreement if agreement else ''
    band_w = max(table_w, 360.0, widest_word(review, 16) + 2 * PAD, widest_word(agreement_text, TITLE) + 2 * PAD, widest_word(note, TITLE) + 2 * PAD)
    band_text = band_w - 2 * PAD
    review_lines = wrap_text(review, band_text, 16) if review else []
    info_lines = [ln for t in (agreement_text, note) if t for ln in wrap_text(t, band_text, TITLE)]
    out: list[dict[str, Any]] = []
    y = top
    if review_lines or info_lines:
        parts = [h for h in (20.0 * len(review_lines), TITLE_LINE * len(info_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(review_lines):
            prims.append(bold_label(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(review_lines) + 4 if review_lines else 0
        for j, ln in enumerate(info_lines):
            prims.append(bold_label(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    hp: list[dict[str, Any]] = []
    for c in range(len(HEADS)):
        hp.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            hp.append(bold_label(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    out.append(s.item('view', (left, y, table_w, head_h), hp))
    ry = y + head_h
    for r in rows:
        def inner(c: int) -> float:
            return col_w[c] - 2 * CELL_PAD

        def cx(c: int) -> float:
            return col_x[c] + CELL_PAD

        p: list[dict[str, Any]] = []
        id_l = wrap_text(r['id'], inner(1), TITLE) if r['id'] else []
        title_l, svc_l, msr_l = wrap_text(r['title'], inner(1), TEXT), wrap_text(service_text(r), inner(1), SMALL), wrap_text(measure_text(r), inner(1), SMALL)
        win_l, tgt_l, obs_l = wrap_text(r['window'], inner(2), TEXT), wrap_text(_target_text(r), inner(3), TEXT), wrap_text(_observed_text(r), inner(4), TEXT)
        mar_l, note_l = wrap_text(_margin_text(r), inner(7), TEXT), wrap_text(r['note'], inner(8), TEXT)
        comp_l = [*(wrap_text(COMPUTED, inner(4), SMALL) if r['computed'] else []), *wrap_text(_good_text(r), inner(4), SMALL), *wrap_text(_total_text(r), inner(4), SMALL)]
        bar_w = inner(5)
        labels = _place_labels(r, bar_w) if r['scale'] else []
        rows_n = max(l['row'] for l in labels) + 1 if labels else 0
        gauge_h = CELL_PAD + MARK_ROW + BAR + 5 + SMALL_LINE * rows_n + CELL_PAD if r['scale'] else 0.0
        height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(id_l) + LINE * len(title_l) + SMALL_LINE * (len(svc_l) + len(msr_l)), 2 * CELL_PAD + LINE * len(win_l), 2 * CELL_PAD + LINE * len(tgt_l),
                     2 * CELL_PAD + LINE * len(obs_l) + SMALL_LINE * len(comp_l), gauge_h, 2 * CELL_PAD + (RCHIP_H if r['result'] else 0), 2 * CELL_PAD + LINE * len(mar_l), 2 * CELL_PAD + LINE * len(note_l))
        for c in range(len(HEADS)):
            p.append(s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1))
        p.append(bold_label(str(r['number']), cx(0), ry + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
        ty = ry + CELL_PAD
        for j, ln in enumerate(id_l):
            p.append(bold_label(ln, cx(1), ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE * len(id_l)
        for j, ln in enumerate(title_l):
            p.append(bold_label(ln, cx(1), ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(title_l)
        for j, ln in enumerate([*svc_l, *msr_l]):
            p.append(bold_label(ln, cx(1), ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        for col, lines in ((2, win_l), (3, tgt_l), (4, obs_l)):
            for j, ln in enumerate(lines):
                p.append(bold_label(ln, cx(col), ry + CELL_PAD + TEXT + LINE * j, TEXT))
        for j, ln in enumerate(comp_l):
            p.append(bold_label(ln, cx(4), ry + CELL_PAD + LINE * len(obs_l) + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        if r['scale']:
            bar_y, bx, rng, obs = ry + CELL_PAD + MARK_ROW, cx(5), r['range'], r['observation']
            p.append(s.rounded(bx, bar_y, bar_w, BAR, '#ffffff', LINE_COLOUR, 3, 1))
            if rng:
                def pos(v: float) -> float:
                    return bx + range_fraction(v, rng) * bar_w

                if obs is not None and range_fraction(obs, rng) > 0:
                    p.append(s.rounded(bx, bar_y, pos(obs) - bx, BAR, box_ink, 'none', 3, 0))
                for l in labels:
                    if l.get('tick'):
                        p.append(s.box(pos(l['v']) - 1, bar_y - 3, 2.0, BAR + 6, TICK, 'none', 0))
                if obs is not None:
                    mx = pos(obs)
                    p.append(s.polygon([(mx, bar_y - 1), (mx - 5, bar_y - 9), (mx + 5, bar_y - 9)], box_ink, 'none', 0))
                    if r['off']:
                        p.append(bold_label('off scale', mx - 8 - _whole('off scale', SMALL) if r['off'] == 'high' else mx + 8, bar_y - 3, SMALL, opacity=0.75))
            for l in labels:
                p.append(bold_label(l['text'], bx + l['x0'], bar_y + BAR + 5 + SMALL + SMALL_LINE * l['row'], SMALL, opacity=0.75))
        if r['result']:
            p += _chip(cx(6), ry + CELL_PAD, r['result'])
        for col, lines in ((7, mar_l), (8, note_l)):
            for j, ln in enumerate(lines):
                p.append(bold_label(ln, cx(col), ry + CELL_PAD + TEXT + LINE * j, TEXT))
        out.append(s.item(r['key'] if r['key'] in by_key else 'view', (left, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    cap_w, cap_y = s.estimate(cap, 13) + 16, ry + 24
    out.append(s.item('view', (left, cap_y, cap_w, 28.0), [s.rounded(left, cap_y, cap_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), bold_label(cap, left + 8, cap_y + 19, 13, **{'font-weight': 600})]))
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)      # the declared size of a note: the shared note card ignores it
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, table_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return out, None
