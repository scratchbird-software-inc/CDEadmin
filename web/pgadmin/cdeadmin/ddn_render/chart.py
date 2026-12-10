"""Bar and top-k charts of ``chart.basic@1`` (DDN ``rendering-chart-common.md`` and ``rendering-chart-bar.md``).

ScratchRobin's own implementation of DDN's rules: records become points (filter, order, aggregate, transform), the points are drawn as the
axes item, the legend, an optional caption, one rectangle per point and the error intervals. Any error in the data leaves only its message.
Other chart kinds are not drawn yet; the caller then reports ``chart-kind-not-drawn``.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import fonts

PROFILES = ('chart.basic@1',)
PALETTE = ('#337DB7', '#34976E', '#AC6538', '#8259B1', '#967421', '#347D8E', '#AC5573')
OTHERS = '#C6D5E6'
INK = '#1f2933'
ALLOCATED = (32.0, 58.0, 896.0, 590.0)
MAX_RECORDS = 10000


class ChartError(Exception):
    """A message the view shows instead of its marks."""


def _r(value: float) -> float:
    return round(value, 3)


def number_text(value: float) -> str:
    """At most five significant digits, no trailing zeros, never an exponent."""
    if value == 0 or not math.isfinite(value):
        return '0'
    exponent = math.floor(math.log10(abs(value)))
    rounded = round(value, 4 - exponent)
    text = ('%.10f' % rounded).rstrip('0').rstrip('.')
    return '0' if text in ('-0', '') else text


def _items(value: Any) -> list[Any]:
    if isinstance(value, Mapping):
        if 'items' in value:
            return list(value['items'] or [])
        return [value]
    if isinstance(value, list):
        return value
    return []


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


class _Datum:
    def __init__(self, record: Any) -> None:
        self.record = record
        self.id = record.id
        self.props = record.props
        extra = (self.props.get('metadata') or {}).get('x_record') if isinstance(self.props.get('metadata'), Mapping) else None
        self.extra = extra if isinstance(extra, Mapping) else {}

    def get(self, key: str) -> Any:
        """A direct field first, then a dotted path, then a field of ``x_record``."""
        if key in self.props:
            return self.props[key]
        node: Any = self.props
        for part in key.split('.'):
            if isinstance(node, Mapping) and part in node:
                node = node[part]
            else:
                node = None
                break
        if node is not None:
            return node
        return self.extra.get(key)


class _Point:
    def __init__(self, datum: _Datum, x: str, y: float | None, series: str | None) -> None:
        self.datum = datum
        self.x = x
        self.y = y
        self.series = series
        self.contributors = [datum]
        self.base = 0.0
        self.error: tuple[float, float] | None = None
        self.color: str | None = None


def _points(options: Mapping[str, Any], records: Mapping[str, Any]) -> list[_Point]:
    refs = [str(i.get('id')) for i in _items(options.get('records')) if isinstance(i, Mapping)]
    data: list[_Datum] = []
    for ref in refs:
        if ref not in records:
            raise ChartError('A selected record does not resolve.')
        data.append(_Datum(records[ref]))
    for flt in _items(options.get('filter')):
        key, op, want = str(flt.get('key')), flt.get('op') or 'eq', flt.get('value')
        wanted = _items(want) if op == 'in' else [want]
        data = [d for d in data if d.get(key) in wanted]
        if not data:
            raise ChartError('The filter removes every record.')
    orders = [o for o in _items(options.get('order')) if isinstance(o, Mapping)]
    for o in reversed(orders):                                       # a stable sort per key, the last key first
        key, reverse = str(o.get('key')), o.get('direction') == 'desc'
        def sort_key(d: _Datum, key: str = key) -> Any:
            v = d.get(key)
            return (0, float(v)) if _finite(v) else (1, str(v))
        data.sort(key=sort_key, reverse=reverse)
    if len(data) > MAX_RECORDS:
        raise ChartError('A chart draws at most 10,000 records.')
    x_key, y_key, s_key = options.get('x'), options.get('y'), options.get('series')
    if not x_key or not y_key:
        raise ChartError('Choose the required x and y channel bindings.')
    missing = options.get('missing') or 'error'
    unit = options.get('unit')
    points: list[_Point] = []
    for d in data:
        if unit and d.get('unit') not in (None, unit):
            continue
        y = d.get(str(y_key))
        if y is None:
            if missing == 'skip':
                continue
            if missing != 'gap':
                raise ChartError('Record %s has an invalid y value; numeric strings are not coerced.' % d.id)
        elif not _finite(y):
            raise ChartError('Record %s has an invalid y value; numeric strings are not coerced.' % d.id)
        x = d.get(str(x_key))
        if not (_finite(x) or (isinstance(x, str) and x != '')):
            raise ChartError('Record %s has an invalid x value.' % d.id)
        series = None
        if s_key:
            s = d.get(str(s_key))
            if s is not None:
                if not (_finite(s) or isinstance(s, str)):
                    raise ChartError('Record %s has an invalid series value.' % d.id)
                series = str(number_text(s) if _finite(s) else s)
        points.append(_Point(d, str(number_text(x) if _finite(x) else x), None if y is None else float(y), series))
    if not points:
        raise ChartError('There is nothing to draw.')
    return points


def _aggregate(points: list[_Point], how: str) -> list[_Point]:
    if any(p.y is None for p in points):
        raise ChartError('Aggregation cannot take a missing value.')
    groups: dict[tuple[str, str | None], list[_Point]] = {}
    for p in points:
        groups.setdefault((p.x, p.series), []).append(p)
    out = []
    for members in groups.values():
        values = [m.y for m in members]
        if how == 'sum':
            y = sum(values)
        elif how == 'count':
            y = float(len(values))
        elif how == 'min':
            y = min(values)
        elif how == 'max':
            y = max(values)
        elif how == 'average':
            y = sum(values) / len(values)
        else:
            s = sorted(values)
            mid = len(s) // 2
            y = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
        first = members[0]
        first.y = y
        first.contributors = [m.datum for m in members]
        out.append(first)
    return out


def _transform(points: list[_Point], how: str) -> None:
    values = [p.y for p in points if p.y is not None]
    if how == 'log':
        if any(v <= 0 for v in values):
            raise ChartError('A log transform needs positive values.')
        for p in points:
            if p.y is not None:
                p.y = math.log(p.y)
    elif how == 'sqrt':
        if any(v < 0 for v in values):
            raise ChartError('A sqrt transform needs values of zero or more.')
        for p in points:
            if p.y is not None:
                p.y = math.sqrt(p.y)
    elif how == 'normalize':
        top = max((abs(v) for v in values), default=0.0)
        if top == 0:
            raise ChartError('A normalize transform needs a value that is not zero.')
        for p in points:
            if p.y is not None:
                p.y = p.y / top


def _text(text: str, x: float, y: float, size: float, fill: str = INK, anchor: str | None = None) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': fill}
    if anchor:
        style['text-anchor'] = anchor
    return {'kind': 'text', 'runs': [{'text': text, 'x': _r(x), 'y': _r(y), 'fontKey': 'sans', 'style': style}]}


def _item(target: str, bounds: tuple[float, float, float, float], prims: list[dict[str, Any]]) -> dict[str, Any]:
    return {'target': target, 'layer': 'content', 'bounds': {'x': _r(bounds[0]), 'y': _r(bounds[1]), 'width': _r(bounds[2]), 'height': _r(bounds[3])},
            'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def build(props: Mapping[str, Any], records: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The items of a chart view and the size of its frame."""
    projection = props.get('projection') if isinstance(props.get('projection'), Mapping) else {}
    options = projection.get('options') if isinstance(projection.get('options'), Mapping) else {}
    if not options.get('records'):
        options = {**options, 'records': (props.get('selection') or {}).get('include')}
    scale = 1.0
    style = props.get('style')
    if isinstance(style, Mapping) and _finite(style.get('font_size')):
        scale = float(style['font_size']) / 16
    wanted_w, wanted_h = options.get('width'), options.get('height')
    area_w = float(wanted_w) if _finite(wanted_w) else ALLOCATED[2]
    area_h = float(wanted_h) if _finite(wanted_h) else ALLOCATED[3]
    frame_size = (area_w + 64, area_h + 90 + 30)
    ax, ay = ALLOCATED[0], ALLOCATED[1]
    mark = options.get('mark') or 'bar'

    def message(text: str) -> list[dict[str, Any]]:
        return [_item('view', (ax, ay, area_w, area_h), [_text(text, ax + 8, ay + 24, 12 * scale)])]

    if mark not in ('bar', 'topk'):
        diagnostics.append({'code': 'chart-kind-not-drawn', 'mark': mark})
        return message('The %s chart is not drawn yet.' % mark), frame_size
    try:
        items = _bar(options, records, scale, ax, ay, area_w, area_h, mark)
    except ChartError as error:
        diagnostics.append({'code': 'chart-error', 'message': str(error)})
        return message(str(error)), frame_size
    return items, frame_size


