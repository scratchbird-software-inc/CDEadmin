##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Monitoring snapshots, ``mon.board@1`` (``rendering-monitoring.md``, ``monBoard`` in ``graph-profiles.ts``, the checks in ``profiles/src/mon.ts``, the rules in ``MON-RULES.md``).

A header band (name, as-of moment, stale limit, note), a Sources table (Source, Value, Gauge, Age, Note: a state chip, a bar with a filled part, a marker and ticks, the labels of the ends and the
thresholds, a freshness chip), an Events table (Time, Severity, Source, Event), the elements of an unknown kind, a caption with the counts and the notes at the right. The snapshot ingests nothing, stores no
series, takes no action and says nothing about health beyond the fixed comparison words. Every number is a fixed constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_burndown import axis as _axis
from .proc_support import bold_label, clean_text, make_issue, move_prim, sized_note, widest_word, wrap_text

SEVERITIES = ('info', 'warning', 'critical')
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP, HEAD, RCHIP_H, BAR, MARK_ROW, LABEL_GAP = (
    12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0, 15.0, 20.0, 10.0, 14.0, 6.0)
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
DOTS = {'ok': '#16a34a', 'warning': '#d97706', 'critical': '#dc2626', 'fresh': '#16a34a', 'stale': '#d97706', 'info': '#3b82f6'}
S_HEADS, S_BASE = ('Source', 'Value', 'Gauge', 'Age', 'Note'), (190.0, 100.0, 240.0, 110.0, 180.0)
E_HEADS, E_BASE = ('Time', 'Severity', 'Source', 'Event'), (130.0, 112.0, 170.0, 360.0)


def _r12(value: float) -> float:
    return float('%.12g' % value)


