"""The sample marks (histogram, density, qq, quantiledot) of the chart profiles.

ScratchBird Studio's own implementation of the behaviour SBN's reference tool shows for raw-sample charts: ``points`` carry one observation each
(``x``), ``plot`` is the plot rectangle, ``axes`` draws the shared axes and every mark adds its items through ``scene.add`` in the reference order."""
from __future__ import annotations

import math
from decimal import Decimal
from typing import Any, Callable, Mapping

from . import datascene as ds
from . import statistics as stats
from .datascene import COLORS, box, ellipse, extent, finite, interpolate, js_number, label, number_label, path, points_path, scale


def js_text(value: Any) -> str:
    """JavaScript's ``String(value)`` for the scalars a record holds."""
    if value is None:
        return 'null'
    if isinstance(value, str):
        return value
    if isinstance(value, (bool, int, float)):
        return js_number(value)
    return str(value)


def list_of(value: Any) -> list[Any] | None:
    """The array a property holds: a list, or what the SBN reader makes of repeated ``item`` lines (``{'items': [...]}``); otherwise ``None``."""
    if isinstance(value, list):
        return value
    if isinstance(value, Mapping) and isinstance(value.get('items'), list) and set(value) <= {'items', 'value'}:
        return value['items']
    return None


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def number_or(value: Any, fallback: float = 0) -> Any:
    return value if finite(value) else fallback


def string_or(value: Any, fallback: str = '') -> str:
    return value if isinstance(value, str) else fallback


def normalization_name(value: Any) -> str:
    """The normalization of a histogram as a name: true and false are the probability and the count."""
    return 'probability' if value is True else 'count' if value is False else string_or(value, 'count')


def draw_samples(scene: Any, points: list[Any], mark: str, plot: Mapping[str, float], axes: Callable[..., None], add_point: Callable[..., None]) -> None:
    samples = [float(p.x) for p in points]
    if len(points) < 2:
        scene.issue('%s requires at least two observations.' % mark)
        return
    if mark == 'histogram':
        _histogram(scene, points, samples, plot, axes)
    elif mark == 'density':
        _density(scene, points, samples, plot, axes)
    elif mark == 'qq':
        _qq(scene, points, samples, plot, axes)
    else:
        _quantile_dots(scene, points, samples, plot)


def _histogram(scene: Any, points: list[Any], samples: list[float], plot: Mapping[str, float], axes: Callable[..., None]) -> None:
    settings = scene.settings
    declared = settings.get('bins')
    boundaries = list_of(declared)
    descriptor = declared if isinstance(declared, Mapping) and boundaries is None else {}
    bin_count = settings.get('bin_count')
    if is_number(declared):
        count: Any = declared
    elif is_number(descriptor.get('count')):
        count = descriptor['count']
    elif bin_count == 'auto' or bin_count is None:
        count = None
    else:
        count = number_or(bin_count)
    if boundaries is not None:
        scene.issue('Direct histogram uses equal-width bins; explicit boundaries belong to the histogram transform.')
        return
    if declared is not None and bin_count is not None and bin_count != 'auto' and not (is_number(count) and is_number(bin_count) and count == bin_count):
        scene.issue('Explicit bins and bin_count disagree.')
        return
    if is_number(count) and float(count).is_integer():
        count = int(count)
    normalize = settings.get('normalize')
    step = settings['step'] if finite(settings.get('step')) else descriptor.get('step') if finite(descriptor.get('step')) else None
    try:
        bins = stats.histogram_plan(samples, count=count, minimum=descriptor['min'] if finite(descriptor.get('min')) else None,
                                    maximum=descriptor['max'] if finite(descriptor.get('max')) else None, step=step,
                                    outside=string_or(settings.get('outside'), 'error'),
                                    normalize=normalize if isinstance(normalize, bool) else string_or(normalize, 'count'))
    except ValueError as error:
        scene.issue(str(error))
        return
    xd = (bins[0].low, bins[-1].high)
    yd = extent([b.value for b in bins], True)
    xs = scale(xd, [plot['x'], plot['x'] + plot['width']])
    ys = scale(yd, [plot['y'] + plot['height'], plot['y']])
    axes(xd, yd)
    shown = normalization_name(normalize)
    for b in bins:
        span = xs(b.high) - xs(b.low)
        bounds = {'x': xs(b.low), 'y': ys(b.value), 'width': max(0.1, span - min(1.0, span * 0.1)), 'height': plot['y'] + plot['height'] - ys(b.value)}
        members = [points[i].datum for i in b.indices]
        scene.add('%s–%s: %s' % (number_label(b.low), number_label(b.high), number_label(b.value)), bounds, [box(bounds, COLORS[0], 'none')],
                  members[0].source if members else 'view', [c for d in members for c in d.contributors],
                  '%d contributing observations; normalization %s' % (b.count, shown))
    scene.caption('n=%d; %d equal-width bins; left inclusive, right exclusive except final bin; %s.' % (sum(b.count for b in bins), len(bins), shown))


