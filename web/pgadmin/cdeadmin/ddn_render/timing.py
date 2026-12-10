##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Timing diagrams (``rendering-timing.md``): one band for each signal, plotted against a shared numeric time axis."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from .sequence import INK, LINE, _bounds, _fmt, _head, _id, _items, _label, _line, _meta, _path, method_caption

PROFILES = ('uml.timing@1', 'uml.timing@2')
FRAME_WIDTH = 960.0
NUMBER = re.compile(r'-?\d+(?:\.\d+)?')


def _num(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _text(value: Any) -> str:
    if isinstance(value, list) or (isinstance(value, Mapping) and 'items' in value):
        return '; '.join(_text(v) for v in _items(value))
    if isinstance(value, Mapping):
        return str(value.get('text') or value.get('label') or '')
    return '' if value is None else str(value)


def _states(record: parse.Record) -> list[dict[str, Any]] | None:
    raw = _items(_meta(record, 'x_states'))
    out: list[dict[str, Any]] = []
    for entry in raw:
        if isinstance(entry, Mapping):
            at = _num(entry.get('at', entry.get('time')))
            name = entry.get('state', entry.get('value'))
            out.append({'at': at, 'state': name if isinstance(name, str) and name != '' else None, 'duration': entry.get('duration'), 'slew': entry.get('slew')})
        elif isinstance(entry, list) and len(entry) >= 2:
            out.append({'at': _num(entry[0]), 'state': entry[1] if isinstance(entry[1], str) and entry[1] != '' else None, 'duration': None, 'slew': None})
        else:
            return None
    if not out or any(s['at'] is None or s['state'] is None for s in out):
        return None
    if any(out[i]['at'] <= out[i - 1]['at'] for i in range(1, len(out))):
        return None
    return out


def build(signals: Sequence[parse.Record], messages: Sequence[parse.Record], stroke_of: Mapping[str, str], diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    states = {s.id: _states(s) for s in signals}
    times: list[float] = [0.0, 1.0]
    for s in signals:
        for st in states[s.id] or []:
            times.append(st['at'])
            for n in NUMBER.findall(_text(st['duration'])):
                times.append(float(n))
        for n in NUMBER.findall(_text(_meta(s, 'x_timeconstraint'))):
            times.append(float(n))
    lo, hi = min(times), max(times)
    plot_x, plot_w = 170.0, max(600.0, FRAME_WIDTH - 210)

    def sx(t: float) -> float:
        return plot_x + (t - lo) / (hi - lo) * plot_w

    items: list[dict[str, Any]] = []
    row_of = {s.id: r for r, s in enumerate(signals)}
    for r, s in enumerate(signals):
        bx, by = 25.0, 65.0 + 165 * r
        title = str(s.props.get('title') or s.props.get('name') or s.id)
        sts = states[s.id]
        if sts is None:
            diagnostics.append({'code': 'timing-states-invalid', 'target': s.id})
            prims = [_label(title, bx, by + 20, 14), _label('Incomplete timing states', plot_x, by + 60, 13)]
        else:
            prims = [_label(title, bx, by + 16, 14), _line((plot_x, by + 118), (plot_x + plot_w, by + 118), '#94a3b8', 1.5)]
            names = list(dict.fromkeys(st['state'] for st in sts))

            def sy(name: str) -> float:
                return by + 32 + names.index(name) * 70 / max(1, len(names) - 1)

            for name in names:
                prims.append(_label(name, plot_x - 10, sy(name) + 4, 11, 'end'))
            for i, st in enumerate(sts):
                x, y = sx(st['at']), sy(st['state'])
                until = sts[i + 1]['at'] if i + 1 < len(sts) else hi
                if st['duration']:
                    prims.append(_label(_text(st['duration']), x + 10, y - 23, 11))
                if st['slew']:
                    prims.append(_label(_text(st['slew']), x + 10, y + 20, 10))
                if until > st['at']:
                    prims.append(_label(st['state'], (x + sx(until)) / 2, y - 8, 11, 'middle'))
                prims.append(_line((x, by + 115), (x, by + 122), '#64748b', 1.5))
                prims.append(_label(_fmt(st['at']), x, by + 138, 10, 'middle'))
            d = 'M%s,%s' % (_fmt(sx(sts[0]['at'])), _fmt(sy(sts[0]['state'])))
            for st in sts[1:]:
                d += 'H%sV%s' % (_fmt(sx(st['at'])), _fmt(sy(st['state'])))
            d += 'H%s' % _fmt(plot_x + plot_w)
            prims.append(_path(d, stroke_of.get(s.id, LINE), 2))
            constraint = _text(_meta(s, 'x_timeconstraint'))
            if constraint:
                prims.append(_label(constraint, plot_x, by + 155, 10))
            for span in _items(_meta(s, 'x_duration'))[:8]:
                if not isinstance(span, Mapping):
                    continue
                a, b = _num(span.get('from')), _num(span.get('to'))
                if a is None or b is None:
                    continue
                label = str(span.get('label') or '{%s..%s}' % (_fmt(a), _fmt(b)))
                prims += [_line((sx(a), by + 12), (sx(b), by + 12), LINE, 1.5), _line((sx(a), by + 8), (sx(a), by + 16), LINE, 1.5), _line((sx(b), by + 8), (sx(b), by + 16), LINE, 1.5),
                          _label(label, (sx(a) + sx(b)) / 2, by + 5, 11, 'middle')]
        items.append({'target': s.id, 'layer': 'content', 'bounds': {'x': bx, 'y': by, 'width': plot_w + 150, 'height': 145.0}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
    for m in messages:
        meta = _meta(m, 'x_message')
        at = _num(meta.get('at')) if isinstance(meta, Mapping) else None
        a, b = (m.endpoints + [None, None])[:2]
        if at is None or a not in row_of or b not in row_of:
            continue
        x = sx(at)
        y1, y2 = 115.0 + 165 * row_of[a], 115.0 + 165 * row_of[b]
        prims = [_line((x, y1), (x, y2), LINE, 1.5), *_head((x, y2), (x, y1), False)]
        caption = str(m.props.get('title') or m.props.get('name') or '')
        if caption:
            prims.append(_label(caption, x + 8, (y1 + y2) / 2, 11))
        bounds = _bounds([(x, min(y1, y2)), (x, max(y1, y2))], 15)
        bounds['width'] = max(bounds['width'], 31.0)
        items.append({'target': m.id, 'layer': 'relations', 'bounds': bounds, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
    text = 'Supplied time points, not a simulation · %d participants · abstract numeric time axis in the author\'s unit.' % len(signals)
    note = method_caption(items, text)
    if note:
        items.append(note)
    return items
