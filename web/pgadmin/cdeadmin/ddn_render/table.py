##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The table in the body of a card (DDN rendering part 4, ``rendering-tables.md``): column widths, whether it fits, cells cut into lines, row heights, painting.

Notes (section 6, Markdown blocks) are not here; the card draws a plain note. All measurement is :mod:`fonts` text width, so a table is the size the reference draws it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from . import fonts
from .card import ELLIPSIS, LINE_BREAK, TEXT_COLOUR, _words, cut_with_ellipsis

HEADER_FILL = '#eef2f6'
CELL_STROKE = '#d4dbe3'
FIT_SQUARE = {'fill': '#9ca3af', 'stroke': '#4b5563'}
DEFAULT_MAX_LINES = 6


@dataclass
class Column:
    id: str
    label: str = ''
    percentage: float | None = None
    min_chars: int | None = None
    max_chars: int | None = None
    max_lines: int | None = None
    alignment: str = 'lt'


@dataclass
class TableSpec:
    columns: Sequence[Column]
    rows: Sequence[Sequence[Any]]
    header: bool = True
    min_chars: int = 1
    max_lines: int = DEFAULT_MAX_LINES
    fixed: bool = False                      # a fixed-size table (declared card size): over-long words are cut with an ellipsis
    font: str = 'sans'
    size: float = 16
    colour: str = TEXT_COLOUR
    style: Mapping[str, Any] = field(default_factory=dict)


def cell_text(value: Any) -> str:
    """A data value as text: ``None`` is empty, an object is its JSON, any other newline is a space (U+2028 stays a line break)."""
    if value is None:
        return ''
    if isinstance(value, (dict, list)):
        import json
        return json.dumps(value, ensure_ascii=False)
    return re.sub(r'\r\n?|\n', ' ', str(value))


def shares(columns: Sequence[Column]) -> list[float]:
    """Section 2, steps 1 to 3: each column's share of 100 percent."""
    given = [c.percentage for c in columns]
    values = [float(p) if p is not None else None for p in given]
    total = sum(v for v in values if v is not None)
    while total > 100 + 1e-9:                                   # the greatest are lowered to the next greatest, sharing the excess equally
        top = max(v for v in values if v is not None)
        at_top = [i for i, v in enumerate(values) if v == top]
        lower = [v for v in values if v is not None and v < top]
        floor = max(lower) if lower else 0.0
        excess = total - 100
        cut = min(top - floor, excess / len(at_top))
        for i in at_top:
            values[i] -= cut
        total -= cut * len(at_top)
    automatic = [i for i, v in enumerate(values) if v is None]
    if automatic:
        for i in automatic:
            values[i] = (100 - total) / len(automatic)
    elif total < 100 and values:
        values[-1] += 100 - total
    return [float(v) for v in values]


def column_needs(spec: TableSpec) -> list[float]:
    """Each column's need: the longest word in any of its cells and its heading, plus 16."""
    m = lambda text: fonts.text_width(text, spec.font, spec.size, 400)
    heading = lambda text: fonts.text_width(text, spec.font, spec.size, 600)
    needs = []
    for i, column in enumerate(spec.columns):
        longest = max((heading(w) for w in _words((column.label or column.id).replace(LINE_BREAK, ' '))), default=0.0) if spec.header else 0.0
        for row in spec.rows:
            if i < len(row):
                longest = max([longest] + [m(w) for w in _words(cell_text(row[i]).replace(LINE_BREAK, ' '))])
        needs.append(longest + 16)
    return needs


def widths(spec: TableSpec, total: float) -> list[float]:
    """Column widths for a table ``total`` wide (section 2), widened to each column's need unless the table is fixed."""
    result = [total * s / 100 for s in shares(spec.columns)]
    if spec.fixed:
        return result
    needs = column_needs(spec)
    for _ in range(len(result)):
        short = [i for i, w in enumerate(result) if w < needs[i] - 1e-9]
        if not short:
            break
        missing = sum(needs[i] - result[i] for i in short)
        surplus = {i: result[i] - needs[i] for i in range(len(result)) if result[i] > needs[i]}
        pool = sum(surplus.values())
        if pool <= 0:
            break
        take = min(missing, pool)
        for i in short:
            result[i] = needs[i] if take >= missing else result[i] + (needs[i] - result[i]) * (take / missing)
        for i, extra in surplus.items():
            result[i] -= take * extra / pool
    return result


def table_need(spec: TableSpec) -> float:
    """The card width the table asks for (card chapter section 2): the sum of each column's longest word plus 16."""
    return sum(column_needs(spec))


