##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""``table.records@1``: a table of the records a view names, drawn as one item of the view.

ScratchRobin's own implementation of what the DDN reference tools draw (``records.ts`` ``recordTableData`` for the columns and rows, ``table.ts``
``layoutTable`` for the geometry, ``project-core.ts`` ``recordTablePrimitives`` for the painting). DDN has no written rendering chapter for it, so every measure
here is read from the reference drawing code and is reported to DDN as unspecified.

Differences from a card's table (:mod:`table`), which follows the written rendering-tables chapter: the reference record table wraps a cell at its column width less
16 (8 each side), a column needs its longest word plus 16, rows alternate ``#f5f7fb`` and ``#ffffff`` under a ``#eef2f6`` header, cell rules are ``#cbd5e1`` at 0.6,
and a one-line note ("Source-bound table ...") stands under the table.

Not read: the placement's size and position (a view is drawn at 0, 0 with the default 960 by 680 size), and the view's effective style beyond the properties named
above (``style.font_size``, ``style.font``, ``text.color``, ``table.header``, ``table.min_chars``, ``table.max_lines``).
"""
from __future__ import annotations

import functools
import math
import re
from typing import Any, Callable, Mapping, Sequence

from . import fonts, parse
from .data_surfaces import js_text, json_text, listify, mapping, number, path_value, rid, text_of, title_of

VIEW_WIDTH = 960.0                       # the default size of a view
ORIGIN_X, ORIGIN_Y = 32.0, 58.0          # the table's place inside its view
NOTE = 'Source-bound table · no expression or decision-rule execution is implied.'
_MISSING = object()                      # a field the record does not have (distinct from null)


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# -- the data ----------------------------------------------------------------------------------------------------------------------------------------------
def _read(record: Mapping[str, Any], key: str) -> Any:
    """A field of a record: the key as written, else a dotted path; ``_MISSING`` when neither is there."""
    if key in record:
        return record[key]
    node: Any = record
    for part in key.split('.'):
        if isinstance(node, Mapping) and part in node:
            node = node[part]
        else:
            return _MISSING
    return node


def _same(a: Any, b: Any) -> bool:
    """JavaScript's ``Object.is`` for the values a record holds."""
    if a is _MISSING or b is _MISSING:
        return a is b
    if _finite(a) and _finite(b):
        return a == b
    return type(a) is type(b) and a == b


def _references(value: Any) -> list[Any]:
    """``options.records``: a list of references, one reference, or none."""
    if isinstance(value, Mapping):
        return listify(value) if 'items' in value else ([value] if value else [])
    if isinstance(value, list):
        return [] if value == ['empty', 'list'] else value
    return [value] if value else []


def _lookup(records: Sequence[parse.Record], reference: Any) -> parse.Record | None:
    if isinstance(reference, str):
        return next((r for r in records if r.id == reference or rid(r) == reference), None)
    ref = mapping(reference)
    if isinstance(ref.get('id'), str) and ref['id']:
        return next((r for r in records if rid(r) == ref['id'] or r.id == ref['id']), None)
    if isinstance(ref.get('name'), str) and ref['name']:
        return next((r for r in records if r.id == ref['name']), None)
    return None


def _compare(left: Any, right: Any) -> int:
    if left == right and type(left) is type(right) or (_finite(left) and _finite(right) and left == right):
        return 0
    if left is _MISSING or left is None:
        return -1
    if right is _MISSING or right is None:
        return 1
    if _finite(left) and _finite(right):
        return -1 if left < right else 1
    return -1 if js_text(left) < js_text(right) else 1


