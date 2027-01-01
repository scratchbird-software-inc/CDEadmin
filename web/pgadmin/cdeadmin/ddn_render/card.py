##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The card (SBN rendering part 2, ``rendering-card.md``): width, the two header columns, lines of text, height and the primitives, in order.

The input is a resolved :class:`CardSpec` (the values the specification's section 1 names, already taken from the SBN properties, the role contract and the
profile defaults); the output is one scene item. Text is measured with :mod:`fonts` (the standard font), so a card is the size the reference draws it.
The icon artwork is Tabler Icons (MIT, Copyright (c) 2020-2026 Pawel Kuna), as SBN supplies it.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

from . import fonts

ELLIPSIS = '…'
LINE_BREAK = ' '
TEXT_COLOUR = '#1f2933'
TYPE_SIZE = 10.5
STATUS_FILL = {'accepted': '#15803d', 'in-review': '#7c3aed', 'in-progress': '#2563eb'}
STATUS_OTHER = '#d97706'
ICON_BOX = (14.0, 16.0, 20.0)                # the icon is drawn in (x+14, y+16, 20, 20) from artwork on a 24 unit grid


@dataclass
class CardSpec:
    """The resolved inputs of one card (section 1 of the card chapter)."""
    title: str
    code: str                                  # the role's type code (TBL, DST ...)
    fill: str = '#ffffff'
    symbol: str = '#64748b'                    # symbolColor
    border: str | None = None                  # border.color; default symbolColor
    outline_width: float = 1.2
    icon: Sequence[str] = ()                   # the artwork: SVG path data on a 24 grid
    font: str = 'sans'
    size: float = 16                           # S
    text_colour: str = TEXT_COLOUR
    width: float | None = None                 # declared size.width
    height: float | None = None
    min_width: float = 0
    min_height: float = 0
    widest: float = 4000
    tallest: float = 4000
    fit: str = 'auto'
    min_font: float = 8
    show_type: bool = True
    status: str = 'draft'
    border_style: str = 'solid'
    note: str = ''
    note_height: float = 180
    badges: Sequence[str] = field(default_factory=tuple)
    target: str = ''
    centred: bool = False
    native: bool = True
    role_label: str = ''                      # a card of a graph profile: no icon or type label, the title stands after the room of this role name (monospace, 9)
    text_style: Mapping[str, Any] = field(default_factory=dict)
    shape: str = 'card'                       # the role table's outline kind: card, activity (radius 12) or note (a corner cut by 16); others are drawn as a card
    table: Any = None                          # a table.TableSpec: the body is a table (the table chapter), otherwise a note or nothing


def _measure(font: str, size: float, weight: float) -> Callable[[str], float]:
    return lambda text: fonts.text_width(text, font, size, weight)


def _words(text: str) -> list[str]:
    """Words, split at white space and after a slash (a slash stays with the word before it); the white space is dropped."""
    return [w for w in re.findall(r'[^\s/]*/|[^\s/]+', text)]


def cut_with_ellipsis(text: str, width: float, measure: Callable[[str], float], force: bool = False) -> str:
    """The text cut so that it and a closing ellipsis fit the width; unchanged when it already fits (unless ``force``: the ellipsis shows that more follows)."""
    if not force and measure(text) <= width:
        return text
    while len(text) > 1 and measure(text + ELLIPSIS) > width:           # the reference always keeps the first letter
        text = text[:-1]
    return text.rstrip() + ELLIPSIS


def _cut_code(code: str, width: float, measure: Callable[[str], float], fixed: bool) -> list[str]:
    """The type code in its column. A code wider than the column is cut, in a fixed-size card, to the letters that fit and a closing ellipsis (the ellipsis is counted in
    the width, so ``DST`` in a column 20 wide reads ``D\u2026``)."""
    lines = cut_lines(code, width, measure, 64, False)[0]
    if not fixed:
        return lines
    out = []
    for line in lines:
        if measure(line) > width:
            while len(line) > 1 and measure(line.rstrip() + ELLIPSIS) > width:          # the ellipsis is counted (SBN, 2026-12-11)
                line = line[:-1]
            line = line.rstrip() + ELLIPSIS
        out.append(line)
    return out


