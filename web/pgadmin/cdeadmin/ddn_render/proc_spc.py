##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Control charts (``spc.chart@1``, ``rendering-control-chart.md``): an individuals and moving-range chart from numbers the author wrote.

The statistics follow ``profiles/src/spc.ts`` (``computeSpc``), the vertical range ``presentation/src/spc-axis.ts`` (``spcRange``) and the drawing ``spcChart`` in
``graph-profiles.ts``. Every other number is a fixed constant or the label estimate of ``rendering-labels.md`` section 2. Nothing here judges a process.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any, Mapping, Sequence

from . import parse
from . import procplot as P
from .datascene import js_number, number_label
from .proc_burndown import axis as burndown_axis
from .proc_support import round12

BLUE = '#337DB7'                     # the first colour of the chart palette
GRID, AXIS, LIMIT, PALE, FRAME = '#e2e8f0', '#64748b', '#dc2626', '#f8fafc', '#94a3b8'
MIN_SLOT, MIN_W, H1, H2, PAD1, PAD2, R = 44, 280, 240, 120, 26, 14, 4


def spc_number(value: float) -> str:
    """A displayed number: at most 4 decimals, trailing zeros removed, never ``-0``."""
    fixed = Decimal(value).quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP, context=Context(prec=400))
    return js_number(float(fixed) or 0)