def table_data(view_props: Mapping[str, Any], view_id: str, records: Sequence[parse.Record]) -> dict[str, Any]:
    """The columns, rows and diagnostics of a record table (``recordTableData``). A column is a dict (``id``, ``label``, ``path``, ...)."""
    options = mapping(mapping(view_props.get('projection')).get('options'))
    diagnostics: list[dict[str, Any]] = []

    def issue(message: str) -> None:
        diagnostics.append({'code': 'table-projection', 'severity': 'warning', 'message': message, 'target': view_id})
    descriptors: list[dict[str, Any]] = []
    values: list[dict[str, Any]] = []
    for reference in _references(options.get('records')):
        target = _lookup(records, reference)
        if target is None:
            issue('A table record reference is unavailable.')
            continue
        if target.kind == 'view':
            issue('A record table cannot use another view as a scalar record.')
            continue
        data = target.props if target.kind == 'data' else mapping(target.props.get('data'))
        if data.get('source'):
            bound = _lookup(records, data['source'])
            if bound is not None and bound.kind == 'data':
                data = bound.props
        if not isinstance(data.get('columns'), (list, Mapping)) and isinstance(mapping(data.get('snapshot')).get('columns'), (list, Mapping)):
            data = mapping(data.get('snapshot'))
        if isinstance(data.get('columns'), (list, Mapping)):
            columns = [mapping(c) for c in listify(data['columns'])]
            if not descriptors:
                descriptors = columns
            for row in listify(data.get('rows')):
                cells = listify(row)
                values.append({'record': {text_of(c.get('id')): (cells[i] if i < len(cells) else None) for i, c in enumerate(columns)}})
        else:
            values.append({'record': target.props})
    declared = options.get('columns')
    columns: list[dict[str, Any]]
    if isinstance(declared, (Mapping, list)) and listify(declared):
        columns = []
        for value in listify(declared):
            descriptor = mapping(value)
            if descriptor.get('file') or (descriptor.get('name') and not descriptor.get('id')):
                field = _lookup(records, descriptor)
                if field is None:
                    issue('A table column reference is unavailable.')
                    columns.append({'id': text_of(descriptor.get('id'), text_of(descriptor.get('name')))})
                    continue
                name = text_of(field.props.get('name'), field.id)
                columns.append({'id': name, 'path': text_of(path_value(field.props, 'content.path'), name), 'label': title_of(field)})
            else:
                columns.append(dict(descriptor))
    elif descriptors:
        columns = descriptors
    else:
        seen: dict[str, None] = {}
        for value in values:
            for key, cell in value['record'].items():
                if cell is None or not isinstance(cell, (Mapping, list)):
                    seen.setdefault(key)
        columns = [{'id': key} for key in seen]
    if _finite(declared):
        columns = columns[:max(0, math.floor(declared))]
    columns = [c for c in columns if c.get('visibility') not in ('hidden', 'on_demand')]
    for flt in (mapping(f) for f in listify(options.get('filter'))):
        key = text_of(flt.get('key'))
        if flt.get('op') == 'in':
            wanted = listify(flt.get('value'))
            values = [v for v in values if any(_same(w, _read(v['record'], key)) for w in wanted)]
        else:
            values = [v for v in values if _same(flt.get('value'), _read(v['record'], key))]
    order = [mapping(o) for o in listify(options.get('order'))]
    if order:
        def cmp(a: Mapping[str, Any], b: Mapping[str, Any]) -> int:
            for term in order:
                compared = _compare(_read(a['record'], text_of(term.get('key'))), _read(b['record'], text_of(term.get('key'))))
                if compared:
                    return -compared if term.get('direction') == 'desc' else compared
            return 0
        values = sorted(values, key=functools.cmp_to_key(cmp))             # Python's sort is stable, as the reference's index tie-break is
    missing = text_of(options.get('missing'), 'error')
    rows: list[list[Any]] = []
    for value in values:
        row = [_read(value['record'], text_of(c.get('path'), text_of(c.get('id')))) for c in columns]
        if any(cell is _MISSING for cell in row):
            if missing == 'skip':
                continue
            if missing == 'error':
                issue('A record is missing a declared table column.')
        rows.append([None if cell is _MISSING else cell for cell in row])
    if not columns:
        issue('Choose table columns to display records.')
    return {'columns': columns, 'rows': rows, 'diagnostics': diagnostics}


# -- the geometry (table.ts) -------------------------------------------------------------------------------------------------------------------------------
PAD = 8.0
_WORDS = re.compile(r'[^\s/]*/\s*|[^\s/]+\s*|\s+')
_LONG_WORDS = re.compile(r'[^\s/]*/|[^\s/]+')


def column_percentages(columns: Sequence[Mapping[str, Any]]) -> list[float]:
    if not columns:
        return []
    values = [c.get('percentage') for c in columns]
    if any(v is not None and (not _finite(v) or v < 0) for v in values):
        raise ValueError('Invalid column percentage')
    widths = [float(v) if v is not None else 0.0 for v in values]
    total = sum(widths)
    if total > 100:
        excess = total - 100
        while excess > 1e-9:
            greatest = max(widths)
            top = [i for i, n in enumerate(widths) if n == greatest]
            lower = [n for n in widths if n < greatest]
            reduction = min(excess / len(top), greatest - max([0.0, *lower]))
            if reduction <= 0:
                break
            for i in top:
                widths[i] -= reduction
            excess -= reduction * len(top)
        total = 100
    auto = [i for i, v in enumerate(values) if v is None]
    if auto:
        for i in auto:
            widths[i] = (100 - total) / len(auto)
    elif total < 100:
        widths[-1] += 100 - total
    return widths


def _text(value: Any) -> str:
    if value is None:
        return ''
    return json_text(value) if isinstance(value, (dict, list)) else js_text(value)


