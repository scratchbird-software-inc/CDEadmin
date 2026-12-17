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

The figures follow ``RESOURCE-LOAD-RULES.md`` and section 3 of the chapter (capacities and amounts in hundredths, whole buckets, no pro-rating); every other number
is a fixed constant or the label estimate of ``rendering-labels.md`` section 2. The reference code is ``resourceLoad`` in ``graph-profiles.ts``.
"""

from __future__ import annotations

import datetime
import math
from typing import Any, Mapping

from . import parse
from . import procplot as P
from .proc_flow import EPOCH, format_day, parse_day

LABEL_W, PLOT_GAP, BAR_PAD, STRIP = 200, 8, 2, 24
RULE, WARN = '#cbd5e1', '#b91c1c'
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


def compute(resources: list[dict[str, Any]], loose: list[dict[str, Any]], bucket_text: Any, start_text: Any, end_text: Any) -> dict[str, Any]:
    """The buckets, the status, bucket span and lane of every assignment and the load of every resource in every bucket (section 3)."""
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
                loads[i] += a['amountH']
        out_resources.append({**r, 'loads': loads})
    return {'bucket': bucket, 'buckets': buckets, 'resources': out_resources}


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
        inputs.append({'key': res.id, 'title': _title(res), 'capacity': capacity, 'unit': P.trimmed(x.get('unit')), 'assignments': assignments})
    loose_in = [r for r in records if r.role == 'object' and r.id not in owned]
    load = compute(inputs, [{'key': r.id, 'title': _title(r)} for r in loose_in], P.option(view, 'bucket'), P.option(view, 'range_start'), P.option(view, 'range_end'))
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
                     'height': max(lanes_h + 4 + 2 + STRIP, label_h), 'y': 0.0})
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
            if res['capacity'] is not None and value > res['capacity']:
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
        out.append(P.mark('view', {'x': left, 'y': rows_bottom + 12, 'width': 120, 'height': 20},
                          [pill(left, rows_bottom + 12, 36), P.label('over capacity', left + 44, rows_bottom + 26, 11, P.INK)]))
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
