##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the record types ``prov.record@1``, ``runlin.record@1`` and ``val.plan@1`` share.

Their rendering chapters describe the same parts with the same numbers: a header band, headings, boxes of stacked text, tables whose rows grow with their
text, chips for a word, the list of elements whose kind cannot be read, and the caption. Each type keeps its own matches, counts and checks."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, NamedTuple, Sequence

from . import parse
from . import proc_register_common as g
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, note_column, round2, wrap_text

LEFT, TOP, GAP, PAD = 32.0, 64.0, 16.0, 6.0
BLUE, SLATE, GREY, PALE = '#1d4ed8', '#64748b', '#94a3b8', '#cbd5e1'
BAND_FILL, HEAD_FILL, WHITE = '#eff6ff', '#f1f5f9', '#ffffff'
STEP = {16: 20.0, 13: 17.0, 12: 15.0, 11: 14.0}                        # the distance of two lines of a size
BOLD, SEMI, FAINT = {'font-weight': 700}, {'font-weight': 600}, {'opacity': 0.75}
ROW_LEAST = 28.0
Item = dict[str, Any]
Prim = dict[str, Any]


class Para(NamedTuple):
    """A wrapped text: its lines, its size and its style."""
    lines: Sequence[str]
    size: int
    style: Mapping[str, Any] = {}

    @property
    def height(self) -> float:
        return STEP[self.size] * len(self.lines)


def para(text: str, width: float, size: int, style: Mapping[str, Any] | None = None) -> Para:
    return Para(wrap_text(text, width, size), size, style or {})


def height_of(paras: Iterable[Para]) -> float:
    return sum(t.height for t in paras)


def stack(paras: Iterable[Para], x: float, y: float) -> list[Prim]:
    """Texts one under the other from ``y``; the first baseline of each is its size below its start."""
    out: list[Prim] = []
    for t in paras:
        out += g.lines_at(t.lines, x, y + t.size, t.size, STEP[t.size], **t.style)
        y += t.height
    return out


@dataclass
class Element:
    """An object of the record: its place among the objects of its kind, from 1, and its texts."""
    key: str
    title: str
    kind: str
    texts: Mapping[str, str]
    number: int = 0

    def __getitem__(self, name: str) -> str:
        return self.texts.get(name, '')


@dataclass
class Record:
    """The objects of a view by kind, in the order written, those of no known kind, and the diagnostics found so far."""
    view_id: str
    code: str
    options: Mapping[str, str]
    kinds: dict[str, list[Element]]
    others: list[Element] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)

    def issue(self, code: str, message: str, key: str | None = None, **flags: bool) -> None:
        self.issues.append(make_issue('%s-%s' % (self.code, code), message, key or self.view_id, **flags))

    def repeated(self, kind: str, name: str = '') -> None:
        """A warning for each element that repeats the title (or the text ``name``) of an earlier one."""
        seen: set[str] = set()
        for e in self.kinds[kind]:
            written = e[name] if name else e.title
            if g.same(written) in seen:
                self.issue('DUPLICATE', 'Two %ss have the same %s: %s' % (kind, name or 'title', written), e.key)
            elif written:
                seen.add(g.same(written))


def read(view: parse.Record, elements: Sequence[parse.Record], family: str, code: str, kinds: Sequence[str]) -> Record:
    record = Record(view.id, code, {k: clean_text(v) for k, v in s.options(view).items()}, {k: [] for k in kinds})
    words = ', '.join(kinds[:-1]) + ' or ' + kinds[-1]
    for e in elements:
        if e.role != 'object':
            continue
        texts = {k: clean_text(v) for k, v in s.metadata(e, family).items()}
        found = Element(e.id, clean_text(e.props.get('title')), texts.get('kind', ''), texts)
        if found.kind in record.kinds:
            record.kinds[found.kind].append(found)
            found.number = len(record.kinds[found.kind])
            continue
        record.others.append(found)
        if found.kind:
            record.issue('KIND', 'The kind %s is not %s' % (found.kind, words), e.id, error=True)
        else:
            record.issue('KIND', 'No kind is written: write %s' % words, e.id, incomplete=True)
    return record


def finder(elements: Iterable[Element]) -> dict[str, Element]:
    """Elements by title and by id, without capitals and spaces at both ends; the first in the order written wins."""
    out: dict[str, Element] = {}
    for e in elements:
        for name in (e.title, e['id']):
            if name:
                out.setdefault(g.same(name), e)
    return out


def counted(words: Sequence[str], written: Sequence[str]) -> str:
    """One ``word count`` for each word that is written at least once, in the fixed order; nothing when none is."""
    return ', '.join('%s %d' % (w, written.count(w)) for w in words if w in written)


