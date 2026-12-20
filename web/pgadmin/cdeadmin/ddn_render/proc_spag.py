##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Spaghetti diagrams, ``spag.diagram@1`` (``rendering-spaghetti.md``, ``spagDiagram`` in ``graph-profiles.ts``, ``computeSpag`` in ``profiles/src/spag.ts``).

Places stand where the author put them (position and size of the appearance, 140 by 56 when not written) on a plan frame just large enough to hold them; each step is a
straight arrow between the facing edges of two places in the colour and dash of its alternative, with its order number in a small circle; steps between the same two
places are drawn side by side. A legend, a table of steps, places and length for each alternative, the text that has no place in the picture and a caption follow."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

PLACE, STEP = 'place', 'step'
COLOURS = ('#337DB7', '#34976E', '#AC6538', '#8259B1', '#967421', '#347D8E')
DASHES = ('', '8 5', '2 4', '10 4 2 4', '16 6', '10 4 2 4 2 4')
DEF_W, DEF_H, LEFT, TOP, PLAN_PAD, MIN_PLAN_W, MIN_PLAN_H = 140.0, 56.0, 32.0, 64.0, 16.0, 360.0, 200.0
TITLE, TITLE_LINE, BOX_PAD, OFFSET, HEAD, HALF, BADGE = 12.0, 15.0, 8.0, 20.0, 10.0, 4.0, 9.0
SMALL, SMALL_LINE, BLOCK_GAP, SAMPLE, HEAD_H, ROW_MIN, CELL_PAD = 11.0, 14.0, 16.0, 36.0, 28.0, 28.0, 6.0
FALLBACK_GAP, FALLBACK_DROP = 24.0, 40.0
LINE_COLOUR, PALE, BOX_LINE = '#94a3b8', '#cbd5e1', '#64748b'
_NUMBER = re.compile(r'^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$')
_WHOLE = re.compile(r'^[+-]?\d+$')


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def same_text(text: str) -> str:
    return ' '.join(text.strip().lower().split())


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def spag_scale(value: Any, unit: Any) -> dict[str, Any]:
    """``spag_scale``: a finite number above 0, written as a number or as text that reads as one."""
    text = clean(value)
    written = _is_number(value) or text != ''
    n = float(value) if _is_number(value) else float(text) if _NUMBER.match(text) else math.nan
    return {'value': n if math.isfinite(n) and n > 0 else None, 'written': written, 'unit': clean(unit)}


def number(n: float) -> str:
    """A number rounded to 2 decimals (half up), written with the trailing zeros removed."""
    rounded = math.floor(n * 100 + 0.5) / 100
    return kit.number_text(rounded) or str(rounded)


def length_text(alt: Mapping[str, Any], scale: Mapping[str, Any]) -> str:
    if alt['notMeasured'] >= len(alt['steps']):
        return 'not measured'
    if scale['value'] is None:
        text = number(alt['units']) + ' drawing units (uncalibrated)'
    else:
        text = number(alt['units'] * scale['value']) + (' ' + scale['unit'] if scale['unit'] else '')
    missing = alt['notMeasured']
    return '%s (%d %s not measured)' % (text, missing, 'step' if missing == 1 else 'steps') if missing else text


def _plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def caption(places: int, alternatives: int, steps: int) -> str:
    return '%s, %s, %s' % (_plural(places, 'place', 'places'), _plural(alternatives, 'alternative', 'alternatives'), _plural(steps, 'step', 'steps'))


def _issue(code: str, message: str, key: str | None, error: bool = False) -> dict[str, Any]:
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key if key is not None else 'view'}


