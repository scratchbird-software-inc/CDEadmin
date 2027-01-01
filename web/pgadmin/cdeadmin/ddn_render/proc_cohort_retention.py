##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Cohort retention matrices, ``cohort.retention@1`` (``rendering-cohort.md``, the rules in ``COHORT-RULES.md``).

One row for each cohort (its size and a shaded cell for each period written), the weighted row of all cohorts, the legend of the shades, the notes and what is
not drawn. Only percentages are worked out: nothing is forecast and no figure is called good or bad."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .proc_support import clean_text, is_finite_number, js_text, widest_word, wrap_text

ALL, WEIGHTED = 'All cohorts', 'weighted, cohorts with this period only'
LEGEND = 'Shade: the count divided by the size of the cohort, from 0% to 100% (a figure above 100% is shaded as 100%).'
SWATCH_W, SWATCH_H, LEGEND_MIN = 22.0, 16.0, 120.0
LIGHT, DARK = ((200, 224, 242), (102, 163, 210)), ((10, 36, 60), (42, 110, 163))
# a host limit, not a rule: a period number of a billion must not make a billion columns
MAX_COLUMNS = 2000
SOFT = {'opacity': 0.8}


def is_count(value: Any) -> bool:
    return is_finite_number(value) and value >= 0 and float(value).is_integer()


