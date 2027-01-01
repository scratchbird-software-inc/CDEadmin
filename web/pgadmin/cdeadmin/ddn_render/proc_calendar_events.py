##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Calendars of events, ``calendar.events@1`` (``rendering-calendar-events.md``, the rules in ``CALENDAR-EVENTS-RULES.md``).

One month as a grid of weeks: each entry is a chip (one day) or a bar (several days, split at the end of a week row) in the colour of its kind with the mark of
its status, then the legend, the count of the entries of other months and the lists. Only whole-day arithmetic on the dates written is done: no clock and no
locale is read, and nothing is scheduled or suggested."""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .data_surfaces import _MONTH_NAMES, month_label
from .proc_support import clean_text, js_text

MAX_ENTRIES, LINES = 120, 4
DAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')
DAY_NAMES = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
LANGUAGES = frozenset((*_MONTH_NAMES, 'ja', 'ko', 'zh-Hans', 'zh-Hant'))
COLOURS = ('#337DB7', '#34976E', '#AC6538', '#8259B1', '#967421', '#347D8E', '#AC5573')
NO_KIND, CANCELLED, NO_MONTH = '#64748B', '#94a3b8', 'Nothing to show: no month is written and no entry has a date.'
CELL_W, CELL_H, HEAD_H, CHIP_H, LANE_H, LANE_TOP = 120.0, 86.0, 24.0, 14.0, 16.0, 20.0
GRID_W = 7 * CELL_W


def _tint(colour: str, dark: bool) -> str:
    channels = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return '#' + ''.join('%02x' % int((c * 0.4 if dark else c + (255 - c) * 0.8) + 0.5) for c in channels)


def _date_text(day: int) -> str:
    return '%04d-%02d-%02d' % p.civil(day)


def analyse(elements: Sequence[parse.Record], options: Mapping[str, Any], issues: p.Issues) -> dict[str, Any]:
    """The month, the entries of the month in the order written, the number of the others and the lines of what is not drawn."""
    objects = [e for e in elements if e.role == 'object']
    if not objects:
        issues.warn('EMPTY', 'No entry is written')
    entries: list[dict[str, Any]] = []
    not_drawn: list[str] = []
    ids: set[str] = set()
    for number, o in enumerate(objects[:MAX_ENTRIES], 1):
        x = p.setting(o, 'x_calevent')
        title = clean_text(x.get('title')) or s.text_of(o.props.get('title'))
        if not title:
            issues.warn('NAME', 'This entry has no title', o.id)
            title = 'Entry %d' % number
        ident = clean_text(x.get('id'))
        if ident and ident in ids:
            issues.warn('DUPLICATE', 'Two entries have the id %s' % ident, o.id)
        ids.add(ident)
        raw_start, raw_end = p.given(x, 'start'), p.given(x, 'end')
        start, end = p.day_number(raw_start), p.day_number(raw_end)
        reason = ''
        if raw_start is None:
            issues.missing('DATE', 'This entry has no start: it is not drawn', o.id)
            reason = 'no start written'
        elif start is None:
            issues.wrong('DATE', 'The start must be a real date written year-month-day: the entry is not drawn', o.id)
            reason = 'the start %s is not a date' % js_text(raw_start)
        if raw_end is not None and end is None:
            issues.wrong('DATE', 'The end must be a real date written year-month-day: the entry is not drawn', o.id)
            reason = reason or 'the end %s is not a date' % js_text(raw_end)
        elif start is not None and end is not None and end <= start:
            issues.wrong('ORDER', 'The end is the first day after the entry: it must be after the start', o.id)
            reason = 'the end %s is not after the start %s' % (raw_end, raw_start)
        if reason:
            not_drawn.append('%s: %s, not drawn' % (title, reason))
        else:
            entries.append({'title': title, 'first': start, 'last': start if end is None else end - 1, 'kind': clean_text(x.get('kind')),
                            'status': clean_text(x.get('status')),
                            'link': clean_text(x.get('link'))})
    past = len(objects) - MAX_ENTRIES
    if past > 0:
        issues.wrong('LIMIT', 'More than %d entries: the others are not drawn' % MAX_ENTRIES)
        not_drawn.append('%s past the limit of %d, not drawn' % (p.count_text(past, 'entry', 'entries'), MAX_ENTRIES))

    def option(name: str, good: bool, message: str) -> Any:
        """The option, or None with a diagnostic when it is written and wrong."""
        value = p.given(options, name)
        if value is not None and not good:
            issues.wrong('MONTH' if name == 'month' else 'OPTION', message)
        return value if good else None
    month = re.fullmatch(r'([0-9]{4})-(0[1-9]|1[0-2])', s.text_of(options.get('month')))
    option('month', month is not None, 'The month must be written year-month, for example 2026-03')
    week_start = option('week_start', s.text_of(options.get('week_start')) in DAYS, 'week_start must be one of %s' % ', '.join(DAYS))
    language = option('language', s.text_of(options.get('language')) in LANGUAGES, 'The language is not an interface language')
    today = p.day_number(options.get('today'))
    option('today', today is not None, 'today must be a real date written year-month-day')
    result: dict[str, Any] = {'entries': [], 'outside': 0, 'not_drawn': not_drawn, 'month': None}
    if month:
        year, number = int(month.group(1)), int(month.group(2))
    elif entries:
        year, number, _day = p.civil(min(e['first'] for e in entries))
    else:
        return result
    first, days = p.day_count(year, number, 1), p.month_days(year, number)
    inside = [e for e in entries if e['last'] >= first and e['first'] < first + days]
    colours: dict[str, str] = {}
    for e in inside:
        kind, status = p.fold(e['kind']), p.fold(e['status'])
        if kind and kind not in colours:
            colours[kind] = COLOURS[len(colours) % len(COLOURS)]
        e['colour'] = colours.get(kind, NO_KIND)
        e['mark'] = status
    starts = DAYS.index(s.text_of(week_start)) if week_start else 0
    return {**result, 'entries': inside, 'outside': len(entries) - len(inside), 'month': month_label(s.text_of(language) or 'en', number - 1, year),
            'first': first, 'days': days,
            'week_start': starts, 'offset': (p.weekday(first) - starts) % 7, 'today': today if today is not None and first <= today < first + days else None}


def _pieces(result: Mapping[str, Any], row: int) -> tuple[list[dict[str, Any]], dict[int, int]]:
    """The drawn pieces of a week row with their lanes, and for each column the number of pieces that are not drawn."""
    first, end = result['first'], result['first'] + result['days'] - 1
    row_first = first - result['offset'] + 7 * row
    pieces = []
    for order, e in enumerate(result['entries']):
        a, b = max(e['first'], first, row_first), min(e['last'], end, row_first + 6)
        if a <= b:
            pieces.append({'entry': e, 'a': a - row_first, 'b': b - row_first, 'left': a > e['first'], 'right': b < e['last'], 'order': order})
    pieces.sort(key=lambda q: (q['a'], q['a'] - q['b'], q['order']))
    # the last column each lane holds; the pieces come by first column, so one number is enough
    lanes: list[int] = []
    for q in pieces:
        lane = next((k for k, last in enumerate(lanes) if last < q['a']), len(lanes))
        if lane == len(lanes):
            lanes.append(-1)
        lanes[lane] = q['b']
        q['lane'] = lane
    if len(lanes) <= LINES:
        return pieces, {}
    hidden: dict[int, int] = {}
    for q in pieces:
        for c in range(q['a'], q['b'] + 1) if q['lane'] >= LINES - 1 else ():
            hidden[c] = hidden.get(c, 0) + 1
    return [q for q in pieces if q['lane'] < LINES - 1], hidden


def _mark(status: str, x: float, y: float, size: float, colour: str, other: str) -> dict[str, Any] | None:
    """The mark of a status; none for a cancelled entry or an entry without one."""
    if not status or status == 'cancelled':
        return None
    if status == 'planned':
        return s.oval(x, y, size, size, '#ffffff', colour, 1.5)
    if status == 'active':
        return s.oval(x, y, size, size, colour, colour, 1)
    if status == 'done':
        u = size / 8
        return s.path('M%s,%sL%s,%sL%s,%s' % tuple(s.num(v) for v in (x, y + 4 * u, x + 3 * u, y + 7 * u, x + size, y + u)), 'none', colour, 1.5)
    return s.box(x, y, size, size, '#ffffff', other, 1)


def _cut(title: str, room: float) -> str:
    """The title, or its longest start that fits with three dots; nothing when not even one character fits."""
    if p.whole(title, 11) <= room:
        return title
    low, high = 0, len(title)
    while low < high:                                                        # the estimate only grows with the text
        mid = (low + high + 1) // 2
        if p.whole(title[:mid].rstrip() + '...', 11) <= room:
            low = mid
        else:
            high = mid - 1
    return title[:low].rstrip() + '...' if low else ''


def _piece(q: Mapping[str, Any], top: float, dark: bool) -> dict[str, Any]:
    e = q['entry']
    x, y, w = p.LEFT + CELL_W * q['a'] + 3, top + LANE_TOP + LANE_H * q['lane'], CELL_W * (q['b'] - q['a'] + 1) - 6
    cancelled = e['mark'] == 'cancelled'
    line = CANCELLED if cancelled else e['colour']
    fill = ('#16233a' if dark else '#e5e7eb') if cancelled else _tint(e['colour'], dark)
    prims = [s.rounded(x, y, w, CHIP_H, fill, line, 3, 1)]
    for there, edge, tip in ((q['left'], x + 4, x + 1), (q['right'], x + w - 4, x + w - 1)):
        if there:
            prims.append(s.path('M%s,%sL%s,%sL%s,%s' % tuple(s.num(v) for v in (edge, y + 3, tip, y + 7, edge, y + 11)), 'none', line, 1.5))
    mark = _mark(e['mark'], x + 7, y + 3, 8, line, '#1e293b')
    text_x = x + 7
    if mark:
        prims.append(mark)
        text_x = x + 19
    text = _cut(e['title'], w - (text_x - x) - 4 - (6 if q['right'] else 0))
    if text:
        prims.append(s.label(text, text_x, y + 11, 11, **({'opacity': 0.6} if cancelled else {})))
        if cancelled:
            prims.append(s.line((text_x, y + 7.5), (text_x + p.whole(text, 11) - 8, y + 7.5), '#93a8c1' if dark else '#475569', 1))
    return s.item('view', (x, y, w, CHIP_H), prims)


def _grid(result: Mapping[str, Any], top: float, dark: bool) -> tuple[list[dict[str, Any]], float]:
    left, first, offset = p.LEFT, result['first'], result['offset']
    out = [s.item('view', (left, top, p.whole(result['month'], 18), 24.0), [s.label(result['month'], left, top + 18, 18, **p.BOLD)])]
    y = top + 36
    prims = []
    for c in range(7):
        prims += [p.cell(left + CELL_W * c, y, CELL_W, HEAD_H, p.HEAD_FILL), s.label(DAY_NAMES[(result['week_start'] + c) % 7], left + CELL_W * c + 6, y + 16,
                                                                                     12, **p.BOLD)]
    out.append(s.item('view', (left, y, GRID_W, HEAD_H), prims))
    y += HEAD_H
    for row in range(-(-(offset + result['days']) // 7)):
        prims = []
        for c in range(7):
            x, day = left + CELL_W * c, first - offset + 7 * row + c
            other = not first <= day < first + result['days']
            prims.append(s.box(x, y, CELL_W, CELL_H, p.HEAD_FILL if other else p.PLAIN, p.PALE, 1))
            if day == result['today']:
                prims.append(s.oval(x + 3, y + 2, 22, 18, 'none', '#80b3ff' if dark else '#0077b6', 1.5))
            prims.append(s.label(str(p.civil(day)[2]), x + 7, y + 15, 12, **({'opacity': 0.45} if other else {})))
        out.append(s.item('view', (left, y, GRID_W, CELL_H), prims))
        pieces, hidden = _pieces(result, row)
        out += [_piece(q, y, dark) for q in pieces]
        for c in sorted(hidden):
            text, x, at = '+%d more' % hidden[c], left + CELL_W * c + 3, y + LANE_TOP + LANE_H * (LINES - 1)
            out.append(s.item('view', (x, at, p.whole(text, 11), CHIP_H), [s.label(text, x + 4, at + 11, 11, opacity=0.75)]))
        y += CELL_H
    return out, y


def _legend(entries: Sequence[Mapping[str, Any]], top: float, dark: bool) -> tuple[list[dict[str, Any]], float]:
    kinds: dict[str, tuple[str, str]] = {}
    marks: dict[str, str] = {}
    for e in entries:
        kinds.setdefault(p.fold(e['kind']), (e['kind'] or 'no kind', e['colour']))
        if e['mark']:
            marks.setdefault(e['mark'], e['mark'] if e['mark'] in ('planned', 'active', 'done', 'cancelled') else e['status'])
    soft = '#93a8c1' if dark else '#475569'
    out = []
    x, y = p.LEFT, top
    for mark, name, colour in [*((None, name, colour) for name, colour in kinds.values()), *((m, name, soft) for m, name in marks.items())]:
        w = 16.0 + p.whole(name, 11)
        if x > p.LEFT and x + w > p.LEFT + GRID_W:
            x, y = p.LEFT, y + 20
        if mark is None:
            prims = [s.box(x, y, 10, 10, colour, colour, 1)]
        elif mark == 'cancelled':
            prims = [s.box(x, y, 10, 10, '#16233a' if dark else '#e5e7eb', CANCELLED, 1), s.line((x, y + 5), (x + 10, y + 5), soft, 1)]
        else:
            prims = [_mark(mark, x, y, 10, soft, soft)]
        out.append(s.item('view', (x, y, w, 12.0), [*prims, s.label(name, x + 16, y + 9, 11)]))
        x += w + 16
    return out, y + 12


def _entry_line(e: Mapping[str, Any]) -> str:
    days = _date_text(e['first']) + (' to ' + _date_text(e['last']) if e['last'] > e['first'] else '')
    return '%s: %s%s%s%s' % (days, e['title'], ', kind ' + e['kind'] if e['kind'] else '', ', ' + e['status'] if e['status'] else '',
                             ', from ' + e['link'] if e['link'] else '')


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    result = analyse(elements, s.options(view), p.Issues('SBN-CALENDAR-', view.id, diagnostics))
    if not elements:
        return None
    dark, entries = p.is_dark(view), result['entries']
    if result['month'] is None:
        out = [s.item('view', (p.LEFT, p.TOP, p.whole(NO_MONTH, 14), 20.0), [s.label(NO_MONTH, p.LEFT, p.TOP + 15, 14, **{'font-weight': 600})])]
        y = p.TOP + 20
    else:
        out, y = _grid(result, p.TOP, dark)
        if entries:
            items, y = _legend(entries, y + p.GAP, dark)
            out += items
        if result['outside']:
            text = '%s outside %s' % (p.count_text(result['outside'], 'entry', 'entries'), result['month'])
            out.append(s.item('view', (p.LEFT, y + 12, p.whole(text, 11), 14.0), [s.label(text, p.LEFT, y + 23, 11)]))
            y += 26
    items, _bottom = p.listings((('Entries', [_entry_line(e) for e in entries]), ('Not drawn', result['not_drawn'])), y, GRID_W)
    return [*out, *items, *p.notes(view, elements, GRID_W)], None