def analyse(places_in: Sequence[Mapping[str, Any]], steps_in: Sequence[Mapping[str, Any]], scale_in: Any = None, unit_in: Any = None) -> dict[str, Any]:
    """``computeSpag``. A place has ``key``, ``title``, ``kind``, ``centre`` (or None); a step ``key``, ``from``, ``to``, ``kind``, ``path``, ``order``, ``note``."""
    issues: list[dict[str, Any]] = []
    scale = spag_scale(scale_in, unit_in)
    if scale['written'] and scale['value'] is None:
        issues.append(_issue('DDN-SPAG-SCALE', 'spag_scale must be a finite number above 0', None, True))
    elif scale['value'] is not None and not scale['unit']:
        issues.append(_issue('DDN-SPAG-SCALE', 'spag_scale is written with no spag_unit', None))
    elif not scale['written'] and scale['unit']:
        issues.append(_issue('DDN-SPAG-SCALE', 'spag_unit is written with no spag_scale', None))
    other: list[dict[str, str]] = []
    places: list[dict[str, str]] = []
    titles: set[str] = set()
    for p in places_in:
        kind = clean(p.get('kind'))
        if kind and kind != PLACE:
            issues.append(_issue('DDN-SPAG-KIND', 'The kind of an object must be place', p['key'], True))
            other.append({'title': clean(p.get('title')), 'kind': kind})
            continue
        title = clean(p.get('title'))
        ident = same_text(title)
        if ident:
            if ident in titles:
                issues.append(_issue('DDN-SPAG-DUPLICATE', 'Two places have the same title: ' + title, p['key']))
            else:
                titles.add(ident)
        places.append({'key': p['key'], 'title': title})
    centre = {p['key']: p.get('centre') for p in places_in}
    known = {p['key'] for p in places}
    title_of = {p['key']: clean(p.get('title')) for p in places_in}
    unread: list[dict[str, str]] = []
    kept: list[dict[str, Any]] = []
    for s in steps_in:
        kind = clean(s.get('kind'))
        ends = {'from': title_of.get(s['from'], ''), 'to': title_of.get(s['to'], '')}
        if kind and kind != STEP:
            issues.append(_issue('DDN-SPAG-KIND', 'The kind of a step must be step', s['key'], True))
            unread.append({**ends, 'why': 'kind ' + kind})
            continue
        if s['from'] not in known or s['to'] not in known:
            issues.append(_issue('DDN-SPAG-STEP', 'A step must join two places', s['key'], True))
            unread.append({**ends, 'why': 'an end is not a place'})
            continue
        if s['from'] == s['to']:
            issues.append(_issue('DDN-SPAG-STEP', 'A step cannot start and end at the same place', s['key'], True))
            unread.append({**ends, 'why': 'from a place to itself'})
            continue
        order = None
        raw = s.get('order')
        text = clean(raw)
        if raw is not None and not (isinstance(raw, str) and text == ''):
            if (_is_number(raw) and float(raw).is_integer()) if _is_number(raw) else bool(_WHOLE.match(text)):
                order = int(raw) if _is_number(raw) else int(text)
            else:
                issues.append(_issue('DDN-SPAG-STEP', 'The order of a step must be a whole number', s['key'], True))
        name = clean(s.get('path'))
        kept.append({'step': s, 'order': order, 'name': name, 'id': same_text(name)})
    groups: dict[str, dict[str, Any]] = {}
    for k in kept:
        groups.setdefault(k['id'], {'name': k['name'], 'items': []})['items'].append(k)
    keys = [s['key'] for s in steps_in]
    alternatives: list[dict[str, Any]] = []
    for g in groups.values():
        ranked = [{**k, 'sort': k['order'] if k['order'] is not None else i + 1, 'i': i} for i, k in enumerate(g['items'])]
        ordered = sorted(ranked, key=lambda k: (k['sort'], k['i']))
        seen: set[int] = set()
        for k in ordered:
            if k['order'] is not None:
                if k['order'] in seen:
                    issues.append(_issue('DDN-SPAG-ORDER', 'Two steps of this path have the same order', k['step']['key']))
                seen.add(k['order'])
        steps: list[dict[str, Any]] = []
        for i, k in enumerate(ordered):
            a, b = centre.get(k['step']['from']), centre.get(k['step']['to'])
            steps.append({'key': k['step']['key'], 'from': k['step']['from'], 'to': k['step']['to'], 'order': k['order'], 'note': clean(k['step'].get('note')), 'n': i + 1,
                          'written': keys.index(k['step']['key']), 'length': math.hypot(a[0] - b[0], a[1] - b[1]) if a and b else None})
        for i in range(len(ordered) - 1):
            a, b = ordered[i], ordered[i + 1]
            if a['step']['to'] != b['step']['from']:
                issues.append(_issue('DDN-SPAG-ORDER', 'The path is broken between steps %d and %d%s' % (i + 1, i + 2, ' of ' + g['name'] if g['name'] else ''), b['step']['key']))
            if a['step']['from'] == b['step']['from'] and a['step']['to'] == b['step']['to'] and a['order'] == b['order']:
                issues.append(_issue('DDN-SPAG-DUPLICATE', 'The same step is written twice', b['step']['key']))
        measured = [s for s in steps if s['length'] is not None]
        units = 0.0
        for s in measured:
            units += s['length']
        alternatives.append({'name': g['name'], 'steps': steps, 'places': len({e for s in steps for e in (s['from'], s['to'])}), 'units': units, 'notMeasured': len(steps) - len(measured)})
    if not places:
        issues.append(_issue('DDN-SPAG-EMPTY', 'No place is written', None))
    elif not alternatives:
        issues.append(_issue('DDN-SPAG-EMPTY', 'No step is written', None))
    return {'scale': scale, 'places': places, 'other': other, 'unread': unread, 'alternatives': alternatives, 'issues': issues}


