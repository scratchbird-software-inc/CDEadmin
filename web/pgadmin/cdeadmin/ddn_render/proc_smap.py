##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Strategy maps, ``smap.map@1`` (``rendering-strategy-map.md``, ``smapMap`` in ``graph-profiles.ts``, the counts and checks in ``profiles/src/smap.ts``, the rules in ``SMAP-RULES.md``).

Perspectives are bands stacked top to bottom, objectives stand in them (four to a row), and each hypothesis is a straight arrow between box edges, drawn under the boxes, with a number badge; every hypothesis text is
listed in full under the caption (``n. from to to: text (strength)``). The only values worked out are the three caption counts; an arrow is the author's belief and is never coloured by strength."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

W, GAP_X, GAP_Y, PAD, BAND_PAD, LABEL_W, BAND_GAP, MIN_BAND, MIN_H = 184.0, 48.0, 48.0, 10.0, 16.0, 148.0, 40.0, 72.0, 56.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, PER_ROW = 13.0, 17.0, 11.0, 14.0, 4
HEAD, HEAD_HALF, SHIFT = 10.0, 4.0, 6.0
BADGE_R, BADGE_AT, BADGE_STEP, LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE = 9.0, 24.0, 20.0, 17.0, 6.0, 28.0, 13.0
SLATE, LINE, PALE = '#64748b', '#94a3b8', '#cbd5e1'
NOTE = "Arrows show the author's hypotheses, not proven causes"
Box = tuple[float, float, float, float]       # x, y, width, height


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def _round(value: float) -> float:
    return math.floor(value * 100 + 0.5) / 100