def fits(spec: TableSpec, column_widths: Sequence[float]) -> bool:
    z = fonts.text_width('0', spec.font, spec.size, 400)
    for column, width in zip(spec.columns, column_widths):
        if width < z * max(1, column.min_chars if column.min_chars is not None else spec.min_chars) + 16 - 1e-9:
            return False
    return True


def cut_cell(text: str, width: float, measure: Callable[[str], float], max_lines: int, clip_words: bool) -> list[str]:
    """A cell's lines: between words or after a slash; a word wider than the cell stays whole (cut with an ellipsis when ``clip_words``); the last line ends in an
    ellipsis when more lines were dropped."""
    lines: list[str] = []
    for part in text.split(LINE_BREAK):
        current, gap = '', False
        for word in _words(part):
            candidate = current + (' ' if gap and current else '') + word
            if current and measure(candidate) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
            gap = not word.endswith('/')
            if clip_words and measure(current) > width and ' ' not in current:
                current = cut_with_ellipsis(current, width, measure)
        lines.append(current)
    cap = max(1, int(max_lines))
    if len(lines) > cap:
        lines = lines[:cap]
        lines[-1] = cut_with_ellipsis(lines[-1], width, measure, force=True)
    return lines or ['']


def layout(spec: TableSpec, total: float) -> dict[str, Any]:
    """Sections 3 and 4: column widths, whether it fits, every cell's lines and every row's height."""
    column_widths = widths(spec, total)
    if not fits(spec, column_widths):
        return {'fits': False, 'widths': column_widths, 'body': 40.0, 'rows': []}
    line_height = 1.3 * spec.size
    z = fonts.text_width('0', spec.font, spec.size, 400)
    out_rows = []
    all_rows = ([[c.label or c.id for c in spec.columns]] if spec.header else []) + [list(r) for r in spec.rows]
    for index, row in enumerate(all_rows):
        header = spec.header and index == 0
        cells = []
        for i, column in enumerate(spec.columns):
            raw = cell_text(row[i]) if i < len(row) else ''
            width = column_widths[i] - 16
            if column.max_chars:
                width = min(width, z * column.max_chars)
            measure = (lambda t: fonts.text_width(t, spec.font, spec.size, 600)) if header else (lambda t: fonts.text_width(t, spec.font, spec.size, 400))
            cap = column.max_lines or spec.max_lines
            cells.append(cut_cell(raw, width, measure, cap, spec.fixed or bool(column.max_chars)))
        height = max(1, max(len(c) for c in cells)) * line_height + 8
        out_rows.append({'header': header, 'cells': cells, 'height': height})
    return {'fits': True, 'widths': column_widths, 'body': sum(r['height'] for r in out_rows), 'rows': out_rows, 'line_height': line_height}


def paint(spec: TableSpec, laid: Mapping[str, Any], top: float, left: float = 0.0, header_top: float | None = None) -> list[dict[str, Any]]:
    """Section 5: the cell rectangles and texts, in card coordinates, the first row at ``top`` (the card's header height)."""
    if not laid['fits']:
        return [{'kind': 'rect', 'bounds': {'x': left + 12, 'y': top + 8, 'width': 24, 'height': 24}, 'paint': {**FIT_SQUARE, 'stroke-width': 1}}]
    prims: list[dict[str, Any]] = []
    y = top
    size = spec.size
    line_height = laid['line_height']
    for row in laid['rows']:
        x = left
        for column, cell, width in zip(spec.columns, row['cells'], laid['widths']):
            prims.append({'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': row['height']},
                          'paint': {'fill': HEADER_FILL if row['header'] else 'transparent', 'stroke': CELL_STROKE, 'stroke-width': 0.6}})
            align = (column.alignment or 'lt').ljust(2, 't')
            horizontal, vertical = align[0], align[1]
            if horizontal == 'r':
                tx, anchor = x + width - 8, 'end'
            elif horizontal == 'c':
                tx, anchor = x + width / 2, 'middle'
            else:
                tx, anchor = x + 8, 'start'
            free = row['height'] - len(cell) * line_height
            offset = free if vertical == 'b' else free / 2 if vertical == 'm' else 4
            for k, line in enumerate(cell):
                style = {'font-size': size, 'fill': spec.colour, **spec.style}
                if row['header']:
                    style['font-weight'] = 600
                style['text-anchor'] = anchor
                prims.append({'kind': 'text', 'runs': [{'text': line, 'x': tx, 'y': y + offset + size + k * line_height, 'fontKey': spec.font, 'style': style}]})
            x += width
        y += row['height']
    return prims
