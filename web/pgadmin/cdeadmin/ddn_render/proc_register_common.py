##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the register types share: ``bim.issues@1``, ``bim.requirements@1``, ``decision.history@1``, ``org.change@1``, ``rbac.record@1`` and ``sup.record@1``.

Their rendering chapters use the same parts with the same numbers: a caption strip, lines of text, tables of rounded cells whose rows grow with their text, and
the lists under the picture (``Notes``, ``Not drawn``). Every size is a fixed number of those chapters or the label estimate of ``rendering-labels.md`` section
2."""

from __future__ import annotations

import math
from typing import Any, Callable, Iterable, Mapping, NamedTuple, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import clean_text, note_column, widest_word, wrap_text

LEFT, TOP, PAD = 32.0, 64.0, 6.0
INK, GREY, LINE_COLOUR, PALE, STRIP, HEAD_FILL, HEAVY, WHITE = '#1e293b', '#64748b', '#94a3b8', '#cbd5e1', '#f8fafc', '#f1f5f9', '#e2e8f0', '#ffffff'
BOLD, SEMI = {'font-weight': 700}, {'font-weight': 600}
STEP = {16: 20.0, 15: 17.0, 13: 17.0, 12: 15.0, 11: 14.0}                       # the distance of two lines of a size
Prim = dict[str, Any]
Item = dict[str, Any]


def whole(text: str, size: float) -> int:
    """The estimate of the whole text, rounded up."""
    return math.ceil(s.estimate(text, size))


def widest(text: str, size: float) -> float:
    """The estimate of the widest word, rounded up (0 for a text with no word)."""
    return widest_word(text, size)


def plural(n: int, one: str, many: str | None = None) -> str:
    return '%d %s' % (n, one if n == 1 else many or one + 's')


def squeeze(text: str) -> str:
    """A text for comparing: small letters, and every run of white space one space."""
    return ' '.join(text.lower().split())


def same(text: str) -> str:
    """A text for comparing where the inner spaces count: small letters, trimmed."""
    return text.strip().lower()


def items_of(value: Any) -> list[str]:
    """A semicolon list: each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def lines_at(lines: Sequence[str], x: float, y: float, size: float, step: float | None = None, **style: Any) -> list[Prim]:
    """Lines of text, the first baseline at ``y``."""
    gap = STEP[int(size)] if step is None else step
    return [s.label(ln, x, y + gap * i, size, **style) for i, ln in enumerate(lines)]


def text_item(text: str, x: float, y: float, width: float, size: float, step: float | None = None, **style: Any) -> Item:
    """A wrapped text as an item of its own: the first baseline is the size below its top."""
    gap = STEP[int(size)] if step is None else step
    lines = wrap_text(text, width, size)
    return s.item('view', (x, y, width, gap * len(lines)), lines_at(lines, x, y + size, size, gap, **style))


def strip(text: str, y: float, exact: bool = False) -> Item:
    """The caption: a rounded box 28 high. ``exact`` keeps the estimate as it is, else it is rounded up."""
    width = (s.estimate(text, 13) if exact else whole(text, 13)) + 16
    return s.item('view', (LEFT, y, width, 28.0), [s.rounded(LEFT, y, width, 28.0, STRIP, LINE_COLOUR, 6, 1), s.label(text, LEFT + 8, y + 19, 13, **SEMI)])


def title_item(text: str, y: float) -> Item:
    """The title of a table or a band: 13 bold in a box 15 high; what it heads starts 21 below its top."""
    return s.item('view', (LEFT, y, float(whole(text, 13)), 15.0), [s.label(text, LEFT, y + 13, 13, **BOLD)])


class Cell(NamedTuple):
    """A cell of a table: its text (``texts`` are paragraphs, each on a line of its own), its place and its colours."""
    texts: Sequence[str]
    centred: bool = False
    style: Mapping[str, Any] = {}
    fill: str = WHITE
    stroke: str = PALE
    line: float = 1.0
    dash: str | None = None


def cell(text: str, **extra: Any) -> Cell:
    return Cell((text,), **extra)


def cell_lines(c: Cell, width: float, size: float) -> list[str]:
    return [ln for t in c.texts for ln in wrap_text(t, width - 2 * PAD, size)]


