##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the causal-loop, circular-returns, stock-and-flow, stakeholder, Wardley and supply-chain maps share.

Their chapters (``rendering-causal-loop.md``, ``rendering-circular-returns.md``, ``rendering-stock-flow.md``, ``rendering-stakeholder-map.md``,
``rendering-wardley-map.md``, ``rendering-scor-map.md``) use the same small parts: numbers rounded half up, a box edge on a line, an arrowhead, a table
cell, a block of wrapped lines, the caption strip and the notes at the right. Text is counted by the label estimate of ``rendering-labels.md`` (section 2),
never by the font."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_support import clean_text, note_card, note_column, squash_text

Point = tuple[float, float]
SLATE, RULE, STRIP, PALE = '#64748b', '#cbd5e1', '#f8fafc', '#f1f5f9'
LINE_GREY = '#94a3b8'


# ---- numbers and text ------------------------------------------------------------------------------------------------------------------------------------

def half_up(value: float, places: int = 2) -> float:
    """Rounded to ``places`` decimals, a half up."""
    scale = 10 ** places
    return math.floor(value * scale + 0.5) / scale


def plural(n: int, one: str, many: str | None = None) -> str:
    return '%d %s' % (n, one if n == 1 else many or one + 's')


def widest_word(text: str, size: float) -> float:
    """The estimate of the widest word of a text (0 when it has none)."""
    return max((s.estimate(word, size) for word in text.split()), default=0.0)


def whole(text: str, size: float) -> int:
    """The estimate of a whole text, rounded up."""
    return math.ceil(s.estimate(text, size))


def wrapped(texts: Sequence[str], limit: float, size: float) -> list[str]:
    """Every text wrapped at the limit, one after the other."""
    return [row for text in texts for row in s.wrap(text, limit, size)]


# ---- records ---------------------------------------------------------------------------------------------------------------------------------------------

def written_title(record: parse.Record) -> str:
    """The title as written; empty when none is (the chapters say what stands in its place)."""
    return clean_text(record.props.get('title'))


def ends_of(relation: parse.Record) -> tuple[str | None, str | None]:
    ends = list(relation.endpoints)
    return (ends[0] if ends else None, ends[1] if len(ends) > 1 else None)


def report(issues: Sequence[Mapping[str, Any]], view: parse.Record, diagnostics: list[dict[str, Any]]) -> None:
    """The issues of an analysis as diagnostics; one about no record in particular points at the view."""
    diagnostics.extend({**issue, 'target': issue['target'] if issue.get('target') is not None else view.id} for issue in issues)


# ---- geometry --------------------------------------------------------------------------------------------------------------------------------------------

def unit(a: Point, b: Point) -> Point:
    """The unit vector from ``a`` to ``b`` (0, 0 when they are the same point)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = math.hypot(dx, dy)
    return (dx / length, dy / length) if length else (0.0, 0.0)


def edge_point(centre: Point, width: float, height: float, toward: Point) -> Point:
    """Where the line from the centre of a box to ``toward`` leaves the box, rounded."""
    dx, dy = toward[0] - centre[0], toward[1] - centre[1]
    t = min(width / 2 / abs(dx) if dx else math.inf, height / 2 / abs(dy) if dy else math.inf)
    if t == math.inf:
        return centre
    return half_up(centre[0] + dx * t), half_up(centre[1] + dy * t)


def arrow_head(tip: Point, along: Point, length: float, half: float, colour: str, width: float = 1) -> s.Prim:
    """A filled triangle whose point is ``tip``, for a line that arrives along the unit vector ``along``."""
    bx, by = tip[0] - length * along[0], tip[1] - length * along[1]
    nx, ny = -along[1] * half, along[0] * half
    return s.polygon([tip, (half_up(bx + nx), half_up(by + ny)), (half_up(bx - nx), half_up(by - ny))], colour, colour, width)


def extent(points: Sequence[Point]) -> tuple[float, float, float, float]:
    """The box (x, y, width, height) around the points."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


# ---- parts -----------------------------------------------------------------------------------------------------------------------------------------------

def caption_strip(text: str, left: float, top: float, exact: bool = False) -> dict[str, Any]:
    """The caption: a strip 28 high, as wide as the text's estimate at 13 (rounded up unless ``exact``) and 16."""
    width = (s.estimate(text, 13) if exact else whole(text, 13)) + 16
    return s.item('view', (left, top, width, 28.0), [s.rounded(left, top, width, 28.0, STRIP, LINE_GREY, 6, 1), s.label(text, left + 8, top + 19, 13,
            **{'font-weight': 600})])


