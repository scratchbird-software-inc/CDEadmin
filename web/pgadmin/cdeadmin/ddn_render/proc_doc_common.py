##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the documentation pages share (``doc.explain``, ``doc.howto``, ``doc.publish``, ``doc.reference``, ``doc.topicmap``, ``doc.tutorial`` and
``term.glossary``).

Each of these types draws a page of authored text: lines of wrapped text, a caption strip, tables of cells, and lists under the picture. Their rendering
chapters give the same numbers for those parts (``rendering-doc-publish.md`` sections 4 and 6 have them in full); the numbers that differ stay in the module of
the type. Every width is the label estimate (``rendering-labels.md``, section 2)."""

from __future__ import annotations

import math
import re
from typing import Any, Callable, Mapping, Sequence

from . import parse, vision
from . import proc_kit_quality as kit
from . import proc_shared_lii as s
from .proc_support import clean_text, js_text, make_issue, note_column, widest_word, wrap_text

LEFT, TOP, GAP = 32.0, 64.0, 16.0
PALE, GREY, SLATE, RULE, WHITE, CELL = '#f8fafc', '#94a3b8', '#64748b', '#cbd5e1', '#ffffff', '#f1f5f9'
BOLD, SEMI, CENTRE = {'font-weight': 700}, {'font-weight': 600}, {'text-anchor': 'middle'}
DASH = '4 3'
Prim = dict[str, Any]


def whole(text: str, size: float) -> int:
    return math.ceil(s.estimate(text, size))


def widest(texts: Sequence[str], size: float) -> float:
    """The widest word of several texts."""
    return max((widest_word(t, size) for t in texts), default=0.0)


def most_lines(texts: Sequence[str], limit: float, size: float) -> int:
    return max((len(wrap_text(t, limit, size)) for t in texts), default=0)


def rows(lines: Sequence[str], x: float, first: float, step: float, size: float, **style: Any) -> list[Prim]:
    """Lines of text, the first on the baseline ``first`` and each next one ``step`` lower."""
    return [s.label(line, x, first + step * i, size, **style) for i, line in enumerate(lines)]


def fold(text: str) -> str:
    """Names are compared in lower case, with no white space at the ends and one space for each run inside."""
    return ' '.join(text.lower().split())


def whole_number(value: Any, most: int, *, zeros: bool = False) -> int | None:
    """A whole number from 1 to ``most``, written as a number or as a text of digits (a leading zero only when ``zeros`` allows it); None for anything else."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        text = value.strip()
        if not re.fullmatch(r'[0-9]{1,%d}' % len(str(most)) if zeros else r'[1-9][0-9]{0,%d}' % (len(str(most)) - 1), text):
            return None
        number: float = int(text)
    elif isinstance(value, (int, float)) and math.isfinite(value) and float(value).is_integer():
        number = int(value)
    else:
        return None
    return int(number) if 1 <= number <= most else None


def written(value: Any) -> str:
    """A value as the author wrote it, for the lists of what is not read: texts trimmed, numbers and words of the language as text, '' when nothing is
    written."""
    if value is None or isinstance(value, (Mapping, list)):
        return ''
    return clean_text(value) or ('' if isinstance(value, str) else js_text(value))


def plural(count: int, one: str, many: str | None = None) -> str:
    return '%d %s' % (count, one if count == 1 else many or one + 's')


def own_title(record: parse.Record) -> str:
    """The title as written, '' when there is none (the identifier never stands in for a title in these types)."""
    return s.text_of(record.props.get('title'))


def parents(elements: Sequence[parse.Record], role: str | None = None) -> dict[str, parse.Record]:
    """The element (of one role, when given) that holds each element: the first one, in the order written, that lists it as a member."""
    known = {e.id for e in elements}
    out: dict[str, parse.Record] = {}
    for e in elements:
        if role is not None and e.role != role:
            continue
        for member in kit.member_ids(e):
            if member in known and member != e.id:
                out.setdefault(member, e)
    return out


