##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Packet layout, ``packet.layout@1`` (``PACKET-RULES.md``): each record is a packet with its title, a bit ruler and its fields as boxes on rows of ``row_bits`` bits.

The fields come from the record's data table (``field``, ``bits``, optional ``start`` and ``variable``). A box selects the field element the record holds for the row: the
member with the name of the field, else the member at the place of the row, else the record itself (the rules do not say how the two are tied in the file).

The rules give no sizes, so these are Studio's: a row is 40 high and about 768 wide (a bit is 8 to 48 wide) and packets are 32 apart. A field that cannot be placed (no width,
or it starts inside another) is listed under its packet and the next field follows the last one that was placed. Bits after the last field are left blank: they are no gap. A
packet is drawn to 512 rows at the most, so that a wrong width cannot make an endless drawing; a warning says when the rest is left out. A ``start`` that is not a whole number
from 0 is given as ``SBN-PACKET-WIDTH``, the nearest code the rules name."""

from __future__ import annotations

import bisect
from typing import Any, Mapping, NamedTuple, Sequence

from . import parse
from . import proc_boards_common as b
from . import proc_kit_quality as kit

ROW, RULER, HEAD, STEP = 40.0, 20.0, 26.0, 32.0
WIDE, LEAST_BIT, MOST_BIT = 768.0, 8.0, 48.0
NAME, LEAST_NAME = 13, 9
MOST_ROWS = 512
RULE = '#64748b'


class Field(NamedTuple):
    name: str
    start: int
    bits: int
    variable: bool
    target: str


class Packet(NamedTuple):
    fields: list[Field]
    gaps: list[tuple[int, int]]
    listed: list[tuple[str, str]]


def table_of(record: parse.Record, document: Mapping[str, Any]) -> tuple[list[str], list[list[Any]]]:
    """The names of the columns (without the type suffix) and the rows of the record's data table, written in the record or in a named data record it refers to."""
    data = record.props.get('data')
    if isinstance(data, Mapping) and 'columns' not in data:
        source = data.get('source') if isinstance(data.get('source'), Mapping) else data
        wanted = {source.get('id'), source.get('name')} - {None}
        data = next((r.props for r in document['records'] if r.kind == 'data' and ({r.id, r.props.get('name')} & wanted)), None)
    if not isinstance(data, Mapping):
        return [], []
    listed = lambda value: (value.get('items') if isinstance(value, Mapping) else value) or []
    columns = [str(c.get('id') or c.get('label') or '').split(':')[0].strip().lower() if isinstance(c, Mapping) else str(c) for c in listed(data.get('columns'))]
    labels = [str(c.get('label') or '').split(':')[0].strip().lower() if isinstance(c, Mapping) else '' for c in listed(data.get('columns'))]
    known = ('field', 'bits', 'start', 'variable')
    names = [c if c in known or label not in known or label in columns else label for c, label in zip(columns, labels)]
    return names, [[c for c in listed(row)] if not isinstance(row, (str, int, float)) else [row] for row in listed(data.get('rows'))]


