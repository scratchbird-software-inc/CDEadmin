"""The scene of a data view (``chart.*`` and the other profiles that draw numbers): ScratchBird Studio's own implementation of DDN's
``rendering-chart-common.md``. It collects the records, keeps the diagnostics and builds the items a mark adds (axes, legend,
caption, marks), so that every chart kind draws through one set of rules."""
from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any, Callable, Mapping, Sequence

from . import fonts, jsmath

COLORS = ('#337DB7', '#34976E', '#AC6538', '#8259B1', '#967421', '#347D8E', '#AC5573')
INK = '#1f2933'            # the standard theme's text colour, which replaces the marks' default label colour
DEFAULT_INK = '#243449'
MAX_RECORDS = 10000

Prim = dict[str, Any]


def finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def unique(values: Sequence[Any]) -> list[Any]:
    return list(dict.fromkeys(values))


def total(values: Sequence[float]) -> float:
    result = 0.0                                   # left to right like JavaScript's reduce; sum() of floats is compensated from Python 3.12
    for value in values:
        result += value
    return result


def interpolate(a: float, b: float, fraction: float) -> float:
    return a * (1 - fraction) + b * fraction


def extent(values: Sequence[float], zero: bool = False) -> tuple[float, float]:
    """The lowest and highest value (zero included for bars); a domain of one value is widened by max(0.5, 1 %)."""
    extra = [0.0] if zero or not values else []
    low, high = min([*values, *extra]), max([*values, *extra])
    if low != high:
        return low, high
    delta = max(0.5, abs(low) * 0.01)
    return (0.0 if zero and low == 0 else low - delta), (1.0 if zero and high == 0 else high + delta)


def scale(domain: Sequence[float], rng: Sequence[float]) -> Callable[[float], float]:
    magnitude = max(abs(domain[0]), abs(domain[1]), 1.0)
    low = domain[0] / magnitude
    span = domain[1] / magnitude - low
    return lambda value: rng[0] + (value / magnitude - low) / span * (rng[1] - rng[0])


def js_number(value: Any) -> str:
    """JavaScript's ``String(number)``: shortest round-trip digits, an exponent only below 1e-6 and from 1e21."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if value != value:
        return 'NaN'
    if value in (math.inf, -math.inf):
        return 'Infinity' if value > 0 else '-Infinity'
    if value == 0:
        return '0'
    sign = '-' if value < 0 else ''
    if float(value).is_integer() and abs(value) < 2 ** 53:
        return sign + str(int(abs(value)))
    parts = Decimal(repr(abs(float(value)))).as_tuple()
    digits = ''.join(str(d) for d in parts.digits)
    point = len(digits) + parts.exponent               # the value is 0.<digits> x 10^point
    digits = digits.rstrip('0') or '0'
    k = len(digits)
    if k <= point <= 21:
        return sign + digits + '0' * (point - k)
    if 0 < point <= 21:
        return sign + digits[:point] + '.' + digits[point:]
    if -6 < point <= 0:
        return sign + '0.' + '0' * -point + digits
    exponent = point - 1
    mantissa = digits[0] + ('.' + digits[1:] if k > 1 else '')
    return '%s%se%s%d' % (sign, mantissa, '+' if exponent >= 0 else '-', abs(exponent))


def number_label(value: float) -> str:
    """DDN's ``numberLabel``: ``Number(n.toPrecision(5)).toString()`` -- five significant digits (ties away from zero), then JavaScript's number
    text, which writes an exponent below 1e-6 and from 1e21."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        return js_number(value)
    if value == 0:
        return '0'
    exact = Decimal(value)
    rounded = exact.quantize(Decimal(1).scaleb(exact.adjusted() - 4), rounding=ROUND_HALF_UP, context=Context(prec=60))
    return js_number(float(rounded))


