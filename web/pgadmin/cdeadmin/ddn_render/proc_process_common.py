##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the process records share (``process.conformance@1``, ``process.discovery@1``, ``process.performance@1``, ``production.flow@1``,
``procurement.flow@1`` and ``role.resp@1``): the caption strip, paragraphs, headings, table rows and the lists under a picture, and the reading of an
authored event log.

The drawing chapters give these parts the same geometry and differ in a few numbers, which are parameters here. The event log follows the rules files of
the three ``process.*`` types: times are read as UTC, at most 500 events, 60 cases and 30 activities are read, and the events of a case are ordered by
finish time and then by the order written. The reasons an event is not read are returned as codes, because each type has its own words for them."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_support import clean_text, note_column, widest_word, wrap_text

LEFT, TOP = 32.0, 64.0
WHITE, PALE, STRIP, HEAVY = '#ffffff', '#f1f5f9', '#f8fafc', '#e2e8f0'
GREY, OUTLINE, SLATE = '#cbd5e1', '#94a3b8', '#64748b'
ACCENT_DARK, DEEP = '#93a8c1', '#16233a'                              # lines and heavy cells under a theme marked dark
GAP = 16.0
MAX_EVENTS, MAX_CASES, MAX_ACTIVITIES = 500, 60, 30


def whole(text: str, size: float) -> int:
    """The estimate of a whole text, rounded up."""
    return math.ceil(s.estimate(text, size))


def widest(texts: Iterable[str], size: float) -> float:
    """The estimate of the widest word of several texts, rounded up; 0 when there is no word."""
    return max((widest_word(t, size) for t in texts), default=0.0)


def written(value: Any) -> str:
    """An authored value as text, trimmed: text and numbers as written, ``true`` and ``false`` as words; anything else is not written."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return clean_text(value)


def plural(count: int, one: str, many: str | None = None) -> str:
    return '%d %s' % (count, one if count == 1 else many or one + 's')


def is_dark(view: parse.Record) -> bool:
    from . import vision
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    return theme is not None and theme.dark


def member_ids(record: parse.Record) -> list[str]:
    """The ids an element lists as its members, in the order written."""
    items = s.deep(record.props, 'members', 'items') or []
    return [i['id'] for i in items if isinstance(i, Mapping) and isinstance(i.get('id'), str)]


def texts(lines: Sequence[str], x: float, y: float, size: float, step: float, **style: Any) -> list[dict[str, Any]]:
    """Lines of text one under the other, the first baseline at ``y``."""
    return [s.label(t, x, y + step * k, size, style.get('fill', s.INK), **{k_: v for k_, v in style.items() if k_ != 'fill'}) for k, t in enumerate(lines)]


def caption_strip(caption: str, y: float = TOP) -> dict[str, Any]:
    width = whole(caption, 13) + 16.0
    return s.item('view', (LEFT, y, width, 28.0),
                  [s.rounded(LEFT, y, width, 28.0, STRIP, OUTLINE, 6, 1), s.label(caption, LEFT + 8, y + 19, 13, **{'font-weight': 600})])


def heading(text: str, y: float, size: float = 13, height: float = 15) -> dict[str, Any]:
    """A bold title in a box as wide as the text."""
    return s.item('view', (LEFT, y, whole(text, size), height), [s.label(text, LEFT, y + size, size, **{'font-weight': 700})])


def paragraph(text: str, y: float, limit: float, width: float, size: float = 11, step: float = 14, after: float = 0, **style: Any) -> dict[str, Any]:
    """A wrapped text as one item, ``width`` wide, the first baseline ``size`` below its top."""
    lines = wrap_text(text, limit, size)
    return s.item('view', (LEFT, y, width, step * len(lines) + after), texts(lines, LEFT, y + size, size, step, **style))


def bottom(item: Mapping[str, Any]) -> float:
    return item['bounds']['y'] + item['bounds']['height']


@dataclass
class Cell:
    """One cell of a table: its text and how the cell is drawn."""
    text: str
    weight: int | None = None
    centre: bool = False
    fill: str = WHITE
    stroke: str = GREY
    line: float = 1
    dash: str | None = None
    middle: bool = False                                               # the text stands in the middle of the row's height
    one_line: bool = False                                             # the text is not wrapped


def heads(titles: Sequence[str], centred: Sequence[bool] = ()) -> list[Cell]:
    """The cells of a heading row."""
    return [Cell(t, 700, bool(centred[i]) if i < len(centred) else False, PALE) for i, t in enumerate(titles)]


def table_row(y: float, widths: Sequence[float], cells: Sequence[Cell], least: float = 28, size: float = 12, step: float = 15, middle: bool = False,
              x: float = LEFT) -> dict[str, Any]:
    """A row of a table as one item. Texts are wrapped at the width of their column less 12; a centred text starts at the first baseline like the others,
    or stands in the middle of the row's height when ``middle`` is set for the row."""
    wrapped = [[c.text] if c.one_line else wrap_text(c.text, w - 12, size) for c, w in zip(cells, widths)]
    height = max(least, 12 + step * max([1, *map(len, wrapped)]))
    prims: list[dict[str, Any]] = []
    at = x
    for cell, lines, width in zip(cells, wrapped, widths):
        prims.append(s.rounded(at, y, width, height, cell.fill, cell.stroke, 4, cell.line, cell.dash))
        style: dict[str, Any] = {'font-weight': cell.weight} if cell.weight else {}
        first = y + 6 + size
        if cell.centre:
            style['text-anchor'] = 'middle'
        if cell.middle or cell.centre and middle:
            first = y + height / 2 + 4 - step * (len(lines) - 1) / 2
        prims += texts(lines, at + width / 2 if cell.centre else at + 6, first, size, step, **style)
        at += width
    return s.item('view', (x, y, at - x, height), prims)


