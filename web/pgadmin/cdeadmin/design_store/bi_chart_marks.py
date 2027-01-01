##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Host-side marks of the BI chart types (docs/ANALYTICS_MODULE.md 14.1, owner direction 2026-12-02: ScratchBird Studio renders SBN on the host).

The scene engine hands the browser a chart card as a list of drawing primitives (rect, path, circle, line, text) in the card body's own
coordinates, so the browser only paints what it is given: scaling, binning, quartiles, layout and arcs are all computed here.  A mark that a
reader can click carries its ``label`` and ``value``.  A type this module does not draw (bar, line, area, pie, table, metric) keeps its
existing drawing in the canvas.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

PALETTE = ('#2563eb', '#0284c7', '#0d9488', '#16a34a', '#d97706', '#dc2626', '#7c3aed', '#db2777')
INK, MUTED, GRID = '#0f172a', '#64748b', '#e2e8f0'
POSITIVE, NEGATIVE, TOTAL = '#16a34a', '#dc2626', '#475569'
MAX_ITEMS = 24

HOST_DRAWN = ('row', 'scatter', 'bubble', 'donut', 'gauge', 'progress', 'number', 'trend', 'funnel', 'histogram', 'heatmap', 'boxplot', 'treemap',
              'waterfall', 'pareto', 'combo')


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if math.isfinite(out) else None


def fmt(value: float, settings: Mapping | None = None) -> str:
    """A number as the card writes it: decimals, a prefix and a suffix, a short form (1.5k, 2M) or a percent."""
    nf = (settings or {}).get('number_format') or {}
    v = value * 100 if nf.get('percent') else value
    suffix = nf.get('suffix') or ''
    if nf.get('compact') and abs(v) >= 1000:
        for limit, tag in ((1e9, 'B'), (1e6, 'M'), (1e3, 'k')):
            if abs(v) >= limit:
                v, suffix = v / limit, tag + suffix
                break
    decimals = nf.get('decimals')
    text = f'{v:.{int(decimals)}f}' if decimals is not None else (f'{v:.0f}' if abs(v - round(v)) < 1e-9 else f'{v:.2f}'.rstrip('0').rstrip('.'))
    return f'{nf.get("prefix") or ""}{text}{"%" if nf.get("percent") else ""}{suffix}'


def _label(value: Any, i: int = 0) -> str:
    return str(value) if value not in (None, '') else f'Item {i + 1}'


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:max(1, limit - 1)] + '…'


def _text(x, y, text, *, size=11, fill=INK, anchor='start', weight=400):
    return {'kind': 'text', 'x': round(x, 2), 'y': round(y, 2), 'text': text, 'size': size, 'fill': fill, 'anchor': anchor, 'weight': weight}


def _rect(x, y, w, h, fill, *, label=None, value=None, rx=3):
    out = {'kind': 'rect', 'x': round(x, 2), 'y': round(y, 2), 'w': round(max(w, 0), 2), 'h': round(max(h, 0), 2), 'fill': fill, 'rx': rx}
    if label is not None:
        out.update(label=label, value=value)
    return out


def _line(x1, y1, x2, y2, stroke=GRID, width=1, dash=None):
    out = {'kind': 'line', 'x1': round(x1, 2), 'y1': round(y1, 2), 'x2': round(x2, 2), 'y2': round(y2, 2), 'stroke': stroke, 'width': width}
    if dash:
        out['dash'] = dash
    return out


def _path(d, *, stroke=None, fill='none', width=2, label=None, value=None, opacity=1):
    out = {'kind': 'path', 'd': d, 'stroke': stroke or 'none', 'fill': fill, 'width': width, 'opacity': opacity}
    if label is not None:
        out.update(label=label, value=value)
    return out