def cut_lines(text: str, width: float, measure: Callable[[str], float], max_lines: int, fixed: bool) -> tuple[list[str], bool, bool]:
    """Cut a text into lines (card chapter, section 4). Returns the lines, whether lines were dropped, and whether the text was cut (ellipsis)."""
    lines: list[str] = []
    for paragraph in text.split(LINE_BREAK):
        current = ''
        pending_space = False
        for word in _words(paragraph):
            candidate = current + (' ' if pending_space and current else '') + word
            if current and measure(candidate) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
            pending_space = not word.endswith('/')
        lines.append(current)
    lines = [l for l in lines if l != ''] or ['']
    dropped = False
    if len(lines) > max_lines:
        dropped = True
        lines = lines[:max_lines]
        lines[-1] = cut_with_ellipsis(lines[-1], width, measure, force=True)           # the last line kept shows that more follows
    cut = False
    if fixed:
        out = []
        for line in lines:
            if measure(line) > width:
                line = cut_with_ellipsis(line, width, measure)
                cut = True
            out.append(line)
        lines = out
    return lines, dropped, cut


def _fmt(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def scale_icon(path: str, left: float = ICON_BOX[0], top: float = ICON_BOX[1], box: float = ICON_BOX[2]) -> str:
    """Artwork on a 24 grid drawn in a ``box`` square at (left, top): absolute coordinates are scaled and moved, relative ones only scaled."""
    k = box / 24.0
    out = []
    for command, body in re.findall(r'([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)', path):
        numbers = [float(n) for n in re.findall(r'-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', body)]
        upper = command.isupper()
        letter = command.upper()
        values: list[float] = []
        if letter == 'Z':
            out.append(command)
            continue
        if letter == 'A':
            for i in range(0, len(numbers), 7):
                rx, ry, rot, large, sweep, x, y = numbers[i:i + 7]
                values += [rx * k, ry * k, rot, large, sweep, left + x * k if upper else x * k, top + y * k if upper else y * k]
        elif letter == 'H':
            values = [(left + n * k) if upper else n * k for n in numbers]
        elif letter == 'V':
            values = [(top + n * k) if upper else n * k for n in numbers]
        else:
            for i, n in enumerate(numbers):
                if i % 2 == 0:
                    values.append(left + n * k if upper else n * k)
                else:
                    values.append(top + n * k if upper else n * k)
        out.append(command + ' '.join(_fmt(v) for v in values))
    return ''.join(out)


def _outline(x: float, y: float, w: float, h: float, radius: float = 5.0) -> str:
    r = min(radius, w / 2, h / 2)
    f = _fmt
    return ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ' % (
        f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r), f(x), f(y + h),
        f(x), f(y + h - r), f(y + r), f(x), f(y), f(x + r), f(y)))