def row_item(x: float, y: float, widths: Sequence[float], cells: Sequence[Cell], size: float, least: float, target: str = 'view') -> Item:
    """A row of rounded cells, as high as its tallest cell (``least`` at the least). A centred text is centred both ways."""
    step = STEP[int(size)]
    lines = [cell_lines(c, w, size) for c, w in zip(cells, widths)]
    height = max(least, 2 * PAD + step * max((len(ls) for ls in lines), default=0))
    prims: list[Prim] = []
    at = x
    for c, w, ls in zip(cells, widths, lines):
        prims.append(s.rounded(at, y, w, height, c.fill, c.stroke, 4, c.line, c.dash))
        if c.centred:
            prims += [s.label(ln, at + w / 2, y + height / 2 + 4 + step * (k - (len(ls) - 1) / 2), size, **{**c.style, 'text-anchor': 'middle'}) for k,
                      ln in enumerate(ls)]
        else:
            prims += lines_at(ls, at + PAD, y + PAD + size, size, step, **c.style)
        at += w
    return s.item(target, (x, y, sum(widths), height), prims)


def head_item(x: float, y: float, widths: Sequence[float], heads: Sequence[str], centred: Callable[[int], bool] = lambda c: False, least: float = 24.0) -> Item:
    """The heading row of a table (11 bold). A centred heading keeps its first baseline at the top."""
    lines = [wrap_text(h, w - 2 * PAD, 11) for h, w in zip(heads, widths)]
    height = max(least, 2 * PAD + 14 * max((len(ls) for ls in lines), default=0))
    prims: list[Prim] = []
    at = x
    for c, (w, ls) in enumerate(zip(widths, lines)):
        prims.append(s.rounded(at, y, w, height, HEAD_FILL, PALE, 4, 1))
        prims += lines_at(ls, at + w / 2, y + PAD + 11, 11, **BOLD, **{'text-anchor': 'middle'}) if centred(c) else lines_at(ls, at + PAD, y + PAD + 11, 11,
            **BOLD)
        at += w
    return s.item('view', (x, y, sum(widths), height), prims)


def column_widths(heads: Sequence[str], rows: Sequence[Sequence[str]], least: float, most: float) -> list[float]:
    """Each column as wide as its widest text up to ``most``, never under its widest word or ``least``."""
    out = []
    for c, head in enumerate(heads):
        word = max(widest(head, 11), *(widest(row[c], 12) for row in rows))
        text = max(whole(head, 11), *(whole(row[c], 12) for row in rows))
        out.append(float(max(least, 12 + word, min(most, 12 + text))))
    return out


def table(heads: Sequence[str], rows: Sequence[Sequence[str]], y: float, widths: Sequence[float], first: Mapping[str, Any] | None = None) -> tuple[list[Item],
    float]:
    """A table of plain texts: the heading row and a row for each; its items and where it ends. ``first`` is the style of the first column."""
    out = [head_item(LEFT, y, widths, heads)]
    for row in rows:
        out.append(row_item(LEFT, bottom(out[-1]), widths, [cell(t, style=first or {}) if c == 0 else cell(t) for c, t in enumerate(row)], 12, 28.0))
    return out, bottom(out[-1])


def bottom(item: Item) -> float:
    return item['bounds']['y'] + item['bounds']['height']


class Part(NamedTuple):
    """One of the things stacked in a cell or a band: the least width it needs, its height at a width, and what it draws at a place."""
    least: float
    height: Callable[[float], float]
    draw: Callable[[float, float, float], list[Prim]]


def text_part(text: str, size: float, **style: Any) -> Part:
    """A wrapped text (no height for a text with no word)."""
    step = STEP[int(size)]
    return Part(widest(text, size), lambda w: step * len(wrap_text(text, w, size)), lambda x, y,
                w: lines_at(wrap_text(text, w, size), x, y + size, size, step, **style))


def gap(height: float) -> Part:
    return Part(0, lambda w: height, lambda x, y, w: [])


def chip_part(word: str, colour: str, high: float, square: bool = False) -> Part:
    """A white chip with an outline, a dot (or a square) in the colour, and its word."""
    width, mark = whole(word, 11) + 26, high / 2 - 4

    def draw(x: float, y: float, _: float) -> list[Prim]:
        shape = s.rounded(x + 6, y + mark, 8, 8, colour, colour, 1, 1) if square else s.oval(x + 6, y + mark, 8, 8, colour, colour, 1)
        return [s.rounded(x, y, width, high, WHITE, colour, high / 2, 1.5), shape, s.label(word, x + 18, y + high / 2 + 4, 11, **BOLD)]
    return Part(width, lambda w: high, draw)


def stack_height(parts: Sequence[Part], width: float) -> float:
    return sum(p.height(width) for p in parts)


def stack(parts: Sequence[Part], x: float, y: float, width: float) -> list[Prim]:
    """The parts one under the other from ``y``."""
    prims: list[Prim] = []
    for p in parts:
        prims += p.draw(x, y, width)
        y += p.height(width)
    return prims


def stack_width(parts: Iterable[Part]) -> float:
    """The least width of a cell that holds the parts."""
    return max((p.least for p in parts), default=0) + 2 * PAD