def _circle(cx, cy, r, fill, *, label=None, value=None, opacity=1, stroke='none'):
    out = {'kind': 'circle', 'cx': round(cx, 2), 'cy': round(cy, 2), 'r': round(max(r, 0), 2), 'fill': fill, 'opacity': opacity, 'stroke': stroke}
    if label is not None:
        out.update(label=label, value=value)
    return out


def _pairs(rows: Sequence[Sequence[Any]]) -> list[tuple[str, float]]:
    out = []
    for i, r in enumerate(rows[:MAX_ITEMS]):
        values = list(r)
        value = next((n for n in (_num(v) for v in reversed(values[1:] or values)) if n is not None), None)
        out.append((_label(values[0] if values else None, i), value if value is not None else 0.0))
    return out


def _arc(cx, cy, r_out, r_in, a0, a1):
    """An annular sector from angle a0 to a1 (radians, clockwise from 12 o'clock)."""
    def pt(r, a):
        return cx + r * math.sin(a), cy - r * math.cos(a)
    large = 1 if (a1 - a0) % (2 * math.pi) > math.pi else 0
    if a1 - a0 >= 2 * math.pi - 1e-6:
        a1 = a0 + 2 * math.pi - 1e-4
    x0, y0, x1, y1 = (*pt(r_out, a0), *pt(r_out, a1))
    if r_in <= 0:
        return f'M {cx:.1f} {cy:.1f} L {x0:.1f} {y0:.1f} A {r_out:.1f} {r_out:.1f} 0 {large} 1 {x1:.1f} {y1:.1f} Z'
    xi1, yi1, xi0, yi0 = (*pt(r_in, a1), *pt(r_in, a0))
    return (f'M {x0:.1f} {y0:.1f} A {r_out:.1f} {r_out:.1f} 0 {large} 1 {x1:.1f} {y1:.1f} L {xi1:.1f} {yi1:.1f} '
            f'A {r_in:.1f} {r_in:.1f} 0 {large} 0 {xi0:.1f} {yi0:.1f} Z')


class _Plot:
    """A plot area inside the body with a value scale from ``lo`` to ``hi``."""

    def __init__(self, w, h, lo, hi, *, left=34, bottom=26, top=10, right=8):
        self.x0, self.x1, self.y0, self.y1 = left, w - right, top, h - bottom
        self.lo, self.hi = lo, hi if hi > lo else lo + 1.0

    def y(self, v):
        return self.y1 - (v - self.lo) / (self.hi - self.lo) * (self.y1 - self.y0)

    def grid(self, settings, ticks=4):
        marks = []
        for i in range(ticks + 1):
            v = self.lo + (self.hi - self.lo) * i / ticks
            marks.append(_line(self.x0, self.y(v), self.x1, self.y(v)))
            marks.append(_text(self.x0 - 4, self.y(v) + 3, fmt(v, settings), size=9, fill=MUTED, anchor='end'))
        return marks


def _scale(values, settings, *, zero=True):
    lo, hi = min(values + ([0.0] if zero else [])), max(values + ([0.0] if zero else []))
    if _num(settings.get('y_min')) is not None:
        lo = float(settings['y_min'])
    if _num(settings.get('y_max')) is not None:
        hi = float(settings['y_max'])
    return lo, hi if hi > lo else lo + 1.0


def _colour(settings, i):
    return settings.get('color') or PALETTE[i % len(PALETTE)]


