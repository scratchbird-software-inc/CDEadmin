##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Burndown charts (``burndown.chart@1``, ``rendering-burndown.md``): the work remaining on each day of a sprint, from numbers the author wrote.

The axis, the days and the checks follow ``BURNDOWN-RULES.md``; every other number is a fixed constant or the label estimate of ``rendering-labels.md``
section 2. The reference code is ``burndownChart`` in ``graph-profiles.ts``. Nothing is forecast, extended or smoothed: a day with no valid ``remaining`` is a gap.
"""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import parse
from .datascene import js_number, number_label
from . import procplot as P
from .proc_support import make_issue

COLOUR = '#337DB7'                   # the first colour of the chart palette
GRID, AXIS, PALE, FRAME = '#e2e8f0', '#64748b', '#f8fafc', '#94a3b8'
SLOT, MIN_W, H, AXIS_W, PLOT_TOP, LEGEND_GAP, SAMPLE, R = 56, 280, 240, 56, 58, 16, 24, 4
UNIT_Y, NUM_SIZE = 32, 11


def _r12(value: float) -> float:
    """A number rounded to 12 significant digits, so that 0.1 + 0.2 is 0.3."""
    return float('%.12g' % value)


def _valid(value: Any) -> tuple[float | None, bool]:
    """(the number, whether it was written but is not valid): a valid number is finite and not negative; an absent value is neither drawn nor reported."""
    if value is None:
        return None, False
    number = P.num(value)
    if number is None or number < 0:
        return None, True
    return number, False


def axis(largest: float) -> tuple[float, float, list[float]]:
    """The step, the maximum and the ticks of the vertical axis (section 3)."""
    if not largest > 0:
        step = 1.0
    else:
        exponent = math.floor(math.log10(largest)) - 1
        step = 0.0
        while not step:
            for factor in (1, 2, 5):
                candidate = factor * 10.0 ** exponent
                if math.ceil(_r12(largest / candidate)) <= 5:
                    step = candidate
                    break
            exponent += 1
    steps = max(1, math.ceil(_r12(largest / step)))
    return step, _r12(step * steps), [_r12(k * step) for k in range(steps + 1)]


def _day(value: Any) -> str:
    if isinstance(value, bool) or value is None:
        return ''
    if isinstance(value, (int, float)):
        return js_number(value)
    return str(value).strip()


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    records = P.chosen(view, document)
    objects = [r for r in records if r.role == 'object']
    notes = [r for r in records if r.role == 'note']
    unit, sprint = P.trimmed(P.option(view, 'unit')), P.trimmed(P.option(view, 'sprint'))
    days = []
    labels: set[str] = set()
    for r in objects:
        x = P.setting(r, 'x_burndown')
        remaining, bad_r = _valid(x.get('remaining'))
        ideal, bad_i = _valid(x.get('ideal'))
        label = _day(x.get('day'))
        # `computeBurndown`: no label is incomplete (warning in a draft, error in a review); a repeated label a warning; a bad number an error always.
        if not label:
            diagnostics.append(make_issue('DDN-BURNDOWN-DAY', 'This element has no day label: set x_burndown.day', r.id, incomplete=True))
        elif label in labels:
            diagnostics.append(make_issue('DDN-BURNDOWN-DUPLICATE', 'Two days are labelled "%s"' % label, r.id))
        else:
            labels.add(label)
        for name, bad, raw in (('remaining', bad_r, x.get('remaining')), ('ideal', bad_i, x.get('ideal'))):
            if bad:
                diagnostics.append(make_issue('DDN-BURNDOWN-NUMBER', '%s is a number that is not negative, and %s is not one' % (name, js_number(raw) if isinstance(raw, (int, float)) and not isinstance(raw, bool) else '"%s"' % raw), r.id, error=True))
        days.append({'id': r.id, 'label': _day(x.get('day')), 'remaining': remaining, 'ideal': ideal, 'raw': x.get('remaining')})
    if not objects:
        diagnostics.append(make_issue('DDN-BURNDOWN-EMPTY', 'This chart has no days: add one element for each day with x_burndown.day and remaining', None))
    with_ideal = sum(1 for r in objects if P.setting(r, 'x_burndown').get('ideal') is not None)
    if 0 < with_ideal < len(objects):
        diagnostics.append(make_issue('DDN-BURNDOWN-IDEAL', '%d of %d days have an ideal value, so the dashed line has gaps' % (with_ideal, len(objects)), None))
    largest = max([d[k] for d in days for k in ('remaining', 'ideal') if d[k] is not None], default=0.0)
    _step, maximum, ticks = axis(largest)
    n = len(days)
    left, top = 20.0, 64.0
    W = max(MIN_W, SLOT * n)
    slot = W / max(1, n)
    px = left + AXIS_W
    plot_top = top + PLOT_TOP
    plot_bottom = plot_top + H
    plot_right = px + W
    y_of = lambda v: plot_bottom - v / maximum * H                      # noqa: E731
    x_of = lambda i: px + (i + 0.5) * slot                              # noqa: E731
    owner = objects[0] if objects else (records[0] if records else None)
    if owner is None:
        return [], None
    has_ideal = any(d['ideal'] is not None for d in days)
    words = ['Remaining', 'Ideal'] if has_ideal else ['Remaining']
    widths = [SAMPLE + 6 + P.estimate(w, 12) for w in words]
    legend_w = sum(widths) + LEGEND_GAP * (len(words) - 1)
    out: list[dict[str, Any]] = []
    plot: list[dict[str, Any]] = []
    for tick in ticks:
        y = y_of(tick)
        if tick > 0:
            plot.append(P.path('M%s,%sH%s' % (P.n(px), P.n(y), P.n(plot_right)), 'none', GRID, 1))
        plot.append(P.label(number_label(tick), px - 6, y + 4, 10, P.INK, **{'text-anchor': 'end'}))
    plot.append(P.path('M%s,%sV%sH%s' % (P.n(px), P.n(plot_top), P.n(plot_bottom), P.n(plot_right)), 'none', AXIS, 1.5))
    if unit:
        plot.append(P.label(P.cut(unit, W, 12), px, top + UNIT_Y, 12, P.INK))
    if not n:
        plot.append(P.label('No days written', px + W / 2, plot_top + H / 2, 14, P.INK, **{'text-anchor': 'middle', 'opacity': 0.7}))
    out.append(P.mark('view', {'x': left, 'y': top, 'width': AXIS_W + W, 'height': PLOT_TOP + H + 24}, plot))

    def runs(key: str) -> list[list[int]]:
        found: list[list[int]] = []
        run: list[int] = []
        for i, d in enumerate(days):
            if d[key] is not None:
                run.append(i)
            else:
                if run:
                    found.append(run)
                run = []
        if run:
            found.append(run)
        return found

    ideal_prims = []
    for run in runs('ideal'):
        if len(run) > 1:
            ideal_prims.append(P.path(P.points_path([(x_of(i), y_of(days[i]['ideal'])) for i in run]), 'none', AXIS, 2, '6 4'))
        else:
            i = run[0]
            ideal_prims.append(P.line((x_of(i) - 4, y_of(days[i]['ideal'])), (x_of(i) + 4, y_of(days[i]['ideal'])), AXIS, 2))
    series = {'x': px, 'y': plot_top, 'width': W, 'height': H}
    if ideal_prims:
        out.append(P.mark('view', series, ideal_prims))
    remaining_prims = [P.path(P.points_path([(x_of(i), y_of(days[i]['remaining'])) for i in run]), 'none', COLOUR, 2.5) for run in runs('remaining') if len(run) > 1]
    if remaining_prims:
        out.append(P.mark('view', series, remaining_prims))
    for i, d in enumerate(days):
        x = x_of(i)
        prims: list[dict[str, Any]] = []
        if d['remaining'] is not None:
            y = y_of(d['remaining'])
            prims.append(P.oval({'x': x - R, 'y': y - R, 'width': 2 * R, 'height': 2 * R}, COLOUR, '#ffffff', 1.5))
            # the number stands over its point, never further left than 4 right of the vertical axis
            number = js_number(d['remaining'])
            number_x = max(x, px + 4 + P.estimate(number, NUM_SIZE) / 2)
            prims.append(P.label(number, number_x, y - 9, NUM_SIZE, P.INK, **{'text-anchor': 'middle', 'font-weight': 600}))
        if d['label']:
            prims.append(P.label(P.cut(d['label'], slot - 4, 10), x, plot_bottom + 18, 10, P.INK, **{'text-anchor': 'middle'}))
        out.append(P.mark(d['id'], {'x': px + i * slot, 'y': plot_top, 'width': slot, 'height': H + 24}, prims))
    legend: list[dict[str, Any]] = []
    lx = plot_right - legend_w
    for i, word in enumerate(words):
        legend.append(P.line((lx, top + 12), (lx + SAMPLE, top + 12), COLOUR, 2.5) if i == 0 else P.line((lx, top + 12), (lx + SAMPLE, top + 12), AXIS, 2, '6 4'))
        legend.append(P.label(word, lx + SAMPLE + 6, top + 16, 12, P.INK))
        lx += widths[i] + LEGEND_GAP
    if sprint:
        legend.append(P.label(P.cut(sprint, max(W - legend_w - 16, 40), 14), px, top + 16, 14, P.INK, **{'font-weight': 700}))
    out.append(P.mark('view', {'x': px, 'y': top, 'width': W, 'height': 24}, legend))
    caption = '%d day%s' % (n, '' if n == 1 else 's')
    strip = {'x': left, 'y': plot_bottom + 34, 'width': P.estimate(caption, 13) + 16, 'height': 28}
    out.append(P.mark('view', strip, [P.rounded(strip, PALE, FRAME, 6, 1), P.label(caption, strip['x'] + 8, strip['y'] + 19, 13, P.INK, **{'font-weight': 600})]))
    out.extend(P.notes(view, document, notes, plot_right + 24, top))
    return P.resolved(out, view), None