def wrap_cell(value: Any, width: float, measure: Callable[[str], float], max_lines: float = 6, clip_words: bool = False) -> list[str]:
    """``wrapCell``: a cell's lines. A line breaks only between words or after a slash; a word wider than the width stands alone (cut with an ellipsis when
    ``clip_words``); U+2028 starts a new line; more than ``max_lines`` lines end in an ellipsis."""
    text = _text(value)
    cap = 1 if max_lines < 1 else (10 ** 9 if math.isinf(max_lines) else int(max_lines))
    if ' ' in text:
        lines = [line for part in text.split(' ') for line in wrap_cell(part, width, measure, math.inf)]
        if len(lines) <= cap:
            return lines
        kept = lines[:cap]
        last = kept[cap - 1]
        while last and measure(last + '…') > width:
            last = last[:-1]
        kept[cap - 1] = last + '…'
        return kept
    output: list[str] = []
    line = ''
    for word in _WORDS.findall(re.sub(r'\r\n?|\n', ' ', text)) or ['']:
        if line and measure((line + word).rstrip()) > width:
            output.append(line.rstrip())
            line = ''
        if not line and not word.strip():
            continue
        line += word
        bare = line.rstrip()
        if measure(bare) > width and not re.search(r'\s', bare) and clip_words:
            cut = bare
            while len(cut) > 1 and measure(cut + '…') > width:
                cut = cut[:-1]
            line = cut + '…'
    if line or not output:
        output.append(line.rstrip())
    lines = output[:cap]
    if len(output) > cap:
        last = lines[cap - 1]
        while last and measure(last + '…') > width:
            last = last[:-1]
        lines[cap - 1] = last + '…'
    return lines


def _longest_word(value: Any, measure: Callable[[str], float]) -> float:
    return max([0.0, *[measure(w) for w in _LONG_WORDS.findall(_text(value))]])


def layout_table(columns: Sequence[Mapping[str, Any]], rows: Sequence[Sequence[Any]], width: float, measure: Callable[[str], float], *, min_chars: float = 1,
                 max_lines: float = 6, line_height: float = 20.0, header: bool = True, clip_words: bool = False) -> dict[str, Any]:
    """``layoutTable``: the column widths, whether the table fits, every row's cell lines and height, and the table's height."""
    widths = [width * p / 100 for p in column_percentages(columns)]
    label = lambda c: c['label'] if c.get('label') is not None else c.get('id')
    if not clip_words and len(columns) > 1:                           # a word is never split: surplus width of the other columns pays for a long word
        every = list(rows) if header is False else [[label(c) for c in columns], *rows]
        need = [max([0.0, *[_longest_word(row[i] if i < len(row) else None, measure) for row in every]]) + PAD * 2 for i in range(len(columns))]
        for _ in columns:
            short = [max(0.0, need[i] - w) for i, w in enumerate(widths)]
            lack = sum(short)
            if lack <= 0.01:
                break
            spare = [max(0.0, w - need[i]) for i, w in enumerate(widths)]
            room = sum(spare)
            if room <= 0.01:
                break
            take = min(1.0, lack / room)
            widths = [w + short[i] * min(1.0, room / lack) - spare[i] * take for i, w in enumerate(widths)]
    zero = measure('0')
    fits = bool(columns) and all(widths[i] >= zero * max(1, c['min_chars'] if c.get('min_chars') is not None else min_chars) + PAD * 2 for i, c in enumerate(columns))
    if not fits:
        return {'fits': False, 'widths': widths, 'rows': [], 'height': 32.0}
    source = list(rows) if header is False else [[label(c) for c in columns], *rows]
    laid = []
    for row in source:
        cells = []
        for i, c in enumerate(columns):
            limit = widths[i] - PAD * 2
            if c.get('max_chars') is not None:
                limit = min(limit, zero * c['max_chars'])
            cells.append(wrap_cell(row[i] if i < len(row) else None, limit, measure, c['max_lines'] if c.get('max_lines') is not None else max_lines,
                                   clip_words or c.get('max_chars') is not None))
        laid.append({'cells': cells, 'height': max([1, *[len(c) for c in cells]]) * line_height + PAD})
    return {'fits': True, 'widths': widths, 'rows': laid, 'height': sum(r['height'] for r in laid)}


# -- the drawing (recordTablePrimitives) -------------------------------------------------------------------------------------------------------------------
def _rect(x: float, y: float, width: float, height: float, fill: str, stroke: str, stroke_width: float = 1) -> dict[str, Any]:
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': stroke_width}}


def _label(value: str, x: float, y: float, size: float, colour: str, font: str = 'sans', **style: Any) -> dict[str, Any]:
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': font, 'style': {'font-size': size, 'fill': colour, **style}}]}


