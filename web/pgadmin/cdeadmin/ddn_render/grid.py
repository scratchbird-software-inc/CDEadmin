##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The shared grid: settings (``projection.options.grid``), sizes, track widths, text fitting and alignment (DDN rendering-grid.md).

Record tables, matrices, panels, canvases and the label column of timelines are sized by their settings, not by fixed minimums: the width of a column is that of its
text up to a maximum, wrapping or not, with the padding on both sides. Lengths are written at the base font size of 16 and multiplied by ``font_size / 16``.

This is ScratchRobin's own implementation of the reference code (``grid-layout.ts``: ``readGrid``, ``trackWidths``, ``ellipsize``, ``alignedLine``, ``fitLines``,
``layoutTable``), checked against the conformance cases whose names begin ``grid``. A setting that is wrong is reported by a message (:class:`GridError`) that
replaces the drawing, as the specification says.
"""
from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from .datascene import finite, js_number

ALIGN = ('left', 'center', 'right', 'justify')
VALIGN = ('top', 'middle', 'bottom')
COLOR = re.compile(r'^(transparent|#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|#[0-9a-fA-F]{8})$')
INF = math.inf


class GridError(Exception):
    """The message that replaces the drawing of a grid whose settings are wrong."""


def bad(message: str) -> Any:
    raise GridError(message)


@dataclass(frozen=True)
class Size:
    mode: str = 'auto'               # fixed, auto or fill
    value: float = 0.0
    min: float = 48.0
    max: float = 320.0
    weight: float = 1.0


AUTO_COLUMN = Size('auto', 0.0, 48.0, 320.0, 1.0)
AUTO_ROW = Size('auto', 0.0, 0.0, INF, 1.0)


@dataclass
class GridFont:
    size: float | None = None
    weight: float | None = None
    color: str | None = None
    family: str | None = None


@dataclass
class GridColumn:
    width: Size | None = None
    align: str | None = None
    valign: str | None = None
    wrap: bool | None = None
    background: str | None = None
    title: str | None = None
    kind: str | None = None
    field: str | None = None


@dataclass
class GridRow:
    height: Size | None = None
    background: str | None = None


@dataclass
class GridCell:
    align: str | None = None
    valign: str | None = None
    background: str | None = None
    color: str | None = None
    rowspan: int | None = None
    colspan: int | None = None


@dataclass
class GridHead:
    font: GridFont
    align: str
    valign: str
    border_color: str
    border_width: float
    border_none: bool
    background: str | None = None
    border_dash: str | None = None
    height: Size = AUTO_ROW
    visible: bool = True


@dataclass
class Hierarchy:
    parent: str
    indent: float
    marker: str
    summary: bool
    collapsed: list[str]


@dataclass
class Grid:
    width: Size | None
    max_width: float
    column_width: Size
    row_height: Size
    wrap: bool
    overflow: str
    max_lines: float
    pad_l: float
    pad_r: float
    pad_t: float
    pad_b: float
    border_none: bool
    line_height: float | None
    gap_x: float
    gap_y: float
    font: GridFont
    align: str
    valign: str
    border_color: str
    border_width: float
    align_set: bool
    valign_set: bool
    header: GridHead
    row_header: GridHead
    row_header_width: Size
    border_dash: str | None = None
    stripe_even: str | None = None
    stripe_odd: str | None = None
    columns: dict[int, GridColumn] = field(default_factory=dict)
    ordered: list[GridColumn] = field(default_factory=list)
    hierarchy: Hierarchy | None = None
    fields: dict[str, GridColumn] = field(default_factory=dict)
    rows: dict[int, GridRow] = field(default_factory=dict)
    cells: dict[str, GridCell] = field(default_factory=dict)
    positional: dict[str, GridCell] = field(default_factory=dict)


@dataclass
class GridDefaults:
    padding: Any = 0
    gap: float = 0.0
    row_min: float = 0.0
    col_min: float | None = None
    align: str | None = None
    valign: str | None = None
    line_height: float | None = None
    head_font: GridFont | None = None
    row_header_font: GridFont | None = None
    border_color: str | None = None
    border_width: float | None = None
    max_lines: float | None = None


# -- reading the settings ----------------------------------------------------------------------------------------------------------------------------------
def _obj(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _array(value: Any) -> list[Any]:
    """A list property as written: a list, or an ``items`` list (the parser's form of ``item`` children); ``empty list`` is none."""
    if isinstance(value, Mapping):
        value = value.get('items') if 'items' in value else None
        if isinstance(value, Mapping):
            return _array(value)
    if value is None or value == ['empty', 'list']:
        return []
    return list(value) if isinstance(value, list) else []


def _num(value: Any) -> bool:
    return finite(value)


def _length(value: Any, what: str, s: float) -> float:
    return value * s if _num(value) and value >= 0 else bad('A grid %s must be a number from 0.' % what)


def _padding(raw: Any, base: Mapping[str, float], s: float) -> dict[str, float]:
    """The padding of a cell is a number (all four sides) or an object of ``x``, ``y``, ``top``, ``right``, ``bottom``, ``left``; a side not given takes ``x`` (left,
    right) or ``y`` (top, bottom), then the default."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        every = _length(raw, 'padding', s)
        return {'l': every, 'r': every, 't': every, 'b': every}
    o = _obj(raw)
    pick = lambda key, along: along if o.get(key) is None else _length(o[key], 'padding', s)
    x = base['x'] * s if o.get('x') is None else _length(o['x'], 'padding', s)
    y = base['y'] * s if o.get('y') is None else _length(o['y'], 'padding', s)
    return {'l': pick('left', x), 'r': pick('right', x), 't': pick('top', y), 'b': pick('bottom', y)}


def _stroke(raw: Mapping[str, Any], s: float) -> tuple[str | None, bool]:
    """A border has a ``style`` (solid, dashed, dotted, none) and a ``dash`` (the length drawn and the length left, replacing the dash of the style)."""
    style = 'solid' if raw.get('style') is None else raw['style'] if raw['style'] in ('solid', 'dashed', 'dotted', 'none') else bad(
        'A grid border style must be solid, dashed, dotted or none.')
    dash = '%s %s' % (js_number(6 * s), js_number(3 * s)) if style == 'dashed' else '%s %s' % (js_number(1 * s), js_number(3 * s)) if style == 'dotted' else None
    if raw.get('dash') is not None:
        d = raw['dash']
        if not isinstance(d, list) or len(d) != 2 or not all(_num(v) and v >= 0 for v in d) or d[0] + d[1] <= 0:
            bad('A grid border dash must be two numbers from 0, the length drawn and the length left.')
        dash = '%s %s' % (js_number(d[0] * s), js_number(d[1] * s))
    return (None if dash is None or style == 'none' else dash), style == 'none'


def _colour(value: Any) -> str:
    return value if isinstance(value, str) and COLOR.match(value) else bad('A grid colour must be #rgb, #rrggbb, #rrggbbaa or transparent.')


def _across(value: Any) -> str:
    return value if value in ALIGN else bad('Alignment must be left, center, right or justify.')


def _down(value: Any) -> str:
    return value if value in VALIGN else bad('Vertical alignment must be top, middle or bottom.')


def _size(raw: Any, fallback: Size, s: float) -> Size:
    """A size: a number (fixed), ``auto``, ``fill`` or ``{mode, value, min, max, weight}``; ``fallback`` supplies what is not written."""
    if raw is None:
        return fallback
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return dataclasses.replace(fallback, mode='fixed', value=raw * s) if _num(raw) and raw > 0 else bad('A grid size must be a positive number, auto, fill or an object.')
    if raw == 'auto' or raw == 'fill':
        return dataclasses.replace(fallback, mode='fill', max=INF) if raw == 'fill' else dataclasses.replace(fallback, mode='auto')
    if not isinstance(raw, Mapping):
        return bad('A grid size must be a positive number, auto, fill or an object.')
    mode = fallback.mode if raw.get('mode') is None else raw['mode']
    if mode not in ('fixed', 'auto', 'fill'):
        return bad('A grid size mode must be fixed, auto or fill.')
    weight = fallback.weight if raw.get('weight') is None else raw['weight'] if _num(raw['weight']) and raw['weight'] > 0 else bad('A grid weight must be a positive number.')
    result = Size(mode, fallback.value if raw.get('value') is None else _length(raw['value'], 'size', s),
                  fallback.min if raw.get('min') is None else _length(raw['min'], 'size', s),
                  (INF if mode == 'fill' else fallback.max) if raw.get('max') is None else _length(raw['max'], 'size', s), weight)
    if result.mode == 'fixed' and not result.value > 0:
        return bad('A fixed grid size needs a positive value.')
    if result.min > result.max:
        return bad('A grid size has its minimum above its maximum.')
    return result


def _font(raw: Any, base: GridFont) -> GridFont:
    if raw is None:
        return base
    o = _obj(raw)
    result = dataclasses.replace(base)
    if o.get('size') is not None:
        result.size = o['size'] if _num(o['size']) and o['size'] > 0 else bad('A grid font size must be a positive number.')
    if o.get('weight') is not None:
        result.weight = o['weight'] if _num(o['weight']) and 100 <= o['weight'] <= 900 else bad('A grid font weight must be 100 to 900.')
    if o.get('color') is not None:
        result.color = _colour(o['color'])
    if o.get('family') is not None:
        result.family = o['family'] if isinstance(o['family'], str) else ''
    return result


def _head(raw: Any, base: GridFont, defaults: Mapping[str, str], s: float) -> GridHead:
    o = _obj(raw)
    border = _obj(o.get('border'))
    dash, none = _stroke(border, s)
    result = GridHead(font=_font(o.get('font'), base), align=defaults['align'] if o.get('align') is None else _across(o['align']),
                      valign=defaults['valign'] if o.get('valign') is None else _down(o['valign']),
                      border_color='#cbd5e1' if border.get('color') is None else _colour(border['color']),
                      border_width=1.5 if border.get('width') is None else _length(border['width'], 'border width', 1), border_none=none)
    result.border_dash = dash
    if o.get('background') is not None:
        result.background = _colour(o['background'])
    return result


def _spans(c: Mapping[str, Any]) -> dict[str, int]:
    out: dict[str, int] = {}
    for key in ('rowspan', 'colspan'):
        if c.get(key) is not None:
            v = c[key]
            out[key] = int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer() and v >= 1 else bad('A grid span must be a whole number from 1.')
    return out


def read_grid(raw: Any, s: float, defaults: GridDefaults) -> Grid | str:
    """Read ``projection.options.grid``: the grid, or the message of the first thing wrong."""
    try:
        return _parse(raw, s, defaults)
    except GridError as error:
        return str(error)


def _parse(raw: Any, s: float, defaults: GridDefaults) -> Grid:
    o = _obj(raw)
    header, borders, stripes = _obj(o.get('header')), _obj(o.get('borders')), _obj(o.get('stripes'))
    column_width = _size(o.get('column_width'), AUTO_COLUMN if defaults.col_min is None else dataclasses.replace(AUTO_COLUMN, min=defaults.col_min * s), s)
    row_height = _size(o.get('row_height'), dataclasses.replace(AUTO_ROW, min=defaults.row_min * s), s)
    width = None if o.get('width') is None or o.get('width') == 'auto' else _size(o['width'], AUTO_ROW, s)
    gap = {'x': o['gap'], 'y': o['gap']} if isinstance(o.get('gap'), (int, float)) and not isinstance(o.get('gap'), bool) else _obj(o.get('gap'))
    base_align, base_valign = defaults.align or 'left', defaults.valign or 'top'
    align = base_align if o.get('align') is None else _across(o['align'])
    valign = base_valign if o.get('valign') is None else _down(o['valign'])
    pad = {'x': defaults.padding, 'y': defaults.padding} if isinstance(defaults.padding, (int, float)) else defaults.padding
    sides = _padding(o.get('padding'), pad, s)
    dash, none = _stroke(borders, s)
    ordered: list[GridColumn] = []
    columns: dict[int, GridColumn] = {}
    fields: dict[str, GridColumn] = {}
    rows: dict[int, GridRow] = {}
    cells: dict[str, GridCell] = {}
    positional: dict[str, GridCell] = {}
    for item in _array(o.get('columns')):
        c = _obj(item)
        index, name = c.get('index'), c.get('field')
        if index is None and name is None:
            bad('A grid column needs an index or a field.')
        if index is not None and (not isinstance(index, (int, float)) or isinstance(index, bool) or not float(index).is_integer() or index < 0 or int(index) in columns):
            bad('A grid column needs a distinct index from 0.')
        if name is not None and (not isinstance(name, str) or not name or name in fields):
            bad('A grid column needs a distinct field.')
        entry = GridColumn()
        if c.get('width') is not None or c.get('min_width') is not None or c.get('max_width') is not None:
            sized = _size(c.get('width'), column_width, s)
            if c.get('min_width') is not None:
                sized = dataclasses.replace(sized, min=_length(c['min_width'], 'size', s))
            if c.get('max_width') is not None:
                sized = dataclasses.replace(sized, max=_length(c['max_width'], 'size', s))
            if sized.min > sized.max:
                bad('A grid size has its minimum above its maximum.')
            entry.width = sized
        if c.get('align') is not None:
            entry.align = _across(c['align'])
        if c.get('valign') is not None:
            entry.valign = _down(c['valign'])
        if isinstance(c.get('wrap'), bool):
            entry.wrap = c['wrap']
        if c.get('background') is not None:
            entry.background = _colour(c['background'])
        if isinstance(c.get('title'), str):
            entry.title = c['title']
        if c.get('kind') is not None:
            entry.kind = c['kind'] if c['kind'] in ('text', 'hierarchy', 'progress_ring', 'percent') else bad(
                'A grid column kind must be text, hierarchy, progress_ring or percent.')
        if isinstance(name, str):
            entry.field = name
        ordered.append(entry)
        if index is not None:
            columns[int(index)] = entry
        if name is not None:
            fields[name] = entry
    for item in _array(o.get('rows')):
        r = _obj(item)
        index = r.get('index')
        if not isinstance(index, (int, float)) or isinstance(index, bool) or not float(index).is_integer() or index < 0 or int(index) in rows:
            bad('A grid row needs a distinct index from 0.')
        row = GridRow()
        if r.get('height') is not None:
            row.height = _size(r['height'], row_height, s)
        if r.get('background') is not None:
            row.background = _colour(r['background'])
        rows[int(index)] = row
    for item in _array(o.get('cells')):
        c = _obj(item)
        ident = c.get('id') if isinstance(c.get('id'), str) else ''
        place = '%s:%s' % (js_number(c['row']), js_number(c['column'])) if _num(c.get('row')) and _num(c.get('column')) else ''
        if not ident and not place:
            bad('A grid cell needs an id or a row and a column.')
        if (ident and ident in cells) or (place and place in positional):
            bad('A grid cell needs a distinct id.')
        cell = GridCell(**_spans(c))
        if c.get('align') is not None:
            cell.align = _across(c['align'])
        if c.get('valign') is not None:
            cell.valign = _down(c['valign'])
        if c.get('background') is not None:
            cell.background = _colour(c['background'])
        if c.get('color') is not None:
            cell.color = _colour(c['color'])
        if ident:
            cells[ident] = cell
        if place:
            positional[place] = cell
    if o.get('line_height') is None:
        line_height = defaults.line_height
    else:
        line_height = o['line_height'] if _num(o['line_height']) and 1 <= o['line_height'] <= 5 else bad('A grid line height must be from 1 to 5 times the font size.')
    head = _head(header, defaults.head_font or GridFont(size=14, weight=700), {'align': 'left', 'valign': 'top'}, s)
    head.height = _size(header.get('height'), AUTO_ROW, s)
    head.visible = header.get('visible') is not False
    row_header = _head(o.get('row_header'), defaults.row_header_font or GridFont(size=13, weight=600), {'align': 'left', 'valign': 'middle'}, s)
    result = Grid(
        width=width, max_width=INF if o.get('max_width') is None else _length(o['max_width'], 'width', s), column_width=column_width, row_height=row_height,
        wrap=o.get('wrap') is not False, overflow='clip' if o.get('overflow') == 'clip' else 'ellipsis',
        max_lines=(INF if defaults.max_lines is None else defaults.max_lines) if o.get('max_lines') is None else (o['max_lines'] if _num(o['max_lines']) else INF),
        pad_l=sides['l'], pad_r=sides['r'], pad_t=sides['t'], pad_b=sides['b'], border_none=none, line_height=line_height,
        gap_x=(defaults.gap if gap.get('x') is None else _length(gap['x'], 'gap', 1)) * s, gap_y=(defaults.gap if gap.get('y') is None else _length(gap['y'], 'gap', 1)) * s,
        font=_font(o.get('font'), GridFont()), align=align, valign=valign, align_set=o.get('align') is not None, valign_set=o.get('valign') is not None,
        border_color=(defaults.border_color or '#94a3b8') if borders.get('color') is None else _colour(borders['color']),
        border_width=(1 if defaults.border_width is None else defaults.border_width) if borders.get('width') is None else _length(borders['width'], 'border width', 1),
        header=head, row_header=row_header, row_header_width=_size(_obj(o.get('row_header')).get('width'), column_width, s),
        columns=columns, ordered=ordered, fields=fields, rows=rows, cells=cells, positional=positional)
    result.border_dash = dash
    if o.get('hierarchy') is not None:
        h = _obj(o['hierarchy'])
        if not isinstance(h.get('parent'), str) or not h['parent']:
            bad('A grid hierarchy needs the field that names the parent.')
        result.hierarchy = Hierarchy(h['parent'], 16 if h.get('indent') is None else _length(h['indent'], 'indent', 1), 'none' if h.get('marker') == 'none' else 'triangle',
                                     h.get('summary') is not False, [str(v) for v in _array(h.get('collapsed'))])
    if stripes.get('even') is not None:
        result.stripe_even = _colour(stripes['even'])
    if stripes.get('odd') is not None:
        result.stripe_odd = _colour(stripes['odd'])
    return result


# -- the width of the tracks (section 3) -------------------------------------------------------------------------------------------------------------------
@dataclass
class TrackNeed:
    """One panel's need across the tracks it covers: ``natural`` its widest unwrapped line, ``word`` its widest word, each plus the padding."""
    column: int
    colspan: int
    natural: float
    word: float


def track_widths(specs: Sequence[Size], needs: Sequence[TrackNeed], gap: float, target: float | None, max_width: float) -> list[float]:
    n = len(specs)
    width = [0.0] * n
    floor = [0.0] * n
    ceiling = [INF] * n
    flexible = lambda i: specs[i].mode == 'fill' and target is not None             # with no width to fill, a ``fill`` track is an ``auto`` one
    for i in range(n):
        spec = specs[i]
        own = [need for need in needs if need.colspan == 1 and need.column == i]
        natural = max([0.0, *[need.natural for need in own]])
        word = max([0.0, *[need.word for need in own]])
        if spec.mode == 'fixed':
            width[i] = floor[i] = ceiling[i] = spec.value
        else:
            floor[i] = max(spec.min, word)
            ceiling[i] = max(spec.max, floor[i])
            width[i] = max(floor[i], min(natural, spec.max))
    # a panel across several tracks asks for the missing width to be shared equally among the tracks that can still grow
    for need in sorted((n_ for n_ in needs if n_.colspan > 1), key=lambda n_: n_.colspan):
        tracks = [need.column + k for k in range(need.colspan)]
        room = lambda i: 0.0 if specs[i].mode == 'fixed' else ceiling[i] - width[i]
        span = lambda: sum(width[i] for i in tracks) + gap * (need.colspan - 1)
        missing = min(need.natural, sum(width[i] if specs[i].mode == 'fixed' else ceiling[i] for i in tracks) + gap * (need.colspan - 1)) - span()
        for _ in range(len(tracks)):
            if not missing > 1e-9:
                break
            open_ = [i for i in tracks if room(i) > 1e-9]
            if not open_:
                break
            share = missing / len(open_)
            for i in open_:
                grow = min(share, room(i))
                width[i] += grow
                missing -= grow
        hard = need.word - span()                       # the hard need (a word, a child view) is met even beyond the maximum
        free = [i for i in tracks if specs[i].mode != 'fixed']
        if hard > 1e-9 and free:
            for i in free:
                width[i] += hard / len(free)
                ceiling[i] = max(ceiling[i], width[i])
    total = lambda: sum(width) + gap * max(0, n - 1)
    fill = [i for i in range(n) if flexible(i)]                    # ``fill`` tracks share what the others leave, by weight, within their floor and ceiling
    if fill:
        others = sum(width[i] for i in range(n) if not flexible(i))
        remaining = max(0.0, min(target, max_width) - gap * (n - 1) - others)
        open_ = list(fill)
        for i in fill:
            width[i] = floor[i]
        again = True
        while again and open_:
            again = False
            weights = sum(specs[i].weight for i in open_)
            for i in open_:
                share = remaining * specs[i].weight / weights
                if share < floor[i] - 1e-9:
                    remaining -= floor[i]
                    open_ = [j for j in open_ if j != i]
                    again = True
                    break
                if share > ceiling[i] + 1e-9:
                    width[i] = ceiling[i]
                    remaining -= ceiling[i]
                    open_ = [j for j in open_ if j != i]
                    again = True
                    break
            if not again:
                weights2 = sum(specs[i].weight for i in open_)
                for i in open_:
                    width[i] = remaining * specs[i].weight / weights2
    limit = min(INF if target is None else target, max_width)
    if total() > limit + 1e-9:
        excess = total() - limit
        give = [0.0 if specs[i].mode == 'fixed' or flexible(i) else max(0.0, w - floor[i]) for i, w in enumerate(width)]
        room_total = sum(give)
        if room_total > 0:
            take = min(excess, room_total)
            for i in range(n):
                width[i] -= give[i] / room_total * take
    return width


# -- text ---------------------------------------------------------------------------------------------------------------------------------------------------
Measure = Callable[..., float]          # measure(text, size, weight) -> width


def ellipsize(measure: Measure, text: str, width: float, size: float, keep_end: bool = False, weight: float = 400) -> str:
    """Cut a line to ``width`` with a closing ellipsis (or, with ``keep_end``, make sure it ends with one)."""
    base = re.sub(r'\s*…$', '', text) if keep_end else text
    if not keep_end and measure(base, size, weight) <= width:
        return base
    cut = base
    while cut and measure(cut.rstrip() + '…', size, weight) > width:
        cut = cut[:-1]
    return cut.rstrip() + '…'


def aligned_line(measure: Measure, text: str, x: float, width: float, align: str, last: bool, baseline: float, size: float, style: Mapping[str, Any] | None = None,
                 weight: float = 400, make: Callable[..., dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """One line of text in a box ``x .. x + width``: left, centred, right or justified (the words spread so the line fills the width; not the last line)."""
    style = dict(style or {})
    make = make or _label
    if not text:
        return []
    if align == 'justify' and not last:
        words = [w for w in text.split(' ') if w]
        natural = measure(text, size, weight)
        if len(words) > 1 and natural < width:
            space = measure(' ', size, weight)
            spread = (width - sum(measure(w, size, weight) for w in words)) / (len(words) - 1)
            cursor = x
            out = []
            for word in words:
                out.append(make(word, cursor, baseline, size, style))
                cursor += measure(word, size, weight) + max(space, spread)
            return out
    if align == 'center':
        return [make(text, x + width / 2, baseline, size, {**style, 'text-anchor': 'middle'})]
    if align == 'right':
        return [make(text, x + width, baseline, size, {**style, 'text-anchor': 'end'})]
    return [make(text, x, baseline, size, style)]


def _label(value: str, x: float, y: float, size: float, style: Mapping[str, Any]) -> dict[str, Any]:
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': 'sans', 'style': {'font-size': size, **style}}]}


def fit_lines(measure: Measure, grid: Any, text: str, space: float, size: float, weight: float = 400, *, wrap: bool | None = None) -> list[str]:
    """The lines of a text in a cell ``space`` wide (section 4): wrapped, or one line cut with an ellipsis; at most ``max_lines``. A line fits when it is no wider than
    the cell plus a thousandth."""
    from .data_surfaces import wrap_cell
    do_wrap = grid.wrap if wrap is None else wrap
    width = space + 0.001
    meas = lambda value: measure(value, size, weight)
    paragraphs = re.split(r'\r?\n', text)
    body = [line for paragraph in paragraphs for line in (wrap_cell(paragraph, max(1.0, width), meas, 500) if paragraph else [''])] if do_wrap else paragraphs
    fitted = body if do_wrap or grid.overflow == 'clip' else [ellipsize(measure, line, width, size, False, weight) for line in body]
    if len(fitted) > grid.max_lines:
        kept = fitted[:int(grid.max_lines)]
        kept[-1] = ellipsize(measure, kept[-1] + ' …', width, size, True, weight)
        return kept
    return fitted


_WORD_SPLIT = re.compile(r'(?<=/)')


def _words(text: str) -> list[str]:
    return [piece for word in re.split(r'\s+', text) for piece in _WORD_SPLIT.split(word) if piece]


def text_needs(measure: Measure, text: str, size: float, weight: float) -> tuple[float, float]:
    """The widest line of a text written on one line per paragraph, and its widest word."""
    natural = max([0.0, *[measure(line, size, weight) for line in re.split(r'\r?\n', text)]])
    word = max([0.0, *[measure(w, size, weight) for w in _words(text)]])
    return natural, word


# -- a grid of cells (a table, a matrix) -------------------------------------------------------------------------------------------------------------------
@dataclass
class TableCell:
    """A cell: its place, its merge, its text and the font it is drawn in."""
    row: int
    column: int
    rowspan: int
    colspan: int
    text: str
    size: float
    weight: float
    line_height: float
    wrap: bool | None = None
    indent: float = 0.0


@dataclass
class TableSpec:
    columns: int
    rows: int
    cells: Sequence[TableCell]
    specs: Sequence[Size]
    row_spec: Callable[[int], Size]
    target: float | None
    pad_l: float
    pad_r: float
    pad_t: float
    pad_b: float
    gap_x: float
    gap_y: float
    min_height: float | None = None


@dataclass
class TableLayout:
    widths: list[float]
    heights: list[float]
    lines: list[list[str]]


def outline_colour(grid: Grid) -> str:
    """The stroke of the outline of a cell: ``none`` is no stroke."""
    return 'none' if grid.border_none else grid.border_color


def outline_paint(grid: Grid) -> dict[str, Any]:
    return {'stroke-width': grid.border_width, **({} if grid.border_dash is None else {'stroke-dasharray': grid.border_dash})}


def rule_paint(head: GridHead) -> dict[str, Any]:
    """The paint of the rule under a heading (``header.border``)."""
    return {'stroke-width': head.border_width, **({} if head.border_dash is None else {'stroke-dasharray': head.border_dash})}


def layout_table(measure: Measure, grid: Grid, spec: TableSpec) -> TableLayout:
    """Sections 3 and 5 for a grid of cells: the width of every column, the height of every row and the lines of every cell."""
    needs = []
    for cell in spec.cells:
        natural, word = text_needs(measure, cell.text, cell.size, cell.weight)
        wrap = grid.wrap if cell.wrap is None else cell.wrap
        pad = spec.pad_l + spec.pad_r
        needs.append(TrackNeed(cell.column, cell.colspan, natural + cell.indent + pad, (word if wrap else natural) + cell.indent + pad))
    widths = track_widths(spec.specs, needs, spec.gap_x, spec.target, grid.max_width)
    lines = []
    for cell in spec.cells:
        wide = sum(widths[cell.column:cell.column + cell.colspan]) + spec.gap_x * (cell.colspan - 1)
        lines.append(fit_lines(measure, grid, cell.text, wide - (spec.pad_l + spec.pad_r) - cell.indent, cell.size, cell.weight, wrap=cell.wrap))
    heights = []
    for row in range(spec.rows):
        size = spec.row_spec(row)
        heights.append(size.value if size.mode == 'fixed' else size.min)
    for i in sorted(range(len(spec.cells)), key=lambda k: (spec.cells[k].rowspan, k)):
        cell = spec.cells[i]
        covered = [cell.row + k for k in range(cell.rowspan)]
        flexible = [row for row in covered if spec.row_spec(row).mode != 'fixed']
        needed = max(1, len(lines[i])) * cell.line_height + (spec.pad_t + spec.pad_b)
        existing = sum(heights[row] for row in covered) + spec.gap_y * (cell.rowspan - 1)
        extra = max(0.0, needed - existing)
        if flexible:
            for row in flexible:
                heights[row] += extra / len(flexible)
    for row, height in enumerate(heights):
        size = spec.row_spec(row)
        if size.mode == 'auto' and height > size.max:
            heights[row] = size.max
    total = sum(heights) + spec.gap_y * max(0, spec.rows - 1)
    flexible_rows = [row for row in range(len(heights)) if spec.row_spec(row).mode != 'fixed']
    if (spec.min_height or 0) > total and flexible_rows:
        for row in flexible_rows:
            heights[row] += ((spec.min_height or 0) - total) / len(flexible_rows)
    return TableLayout(widths, heights, lines)


def gantt_only(grid: Grid) -> bool:
    """What belongs to the gantt chart alone: a column kind or a hierarchy (section 14)."""
    return grid.hierarchy is not None or any(column.kind is not None for column in grid.ordered)


GANTT_ONLY = 'A column kind and a hierarchy belong to timeline.gantt@1.'