def layout(spec: CardSpec) -> dict[str, Any]:
    """Section 2 to 5: the numbers of the card (width, columns, lines, header, height)."""
    S = float(spec.size)
    m10 = _measure(spec.font, TYPE_SIZE, 700)
    title_width_of = lambda size: _measure(spec.font, size, 600)
    code_w = m10(spec.code)
    if spec.role_label:
        code_w = _measure('monospace', 9, 400)(spec.role_label)
    role_width = (min(96.0, max(30.0, code_w)) + 12) if spec.show_type or spec.role_label else 0.0
    mt = title_width_of(S)
    widest_line = max((mt(line) for line in spec.title.split(LINE_BREAK)), default=0.0)
    declared_w = spec.width is not None
    if declared_w:
        width = float(spec.width)
    else:
        width = max(248.0, min(360.0, widest_line + role_width + 48))
        longest_word = max((mt(w) for w in _words(spec.title.replace(LINE_BREAK, ' '))), default=0.0)
        width = max(width, longest_word + role_width + 48)
        if spec.fit == 'grow':
            width = max(width, widest_line + role_width + 48)
        if spec.table is not None:
            from . import table as table_module
            spec.table.size, spec.table.font = S, spec.font
            width = max(width, len(spec.table.columns) * 95.0, table_module.table_need(spec.table))      # the reference allows at least 95 for every column (finding: the card chapter omits it)
        width = max(width, spec.min_width)
        width = min(spec.widest, width)
    typed_column = spec.show_type and not spec.centred
    if typed_column:
        available = max(8.0, width - 28)
        code_longest = max((m10(w) for w in _words(spec.code)), default=0.0)
        type_width = max(min(max(20.0, code_w), max(20.0, min(96.0, 0.32 * available))), min(0.5 * available, code_longest))
        title_offset = 14 + type_width + 12
        title_width = max(8.0, width - 14 - title_offset)
    else:
        type_width = 0.0
        title_offset = 14 + role_width
        title_width = max(20.0, width - role_width - 44)
    fixed = declared_w or width >= spec.widest
    declared_h = spec.height
    room = min(spec.tallest, declared_h or spec.tallest) - (38 if spec.show_type else 22)
    max_lines_at = lambda size: max(1, min(64, math.floor(room / (size * 1.25))))           # with fit shrink the allowance grows as the font shrinks
    size = S
    max_lines = max_lines_at(size)
    lines, dropped, cut = cut_lines(spec.title, title_width, title_width_of(size), max_lines, fixed)
    if spec.fit == 'shrink':
        while (dropped or cut) and size > spec.min_font:
            size -= 1
            max_lines = max_lines_at(size)
            lines, dropped, cut = cut_lines(spec.title, title_width, title_width_of(size), max_lines, fixed)
    type_lines = _cut_code(spec.code, type_width, m10, fixed) if typed_column else []
    header = max((48 + 13 * len(type_lines)) if typed_column else (60 if spec.show_type else 40), 18 + len(lines) * size * 1.25)
    body = 0.0
    table_layout = None
    note_lines: list[str] = []
    note_size = max(12.0, 0.82 * S)
    if spec.table is not None:
        from . import table as table_module
        spec.table.size, spec.table.font, spec.table.fixed = S, spec.font, fixed
        table_layout = table_module.layout(spec.table, width)
        body = table_layout['body']
    elif spec.note:
        note_lines = cut_lines(spec.note, width - 28, _measure(spec.font, note_size, 400), max(1, math.floor(spec.note_height / (note_size * 1.4))), True)[0]
        body = len(note_lines) * note_size * 1.4 + 20
    natural = max(100.0 if spec.native else 60.0, header + body + (28 if spec.badges else 8))
    height = min(spec.tallest, declared_h if declared_h is not None else max(natural, spec.min_height))
    overflow = bool(dropped) or header + body > height
    return {'width': width, 'height': height, 'title_offset': title_offset, 'title_width': title_width, 'type_lines': type_lines, 'lines': lines, 'size': size,
            'header': header, 'body': body, 'note_lines': note_lines, 'note_size': note_size, 'overflow': overflow, 'table': table_layout}