def read(record: parse.Record, document: Mapping[str, Any], names: Mapping[str, str], diagnostics: list[dict[str, Any]]) -> Packet:
    """The fields of a packet in their places, the gaps between them and what could not be placed. ``names`` gives the title of every field element of the document."""
    columns, rows = table_of(record, document)
    place = {name: n for n, name in reversed(list(enumerate(columns)))}
    title = kit.title_of(record)
    own = [m for m in b.members(record) if m in names]
    by_name: dict[str, list[str]] = {}
    for member in own:
        by_name.setdefault(names[member], []).append(member)
    if rows and 'bits' not in place:
        diagnostics.append(b.issue('SBN-PACKET-WIDTH', 'error', 'The data table of "%s" has no "bits" column' % title, record.id))
    cell = lambda row, name: row[place[name]] if name in place and place[name] < len(row) else None
    fields: list[Field] = []
    spans: list[tuple[int, int]] = []                                   # the bits in use, in order
    listed: list[tuple[str, str]] = []
    after = 0
    for n, row in enumerate(rows):
        text = cell(row, 'field')
        name = str(text).strip() if text not in (None, '', True) else 'field %d' % (n + 1)
        held = by_name.get(name)
        target = held.pop(0) if held else own[n] if len(own) == len(rows) else record.id
        bits, written = b.whole(cell(row, 'bits')), cell(row, 'start')
        if bits is None or bits < 1:
            if 'bits' in place:
                diagnostics.append(b.issue('SBN-PACKET-WIDTH', 'error', 'The field "%s" of "%s" has no positive whole number of bits' % (name, title), target))
            listed.append((name, 'no width'))
            continue
        start = after if written in (None, '') else b.whole(written)
        if start is None or start < 0:
            diagnostics.append(b.issue('SBN-PACKET-WIDTH', 'error', 'The start of the field "%s" of "%s" is not a whole number from 0' % (name, title), target))
            listed.append((name, 'start not read'))
            continue
        at = bisect.bisect_right(spans, (start, float('inf')))
        if at and spans[at - 1][1] > start or at < len(spans) and spans[at][0] < start + bits:
            diagnostics.append(b.issue('SBN-PACKET-OVERLAP', 'error', 'The field "%s" of "%s" starts at bit %d, where another field already is' % (name, title, start), target))
            listed.append((name, 'overlaps at bit %d' % start))
            continue
        spans.insert(at, (start, start + bits))
        fields.append(Field(name, start, bits, cell(row, 'variable') in (True, 'true'), target))
        after = start + bits
    gaps, end = [], 0
    for first, last in spans:
        if first > end:
            gaps.append((end, first))
            diagnostics.append(b.issue('SBN-PACKET-GAP', 'warning', 'No field of "%s" covers bits %d to %d' % (title, end, first - 1), record.id))
        end = last
    return Packet(fields, gaps, listed)


def pieces(start: int, end: int, row_bits: int) -> list[tuple[int, int, int]]:
    """The parts of a run of bits on the rows, as (row, first bit, bits), as far as the drawing goes."""
    out = []
    end = min(end, MOST_ROWS * row_bits)
    while start < end:
        row, bit = divmod(start, row_bits)
        count = min(row_bits - bit, end - start)
        out.append((row, bit, count))
        start += count
    return out


def hatch(box: b.Box) -> dict[str, Any]:
    """Diagonal lines 8 apart inside a box."""
    x, y, w, h = box
    parts, at = [], 8.0
    while at < w + h:
        parts.append('M%s,%sL%s,%s' % tuple(kit.fmt(v) for v in (x + min(at, w), y + max(0.0, at - w), x + max(0.0, at - h), y + min(at, h))))
        at += 8
    return kit.path(''.join(parts), 'none', '#94a3b8', 1)


def name_lines(name: str, box: b.Box, tail: str, font: str, colour: str, dashed: bool) -> list[dict[str, Any]]:
    """The name in a box: smaller when it does not fit, then cut. ``tail`` ("(cont.)") is kept as long as it fits."""
    room = box[2] - 6
    text = name + (' …' if dashed else '')
    full = '%s %s' % (text, tail) if tail else text
    for size in range(NAME, LEAST_NAME - 1, -1):
        if b.width_of(full, size, 600, font) <= room:
            return b.centred_lines([full], box, size, font, fill=colour, **{'font-weight': 600})
    left = room - b.width_of(' ' + tail, LEAST_NAME, 600, font) if tail else room
    if tail and left < 24:
        full = tail if b.width_of(tail, LEAST_NAME, 600, font) <= room else '…'
    else:
        full = b.cut(text, left, LEAST_NAME, 600, font) + (' ' + tail if tail else '')
    full = next((t for t in (full, '…') if b.width_of(t, LEAST_NAME, 600, font) <= box[2] - 2), '')
    return b.centred_lines([full], box, LEAST_NAME, font, fill=colour, **{'font-weight': 600}) if full else []