class Issues:
    """The diagnostics of one type: the prefix, and the two levels of the rules (a wrong value; a value that is only missing)."""

    def __init__(self, prefix: str, sink: list[dict[str, Any]], view: parse.Record) -> None:
        self.prefix, self.sink, self.view = prefix, sink, view

    def _add(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.sink.append(make_issue('SBN-%s-%s' % (self.prefix, code), message, key or self.view.id, **flags))

    def error(self, code: str, message: str, key: str | None = None) -> None:
        self._add(code, message, key, error=True)

    def warning(self, code: str, message: str, key: str | None = None) -> None:
        self._add(code, message, key)

    def missing(self, code: str, message: str, key: str | None = None) -> None:
        """A warning while the file is a draft and an error in a review."""
        self._add(code, message, key, incomplete=True)


class Page:
    """The items of a page, added from the top down."""

    def __init__(self, view: parse.Record) -> None:
        theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
        self.view = view
        self.theme = theme
        self.dark = theme is not None and theme.dark
        self.items: list[dict[str, Any]] = []

    def shade(self, light: str, deep: str) -> str:
        """A fill the theme does not repair takes its deep form under a dark theme."""
        return deep if self.dark else light

    def add(self, x: float, y: float, w: float, h: float, prims: Sequence[Prim], layer: str = 'content') -> None:
        self.items.append(s.item('view', (x, y, w, h), prims, layer))

    def caption(self, text: str, y: float = TOP) -> float:
        """The caption strip, 28 high; gives its width."""
        width = whole(text, 13) + 16.0
        self.add(LEFT, y, width, 28.0, [s.rounded(LEFT, y, width, 28.0, PALE, GREY, 6, 1), s.label(text, LEFT + 8, y + 19, 13, **SEMI)])
        return width

    def lists(self, sections: Sequence[tuple[str, Sequence[str]]], end: float, wide: float) -> float:
        """The lists under the picture, each after a gap of 16; one with no entry is not drawn. Gives the end of the last one."""
        for heading, entries in sections:
            if not entries:
                continue
            top = end + GAP
            prims = [s.label(heading, LEFT, top + 15, 15, **BOLD)]
            y = top + 21
            for entry in entries:
                lines = wrap_text(entry, wide - 24, 11)
                prims += rows(lines, LEFT + 12, y + 11, 14, 11)
                y += 14 * len(lines) + 2
            self.add(LEFT, top, wide, y - top, prims)
            end = y
        return end

    def table(self, table: 'Table', end: float) -> float:
        """A heading, a header row and the rows, after a gap of 16; a table with no row is not drawn."""
        if not table.cells:
            return end
        top = end + GAP
        self.add(LEFT, top, whole(table.heading, 15), 19.0, [s.label(table.heading, LEFT, top + 15, 15, **BOLD)])
        y = top + 21
        y = self._row(table, table.columns, y, 24, 11, 14, CELL, BOLD)
        for cells in table.cells:
            y = self._row(table, cells, y, 28, 12, 15, WHITE, {})
        return y

    def _row(self, table: 'Table', cells: Sequence[str], y: float, least: float, size: float, step: float, fill: str, style: Mapping[str, Any]) -> float:
        lines = [wrap_text(c, w - 12, size) for c, w in zip(cells, table.widths)]
        height = max(least, 12 + step * max(len(x) for x in lines))
        prims: list[Prim] = []
        x = LEFT
        for part, width in zip(lines, table.widths):
            prims += [s.rounded(x, y, width, height, fill, RULE, 4, 1), *rows(part, x + 6, y + 6 + size, step, size, **style)]
            x += width
        self.add(LEFT, y, table.width, height, prims)
        return y + height

    def finish(self, notes: Sequence[parse.Record], wide: float) -> tuple[list[dict[str, Any]], None]:
        """The items with the notes of the drawing, 24 to the right of the widest block."""
        cards = note_column(self.view, notes, LEFT + wide + 24, TOP)
        return [*self.items, *([self._themed(card, note) for card, note in zip(cards, notes)] if self.dark else cards)], None

    def _themed(self, card: dict[str, Any], note: parse.Record) -> dict[str, Any]:
        """A note is a card of the theme: under a dark theme it has the surface and the line colour of the theme wherever the file wrote no colour for it."""
        written = [note.props, *(u['props'] for u in self.view.uses if u['target'] == note.id)]
        own = {name: any(isinstance(p.get(name), Mapping) and p[name].get('color') for p in written) for name in ('background', 'border', 'symbol')}
        out = []
        for prim in card['primitives']:
            if prim['kind'] == 'rect':
                paint = dict(prim['paint'])
                if not own['background']:
                    paint['fill'] = self.theme.surface
                if paint['stroke'] != 'none' and not own['border'] and not own['symbol']:
                    paint['stroke'] = self.theme.rule
                prim = {**prim, 'paint': paint}
            out.append(prim)
        return {**card, 'primitives': out}


class Table:
    """The texts of a table and its column widths: as wide as the widest text up to 240, never narrower than the widest word or 64."""

    def __init__(self, heading: str, columns: Sequence[str], cells: Sequence[Sequence[str]]) -> None:
        self.heading, self.columns, self.cells = heading, columns, cells
        self.widths = [self._width(name, [row[i] for row in cells]) for i, name in enumerate(columns)]
        self.width = sum(self.widths) if cells else 0.0

    @staticmethod
    def _width(name: str, texts: Sequence[str]) -> float:
        whole_of = max([whole(name, 11), *(whole(t, 12) for t in texts if t)])
        return max(64.0, 12 + max(widest([name], 11), widest(texts, 12)), min(240.0, 12.0 + whole_of))


def joined(parts: Sequence[str], between: str = ': ') -> str:
    return between.join(p for p in parts if p)


def groups(items: Sequence[Any], key: Callable[[Any], Any]) -> dict[Any, list[Any]]:
    out: dict[Any, list[Any]] = {}
    for item in items:
        out.setdefault(key(item), []).append(item)
    return out