def _note(value: str, x: float, y: float, width: float, size: float, colour: str, measure: Callable[[str], float], max_lines: int, font: str) -> tuple[list[dict[str, Any]], float]:
    """``notePrimitives`` for plain text (one block, no formatting): its lines laid out as a one-column table without header, and the height they take."""
    laid = layout_table([{'id': 'text', 'max_lines': max_lines}], [[value]], width, measure, header=False, line_height=size * 1.3)
    lines = laid['rows'][0]['cells'][0] if laid['rows'] else [value]
    prims: list[dict[str, Any]] = []
    offset, cursor = 0.0, 0
    for count, line in enumerate(lines):
        if count >= max_lines:
            prims.append(_label('…', x, y + offset, size, colour, font))
            return prims, offset + size * 1.4
        visible = line[:-1] if line.endswith('…') else line
        found = value.find(visible, cursor)
        start = max(cursor, found)
        end = start + len(visible)
        pieces = ([value[start:end]] if end > start else []) + (['…'] if line.endswith('…') else [])
        cursor = end
        runs, dx = [], x
        for piece in pieces:
            runs.append({'text': piece, 'x': dx, 'y': y + offset, 'fontKey': font, 'style': {'font-size': size, 'fill': colour}})
            dx += measure(piece)
        prims.append({'kind': 'text', 'runs': runs})
        offset += size * 1.4
    return prims, offset


def table_primitives(columns: Sequence[Mapping[str, Any]], rows: Sequence[Sequence[Any]], x: float, y: float, width: float, props: Mapping[str, Any]) -> tuple[list[dict[str, Any]], float]:
    size = number(path_value(props, 'style.font_size'), 16)
    font = text_of(path_value(props, 'style.font'), 'sans')
    colour = text_of(path_value(props, 'text.color'), '#1f2933')
    measure = lambda value: fonts.text_width(value, font, size, 400)
    header = path_value(props, 'table.header') is not False
    try:
        table = layout_table(columns, rows, width, measure, min_chars=number(path_value(props, 'table.min_chars'), 1), max_lines=number(path_value(props, 'table.max_lines'), 6),
                             line_height=size * 1.3, header=header)
    except ValueError:                                                       # an invalid column percentage: the reference refuses the projection
        return [_label('Table cannot fit', x + 32, y + 18, size, colour, font)], 32.0
    if not table['fits']:
        return [_rect(x, y, 24, 24, '#9ca3af', '#4b5563'), _label('Table cannot fit', x + 32, y + 18, size, colour, font)], 32.0
    prims: list[dict[str, Any]] = []
    top = y
    for index, row in enumerate(table['rows']):
        left = x
        is_header = header and index == 0
        for i, cell in enumerate(row['cells']):
            cell_width = table['widths'][i]
            alignment = text_of(columns[i].get('alignment'), 'lt')
            vertical = alignment[1] if len(alignment) > 1 else None
            prims.append(_rect(left, top, cell_width, row['height'], '#eef2f6' if is_header else '#ffffff' if index % 2 else '#f5f7fb', '#cbd5e1', 0.6))
            tx = left + cell_width - 8 if alignment[:1] == 'r' else left + cell_width / 2 if alignment[:1] == 'c' else left + 8
            anchor = 'end' if alignment[:1] == 'r' else 'middle' if alignment[:1] == 'c' else 'start'
            free = row['height'] - len(cell) * size * 1.3
            offset = free - 4 if vertical == 'b' else free / 2 if vertical == 'm' else 4
            for k, line in enumerate(cell):
                prims.append(_label(line, tx, top + offset + size + k * size * 1.3, size, colour, font, **{'text-anchor': anchor, **({'font-weight': 600} if is_header else {})}))
            left += cell_width
        top += row['height']
    note, note_height = _note(NOTE, x + 8, y + table['height'] + 22, width - 16, 11, colour, lambda value: fonts.text_width(value, font, 11, 400), 4, font)
    return [*prims, *note], table['height'] + note_height + 26


def build(props: Mapping[str, Any], view_id: str, records: Sequence[parse.Record], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The item of a record-table view and the size of its frame (the same contract as :func:`chart.build`)."""
    data = table_data(props, view_id, records)
    diagnostics.extend(data['diagnostics'])
    options = mapping(mapping(props.get('projection')).get('options'))
    width = number(options.get('width'), max(32.0, VIEW_WIDTH - 64))
    prims, height = table_primitives(data['columns'], data['rows'], ORIGIN_X, ORIGIN_Y, width, props)
    bounds = {'x': ORIGIN_X, 'y': ORIGIN_Y, 'width': width, 'height': height}
    item = {'target': view_id, 'layer': 'content', 'bounds': bounds, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}
    return [item], (max(VIEW_WIDTH, width + 64), height + 90)