def ruler(x: float, y: float, row_bits: int, bit: float, mirrored: bool) -> list[dict[str, Any]]:
    widest = b.width_of(str(row_bits - 1), 10) + 4
    every = 1 if widest <= bit else 4 if widest <= 4 * bit else 8
    column = lambda n: row_bits - 1 - n if mirrored else n
    out = [kit.path(''.join('M%s,%sV%s' % (kit.fmt(x + n * bit), kit.fmt(y + RULER - 4), kit.fmt(y + RULER)) for n in range(row_bits + 1)), 'none', RULE, 1)]
    for n in range(0, row_bits, every):
        out += b.text_lines([str(n)], x + (column(n) + 0.5) * bit, y + RULER - 7, 10, 0, fill=b.MUTED, **{'text-anchor': 'middle'})
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    found = b.chosen(view, document)
    row_bits = b.whole(kit.option(view, 'row_bits')) or 32
    row_bits = row_bits if 1 <= row_bits <= 128 else 32
    mirrored = kit.option(view, 'bit_origin') == 'right'
    bit = max(LEAST_BIT, min(MOST_BIT, WIDE / row_bits))
    wide = bit * row_bits
    by_id = {r.id: r for r in document['records'] if r.kind == 'element' and r.role == 'field'}
    titles = {ident: kit.title_of(r).strip() for ident, r in by_id.items()}
    items: list[dict[str, Any]] = []
    left, y = b.LEFT, b.TOP
    for record in (r for r in found.elements if r.role == 'record'):
        packet = read(record, document, titles, diagnostics)
        spec = b.card_spec(record, found, view)
        size = 15 * spec.size / 16
        room = max(wide, 360.0)
        head = b.lines_of(spec.title, room, size, 700, spec.font, most=3)
        ruler_y = y + HEAD + (len(head) - 1) * size * 1.25 if head else y
        top = ruler_y + RULER
        end = max([0] + [f.start + f.bits for f in packet.fields])
        rows = min(MOST_ROWS, -(-end // row_bits))
        bottom = top + rows * ROW
        if end > MOST_ROWS * row_bits:
            diagnostics.append(b.issue('packet-rows-not-drawn', 'warning', '"%s" is %d bits long; only its first %d rows are drawn' % (kit.title_of(record), end, MOST_ROWS), record.id))
        place = lambda row, first, count: (left + (row_bits - first - count if mirrored else first) * bit, top + row * ROW, count * bit, ROW)
        prims = [*b.text_lines(head, left, y + size, size, size * 1.25, spec.font, fill=spec.text_colour, **{'font-weight': 700}), *ruler(left, ruler_y, row_bits, bit, mirrored)]
        if not rows:
            prims.append(kit.line((left, top), (left + wide, top), RULE, 1))
        for first, last in packet.gaps:
            for piece in pieces(first, last, row_bits):
                box = place(*piece)
                ground = kit.box(*box, '#f8fafc', '#94a3b8', 1)
                ground['paint'].update(rx=0, ry=0)
                prims += [ground, hatch(box)]
        end_y = bottom
        if packet.listed:
            for n, (name, reason) in enumerate(packet.listed):
                prims += b.text_lines(['%s (%s)' % (b.cut(name, room - 160, 12), reason)], left, bottom + 20 + n * b.LIST_LINE, 12, 0, fill=b.ERROR)
            end_y = bottom + 8 + len(packet.listed) * b.LIST_LINE
        widest = max([wide] + [b.width_of(t, size, 700, spec.font) for t in head]) if not packet.listed else room
        items.append(kit.item(record.id, kit.bounds(left, y, widest, end_y - y), prims))
        for field in packet.fields:
            look = b.card_spec(by_id[field.target], found, view) if field.target in by_id else spec
            boxes = [place(*piece) for piece in pieces(field.start, field.start + field.bits, row_bits)]
            drawn: list[dict[str, Any]] = []
            for n, box in enumerate(boxes):
                shape = kit.box(*box, look.fill, look.border or look.symbol, look.outline_width, '5 3' if field.variable else None)
                shape['paint'].update(rx=0, ry=0)
                drawn += [shape, *name_lines(field.name, box, '(cont.)' if n else '', look.font, look.text_colour, field.variable)]
            if drawn:
                x0, x1 = min(c[0] for c in boxes), max(c[0] + c[2] for c in boxes)
                items.append(kit.item(field.target, kit.bounds(x0, boxes[0][1], x1 - x0, boxes[-1][1] + ROW - boxes[0][1]), drawn))
        y = end_y + STEP
    return b.finished(view, found, items)
