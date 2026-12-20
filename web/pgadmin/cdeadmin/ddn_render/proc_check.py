##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Check sheets, ``check.sheet@1`` (``rendering-check-sheet.md``, ``checkSheet`` in ``graph-profiles.ts``, the columns, sums and tally strokes in ``profiles/src/check.ts``,
the rules in ``CHECK-RULES.md``).

A table of categories (rows) against columns with the tally of the observations in each cell, the total of each row and column, a grand total and a caption. It records
what was written: no formula, no sorting, no percentage. Every size is a fixed number or the label estimate."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_kit_quality as kit
from . import proc_shared_lii as lii

KIND = 'category'
NUMBER = re.compile(r'^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)([eE][+-]?[0-9]+)?$')
MAX_SAFE = 9007199254740991
LEFT, TOP, PAD, CARD_PAD, TITLE, TITLE_LINE, SMALL, SMALL_LINE, MIN_ROW, BLOCK_GAP, CELL_PAD, FOOT = 32.0, 64.0, 12.0, 8.0, 13.0, 17.0, 11.0, 14.0, 32.0, 16.0, 6.0, 32.0
TALLY_HEIGHT, TALLY_GAP, TALLY_PITCH, TALLY_OVER = 16.0, 6.0, 30.0, 3.0
INK, LINE, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def same(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def parse_counts(value: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """``checkParseCounts``: split at the commas, each part at its last colon; a part that is not a label and a whole number from 0 to 9007199254740991 is returned as bad."""
    text = clean(value)
    counts: list[dict[str, Any]] = []
    bad: list[str] = []
    if text:
        for raw in text.split(','):
            part = raw.strip()
            colon = part.rfind(':')
            label, number = part[:colon].strip(), part[colon + 1:].strip()
            ok = False
            if colon > 0 and label and NUMBER.match(number):
                try:
                    n = float(number)
                    ok = math.isfinite(n) and n == math.floor(n) and 0 <= n <= MAX_SAFE
                except (ValueError, OverflowError):
                    ok = False
            if ok:
                counts.append({'label': label, 'value': int(float(number)), 'part': part})
            else:
                bad.append(part)
    return counts, bad


def parse_columns(value: Any) -> list[str]:
    return [p for p in (q.strip() for q in clean(value).split(',')) if p]


def caption(categories: int, columns: int, observations: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s' % (plural(categories, 'category', 'categories'), plural(columns, 'column', 'columns'), plural(observations, 'observation', 'observations'))


def tally_strokes(n: int, x0: float, y0: float) -> list[tuple[float, float, float, float]]:
    out: list[tuple[float, float, float, float]] = []
    groups, rest = n // 5, n % 5
    for g in range(groups):
        ox = x0 + TALLY_PITCH * g
        for j in range(4):
            out.append((ox + TALLY_GAP * j, y0, ox + TALLY_GAP * j, y0 + TALLY_HEIGHT))
        out.append((ox - TALLY_OVER, y0 + TALLY_HEIGHT - 3, ox + 3 * TALLY_GAP + TALLY_OVER, y0 + 3))
    for j in range(rest):
        x = x0 + TALLY_PITCH * groups + TALLY_GAP * j
        out.append((x, y0, x, y0 + TALLY_HEIGHT))
    return out


def tally_width(n: int) -> float:
    groups, rest = n // 5, n % 5
    if rest:
        return TALLY_PITCH * groups + TALLY_GAP * (rest - 1)
    return TALLY_PITCH * (groups - 1) + 3 * TALLY_GAP + TALLY_OVER


def analyse(rows_in: Sequence[Mapping[str, Any]], columns_in: Any = None) -> dict[str, Any]:
    """``computeCheck``: the columns, the cells, the sums and the diagnostics. Each input has ``key``, ``title`` and optionally ``kind``, ``group``, ``note``, ``counts``."""
    issues: list[dict[str, Any]] = []

    def add(code: str, message: str, key: str | None = None, error: bool = False, incomplete: bool = False) -> None:
        issues.append({'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key, **({'incomplete': True} if incomplete else {})})
    for r in rows_in:
        kind = clean(r.get('kind'))
        if kind and kind != KIND:
            add('DDN-CHECK-KIND', 'The kind of a row must be category', r['key'], True)
    parsed = [parse_counts(r.get('counts')) for r in rows_in]
    written = parse_columns(columns_in)
    columns: list[str] = []
    repeated: list[str] = []
    seen: set[str] = set()
    if written:
        for label in written:
            n = same(label)
            if n in seen:
                repeated.append(label)
                add('DDN-CHECK-DUPLICATE', 'The column %s is written twice' % label)
            else:
                seen.add(n)
                columns.append(label)
    else:
        for counts, _bad in parsed:
            for c in counts:
                n = same(c['label'])
                if n not in seen:
                    seen.add(n)
                    columns.append(c['label'])
    index = {same(c): i for i, c in enumerate(columns)}
    titles: set[str] = set()
    rows: list[dict[str, Any]] = []
    for i, r in enumerate(rows_in):
        title, group = clean(r.get('title')), clean(r.get('group'))
        ident = same(title) + '\0' + same(group)
        if ident in titles:
            add('DDN-CHECK-DUPLICATE', 'Two categories have the same title and group: %s' % title, r['key'])
        else:
            titles.add(ident)
        sums: list[int | None] = [None] * len(columns)
        seen_here: set[str] = set()
        dup: set[str] = set()
        unmatched: set[str] = set()
        off: list[str] = []
        counts, bad = parsed[i]
        if bad:
            add('DDN-CHECK-COUNTS', 'Counts must read Label:number with a whole number that is not negative', r['key'], True)
        for c in counts:
            n = same(c['label'])
            at = index.get(n)
            if at is None:
                off.append(c['part'])
                if n not in unmatched:
                    unmatched.add(n)
                    add('DDN-CHECK-COUNTS', 'Count for a column that is not on the sheet: %s' % c['label'], r['key'], True)
                continue
            if n in seen_here and n not in dup:
                dup.add(n)
                add('DDN-CHECK-DUPLICATE', 'The column %s is counted twice in one row; the numbers are added' % c['label'], r['key'])
            seen_here.add(n)
            sums[at] = (sums[at] or 0) + c['value']
        any_ = any(s is not None for s in sums)
        rows.append({'key': r['key'], 'title': title, 'group': group, 'note': clean(r.get('note')), 'cells': sums,
                     'total': sum(s or 0 for s in sums) if any_ else None, 'not_read': bad, 'off_sheet': off})
    column_totals: list[int | None] = []
    for c in range(len(columns)):
        values = [r['cells'][c] for r in rows if r['cells'][c] is not None]
        column_totals.append(sum(values) if values else None)
    totals = [r['total'] for r in rows if r['total'] is not None]
    if not rows:
        add('DDN-CHECK-EMPTY', 'No category is written')
    if not columns:
        add('DDN-CHECK-COLUMNS', 'No column can be determined: write check_columns or counts', None, False, True)
    return {'columns': columns, 'rows': rows, 'repeated': repeated, 'column_totals': column_totals, 'grand': sum(totals) if totals else None, 'issues': issues}


def _text(prims: list[dict[str, Any]], value: str, x: float, y: float, size: float, extra: dict[str, Any] | None = None) -> None:
    if value:
        prims.append(kit.label(value, x, y, size, extra))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = kit.selected_records(view, document)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    if not objects and not notes:
        return None
    result = analyse([{'key': o.id, 'title': kit.title_of(o), **{f: kit.section(o.props, 'x_check').get(f) for f in ('kind', 'group', 'note', 'counts')}} for o in objects],
                     kit.option(view, 'check_columns'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] or view.id})
    sheet, period = clean(kit.option(view, 'sheet')), clean(kit.option(view, 'period'))
    style = view.props.get('style')
    theme = vision.theme_info(style.get('theme') if isinstance(style, Mapping) else None)
    tally_ink = theme.ink if theme is not None and theme.dark else INK
    est = kit.estimate
    wrap = kit.wrap

    def widest(text: str, size: float) -> float:
        return max([0.0] + [est(w, size) for w in text.split()])

    rows, cols = result['rows'], result['columns']
    grouped = any(r['group'] != '' for r in rows)
    number_text = lambda v: '' if v is None else str(v)

    def tallied(n: int | None) -> bool:
        return n is not None and 1 <= n <= 20

    def content_width(n: int | None) -> float:
        if n is None or n < 1:
            return 0.0
        return TALLY_OVER + tally_width(n) + 6 + math.ceil(est(str(n), SMALL)) if tallied(n) else float(math.ceil(est(str(n), TITLE)))
    cat_w = max(160.0, math.ceil(est('Category', SMALL)) + 2 * CELL_PAD)
    for r in rows:
        cat_w = max(cat_w, math.ceil(widest(r['title'], TITLE)) + 2 * CELL_PAD, math.ceil(widest(r['note'], SMALL)) + 2 * CELL_PAD)
    group_w = 0.0
    if grouped:
        group_w = max(96.0, math.ceil(est('Group', SMALL)) + 2 * CELL_PAD)
        for r in rows:
            group_w = max(group_w, math.ceil(widest(r['group'], TITLE)) + 2 * CELL_PAD)
    col_w = [max([56.0, math.ceil(widest(label, SMALL)) + 2 * CELL_PAD, *(content_width(r['cells'][c]) + 2 * CELL_PAD for r in rows),
                  math.ceil(est(number_text(result['column_totals'][c]), TITLE)) + 2 * CELL_PAD]) for c, label in enumerate(cols)]
    total_texts = [number_text(r['total']) for r in rows]
    grand_text = number_text(result['grand'])
    total_w = max([56.0, math.ceil(est('Total', SMALL)) + 2 * CELL_PAD, *(math.ceil(est(t, TITLE)) + 2 * CELL_PAD for t in [*total_texts, grand_text])])
    table_w = group_w + cat_w + sum(col_w) + total_w
    left, top = LEFT, TOP
    band_w = max(table_w, 360.0)
    limit = band_w - 2 * PAD
    sheet_lines = wrap(sheet, limit, 16) if sheet else []
    period_lines = wrap('Period: ' + period, limit, TITLE) if period else []
    out: list[dict[str, Any]] = []
    y = top
    if sheet_lines or period_lines:
        height = CARD_PAD + 20 * len(sheet_lines) + (4 if sheet_lines and period_lines else 0) + TITLE_LINE * len(period_lines) + CARD_PAD
        prims = [kit.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        for j, line in enumerate(sheet_lines):
            _text(prims, line, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, {'font-weight': 700})
        py = top + CARD_PAD + 20 * len(sheet_lines) + (4 if sheet_lines else 0)
        for j, line in enumerate(period_lines):
            prims.append(kit.label(line, left + PAD, py + TITLE + TITLE_LINE * j, TITLE))
        out.append(kit.item('view', kit.bounds(left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    headers = [wrap(label, col_w[c] - 2 * CELL_PAD, SMALL) for c, label in enumerate(cols)]
    head_h = max(30.0, 2 * CELL_PAD + SMALL_LINE * max([1] + [len(h) for h in headers]))
    row_lines = [(wrap(r['title'], cat_w - 2 * CELL_PAD, TITLE), wrap(r['note'], cat_w - 2 * CELL_PAD, SMALL) if r['note'] else []) for r in rows]
    heights = [max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(t) + SMALL_LINE * len(n)) for t, n in row_lines]
    runs: list[dict[str, Any]] = []
    if grouped:
        for i, r in enumerate(rows):
            last = runs[-1] if runs else None
            if last and same(rows[last['from']]['group']) == same(r['group']):
                last['to'] = i
            else:
                runs.append({'from': i, 'to': i, 'text': r['group'], 'lines': wrap(r['group'], group_w - 2 * CELL_PAD, TITLE) if r['group'] else []})
    for run in runs:
        need = 2 * CELL_PAD + TITLE_LINE * len(run['lines']) if run['lines'] else 0
        have = sum(heights[run['from']:run['to'] + 1])
        if have < need:
            heights[run['to']] += need - have
    table_x, head_top = left, y
    xs: list[float] = []
    x = table_x + group_w + cat_w
    for w in col_w:
        xs.append(x)
        x += w
    total_x = table_x + group_w + cat_w + sum(col_w)
    head_prims: list[dict[str, Any]] = []

    def head_cell(cx: float, w: float, lines: Sequence[str], middle: bool) -> None:
        head_prims.append(kit.rounded(cx, head_top, w, head_h, '#f1f5f9', PALE, 4, 1))
        for j, line in enumerate(lines):
            extra: dict[str, Any] = {'font-weight': 700}
            if middle:
                extra['text-anchor'] = 'middle'
            _text(head_prims, line, cx + w / 2 if middle else cx + CELL_PAD, head_top + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, extra)
    if grouped:
        head_cell(table_x, group_w, ['Group'], False)
    head_cell(table_x + group_w, cat_w, ['Category'], False)
    for c in range(len(cols)):
        head_cell(xs[c], col_w[c], headers[c], True)
    head_cell(total_x, total_w, ['Total'], True)
    cells: list[dict[str, Any]] = [kit.item('view', kit.bounds(table_x, head_top, table_w, head_h), head_prims)]
    ry = head_top + head_h
    row_tops: list[float] = []
    for i, r in enumerate(rows):
        height = heights[i]
        prims: list[dict[str, Any]] = []
        row_tops.append(ry)
        cx = table_x + group_w
        prims.append(kit.rounded(cx, ry, cat_w, height, '#ffffff', PALE, 4, 1))
        title_lines, note_lines = row_lines[i]
        for k, line in enumerate(title_lines):
            _text(prims, line, cx + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * k, TITLE)
        for k, line in enumerate(note_lines):
            _text(prims, line, cx + CELL_PAD, ry + CELL_PAD + TITLE_LINE * len(title_lines) + SMALL + SMALL_LINE * k, SMALL, {'opacity': 0.75})
        for c in range(len(cols)):
            n, cell_x, w = r['cells'][c], xs[c], col_w[c]
            prims.append(kit.rounded(cell_x, ry, w, height, '#ffffff', PALE, 4, 1))
            if n is None or n < 1:
                continue
            start = cell_x + (w - content_width(n)) / 2
            if tallied(n):
                x0, y0 = start + TALLY_OVER, ry + (height - TALLY_HEIGHT) / 2
                d = ''.join('M%s,%sL%s,%s' % (kit.fmt(a), kit.fmt(b), kit.fmt(c_), kit.fmt(e)) for a, b, c_, e in tally_strokes(n, x0, y0))
                prims.append(kit.path(d, 'none', tally_ink, 1.5))
                prims.append(kit.label(str(n), x0 + tally_width(n) + 6, ry + height / 2 + SMALL / 3, SMALL))
            else:
                prims.append(kit.label(str(n), cell_x + w / 2, ry + height / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle'}))
        prims.append(kit.rounded(total_x, ry, total_w, height, '#f1f5f9', PALE, 4, 1))
        _text(prims, total_texts[i], total_x + total_w / 2, ry + height / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700})
        cells.append(kit.item(r['key'], kit.bounds(table_x, ry, table_w, height), prims))
        ry += height
    for run in runs:
        t, b = row_tops[run['from']], row_tops[run['to']] + heights[run['to']]
        prims = [kit.rounded(table_x, t, group_w, b - t, '#f1f5f9' if run['text'] else '#ffffff', PALE, 4, 1)]
        for j, line in enumerate(run['lines']):
            _text(prims, line, table_x + CELL_PAD, t + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, {'font-weight': 600})
        cells.append(kit.item('view', kit.bounds(table_x, t, group_w, b - t), prims))
    fp = [kit.rounded(table_x, ry, group_w + cat_w, FOOT, '#f1f5f9', PALE, 4, 1), kit.label('Total', table_x + CELL_PAD, ry + FOOT / 2 + TITLE / 3, TITLE, {'font-weight': 600})]
    for c in range(len(cols)):
        fp.append(kit.rounded(xs[c], ry, col_w[c], FOOT, '#f1f5f9', PALE, 4, 1))
        _text(fp, number_text(result['column_totals'][c]), xs[c] + col_w[c] / 2, ry + FOOT / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700})
    fp.append(kit.rounded(total_x, ry, total_w, FOOT, '#f1f5f9', PALE, 4, 1))
    _text(fp, grand_text, total_x + total_w / 2, ry + FOOT / 2 + TITLE / 3, TITLE, {'text-anchor': 'middle', 'font-weight': 700})
    cells.append(kit.item('view', kit.bounds(table_x, ry, table_w, FOOT), fp))
    table_bottom = ry + FOOT
    extra: list[str] = []
    if result['repeated']:
        extra += wrap('Column written twice, drawn once: ' + '; '.join(result['repeated']), table_w, SMALL)
    for r in rows:
        if r['not_read']:
            extra += wrap('Not read, %s: %s' % (r['title'] or '-', '; '.join(r['not_read'])), table_w, SMALL)
        if r['off_sheet']:
            extra += wrap('Not on the sheet, %s: %s' % (r['title'] or '-', '; '.join(r['off_sheet'])), table_w, SMALL)
    extra_out: list[dict[str, Any]] = []
    bottom = table_bottom
    if extra:
        extra_out.append(kit.item('view', kit.bounds(table_x, table_bottom + 8, table_w, SMALL_LINE * len(extra)),
                                  [kit.label(line, table_x, table_bottom + 8 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}) for j, line in enumerate(extra)]))
        bottom = table_bottom + 8 + SMALL_LINE * len(extra)
    right = left + max(band_w, table_w)
    text = caption(len(rows), len(cols), result['grand'] or 0)
    wide = est(text, 13) + 16
    caption_item = kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                            [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})])
    note_out: list[dict[str, Any]] = []
    if notes:                                           # a note keeps the card the view gives it, moved to its place beside the sheet (220 wide, 20 apart)
        heights_of = lii.note_cards(view, elements, _relations)
        place: dict[str, tuple[float, float]] = {}
        y = top
        for note in notes:
            place[note.id] = (right + 24, y)
            y += (heights_of[note.id][1] or 80.0) + 20
        drawn = lii.note_cards(view, elements, _relations, place)
        for note in notes:
            prims, height = drawn[note.id]
            note_out.append(lii.item(note.id, (*place[note.id], 220.0, height or 80.0), prims))
    return [*out, *cells, *extra_out, caption_item, *note_out], None