def grouped(value: float) -> str:
    """``Number.prototype.toLocaleString('en-US')``: thousands separated by commas, at most three decimals. The digits are the shortest
    round-trip digits of the number (not its exact binary expansion) and a tie rounds away from zero, so 1.0005 is 1.001."""
    if isinstance(value, float) and value != value:
        return 'NaN'
    if isinstance(value, float) and math.isinf(value):
        return '∞' if value > 0 else '-∞'
    negative = math.copysign(1.0, value) < 0 if isinstance(value, float) else value < 0
    digits = Decimal(repr(abs(float(value)))) if isinstance(value, float) else Decimal(abs(value))
    text = '{:,f}'.format(digits.quantize(Decimal('0.001'), rounding=ROUND_HALF_UP, context=Context(prec=400)))
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return ('-' if negative else '') + text


def _round(value: float) -> float:
    return round(value, 3)


def box(bounds: Mapping[str, float], fill: str = '#fff', stroke: str = '#cbd5e1', **extra: Any) -> Prim:
    return {'kind': 'rect', 'bounds': {k: _round(bounds[k]) for k in ('x', 'y', 'width', 'height')},
            'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': 1, 'rx': 0, 'ry': 0, **extra}}


def ellipse(x: float, y: float, r: float, fill: str = COLORS[0], **extra: Any) -> Prim:
    return {'kind': 'ellipse', 'bounds': {'x': _round(x - r), 'y': _round(y - r), 'width': _round(r * 2), 'height': _round(r * 2)},
            'paint': {'fill': fill, 'stroke': '#fff', 'stroke-width': 1, **extra}}