def _density(scene: Any, points: list[Any], samples: list[float], plot: Mapping[str, float], axes: Callable[..., None]) -> None:
    try:
        bandwidth, curve = stats.kernel_density(samples)
    except ValueError as error:
        scene.issue(str(error), 'SBN-PJ132')
        return
    xd = extent([p[0] for p in curve])
    yd = extent([p[1] for p in curve], True)
    xs = scale(xd, [plot['x'], plot['x'] + plot['width']])
    ys = scale(yd, [plot['y'] + plot['height'], plot['y']])
    axes(xd, yd)
    coordinates = [(xs(x), ys(y)) for x, y in curve]
    scene.add('Gaussian density estimate', plot,
              [path(points_path([*coordinates, (plot['x'] + plot['width'], plot['y'] + plot['height']), (plot['x'], plot['y'] + plot['height'])], True), COLORS[0], COLORS[0],
                    **{'fill-opacity': 0.18})],
              points[0].datum.source, [c for p in points for c in p.datum.contributors], 'Bandwidth %s; 81 evaluation points' % js_number(bandwidth))
    scene.caption('Gaussian KDE; n=%d; bandwidth %s; area under curve ≈ 1.' % (len(samples), number_label(bandwidth)))


def _qq(scene: Any, points: list[Any], samples: list[float], plot: Mapping[str, float], axes: Callable[..., None]) -> None:
    if all(v == samples[0] for v in samples):
        scene.issue('Normal QQ comparison is UNKNOWN for zero-variance samples.', 'SBN-PJ132')
        return
    ordered = sorted(points, key=lambda p: (float(p.x), p.datum.ordinal))
    pairs = [(stats.inverse_normal((i + 0.5) / len(ordered)), float(p.x)) for i, p in enumerate(ordered)]
    xd = extent([p[0] for p in pairs])
    yd = extent(samples)
    xs = scale(xd, [plot['x'], plot['x'] + plot['width']])
    ys = scale(yd, [plot['y'] + plot['height'], plot['y']])
    axes(xd, yd)
    scene.add('Theoretical normal quantiles', plot, [label('Theoretical normal quantiles', plot['x'] + plot['width'] / 2, plot['y'] + plot['height'] + 40, 11, **{'text-anchor': 'middle'})])
    for i, p in enumerate(ordered):
        theory, value = pairs[i]
        x, y = xs(theory), ys(value)
        scene.add('Rank %d: %s' % (i + 1, js_number(value)), {'x': x - 4, 'y': y - 4, 'width': 8, 'height': 8}, [ellipse(x, y, 4)], p.datum.source, p.datum.contributors)
    q1 = stats.quantile_contributors(samples, 0.25)[0]
    q3 = stats.quantile_contributors(samples, 0.75)[0]
    slope = (q3 - q1) / (stats.inverse_normal(0.75) - stats.inverse_normal(0.25))
    intercept = q1 - slope * stats.inverse_normal(0.25)
    # The reference line is clipped to the plot; its x ends are inside it, so only y needs clipping. A line wholly outside is not drawn.
    start, end = [(xs(x), ys(intercept + slope * x)) for x in xd]
    top, bottom, dy = plot['y'], plot['y'] + plot['height'], end[1] - start[1]
    if dy == 0:
        t0, t1 = (0.0, 1.0) if top <= start[1] <= bottom else (1.0, 0.0)
    else:
        crossings = ((top - start[1]) / dy, (bottom - start[1]) / dy)
        t0, t1 = max(0.0, min(crossings)), min(1.0, max(crossings))
    if t0 < t1:
        clipped = [(start[0] + (end[0] - start[0]) * t, start[1] + dy * t) for t in (t0, t1)]
        scene.add('Quartile reference', plot, [path(points_path(clipped), '#64748b', 'none', **{'stroke-dasharray': '5 3'})])
    unit = scene.settings.get('unit')
    scene.caption('Normal Q–Q: theoretical normal quantiles against sample%s; quartile reference line; n=%d.' % (' (' + js_text(unit) + ')' if unit else '', len(samples)))


def _quantile_dots(scene: Any, points: list[Any], samples: list[float], plot: Mapping[str, float]) -> None:
    xd = extent(samples)
    xs = scale(xd, [plot['x'], plot['x'] + plot['width']])
    count = min(20, len(samples))
    previous: list[tuple[float, int]] = []
    base = plot['y'] + plot['height']
    axis = [path('M%s,%sH%s' % (ds._n(plot['x']), ds._n(base), ds._n(plot['x'] + plot['width'])))]
    for i in range(5):
        x = plot['x'] + plot['width'] * i / 4
        axis.append(path('M%s,%sV%s' % (ds._n(x), ds._n(plot['y']), ds._n(base)), '#E2E8F0', **{'stroke-width': 1}))
        axis.append(label(number_label(interpolate(xd[0], xd[1], i / 4)), x, base + 18, 10, **{'text-anchor': 'middle'}))
    unit = scene.settings.get('unit')
    axis.append(label('%d quantiles of %s' % (count, string_or(unit, ds.binding_title(string_or(scene.settings.get('x'))))), plot['x'], plot['y'] - 12, 11))
    scene.add('Quantile sample axis', plot, axis)
    scene.caption('%d equal-probability quantiles%s; vertical displacement avoids overlap and has no quantitative meaning.' % (count, '; ' + js_text(unit) if unit else ''))
    for i in range(count):
        probability = (i + 0.5) / count
        value, indices, weights = stats.quantile_contributors(samples, probability)
        x = xs(value)
        lane = 0
        while any(abs(p[0] - x) < 16.8 and abs(p[1] - lane) < 1 for p in previous):
            lane += 1
        previous.append((x, lane))
        y = base - lane * 16.8 - 7
        scene.add('Quantile %s: %s' % (js_number(probability), js_number(value)), {'x': x - 7, 'y': y - 7, 'width': 14, 'height': 14}, [ellipse(x, y, 7)],
                  points[indices[0]].datum.source, [c for index in indices for c in points[index].datum.contributors],
                  'R-7 interpolated value; source indices %s; weights %s' % (', '.join(str(j) for j in indices), ', '.join(js_number(w) for w in weights)))