def spc_caption(n: int, b: int, k: int) -> str:
    return '%d point%s, %d in the baseline, %d outside the limits' % (n, '' if n == 1 else 's', b, k)


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def spc_label(value: Any) -> str:
    return js_number(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else _clean(value)


def _written(value: Any) -> str:
    return value if isinstance(value, str) else js_number(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 'true' if value is True else 'false' if value is False else str(value)


def _issue(code: str, message: str, key: str | None, severity: str = 'warning', incomplete: bool = False) -> dict[str, Any]:
    return {'code': code, 'severity': severity, 'message': message, 'target': key, **({'incomplete': True} if incomplete else {})}


def compute(inputs: Sequence[Mapping[str, Any]], unit: Any, baseline_option: Any) -> dict[str, Any]:
    """``computeSpc``: the points with their moving ranges and flags, X-bar, MR-bar, UCL, LCL and the diagnostics."""
    issues: list[dict[str, Any]] = []
    seen: set[str] = set()
    rows = []
    for n in inputs:
        label = spc_label(n.get('label')) or _clean(n.get('title'))
        v = n.get('value')
        if label:
            low = label.lower()
            if low in seen:
                issues.append(_issue('DDN-SPC-DUPLICATE', 'Two points are labelled "%s"' % label, n['key']))
            else:
                seen.add(low)
        value, written = None, ''
        if v is None:
            issues.append(_issue('DDN-SPC-VALUE', 'This point has no value: set x_spc.value (it is not plotted)', n['key']))
        elif P.num(v) is not None:
            value = P.num(v)
        else:
            written = _written(v)
            shown = js_number(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else '"%s"' % written
            issues.append(_issue('DDN-SPC-VALUE', 'value must be a finite number, and %s is not one (the point is not plotted)' % shown, n['key'], 'error'))
        rows.append({'key': n['key'], 'label': label, 'note': _clean(n.get('note')), 'value': value, 'written': written})
    if not inputs:
        issues.append(_issue('DDN-SPC-EMPTY', 'This chart has no points: add one element for each measurement with x_spc.value', None))
    valid = sum(1 for r in rows if r['value'] is not None)
    size, usable, bad = valid, True, ''
    if baseline_option is not None:
        if isinstance(baseline_option, (int, float)) and not isinstance(baseline_option, bool) and float(baseline_option).is_integer() and 2 <= baseline_option <= valid:
            size = int(baseline_option)
        else:
            usable, bad = False, _written(baseline_option)
            shown = js_number(baseline_option) if isinstance(baseline_option, (int, float)) and not isinstance(baseline_option, bool) else '"%s"' % bad
            issues.append(_issue('DDN-SPC-BASELINE', 'spc_baseline must be a whole number from 2 to the number of valid points (%d), and %s is not one: no limits are computed' % (valid, shown), None, 'error'))
    elif valid < 2:
        usable = False
        if inputs:
            issues.append(_issue('DDN-SPC-BASELINE', 'The baseline has %d valid point%s; at least 2 are needed to compute the limits' % (valid, '' if valid == 1 else 's'), None, incomplete=True))
    previous, count = None, 0
    with_mr = []
    for r in rows:
        if r['value'] is None:
            with_mr.append({**r, 'mr': None, 'baseline': False})
            continue
        mr = None if previous is None else abs(r['value'] - previous)
        previous = r['value']
        count += 1
        with_mr.append({**r, 'mr': mr, 'baseline': usable and count <= size})
    base = [r for r in with_mr if r['baseline']]
    mrs = [r['mr'] for r in base if r['mr'] is not None]
    xbar = round12(sum(r['value'] for r in base) / len(base)) if usable and base else None
    mrbar = round12(sum(mrs) / len(mrs)) if usable and mrs else None
    have = xbar is not None and mrbar is not None
    ucl = round12(xbar + 2.66 * mrbar) if have else None
    lcl = round12(xbar - 2.66 * mrbar) if have else None
    points = [{**r, 'flagged': ucl is not None and r['value'] is not None and (round12(r['value']) > ucl or round12(r['value']) < lcl)} for r in with_mr]
    return {'unit': _clean(unit), 'points': points, 'valid': valid, 'baseline': size if usable else 0, 'flagged': sum(1 for p in points if p['flagged']),
            'xbar': xbar if have else None, 'mrbar': mrbar if have else None, 'ucl': ucl, 'lcl': lcl, 'bad_baseline': bad, 'issues': issues}


def spc_range(lowest: float, highest: float) -> tuple[float, float, float, list[float]]:
    """``spcRange``: (lo, hi, step, ticks) of the individuals chart."""
    lo, hi = (lowest, highest) if highest > lowest else (lowest - 1, highest + 1)
    exponent = math.floor(math.log10(hi - lo)) - 1
    while True:
        for m in (1, 2, 5):
            step = round12(m * 10.0 ** exponent)
            a, b = math.floor(round12(lo / step)), math.ceil(round12(hi / step))
            if b - a <= 6:
                return round12(a * step), round12(b * step), step, [round12((a + i) * step) for i in range(b - a + 1)]
        exponent += 1


def _words(text: str) -> list[str]:
    return text.split()


def _wrap(text: str, limit: float, size: float) -> list[str]:
    lines: list[str] = []
    current = ''
    for word in _words(text):
        if current and P.estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    return lines + [current] if current else lines


def _moved(prim: dict[str, Any], dx: float, dy: float) -> dict[str, Any]:
    """A note's own drawing moved to its place beside the chart: text, rectangles and ellipses move; other shapes do not."""
    if prim['kind'] == 'text':
        return {**prim, 'runs': [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in prim['runs']]}
    if prim['kind'] in ('rect', 'ellipse'):
        b = prim['bounds']
        return {**prim, 'bounds': {**b, 'x': b['x'] + dx, 'y': b['y'] + dy}}
    return prim


def _notes(view: parse.Record, document: Mapping[str, Any], records: Sequence[parse.Record], x: float, y: float) -> list[dict[str, Any]]:
    cards = P.note_cards(view, document)
    out = []
    for note in records:
        card = cards.get(note.id)
        height = (card['bounds']['height'] if card else 0) or 80
        b = {'x': x, 'y': y, 'width': 220, 'height': height}
        y += height + 20
        if card and card['primitives']:
            dx, dy = b['x'] - card['bounds']['x'], b['y'] - card['bounds']['y']
            prims = [_moved(q, dx, dy) for q in card['primitives']]
        else:
            prims = [P.box(b, '#fff7d6', '#d4b84a', 1)]
        item = P.mark(note.id, b, prims)
        item['_card'] = True
        out.append(item)
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    records = P.chosen(view, document)
    objects = [r for r in records if r.role == 'object']
    notes = [r for r in records if r.role == 'note']
    result = compute([{'key': r.id, 'title': str(r.props.get('title') or r.props.get('name') or ''), 'label': P.setting(r, 'x_spc').get('label'),
                       'value': P.setting(r, 'x_spc').get('value'), 'note': P.setting(r, 'x_spc').get('note')} for r in objects],
                     P.option(view, 'unit'), P.option(view, 'spc_baseline'))
    diagnostics.extend(result['issues'])
    owner = objects[0] if objects else (records[0] if records else None)
    if owner is None:
        return [], None
    points = result['points']
    n = len(points)
    ucl, lcl, xbar, mrbar = result['ucl'], result['lcl'], result['xbar'], result['mrbar']
    limits = ucl is not None
    values = [p['value'] for p in points if p['value'] is not None]
    mrs = [p['mr'] for p in points if p['mr'] is not None]
    if values or limits:
        lo_v, hi_v = min(values + ([lcl] if limits else [])), max(values + ([ucl] if limits else []))
    else:
        lo_v, hi_v = 0, 1
    y_lo, y_hi, _step, y_ticks = spc_range(lo_v, hi_v)
    _mstep, mr_max, mr_ticks = burndown_axis(max([0.0] + mrs + ([mrbar] if mrbar is not None else [])))
    tick_w = max([0.0] + [P.estimate(number_label(t), 10) for t in y_ticks + mr_ticks])
    axis_w = max(56, math.ceil(tick_w) + 14)
    words = [P.estimate(w, 10) for p in points for w in _words(p['label'])]
    slot_min = max(MIN_SLOT, math.ceil(max([0.0] + words)) + 8)
    line_labels = ['UCL = ' + spc_number(ucl), 'X-bar = ' + spc_number(xbar), 'LCL = ' + spc_number(lcl), 'MR-bar = ' + spc_number(mrbar)] if limits else []
    gut = math.ceil(max(P.estimate(t, 11) for t in line_labels)) + 12 if line_labels else 0
    left, top = 20.0, 64.0
    W = max(MIN_W, slot_min * n)
    slot = W / max(1, n)
    px = left + axis_w
    plot_right = px + W
    plot_top = top + 62
    plot_bottom = plot_top + H1
    y_of = lambda v: plot_bottom - PAD1 - (v - y_lo) / (y_hi - y_lo) * (H1 - 2 * PAD1)      # noqa: E731
    x_of = lambda i: px + (i + 0.5) * slot                                                   # noqa: E731
    label_lines = [_wrap(p['label'], slot - 4, 10) for p in points]
    max_lines = max([1] + [len(x) for x in label_lines])
    labels_bottom = plot_bottom + 16 + 12 * (max_lines - 1) + 3
    base_idx = [i for i, p in enumerate(points) if p['baseline']]
    bracket_y = labels_bottom + 10
    below = bracket_y + 16 if base_idx else labels_bottom
    mr_top = below + 24
    mr_plot_top = mr_top + 26
    mr_plot_bottom = mr_plot_top + H2
    y_mr = lambda v: mr_plot_bottom - PAD2 - v / mr_max * (H2 - 2 * PAD2)                    # noqa: E731
    out: list[dict[str, Any]] = []
    ink = P.INK
    plot = [P.label('Individuals', px, top + 14, 13, ink, **{'font-weight': 700})]
    for t in y_ticks:
        y = y_of(t)
        plot.append(P.path('M%s,%sH%s' % (P.n(px), P.n(y), P.n(plot_right)), 'none', GRID, 1))
        plot.append(P.label(number_label(t), px - 6, y + 4, 10, ink, **{'text-anchor': 'end'}))
    plot.append(P.path('M%s,%sV%sH%s' % (P.n(px), P.n(plot_top), P.n(plot_bottom), P.n(plot_right)), 'none', AXIS, 1.5))
    if result['unit']:
        plot.append(P.label(result['unit'], px, top + 38, 12, ink))
    if not n:
        plot.append(P.label('No points written', px + W / 2, plot_top + H1 / 2, 14, ink, **{'text-anchor': 'middle', 'opacity': 0.7}))
    out.append(P.mark('view', {'x': left, 'y': top, 'width': axis_w + W, 'height': plot_bottom - top}, plot))
    if limits:
        y_x, y_u, y_l = y_of(xbar), y_of(ucl), y_of(lcl)
        lx = plot_right + 8
        ys = [min(y_u + 4, y_x + 4 - 14), y_x + 4, max(y_l + 4, y_x + 4 + 14)]
        prims = [P.path('M%s,%sH%s' % (P.n(px), P.n(y), P.n(plot_right)), 'none', c, 1.5, '6 4') for y, c in ((y_u, LIMIT), (y_x, AXIS), (y_l, LIMIT))]
        prims += [P.label(line_labels[i], lx, ys[i], 11, ink) for i in range(3)]
        y0 = min(y_u, ys[0] - 10)
        out.append(P.mark('view', {'x': px, 'y': y0, 'width': W + gut, 'height': max(y_l, ys[2]) - y0 + 10}, prims))

    def runs(pick: str) -> list[list[int]]:
        found: list[list[int]] = []
        run: list[int] = []
        for i, p in enumerate(points):
            if p[pick] is not None:
                run.append(i)
            else:
                if run:
                    found.append(run)
                run = []
        if run:
            found.append(run)
        return found

    def joins(pick: str, y_for) -> list[dict[str, Any]]:
        return [P.path(P.points_path([(x_of(i), y_for(points[i][pick])) for i in r]), 'none', BLUE, 2.5) for r in runs(pick) if len(r) > 1]

    value_line = joins('value', y_of)
    if value_line:
        out.append(P.mark('view', {'x': px, 'y': plot_top, 'width': W, 'height': H1}, value_line))
    mr_plot = [P.label('Moving range', px, mr_top + 14, 13, ink, **{'font-weight': 700})]
    for t in mr_ticks:
        y = y_mr(t)
        mr_plot.append(P.path('M%s,%sH%s' % (P.n(px), P.n(y), P.n(plot_right)), 'none', GRID, 1))
        mr_plot.append(P.label(number_label(t), px - 6, y + 4, 10, ink, **{'text-anchor': 'end'}))
    mr_plot.append(P.path('M%s,%sV%sH%s' % (P.n(px), P.n(mr_plot_top), P.n(mr_plot_bottom), P.n(plot_right)), 'none', AXIS, 1.5))
    out.append(P.mark('view', {'x': left, 'y': mr_top, 'width': axis_w + W, 'height': mr_plot_bottom - mr_top}, mr_plot))
    if limits:
        ym = y_mr(mrbar)
        out.append(P.mark('view', {'x': px, 'y': ym - 10, 'width': W + gut, 'height': 20},
                          [P.path('M%s,%sH%s' % (P.n(px), P.n(ym), P.n(plot_right)), 'none', AXIS, 1.5, '6 4'), P.label(line_labels[3], plot_right + 8, ym + 4, 11, ink)]))
    mr_line = joins('mr', y_mr)
    if mr_line:
        out.append(P.mark('view', {'x': px, 'y': mr_plot_top, 'width': W, 'height': H2}, mr_line))
    by_key = {o.id: o for o in objects}
    for i, p in enumerate(points):
        if p['key'] not in by_key:
            continue
        x = x_of(i)
        prims: list[dict[str, Any]] = []
        if p['value'] is not None:
            y = y_of(p['value'])
            if p['flagged']:
                above = p['value'] > ucl
                prims.append(P.oval({'x': x - 9, 'y': y - 9, 'width': 18, 'height': 18}, 'none', LIMIT, 2))
                prims.append(P.label('outside', x, y - 14 if above else y + 20, 11, ink, **{'text-anchor': 'middle', 'font-weight': 600}))
            prims.append(P.oval({'x': x - R, 'y': y - R, 'width': 2 * R, 'height': 2 * R}, LIMIT if p['flagged'] else BLUE, '#ffffff', 1.5))
        for k, t in enumerate(label_lines[i]):
            prims.append(P.label(t, x, plot_bottom + 16 + 12 * k, 10, ink, **{'text-anchor': 'middle'}))
        if p['mr'] is not None:
            prims.append(P.oval({'x': x - R, 'y': y_mr(p['mr']) - R, 'width': 2 * R, 'height': 2 * R}, BLUE, '#ffffff', 1.5))
        out.append(P.mark(p['key'], {'x': px + i * slot, 'y': plot_top, 'width': slot, 'height': mr_plot_bottom - plot_top}, prims))
    if base_idx:
        x1 = x_of(base_idx[0]) - slot / 2 + 4
        x2 = x_of(base_idx[-1]) + slot / 2 - 4
        out.append(P.mark('view', {'x': x1, 'y': bracket_y - 5, 'width': x2 - x1, 'height': 24},
                          [P.path('M%s,%sV%sH%sV%s' % (P.n(x1), P.n(bracket_y - 5), P.n(bracket_y), P.n(x2), P.n(bracket_y - 5)), 'none', AXIS, 1.5),
                           P.label('baseline (%d)' % len(base_idx), (x1 + x2) / 2, bracket_y + 13, 10, ink, **{'text-anchor': 'middle'})]))
    caption = spc_caption(result['valid'], result['baseline'], result['flagged'])
    strip = {'x': left, 'y': mr_plot_bottom + 24, 'width': P.estimate(caption, 13) + 16, 'height': 28}
    out.append(P.mark('view', strip, [P.rounded(strip, PALE, FRAME, 6, 1), P.label(caption, strip['x'] + 8, strip['y'] + 19, 13, ink, **{'font-weight': 600})]))
    limit_w = axis_w + W - 8
    sections = [
        ('Notes', [t for p in points if p['note'] for t in _wrap((p['label'] + ': ' if p['label'] else '') + p['note'], limit_w, 11)]),
        ('Not plotted', [t for p in points if p['value'] is None
                         for t in _wrap('%s: %s' % (p['label'] or '(no label)', p['written'] if p['written'] else 'no value'), limit_w, 11)]
         + (['spc_baseline was not used: ' + result['bad_baseline']] if result['bad_baseline'] else [])),
    ]
    listed = [s for s in sections if s[1]]
    if listed:
        prims = []
        y = strip['y'] + 52
        for title, lines in listed:
            prims.append(P.label(title, left, y, 12, ink, **{'font-weight': 700}))
            y += 18
            for t in lines:
                prims.append(P.label(t, left, y, 11, ink))
                y += 14
            y += 8
        out.append(P.mark('view', {'x': left, 'y': strip['y'] + 38, 'width': axis_w + W, 'height': y - strip['y'] - 46}, prims))
    out.extend(_notes(view, document, notes, plot_right + gut + 24, top))
    return P.resolved(out, view), None