def _num(value: Any) -> float | None:
    """``num``: a finite number (a boolean is not one)."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None


def _js(value: Any) -> str:
    """JavaScript ``String(value)`` for what a document can hold."""
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    return value if isinstance(value, str) else str(value)


def shown(value: float) -> str:
    """``monNumber``: at most 4 decimals, trailing zeros removed, never ``-0``."""
    text = ('%.4f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def fraction(value: float, rng: Mapping[str, float]) -> float:
    """``monFraction``: the position of a number on a gauge, 0 to 1, clamped."""
    return min(1.0, max(0.0, (_r12(value) - _r12(rng['min'])) / (_r12(rng['max']) - _r12(rng['min']))))


def _same(text: str) -> str:
    return text.strip().lower()


def analyse(inputs: Sequence[Mapping[str, Any]], board: Any, asof: Any, stale_option: Any) -> dict[str, Any]:
    """``computeMon``. Each input has ``key``, ``title`` and ``kind``, ``value``, ``unit``, ``age``, ``observed``, ``warn``, ``crit``, ``bad``, ``min``, ``max``, ``note``, ``time``, ``source``, ``severity``."""
    issues: list[dict[str, Any]] = []
    seen: set[str] = set()
    sources: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    others: list[dict[str, Any]] = []
    if not clean_text(board):
        issues.append(make_issue('DDN-MON-BOARD', 'No snapshot name is written (mon_board)', None, incomplete=True))
    if not clean_text(asof):
        issues.append(make_issue('DDN-MON-BOARD', 'No as-of moment is written (mon_asof)', None, incomplete=True))
    stale = None
    if stale_option is not None:
        stale = _num(stale_option)
        if stale is None or stale <= 0:
            issues.append(make_issue('DDN-MON-VALUE', 'mon_stale must be a finite number above 0 (minutes), and %s is not one' % _js(stale_option), None, error=True))
            stale = None

    def bad(key: str, message: str) -> None:
        issues.append(make_issue('DDN-MON-VALUE', message, key, error=True))

    def numeric(key: str, name: str, v: Any) -> float | None:
        if v is None:
            return None
        n = _num(v)
        if n is None:
            bad(key, '%s must be a finite number, and "%s" is not one' % (name, _js(v)))
        return n

    titles = {_same(str(i.get('title') or '')) for i in inputs if not clean_text(i.get('kind')) or clean_text(i.get('kind')) == 'source'}
    for node in inputs:
        key = node['key']
        kind = clean_text(node.get('kind'))
        if kind == 'event':
            severity, source = clean_text(node.get('severity')), clean_text(node.get('source'))
            if severity and severity not in SEVERITIES:
                issues.append(make_issue('DDN-MON-SEVERITY', 'The severity "%s" is not info, warning or critical' % severity, key, error=True))
            if source and _same(source) not in titles:
                issues.append(make_issue('DDN-MON-SOURCE', 'The source "%s" matches no source title' % source, key))
            events.append({'key': key, 'title': clean_text(node.get('title')), 'time': clean_text(node.get('time')), 'source': source, 'severity': severity, 'note': clean_text(node.get('note'))})
            continue
        if kind and kind != 'source':
            issues.append(make_issue('DDN-MON-KIND', 'The kind must be source or event', key, error=True))
            others.append({'key': key, 'title': clean_text(node.get('title')), 'kind': kind})
            continue
        title = clean_text(node.get('title'))
        value, age = numeric(key, 'value', node.get('value')), numeric(key, 'age', node.get('age'))
        warn, crit = numeric(key, 'warn', node.get('warn')), numeric(key, 'crit', node.get('crit'))
        lo, hi = numeric(key, 'min', node.get('min')), numeric(key, 'max', node.get('max'))
        if age is not None and age < 0:
            bad(key, 'age must not be negative')
        bad_word = clean_text(node.get('bad'))
        direction = 'below' if bad_word == 'below' else 'above'
        bad_ok = not bad_word or bad_word in ('above', 'below')
        if not bad_ok:
            issues.append(make_issue('DDN-MON-THRESHOLD', 'bad must be above or below, and "%s" is neither' % bad_word, key, error=True))
        if warn is not None and crit is not None and (_r12(warn) > _r12(crit) if direction == 'above' else _r12(warn) < _r12(crit)):
            issues.append(make_issue('DDN-MON-THRESHOLD', 'With bad above, warn must not be greater than crit' if direction == 'above' else 'With bad below, warn must not be less than crit', key, error=True))
        if title:
            k = _same(title)
            if k in seen:
                issues.append(make_issue('DDN-MON-DUPLICATE', 'Two sources are called "%s"' % title, key))
            else:
                seen.add(k)
        if node.get('value') is None:
            issues.append(make_issue('DDN-MON-VALUE', 'This source has no value', key))

        def hit(t: float, v: float) -> bool:
            return _r12(v) >= _r12(t) if direction == 'above' else _r12(v) <= _r12(t)

        if value is None or not bad_ok or (warn is None and crit is None):
            state = ''
        elif crit is not None and hit(crit, value):
            state = 'critical'
        elif warn is not None and hit(warn, value):
            state = 'warning'
        else:
            state = 'ok'
        usable = age is not None and age >= 0
        fresh = '' if stale is None or not usable else 'stale' if _r12(age) > _r12(stale) else 'fresh'
        largest = max([0, *[v for v in (value, warn, crit) if v is not None]])
        lo = 0 if lo is None else lo
        hi = _axis(_r12(largest))[1] if hi is None else hi
        rng = None
        if _r12(lo) < _r12(hi):
            rng = {'min': lo, 'max': hi}
        elif node.get('min') is not None or node.get('max') is not None:
            issues.append(make_issue('DDN-MON-RANGE', 'min (%s) must be less than max (%s)' % (shown(lo), shown(hi)), key, error=True))
        off = '' if value is None or rng is None else 'low' if _r12(value) < _r12(rng['min']) else 'high' if _r12(value) > _r12(rng['max']) else ''
        sources.append({'key': key, 'title': title, 'unit': clean_text(node.get('unit')), 'observed': clean_text(node.get('observed')), 'note': clean_text(node.get('note')), 'value': value,
                        'written': _js(node.get('value')) if value is None and node.get('value') is not None else '', 'age': age,
                        'age_written': _js(node.get('age')) if age is None and node.get('age') is not None else '', 'warn': warn, 'crit': crit, 'bad': direction,
                        'state': state, 'fresh': fresh, 'range': rng, 'off': off, 'scale': any(node.get(n) is not None for n in ('value', 'warn', 'crit', 'min', 'max'))})
    if not sources and not events and not others:
        issues.append(make_issue('DDN-MON-EMPTY', 'No source and no event is written', None))
    counts = {'ok': sum(1 for x in sources if x['state'] == 'ok'), 'warning': sum(1 for x in sources if x['state'] == 'warning'),
              'critical': sum(1 for x in sources if x['state'] == 'critical'), 'stale': sum(1 for x in sources if x['fresh'] == 'stale')}
    return {'sources': sources, 'events': events, 'others': others, 'stale': stale, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``monCaption``: "8 sources: 3 ok, 2 warning, 1 critical, 2 stale; 6 events"; zero counts and parts that do not apply are left out."""
    n, e, c = len(result['sources']), len(result['events']), result['counts']
    states = ['%d %s' % (c[w], w) for w in ('ok', 'warning', 'critical', 'stale') if c[w] > 0]
    parts = ['%d %s%s' % (n, 'source' if n == 1 else 'sources', ': ' + ', '.join(states) if states else '') if (n or not e) else '', '%d %s' % (e, 'event' if e == 1 else 'events') if e else '']
    return '; '.join(p for p in parts if p)


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def _chip_w(word: str) -> float:
    return _whole(word, SMALL) + 26.0