def card_item(spec: CardSpec, x: float = 0.0, y: float = 0.0) -> dict[str, Any]:
    """The scene item of a card placed at (x, y): the primitives of section 6, in order, in the card's own coordinates."""
    n = layout(spec)
    w, h, S = n['width'], n['height'], n['size']
    border = spec.border or spec.symbol
    style = dict(spec.text_style)
    d = _outline(0, 0, w, h)
    if spec.shape == 'activity':
        d = _outline(0, 0, w, h, 12.0)
    elif spec.shape == 'frame':
        d = _outline(0, 0, w, h, 0.0)
    elif spec.shape == 'note':
        d = 'M0,0H%sL%s,16V%sH0Z M%s,0V16H%s' % (_fmt(w - 16), _fmt(w), _fmt(h), _fmt(w - 16), _fmt(w))
    outline = {'kind': 'path', 'd': d, 'paint': {'fill': spec.fill, 'stroke': border, 'stroke-width': spec.outline_width}}
    if spec.border_style == 'dashed':
        outline['paint']['stroke-dasharray'] = '6 4'
    elif spec.border_style == 'dotted':
        outline['paint']['stroke-dasharray'] = '2 3'
    prims: list[dict[str, Any]] = [outline]
    if spec.shape == 'frame':                                  # a frame role: a square outline with a dashed rule inset by 5
        prims.append({'kind': 'rect', 'bounds': {'x': 5, 'y': 5, 'width': w - 10, 'height': h - 10},
                      'paint': {'fill': 'none', 'stroke': border, 'stroke-width': 0.7, 'stroke-dasharray': '2 2'}})
    if n['table'] is not None:
        from . import table as table_module
        prims.extend(table_module.paint(spec.table, n['table'], n['header']))
    if n['note_lines']:
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': 14, 'y': n['header'] + 10 + n['note_size'] * 1.4 * (i + 0.8), 'fontKey': spec.font,
                                                'style': {'font-size': n['note_size'], 'fill': spec.text_colour, **style}} for i, line in enumerate(n['note_lines'])]})
    icon_paint = {'fill': 'none', 'stroke': spec.symbol, 'stroke-width': 1.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round'}
    prims.extend({'kind': 'path', 'd': scale_icon(d), 'paint': dict(icon_paint)} for d in spec.icon)
    for i, line in enumerate(n['type_lines']):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': 14, 'y': 48 + 13 * i, 'fontKey': spec.font,
                                                'style': {'font-size': TYPE_SIZE, 'fill': spec.symbol, 'font-weight': 700, **style}}]})
    for i, line in enumerate(n['lines']):
        tx = w / 2 if spec.centred else n['title_offset']
        run_style = {'font-size': S, 'fill': spec.text_colour, 'font-weight': 600, **style}
        if spec.centred:
            run_style['text-anchor'] = 'middle'
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': tx, 'y': 18 + 0.8 * S + 1.25 * S * i, 'fontKey': spec.font, 'style': run_style}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 17, 'y': 9, 'width': 7, 'height': 7},
                  'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
    if n['body']:
        prims.append({'kind': 'path', 'd': 'M0,%sH%s' % (_fmt(n['header']), _fmt(w)), 'paint': {'fill': 'none', 'stroke': border, 'stroke-width': 0.8}})
    bx = 12.0
    for label in spec.badges:
        bw = 0.6 * 9 * len(label) + 10
        prims.append({'kind': 'rect', 'bounds': {'x': bx, 'y': h - 22, 'width': bw, 'height': 16},
                      'paint': {'fill': spec.fill, 'stroke': spec.symbol, 'stroke-width': 0.7, 'rx': 3, 'ry': 3}})
        prims.append({'kind': 'text', 'runs': [{'text': label, 'x': bx + 5, 'y': h - 10, 'fontKey': spec.font, 'style': {'font-size': 9, 'fill': spec.text_colour,
                                                                                                                         'font-weight': 600}}]})
        bx += bw + 6
    item = {'target': spec.target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
    if n['overflow']:
        prims.append({'kind': 'rect', 'bounds': {'x': w - 26, 'y': h - 20, 'width': 24, 'height': 18}, 'paint': {'fill': spec.fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': ELLIPSIS, 'x': w - 23, 'y': h - 7, 'fontKey': spec.font, 'style': {'font-size': 14, 'fill': spec.text_colour}}]})
        item['clip'] = {'x': x, 'y': y, 'width': w, 'height': h}
    return item


def translate_path(d: str, dx: float, dy: float) -> str:
    """A path moved by (dx, dy): absolute commands move, relative ones stay (arc radii, flags and rotation stay)."""
    out = []
    for command, body in re.findall(r'([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)', d):
        letter = command.upper()
        numbers = [float(n) for n in re.findall(r'-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', body)]
        if letter == 'Z' or command.islower():
            out.append(command + ' '.join(_fmt(n) for n in numbers))
            continue
        values: list[float] = []
        if letter == 'H':
            values = [n + dx for n in numbers]
        elif letter == 'V':
            values = [n + dy for n in numbers]
        elif letter == 'A':
            for i in range(0, len(numbers), 7):
                rx, ry, rot, large, sweep, x, y = numbers[i:i + 7]
                values += [rx, ry, rot, large, sweep, x + dx, y + dy]
        else:
            values = [n + (dx if i % 2 == 0 else dy) for i, n in enumerate(numbers)]
        out.append(command + (',' if letter in 'ML' and False else '') + ' '.join(_fmt(v) for v in values))
    return ''.join(out)


def absolute(item: Mapping[str, Any]) -> dict[str, Any]:
    """The item in scene coordinates with the identity transform (the form the reference writes for a card its view places beyond the frame margin)."""
    dx, dy = item['transform'][4], item['transform'][5]
    prims = []
    for p in item['primitives']:
        q = dict(p)
        if p['kind'] == 'path':
            q['d'] = translate_path(p['d'], dx, dy)
        elif 'bounds' in p:
            q['bounds'] = {**p['bounds'], 'x': p['bounds']['x'] + dx, 'y': p['bounds']['y'] + dy}
        elif p['kind'] == 'text':
            q['runs'] = [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in p['runs']]
        prims.append(q)
    return {**item, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}