def _bar(options: Mapping[str, Any], records: Mapping[str, Any], scale: float, ax: float, ay: float, area_w: float, area_h: float, mark: str) -> list[dict[str, Any]]:
    if options.get('x_type') in ('number', 'date'):
        raise ChartError('Bar/top-k require categorical x.')
    points = _points(options, records)
    how = options.get('aggregate') or 'none'
    gap = any(p.y is None for p in points)
    if how != 'none':
        if gap:
            raise ChartError('Aggregating a view that has a gap is an error.')
        points = _aggregate(points, str(how))
    else:
        seen: set[tuple[str, str | None]] = set()
        for p in points:
            if (p.x, p.series) in seen:
                raise ChartError('Duplicate coordinates require an applicable explicit aggregation.')
            seen.add((p.x, p.series))
    if options.get('transform') and options['transform'] != 'identity':
        _transform(points, str(options['transform']))
    series = list(dict.fromkeys(p.series for p in points if p.series is not None))
    if len(series) > 20:
        raise ChartError('A chart has at most 20 series.')
    arrangement = options.get('arrangement') or 'group'
    caption = None
    if mark == 'topk':
        points, caption = _top(points, options)
        series = []
    categories = list(dict.fromkeys(p.x for p in points))
    if len(categories) > 200:
        raise ChartError('A chart with a series has at most 200 coordinates.')
    by_cat: dict[str, list[_Point]] = {}
    for p in points:
        by_cat.setdefault(p.x, []).append(p)
    if series and arrangement in ('stack', 'percent'):
        fill = options.get('series_missing') == 'zero'
        for cat, members in by_cat.items():
            have = {m.series for m in members}
            if any(s not in have for s in series) and not fill:
                raise ChartError('Missing stacked values require explicit zero filling.' if gap else 'Stacks require complete data or explicit zero-filled series.')
        if any(p.y is None for p in points):
            raise ChartError('Missing stacked values require explicit zero filling.')
        if arrangement == 'percent':
            for cat, members in by_cat.items():
                total = sum(m.y for m in members)
                if total <= 0 or any(m.y < 0 for m in members):
                    raise ChartError('Percent stacks require nonnegative values and positive totals.')
                for m in members:
                    m.y = m.y / total * 100
        running: dict[str, list[float]] = {}
        for p in points:
            pos_neg = running.setdefault(p.x, [0.0, 0.0])
            if p.y >= 0:
                p.base = pos_neg[0]
                pos_neg[0] += p.y
            else:
                p.base = pos_neg[1]
                pos_neg[1] += p.y
    error = options.get('error')
    if isinstance(error, Mapping):
        for p in points:
            if p.y is None:
                continue
            if error.get('value'):
                amount = p.datum.get(str(error['value']))
                low, high = (p.y - amount, p.y + amount) if _finite(amount) else (None, None)
            else:
                low, high = p.datum.get(str(error.get('low'))), p.datum.get(str(error.get('high')))
            if not (_finite(low) and _finite(high)) or low > high:
                raise ChartError('Error bounds must be finite and increasing.')
            p.error = (float(low), float(high))
    values = [0.0]
    for p in points:
        if p.y is not None:
            values += [p.base, p.base + p.y]
        if p.error:
            values += list(p.error)
    low, high = min(values), max(values)
    if low == high:
        low, high = 0.0, 1.0
    if arrangement == 'percent' and series:
        low, high = 0.0, 100.0

    plot_w = max(80.0, area_w - 96)
    plot_h = max(80.0, area_h - 122)
    px, py = ax + 64, ay + 50
    bottom, right = py + plot_h, px + plot_w

    def ys(v: float) -> float:
        return bottom - (v - low) / (high - low) * plot_h

    items: list[dict[str, Any]] = []
    prims = [_text(str(options.get('unit') or options.get('y')), px, py - 12, 11 * scale),
             {'kind': 'path', 'd': 'M%s,%sV%sH%s' % (number_text_plain(px), number_text_plain(py), number_text_plain(bottom), number_text_plain(right)),
              'paint': {'fill': 'none', 'stroke': '#64748b', 'stroke-width': 1.5}}]
    for i in range(6):
        y = bottom - i / 5 * plot_h
        prims.append({'kind': 'path', 'd': 'M%s,%sH%s' % (number_text_plain(px), number_text_plain(y), number_text_plain(right)), 'paint': {'fill': 'none', 'stroke': '#e2e8f0', 'stroke-width': 1.5}})
        prims.append(_text(number_text(low + (high - low) * i / 5), px - 6, y + 4, 10 * scale, anchor='end'))
    n = len(categories)
    band = plot_w / n
    for k, cat in enumerate(categories):
        prims.append(_text(cat, px + (k + 0.5) * band, bottom + 18, 10 * scale, anchor='middle'))
    items.append(_item('view', (px - 48, py - 23, plot_w + 48, bottom + 28 - (py - 23)), prims))

    if series:
        legend: list[dict[str, Any]] = []
        left, top_y = ax + 64, ay + 18
        right_edge = ax + area_w - 12
        first_left, width_used, line = left, 0.0, 0     # width: each entry's swatch, gap and name, 32 more than the name
        for k, name in enumerate(series):
            size = fonts.text_width(name, 'sans', 11 * scale, 400)
            if left + 16 + size > right_edge and left > first_left:
                left, line = first_left, line + 1
            ly = top_y + 20 * line
            legend.append({'kind': 'rect', 'bounds': {'x': _r(left), 'y': _r(ly - 9), 'width': 10, 'height': 10}, 'paint': {'fill': PALETTE[k % 7], 'stroke': 'none', 'stroke-width': 1, 'rx': 0, 'ry': 0}})
            legend.append(_text(name, left + 16, ly, 11 * scale))
            width_used += size + 32
            left += size + 32
        items.append(_item('view', (first_left, top_y - 12, width_used, 18 + 20 * line), legend))
    if caption:
        lines = [caption]
        cx_ = ax + 16
        cy_ = max(ay + area_h - 10, max(i['bounds']['y'] + i['bounds']['height'] for i in items) + 20)
        w = fonts.text_width(caption, 'sans', 11 * scale, 400)
        items.append(_item('view', (cx_, cy_ - 12, w, 16), [_text(caption, cx_, cy_, 11 * scale, '#53657D')]))

    m = max(len(series), 1)
    drawn: list[_Point] = []
    for p in points:
        k = categories.index(p.x)
        cx = px + (k + 0.5) * band
        if p.y is None:
            items.append(_item(p.datum.id, (cx - 24, bottom + 22, 48, 18), [_text('missing', cx, bottom + 34, 10 * scale, anchor='middle')]))
            continue
        s = series.index(p.series) if series and p.series in series else 0
        if series and arrangement == 'group' and m > 1:
            width = max(1.0, 0.8 * band / m - 1)
            x = cx - 0.4 * band + s * (0.8 * band / m)
        else:
            width = max(1.0, 0.8 * band - 1)
            x = cx - 0.4 * band
        top = ys(max(p.base, p.base + p.y))
        height = max(0.0, ys(min(p.base, p.base + p.y)) - top)
        color = p.color or (PALETTE[s % 7] if series else PALETTE[k % 7])
        items.append(_item(p.datum.id, (x, top, width, height),
                           [{'kind': 'rect', 'bounds': {'x': _r(x), 'y': _r(top), 'width': _r(width), 'height': _r(height)},
                             'paint': {'fill': color, 'stroke': 'none', 'stroke-width': 1, 'rx': 0, 'ry': 0, 'opacity': 1}}]))
        drawn.append(p)
    for p in drawn:
        if not p.error:
            continue
        cx = px + (categories.index(p.x) + 0.5) * band
        lo, hi = ys(p.error[0]), ys(p.error[1])
        d = 'M%s,%sV%sM%s,%sh8M%s,%sh8' % (number_text_plain(cx), number_text_plain(lo), number_text_plain(hi), number_text_plain(cx - 4), number_text_plain(lo), number_text_plain(cx - 4), number_text_plain(hi))
        items.append(_item(p.datum.id, (cx - 7, hi - 4, 14, lo - hi + 8), [{'kind': 'path', 'd': d, 'paint': {'fill': 'none', 'stroke': '#334155', 'stroke-width': 1.5}}]))
    return items


def number_text_plain(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def _top(points: list[_Point], options: Mapping[str, Any]) -> tuple[list[_Point], str]:
    k = options.get('k', 10)
    if not (isinstance(k, int) and not isinstance(k, bool) and 1 <= k <= 100):
        raise ChartError('k is a whole number from 1 to 100.')
    if any(p.y is None for p in points):
        raise ChartError('Top-k cannot take a missing value.')
    order = {id(p): i for i, p in enumerate(points)}
    ranked = sorted(points, key=lambda p: (-p.y, p.x, order[id(p)]))
    chosen, rest = ranked[:k], ranked[k:]
    keep_others = options.get('others') is not False
    if rest and keep_others:
        other = _Point(rest[0].datum, 'Others', sum(p.y for p in rest), None)
        other.contributors = [c for p in rest for c in p.contributors]
        other.color = OTHERS
        chosen = chosen + [other]
    text = 'Top %d categories by value' % k + ('; remaining values grouped as Others.' if keep_others else '.')
    return chosen, text