def caption(perspectives: int, objectives: int, hypotheses: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s' % (plural(perspectives, 'perspective', 'perspectives'), plural(objectives, 'objective', 'objectives'), plural(hypotheses, 'hypothesis', 'hypotheses'))


def _judge(kind: Any, want: str, what: str, key: str, out: list[dict[str, Any]]) -> None:
    """A missing kind is only incomplete (a warning while drafting), an unknown one is an error, a known kind in the wrong place is a perspective error."""
    written = kind.strip() if isinstance(kind, str) else kind
    if written is None or written == '':
        out.append({'code': 'DDN-SMAP-KIND', 'severity': 'warning', 'message': 'This %s has no kind: write x_smap.kind %s' % (what, want), 'target': key,
                    'incomplete': True})
    elif written == want:
        return
    elif written in ('perspective', 'objective'):
        out.append({'code': 'DDN-SMAP-PERSPECTIVE', 'severity': 'error', 'message': '%s %s must be of kind %s, not %s' % ('An' if what == 'objective' else 'A', what, want, written), 'target': key})
    else:
        out.append({'code': 'DDN-SMAP-KIND', 'severity': 'error', 'message': 'The kind of this %s must be perspective or objective' % what, 'target': key})


def analyse(bands: list[dict[str, Any]], objectives: list[dict[str, Any]], links: list[dict[str, Any]]) -> dict[str, Any]:
    """``computeSmap``: the grouping, the kept hypotheses, the diagnostics. Each input is a dictionary (bands: key, kind, members; objectives: key, title, kind, owner, note;
    links: key, from, to, hypothesis, strength)."""
    issues: list[dict[str, Any]] = []
    keys = {o['key'] for o in objectives}
    holder: dict[str, str] = {}
    held: dict[str, list[str]] = {}
    for band in bands:
        _judge(band['kind'], 'perspective', 'perspective', band['key'], issues)
        mine = held.setdefault(band['key'], [])
        for member in band['members']:
            if member in keys and member not in holder:
                holder[member] = band['key']
                mine.append(member)
        if not mine:
            issues.append({'code': 'DDN-SMAP-EMPTY', 'severity': 'warning', 'message': 'This perspective has no objectives', 'target': band['key']})
    for o in objectives:
        _judge(o['kind'], 'objective', 'objective', o['key'], issues)
        if o['key'] not in holder:
            issues.append({'code': 'DDN-SMAP-PERSPECTIVE', 'severity': 'error', 'message': 'This objective is in no perspective: put it inside one; it is drawn under the map', 'target': o['key']})
    seen: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for link in links:
        if link['from'] not in keys or link['to'] not in keys:
            continue
        if link['from'] == link['to']:
            issues.append({'code': 'DDN-SMAP-SELF', 'severity': 'error', 'message': 'An objective cannot be a hypothesis for itself: this link is not drawn and not counted', 'target': link['key']})
            continue
        pair = (link['from'], link['to'])
        if pair in seen:
            issues.append({'code': 'DDN-SMAP-DUPLICATE', 'severity': 'warning', 'message': 'This hypothesis is written twice; it is drawn and counted once', 'target': link['key']})
            continue
        seen.add(pair)
        kept.append(link)
        if not _clean(link['hypothesis']):
            issues.append({'code': 'DDN-SMAP-HYPOTHESIS', 'severity': 'warning', 'target': link['key'], 'incomplete': True,
                           'message': 'This link has no hypothesis text: say in words what you believe, because a bare arrow can be read as proven'})
    touched = {k for link in kept for k in (link['from'], link['to'])}
    if len(objectives) >= 2:
        for o in objectives:
            if o['key'] not in touched:
                issues.append({'code': 'DDN-SMAP-ORPHAN', 'severity': 'warning', 'message': 'This objective has no hypothesis in or out: link it to another objective or remove it', 'target': o['key']})
    result = [{**link, 'hypothesis': _clean(link['hypothesis']), 'strength': _clean(link['strength']), 'opposite': (link['to'], link['from']) in seen} for link in kept]
    return {'bands': [{**b, 'objectives': held.get(b['key'], [])} for b in bands], 'loose': [o['key'] for o in objectives if o['key'] not in holder], 'links': result, 'issues': issues}


def _edge_point(b: Box, toward: tuple[float, float]) -> tuple[float, float]:
    mx, my = b[0] + b[2] / 2, b[1] + b[3] / 2
    dx, dy = toward[0] - mx, toward[1] - my
    t = min(b[2] / 2 / abs(dx) if dx else math.inf, b[3] / 2 / abs(dy) if dy else math.inf)
    return (_round(mx + dx * t), _round(my + dy * t))


def _near_box(c: tuple[float, float], r: Box) -> float:
    return math.hypot(c[0] - min(max(c[0], r[0]), r[0] + r[2]), c[1] - min(max(c[1], r[1]), r[1] + r[3]))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    perspectives = [r for r in elements if r.role == 'container']
    objects = [r for r in elements if r.role == 'object']
    by_id = {o.id: o for o in objects}
    ends: list[tuple[parse.Record, parse.Record, parse.Record] | None] = []
    for rel in relation_records:
        ok = len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id
        ends.append((rel, by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]) if ok else None)
    setting = lambda r: kit.section(r.props, 'x_smap')
    result = analyse([{'key': p.id, 'kind': setting(p).get('kind'), 'members': kit.member_ids(p)} for p in perspectives],
                     [{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'owner': setting(o).get('owner'), 'note': setting(o).get('note')} for o in objects],
                     [{'key': e[0].id, 'from': e[1].id, 'to': e[2].id, 'hypothesis': setting(e[0]).get('hypothesis'), 'strength': setting(e[0]).get('strength')} for e in ends if e])
    diagnostics.extend(result['issues'])
    info: dict[str, dict[str, Any]] = {}
    for o in objects:
        x = setting(o)
        owner, note = _clean(x.get('owner')), _clean(x.get('note'))
        title_lines = kit.wrap(kit.title_of(o), W - 2 * PAD, TITLE)
        details = [ln for d in ('Owner: ' + owner if owner else '', note) if d for ln in kit.wrap(d, W - 2 * PAD, SMALL)]
        info[o.id] = {'record': o, 'owner': owner, 'note': note, 'title': title_lines, 'details': details,
                      'height': max(MIN_H, PAD + TITLE_LINE * len(title_lines) + (4 + SMALL_LINE * len(details) if details else 0) + PAD)}
    by_band = {p.id: p for p in perspectives}
    groups = [{'record': by_band[b['key']], 'title': kit.title_of(by_band[b['key']]), 'keys': [k for k in b['objectives'] if k in info], 'loose': False} for b in result['bands']]
    loose = [k for k in result['loose'] if k in info]
    if loose:
        groups.append({'record': None, 'title': 'No perspective', 'keys': loose, 'loose': True})
    if not groups:
        return None
    left, note_top = 32.0, 64.0
    first_top = note_top + 20 + 16
    cols = min(PER_ROW, max([1] + [len(g['keys']) for g in groups]))
    band_w = LABEL_W + BAND_PAD + cols * W + (cols - 1) * GAP_X + BAND_PAD
    first_x = left + LABEL_W + BAND_PAD
    boxes: dict[str, Box] = {}
    band_items: list[dict[str, Any]] = []
    label_boxes: list[Box] = []
    top = first_top
    for index, g in enumerate(groups):
        label_lines = kit.wrap(g['title'], LABEL_W - 24, 14)
        rows = [g['keys'][i:i + PER_ROW] for i in range(0, len(g['keys']), PER_ROW)]
        row_h = [max(info[k]['height'] for k in r) for r in rows]
        height = max(MIN_BAND, 24 + 18 * len(label_lines), 2 * BAND_PAD + sum(row_h) + GAP_Y * max(0, len(rows) - 1))
        y = top + BAND_PAD
        for ri, r in enumerate(rows):
            for ci, k in enumerate(r):
                boxes[k] = (first_x + ci * (W + GAP_X), y, W, row_h[ri])
            y += row_h[ri] + GAP_Y
        prims = [kit.rounded(left, top, band_w, height, '#ffffff' if g['loose'] else '#f1f5f9', LINE, 6, 1, '6 4' if g['loose'] else None), kit.line((left + LABEL_W, top), (left + LABEL_W, top + height), PALE, 1)]
        for i, text in enumerate(label_lines):
            if text:
                prims.append(kit.label(text, left + 12, top + 24 + 18 * i, 14, {'font-weight': 600}))
                label_boxes.append((left + 12, top + 10 + 18 * i, kit.estimate(text, 14), 18.0))
        band_items.append(kit.item('view' if g['record'] is None else g['record'].id, kit.bounds(left, top, band_w, height), prims))
        top += height + BAND_GAP
    bottom = top - BAND_GAP
    right = left + band_w
    box_items: list[dict[str, Any]] = []
    for o in objects:
        b = boxes.get(o.id)
        if b is None:
            continue
        i = info[o.id]
        prims = [kit.rounded(b[0], b[1], b[2], b[3], '#ffffff', SLATE, 8, 1.5)]
        c = b[1] + PAD
        for k, text in enumerate(i['title']):
            if text:
                prims.append(kit.label(text, b[0] + PAD, c + TITLE + TITLE_LINE * k, TITLE, {'font-weight': 600}))
        c += TITLE_LINE * len(i['title'])
        prims += [kit.label(text, b[0] + PAD, c + 4 + SMALL + SMALL_LINE * k, SMALL, {'opacity': 0.7}) for k, text in enumerate(i['details'])]
        box_items.append(kit.item(o.id, kit.bounds(*b), prims))
    # the hypotheses: an arrow and a number badge each; the whole text is in the numbered list under the caption
    kept = {(link['from'], link['to']): link for link in result['links']}
    drawn: set[tuple[str, str]] = set()
    link_items: list[dict[str, Any]] = []
    badge_items: list[dict[str, Any]] = []
    badges: list[tuple[float, float]] = []
    listed: list[tuple[int, str]] = []
    for e in ends:
        if e is None:
            continue
        rel, a_rec, z_rec = e
        pair = (a_rec.id, z_rec.id)
        link = kept.get(pair)
        a, z = boxes.get(a_rec.id), boxes.get(z_rec.id)
        if link is None or pair in drawn or a is None or z is None:
            continue
        drawn.add(pair)
        number = result['links'].index(link) + 1
        ca, cz = (a[0] + a[2] / 2, a[1] + a[3] / 2), (z[0] + z[2] / 2, z[1] + z[3] / 2)
        length = math.hypot(cz[0] - ca[0], cz[1] - ca[1])
        ux, uy = (cz[0] - ca[0]) / length, (cz[1] - ca[1]) / length
        sx, sy = (-SHIFT * uy, SHIFT * ux) if link['opposite'] else (0.0, 0.0)
        e0, e1 = _edge_point(a, cz), _edge_point(z, ca)
        p0, p1 = (_round(e0[0] + sx), _round(e0[1] + sy)), (_round(e1[0] + sx), _round(e1[1] + sy))
        span = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / span, (p1[1] - p0[1]) / span)
        base = (p1[0] - HEAD * d[0], p1[1] - HEAD * d[1])
        prims = [kit.line(p0, p1, SLATE, 1.5), kit.polygon([p1, (_round(base[0] - HEAD_HALF * d[1]), _round(base[1] + HEAD_HALF * d[0])),
                                                             (_round(base[0] + HEAD_HALF * d[1]), _round(base[1] - HEAD_HALF * d[0]))], SLATE, SLATE, 1)]
        link_items.append(kit.item(rel.id, kit.bounds(min(p0[0], p1[0]), min(p0[1], p1[1]), abs(p1[0] - p0[0]), abs(p1[1] - p0[1])), prims, 'relations'))
        d0 = min(BADGE_AT, span / 2)
        obstacles = [*boxes.values(), *label_boxes]
        at = (_round(p0[0] + d[0] * d0 + sx), _round(p0[1] + d[1] * d0 + sy))
        for k in range(4):
            found = None
            for dist in (d0 + BADGE_STEP * k, span - d0 - BADGE_STEP * k):
                if not 0 < dist < span:
                    continue
                c = (_round(p0[0] + d[0] * dist + sx), _round(p0[1] + d[1] * dist + sy))
                if not any(math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2 for o in badges) and not any(_near_box(c, r) < BADGE_R + 2 for r in obstacles):
                    found = c
                    break
            if found is not None:
                at = found
                break
        badges.append(at)
        bx, by = _round(at[0] - BADGE_R), _round(at[1] - BADGE_R)
        badge_items.append(kit.item('view', kit.bounds(bx, by, 2 * BADGE_R, 2 * BADGE_R),
                                    [kit.oval(bx, by, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', '#1e293b', 1.5),
                                     kit.label(str(number), at[0], _round(at[1] + 4), SMALL, {'font-weight': 600, 'text-anchor': 'middle'})]))
        listed.append((number, '%s to %s: %s%s' % (kit.title_of(a_rec), kit.title_of(z_rec), link['hypothesis'] or '(no hypothesis written)',
                                                  ' (%s)' % link['strength'] if link['strength'] else '')))
    note_w = kit.estimate(NOTE, 13)
    marks = [kit.item('view', kit.bounds(left, note_top, note_w, 20), [kit.label(NOTE, left, note_top + 15, 13, {'font-style': 'italic'})])]
    text = caption(len(result['bands']), len(objects), len(result['links']))
    wide = kit.estimate(text, 13) + 16
    marks.append(kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                          [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})]))
    list_y = bottom + 24 + 28 + 20
    for number, entry in listed:
        lines = kit.wrap(entry, band_w - LIST_INDENT, LIST_SIZE)
        height = LIST_LINE * len(lines)
        marks.append(kit.item('view', kit.bounds(left, list_y, band_w, height),
                              [kit.label('%d.' % number, left, list_y + 13, LIST_SIZE, {'font-weight': 600}),
                               *[kit.label(t, left + LIST_INDENT, list_y + 13 + LIST_LINE * i, LIST_SIZE) for i, t in enumerate(lines)]]))
        list_y += height + LIST_GAP
    return band_items + link_items + box_items + badge_items + marks + kit.note_items(view, document, right + 24, first_top), None