def head_row(y: float, widths: Sequence[float], titles: Sequence[str], centred: Sequence[bool] = ()) -> dict[str, Any]:
    return table_row(y, widths, heads(titles, centred), 24, 11, 14)


def table(y: float, widths: Sequence[float], title: str, head: Sequence[str], rows: Sequence[Sequence[Cell]], centred: Sequence[bool] = (), least: float = 28,
          middle: bool = False) -> list[dict[str, Any]]:
    """A heading (13 bold, 15 high), 6 below it the heading row, and the rows without a gap; each is an item."""
    out = [heading(title, y), head_row(y + 21, widths, head, centred)]
    for row in rows:
        out.append(table_row(bottom(out[-1]), widths, row, least, middle=middle))
    return out


def text_list(title: str, entries: Sequence[str], y: float, wide: float) -> dict[str, Any]:
    """A list under a picture: the heading (15 bold) and the entries (11), each wrapped at ``wide - 24`` and 12 in, 2 between entries."""
    prims = [s.label(title, LEFT, y + 15, 15, **{'font-weight': 700})]
    at = y + 21
    for entry in entries:
        lines = wrap_text(entry, wide - 24, 11)
        prims += texts(lines, LEFT + 12, at + 11, 11, 14)
        at += 14 * len(lines) + 2
    return s.item('view', (LEFT, y, wide, at - y), prims)


def lists_and_notes(view: parse.Record, elements: Sequence[parse.Record], lists: Sequence[tuple[str, Sequence[str]]], y: float,
                    wide: float) -> list[dict[str, Any]]:
    """The lists that have a line, each after a gap of 16 below ``y``, and the notes of the drawing to the right of the widest block."""
    out: list[dict[str, Any]] = []
    for title, entries in lists:
        if entries:
            out.append(text_list(title, entries, y + GAP, wide))
            y = bottom(out[-1])
    return out + note_column(view, [e for e in elements if e.role == 'note'], LEFT + wide + 24, TOP)


def arrow_head(tip: tuple[float, float], direction: tuple[float, float], colour: str) -> dict[str, Any]:
    """A filled head 10 long and 8 wide; ``direction`` is a unit vector."""
    bx, by = tip[0] - 10 * direction[0], tip[1] - 10 * direction[1]
    nx, ny = -direction[1] * 4, direction[0] * 4
    return s.polygon([tip, (bx + nx, by + ny), (bx - nx, by - ny)], colour, colour, 1)


