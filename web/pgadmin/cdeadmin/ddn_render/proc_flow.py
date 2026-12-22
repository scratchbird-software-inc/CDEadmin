##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Flow metrics (``flow.metrics@1``, ``rendering-flow-metrics.md``): four tiles of figures above a list of bars on a day axis.

The figures follow ``FLOW-METRICS-RULES.md`` and section 3 of the chapter (every figure comes from dates the author wrote, in whole calendar days); every other
number is a fixed constant or the label estimate of ``rendering-labels.md`` section 2. The reference code is ``flowMetrics`` in ``graph-profiles.ts``.
"""

from __future__ import annotations

import datetime
import re
from typing import Any, Mapping

from . import parse
from . import procplot as P

WIDTH, TILE, GAP, TCW, LABEL_W, PLOT_L, PLOT_W, BAR, ROW_GAP = 848, 200, 16, 172, 200, 216, 616, 14, 4
RULE, SOFT, NEUTRAL = '#cbd5e1', '#64748b', '#64748b'
PALETTE = ('#2563eb', '#d97706', '#059669', '#7c3aed', '#db2777', '#0891b2')
STEPS = (1, 2, 5, 7, 14, 30, 60, 90, 180, 365, 730, 1825, 3650)
EPOCH = datetime.date(1970, 1, 1).toordinal()


def parse_day(value: Any) -> int | None:
    """A real ``YYYY-MM-DD`` calendar day as a whole number of days since 1970-01-01, or None."""
    if not isinstance(value, str) or len(value) != 10 or value[4] != '-' or value[7] != '-' or not (value[:4] + value[5:7] + value[8:]).isdigit():
        return None
    try:
        return datetime.date(int(value[:4]), int(value[5:7]), int(value[8:])).toordinal() - EPOCH
    except ValueError:
        return None


def format_day(day: int) -> str:
    return datetime.date.fromordinal(day + EPOCH).isoformat()


def _plural(count: int, one: str, many: str) -> str:
    return one if count == 1 else many


def compute(items: list[dict[str, Any]], cutoff_text: Any, window_text: Any) -> dict[str, Any]:
    """The figures (section 3): the items that count with their status, the window and the four numbers."""
    cutoff = parse_day(cutoff_text)
    counted: list[dict[str, Any]] = []
    for raw in items:
        item = {'key': raw['key'], 'title': raw['title'], 'cls': P.trimmed(raw.get('class')) or None, 'status': 'none'}
        days: dict[str, int | None] = {}
        error = False
        for name in ('arrived', 'started', 'finished'):
            value = raw.get(name)
            if value is None:
                days[name] = None
            elif parse_day(value) is None:                       # not a real date, or a list of two dates
                error = True
                days[name] = None
            else:
                days[name] = parse_day(value)
        item.update(days)
        started, finished = days['started'], days['finished']
        if error or (raw.get('finished') is not None and started is None) or (finished is not None and started is not None and finished < started):
            item['status'] = 'invalid'
        elif cutoff is not None and any(d is not None and d > cutoff for d in days.values()):
            continue                                             # ignored: not drawn, not counted
        elif finished is not None:
            item['status'] = 'done'
        elif started is not None:
            item['status'] = 'progress'
        elif days['arrived'] is not None:
            item['status'] = 'waiting'
        counted.append(item)
    result: dict[str, Any] = {'items': counted, 'cutoff': cutoff, 'windowStart': None, 'windowDays': 0, 'wip': 0, 'throughput': 0, 'average': 'n/a', 'oldest': None}
    if cutoff is None:
        return result
    valid = [i for i in counted if i['status'] != 'invalid']
    start = parse_day(window_text)
    if start is None or start > cutoff:
        arrivals = [i['arrived'] for i in valid if i['arrived'] is not None]
        every = [d for i in valid for d in (i['arrived'], i['started'], i['finished']) if d is not None]
        start = min(arrivals) if arrivals else min(every) if every else cutoff
    result['windowStart'] = start
    result['windowDays'] = cutoff - start
    result['wip'] = sum(1 for i in valid if i['status'] == 'progress')
    done = [i for i in valid if i['status'] == 'done' and i['finished'] >= start]
    result['throughput'] = len(done)
    if done:
        total, count = sum(i['finished'] - i['started'] for i in done), len(done)
        tenths = (20 * total + count) // (2 * count)
        result['average'] = '%d.%d' % (tenths // 10, tenths % 10)
    oldest = None
    for i in valid:
        if i['status'] == 'progress' and (oldest is None or cutoff - i['started'] > oldest['age']):
            oldest = {'age': cutoff - i['started'], 'title': i['title']}
    result['oldest'] = oldest
    return result


def issues(items: list[dict[str, Any]], cutoff_text: Any, window_text: Any) -> list[dict[str, Any]]:
    """The diagnostics of ``computeFlow`` and their severities in ``completeProfileDiagnostics``: a missing cutoff is only incomplete (a warning in a draft, an error in a
    review, so that an empty view can still be edited), an item with a date after the cutoff is a warning (it is ignored), every other date problem is an error."""
    out: list[dict[str, Any]] = []

    def add(code: str, message: str, key: str | None = None, severity: str = 'error', incomplete: bool = False) -> None:
        out.append({'code': code, 'severity': severity, 'message': message, 'target': key or 'view', **({'incomplete': True} if incomplete else {})})
    missing = cutoff_text is None or (isinstance(cutoff_text, str) and not cutoff_text.strip())
    cutoff = None if missing else _strict_day(cutoff_text)
    if missing:
        add('DDN-FLOW-CUTOFF', 'A flow view needs an observation cutoff date (projection.options.cutoff, YYYY-MM-DD)', severity='warning', incomplete=True)
    elif cutoff is None:
        add('DDN-FLOW-DATES', 'The observation cutoff is not a real date (write YYYY-MM-DD)')
    requested = None if window_text is None else _strict_day(window_text)
    if window_text is not None and requested is None:
        add('DDN-FLOW-DATES', 'The window start is not a real date (write YYYY-MM-DD)')
    if requested is not None and cutoff is not None and requested > cutoff:
        add('DDN-FLOW-DATES', 'The window start is after the observation cutoff')
    for raw in items:
        key = raw['key']
        listed = raw.get('finished') if isinstance(raw.get('finished'), list) else None
        if listed is not None and len(listed) > 1:
            add('DDN-FLOW-DATES', 'An item can finish only once; reopened items are not supported', key)
            continue
        days: dict[str, int | None] = {}
        ok = True
        for name, value in (('arrived', raw.get('arrived')), ('started', raw.get('started')), ('finished', (listed[0] if listed else None) if listed is not None else raw.get('finished'))):
            if value is None:
                days[name] = None
            elif _strict_day(value) is None:
                add('DDN-FLOW-DATES', 'The %s date is not a real date (write YYYY-MM-DD)' % name, key)
                ok = False
            else:
                days[name] = _strict_day(value)
        if not ok:
            continue
        if days['finished'] is not None and days['started'] is None:
            add('DDN-FLOW-DATES', 'This item has a finish date but no start date; the start is not guessed', key)
        elif days['finished'] is not None and days['started'] is not None and days['finished'] < days['started']:
            add('DDN-FLOW-DATES', 'This item finishes before it starts', key)
        elif cutoff is not None and any(d is not None and d > cutoff for d in days.values()):
            add('DDN-FLOW-AFTERCUTOFF', 'This item has a date after the observation cutoff; it is ignored', key, 'warning')
    return out


def _strict_day(value: Any) -> int | None:
    """A strict ``YYYY-MM-DD`` (ASCII digits) real calendar day as days since 1970-01-01, or None (the reference's ``parseDay``)."""
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', value):
        return None
    return parse_day(value)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    records = P.chosen(view, document)
    objects = [r for r in records if r.role == 'object']
    notes = [r for r in records if r.role == 'note']
    flow = compute([{'key': r.id, 'title': str(r.props.get('title') if r.props.get('title') is not None else r.id), **{k: v for k, v in P.setting(r, 'x_flow').items()}} for r in objects],
                   P.option(view, 'cutoff'), P.option(view, 'window_start'))
    diagnostics.extend(issues([{'key': r.id, **{k: v for k, v in P.setting(r, 'x_flow').items()}} for r in objects], P.option(view, 'cutoff'), P.option(view, 'window_start')))
    by_key = {i['key']: i for i in flow['items']}
    left, top = 20.0, 64.0
    out: list[dict[str, Any]] = []
    owner = objects[0] if objects else (records[0] if records else None)
    cutoff = flow['cutoff']
    tiles: list[dict[str, Any]] = []
    if cutoff is not None:
        oldest = flow['oldest']
        tiles = [
            {'head': 'WIP', 'value': str(flow['wip']), 'unit': _plural(flow['wip'], 'item', 'items'), 'meaning': 'Started and not yet finished at the cutoff'},
            {'head': 'Throughput', 'value': str(flow['throughput']), 'meaning': 'Finished inside the window',
             'unit': '%s in %d %s' % (_plural(flow['throughput'], 'item', 'items'), flow['windowDays'], _plural(flow['windowDays'], 'day', 'days'))},
            {'head': 'Average cycle time', 'value': flow['average'], 'unit': 'days' if flow['throughput'] else 'no item finished in the window', 'meaning': 'Finished minus started, averaged'},
            {'head': 'Oldest age', 'value': str(oldest['age']), 'unit': '%s: %s' % (_plural(oldest['age'], 'day', 'days'), oldest['title']), 'meaning': 'Cutoff minus started, oldest item in progress'}
            if oldest else {'head': 'Oldest age', 'value': 'n/a', 'unit': 'nothing in progress', 'meaning': 'Cutoff minus started, oldest item in progress'}]
        for tile in tiles:
            tile['unitLines'], tile['meaningLines'] = P.wrap(tile['unit'], TCW, 12), P.wrap(tile['meaning'], TCW, 11)
    units = max([1] + [len(t['unitLines']) for t in tiles])
    meanings = max([1] + [len(t['meaningLines']) for t in tiles])
    tile_height = 82 + 15 * (units - 1) + 20 + 14 * (meanings - 1) + 14
    bottom = top
    if owner is not None and cutoff is None:
        out.append(P.mark('view', {'x': left, 'y': top, 'width': WIDTH, 'height': 24},
                          [P.label('Add a cutoff date (projection.options.cutoff, YYYY-MM-DD) to see the figures.', left, top + 16, 14, P.INK)]))
        bottom = top + 24
    elif owner is not None:
        prims: list[dict[str, Any]] = []
        for i, tile in enumerate(tiles):
            x = left + i * (TILE + GAP)
            prims.append(P.box({'x': x, 'y': top, 'width': TILE, 'height': tile_height}, '#f1f5f9', RULE, 1))
            prims.append(P.label(tile['head'], x + 14, top + 24, 13, P.INK, **{'font-weight': 600}))
            prims.append(P.label(tile['value'], x + 14, top + 62, 30, P.INK, **{'font-weight': 700}))
            for k, text in enumerate(tile['unitLines']):
                prims.append(P.label(text, x + 14, top + 82 + 15 * k, 12, P.INK))
            for k, text in enumerate(tile['meaningLines']):
                prims.append(P.label(text, x + 14, top + 82 + 15 * (units - 1) + 20 + 14 * k, 11, SOFT))
        out.append(P.mark('view', {'x': left, 'y': top, 'width': WIDTH, 'height': tile_height}, prims))
        bottom = top + tile_height
    classes: list[str] = []
    for r in objects:
        i = by_key.get(r.id)
        if i and i['cls'] and i['cls'] not in classes:
            classes.append(i['cls'])
    colour_of = lambda i: PALETTE[classes.index(i['cls']) % len(PALETTE)] if i['cls'] else NEUTRAL      # noqa: E731
    day_list = [d for i in flow['items'] if i['status'] in ('done', 'progress', 'waiting') for d in (i['arrived'], i['started'], i['finished']) if d is not None]
    axis_start = 0
    span = 1
    if cutoff is not None:
        axis_start = min([cutoff] + day_list + ([flow['windowStart']] if flow['windowStart'] is not None else []))
        span = max(1, cutoff - axis_start)
    x_of = lambda day: left + PLOT_L + (day - axis_start) * PLOT_W / span                                # noqa: E731
    step = next((s for s in STEPS if s * PLOT_W / span >= 72), STEPS[-1])
    axis_top = bottom + 36
    rows_top = axis_top + 14
    rows: list[dict[str, Any]] = []
    y = float(rows_top)
    for r in objects:
        item = by_key.get(r.id)
        if item is None:
            continue
        suffix = ' (no dates)' if item['status'] == 'none' else ' (check its dates)' if item['status'] == 'invalid' else ''
        lines = P.wrap(item['title'] + suffix, LABEL_W - 8, 12)
        height = 12 + 16 * len(lines)
        rows.append({'record': r, 'item': item, 'lines': lines, 'height': height, 'y': y})
        y += height + ROW_GAP
    rows_bottom = y - ROW_GAP if rows else float(rows_top)
    if owner is not None and cutoff is not None:
        prims = []
        day = axis_start
        while day <= cutoff:
            x = x_of(day)
            prims.append(P.line((x, axis_top + 4), (x, rows_bottom), RULE, 1))
            prims.append(P.label(format_day(day), x, axis_top, 10, SOFT, **{'text-anchor': 'middle'}))
            day += step
        end = left + PLOT_L + PLOT_W
        prims.append(P.line((end, axis_top + 4), (end, rows_bottom), '#7b8aa0', 1.5, '4 3'))
        prims.append(P.label('Cutoff ' + format_day(cutoff), end, rows_bottom + 18, 11, P.INK, **{'text-anchor': 'end'}))
        lx = left
        for c in classes:
            prims.append(P.box({'x': lx, 'y': rows_bottom + 30, 'width': 10, 'height': 10}, PALETTE[classes.index(c) % len(PALETTE)], 'none', 0))
            prims.append(P.label(c, lx + 16, rows_bottom + 40, 11, P.INK))
            lx += 16 + P.estimate(c, 11) + 20
        out.append(P.mark('view', {'x': left, 'y': axis_top - 12, 'width': WIDTH, 'height': rows_bottom + 46 - (axis_top - 12)}, prims))
    for row in rows:
        item = row['item']
        prims = [P.label(text, left, row['y'] + 18 + 16 * k, 12, P.INK) for k, text in enumerate(row['lines'])]
        bar_y = row['y'] + (row['height'] - BAR) / 2
        colour = colour_of(item)
        if cutoff is not None and item['status'] == 'done':
            x0, x1 = x_of(item['started']), x_of(item['finished'])
            prims.append(P.box({'x': x0, 'y': bar_y, 'width': max(x1 - x0, 2), 'height': BAR}, colour, 'none', 0))
        elif cutoff is not None and item['status'] == 'progress':
            x0 = x_of(item['started'])
            x1 = max(x_of(cutoff), x0 + 8)
            prims.append(P.polygon([(x0, bar_y), (x1 - 8, bar_y), (x1, bar_y + BAR / 2), (x1 - 8, bar_y + BAR), (x0, bar_y + BAR)], colour, 'none', 0))
        elif cutoff is not None and item['status'] == 'waiting':
            prims.append(P.box({'x': x_of(item['arrived']), 'y': bar_y, 'width': 6, 'height': BAR}, 'none', colour, 1.5))
        out.append(P.mark(row['record'].id, {'x': left, 'y': row['y'], 'width': WIDTH, 'height': row['height']}, prims))
    out.extend(P.notes(view, document, notes, left + WIDTH + 24, top))
    return P.resolved(out, view), None