def _chip(x: float, y: float, word: str) -> list[dict[str, Any]]:
    colour = DOTS.get(word, LINE_COLOUR)
    return [s.rounded(x, y, _chip_w(word), RCHIP_H, '#ffffff', colour, 10, 1.5), s.oval(x + 6, y + 6, 8, 8, colour, colour, 1), bold_label(word, x + 18, y + 14, SMALL, **{'font-weight': 700})]


def _labels_of(src: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The labels under a gauge: the minimum, the maximum (or ``no scale``), then warn and crit; a label for a threshold outside the range starts or ends at the bar and says (off scale)."""
    rng = src['range']
    items: list[dict[str, Any]] = []
    if rng:
        items += [{'text': shown(rng['min']), 'v': rng['min'], 'at': 'start'}, {'text': shown(rng['max']), 'v': rng['max'], 'at': 'end'}]
    else:
        items.append({'text': 'no scale', 'v': 0, 'at': 'start'})
    for word, v, colour in (('warn', src['warn'], '#d97706'), ('crit', src['crit'], '#dc2626')):
        if v is None:
            continue
        out = rng and ('low' if v < rng['min'] else 'high' if v > rng['max'] else '')
        items.append({'text': '%s %s%s' % (word, shown(v), ' (off scale)' if out else ''), 'v': v, 'at': 'start' if not rng or out == 'low' else 'end' if out == 'high' else 'tick',
                      **({'tick': colour} if rng and not out else {})})
    return items


def _place_labels(src: Mapping[str, Any], bar_w: float) -> list[dict[str, Any]]:
    """Each label goes on the first line (from the top) where it keeps at least 6 from every label already there."""
    placed: list[dict[str, Any]] = []
    for it in _labels_of(src):
        w = _whole(it['text'], SMALL)
        x0 = 0.0 if it['at'] == 'start' else bar_w - w if it['at'] == 'end' else min(max(fraction(it['v'], src['range']) * bar_w - w / 2, 0.0), bar_w - w)
        row = 0
        while any(q['row'] == row and x0 < q['x1'] + LABEL_GAP and x0 + w > q['x0'] - LABEL_GAP for q in placed):
            row += 1
        placed.append({'text': it['text'], 'x0': x0, 'x1': x0 + w, 'row': row, 'v': it['v'], **({'tick': it['tick']} if it.get('tick') else {})})
    return placed


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_mon')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'value', 'unit', 'age', 'observed', 'warn', 'crit', 'bad', 'min', 'max', 'note', 'time', 'source', 'severity')}})
    result = analyse(inputs, opts.get('mon_board'), opts.get('mon_asof'), opts.get('mon_stale'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    board, asof, note = s.text_of(opts.get('mon_board')), s.text_of(opts.get('mon_asof')), s.text_of(opts.get('mon_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box_ink = theme.accent if theme is not None and theme.dark else INK
    sources, events, others = result['sources'], result['events'], result['others']
    left, top = 32.0, 64.0

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def value_text(src: Mapping[str, Any]) -> str:
        return ' '.join(p for p in (shown(src['value']) if src['value'] is not None else src['written'], src['unit']) if p)

    def age_text(src: Mapping[str, Any]) -> str:
        return shown(src['age']) + ' min' if src['age'] is not None else src['age_written']

    def s_max(c: int, *widths: float) -> float:
        return max(S_BASE[c], need(widest_word(S_HEADS[c], SMALL)), *[need(w) for w in widths])

    s_w = [
        s_max(0, *[w for x in sources for w in (widest_word(x['title'], TEXT), widest_word(x['observed'], SMALL))]),
        s_max(1, *[widest_word(value_text(x), TEXT) for x in sources]),
        s_max(2, *[w for x in sources for w in ((_chip_w(x['state']) if x['state'] else 0.0), *([_whole(l['text'], SMALL) for l in _labels_of(x)] if x['scale'] else []))]),
        s_max(3, *[w for x in sources for w in (widest_word(age_text(x), TEXT), _chip_w(x['fresh']) if x['fresh'] else 0.0)]),
        s_max(4, *[widest_word(x['note'], TEXT) for x in sources]),
    ]

    def e_max(c: int, *widths: float) -> float:
        return max(E_BASE[c], need(widest_word(E_HEADS[c], SMALL)), *[need(w) for w in widths])

    e_w = [e_max(0, *[widest_word(e['time'], TEXT) for e in events]), e_max(1, *[_chip_w(e['severity']) for e in events if e['severity']]), e_max(2, *[widest_word(e['source'], TEXT) for e in events]),
           e_max(3, *[w for e in events for w in (widest_word(e['title'], TEXT), widest_word(e['note'], SMALL))])]

    def at(widths: Sequence[float], c: int) -> float:
        return sum(widths[:c])

    s_table, e_table = sum(s_w), sum(e_w)
    asof_text = 'As of ' + asof if asof else ''
    stale_text = 'Stale after %s min' % shown(result['stale']) if result['stale'] is not None else ''
    band_w = max(s_table, e_table, 360.0, widest_word(board, 16) + 2 * PAD, widest_word(asof_text, TITLE) + 2 * PAD, widest_word(stale_text, TITLE) + 2 * PAD, widest_word(note, TITLE) + 2 * PAD)
    band_text = band_w - 2 * PAD
    wide = max(band_w, s_table, e_table)
    board_lines = wrap_text(board, band_text, 16) if board else []
    info_lines = [ln for t in (asof_text, stale_text, note) if t for ln in wrap_text(t, band_text, TITLE)]
    out: list[dict[str, Any]] = []
    y = top
    if board_lines or info_lines:
        parts = [h for h in (20.0 * len(board_lines), TITLE_LINE * len(info_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(board_lines):
            prims.append(bold_label(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(board_lines) + 4 if board_lines else 0
        for j, ln in enumerate(info_lines):
            prims.append(bold_label(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP

    def heading(text: str, empty: bool) -> None:
        nonlocal y
        prims = [bold_label(text, left, y + HEAD, HEAD, **{'font-weight': 700})]
        if empty:
            prims.append(bold_label('none written', left + PAD, y + HEAD + 9 + 14, TEXT, opacity=0.75))
        out.append(s.item('view', (left, y, wide, HEAD + 9 + (22 if empty else 0)), prims))
        y += HEAD + 9 + (22 if empty else 0)

    def head_row(heads: Sequence[str], widths: Sequence[float]) -> None:
        nonlocal y
        lines = [wrap_text(h, widths[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(heads)]
        height = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(x) for x in lines))
        p: list[dict[str, Any]] = []
        for c in range(len(heads)):
            p.append(s.rounded(left + at(widths, c), y, widths[c], height, '#f1f5f9', PALE, 4, 1))
            for j, ln in enumerate(lines[c]):
                p.append(bold_label(ln, left + at(widths, c) + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
        out.append(s.item('view', (left, y, sum(widths), height), p))
        y += height

    heading('Sources', not sources)
    if sources:
        head_row(S_HEADS, s_w)
        for src in sources:
            def inner(c: int) -> float:
                return s_w[c] - 2 * CELL_PAD

            def cx(c: int) -> float:
                return left + at(s_w, c) + CELL_PAD

            p: list[dict[str, Any]] = []
            title_l, obs_l = wrap_text(src['title'], inner(0), TEXT), wrap_text(src['observed'], inner(0), SMALL)
            val_l, age_l, note_l = wrap_text(value_text(src), inner(1), TEXT), wrap_text(age_text(src), inner(3), TEXT), wrap_text(src['note'], inner(4), TEXT)
            bar_w = inner(2)
            labels = _place_labels(src, bar_w) if src['scale'] else []
            rows_n = max(l['row'] for l in labels) + 1 if labels else 0
            gauge_top = CELL_PAD + (RCHIP_H + 4 if src['state'] else 0)
            gauge_h = gauge_top + MARK_ROW + BAR + 5 + SMALL_LINE * rows_n + CELL_PAD if src['scale'] else 0.0
            age_h = 2 * CELL_PAD + LINE * len(age_l) + (4 + RCHIP_H if src['fresh'] else 0)
            height = max(MIN_ROW, 2 * CELL_PAD + LINE * len(title_l) + SMALL_LINE * len(obs_l), 2 * CELL_PAD + LINE * len(val_l), gauge_h, age_h, 2 * CELL_PAD + LINE * len(note_l))
            ry = y
            for c in range(5):
                p.append(s.rounded(left + at(s_w, c), ry, s_w[c], height, '#f1f5f9' if c == 0 else '#ffffff', PALE, 4, 1))
            for j, ln in enumerate(title_l):
                p.append(bold_label(ln, cx(0), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            for j, ln in enumerate(obs_l):
                p.append(bold_label(ln, cx(0), ry + CELL_PAD + LINE * len(title_l) + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
            for j, ln in enumerate(val_l):
                p.append(bold_label(ln, cx(1), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            if src['state']:
                p += _chip(cx(2), ry + CELL_PAD, src['state'])
            if src['scale']:
                bar_y, bx, rng = ry + gauge_top + MARK_ROW, cx(2), src['range']
                p.append(s.rounded(bx, bar_y, bar_w, BAR, '#ffffff', LINE_COLOUR, 3, 1))
                if rng:
                    def pos(v: float) -> float:
                        return bx + fraction(v, rng) * bar_w

                    if src['value'] is not None and fraction(src['value'], rng) > 0:
                        p.append(s.rounded(bx, bar_y, pos(src['value']) - bx, BAR, box_ink, 'none', 3, 0))
                    for l in labels:
                        if l.get('tick'):
                            p.append(s.box(pos(l['v']) - 1, bar_y - 3, 2.0, BAR + 6, l['tick'], 'none', 0))
                    if src['value'] is not None:
                        mx = pos(src['value'])
                        p.append(s.polygon([(mx, bar_y - 1), (mx - 5, bar_y - 9), (mx + 5, bar_y - 9)], box_ink, 'none', 0))
                        if src['off']:
                            p.append(bold_label('off scale', mx - 8 - _whole('off scale', SMALL) if src['off'] == 'high' else mx + 8, bar_y - 3, SMALL, opacity=0.75))
                for l in labels:
                    p.append(bold_label(l['text'], bx + l['x0'], bar_y + BAR + 5 + SMALL + SMALL_LINE * l['row'], SMALL, opacity=0.75))
            for j, ln in enumerate(age_l):
                p.append(bold_label(ln, cx(3), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            if src['fresh']:
                p += _chip(cx(3), ry + CELL_PAD + LINE * len(age_l) + 4, src['fresh'])
            for j, ln in enumerate(note_l):
                p.append(bold_label(ln, cx(4), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            out.append(s.item(src['key'] if src['key'] in by_key else 'view', (left, ry, s_table, height), p))
            y += height
    y += BLOCK_GAP
    heading('Events', not events)
    if events:
        head_row(E_HEADS, e_w)
        for ev in events:
            def e_inner(c: int) -> float:
                return e_w[c] - 2 * CELL_PAD

            def ex(c: int) -> float:
                return left + at(e_w, c) + CELL_PAD

            p = []
            time_l, src_l = wrap_text(ev['time'], e_inner(0), TEXT), wrap_text(ev['source'], e_inner(2), TEXT)
            title_l, note_l = wrap_text(ev['title'], e_inner(3), TEXT), wrap_text(ev['note'], e_inner(3), SMALL)
            height = max(MIN_ROW, 2 * CELL_PAD + LINE * len(time_l), 2 * CELL_PAD + RCHIP_H if ev['severity'] else 0, 2 * CELL_PAD + LINE * len(src_l), 2 * CELL_PAD + LINE * len(title_l) + SMALL_LINE * len(note_l))
            ry = y
            for c in range(4):
                p.append(s.rounded(left + at(e_w, c), ry, e_w[c], height, '#f1f5f9' if c == 0 else '#ffffff', PALE, 4, 1))
            for j, ln in enumerate(time_l):
                p.append(bold_label(ln, ex(0), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            if ev['severity']:
                p += _chip(ex(1), ry + CELL_PAD, ev['severity'])
            for j, ln in enumerate(src_l):
                p.append(bold_label(ln, ex(2), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            for j, ln in enumerate(title_l):
                p.append(bold_label(ln, ex(3), ry + CELL_PAD + TEXT + LINE * j, TEXT))
            for j, ln in enumerate(note_l):
                p.append(bold_label(ln, ex(3), ry + CELL_PAD + LINE * len(title_l) + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
            out.append(s.item(ev['key'] if ev['key'] in by_key else 'view', (left, ry, e_table, height), p))
            y += height
    if others:
        y += BLOCK_GAP
        heading('Kind not understood', False)
        for o in others:
            lines = wrap_text(o['title'] + ' (kind written: %s)' % o['kind'], wide - 2 * PAD, TEXT)
            height = 2 * 2 + LINE * len(lines)
            p = [bold_label(ln, left + PAD, y + 2 + TEXT + LINE * j, TEXT) for j, ln in enumerate(lines)]
            out.append(s.item(o['key'] if o['key'] in by_key else 'view', (left, y, wide, height), p))
            y += height
    cap = caption(result)
    cap_w, cap_y = s.estimate(cap, 13) + 16, y + 24
    out.append(s.item('view', (left, cap_y, cap_w, 28.0), [s.rounded(left, cap_y, cap_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), bold_label(cap, left + 8, cap_y + 19, 13, **{'font-weight': 600})]))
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