def band(groups: Sequence[Sequence[Para]], width: float) -> Item | None:
    """The header band: the groups that hold text, 4 apart; nothing when none does."""
    shown = [group for group in groups if height_of(group)]
    if not shown:
        return None
    height = 16 + sum(map(height_of, shown)) + 4.0 * (len(shown) - 1)
    prims = [s.rounded(LEFT, TOP, width, height, BAND_FILL, BLUE, 8, 1.5)]
    y = TOP + 8
    for group in shown:
        prims += stack(group, LEFT + 12, y)
        y += height_of(group) + 4
    return s.item('view', (LEFT, TOP, width, height), prims)


def heading(text: str, y: float, width: float) -> Item:
    """A heading 14 high; what it heads starts 4 below it."""
    return s.item('view', (LEFT, y, width, 14.0), [s.label(text, LEFT, y + 11, 11, **BOLD)])


def chip_width(word: str) -> float:
    return g.whole(word, 11) + 26.0


def chip(word: str, x: float, y: float, height: float, colour: str) -> list[Prim]:
    """A white chip with an outline and a dot in the colour of the word: the word is always drawn, so the colour is never the only sign."""
    return [s.rounded(x, y, chip_width(word), height, WHITE, colour, height / 2, 1.5), s.oval(x + 6, y + height / 2 - 4, 8, 8, colour, colour, 1),
            s.label(word, x + 18, y + height / 2 + 4, 11, **BOLD)]


def column(least: float, heads: str, needs: Iterable[float]) -> float:
    """The width of a column: at least ``least``, the widest word of its heading, and what its cells need; 6 is left on both sides of a text."""
    return max(least, 2 * PAD + max([g.widest(heads, 11), *needs]))


def head_row(heads: Sequence[str], widths: Sequence[float], y: float, drop: float = 0.0) -> Item:
    """The headings of a table, each ``drop`` lower in its cell than a text stands in a row."""
    lines = [wrap_text(h, w - 2 * PAD, 11) for h, w in zip(heads, widths)]
    height = max(ROW_LEAST, 2 * PAD + 14.0 * max(map(len, lines)))
    prims: list[Prim] = []
    x = LEFT
    for w, ls in zip(widths, lines):
        prims.append(s.rounded(x, y, w, height, HEAD_FILL, PALE, 4, 1))
        prims += g.lines_at(ls, x + PAD, y + PAD + 11 + drop, 11, **BOLD)
        x += w
    return s.item('view', (LEFT, y, sum(widths), height), prims)


def row(target: str, y: float, widths: Sequence[float], height: float, pale: int, content: Iterable[Prim]) -> Item:
    """A row of a table: its cells (the first ``pale`` of them tinted) and then what stands in them."""
    prims: list[Prim] = []
    x = LEFT
    for i, w in enumerate(widths):
        prims.append(s.rounded(x, y, w, height, HEAD_FILL if i < pale else WHITE, PALE, 4, 1))
        x += w
    return s.item(target, (LEFT, y, sum(widths), height), [*prims, *content])


def starts(widths: Sequence[float]) -> list[float]:
    """Where the text of each column starts."""
    return [LEFT + PAD + sum(widths[:i]) for i in range(len(widths))]


def arrow(a: tuple[float, float], z: tuple[float, float]) -> list[Prim]:
    """A straight line with a filled head, its tip at ``z``; the line stops at the base of the head."""
    length = math.dist(a, z) or 1.0
    ux, uy = (z[0] - a[0]) / length, (z[1] - a[1]) / length
    bx, by = z[0] - 10 * ux, z[1] - 10 * uy
    corners = [(round2(x), round2(y)) for x, y in (z, (bx - 5 * uy, by + 5 * ux), (bx + 5 * uy, by - 5 * ux))]
    return [s.line(a, (round2(bx), round2(by)), SLATE, 1.5), s.polygon(corners, SLATE, SLATE, 1)]


def closing(view: parse.Record, elements: Sequence[parse.Record], record: Record, caption: str, end: float, wide: float) -> list[Item]:
    """What stands under every record: the elements whose kind cannot be read, the caption, and the notes at the right."""
    out: list[Item] = []
    if record.others:
        out.append(heading('Kind missing or unknown', end + GAP, wide))
        y = end + GAP + 18
        for e in record.others:
            text = para('%s (%s)' % (e.title, 'kind written: ' + e.kind if e.kind else 'no kind written'), wide - 24, 12)
            out.append(s.item(e.key, (LEFT, y, wide, 4 + text.height), stack([text], LEFT + 12, y + 2)))
            y += 4 + text.height
        end = y
    out.append(g.strip(caption, end + 24, exact=True))
    return out + note_column(view, [e for e in elements if e.role == 'note'], LEFT + wide + 24, TOP)


def ceiling(text: str, size: float) -> float:
    """The estimate of a whole text, rounded up."""
    return float(math.ceil(s.estimate(text, size)))