# The event log --------------------------------------------------------------------------------------------------------------------------------------

_TIME = re.compile(r'([0-9]{4})-([0-9]{2})-([0-9]{2})(?:T([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?)?Z?')
_DATE = re.compile(r'[0-9]{4}-[0-9]{2}-[0-9]{2}')


def read_time(text: str) -> int | None:
    """A time as seconds (UTC), or ``None`` when it does not read: a day that does not exist, a clock past 23:59:59, an offset or any other text."""
    match = _TIME.fullmatch(text)
    if match is None:
        return None
    try:
        return int(datetime(*(int(p or 0) for p in match.groups()), tzinfo=timezone.utc).timestamp())
    except ValueError:
        return None


def is_date(text: str) -> bool:
    """A day of the calendar written ``YYYY-MM-DD``."""
    return _DATE.fullmatch(text) is not None and read_time(text) is not None


@dataclass
class Event:
    """An event as written. ``reason`` is empty when it is read, else ``missing``, ``limit-events``, ``time``, ``start-time``, ``order``, ``limit-cases`` or
    ``limit-activities``; ``absent`` names the missing fields."""
    key: str
    case: str
    activity: str
    at: str
    start: str
    note: str
    title: str
    finish: int = 0
    began: int | None = None
    reason: str = ''
    absent: list[str] = field(default_factory=list)


@dataclass
class Case:
    name: str
    events: list[Event]

    @property
    def trace(self) -> tuple[str, ...]:
        return tuple(e.activity for e in self.events)


@dataclass
class Variant:
    name: str
    trace: tuple[str, ...]
    cases: list[Case]


@dataclass
class Log:
    events: list[Event]                                                # the events read, in the order written
    cases: list[Case]                                                  # in the order of their first event written, each in time order


def event_of(record: parse.Record, block: str) -> Event:
    meta = s.metadata(record, block)
    at = {name: written(meta.get(name)) for name in ('case', 'activity', 'at', 'start', 'note')}
    return Event(record.id, at['case'], at['activity'], at['at'], at['start'], at['note'], written(record.props.get('title')))


def read_log(events: Sequence[Event], count_read: bool = False) -> Log:
    """Mark the events that are not read and group the others. The limits are applied in the order written: the first 500 events that have a case, an
    activity and a finish time are looked at or, with ``count_read``, as many as it takes to read 500."""
    complete = 0
    read: list[Event] = []
    cases: dict[str, list[Event]] = {}
    activities: set[str] = set()
    for e in events:
        e.absent = [name for name in ('case', 'activity', 'at') if not getattr(e, name)]
        if e.absent:
            e.reason = 'missing'
            continue
        complete += 1
        finish, began = read_time(e.at), read_time(e.start) if e.start else None
        if not count_read and complete > MAX_EVENTS:
            e.reason = 'limit-events'
        elif finish is None:
            e.reason = 'time'
        elif e.start and began is None:
            e.reason = 'start-time'
        elif began is not None and began > finish:
            e.reason = 'order'
        elif count_read and len(read) >= MAX_EVENTS:
            e.reason = 'limit-events'
        elif e.case not in cases and len(cases) >= MAX_CASES:
            e.reason = 'limit-cases'
        elif e.activity not in activities and len(activities) >= MAX_ACTIVITIES:
            e.reason = 'limit-activities'
        if e.reason:
            continue
        e.finish, e.began = finish, began
        read.append(e)
        cases.setdefault(e.case, []).append(e)
        activities.add(e.activity)
    return Log(read, [Case(name, sorted(own, key=lambda e: e.finish)) for name, own in cases.items()])


def variants(cases: Sequence[Case]) -> list[Variant]:
    """The distinct traces, the most cases first and then by the first case, named V1, V2 and so on."""
    found: dict[tuple[str, ...], list[Case]] = {}
    for case in cases:
        found.setdefault(case.trace, []).append(case)
    ranked = sorted(found.items(), key=lambda entry: -len(entry[1]))
    return [Variant('V%d' % (i + 1), trace, own) for i, (trace, own) in enumerate(ranked)]
