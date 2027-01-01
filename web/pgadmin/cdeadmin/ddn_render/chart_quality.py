"""The retained quality transforms (histogram, pareto, waterfall) of chart.quality@1.

ScratchBird Studio's own implementation of the transforms the DDN reference tool draws from raw measurements and an explicit, bounded transform."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import datascene as ds
from .chart_samples import list_of, is_number, js_number, js_text, number_or, string_or
from .datascene import COLORS, Datum, box, ellipse, extent, finite, interpolate, label, number_label, path, points_path, scale, unique, value_at


def _sum(values: Sequence[float]) -> float:
    """A plain left-to-right sum, as the reference tool adds."""
    result = 0.0
    for value in values:
        result += value
    return result


@dataclass
class QualityBin:
    low: float
    high: float
    count: int = 0
    indices: list[int] = field(default_factory=list)
    value: float = 0.0


def boundary_histogram(values: Sequence[float], boundaries: Sequence[Any], normalization: str = 'count', outside: str = 'error') -> list[QualityBin]:
    if len(boundaries) < 2 or len(boundaries) > 101 or any(not finite(b) or (i > 0 and b <= boundaries[i - 1]) for i, b in enumerate(boundaries)):
        raise ValueError('Histogram needs 2..101 finite, strictly increasing bin boundaries.')
    if not values or any(not finite(v) for v in values):
        raise ValueError('Histogram needs finite measured values.')
    bins = [QualityBin(low, boundaries[i + 1]) for i, low in enumerate(boundaries[:-1])]
    selected = 0
    for index, raw in enumerate(values):
        value = raw
        if value < boundaries[0] or value > boundaries[-1]:
            if outside == 'error':
                raise ValueError('A sample is outside the declared histogram boundaries.')
            if outside == 'drop':
                continue
            if outside != 'clip':
                raise ValueError('Unknown histogram outside policy.')
            value = max(boundaries[0], min(boundaries[-1], value))
        position = len(bins) - 1 if value == boundaries[-1] else next(i for i, b in enumerate(bins) if b.low <= value < b.high)
        bins[position].count += 1
        bins[position].indices.append(index)
        selected += 1
    if not selected:
        raise ValueError('Histogram boundaries excluded every sample.')
    if normalization not in ('count', 'probability', 'density'):
        raise ValueError('Unknown histogram normalization.')
    for b in bins:
        b.value = float(b.count) if normalization == 'count' else b.count / selected if normalization == 'probability' else b.count / selected / (b.high - b.low)
    return bins


@dataclass
class ParetoValue:
    label: str
    value: float = 0.0
    indices: list[int] = field(default_factory=list)
    cumulative: float = 0.0
    cumulative_indices: list[int] = field(default_factory=list)


def pareto_plan(values: Sequence[tuple[str, float]]) -> list[ParetoValue]:
    if not values or any(not finite(v) or v < 0 for _, v in values):
        raise ValueError('Pareto requires nonnegative finite category measurements.')
    grouped: dict[str, ParetoValue] = {}
    for index, (name, value) in enumerate(values):
        item = grouped.setdefault(name, ParetoValue(name))
        item.value += value
        item.indices.append(index)
    result = sorted(grouped.values(), key=lambda v: (-v.value, v.indices[0]))
    whole = _sum([v.value for v in result])
    if not finite(whole) or not whole > 0:
        raise ValueError('Pareto needs a finite positive total.')
    running = 0.0
    seen: list[int] = []
    for item in result:
        running += item.value
        seen.extend(item.indices)
        item.cumulative = running / whole * 100
        item.cumulative_indices = list(seen)
    result[-1].cumulative = 100.0
    return result


@dataclass
class WaterfallStep:
    kind: str
    start: float
    end: float
    value: float
    index: int
    indices: list[int]


def waterfall_plan(values: Sequence[float], steps: Sequence[Any], baseline: float = 0) -> list[WaterfallStep]:
    if not finite(baseline) or len(values) != len(steps) or not values or any(not finite(v) for v in values):
        raise ValueError('Waterfall requires finite measurements, matching step values and a finite baseline.')
    running = baseline
    seen: list[int] = []
    out = []
    for index, value in enumerate(values):
        kind = steps[index]
        if kind not in ('delta', 'subtotal', 'total') or not isinstance(kind, str):
            raise ValueError('Waterfall step values are delta, subtotal or total.')
        before = running
        if kind == 'delta':
            running += value
        elif abs(value - running) > 1e-10 * max(1, abs(value), abs(running)):
            raise ValueError('Waterfall subtotal/total differs from the running total.')
        if not finite(running):
            raise ValueError('Waterfall running total exceeds the finite numeric range.')
        seen.append(index)
        out.append(WaterfallStep(kind, before if kind == 'delta' else 0.0, running, value, index, list(seen)))
    return out


def draw_quality(scene: Any, mark: str, transform: str, data: Sequence[Datum]) -> None:
    options = scene.settings
    for key in ('series', 'layers', 'arrangement', 'aggregate'):
        if key in options:
            scene.issue('The %s transform does not admit an authored %s option.' % (transform, key))
    if mark != 'bar':
        scene.issue('%s requires the bar mark.' % transform)
    y_key, x_key, step_key = string_or(options.get('y')), string_or(options.get('x')), string_or(options.get('step'))
    if not y_key or (transform != 'histogram' and not x_key):
        scene.issue('Choose the required raw measurement and category bindings.')
    if transform != 'histogram' and string_or(options.get('x_type'), 'category') != 'category':
        scene.issue('This quality transform requires categorical x.')
    if list_of(options.get('bins')) is not None and ('step' in options or ('bin_count' in options and options['bin_count'] != 'auto')):
        scene.issue('Explicit boundaries cannot also declare a bin step/count.')
    if transform == 'waterfall' and not step_key:
        scene.issue('Waterfall requires a step field binding.')
    rows = [d for d in data if not (options.get('missing') == 'skip' and (value_at(d.values, y_key) is None or (transform != 'histogram' and value_at(d.values, x_key) is None)))]
    for datum in rows:
        if not finite(value_at(datum.values, y_key)):
            scene.issue('Quality measurements must be finite numbers; numeric strings are not coerced.')
        category = value_at(datum.values, x_key)
        if transform != 'histogram' and not isinstance(category, str) and not finite(category):
            scene.issue('Quality category labels must be present scalar values.')
        if options.get('unit') and datum.values.get('unit') is not None and datum.values.get('unit') != options.get('unit'):
            scene.issue('Record unit differs from the declared chart unit.')
    if not rows:
        scene.issue('The quality transform needs at least one measured record.')
    if scene.unavailable:
        return
    b = scene.bounds
    plot = {'x': b['x'] + 64, 'y': b['y'] + 50, 'width': max(80.0, number_or(options.get('width'), b['width']) - 96), 'height': max(80.0, number_or(options.get('height'), b['height']) - 122)}

    def axes(domain: Sequence[float], categories: Sequence[str] | None = None, x_domain: Sequence[float] | None = None) -> None:
        prims = [label(string_or(options.get('unit'), ds.binding_title(y_key)), plot['x'], plot['y'] - 12, 11),
                 path('M%s,%sV%sH%s' % (ds._n(plot['x']), ds._n(plot['y']), ds._n(plot['y'] + plot['height']), ds._n(plot['x'] + plot['width'])))]
        for i in range(6):
            y = plot['y'] + plot['height'] * (1 - i / 5)
            prims.append(path('M%s,%sH%s' % (ds._n(plot['x']), ds._n(y), ds._n(plot['x'] + plot['width'])), '#e2e8f0', **{'stroke-width': 1}))
            prims.append(label(number_label(interpolate(domain[0], domain[1], i / 5)), plot['x'] - 6, y + 4, 10, **{'text-anchor': 'end'}))
            if x_domain is not None:
                prims.append(label(number_label(interpolate(x_domain[0], x_domain[1], i / 5)), plot['x'] + i * plot['width'] / 5, plot['y'] + plot['height'] + 18, 10, **{'text-anchor': 'middle'}))
        if domain[0] < 0 < domain[1]:
            zero = plot['y'] + plot['height'] * (1 - (0 - domain[0]) / (domain[1] - domain[0]))
            prims.append(path('M%s,%sH%s' % (ds._n(plot['x']), ds._n(zero), ds._n(plot['x'] + plot['width']))))
        for i, category in enumerate(categories or []):
            prims.append(label(category, plot['x'] + (i + 0.5) * plot['width'] / len(categories), plot['y'] + plot['height'] + 18, 10, **{'text-anchor': 'middle'}))
        scene.add('%s axes' % transform, plot, prims)

    def contributing(indices: Sequence[int]) -> list[str]:
        return [c for index in indices for c in rows[index].contributors]

    base = plot['y'] + plot['height']
    try:
        if transform == 'histogram':
            values = [value_at(d.values, y_key) for d in rows]
            normalize = options.get('normalize')
            normalization = 'probability' if normalize is True else 'count' if normalize is False else string_or(normalize, 'count')
            boundaries = list_of(options.get('bins'))
            if boundaries is None:
                raise ValueError('Histogram transform requires explicit bin boundaries.')
            bins = boundary_histogram(values, boundaries, normalization, string_or(options.get('outside'), 'error'))
            xd = (bins[0].low, bins[-1].high)
            yd = extent([v.value for v in bins], True)
            xs = scale(xd, [plot['x'], plot['x'] + plot['width']])
            ys = scale(yd, [base, plot['y']])
            axes(yd, None, xd)
            for v in bins:
                width = xs(v.high) - xs(v.low)
                bounds = {'x': xs(v.low), 'y': ys(v.value), 'width': width * 0.96, 'height': base - ys(v.value)}
                scene.add('%s–%s: %s' % (js_number(v.low), js_number(v.high), js_number(v.value)), bounds, [box(bounds, COLORS[0], 'none')],
                          rows[v.indices[0]].source if v.indices else 'view', contributing(v.indices),
                          '%d measurements; %s; final upper boundary included' % (v.count, normalization))
        elif transform == 'pareto':
            values = pareto_plan([(js_text(value_at(d.values, x_key)), value_at(d.values, y_key)) for d in rows])
            yd = extent([v.value for v in values], True)
            ys = scale(yd, [base, plot['y']])
            band = plot['width'] / len(values)
            percent = scale([0, 100], [base, plot['y']])
            axes(yd, [v.label for v in values])
            line: list[tuple[float, float]] = []
            for index, v in enumerate(values):
                x = plot['x'] + (index + 0.5) * band
                bounds = {'x': x - band * 0.4, 'y': ys(v.value), 'width': band * 0.8, 'height': base - ys(v.value)}
                scene.add('%s: %s' % (v.label, js_number(v.value)), bounds, [box(bounds, COLORS[0], 'none')], rows[v.indices[0]].source, contributing(v.indices))
                y = percent(v.cumulative)
                line.append((x, y))
                scene.add('Cumulative %s%%' % number_label(v.cumulative), {'x': x - 4, 'y': y - 4, 'width': 8, 'height': 8}, [ellipse(x, y, 4, '#dc2626')],
                          rows[v.indices[0]].source, contributing(v.cumulative_indices), 'Cumulative percentage of supplied measurements; prefix contributors retained.')
            scene.add('Pareto cumulative percentage', plot, [path(points_path(line), '#dc2626'), *[label('%d%%' % v, plot['x'] + plot['width'] + 6, percent(v) + 4, 10) for v in (0, 25, 50, 75, 100)]],
                      rows[0].source, [c for r in rows for c in r.contributors])
        elif transform == 'waterfall':
            categories = [js_text(value_at(d.values, x_key)) for d in rows]
            if len(unique(categories)) != len(categories):
                raise ValueError('Waterfall requires distinct ordered stage labels.')
            baseline = options.get('baseline')
            values = waterfall_plan([value_at(d.values, y_key) for d in rows], [value_at(d.values, step_key) for d in rows], baseline if finite(baseline) else 0)
            yd = extent([v for s in values for v in (s.start, s.end)], True)
            ys = scale(yd, [base, plot['y']])
            band = plot['width'] / len(values)
            axes(yd, categories)
            for index, s in enumerate(values):
                x = plot['x'] + (index + 0.5) * band
                bounds = {'x': x - band * 0.4, 'y': ys(max(s.start, s.end)), 'width': band * 0.8, 'height': max(1.0, abs(ys(s.start) - ys(s.end)))}
                color = COLORS[3] if s.kind == 'total' else COLORS[0] if s.kind == 'subtotal' else COLORS[1] if s.value >= 0 else COLORS[2]
                prims = [box(bounds, color, 'none')]
                if index < len(values) - 1:
                    prims.append(path('M%s,%sH%s' % (ds._n(x + band * 0.4), ds._n(ys(s.end)), ds._n(x + band * 0.6)), '#64748b', 'none', **{'stroke-dasharray': '3 2'}))
                scene.add('%s: %s %s' % (categories[index], s.kind, js_number(s.value)), bounds, prims, rows[index].source, contributing(s.indices),
                          'From %s to %s; totals are not additional deltas.' % (js_number(s.start), js_number(s.end)))
        scene.caption('Explicit bins; left inclusive, right exclusive except final upper boundary; ' + string_or(options.get('normalize'), 'count') if transform == 'histogram'
                      else 'Descending measurements; line shows cumulative percentage.' if transform == 'pareto'
                      else 'Running totals; deltas change the total, subtotals and totals summarize it.')
    except ValueError as error:
        scene.issue(str(error))