def line_block(rows: Sequence[str], left: float, top: float, width: float, size: float = 11, step: float = 14, **extra: Any) -> dict[str, Any]:
    """Lines one under the other; the block is ``step`` for each line and 4 high."""
    return s.item('view', (left, top, width, step * len(rows) + 4), [s.label(row, left, top + size + step * i, size, **extra) for i, row in enumerate(rows)
                                                                     if row])


def sheet_table(title: str, heads: Sequence[str], rows: Sequence[Sequence[str]], left: float, top: float) -> tuple[list[dict[str, Any]], float, float]:
    """A table under a heading: the heading, the header row and one item for each row. A column is as wide as its widest text up to 240, at least its widest
    word and at least 64; cells wrap. Returns the items, the width and the bottom."""
    widths = []
    for i, head in enumerate(heads):
        texts = [(head, 11.0)] + [(row[i], 12.0) for row in rows if row[i]]
        widths.append(max(64.0, 12 + max(math.ceil(widest_word(t, size)) for t, size in texts), min(240.0, 12 + max(whole(t, size) for t, size in texts))))
    total = sum(widths)
    out = [s.item('view', (left, top, whole(title, 15), 19.0), [s.label(title, left, top + 15, 15, **{'font-weight': 700})])]
    y = top + 21
    for n, row in enumerate([heads, *rows]):
        size, step, least, fill, extra = (11.0, 14.0, 24.0, PALE, {'font-weight': 700}) if n == 0 else (12.0, 15.0, 28.0, '#ffffff', {})
        cells = [s.wrap(text, w - 12, size) for text, w in zip(row, widths)]
        height = max(least, 12 + step * max(len(lines) for lines in cells))
        prims: list[dict[str, Any]] = []
        x = left
        for lines, w in zip(cells, widths):
            prims.append(s.rounded(x, y, w, height, fill, RULE, 4, 1))
            prims += [s.label(text, x + 6, y + 6 + size + step * j, size, **extra) for j, text in enumerate(lines) if text]
            x += w
        out.append(s.item('view', (left, y, total, height), prims))
        y += height
    return out, total, y


def sheet_list(title: str, entries: Sequence[str], left: float, top: float, width: float) -> dict[str, Any]:
    """A list under a heading: each entry 12 in, wrapped at the width less 24, 2 apart."""
    prims, at = [s.label(title, left, top + 15, 15, **{'font-weight': 700})], top + 21
    for entry in entries:
        lines = s.wrap(entry, width - 24, 11)
        prims += [s.label(line, left + 12, at + 11 + 14 * j, 11) for j, line in enumerate(lines)]
        at += 14 * len(lines) + 2
    return s.item('view', (left, top, width, at - top), prims)


def moved_notes(view: parse.Record, elements: Sequence[parse.Record], x: float, top: float) -> list[dict[str, Any]]:
    """The notes at the right of the drawing: 220 wide, as high as their own card, 20 apart."""
    return note_column(view, [r for r in elements if r.role == 'note'], x, top)


def grid_notes(view: parse.Record, elements: Sequence[parse.Record]) -> list[dict[str, Any]]:
    """The notes of a view that has nothing else to draw: each stands where the view's own grid (or its written position) puts it."""
    from . import scene as host
    appearance = {u['target']: u['props'] for u in view.uses}
    settings = host._layout_settings(view.props, str(view.props.get('profile') or view.role))
    columns = max(1, settings.columns)
    out: list[dict[str, Any]] = []
    for index, record in enumerate(elements):
        if record.role != 'note':
            continue
        own = appearance.get(record.id, {})
        place = own.get('position')
        x = 32.0 + (index % columns) * (s.CELL[0] + settings.gap)
        y = 64.0 + (index // columns) * (s.CELL[1] + settings.row_gap)
        if isinstance(place, Mapping) and host._num(place.get('x')) is not None and host._num(place.get('y')) is not None:
            x, y = float(place['x']), float(place['y'])
        prims, height = note_card(host._card_spec(record, own, view.props, None), x, y)
        out.append(s.item(record.id, (x, y, prims[0]['bounds']['width'], height), prims))
    return out


__all__ = ['LINE_GREY', 'PALE', 'Point', 'RULE', 'SLATE', 'STRIP', 'arrow_head', 'caption_strip', 'clean_text', 'edge_point', 'ends_of', 'extent', 'grid_notes',
           'half_up',
           'line_block', 'moved_notes', 'plural', 'report', 'sheet_list', 'sheet_table', 'squash_text',
           'unit', 'whole', 'widest_word', 'wrapped', 'written_title']