def path(d: str, stroke: str = '#64748b', fill: str = 'none', **extra: Any) -> Prim:
    return {'kind': 'path', 'd': d, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': 1.5, **extra}}


def label(text: str, x: float, y: float, size: float = 12, **extra: Any) -> Prim:
    return {'kind': 'text', 'runs': [{'text': text, 'x': _round(x), 'y': _round(y), 'fontKey': 'sans', 'style': {'font-size': size, 'fill': DEFAULT_INK, **extra}}]}


def _n(value: float) -> str:
    """A number in path text as the reference writes it: JavaScript's ``String(value)`` (shortest round-trip digits, never rounded to three decimals)."""
    return js_number(value)


def points_path(points: Sequence[Sequence[float]], close: bool = False) -> str:
    if not points:
        return ''
    return 'M' + 'L'.join('%s,%s' % (_n(p[0]), _n(p[1])) for p in points) + ('Z' if close else '')


def bounds_of(points: Sequence[Sequence[float]], padding: float = 0.0) -> dict[str, float]:
    x, right = extent([p[0] for p in points])
    y, bottom = extent([p[1] for p in points])
    return {'x': x - padding, 'y': y - padding, 'width': right - x + padding * 2, 'height': bottom - y + padding * 2}


def ramp_position(value: float, domain: Sequence[float]) -> float:
    """The position of a value on a colour ramp, 0 to 1 (0.5 for a ramp of one value)."""
    return 0.5 if domain[0] == domain[1] else max(0.0, min(1.0, scale(domain, [0, 1])(value)))


def color_scale(value: float, domain: Sequence[float]) -> str:
    t = ramp_position(value, domain)
    js_round = lambda v: math.floor(v + 0.5)                       # JavaScript's Math.round: halves go up
    return 'rgb(%d,%d,%d)' % (js_round(240 - 189 * t), js_round(245 - 120 * t), js_round(250 - 67 * t))


def binding_title(key: str) -> str:
    """The title a binding gives an axis: its last dotted part (``metadata.x_record.value`` is ``value``)."""
    return key.split('.')[-1] or key


def arc_path(cx: float, cy: float, radius: float, start: float, end: float, inner: float = 0.0) -> str:
    def p(r: float, a: float) -> str:
        return '%s,%s' % (_n(cx + r * jsmath.cos(a)), _n(cy + r * jsmath.sin(a)))
    if end - start >= math.pi * 2 - 1e-8:
        # A whole circle: an arc whose end is its start is omitted by SVG, so it is two half arcs (and, with a hole, a reversed inner circle).
        def circle(r: float, sweep: int) -> str:
            return 'M%sA%s,%s 0 1 %d %sA%s,%s 0 1 %d %sZ' % (p(r, start), _n(r), _n(r), sweep, p(r, start + math.pi), _n(r), _n(r), sweep, p(r, start))
        return circle(radius, 1) + (circle(inner, 0) if inner > 0 else '')
    big = 1 if end - start > math.pi else 0
    head = 'M%sA%s,%s 0 %d 1 %s' % (p(radius, start), _n(radius), _n(radius), big, p(radius, end))
    if inner > 0:
        return head + 'L%sA%s,%s 0 %d 0 %sZ' % (p(inner, end), _n(inner), _n(inner), big, p(inner, start))
    return head + 'L%s,%sZ' % (_n(cx), _n(cy))


def js_string(value: Any) -> str:
    """JavaScript's ``String(value)`` for the scalars a record holds (``null``, ``true``, numbers without a trailing ``.0``)."""
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        return js_number(value)
    return str(value)


def iso_day(moment: Any) -> str:
    """``toISOString().slice(0, 10)``: the year has four digits (``strftime('%Y')`` writes 998 for the year 998 on Linux)."""
    return '%04d-%02d-%02d' % (moment.year, moment.month, moment.day)


def value_at(values: Mapping[str, Any], key: str) -> Any:
    """A direct field first, then a dotted path."""
    if key in values:
        return values[key]
    node: Any = values
    for part in str(key).split('.'):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        else:
            return None
    return node


def _sequence(value: Any) -> list[Any]:
    """A list property as a list: a plain list, the ``items`` of a parsed ``item`` list, or nothing (``empty list`` is read as two words)."""
    if isinstance(value, Mapping):
        value = value.get('items')
    if value is None or value == ['empty', 'list']:
        return []
    return list(value) if isinstance(value, list) else []


class Datum:
    def __init__(self, values: Mapping[str, Any], source: str, ordinal: int, contributors: Sequence[str] | None = None) -> None:
        self.values = dict(values)
        self.source = source
        self.ordinal = ordinal
        self.contributors = list(contributors) if contributors is not None else [source]


def merged(values: Mapping[str, Any], rows: Sequence[Datum]) -> Datum:
    first = rows[0]
    out = Datum(values, first.source, first.ordinal)
    out.contributors = [c for r in rows for c in r.contributors]
    return out


def items_of(value: Any) -> list[Any]:
    if isinstance(value, Mapping):
        return list(value['items'] or []) if 'items' in value else [value]
    return list(value) if isinstance(value, list) else []


class DataScene:
    """The records, the diagnostics and the items of one data view. ``bounds`` is the allocated area (x, y, width, height)."""

    def __init__(self, settings: Mapping[str, Any], records: Mapping[str, Any], view_selection: Sequence[str], bounds: Mapping[str, float], font_ratio: float = 1.0) -> None:
        self.settings = dict(settings)
        self.records = records
        self.selection = list(view_selection)
        self.bounds = dict(bounds)
        self.ratio = font_ratio
        self.entries: list[dict[str, Any]] = []
        self.diagnostics: list[dict[str, Any]] = []
        self.unavailable: list[str] = []
        self.extent_w = bounds['width']
        self.extent_h = bounds['height']
        self.extrusion_depths: dict[int, float] = {}          # entry index -> the extrusion depth of its record

    # -- diagnostics -------------------------------------------------------------------------------------------------
    def issue(self, message: str, code: str = 'DDN-DATA-PROJECTION', severity: str = 'error', target: str = 'view') -> None:
        self.diagnostics.append({'code': code, 'severity': severity, 'message': message, 'target': target})
        if severity == 'error':
            self.unavailable.append('%s:%s' % (code, target))

    # -- items -------------------------------------------------------------------------------------------------------
    def measure(self, text: str, size: float = 12) -> float:
        return fonts.text_width(text, 'sans', size * self.ratio, 400)

    def add(self, name: str, bounds: Mapping[str, float], prims: list[Prim], source: str = 'view', contributors: Sequence[str] | None = None, description: str = '') -> None:
        b = dict(bounds)
        out: list[Prim] = []
        for p in prims:
            if p['kind'] == 'text':
                runs = []
                for run in p['runs']:
                    style = dict(run['style'])
                    size = float(style.get('font-size', 12)) * self.ratio
                    style['font-size'] = size
                    if style.get('fill') == DEFAULT_INK:
                        style['fill'] = INK
                    run = {**run, 'style': style}
                    runs.append(run)
                    width = fonts.text_width(run['text'], 'sans', size, 400)
                    anchor = style.get('text-anchor')
                    left = run['x'] - (width / 2 if anchor == 'middle' else width if anchor == 'end' else 0)
                    top = run['y'] - size
                    x = min(b['x'], left)
                    y = min(b['y'], top)
                    b = {'x': x, 'y': y, 'width': max(b['x'] + b['width'], left + width) - x, 'height': max(b['y'] + b['height'], run['y'] + size * 0.25) - y}
                p = {**p, 'runs': runs}
            out.append(p)
        def valid(value: Mapping[str, float]) -> bool:
            return all(finite(v) for v in value.values()) and value['width'] >= 0 and value['height'] >= 0
        if not valid(bounds) or any(('nan' in q['d'].lower() or 'inf' in q['d'].lower()) if q['kind'] == 'path'
                                    else any(not finite(r['x']) or not finite(r['y']) for r in q['runs']) if q['kind'] == 'text'
                                    else not valid(q['bounds']) for q in out):
            self.issue('Projection calculations exceeded finite geometry bounds.', 'DDN-PROJECTION-RANGE', 'error', source)
            return
        item = {'target': source, 'layer': 'content', 'bounds': {k: _round(v) for k, v in b.items()}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': out,
                'name': name, 'contributors': list(contributors) if contributors is not None else [source]}
        if description:
            item['description'] = description
        self.entries.append(item)
        self.extent_w = max(self.extent_w, b['x'] + b['width'] - self.bounds['x'])
        self.extent_h = max(self.extent_h, b['y'] + b['height'] - self.bounds['y'])

    def legend(self, entries: Sequence[tuple[str, str]], x: float | None = None, y: float | None = None, vertical: bool = False) -> None:
        x = self.bounds['x'] + 64 if x is None else x
        y = self.bounds['y'] + 18 if y is None else y
        left, top = x, y
        prims: list[Prim] = []
        for name, color in entries:
            width = self.measure(name, 11) + 32
            if not vertical and left > x and left + width > self.bounds['x'] + self.bounds['width'] - 12:
                left, top = x, top + 20
            prims.append(box({'x': left, 'y': top - 9, 'width': 10, 'height': 10}, color, 'none'))
            prims.append(label(name, left + 16, top, 11))
            if vertical:
                top += 22
            else:
                left += width
        self.add('Legend', {'x': x, 'y': y - 12, 'width': max(0.0, left - x), 'height': top - y + 18}, prims)

    def caption(self, text: str) -> None:
        x = self.bounds['x'] + 16
        y = max(self.bounds['y'] + self.bounds['height'] - 10, *[e['bounds']['y'] + e['bounds']['height'] + 20 for e in self.entries])
        width = max(16.0, self.bounds['width'] - 32)
        lines: list[str] = []
        current = ''
        for word in text.split():
            nxt = current + ' ' + word if current else word
            if current and self.measure(nxt, 11) > width:
                lines.append(current)
                current = word
            else:
                current = nxt
        if current:
            lines.append(current)
        self.add('Chart explanation', {'x': x, 'y': y - 12, 'width': 0, 'height': len(lines) * 16},
                 [label(line, x, y + i * 16, 11, fill='#53657D') for i, line in enumerate(lines)], 'view', ['view'], text)

    def intensity(self, domain: Sequence[float], unit: str = '', x: float | None = None, y: float | None = None, ramp: Callable[[float], str] | None = None) -> None:
        x = self.bounds['x'] + 64 if x is None else x
        y = self.bounds['y'] + 18 if y is None else y
        ramp = ramp or (lambda v: color_scale(v, domain))
        prims = [box({'x': x + i * 6, 'y': y - 10, 'width': 6, 'height': 10}, ramp(interpolate(domain[0], domain[1], i / 19)), 'none') for i in range(20)]
        prims.append(label('%s → %s%s' % (number_label(domain[0]), number_label(domain[1]), ' ' + unit if unit else ''), x + 130, y, 11))
        self.add('Intensity scale', {'x': x, 'y': y - 12, 'width': 120, 'height': 16}, prims)

    # -- records -----------------------------------------------------------------------------------------------------
    def data(self) -> list[Datum]:
        refs = items_of(self.settings.get('records')) if self.settings.get('records') is not None else [{'id': i} for i in self.selection]
        rows: list[Datum] = []
        for ref in refs:
            ident = str(ref.get('id')) if isinstance(ref, Mapping) else str(ref)
            record = self.records.get(ident)
            if record is None:
                self.issue('A selected record does not resolve.')
                continue
            props = record.props
            table = props.get('data') if isinstance(props.get('data'), Mapping) else props
            if isinstance(table.get('columns'), (list, Mapping)) and 'rows' in table:
                columns = [str((c or {}).get('id')) if isinstance(c, Mapping) else str(c) for c in _sequence(table['columns'])]
                for row, values in enumerate(_sequence(table.get('rows'))):
                    cells = _sequence(values)
                    rows.append(Datum({c: (cells[i] if i < len(cells) else None) for i, c in enumerate(columns)}, ident, len(rows)))
            else:
                extra = (props.get('metadata') or {}).get('x_record') if isinstance(props.get('metadata'), Mapping) else None
                rows.append(Datum({**props, **(extra if isinstance(extra, Mapping) else {})}, ident, len(rows)))
        count = len(rows)
        for flt in items_of(self.settings.get('filter')):
            if not isinstance(flt, Mapping):
                continue
            key, op, want = str(flt.get('key')), flt.get('op'), flt.get('value')
            if op == 'in':
                wanted = items_of(want)
                rows = [d for d in rows if any(w == value_at(d.values, key) for w in wanted)]
            else:
                rows = [d for d in rows if want == value_at(d.values, key)]
        if count and not rows:
            self.issue('Filtering removed every selected record.')
        orders = [o for o in items_of(self.settings.get('order')) if isinstance(o, Mapping)]
        for o in reversed(orders):
            key, reverse = str(o.get('key')), o.get('direction') == 'desc'

            def sort_key(d: Datum, key: str = key) -> Any:
                v = value_at(d.values, key)
                return (0, float(v), '') if finite(v) else (1, 0.0, js_string(v))
            rows.sort(key=sort_key, reverse=reverse)
        if len(rows) > MAX_RECORDS:
            self.issue('The projection exceeds the 10,000-record bound.')
            return []
        return rows

    # -- result ------------------------------------------------------------------------------------------------------
    def finish(self) -> list[dict[str, Any]]:
        if not self.entries:
            message = self.diagnostics[0]['message'] if self.diagnostics else 'No records'
            self.add('Projection needs valid data' if self.diagnostics else 'No records', self.bounds, [label(message, self.bounds['x'] + 8, self.bounds['y'] + 24)])
        return self.entries