# -- the types ------------------------------------------------------------------------------------------------------------------
def _bars(items, w, h, settings, *, horizontal=False, colours=None):
    marks: list[dict] = []
    values = [v for _, v in items]
    show = settings.get('show_values', True)
    if horizontal:
        lo, hi = _scale(values, settings)
        lw = min(140, w * 0.32)
        slot = (h - 8) / max(1, len(items))
        for i, (label, v) in enumerate(items):
            frac = (v - lo) / (hi - lo)
            bw = max(2, frac * (w - lw - 56))
            y = 4 + i * slot
            marks += [_text(lw - 6, y + slot / 2 + 4, _short(label, 20), anchor='end', fill=INK),
                      _rect(lw, y + slot * 0.15, bw, slot * 0.7, (colours or [_colour(settings, i)] * len(items))[i], label=label, value=v)]
            if show:
                marks.append(_text(lw + bw + 4, y + slot / 2 + 4, fmt(v, settings), size=10, fill=MUTED))
        return marks
    plot = _Plot(w, h, *_scale(values, settings))
    marks += plot.grid(settings)
    slot = (plot.x1 - plot.x0) / max(1, len(items))
    bw = max(8, min(48, slot * 0.64))
    for i, (label, v) in enumerate(items):
        x = plot.x0 + i * slot + (slot - bw) / 2
        top, base = plot.y(max(v, 0)), plot.y(max(plot.lo, 0) if plot.lo < 0 < plot.hi else plot.lo)
        marks.append(_rect(x, min(top, plot.y(v)), bw, max(2, abs(plot.y(v) - base)), (colours or [_colour(settings, i)] * len(items))[i], label=label, value=v))
        marks.append(_text(x + bw / 2, h - 10, _short(label, 10), size=9.5, fill=MUTED, anchor='middle'))
        if show:
            marks.append(_text(x + bw / 2, min(top, plot.y(v)) - 3, fmt(v, settings), size=9.5, fill=INK, anchor='middle'))
    return marks


