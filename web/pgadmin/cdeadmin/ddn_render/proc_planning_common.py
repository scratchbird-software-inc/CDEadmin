##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Parts shared by the planning records: attribution, cohorts, emissions, calendar of events, capability plan and scenario calculations
(``proc_attribution_record``, ``proc_cohort_retention``, ``proc_emissions_inventory``, ``proc_calendar_events``, ``proc_capability_plan``,
``proc_scenario_calc``).

Their chapters build a page from the same parts: a caption box at (32, 64), cells that are rounded boxes, blocks 16 apart, lists of wrapped lines under a
heading and the notes of the drawing at the right. Every size is a fixed number or the label estimate (``rendering-labels.md``, section 2)."""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Mapping, Sequence

from . import parse, vision
from . import proc_kit_quality as kit
from . import proc_shared_lii as s
from .proc_support import make_issue, note_column, wrap_text

LEFT, TOP, GAP, CELL_PAD = 32.0, 64.0, 16.0, 6.0
CAPTION_H, LIST_TITLE, LIST_SIZE, LIST_LINE, LIST_INDENT = 28.0, 15.0, 11.0, 14.0, 12.0
HEAD_FILL, PLAIN, PALE, LINE, CAPTION_FILL = '#f1f5f9', '#ffffff', '#cbd5e1', '#94a3b8', '#f8fafc'
BOLD, MIDDLE = {'font-weight': 700}, {'text-anchor': 'middle'}


def whole(text: str, size: float) -> int:
    """The estimate of the whole text, rounded up."""
    return math.ceil(s.estimate(text, size))


def count_text(number: int, one: str, many: str) -> str:
    return '%d %s' % (number, one if number == 1 else many)


def fold(text: str) -> str:
    """A text as it is compared: capital letters and extra spaces do not count."""
    return ' '.join(text.lower().split())


def is_dark(view: parse.Record) -> bool:
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    return theme is not None and theme.dark


def rows(lines: Sequence[str], x: float, top: float, size: float, step: float, **style: Any) -> list[dict[str, Any]]:
    """Lines of text under each other, the first baseline one text size below ``top``."""
    return [s.label(text, x, top + size + step * i, size, **style) for i, text in enumerate(lines)]


def cell(x: float, y: float, w: float, h: float, fill: str = PLAIN, stroke: str = PALE, width: float = 1, radius: float = 4) -> dict[str, Any]:
    return s.rounded(x, y, w, h, fill, stroke, radius, width)


def caption(text: str) -> tuple[dict[str, Any], float]:
    """The caption box on top of the page, and its width."""
    w = whole(text, 13) + 16
    return s.item('view', (LEFT, TOP, w, CAPTION_H),
                  [s.rounded(LEFT, TOP, w, CAPTION_H, CAPTION_FILL, LINE, 6, 1), s.label(text, LEFT + 8, TOP + 19, 13, **{'font-weight': 600})]), w


def listing(title: str, entries: Sequence[str], y: float, wide: float) -> tuple[list[dict[str, Any]], float]:
    """A heading and one wrapped line for each entry at ``y``; the items (none for no entry) and the bottom of the list."""
    if not entries:
        return [], y
    prims = [s.label(title, LEFT, y + LIST_TITLE, LIST_TITLE, **BOLD)]
    at = y + LIST_TITLE + 6
    for entry in entries:
        lines = wrap_text(entry, wide - 2 * LIST_INDENT, LIST_SIZE)
        prims += rows(lines, LEFT + LIST_INDENT, at, LIST_SIZE, LIST_LINE)
        at += LIST_LINE * len(lines) + 2
    return [s.item('view', (LEFT, y, wide, at - y), prims)], at


def listings(blocks: Iterable[tuple[str, Sequence[str]]], bottom: float, wide: float) -> tuple[list[dict[str, Any]], float]:
    """Lists under each other, each after a gap; the items and the new bottom."""
    out: list[dict[str, Any]] = []
    for title, entries in blocks:
        if entries:
            items, bottom = listing(title, entries, bottom + GAP, wide)
            out += items
    return out, bottom


def notes(view: parse.Record, elements: Sequence[parse.Record], wide: float) -> list[dict[str, Any]]:
    """The notes of the drawing, right of the widest block."""
    return note_column(view, [e for e in elements if e.role == 'note'], LEFT + wide + 24, TOP)


class Issues:
    """The diagnostics of one view: codes with the prefix of the type; what has no element of its own is about the view."""

    def __init__(self, prefix: str, view_id: str, diagnostics: list[dict[str, Any]]):
        self.prefix, self.view_id, self.diagnostics = prefix, view_id, diagnostics

    def _add(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.diagnostics.append(make_issue(self.prefix + code, message, key if key is not None else self.view_id, **flags))

    def wrong(self, code: str, message: str, key: str | None = None) -> None:
        self._add(code, message, key, error=True)

    def missing(self, code: str, message: str, key: str | None = None) -> None:
        """A warning while the file is a draft, an error in a review."""
        self._add(code, message, key, incomplete=True)

    def warn(self, code: str, message: str, key: str | None = None) -> None:
        self._add(code, message, key)


class Holding:
    """Which container holds which object: the first container that lists an object holds it, in the order the container lists its members."""

    def __init__(self, elements: Sequence[parse.Record]):
        self.containers = [e for e in elements if e.role == 'container']
        self.objects = [e for e in elements if e.role == 'object']
        by_key = {o.id: o for o in self.objects}
        container_keys = {c.id for c in self.containers}
        self.holder: dict[str, str] = {}
        self.held: dict[str, list[parse.Record]] = {c.id: [] for c in self.containers}
        self.nested: list[str] = []                                  # containers inside a container
        self.inside_object: list[str] = []                           # elements inside an object
        for c in self.containers:
            for key in kit.member_ids(c):
                if key in container_keys:
                    self.nested.append(key)
                elif key in by_key and key not in self.holder:
                    self.holder[key] = c.id
                    self.held[c.id].append(by_key[key])
        for o in self.objects:
            self.inside_object += [key for key in kit.member_ids(o) if key in container_keys or key in by_key]
        self.nested = list(dict.fromkeys(self.nested))
        self.inside_object = list(dict.fromkeys(self.inside_object))


def repeated_titles(records: Iterable[tuple[str, str]]) -> list[tuple[str, str]]:
    """The (key, title) pairs whose title was already used by an earlier pair; an empty title repeats nothing."""
    seen: set[str] = set()
    out = []
    for key, title in records:
        same = fold(title)
        if same and same in seen:
            out.append((key, title))
        seen.add(same)
    return out


def given(values: Mapping[str, Any], name: str) -> Any:
    """A value as written; an empty text counts as not written."""
    value = values.get(name)
    return None if isinstance(value, str) and not value.strip() else value


def member_ids(record: parse.Record) -> list[str]:
    return kit.member_ids(record)


def month_days(year: int, month: int) -> int:
    leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    return 29 if month == 2 and leap else (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[month - 1]


def day_count(year: int, month: int, day: int) -> int:
    """The day counted from 1970-01-01 (day 0) in the proleptic Gregorian calendar."""
    y = year - (month <= 2)
    era, of_era = divmod(y, 400)
    of_year = (153 * ((month + 9) % 12) + 2) // 5 + day - 1
    return era * 146097 + of_era * 365 + of_era // 4 - of_era // 100 + of_year - 719468


def civil(day: int) -> tuple[int, int, int]:
    """The year, month and day of a day counted from 1970-01-01."""
    era, of_era = divmod(day + 719468, 146097)
    year = (of_era - of_era // 1460 + of_era // 36524 - of_era // 146096) // 365
    of_year = of_era - (365 * year + year // 4 - year // 100)
    shifted = (5 * of_year + 2) // 153
    month = shifted + 3 if shifted < 10 else shifted - 9
    return year + era * 400 + (month <= 2), month, of_year - (153 * shifted + 2) // 5 + 1


def weekday(day: int) -> int:
    """Monday 0 to Sunday 6."""
    return (day + 3) % 7


def day_number(value: Any) -> int | None:
    """The day of a text written year-month-day (``2026-03-05``) that is a real calendar day, else None."""
    found = re.fullmatch(r'([0-9]{4})-([0-9]{2})-([0-9]{2})', value.strip()) if isinstance(value, str) else None
    if not found:
        return None
    year, month, day = map(int, found.groups())
    return day_count(year, month, day) if 1 <= month <= 12 and 1 <= day <= month_days(year, month) else None


def setting(record: parse.Record, family: str) -> Mapping[str, Any]:
    return s.metadata(record, family)