def stack_row_height(widths: Sequence[float], cells: Sequence[Sequence[Part]]) -> float:
    return max(28.0, *(2 * PAD + stack_height(c, w - 2 * PAD) for c, w in zip(cells, widths)))


def stack_row(x: float, y: float, widths: Sequence[float], cells: Sequence[Sequence[Part]], shaded: int, target: str, height: float | None = None,
              boxes_first: bool = True) -> Item:
    """A row whose cells hold stacked parts; the first ``shaded`` cells have the fill of a heading. The boxes are drawn before every text, or each before its
    own."""
    high = stack_row_height(widths, cells) if height is None else height
    boxes, texts, at = [], [], x
    for c, (w, parts) in enumerate(zip(widths, cells)):
        boxes.append(s.rounded(at, y, w, high, HEAD_FILL if c < shaded else WHITE, PALE, 4, 1))
        texts.append(stack(parts, at + PAD, y + PAD, w - 2 * PAD))
        at += w
    prims = [*boxes, *(p for ps in texts for p in ps)] if boxes_first else [p for box, ps in zip(boxes, texts) for p in (box, *ps)]
    return s.item(target, (x, y, sum(widths), high), prims)


def band_item(blocks: Sequence[Sequence[Part]], wide: float) -> Item:
    """The band at the top: its blocks 4 apart, 8 from the top and the bottom and 12 from the sides."""
    parts = [p for i, block in enumerate(blocks) for p in ([gap(4.0)] if i else []) + list(block)]
    height = 16 + stack_height(parts, wide - 24)
    return s.item('view', (LEFT, TOP, wide, height), [s.rounded(LEFT, TOP, wide, height, '#eff6ff', '#1d4ed8', 8, 1.5),
                                                      *stack(parts, LEFT + 12, TOP + 8, wide - 24)])


def entry_item(text: str, y: float, wide: float, target: str) -> Item:
    """An entry of a list under a table (12, wrapped), 12 from the left edge."""
    lines = wrap_text(text, wide - 24, 12)
    return s.item(target, (LEFT, y, wide, 4 + 15.0 * len(lines)), lines_at(lines, LEFT + 12, y + 14, 12))


def unread(title: str, kind: str) -> str:
    """The entry of an element whose kind is missing or unknown."""
    return ('%s (%s)' % (title, 'kind written: ' + kind if kind else 'no kind written')).strip()


def list_item(heading: str, entries: Iterable[str], y: float, wide: float) -> Item:
    """A list under the picture: the heading (15 bold) and from 6 below it the entries (11, wrapped), 2 between them; with no heading the entries start at the
    left edge."""
    prims: list[Prim] = []
    at, x = y, LEFT
    if heading:
        prims.append(s.label(heading, LEFT, y + 15, 15, **BOLD))
        at, x = y + 21, LEFT + 12
    for entry in entries:
        lines = wrap_text(entry, wide - 24, 11)
        prims += lines_at(lines, x, at + 11, 11)
        at += 14 * len(lines) + 2
    return s.item('view', (LEFT, y, wide, at - y), prims)


def report(diagnostics: list[dict[str, Any]], issues: Iterable[Mapping[str, Any]], view: parse.Record) -> None:
    """The issues of an analysis as diagnostics of the scene; one that names no element is the view's."""
    diagnostics += [{**i, 'target': i['target'] if i['target'] is not None else view.id} for i in issues]


def title_written(record: parse.Record) -> str:
    """The title as written, or nothing (a container with no title is drawn with its identifier: :func:`title_shown`)."""
    return clean_text(record.props.get('title')) or clean_text(record.props.get('name'))


def title_shown(record: parse.Record) -> str:
    """A container with no title at all is drawn with its identifier; an empty title is an empty title."""
    title = record.props.get('title')
    return record.id if title is None and not title_written(record) else title_written(record)


def holders(elements: Sequence[parse.Record]) -> tuple[dict[str, str], set[str]]:
    """Which container holds each element (the first that lists it), and the elements that an object or a container lists."""
    holder: dict[str, str] = {}
    inside: set[str] = set()
    for e in elements:
        for member in member_ids(e):
            inside.add(member)
            if e.role == 'container' and member != e.id:
                holder.setdefault(member, e.id)
    return holder, inside


def note_items(view: parse.Record, elements: Sequence[parse.Record], wide: float) -> list[Item]:
    """The notes of the drawing stand 24 to the right of the widest block, 220 wide, from the top, 20 apart."""
    notes = [e for e in elements if e.role == 'note']
    return note_column(view, notes, LEFT + wide + 24, TOP) if notes else []


def is_dark(view: parse.Record) -> bool:
    """True under a theme marked dark: the fills no theme repairs then take their deep form, which the module that uses them names."""
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    return theme is not None and theme.dark