# ---- the drawing -----------------------------------------------------------------------------------------------------------------------------------------

def _through(p: tuple[float, float], d: tuple[float, float], r: tuple[float, float, float, float]) -> tuple[float, float] | None:
    """The part of the line ``p + t d`` inside the rectangle (x, y, width, height), as (enter, exit)."""
    lo, hi = -math.inf, math.inf
    for o, v, a, b in ((p[0], d[0], r[0], r[0] + r[2]), (p[1], d[1], r[1], r[1] + r[3])):
        if abs(v) < 1e-9:
            if o < a or o > b:
                return None
        else:
            t1, t2 = (a - o) / v, (b - o) / v
            lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
    return (lo, hi) if lo <= hi else None


def _finite(v: Any) -> bool:
    return _is_number(v) and math.isfinite(v)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    by_id = {r.id: r for r in objects}
    in_view = {r.id for r in elements}
    appearance = {u['target']: u['props'] for u in view.uses}
    specs: dict[str, dict[str, Any]] = {}
    for o in objects:
        props = appearance.get(o.id, {})
        at = props.get('position') if isinstance(props.get('position'), Mapping) else {}
        size = props.get('size') if isinstance(props.get('size'), Mapping) else {}
        placed = _finite(at.get('x')) and _finite(at.get('y'))
        specs[o.id] = {'x': float(at['x']) if placed else 0.0, 'y': float(at['y']) if placed else 0.0, 'placed': placed,
                       'w': float(size['width']) if _finite(size.get('width')) and size['width'] > 0 else DEF_W,
                       'h': float(size['height']) if _finite(size.get('height')) and size['height'] > 0 else DEF_H}
    links = [rel for rel in relation_records if len(rel.endpoints) >= 2 and rel.endpoints[0] in in_view and rel.endpoints[1] in in_view]
    places_in = []
    for o in objects:
        s = specs[o.id]
        places_in.append({'key': o.id, 'title': o.props['title'] if isinstance(o.props.get('title'), str) else '', 'kind': kit.section(o.props, 'x_spag').get('kind'),
                          'centre': (s['x'] + s['w'] / 2, s['y'] + s['h'] / 2) if s['placed'] else None})
    steps_in = []
    for rel in links:
        x = kit.section(rel.props, 'x_spag')
        steps_in.append({'key': rel.id, 'from': rel.endpoints[0], 'to': rel.endpoints[1], 'kind': x.get('kind'), 'path': x.get('path'), 'order': x.get('order'), 'note': x.get('note')})
    result = analyse(places_in, steps_in, kit.option(view, 'spag_scale'), kit.option(view, 'spag_unit'))
    diagnostics.extend(result['issues'])
    if not elements:
        return None
    out: list[dict[str, Any]] = []
    est, wrap = kit.estimate, kit.wrap

    def widest(text: str, size: float) -> float:
        return max([0.0] + [est(w, size) for w in text.split()])

    place_list = [{**p, 'spec': specs[p['key']]} for p in result['places']]
    placed = [p for p in place_list if p['spec']['placed']]
    base_left = min(p['spec']['x'] for p in placed) if placed else 0.0
    base_bottom = max(p['spec']['y'] + p['spec']['h'] for p in placed) if placed else 0.0
    fx = base_left
    at: dict[str, tuple[float, float, float, float]] = {}
    for p in place_list:
        s = p['spec']
        if s['placed']:
            at[p['key']] = (s['x'], s['y'], s['w'], s['h'])
        else:
            at[p['key']] = (fx, base_bottom + FALLBACK_DROP, s['w'], s['h'])
            fx += s['w'] + FALLBACK_GAP
    drawn: dict[str, dict[str, Any]] = {}
    for p in place_list:
        x, y, w0, h0 = at[p['key']]
        cx, cy = x + w0 / 2, y + h0 / 2
        w = max(w0, math.ceil(widest(p['title'], TITLE)) + 2 * BOX_PAD)
        lines = wrap(p['title'], w - 2 * BOX_PAD, TITLE) if p['title'] else []
        h = max(h0, 2 * BOX_PAD + TITLE_LINE * len(lines))
        drawn[p['key']] = {'box': (cx - w / 2, cy - h / 2, w, h), 'cx': cx, 'cy': cy, 'lines': lines}
    boxes = [d['box'] for d in drawn.values()]
    min_x = min((b[0] for b in boxes), default=0.0)
    min_y = min((b[1] for b in boxes), default=0.0)
    max_x = max((b[0] + b[2] for b in boxes), default=0.0)
    max_y = max((b[1] + b[3] for b in boxes), default=0.0)
    plan_w = max(MIN_PLAN_W, max_x - min_x + 2 * PLAN_PAD)
    plan_h = max(MIN_PLAN_H if boxes else 120.0, max_y - min_y + 2 * PLAN_PAD)
    alts, scale = result['alternatives'], result['scale']

    def alt_name(name: str) -> str:
        return name or '(unnamed)'

    length_texts = [length_text(a, scale) for a in alts]
    headers = ['Alternative', 'Steps', 'Places', 'Length']
    name_w = max(120.0, math.ceil(max([widest(headers[0], SMALL)] + [widest(alt_name(a['name']), TITLE) for a in alts])) + 2 * CELL_PAD,
                 min(260.0, math.ceil(max([0.0] + [est(alt_name(a['name']), TITLE) for a in alts])) + 2 * CELL_PAD))

    def num_w(head: str, values: Sequence[str]) -> float:
        return max(56.0, math.ceil(max([est(head, SMALL)] + [est(v, TITLE) for v in values])) + 2 * CELL_PAD)

    col_w = [name_w, num_w(headers[1], [str(len(a['steps'])) for a in alts]), num_w(headers[2], [str(a['places']) for a in alts]), num_w(headers[3], length_texts)]
    table_w = sum(col_w)
    content_w = max(plan_w, table_w)
    limit = max(content_w, 360.0)
    left = LEFT
    top = TOP
    note_text = kit.option(view, 'spag_note')
    note_lines = wrap(note_text.strip(), limit, TITLE) if isinstance(note_text, str) and note_text.strip() else []
    if note_lines:
        out.append(kit.item('view', kit.bounds(left, top, limit, TITLE_LINE * len(note_lines)),
                            [kit.label(t, left, top + TITLE + TITLE_LINE * j, TITLE, {'opacity': 0.8}) for j, t in enumerate(note_lines)]))
        top += TITLE_LINE * len(note_lines) + 8
    plan_box = (left, top, plan_w, plan_h)
    dx, dy = left - (min_x - PLAN_PAD), top - (min_y - PLAN_PAD)
    out.append(kit.item('view', kit.bounds(*plan_box), [kit.rounded(*plan_box, 'none', LINE_COLOUR, 6, 1)]))
    where: dict[str, tuple[float, float]] = {}
    for p in place_list:
        d = drawn[p['key']]
        bx, by, bw, bh = d['box']
        bx, by = bx + dx, by + dy
        cx, cy = d['cx'] + dx, d['cy'] + dy
        where[p['key']] = (cx, cy)
        prims = [kit.rounded(bx, by, bw, bh, '#f8fafc', BOX_LINE, 6, 1.5)]
        first = cy - TITLE_LINE * len(d['lines']) / 2 + TITLE
        for j, t in enumerate(d['lines']):
            if t:
                prims.append(kit.label(t, cx, first + TITLE_LINE * j - 1, TITLE, {'text-anchor': 'middle', 'font-weight': 600}))
        out.append(kit.item(p['key'], kit.bounds(bx, by, bw, bh), prims))
    order = {p['key']: i for i, p in enumerate(place_list)}
    step_list = [(s, ai, a) for ai, a in enumerate(alts) for s in a['steps']]

    def pair_key(s: Mapping[str, Any]) -> str:
        return '/'.join(str(v) for v in sorted((order[s['from']], order[s['to']])))

    pair_steps: dict[str, list[Any]] = {}
    for item in sorted(step_list, key=lambda t: t[0]['written']):
        pair_steps.setdefault(pair_key(item[0]), []).append(item)
    place_title = {p['key']: p['title'] for p in place_list}
    step_out: list[dict[str, Any]] = []
    same_spot: list[str] = []
    for s, ai, alt in step_list:
        a, b = where.get(s['from']), where.get(s['to'])
        if not a or not b:
            continue
        group = pair_steps[pair_key(s)]
        k = next(i for i, g in enumerate(group) if g[0]['key'] == s['key'])
        m = len(group)
        first = a if order[s['from']] < order[s['to']] else b
        second = b if first is a else a
        span = math.hypot(second[0] - first[0], second[1] - first[1])
        if span == 0:
            same_spot.append('Step %d of %s joins two places at the same position and is not drawn: %s to %s' % (s['n'], alt_name(alt['name']), place_title[s['from']] or '-', place_title[s['to']] or '-'))
            continue
        nx, ny = -(second[1] - first[1]) / span, (second[0] - first[0]) / span
        off = (k - (m - 1) / 2) * OFFSET
        p0 = (a[0] + nx * off, a[1] + ny * off)
        p1 = (b[0] + nx * off, b[1] + ny * off)
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
        bf, bt = drawn[s['from']]['box'], drawn[s['to']]['box']
        rf, rt = (bf[0] + dx, bf[1] + dy, bf[2], bf[3]), (bt[0] + dx, bt[1] + dy, bt[2], bt[3])
        grow = abs(off)

        def grown(r: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
            return (r[0] - grow, r[1] - grow, r[2] + 2 * grow, r[3] + 2 * grow)

        leave = _through(p0, d, rf) or _through(p0, d, grown(rf))
        enter = _through(p0, d, rt) or _through(p0, d, grown(rt))
        t0 = max(0.0, leave[1]) if leave else 0.0
        t1 = min(length, enter[0]) if enter else length
        if t1 - t0 < 2 * HEAD:
            t0, t1 = 0.0, length
        tip = (p0[0] + d[0] * t1, p0[1] + d[1] * t1)
        base = (tip[0] - d[0] * HEAD, tip[1] - d[1] * HEAD)
        start = (p0[0] + d[0] * t0, p0[1] + d[1] * t0)
        colour, dash = COLOURS[ai % 6], DASHES[ai % 6]
        mid = ((start[0] + tip[0]) / 2, (start[1] + tip[1]) / 2)
        f = kit.fmt
        prims = [kit.path('M%s,%sL%s,%s' % (f(start[0]), f(start[1]), f(base[0]), f(base[1])), 'none', colour, 2, dash or None),
                 kit.path('M%s,%sL%s,%sL%s,%sZ' % (f(tip[0]), f(tip[1]), f(base[0] - d[1] * HALF), f(base[1] + d[0] * HALF), f(base[0] + d[1] * HALF), f(base[1] - d[0] * HALF)), colour, colour, 1),
                 kit.oval(mid[0] - BADGE, mid[1] - BADGE, 2 * BADGE, 2 * BADGE, '#f8fafc', colour, 1.5),
                 kit.label(str(s['n']), mid[0], mid[1] + 3.5, 10, {'text-anchor': 'middle', 'font-weight': 700})]
        xs = [start[0], tip[0], mid[0] - BADGE, mid[0] + BADGE]
        ys = [start[1], tip[1], mid[1] - BADGE, mid[1] + BADGE]
        step_out.append(kit.item(s['key'], kit.bounds(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), prims, 'relations'))
    bottom = top + plan_h
    cells: list[dict[str, Any]] = []
    message = 'No place is written' if not result['places'] else 'No step is written' if not alts else ''
    if message:
        my = bottom + BLOCK_GAP
        cells.append(kit.item('view', kit.bounds(left, my, est(message, 14), 18), [kit.label(message, left, my + 14, 14, {'opacity': 0.7})]))
        bottom = my + 18
    if alts:
        ly = bottom + BLOCK_GAP
        lp: list[dict[str, Any]] = []
        y = ly
        for i, a in enumerate(alts):
            lines = wrap(alt_name(a['name']), max(60.0, limit - SAMPLE - 16), TITLE)
            row_h = max(18.0, TITLE_LINE * len(lines))
            cy = y + row_h / 2
            colour = COLOURS[i % 6]
            tip_x = left + SAMPLE
            f = kit.fmt
            lp.append(kit.path('M%s,%sL%s,%s' % (f(left), f(cy), f(tip_x - HEAD), f(cy)), 'none', colour, 2, DASHES[i % 6] or None))
            lp.append(kit.path('M%s,%sL%s,%sL%s,%sZ' % (f(tip_x), f(cy), f(tip_x - HEAD), f(cy - HALF), f(tip_x - HEAD), f(cy + HALF)), colour, colour, 1))
            for j, t in enumerate(lines):
                lp.append(kit.label(t, left + SAMPLE + 10, y + TITLE + TITLE_LINE * j - 1, TITLE))
            y += row_h
        how = wrap('The number on a line is the order of the step in its alternative. Steps between the same two places are drawn side by side.', limit, SMALL)
        for j, t in enumerate(how):
            lp.append(kit.label(t, left, y + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}))
        y += 4 + SMALL_LINE * len(how)
        cells.append(kit.item('view', kit.bounds(left, ly, limit, y - ly), lp))
        bottom = y
        ty = bottom + BLOCK_GAP
        tp: list[dict[str, Any]] = []

        def cell(x: float, y2: float, w: float, h: float, fill: str) -> dict[str, Any]:
            return kit.rounded(x, y2, w, h, fill, PALE, 4, 1)

        x = left
        for c, h in enumerate(headers):
            tp.append(cell(x, ty, col_w[c], HEAD_H, '#f1f5f9'))
            tp.append(kit.label(h, x + col_w[c] - CELL_PAD if c else x + CELL_PAD, ty + HEAD_H / 2 + SMALL / 3, SMALL, {'font-weight': 700, **({'text-anchor': 'end'} if c else {})}))
            x += col_w[c]
        ry = ty + HEAD_H
        for i, a in enumerate(alts):
            lines = wrap(alt_name(a['name']), name_w - 2 * CELL_PAD, TITLE)
            row_h = max(ROW_MIN, TITLE_LINE * len(lines) + 2 * CELL_PAD + 1)
            texts = [None, str(len(a['steps'])), str(a['places']), length_texts[i]]
            cx = left
            for c, t in enumerate(texts):
                tp.append(cell(cx, ry, col_w[c], row_h, '#ffffff'))
                if c == 0:
                    for j, ln in enumerate(lines):
                        tp.append(kit.label(ln, cx + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * j - 1, TITLE))
                else:
                    tp.append(kit.label(t, cx + col_w[c] - CELL_PAD, ry + row_h / 2 + TITLE / 3, TITLE, {'text-anchor': 'end'}))
                cx += col_w[c]
            ry += row_h
        cells.append(kit.item('view', kit.bounds(left, ty, table_w, ry - ty), tp))
        bottom = ry
    extra: list[str] = []
    for o in result['other']:
        extra += wrap('Not a place, %s: kind %s' % (o['title'] or '-', o['kind']), limit, SMALL)
    for u in result['unread']:
        extra += wrap('Step not read (%s): %s to %s' % (u['why'], u['from'] or '-', u['to'] or '-'), limit, SMALL)
    for t in same_spot:
        extra += wrap(t, limit, SMALL)
    for a in alts:
        for s in a['steps']:
            if s['note']:
                extra += wrap('%s, step %d, %s to %s: %s' % (alt_name(a['name']), s['n'], place_title.get(s['from']) or '-', place_title.get(s['to']) or '-', s['note']), limit, SMALL)
    loose = [p['title'] or '-' for p in place_list if not p['spec']['placed']]
    if loose:
        extra += wrap('No position is written, so these places stand in a row under the plan and no length is measured for a step that touches them: ' + ', '.join(loose), limit, SMALL)
    if extra:
        ey = bottom + BLOCK_GAP
        cells.append(kit.item('view', kit.bounds(left, ey, limit, SMALL_LINE * len(extra)), [kit.label(t, left, ey + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.8}) for j, t in enumerate(extra)]))
        bottom = ey + SMALL_LINE * len(extra)
    text = caption(len(result['places']), len(alts), sum(len(a['steps']) for a in alts))
    wide = est(text, 13) + 16
    cy0 = bottom + 24
    summary = kit.item('view', kit.bounds(left, cy0, wide, 28), [kit.rounded(left, cy0, wide, 28, '#f8fafc', LINE_COLOUR, 6, 1), kit.label(text, left + 8, cy0 + 19, 13, {'font-weight': 600})])
    return out + step_out + cells + [summary] + _notes(view, [r for r in elements if r.role == 'note'], left + limit + 24, TOP), None


