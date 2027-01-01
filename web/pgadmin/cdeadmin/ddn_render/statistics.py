"""The statistics the data marks use (quantiles, histogram bins, kernel density, inverse normal, five-number summaries and trends).

ScratchBird Studio's own implementation of the rules the SBN reference tools apply: R-7 quantiles, equal-width bins that are inclusive on the left, a
Gaussian kernel density with Silverman's bandwidth, Acklam's inverse normal and Tukey fences. Every function is pure and bounded."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable, Sequence

from . import jsmath
from .datascene import interpolate


def _sum(values: Iterable[float]) -> float:
    """A left-to-right sum, as JavaScript's ``reduce`` adds (``sum`` of floats is compensated from Python 3.12)."""
    result = 0.0
    for value in values:
        result += value
    return result


def quantile(values: Sequence[float], p: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return math.nan
    i = max(0.0, min(len(ordered) - 1.0, (len(ordered) - 1) * p))
    low = math.floor(i)
    return ordered[low] + (ordered[math.ceil(i)] - ordered[low]) * (i - low)


def quantile_contributors(values: Sequence[float], probability: float) -> tuple[float, list[int], list[float]]:
    """R-7 quantile with the indices of the observations it interpolates and their weights."""
    ordered = sorted(((v, i) for i, v in enumerate(values)))
    if not ordered:
        raise ValueError('Quantiles require observations.')
    position = max(0.0, min(len(ordered) - 1.0, (len(ordered) - 1) * probability))
    lo, hi = math.floor(position), math.ceil(position)
    a, b = ordered[lo], ordered[hi]
    value = interpolate(a[0], b[0], position - lo)
    if lo == hi:
        return value, [a[1]], [1.0]
    return value, [a[1], b[1]], [1 - (position - lo), position - lo]


@dataclass
class Bin:
    low: float
    high: float
    count: int = 0
    indices: list[int] = field(default_factory=list)
    value: float = 0.0


def histogram_bins(values: Sequence[float], count: int, domain: tuple[float, float] | None = None) -> list[Bin]:
    if not values or not isinstance(count, int) or count < 2 or count > 100:
        raise ValueError('Histogram needs data and 2..100 bins.')
    minimum = domain[0] if domain else min(values)
    maximum = domain[1] if domain else max(values)
    low, high = (minimum - 0.5, maximum + 0.5) if minimum == maximum else (minimum, maximum)
    if not high > low:
        raise ValueError('Histogram domain must increase.')
    bins = [Bin(interpolate(low, high, i / count), interpolate(low, high, (i + 1) / count)) for i in range(count)]
    for index, value in enumerate(values):
        if value < low or value > high:
            continue
        first, last = 0, count
        while first + 1 < last:                       # compare the actual boundaries (an exact boundary can round into the preceding bin otherwise)
            middle = (first + last) >> 1
            if value < bins[middle].low:
                last = middle
            else:
                first = middle
        bins[first].count += 1
        bins[first].indices.append(index)
    return bins


def histogram_plan(values: Sequence[float], count: int | None = None, minimum: float | None = None, maximum: float | None = None, step: float | None = None,
                   outside: str = 'error', normalize: bool | str = 'count') -> list[Bin]:
    if len(values) < 2:
        raise ValueError('Histogram requires at least two samples.')
    low = minimum if minimum is not None else min(values)
    high = maximum if maximum is not None else max(values)
    if low == high and minimum is None and maximum is None:
        low, high = low - 0.5, high + 0.5
    if not (math.isfinite(low) and math.isfinite(high) and high > low):
        raise ValueError('Histogram domain must be finite and increasing.')
    n = count if count is not None else min(40, max(5, math.ceil(math.sqrt(len(values)))))
    if step is not None:
        exact = high / step - low / step if step else math.nan
        if not step > 0 or not math.isfinite(exact) or abs(exact - round(exact)) > 1e-10:
            raise ValueError('Bin step must divide the declared domain into equal-width bins.')
        if count is not None and count != round(exact):
            raise ValueError('Histogram count and step disagree.')
        n = round(exact)
    selected: list[tuple[float, int]] = []
    for index, value in enumerate(values):
        if value < low or value > high:
            if outside == 'error':
                raise ValueError('A sample is outside the declared histogram domain.')
            if outside == 'drop':
                continue
            value = max(low, min(high, value))
        selected.append((value, index))
    if not selected:
        raise ValueError('Histogram range excluded every sample.')
    bins = histogram_bins([v for v, _ in selected], n, (low, high))
    for b in bins:
        b.indices = [selected[i][1] for i in b.indices]
        if normalize is True or normalize == 'probability':
            b.value = b.count / len(selected)
        elif normalize == 'density':
            b.value = b.count / len(selected) / (b.high - b.low)
        else:
            b.value = float(b.count)
    return bins


def kernel_density(values: Sequence[float], points: int = 81) -> tuple[float, list[tuple[float, float]]]:
    """The bandwidth and the points of a Gaussian density estimate."""
    if len(values) < 2:
        raise ValueError('KDE is UNKNOWN with fewer than two observations.')
    mean = _sum(values) / len(values)
    sd = math.sqrt(_sum((v - mean) ** 2 for v in values) / len(values))
    bandwidth = 1.06 * sd * jsmath.pow(len(values), -0.2)
    if not bandwidth > 0:
        raise ValueError('KDE is UNKNOWN for zero-variance samples.')
    low, high = min(values) - 3 * bandwidth, max(values) + 3 * bandwidth
    out = []
    for i in range(points):
        x = low + (high - low) * i / (points - 1)
        y = _sum(jsmath.exp(-0.5 * ((x - v) / bandwidth) ** 2) for v in values) / (len(values) * bandwidth * math.sqrt(2 * math.pi))
        out.append((x, y))
    return bandwidth, out


def inverse_normal(p: float) -> float:
    """Acklam's inverse-normal approximation; the probability is strictly inside (0, 1)."""
    if not 0 < p < 1:
        raise ValueError('Normal quantile probability must be in (0,1).')
    a = [-39.6968302866538, 220.946098424521, -275.928510446969, 138.357751867269, -30.6647980661472, 2.50662827745924]
    b = [-54.4760987982241, 161.585836858041, -155.698979859887, 66.8013118877197, -13.2806815528857]
    c = [-0.00778489400243029, -0.322396458041136, -2.40075827716184, -2.54973253934373, 4.37466414146497, 2.93816398269878]
    d = [0.00778469570904146, 0.32246712907004, 2.445134137143, 3.75440866190742]

    def poly(coefficients: Sequence[float], x: float) -> float:
        value = 0.0
        for k in coefficients:
            value = value * x + k
        return value
    if p < 0.02425:
        q = math.sqrt(-2 * jsmath.log(p))
        return poly(c, q) / (poly(d, q) * q + 1)
    if p > 0.97575:
        q = math.sqrt(-2 * jsmath.log(1 - p))
        return -poly(c, q) / (poly(d, q) * q + 1)
    q = p - 0.5
    r = q * q
    return poly(a, r) * q / (poly(b, r) * r + 1)


@dataclass
class Five:
    q1: float
    median: float
    q3: float
    low: float
    high: float
    outliers: list[tuple[float, int]]


def five_number(values: Sequence[float], minmax: bool = False) -> Five:
    q1, median, q3 = quantile(values, 0.25), quantile(values, 0.5), quantile(values, 0.75)
    iqr = q3 - q1
    inside = [v for v in values if minmax or q1 - 1.5 * iqr <= v <= q3 + 1.5 * iqr]
    outliers = [(v, i) for i, v in enumerate(values) if not minmax and (v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr)]
    return Five(q1, median, q3, min(inside), max(inside), outliers)


def linear_trend(points: Sequence[tuple[float, float]]) -> tuple[float, float]:
    n = len(points)
    mx, my = _sum(p[0] for p in points) / n, _sum(p[1] for p in points) / n
    denominator = _sum((p[0] - mx) ** 2 for p in points)
    if n < 2 or denominator == 0:
        raise ValueError('Linear trend is UNKNOWN without distinct x coordinates.')
    slope = _sum((p[0] - mx) * (p[1] - my) for p in points) / denominator
    return slope, my - slope * mx


def loess_trend(points: Sequence[tuple[float, float]]) -> list[tuple[float, float]]:
    """Degree-one LOESS with tricube weights and a span of two thirds, at most 201 evaluation points."""
    if len(points) < 3 or len(points) > 10000 or any(not (math.isfinite(x) and math.isfinite(y)) for x, y in points):
        raise ValueError('LOESS requires 3..10000 finite observations.')
    ordered = sorted(points)
    coordinates = list(dict.fromkeys(x for x, _ in ordered))
    if len(coordinates) < 2:
        raise ValueError('LOESS is UNKNOWN without distinct x coordinates.')
    count = max(3, math.ceil(len(ordered) * 2 / 3))
    evaluation = coordinates if len(coordinates) <= 201 else [coordinates[round(i * (len(coordinates) - 1) / 200)] for i in range(201)]
    out = []
    for x in evaluation:
        distances = sorted(abs(px - x) for px, _ in ordered)
        radius = distances[min(count - 1, len(distances) - 1)] or next(d for d in distances if d > 0)
        bandwidth = radius * (1 + 1e-12)
        weighted = [(px - x, py, jsmath.pow(1 - jsmath.pow(abs(px - x) / bandwidth, 3), 3) if abs(px - x) <= radius else 0.0) for px, py in ordered]
        whole = _sum(w for _, _, w in weighted)
        mean_x = _sum(w * dx for dx, _, w in weighted) / whole
        mean_y = _sum(w * y for _, y, w in weighted) / whole
        variance = _sum(w * (dx - mean_x) ** 2 for dx, _, w in weighted)
        covariance = _sum(w * (dx - mean_x) * (y - mean_y) for dx, y, w in weighted)
        y = mean_y - covariance / variance * mean_x if variance > 0 else mean_y
        if not math.isfinite(y):
            raise ValueError('LOESS arithmetic exceeded the finite numeric range.')
        out.append((x, y))
    return out