def _scatter(rows, w, h, settings, *, bubble=False):
    pts = [(_num(r[0]), _num(r[1]), _num(r[2]) if len(r) > 2 else None, _label(r[3] if len(r) > 3 else (r[0] if r else None), i)) for i, r in enumerate(rows[:200])]
    pts = [p for p in pts if p[0] is not None and p[1] is not None]
    if not pts:
        return [_text(w / 2, h / 2, 'No numeric points', anchor='middle', fill=MUTED)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    plot = _Plot(w, h, *_scale(ys, settings, zero=False))
    xlo, xhi = min(xs), max(xs)
    xspan = (xhi - xlo) or 1.0
    sizes = [p[2] for p in pts if p[2] is not None and p[2] >= 0]
    biggest = max(sizes) if sizes else 1.0
    marks = plot.grid(settings)
    for i, (x, y, s, label) in enumerate(pts):
        r = 4 if not bubble else 4 + 20 * math.sqrt((s or 0) / biggest) if biggest else 4
        marks.append(_circle(plot.x0 + (x - xlo) / xspan * (plot.x1 - plot.x0), plot.y(y), r, _colour(settings, 0), label=label, value=y, opacity=0.65 if bubble else 0.9))
    marks += [_text(plot.x0, h - 10, fmt(xlo, settings), size=9, fill=MUTED), _text(plot.x1, h - 10, fmt(xhi, settings), size=9, fill=MUTED, anchor='end')]
    return marks


def _donut(items, w, h, settings, inner=0.55):
    total = sum(max(v, 0) for _, v in items) or 1.0
    r = min(w * 0.5, h) / 2 - 8
    cx, cy = w * 0.32, h / 2
    marks, angle = [], 0.0
    for i, (label, v) in enumerate(items):
        sweep = max(v, 0) / total * 2 * math.pi
        if sweep > 0:
            marks.append(_path(_arc(cx, cy, r, r * inner, angle, angle + sweep), fill=_colour({}, i), label=label, value=v))
        angle += sweep
    if inner:
        marks.append(_text(cx, cy + 5, fmt(total, settings), size=15, weight=700, anchor='middle'))
    for i, (label, v) in enumerate(items[:12]):
        marks += [_rect(w * 0.62, 10 + i * 20, 10, 10, _colour({}, i), rx=2), _text(w * 0.62 + 16, 19 + i * 20, f'{_short(label, 18)} ({fmt(v, settings)})', size=10.5)]
    return marks


def _scale_max(settings, value):
    for key in ('y_max',):
        if _num(settings.get(key)) is not None and float(settings[key]) > 0:
            return float(settings[key])
    goal = settings.get('goal') or {}
    if _num(goal.get('value')) is not None and float(goal['value']) > 0:
        return float(goal['value'])
    return 100.0 if 0 <= value <= 100 else max(value, 1.0) * 1.25


def _gauge(items, w, h, settings):
    label, value = items[0] if items else ('Value', 0.0)
    top = _scale_max(settings, value)
    frac = max(0.0, min(1.0, value / top))
    r = min(w / 2 - 12, h - 40)
    cx, cy = w / 2, h - 28
    marks = [_path(_arc(cx, cy, r, r * 0.7, -math.pi / 2, math.pi / 2), fill=GRID),
             _path(_arc(cx, cy, r, r * 0.7, -math.pi / 2, -math.pi / 2 + frac * math.pi), fill=_colour(settings, 0), label=label, value=value)]
    needle = -math.pi / 2 + frac * math.pi
    marks.append(_line(cx, cy, cx + r * 0.85 * math.sin(needle), cy - r * 0.85 * math.cos(needle), INK, 2))
    marks += [_text(cx, cy + 20, fmt(value, settings), size=18, weight=700, anchor='middle'), _text(cx - r, cy + 14, fmt(0, settings), size=9, fill=MUTED, anchor='middle'),
              _text(cx + r, cy + 14, fmt(top, settings), size=9, fill=MUTED, anchor='middle')]
    goal = settings.get('goal') or {}
    if _num(goal.get('value')) is not None and top:
        ga = -math.pi / 2 + max(0, min(1, float(goal['value']) / top)) * math.pi
        marks.append(_line(cx + r * 0.66 * math.sin(ga), cy - r * 0.66 * math.cos(ga), cx + r * 1.04 * math.sin(ga), cy - r * 1.04 * math.cos(ga), '#dc2626', 2))
    return marks


def _progress(items, w, h, settings):
    marks = []
    for i, (label, value) in enumerate(items[:6]):
        top = _scale_max(settings, value)
        frac = max(0.0, min(1.0, value / top))
        y = 10 + i * 44
        marks += [_text(4, y + 12, _short(label, 40), size=11), _text(w - 4, y + 12, f'{fmt(value, settings)} / {fmt(top, settings)}', size=10.5, fill=MUTED, anchor='end'),
                  _rect(4, y + 20, w - 8, 12, GRID, rx=6), _rect(4, y + 20, max(0, (w - 8) * frac), 12, _colour(settings, i), label=label, value=value, rx=6)]
    return marks


def _number(items, w, h, settings, *, spark=False):
    if not items:
        return [_text(w / 2, h / 2, 'No data', anchor='middle', fill=MUTED)]
    label, value = items[-1] if spark else items[0]
    marks = [_text(w / 2, h * 0.5, fmt(value, settings), size=min(54, max(24, h * 0.34)), weight=800, fill=_colour(settings, 0), anchor='middle'),
             _text(w / 2, h * 0.5 + 22, _short(label, 40), size=11, fill=MUTED, anchor='middle')]
    if spark and len(items) > 1:
        prev = items[-2][1]
        change = value - prev
        pct = f' ({fmt(change / prev, {"number_format": {"percent": True, "decimals": 1}})})' if prev else ''
        marks.append(_text(w / 2, h * 0.5 + 40, f'{"▲" if change > 0 else "▼" if change < 0 else "■"} {fmt(abs(change), settings)}{pct} vs {_short(items[-2][0], 20)}', size=11,
                           fill=POSITIVE if change > 0 else NEGATIVE if change < 0 else MUTED, anchor='middle'))
        values = [v for _, v in items]
        lo, hi = min(values), max(values)
        span = (hi - lo) or 1.0
        pts = [(12 + i * (w - 24) / (len(values) - 1), h - 14 - (v - lo) / span * (h * 0.22)) for i, v in enumerate(values)]
        marks.append(_path('M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts), stroke=_colour(settings, 0), width=1.8))
    return marks


def _funnel(items, w, h, settings):
    items = items[:12]
    top = max([v for _, v in items] + [1.0])
    slot = (h - 6) / max(1, len(items))
    marks = []
    for i, (label, v) in enumerate(items):
        nxt = items[i + 1][1] if i + 1 < len(items) else v
        w0, w1 = max(2, v / top * (w - 20)), max(2, nxt / top * (w - 20))
        y0, y1 = 3 + i * slot, 3 + (i + 1) * slot - 3
        pts = [(w / 2 - w0 / 2, y0), (w / 2 + w0 / 2, y0), (w / 2 + w1 / 2, y1), (w / 2 - w1 / 2, y1)]
        marks.append(_path('M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts) + ' Z', fill=_colour({}, i), label=label, value=v, opacity=0.9))
        marks.append(_text(w / 2, (y0 + y1) / 2 + 4, f'{_short(label, 22)}: {fmt(v, settings)}', size=10.5, fill='#ffffff', anchor='middle', weight=600))
    return marks


def _histogram(rows, w, h, settings):
    samples = [n for n in (_num(r[-1]) for r in rows) if n is not None]
    if not samples:
        return [_text(w / 2, h / 2, 'No numeric values', anchor='middle', fill=MUTED)]
    bins = int(settings.get('bins') or settings.get('bin_count') or max(5, min(20, round(math.sqrt(len(samples))))))
    lo, hi = min(samples), max(samples)
    step = (hi - lo) / bins or 1.0
    counts = [0] * bins
    for s in samples:
        counts[min(bins - 1, int((s - lo) / step))] += 1
    plot = _Plot(w, h, 0.0, float(max(counts)))
    marks = plot.grid({})
    slot = (plot.x1 - plot.x0) / bins
    for i, c in enumerate(counts):
        label = f'{fmt(lo + i * step, settings)} to {fmt(lo + (i + 1) * step, settings)}'
        marks.append(_rect(plot.x0 + i * slot + 1, plot.y(c), slot - 2, plot.y(0) - plot.y(c), _colour(settings, 0), label=label, value=c, rx=1))
    marks += [_text(plot.x0, h - 10, fmt(lo, settings), size=9, fill=MUTED), _text(plot.x1, h - 10, fmt(hi, settings), size=9, fill=MUTED, anchor='end')]
    return marks


def _heatmap(rows, w, h, settings):
    cells = [(_label(r[0], i), _label(r[1] if len(r) > 2 else '', i), _num(r[-1])) for i, r in enumerate(rows[:400])]
    xs = list(dict.fromkeys(c[0] for c in cells))[:24]
    ys = list(dict.fromkeys(c[1] for c in cells))[:16]
    values = [c[2] for c in cells if c[2] is not None]
    if not values:
        return [_text(w / 2, h / 2, 'No numeric values', anchor='middle', fill=MUTED)]
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    left, bottom = (90 if len(ys) > 1 or ys[0] else 8), 24
    cw, ch = (w - left - 6) / max(1, len(xs)), (h - bottom - 6) / max(1, len(ys))
    marks = []
    for label, x, y, v in [(f'{c[0]} / {c[1]}'.strip(' /'), c[0], c[1], c[2]) for c in cells]:
        if v is None or x not in xs or y not in ys:
            continue
        t = (v - lo) / span
        shade = f'rgb({int(219 - 188 * t)},{int(234 - 135 * t)},{int(254 - 80 * t)})'
        marks.append(_rect(left + xs.index(x) * cw + 1, 3 + ys.index(y) * ch + 1, cw - 2, ch - 2, shade, label=label, value=v, rx=2))
    marks += [_text(left + i * cw + cw / 2, h - 8, _short(x, 8), size=9, fill=MUTED, anchor='middle') for i, x in enumerate(xs)]
    marks += [_text(left - 6, 3 + i * ch + ch / 2 + 3, _short(y, 14), size=9.5, fill=MUTED, anchor='end') for i, y in enumerate(ys) if y]
    return marks


def _quartile(sorted_values, q):
    """Linear (R-7) quantile of a sorted list."""
    pos = (len(sorted_values) - 1) * q
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def box_summary(values: Sequence[float]) -> dict:
    """Quartiles (R-7), Tukey 1.5 x IQR whiskers and the outliers of a sample."""
    s = sorted(values)
    q1, med, q3 = _quartile(s, .25), _quartile(s, .5), _quartile(s, .75)
    iqr = q3 - q1
    inside = [v for v in s if q1 - 1.5 * iqr <= v <= q3 + 1.5 * iqr]
    return {'q1': q1, 'median': med, 'q3': q3, 'low': min(inside), 'high': max(inside), 'outliers': [v for v in s if v not in inside]}


def _boxplot(rows, w, h, settings):
    groups: dict[str, list[float]] = {}
    for i, r in enumerate(rows):
        v = _num(r[-1])
        if v is not None:
            groups.setdefault(_label(r[0] if len(r) > 1 else 'All', i), []).append(v)
    groups = dict(list(groups.items())[:40])
    if not groups:
        return [_text(w / 2, h / 2, 'No numeric values', anchor='middle', fill=MUTED)]
    boxes = {k: box_summary(v) for k, v in groups.items() if v}
    every = [x for b in boxes.values() for x in (b['low'], b['high'], *b['outliers'])]
    plot = _Plot(w, h, *_scale(every, settings, zero=False))
    marks = plot.grid(settings)
    slot = (plot.x1 - plot.x0) / max(1, len(boxes))
    bw = max(8, min(46, slot * 0.5))
    for i, (label, b) in enumerate(boxes.items()):
        cx = plot.x0 + i * slot + slot / 2
        c = _colour(settings, i)
        marks += [_line(cx, plot.y(b['low']), cx, plot.y(b['high']), MUTED, 1.2),
                  _rect(cx - bw / 2, plot.y(b['q3']), bw, max(2, plot.y(b['q1']) - plot.y(b['q3'])), c, label=label, value=b['median'], rx=2),
                  _line(cx - bw / 2, plot.y(b['median']), cx + bw / 2, plot.y(b['median']), '#ffffff', 2),
                  _text(cx, h - 10, _short(label, 10), size=9.5, fill=MUTED, anchor='middle')]
        marks += [_circle(cx, plot.y(o), 3, c, label=label, value=o, opacity=0.8) for o in b['outliers'][:30]]
    return marks


def _treemap(items, w, h, settings):
    items = sorted([(l, v) for l, v in items if v > 0], key=lambda p: -p[1])
    if not items:
        return [_text(w / 2, h / 2, 'No positive values', anchor='middle', fill=MUTED)]
    marks: list[dict] = []

    def lay(rest, x, y, ww, hh, horizontal, depth=0):
        if not rest:
            return
        if len(rest) == 1 or ww < 4 or hh < 4:
            for k, (label, v) in enumerate(rest):
                marks.append(_rect(x + 1, y + 1, ww - 2, hh - 2, _colour({}, len(marks) + k), label=label, value=v, rx=2))
                marks.append(_text(x + 6, y + 15, _short(f'{label} {fmt(v, settings)}', max(6, int(ww / 6.5))), size=10.5, fill='#ffffff', weight=600))
            return
        total = sum(v for _, v in rest)
        first = rest[0]
        share = first[1] / total
        if horizontal:
            fw = ww * share
            lay([first], x, y, fw, hh, not horizontal)
            lay(rest[1:], x + fw, y, ww - fw, hh, not horizontal)
        else:
            fh = hh * share
            lay([first], x, y, ww, fh, not horizontal)
            lay(rest[1:], x, y + fh, ww, hh - fh, not horizontal)
    lay(items[:MAX_ITEMS], 2, 2, w - 4, h - 4, w >= h)
    return marks


def _waterfall(rows, w, h, settings):
    steps, running = [], 0.0
    for i, r in enumerate(rows[:MAX_ITEMS]):
        label = _label(r[0], i)
        value = next((n for n in (_num(v) for v in reversed(r[1:])) if n is not None), 0.0)
        kind = next((str(v).lower() for v in r[1:] if isinstance(v, str) and str(v).lower() in ('delta', 'subtotal', 'total')), 'delta')
        if kind in ('total', 'subtotal'):
            steps.append((label, 0.0, running, running, True))
        else:
            steps.append((label, running, running + value, value, False))
            running += value
    levels = [x for s in steps for x in (s[1], s[2])] or [0.0]
    plot = _Plot(w, h, *_scale(levels, settings))
    marks = plot.grid(settings)
    slot = (plot.x1 - plot.x0) / max(1, len(steps))
    bw = max(8, min(48, slot * 0.64))
    for i, (label, a, b, delta, total) in enumerate(steps):
        x = plot.x0 + i * slot + (slot - bw) / 2
        colour = TOTAL if total else POSITIVE if delta >= 0 else NEGATIVE
        marks.append(_rect(x, min(plot.y(a), plot.y(b)), bw, max(2, abs(plot.y(a) - plot.y(b))), colour, label=label, value=b if total else delta))
        marks.append(_text(x + bw / 2, h - 10, _short(label, 10), size=9.5, fill=MUTED, anchor='middle'))
        if settings.get('show_values', True):
            marks.append(_text(x + bw / 2, min(plot.y(a), plot.y(b)) - 3, fmt(b if total else delta, settings), size=9.5, anchor='middle'))
        if i + 1 < len(steps):
            marks.append(_line(x + bw, plot.y(b), x + slot, plot.y(b), MUTED, 1, '3 3'))
    return marks


def _pareto(items, w, h, settings):
    items = sorted([(l, max(v, 0.0)) for l, v in items], key=lambda p: -p[1])
    total = sum(v for _, v in items) or 1.0
    plot = _Plot(w, h, 0.0, max(v for _, v in items) if items else 1.0, right=34)
    marks = plot.grid(settings)
    slot = (plot.x1 - plot.x0) / max(1, len(items))
    bw = max(8, min(48, slot * 0.64))
    running, pts = 0.0, []
    for i, (label, v) in enumerate(items):
        x = plot.x0 + i * slot + (slot - bw) / 2
        marks += [_rect(x, plot.y(v), bw, plot.y(0) - plot.y(v), _colour(settings, 0), label=label, value=v), _text(x + bw / 2, h - 10, _short(label, 10), size=9.5, fill=MUTED, anchor='middle')]
        running += v
        pts.append((x + bw / 2, plot.y1 - running / total * (plot.y1 - plot.y0)))
    if pts:
        marks.append(_path('M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts), stroke='#d97706', width=2))
        marks += [_circle(x, y, 3, '#d97706') for x, y in pts]
    marks += [_text(plot.x1 + 4, plot.y1 - f * (plot.y1 - plot.y0) + 3, f'{int(f * 100)}%', size=9, fill='#b45309') for f in (0, .5, 1)]
    return marks


def _combo(rows, w, h, settings):
    cols = max((len(r) for r in rows), default=2)
    series = [[(_label(r[0], i), _num(r[c]) if c < len(r) else None) for i, r in enumerate(rows[:MAX_ITEMS])] for c in range(1, min(cols, 5))]
    layers = [str(l.get('mark') or '') for l in (settings.get('layers') or []) if isinstance(l, Mapping)]
    marks_of = [layers[i] if i < len(layers) and layers[i] in ('bar', 'line', 'area', 'point') else ('bar' if i == 0 else 'line') for i in range(len(series))]
    values = [v for s in series for _, v in s if v is not None]
    if not values:
        return [_text(w / 2, h / 2, 'No numeric values', anchor='middle', fill=MUTED)]
    plot = _Plot(w, h, *_scale(values, settings))
    marks = plot.grid(settings)
    n = len(rows[:MAX_ITEMS])
    slot = (plot.x1 - plot.x0) / max(1, n)
    bar_layers = [i for i, m in enumerate(marks_of) if m == 'bar']
    bw = max(6, min(40, slot * 0.7 / max(1, len(bar_layers))))
    for i, (label, _) in enumerate(series[0]):
        marks.append(_text(plot.x0 + i * slot + slot / 2, h - 10, _short(label, 10), size=9.5, fill=MUTED, anchor='middle'))
    for s, (kind, data) in enumerate(zip(marks_of, series)):
        colour = _colour({}, s)
        centres = [(plot.x0 + i * slot + slot / 2, v) for i, (_, v) in enumerate(data)]
        if kind == 'bar':
            slot_i = bar_layers.index(s)
            for i, (cx, v) in enumerate(centres):
                if v is not None:
                    x = cx - bw * len(bar_layers) / 2 + slot_i * bw
                    marks.append(_rect(x, min(plot.y(v), plot.y(0)), bw - 1, max(2, abs(plot.y(v) - plot.y(0))), colour, label=data[i][0], value=v, rx=2))
        else:
            pts = [(cx, plot.y(v)) for cx, v in centres if v is not None]
            if len(pts) > 1 and kind in ('line', 'area'):
                d = 'M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts)
                if kind == 'area':
                    marks.append(_path(d + f' L {pts[-1][0]:.1f} {plot.y(0):.1f} L {pts[0][0]:.1f} {plot.y(0):.1f} Z', fill=colour, opacity=0.18))
                marks.append(_path(d, stroke=colour, width=2))
            marks += [_circle(cx, plot.y(v), 3.2, colour, label=data[i][0], value=v) for i, (cx, v) in enumerate(centres) if v is not None]
    return marks


def compute_marks(chart_type: str, rows: Sequence[Sequence[Any]], settings: Mapping | None, body_w: float, body_h: float) -> list[dict] | None:
    """The marks of a chart card body, or None when the canvas draws this type itself."""
    if chart_type not in HOST_DRAWN:
        return None
    settings = dict(settings or {})
    rows = [list(r) if isinstance(r, (list, tuple)) else [r] for r in (rows or [])]
    w, h = max(120.0, float(body_w)), max(56.0, float(body_h))
    if not rows:
        return [_text(w / 2, h / 2, 'No data', anchor='middle', fill=MUTED)]
    items = _pairs(rows)
    if chart_type == 'row':
        return _bars(items, w, h, settings, horizontal=True)
    if chart_type == 'scatter':
        return _scatter(rows, w, h, settings)
    if chart_type == 'bubble':
        return _scatter(rows, w, h, settings, bubble=True)
    if chart_type == 'donut':
        return _donut(items, w, h, settings)
    if chart_type == 'gauge':
        return _gauge(items, w, h, settings)
    if chart_type == 'progress':
        return _progress(items, w, h, settings)
    if chart_type == 'number':
        return _number(items, w, h, settings)
    if chart_type == 'trend':
        return _number(items, w, h, settings, spark=True)
    if chart_type == 'funnel':
        return _funnel(items, w, h, settings)
    if chart_type == 'histogram':
        return _histogram(rows, w, h, settings)
    if chart_type == 'heatmap':
        return _heatmap(rows, w, h, settings)
    if chart_type == 'boxplot':
        return _boxplot(rows, w, h, settings)
    if chart_type == 'treemap':
        return _treemap(items, w, h, settings)
    if chart_type == 'waterfall':
        return _waterfall(rows, w, h, settings)
    if chart_type == 'pareto':
        return _pareto(items, w, h, settings)
    return _combo(rows, w, h, settings)