def percent(count: int, size: int | None) -> str:
    return '%d%%' % ((200 * count + size) // (2 * size)) if size else 'n/a'


def shade(count: float, size: float | None, dark: bool) -> str:
    """The ramp from 0 to 100 percent; white when there is no percent."""
    if not size:
        return p.PLAIN
    t = min(1.0, count / size)
    return '#' + ''.join('%02x' % math.floor(a + (b - a) * t + 0.5) for a, b in zip(*(DARK if dark else LIGHT)))


def analyse(elements: Sequence[parse.Record], options: Mapping[str, Any], issues: p.Issues) -> dict[str, Any]:
    """The cohorts with their cells, the columns, the sums of each column and the lines of what is not drawn."""
    held = p.Holding(elements)
    meta = {e.id: p.setting(e, 'x_cohort') for e in (*held.containers, *held.objects)}
    heading = s.text_of(options.get('period_label')) or 'Period'
    unit = s.text_of(options.get('period_unit'))
    others: list[str] = []
    other_keys: set[str] = set()
    for o in held.objects:
        kind = clean_text(meta[o.id].get('kind'))
        if kind and kind != 'period':
            issues.wrong('KIND', 'The kind of an object must be period', o.id)
            other_keys.add(o.id)
            others.append('%s (kind written: %s)' % (s.text_of(o.props.get('title')), kind))
    for key in held.nested:
        issues.wrong('OUTSIDE', 'A cohort cannot be inside a cohort', key)
    for key in held.inside_object:
        issues.wrong('OUTSIDE', 'Nothing can be inside a period', key)

    def written(record: parse.Record) -> str:
        x, title = meta[record.id], s.text_of(record.props.get('title'))
        raw = ['' if x.get(name) is None else js_text(x.get(name)) for name in ('period', 'count')]
        return '%speriod %s, count %s' % (title + ', ' if title else '', *raw)

    cohorts: list[dict[str, Any]] = []
    not_drawn: list[str] = []
    notes: list[str] = []
    first_period: int | None = None
    for c in held.containers:
        x = meta[c.id]
        title, kind, raw = s.title_of(c), clean_text(x.get('kind')), x.get('size')
        if kind and kind != 'cohort':
            issues.wrong('KIND', 'The kind of a container must be cohort', c.id)
        size = int(raw) if is_count(raw) else None
        if raw is None:
            issues.missing('SIZE', 'This cohort has no size', c.id)
        elif size is None:
            issues.wrong('SIZE', 'The size of a cohort must be a whole number that is not negative', c.id)
        elif size == 0:
            issues.warn('SIZE', 'The size of this cohort is 0: its percents are n/a', c.id)
        if clean_text(x.get('note')):
            notes.append('%s: %s' % (title, clean_text(x.get('note'))))
        cells: dict[int, int] = {}
        members = [o for o in held.held[c.id] if o.id not in other_keys]
        if not members:
            issues.warn('EMPTY', 'This cohort has no period', c.id)
        for o in members:
            t = meta[o.id]
            number, count = t.get('period'), t.get('count')
            for name, value in (('period', number), ('count', count)):
                if value is None:
                    issues.missing('PERIOD', 'This period has no %s' % name, o.id)
                elif not is_count(value):
                    issues.wrong('PERIOD', 'The %s must be a whole number that is not negative' % name, o.id)
            if clean_text(t.get('note')):
                notes.append('%s, %s %s: %s' % (title, heading.lower(), '' if number is None else js_text(number), clean_text(t.get('note'))))
            if not is_count(number) or not is_count(count):
                not_drawn.append('%s: %s (not read)' % (title, written(o)))
                continue
            at, count = int(number), int(count)
            first_period = at if first_period is None else first_period
            if abs(at - first_period) >= MAX_COLUMNS:
                issues.wrong('PERIOD', 'This period is too far from the others to be drawn', o.id)
                not_drawn.append('%s: %s (not read)' % (title, written(o)))
            elif at in cells:
                issues.wrong('DUPLICATE-PERIOD', 'The period %d is written twice in this cohort; the first is drawn' % at, o.id)
                not_drawn.append('%s: %s (written twice)' % (title, written(o)))
            else:
                cells[at] = count
                if size is not None and count > size:
                    issues.warn('OVER', 'The count %d is greater than the size %d of the cohort' % (count, size), o.id)
        cohorts.append({'key': c.id, 'title': title, 'bad_kind': 'Kind not read: ' + kind if kind and kind != 'cohort' else '', 'size': size, 'cells': cells,
                        'size_text': 'size not written' if raw is None else 'n = ' + js_text(raw)})
    for o in held.objects:
        if o.id not in held.holder and o.id not in other_keys:
            if o.id not in held.inside_object:
                issues.wrong('OUTSIDE', 'A period must stand inside a cohort', o.id)
            not_drawn.append('Outside every cohort: ' + written(o))
    if not cohorts:
        issues.warn('EMPTY', 'No cohort is written')
    for key, title in p.repeated_titles((c['key'], c['title']) for c in cohorts):
        issues.warn('DUPLICATE', 'Two cohorts have the same title: %s' % title, key)
    numbers = {n for c in cohorts for n in c['cells']}
    columns = list(range(min(numbers), max(numbers) + 1)) if numbers else []
    sums = {n: [0, 0] for n in columns}
    for c in cohorts:
        for n, count in c['cells'].items() if c['size'] is not None else ():
            sums[n][0] += count
            sums[n][1] += c['size']
    return {'cohorts': cohorts, 'columns': columns, 'sums': sums, 'heading': heading + (' (%s)' % unit if unit else ''), 'notes': notes,
            'not_drawn': not_drawn + others,
            'caption': '%s, %s' % (p.count_text(len(cohorts), 'cohort', 'cohorts'), p.count_text(len(columns), 'period', 'periods'))}


def _legend(y: float, wide: float, dark: bool) -> tuple[dict[str, Any], float]:
    x = p.LEFT + p.whole('0%', 11) + 8
    prims = [s.label('0%', p.LEFT, y + 13, 11)]
    for step in range(11):
        prims.append(s.rounded(x, y, SWATCH_W, SWATCH_H, shade(step, 10, dark), p.PALE, 0, 1))
        x += SWATCH_W
    prims.append(s.label('100%', x + 8, y + 13, 11))
    x += 8 + p.whole('100%', 11) + 16
    lines = wrap_text(LEGEND, max(LEGEND_MIN, p.LEFT + wide - x), 11)
    prims += [s.label(text, x, y + 10 + 14 * i, 11, **SOFT) for i, text in enumerate(lines)]
    h = max(SWATCH_H, 14.0 * len(lines))
    return s.item('view', (p.LEFT, y, wide, h), prims), y + h


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    result = analyse(elements, s.options(view), p.Issues('SBN-COHORT-', view.id, diagnostics))
    if not elements:
        return None
    dark = p.is_dark(view)
    caption, caption_w = p.caption(result['caption'])
    cohorts, columns, sums = result['cohorts'], result['columns'], result['sums']
    texts = {n: '%d (%s)' % (count, percent(count, size)) for n, (count, size) in sums.items()}
    name_w = max(120.0, 12.0 + max(widest_word(ALL, 13), widest_word(WEIGHTED, 11), widest_word('Cohort', 11),
                                   *(max(widest_word(c['title'], 13), widest_word(c['bad_kind'], 11)) for c in cohorts)))
    size_w = max(72.0, 12.0 + max([widest_word('Size', 11), *(widest_word(c['size_text'], 11) for c in cohorts)]))
    col_w = max([76.0, *(12.0 + p.whole('%d (%s)' % (v, percent(v, c['size'])), 12) for c in cohorts for v in c['cells'].values()),
                 *(12.0 + max(p.whole(texts[n], 12), p.whole('of %d' % sums[n][1], 12), p.whole(str(n), 12)) for n in columns)])
    table_w = name_w + size_w + col_w * len(columns) if cohorts else 0.0
    wide = max(table_w, caption_w, 360.0)
    x0, x1, x2 = p.LEFT, p.LEFT + name_w, p.LEFT + name_w + size_w
    at = {n: x2 + col_w * k for k, n in enumerate(columns)}
    out, cells = [caption], []
    y = p.TOP + p.CAPTION_H + p.GAP
    if cohorts:
        bold = p.BOLD
        over = wrap_text(result['heading'], col_w * len(columns) - 12, 11) if columns else ['']
        head1 = max(24.0, 12.0 + 14 * len(over))
        head_h = head1 + (24 if columns else 0)
        prims = [p.cell(x0, y, name_w, head_h, p.HEAD_FILL), *p.rows(['Cohort'], x0 + 6, y + 6, 11, 14, **bold),
                 p.cell(x1, y, size_w, head_h, p.HEAD_FILL), *p.rows(['Size'], x1 + 6, y + 6, 11, 14, **bold)]
        if columns:
            across = col_w * len(columns)
            prims += [p.cell(x2, y, across, head1, p.HEAD_FILL), *p.rows(over, x2 + across / 2, y + 6, 11, 14, **bold, **p.MIDDLE)]
            for n in columns:
                prims += [p.cell(at[n], y + head1, col_w, 24, p.HEAD_FILL), *p.rows([str(n)], at[n] + col_w / 2, y + head1 + 6, 11, 14, **bold, **p.MIDDLE)]
        out.append(s.item('view', (x0, y, table_w, head_h), prims))
        y += head_h
        for c in cohorts:
            title, bad = wrap_text(c['title'], name_w - 12, 13), wrap_text(c['bad_kind'], name_w - 12, 11)
            size = wrap_text(c['size_text'], size_w - 12, 11)
            h = max(32.0, 12.0 + 17 * len(title) + 14 * len(bad), 12.0 + 14 * len(size))
            prims = [p.cell(x0, y, name_w, h, p.HEAD_FILL), p.cell(x1, y, size_w, h, p.HEAD_FILL), *p.rows(title, x0 + 6, y + 6, 13, 17, **bold),
                     *p.rows(bad, x0 + 6, y + 6 + 17 * len(title), 11, 14, **SOFT), *p.rows(size, x1 + 6, y + 6, 11, 14)]
            for n in columns:
                count = c['cells'].get(n)
                if count is None:
                    prims.append(p.cell(at[n], y, col_w, h))
                    continue
                cells.append(s.item('view', (at[n], y, col_w, h), [p.cell(at[n], y, col_w, h, shade(count, c['size'], dark)),
                                                                   s.label('%d (%s)' % (count, percent(count, c['size'])), at[n] + col_w / 2, y + h / 2 + 4, 12,
                                                                           **p.MIDDLE)]))
            out.append(s.item(c['key'], (x0, y, table_w, h), prims))
            y += h
        if columns:
            title, small = wrap_text(ALL, name_w - 12, 13), wrap_text(WEIGHTED, name_w - 12, 11)
            h = max(46.0, 12.0 + 17 * len(title) + 14 * len(small))
            out.append(s.item('view', (x0, y, table_w, h),
                              [p.cell(x0, y, name_w, h, p.HEAD_FILL), p.cell(x1, y, size_w, h, p.HEAD_FILL), *p.rows(title, x0 + 6, y + 6, 13, 17, **bold),
                               *p.rows(small, x0 + 6, y + 6 + 17 * len(title), 11, 14, **SOFT)]))
            for n in columns:
                count, size = sums[n]
                mid = at[n] + col_w / 2
                cells.append(s.item('view', (at[n], y, col_w, h), [p.cell(at[n], y, col_w, h, shade(count, size, dark)),
                                                                   s.label(texts[n], mid, y + h / 2 - 2, 12, **p.MIDDLE),
                                                                   s.label('of %d' % size, mid, y + h / 2 + 13, 11, **p.MIDDLE)]))
            y += h
        legend, y = _legend(y + p.GAP, wide, dark)
        out.append(legend)
    items, _bottom = p.listings((('Notes', result['notes']), ('Not drawn in the matrix', result['not_drawn'])), y, wide)
    return [*out, *items, *p.notes(view, elements, wide), *cells], None