def _notes(view: parse.Record, notes: Sequence[parse.Record], x: float, top: float) -> list[dict[str, Any]]:
    """Notes stand 24 right of the widest block, 220 wide and 20 apart; the note's own card is moved to its place (the reference moves text, rectangles and ellipses)."""
    from . import scene as host
    appearance = {u['target']: u['props'] for u in view.uses}
    out: list[dict[str, Any]] = []
    y = top
    for note in notes:
        prims, height = _note_card(host._card_spec(note, appearance.get(note.id, {}), view.props, None), x, y)
        height = height or 80.0
        out.append(kit.item(note.id, kit.bounds(x, y, 220.0, height), prims))
        y += height + 20
    return out


def _note_card(spec: Any, x: float, y: float) -> tuple[list[dict[str, Any]], float]:
    """The core card of a note (title 52 in, no type label): as ``proc_phases._core_note`` but a written size is kept, the title is cut to it and a cut shows the ellipsis chip."""
    from . import card
    size = float(spec.size)
    measure = card._measure(spec.font, size, 600)
    if spec.width is not None:
        width = float(spec.width)
    else:
        widest = max((measure(t) for t in spec.title.split(card.LINE_BREAK)), default=0.0)
        longest = max((measure(w) for w in card._words(spec.title.replace(card.LINE_BREAK, ' '))), default=0.0)
        width = min(spec.widest, max(248.0, min(360.0, widest + 86), longest + 86))
    room = min(spec.tallest, spec.height or spec.tallest) - 22
    lines, dropped, _cut = card.cut_lines(spec.title, max(20.0, width - 82), measure, max(1, min(64, math.floor(room / (size * 1.25)))), spec.width is not None or width >= spec.widest)
    header = max(40.0, 18 + len(lines) * size * 1.25)
    height = min(spec.tallest, float(spec.height)) if spec.height is not None else max(60.0, header + 8)
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': spec.outline_width}}]
    for k, text in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': text, 'x': x + 52, 'y': y + 18 + 0.8 * size + 1.25 * size * k, 'fontKey': spec.font,
                                                'style': {'font-size': size, 'fill': spec.text_colour, 'font-weight': 600, **dict(spec.text_style)}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if dropped or header > height:
        prims.append({'kind': 'rect', 'bounds': {'x': x + width - 26, 'y': y + height - 20, 'width': 24, 'height': 18}, 'paint': {'fill': spec.fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': card.ELLIPSIS, 'x': x + width - 23, 'y': y + height - 7, 'fontKey': spec.font, 'style': {'font-size': 14, 'fill': spec.text_colour}}]})
    return prims, height
