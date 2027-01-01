##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Resource load (``resource.load@1``, ``rendering-resource-load.md``): a header of time buckets above one row for each resource, its assignments as bars in lanes
and the load of every bucket under them.

The figures follow ``RESOURCE-LOAD-RULES.md`` and section 3 of the chapter (capacities and amounts in hundredths, whole buckets); the
options ``count: prorate`` (section 11) and ``calendar: business`` (section 12) share an amount over the days of its span and count working days only. Every other number
is a fixed constant or the label estimate of ``rendering-labels.md`` section 2. The reference code is ``resourceLoad`` in ``graph-profiles.ts``.
"""

from __future__ import annotations

import datetime
import math
from typing import Any, Mapping, Sequence

from . import parse
from . import procplot as P
from .proc_flow import EPOCH, format_day, parse_day
from .proc_support import make_issue

LABEL_W, PLOT_GAP, BAR_PAD, STRIP = 200, 8, 2, 24
CALENDAR_STRIP = 34                   # the strip with room for the capacity of a bucket under its load (section 12)
RULE, WARN, AWAY = '#cbd5e1', '#b91c1c', '#64748b'
WEEKDAYS = (1, 2, 3, 4, 5)
MAX_BUCKETS = 60


def hundredths(value: Any) -> int | None:
    """A number of 0 or more in hundredths (rounded to the nearest), or None."""
    number = P.num(value)
    return None if number is None or number < 0 else int(math.floor(number * 100 + 0.5))


def format_units(value: int) -> str:
    """Hundredths as text: the whole part, then a point and the hundredths with a trailing zero dropped."""
    whole, rest = divmod(value, 100)
    return str(whole) if not rest else '%d.%s' % (whole, ('%02d' % rest).rstrip('0'))


def _bucket_start(day: int, bucket: str) -> int:
    if bucket == 'day':
        return day
    if bucket == 'week':
        return day - ((day + 3) % 7)
    d = datetime.date.fromordinal(day + EPOCH)
    return datetime.date(d.year, d.month, 1).toordinal() - EPOCH


def _next_start(start: int, bucket: str) -> int:
    if bucket == 'day':
        return start + 1
    if bucket == 'week':
        return start + 7
    d = datetime.date.fromordinal(start + EPOCH)
    return datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1).toordinal() - EPOCH


class Calendar:
    """The working days of one resource (section 12): its weekdays (1 Monday to 7 Sunday) without its days off, a list of first and last days."""

    def __init__(self, weekdays: Sequence[int] = WEEKDAYS, days_off: Sequence[tuple[int, int]] = ()) -> None:
        self.weekdays = sorted(set(weekdays))
        self.off: list[tuple[int, int]] = []                       # in order and without overlaps, so that no day is taken off twice
        for first, last in sorted(days_off):
            if self.off and first <= self.off[-1][1] + 1:
                self.off[-1] = (self.off[-1][0], max(self.off[-1][1], last))
            else:
                self.off.append((first, last))

    def week_days(self, first: int, last: int) -> int:
        """The days from ``first`` to ``last``, both included, that are days of the resource's week."""
        if last < first:
            return 0
        # 1970-01-01 (day 0) was a Thursday, so the first day on or after ``first`` with the weekday w is (w - 4 - first) mod 7 days later
        return sum((last - at) // 7 + 1 for w in self.weekdays if (at := first + (w - 4 - first) % 7) <= last)

    def working_days(self, first: int, last: int) -> int:
        return self.week_days(first, last) - sum(self.week_days(max(first, a), min(last, b)) for a, b in self.off)


def _listed(value: Any) -> list[Any] | None:
    """A list setting as a list, or None when it is not one."""
    if isinstance(value, Mapping):
        value = value.get('items')
    return [] if value == ['empty', 'list'] else value if isinstance(value, list) else None


def read_calendar(weekdays: Any, days_off: Any) -> tuple[Calendar, list[str]]:
    """The calendar of a resource and what is wrong with its lists; a wrong list is ignored (its default is used)."""
    problems: list[str] = []
    week: Sequence[int] = WEEKDAYS
    if _given(weekdays):
        listed = _listed(weekdays)
        if listed is None or any(isinstance(d, bool) or not isinstance(d, (int, float)) or d not in range(1, 8) for d in listed) or len(set(listed)) != len(listed):
            problems.append('weekdays must be distinct whole numbers from 1 (Monday) to 7 (Sunday); Monday to Friday is used')
        else:
            week = [int(d) for d in listed]
    off: list[tuple[int, int]] = []
    if _given(days_off):
        listed = _listed(days_off)
        for entry in listed or []:
            first, slash, second = entry.partition('/') if isinstance(entry, str) else ('', '', '')
            start = parse_day(first)
            end = parse_day(second) if slash else None if start is None else start + 1          # the second date of a range is not a day off
            if start is None or end is None or end <= start:
                listed = None
                break
            off.append((start, end - 1))
        if listed is None:
            problems.append('days_off must be a list of dates (YYYY-MM-DD) or ranges (YYYY-MM-DD/YYYY-MM-DD) that end after they start; it is ignored')
            off = []
    return Calendar(week, off), problems


def bucket_capacity(capacity: int, calendar: Calendar | None, bucket: Mapping[str, int]) -> int:
    """The capacity of a bucket in hundredths: with a calendar, the share of the working days among the days of the week of the whole bucket."""
    if calendar is None:
        return capacity
    days = calendar.week_days(bucket['start'], bucket['end'])
    return (2 * capacity * calendar.working_days(bucket['start'], bucket['end']) + days) // (2 * days) if days else 0


def contribution(amount: int, span: tuple[int, int], kept: tuple[int, int], bucket: Mapping[str, int], calendar: Calendar | None, prorate: bool) -> int:
    """What an assignment adds to the load of a bucket, in hundredths (sections 3, 11 and 12). ``span`` is its dated span, ``kept`` what the range leaves of it."""
    def count(first: int, last: int) -> int:
        return max(0, last - first + 1) if calendar is None else calendar.working_days(first, last)
    inside = count(max(kept[0], bucket['start']), min(kept[1], bucket['end']))
    if not inside:
        return 0
    if not prorate:
        return amount
    whole = count(*span)
    return (2 * amount * inside + whole) // (2 * whole)


def compute(resources: list[dict[str, Any]], loose: list[dict[str, Any]], bucket_text: Any, start_text: Any, end_text: Any,
            prorate: bool = False) -> dict[str, Any]:
    """The buckets, the status, bucket span and lane of every assignment and the load of every resource in every bucket (section 3).
    A resource may have a ``calendar``, then it counts its working days only."""
    bucket = bucket_text if bucket_text in ('day', 'week', 'month') else 'week'
    claimed: set[str] = set()
    for r in resources:
        for a in r['assignments']:
            from_, to, amount = parse_day(a.get('from')), parse_day(a.get('to')), hundredths(a.get('amount'))
            a['days'] = (from_, to)
            a['amountH'] = amount
            a['status'] = 'invalid' if (from_ is None or to is None or to < from_ or amount is None or a['key'] in claimed) else 'valid'
            claimed.add(a['key'])
    valid = [a for r in resources for a in r['assignments'] if a['status'] == 'valid']
    start = parse_day(start_text)
    end = parse_day(end_text)
    if start is None and valid:
        start = min(a['days'][0] for a in valid)
    if end is None and valid:
        end = max(a['days'][1] for a in valid)
    buckets: list[dict[str, int]] = []
    if start is not None and end is not None and end >= start:
        at = _bucket_start(start, bucket)
        while at <= end:
            nxt = _next_start(at, bucket)
            buckets.append({'start': at, 'end': nxt - 1})
            at = nxt
            if len(buckets) > MAX_BUCKETS:
                break
        if len(buckets) > MAX_BUCKETS:
            buckets = []
    out_resources = []
    for r in resources:
        lanes: list[int] = []                                      # the last bucket of each lane
        loads = [0] * len(buckets)
        for a in r['assignments']:
            if a['status'] != 'valid':
                continue
            if not buckets:
                a['status'] = 'outside'
                continue
            first_day, last_day = max(a['days'][0], start), min(a['days'][1], end)
            if first_day > last_day:
                a['status'] = 'outside'
                continue
            a['status'] = 'ok'
            a['first'] = next(i for i, b in enumerate(buckets) if b['start'] <= first_day <= b['end'])
            a['last'] = next(i for i, b in enumerate(buckets) if b['start'] <= last_day <= b['end'])
            lane = next((k for k, last in enumerate(lanes) if last < a['first']), None)
            if lane is None:
                lanes.append(a['last'])
                lane = len(lanes) - 1
            else:
                lanes[lane] = a['last']
            a['lane'] = lane
            for i in range(a['first'], a['last'] + 1):
                loads[i] += contribution(a['amountH'], a['days'], (first_day, last_day), buckets[i], r.get('calendar'), prorate)
        out_resources.append({**r, 'loads': loads})
    return {'bucket': bucket, 'buckets': buckets, 'resources': out_resources}


def _given(value: Any) -> bool:
    return not (value is None or (isinstance(value, str) and not value.strip()))


def analyse(resources: list[dict[str, Any]], loose: list[dict[str, Any]], bucket_text: Any, start_text: Any, end_text: Any,
            count_text: Any = None, calendar_text: Any = None) -> list[dict[str, Any]]:
    """The issues of ``computeLoad`` with their severities as ``completeProfileDiagnostics`` sets them. ``SBN-LOAD-DATES`` is an error, except for a value that is only missing
    (a capacity, a date, an amount, a resource), which is incomplete (a warning in a draft, an error in a review); ``SBN-LOAD-RANGE`` and ``SBN-LOAD-OVER`` are warnings.
    Each resource has ``key``, ``title``, the raw ``capacity``, ``unit`` and its ``assignments`` (``key``, ``title``, the raw ``from``, ``to`` and ``amount``);
    it may have the raw ``days_off`` and ``weekdays``, which are read only when the calendar is ``business``."""
    issues: list[dict[str, Any]] = []

    def dates(message: str, key: str | None, incomplete: bool = False) -> None:
        issues.append(make_issue('SBN-LOAD-DATES', message, key, incomplete=True) if incomplete else make_issue('SBN-LOAD-DATES', message, key, error=True))

    bucket = 'week'
    if _given(bucket_text):
        if bucket_text in ('day', 'week', 'month'):
            bucket = bucket_text
        else:
            dates('The bucket must be day, week or month; week is used', None)
    for name, value, choices in (('count', count_text, ('full', 'prorate')), ('calendar', calendar_text, ('none', 'business'))):
        if _given(value) and value not in choices:
            dates('The %s must be %s or %s; %s is used' % (name, *choices, choices[0]), None)
    business = calendar_text == 'business'
    if not business and any(_given(r.get('days_off')) or _given(r.get('weekdays')) for r in resources):
        issues.append(make_issue('SBN-LOAD-RANGE', 'days_off and weekdays are ignored: set calendar to business', None))
    seen: set[str] = set()
    staged = []
    for resource in resources:
        capacity = hundredths(resource['capacity'])
        if capacity is None:
            given = _given(resource['capacity'])
            dates('%s: the capacity must be a number, 0 or more' % resource['title'] if given else '%s: the capacity is missing (x_load.capacity, a number per bucket)' % resource['title'],
                  resource['key'], not given)
        calendar = None
        if business:
            calendar, problems = read_calendar(resource.get('weekdays'), resource.get('days_off'))
            for problem in problems:
                dates('%s: %s' % (resource['title'], problem), resource['key'])
        assignments = []
        for item in resource['assignments']:
            if item['key'] in seen:
                dates('An assignment can be under only one resource', item['key'])
                continue
            seen.add(item['key'])
            ok = True

            def bad(message: str, incomplete: bool = False, item: dict[str, Any] = item) -> None:
                dates('%s: %s' % (item['title'], message), item['key'], incomplete)

            days = []
            for name in ('from', 'to'):
                value = item[name]
                if not _given(value):
                    bad('the %s date is missing (write YYYY-MM-DD)' % name, True)
                    ok = False
                    days.append(None)
                else:
                    day = parse_day(value)
                    if day is None:
                        bad('the %s date is not a real date (write YYYY-MM-DD)' % name)
                        ok = False
                    days.append(day)
            if days[0] is not None and days[1] is not None and days[1] < days[0]:
                bad('the to date is before the from date')
                ok = False
            amount = hundredths(item['amount'])
            if amount is None:
                given = _given(item['amount'])
                bad('the amount must be a number, 0 or more' if given else 'the amount is missing (x_load.amount, units per bucket)', not given)
                ok = False
            assignments.append({'key': item['key'], 'title': item['title'], 'ok': ok, 'from': days[0], 'to': days[1], 'amount': amount})
        staged.append((resource, capacity, calendar, assignments))
    for item in loose:
        dates('%s: an assignment must be under a resource' % item['title'], item['key'], True)
    valid = [a for _, _, _, assignments in staged for a in assignments if a['ok']]

    def stated(name: str, value: Any) -> int | None:
        if not _given(value):
            return None
        day = parse_day(value)
        if day is None:
            dates('The %s is not a real date (write YYYY-MM-DD)' % name, None)
        return day

    start, end = stated('range_start', start_text), stated('range_end', end_text)
    if start is None and valid:
        start = min(a['from'] for a in valid)
    if end is None and valid:
        end = max(a['to'] for a in valid)
    buckets: list[dict[str, int]] = []
    if start is not None and end is not None:
        if end < start:
            dates('The range ends before it starts', None)
            start = end = None
        else:
            at = _bucket_start(start, bucket)
            while at <= end and len(buckets) <= MAX_BUCKETS:
                nxt = _next_start(at, bucket)
                buckets.append({'start': at, 'end': nxt - 1})
                at = nxt
            if len(buckets) > MAX_BUCKETS:
                dates('The range needs more than %d %s buckets: use a larger bucket or a shorter range' % (MAX_BUCKETS, bucket), None)
                buckets = []
                start = end = None
    else:
        start = end = None
    for resource, capacity, calendar, assignments in staged:
        loads = [0] * len(buckets)
        for a in assignments:
            if a['ok'] and calendar is not None and not calendar.working_days(a['from'], a['to']):
                issues.append(make_issue('SBN-LOAD-RANGE', '%s: no working day, so it counts nowhere' % a['title'], a['key']))
            if not a['ok'] or start is None or end is None:
                continue
            first_day, last_day = max(a['from'], start), min(a['to'], end)
            if first_day > last_day:
                issues.append(make_issue('SBN-LOAD-RANGE', '%s: it is outside the stated range and is not drawn' % a['title'], a['key']))
                continue
            if first_day != a['from'] or last_day != a['to']:
                issues.append(make_issue('SBN-LOAD-RANGE', '%s: it is clipped to the stated range' % a['title'], a['key']))
            first = next(i for i, b in enumerate(buckets) if b['start'] <= first_day <= b['end'])
            last = next(i for i, b in enumerate(buckets) if b['start'] <= last_day <= b['end'])
            for i in range(first, last + 1):
                loads[i] += contribution(a['amount'], (a['from'], a['to']), (first_day, last_day), buckets[i], calendar, count_text == 'prorate')
        unit = resource['unit']
        for i, b in enumerate(buckets):
            room = None if capacity is None else bucket_capacity(capacity, calendar, b)
            if room is not None and loads[i] > room:
                issues.append(make_issue('SBN-LOAD-OVER', '%s is booked %s against a capacity of %s%s in the %s bucket starting %s' % (
                    resource['title'], format_units(loads[i]), format_units(room), ' ' + unit if unit else '', bucket, format_day(b['start'])), resource['key']))
    return issues


def _members(resource: parse.Record, records: list[parse.Record], document: Mapping[str, Any]) -> list[str]:
    """The ids a resource owns: its declared ``members`` in order, then any element whose ``parent`` is the resource."""
    declared = resource.props.get('members')
    ids = [i.get('id') if isinstance(i, Mapping) else i for i in (declared.get('items') if isinstance(declared, Mapping) else None) or []]
    ids = [i for i in ids if isinstance(i, str)]
    for r in document['records']:
        if r.kind == 'element' and r.id not in ids:
            content = r.props.get('content')
            parent = r.props.get('parent') or (content.get('parent') if isinstance(content, Mapping) else None) or (content.get('owner') if isinstance(content, Mapping) else None)
            if isinstance(parent, Mapping):
                parent = parent.get('id')
            if parent == resource.id:
                ids.append(r.id)
    return ids


def _title(record: parse.Record) -> str:
    return str(record.props.get('title') if record.props.get('title') is not None else record.id)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    records = P.chosen(view, document)
    by_id = {r.id: r for r in records}
    resources_in = [r for r in records if r.role == 'container']
    notes = [r for r in records if r.role == 'note']
    business = P.option(view, 'calendar') == 'business'
    strip = CALENDAR_STRIP if business else STRIP
    owned: set[str] = set()
    inputs = []
    for res in resources_in:
        x = P.setting(res, 'x_load')
        assignments = []
        for key in _members(res, records, document):
            m = by_id.get(key)
            if m is None or m.role != 'object':
                continue
            a = P.setting(m, 'x_load')
            owned.add(key)
            assignments.append({'key': key, 'title': _title(m), 'from': a.get('from'), 'to': a.get('to'), 'amount': a.get('amount')})
        capacity = hundredths(x.get('capacity'))
        inputs.append({'key': res.id, 'title': _title(res), 'capacity': capacity, 'capacity_raw': x.get('capacity'), 'unit': P.trimmed(x.get('unit')), 'assignments': assignments,
                       'days_off': x.get('days_off'), 'weekdays': x.get('weekdays'), 'calendar': read_calendar(x.get('weekdays'), x.get('days_off'))[0] if business else None})
    loose_in = [r for r in records if r.role == 'object' and r.id not in owned]
    for issue in analyse([{**i, 'capacity': i['capacity_raw'], 'assignments': [dict(a) for a in i['assignments']]} for i in inputs], [{'key': r.id, 'title': _title(r)} for r in loose_in],
                         P.option(view, 'bucket'), P.option(view, 'range_start'), P.option(view, 'range_end'), P.option(view, 'count'), P.option(view, 'calendar')):
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    load = compute(inputs, [{'key': r.id, 'title': _title(r)} for r in loose_in], P.option(view, 'bucket'), P.option(view, 'range_start'), P.option(view, 'range_end'),
                   P.option(view, 'count') == 'prorate')
    bw = 60 if load['bucket'] == 'month' else 44
    buckets = load['buckets']
    n = len(buckets)
    left, top = 20.0, 64.0
    px = left + LABEL_W + PLOT_GAP
    plot_right = px + n * bw
    out: list[dict[str, Any]] = []
    owner = resources_in[0] if resources_in else (records[0] if records else None)
    rows_top = top + 34
    rows = []
    for res in load['resources']:
        bars = [{'a': a, 'lines': P.wrap(a['title'], (a['last'] - a['first'] + 1) * bw - 2 * BAR_PAD - 12, 11)} for a in res['assignments'] if a['status'] == 'ok']
        lane_height: list[float] = []
        for bar in bars:
            lane = bar['a']['lane']
            while len(lane_height) <= lane:
                lane_height.append(0)
            lane_height[lane] = max(lane_height[lane], 8 + 14 * len(bar['lines']))
        lanes_h = max(26, sum(h + 4 for h in lane_height))
        title_lines = P.wrap(res['title'], LABEL_W - 8, 13)
        caption = 'capacity missing' if res['capacity'] is None else 'capacity ' + format_units(res['capacity']) + (' ' + res['unit'] if res['unit'] else '')
        caption_lines = P.wrap(caption, LABEL_W - 8, 11)
        label_h = 20 + 18 * (len(title_lines) - 1) + 16 + 14 * (len(caption_lines) - 1) + 8
        rows.append({'res': res, 'bars': bars, 'lane_height': lane_height, 'lanes_h': lanes_h, 'title_lines': title_lines, 'caption_lines': caption_lines,
                     'height': max(lanes_h + 4 + 2 + strip, label_h), 'y': 0.0})
    y = float(rows_top)
    for r in rows:
        r['y'] = y
        y += r['height'] + 10
    rows_bottom = y - 10 if rows else float(rows_top)
    muted = {'opacity': 0.7}
    if owner is not None and not n:
        out.append(P.mark('view', {'x': left, 'y': top, 'width': LABEL_W, 'height': 24},
                          [P.label('No time range to show: add assignments with from and to dates, or set range_start and range_end.', left, top + 16, 14, P.INK)]))
    elif owner is not None:
        prims: list[dict[str, Any]] = []
        previous_year = ''
        for i, b in enumerate(buckets):
            x = px + i * bw
            date = format_day(b['start'])
            prims.append(P.line((x, top + 14), (x, rows_bottom), RULE, 1))
            if date[:4] != previous_year:
                prims.append(P.label(date[:4], x + 2, top + 10, 10, P.INK, **muted))
                previous_year = date[:4]
            prims.append(P.label(date[5:7] if load['bucket'] == 'month' else date[5:], x + bw / 2, top + 26, 10, P.INK, **muted, **{'text-anchor': 'middle'}))
        prims.append(P.line((plot_right, top + 14), (plot_right, rows_bottom), RULE, 1))
        out.append(P.mark('view', {'x': px, 'y': top, 'width': n * bw, 'height': rows_bottom - top}, prims))

    def pill(x: float, y: float, w: float) -> dict[str, Any]:
        p = P.rounded({'x': x, 'y': y, 'width': w, 'height': 20}, WARN, WARN, 10, 1.5)
        p['paint'] = {**p['paint'], 'fill-opacity': 0.15}
        return p

    def away(x: float, y: float, w: float, h: float) -> dict[str, Any]:
        return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': AWAY, 'fill-opacity': 0.14}}

    tinted = False
    for r, record in zip(rows, resources_in):
        res = r['res']
        prims = [P.label(t, left, r['y'] + 20 + 18 * j, 13, P.INK, **{'font-weight': 600}) for j, t in enumerate(r['title_lines']) if t]
        caption_top = r['y'] + 20 + 18 * (len(r['title_lines']) - 1) + 16
        prims += [P.label(t, left, caption_top + 14 * j, 11, P.INK, **muted) for j, t in enumerate(r['caption_lines'])]
        prims.append(P.line((left, r['y'] + r['height'] + 5), (max(plot_right, left + LABEL_W), r['y'] + r['height'] + 5), RULE, 1))
        strip_y = r['y'] + 4 + r['lanes_h'] + 2
        for i, value in enumerate(res['loads']):
            x = px + i * bw
            cx = x + bw / 2
            text = format_units(value)
            room = None if res['capacity'] is None else bucket_capacity(res['capacity'], res['calendar'], buckets[i])
            if res['calendar'] is not None and not res['calendar'].working_days(buckets[i]['start'], buckets[i]['end']):
                tinted = True
                prims.append(away(x + 1, strip_y, bw - 2, strip))
            if room is not None and room < res['capacity']:
                prims.append(P.label('/' + format_units(room), cx, strip_y + 29, 9, P.INK, **muted, **{'text-anchor': 'middle'}))
            if room is not None and value > room:
                prims.append(pill(x + 3, strip_y + 2, bw - 6))
                prims.append(P.label(text, cx, strip_y + 16, 11, P.INK, **{'text-anchor': 'middle', 'font-weight': 700}))
            else:
                prims.append(P.label(text, cx, strip_y + 16, 11, P.INK, **({**muted, 'text-anchor': 'middle'} if value == 0 else {'text-anchor': 'middle'})))
        out.append(P.mark(record.id, {'x': left, 'y': r['y'], 'width': LABEL_W + PLOT_GAP + n * bw, 'height': r['height']}, prims))
    for r in rows:
        lane_top: list[float] = []
        acc = r['y'] + 4
        for h in r['lane_height']:
            lane_top.append(acc)
            acc += h + 4
        for bar in r['bars']:
            a = bar['a']
            h = r['lane_height'][a['lane']]
            b = {'x': px + a['first'] * bw + BAR_PAD, 'y': lane_top[a['lane']], 'width': (a['last'] - a['first'] + 1) * bw - 2 * BAR_PAD, 'height': h}
            prims = [P.box(b, '#dbeafe', '#2563eb', 1)]
            prims += [P.label(t, b['x'] + 6, b['y'] + 15 + 14 * j, 11, P.INK) for j, t in enumerate(bar['lines']) if t]
            out.append(P.mark(a['key'], b, prims))
    below = rows_bottom
    if owner is not None and n and rows:
        key = [pill(left, rows_bottom + 12, 36), P.label('over capacity', left + 44, rows_bottom + 26, 11, P.INK)]
        if tinted:
            key += [away(left + 140, rows_bottom + 12, 36, 20), P.label('no working day', left + 184, rows_bottom + 26, 11, P.INK)]
        out.append(P.mark('view', {'x': left, 'y': rows_bottom + 12, 'width': 270 if tinted else 120, 'height': 20}, key))
        below = rows_bottom + 32
    listed = [(r.id, '%s (no resource)' % _title(r)) for r in loose_in]
    for r in rows:
        for a in r['res']['assignments']:
            if a['key'] not in by_id:
                continue
            if a['status'] == 'invalid':
                listed.append((a['key'], '%s (check its dates and amount)' % a['title']))
            elif a['status'] == 'outside':
                listed.append((a['key'], '%s (outside the range)' % a['title']))
    for i, (key, text) in enumerate(listed):
        yy = below + 28 + i * 22
        out.append(P.mark(key, {'x': left, 'y': yy - 14, 'width': P.estimate(text, 13) + 22, 'height': 18},
                          [P.box({'x': left, 'y': yy - 10, 'width': 10, 'height': 10}, 'none', '#94a3b8', 1.2), P.label(text, left + 16, yy, 13, P.INK)]))
    out.extend(P.notes(view, document, notes, max(plot_right, left + LABEL_W) + 24, top))
    return P.resolved(out, view), None
