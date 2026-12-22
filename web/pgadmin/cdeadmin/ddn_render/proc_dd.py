##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Double Diamond records, ``dd.diamond@1`` (``rendering-double-diamond.md``, ``ddDiamond`` in ``graph-profiles.ts``, the counts and checks in ``profiles/src/dd.ts``, the rules in ``DD-RULES.md``).

Four phase columns (always discover, define, develop, deliver, then the extra columns and the column of loose records) under a strip with two diamonds; the records are cards with a
stripe for their kind, each "this led to that" is a straight numbered arrow drawn under the cards, and the reasons are listed under the picture. The only values worked out are the
caption counts and the arrow numbers."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

PHASES = ('discover', 'define', 'develop', 'deliver')
KINDS = ('research', 'problem', 'concept', 'evidence')
STRIPES = {'research': '#3b82f6', 'problem': '#f59e0b', 'concept': '#8b5cf6', 'evidence': '#10b981'}
COL_W, COL_GAP, COL_PAD, CARD_W, PAD, STRIPE, GAP_Y, MIN_H, MIN_COL = 208.0, 16.0, 12.0, 184.0, 10.0, 5.0, 40.0, 56.0, 120.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, NAME, NAME_LINE = 13.0, 17.0, 11.0, 14.0, 14.0, 17.0
DIAMOND_H, STRIP_GAP, BADGE_R, BADGE_AT, BADGE_STEP, HEAD, HEAD_HALF, SHIFT = 36.0, 12.0, 9.0, 24.0, 20.0, 10.0, 4.0, 6.0
LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE = 17.0, 6.0, 28.0, 13.0
INK, SLATE, LINE = '#1e293b', '#64748b', '#94a3b8'
Box = tuple[float, float, float, float]


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def _round(value: float) -> float:
    return math.floor(value * 100 + 0.5) / 100


def caption(records: int, arrows: int, rounds: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s, %s, %s' % (plural(records, 'record', 'records'), plural(arrows, 'arrow', 'arrows'), plural(rounds, 'round', 'rounds'))


def analyse(phases: list[dict[str, Any]], records: list[dict[str, Any]], links: list[dict[str, Any]]) -> dict[str, Any]:
    """``computeDd``: the columns, the kept arrows (numbered from 1), the round count and the diagnostics. Inputs are dictionaries (phases: key, title, kind, phase, note, members;
    records: key, title, kind, round, source, note; links: key, from, to, why)."""
    issues: list[dict[str, Any]] = []

    def issue(code: str, message: str, target: str, severity: str, incomplete: bool = False) -> None:
        issues.append({'code': code, 'severity': severity, 'message': message, 'target': target, **({'incomplete': True} if incomplete else {})})

    keys = {r['key'] for r in records}
    fixed: dict[str, tuple[dict[str, Any], list[str]]] = {}
    extras: list[tuple[dict[str, Any], str, list[str]]] = []
    taken: set[str] = set()
    for phase in phases:
        kind = phase['kind'].strip() if isinstance(phase['kind'], str) else phase['kind']
        if kind is None or kind == '':
            issue('DDN-DD-KIND', 'This phase has no kind: write x_dd.kind phase', phase['key'], 'warning', True)
        elif kind != 'phase':
            issue('DDN-DD-KIND', 'The kind of a phase must be phase', phase['key'], 'error')
        mine: list[str] = []
        for member in phase['members']:
            if member not in keys or member in taken:
                continue
            taken.add(member)
            mine.append(member)
        word = _clean(phase['phase'])
        if word not in PHASES:
            if word:
                issue('DDN-DD-PHASE', 'The phase word "%s" is not discover, define, develop or deliver: this phase is drawn after the four' % word, phase['key'], 'error')
            else:
                issue('DDN-DD-PHASE', 'This phase has no x_dd.phase: write discover, define, develop or deliver; it is drawn after the four', phase['key'], 'warning', True)
            extras.append((phase, 'unknown', mine))
            continue
        if word in fixed:
            issue('DDN-DD-PHASE', 'The phase %s is written twice: the second one is drawn after the four' % word, phase['key'], 'error')
            extras.append((phase, 'repeat', mine))
            continue
        fixed[word] = (phase, mine)
    columns: list[dict[str, Any]] = []
    for word in PHASES:
        found = fixed.get(word)
        columns.append({'phase': word, 'key': found[0]['key'] if found else None, 'title': found[0]['title'] if found else '', 'note': _clean(found[0]['note']) if found else '',
                        'role': 'fixed', 'written': found is not None, 'records': found[1] if found else []})
    for phase, role, mine in extras:
        columns.append({'phase': None, 'key': phase['key'], 'title': phase['title'], 'note': _clean(phase['note']), 'role': role, 'written': True, 'records': mine})
    loose = [r['key'] for r in records if r['key'] not in taken]
    if loose:
        columns.append({'phase': None, 'key': None, 'title': '', 'note': '', 'role': 'loose', 'written': True, 'records': loose})
    cleaned = [{**r, 'kind': _clean(r['kind']), 'round': _clean(r['round']), 'source': _clean(r['source']), 'note': _clean(r['note'])} for r in records]
    for r in cleaned:
        if not r['kind']:
            issue('DDN-DD-KIND', 'This record has no kind: write x_dd.kind research, problem, concept or evidence', r['key'], 'warning', True)
        elif r['kind'] not in KINDS:
            issue('DDN-DD-KIND', 'The kind of a record must be research, problem, concept or evidence', r['key'], 'error')
        if r['key'] not in taken:
            issue('DDN-DD-PHASE', 'This record is in no phase: put it inside one; it is drawn in a column marked No phase', r['key'], 'error')
    deliver = fixed.get('deliver')
    if deliver and deliver[1]:
        by_key = {r['key']: r for r in cleaned}
        if not any(by_key[k]['kind'] == 'evidence' for k in deliver[1]):
            issue('DDN-DD-EVIDENCE', 'The deliver phase has records but no evidence record: add what shows it worked', deliver[0]['key'], 'warning')
    seen: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for link in links:
        if link['from'] not in keys or link['to'] not in keys:
            continue
        target = link['key'] or link['from']
        if link['from'] == link['to']:
            issue('DDN-DD-SELF', 'A record cannot lead to itself: this arrow is not drawn and not counted', target, 'error')
            continue
        pair = (link['from'], link['to'])
        if pair in seen:
            issue('DDN-DD-DUPLICATE', 'This arrow is written twice; it is drawn and counted once', target, 'warning')
            continue
        seen.add(pair)
        kept.append({'key': link['key'] or '%s\x00%s' % pair, 'from': link['from'], 'to': link['to'], 'why': _clean(link['why']), 'number': len(kept) + 1})
        if not _clean(link['why']):
            issue('DDN-DD-WHY', 'This arrow has no why text: say in words what led from one record to the other', target, 'warning', True)
    touched = {k for link in kept for k in (link['from'], link['to'])}
    if len(records) >= 2:
        for r in records:
            if r['key'] not in touched:
                issue('DDN-DD-ORPHAN', 'This record has no arrow in or out: connect it to another record or remove it', r['key'], 'warning')
    return {'columns': columns, 'records': cleaned, 'links': kept, 'rounds': len({r['round'] for r in cleaned if r['round']}), 'issues': issues}


def _edge_point(b: Box, toward: tuple[float, float]) -> tuple[float, float]:
    mx, my = b[0] + b[2] / 2, b[1] + b[3] / 2
    dx, dy = toward[0] - mx, toward[1] - my
    t = min(b[2] / 2 / abs(dx) if dx else math.inf, b[3] / 2 / abs(dy) if dy else math.inf)
    return (_round(mx + dx * t), _round(my + dy * t))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    phases_in = [r for r in elements if r.role == 'container']
    by_id = {o.id: o for o in objects}
    phase_by_id = {p.id: p for p in phases_in}
    ends: list[tuple[parse.Record, parse.Record, parse.Record] | None] = []
    for rel in relation_records:
        ok = len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id
        ends.append((rel, by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]) if ok else None)
    setting = lambda r: kit.section(r.props, 'x_dd')
    result = analyse([{'key': p.id, 'title': kit.title_of(p), 'kind': setting(p).get('kind'), 'phase': setting(p).get('phase'), 'note': setting(p).get('note'), 'members': kit.member_ids(p)} for p in phases_in],
                     [{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'round': setting(o).get('round'), 'source': setting(o).get('source'), 'note': setting(o).get('note')} for o in objects],
                     [{'key': e[0].id, 'from': e[1].id, 'to': e[2].id, 'why': setting(e[0]).get('why')} for e in ends if e])
    diagnostics.extend(result['issues'])
    if not objects and not phases_in:
        return None
    columns = result['columns']
    n = len(columns)
    total_w = n * COL_W + (n - 1) * COL_GAP
    left, strip_top = 32.0, 64.0
    right = left + total_w
    col_x = lambda i: left + i * (COL_W + COL_GAP)
    names = [kit.wrap(c['title'] or c['phase'].capitalize(), COL_W - 32, NAME) for c in columns[:4]]
    strip_h = DIAMOND_H + 8 + NAME_LINE * max(len(lines) for lines in names) + 6
    cols_top = strip_top + strip_h + STRIP_GAP
    info: dict[str, dict[str, Any]] = {}
    for r in result['records']:
        title_lines = kit.wrap(r['title'], CARD_W - 2 * PAD - STRIPE, TITLE)
        details = [ln for d in ('Round: ' + r['round'] if r['round'] else '', 'Source: ' + r['source'] if r['source'] else '', r['note']) if d for ln in kit.wrap(d, CARD_W - 2 * PAD - STRIPE, SMALL)]
        head = SMALL_LINE + 2 if r['kind'] else 0
        info[r['key']] = {'record': r, 'title': title_lines, 'details': details, 'head': head,
                          'height': max(MIN_H, PAD + head + TITLE_LINE * len(title_lines) + (4 + SMALL_LINE * len(details) if details else 0) + PAD)}
    heads: list[tuple[list[tuple[str, float, float, bool]], float]] = []
    for c in columns:
        lines: list[tuple[str, float, float, bool]] = []

        def add(text: str, size: float, weight: float, italic: bool) -> None:
            lines.extend((ln, size, weight, italic) for ln in kit.wrap(text, CARD_W, size))
        if c['role'] == 'fixed':
            if not c['written']:
                add(c['phase'], NAME, 600, False)
            elif c['note']:
                add(c['note'], SMALL, 400, True)
        else:
            add('No phase' if c['role'] == 'loose' else c['title'] or '-', NAME, 600, False)
            if c['note']:
                add(c['note'], SMALL, 400, True)
        heads.append((lines, sum(NAME_LINE if ln[1] == NAME else SMALL_LINE for ln in lines)))
    inner = []
    for c, (_lines, height) in zip(columns, heads):
        cards = [k for k in c['records'] if k in info]
        inner.append(12 + (height + 8 if height else 0) + sum((GAP_Y if j else 0) + info[k]['height'] for j, k in enumerate(cards)) + 12)
    col_h = max([MIN_COL, *inner])
    boxes: dict[str, Box] = {}
    column_items: list[dict[str, Any]] = []
    for i, c in enumerate(columns):
        x = col_x(i)
        prims = [kit.rounded(x, cols_top, COL_W, col_h, '#f1f5f9', LINE, 6, 1, None if c['role'] == 'fixed' and c['written'] else '6 4')]
        y = cols_top + 12
        for text, size, weight, italic in heads[i][0]:
            extra: dict[str, Any] = {}
            if weight == 600:
                extra['font-weight'] = 600
            if italic:
                extra['font-style'] = 'italic'
            prims.append(kit.label(text, x + COL_PAD, y + size, size, extra))
            y += NAME_LINE if size == NAME else SMALL_LINE
        if heads[i][1]:
            y += 8
        for k in c['records']:
            if k not in info:
                continue
            boxes[k] = (x + COL_PAD, y, CARD_W, info[k]['height'])
            y += info[k]['height'] + GAP_Y
        target = c['key'] if c['key'] in phase_by_id else 'view'
        column_items.append(kit.item(target, kit.bounds(x, cols_top, COL_W, col_h), prims))
    cols_bottom = cols_top + col_h
    d_top, d_mid, d_bottom = strip_top, strip_top + DIAMOND_H / 2, strip_top + DIAMOND_H
    def diamond(i: int) -> dict[str, Any]:
        x0, x1 = col_x(i), col_x(i + 1) + COL_W
        xm = _round((x0 + x1) / 2)
        return kit.polygon([(x0, d_mid), (xm, d_top), (x1, d_mid), (xm, d_bottom)], '#f8fafc', SLATE, 1.5)
    strip_prims = [diamond(0), diamond(2)]
    for i, lines in enumerate(names):
        for j, text in enumerate(lines):
            strip_prims.append(kit.label(text, col_x(i) + COL_W / 2, strip_top + DIAMOND_H + 8 + NAME + NAME_LINE * j, NAME, {'font-weight': 600, 'text-anchor': 'middle'}))
    out: list[dict[str, Any]] = [kit.item('view', kit.bounds(left, strip_top, 4 * COL_W + 3 * COL_GAP, strip_h), strip_prims)]
    card_items: list[dict[str, Any]] = []
    for r in result['records']:
        b = boxes.get(r['key'])
        if b is None:
            continue
        card = info[r['key']]
        tx = b[0] + PAD + STRIPE
        prims = [kit.rounded(b[0], b[1], b[2], b[3], '#ffffff', SLATE, 8, 1.5), kit.box(b[0] + 1, b[1] + 8, STRIPE, b[3] - 16, STRIPES.get(r['kind'], LINE), 'none', 0)]
        c = b[1] + PAD
        if r['kind']:
            prims.append(kit.label(r['kind'][:1].upper() + r['kind'][1:], tx, c + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75}))
            c += SMALL_LINE + 2
        for i, text in enumerate(card['title']):
            if text:
                prims.append(kit.label(text, tx, c + TITLE + TITLE_LINE * i, TITLE, {'font-weight': 600}))
        c += TITLE_LINE * len(card['title'])
        prims += [kit.label(text, tx, c + 4 + SMALL + SMALL_LINE * i, SMALL, {'opacity': 0.7}) for i, text in enumerate(card['details'])]
        card_items.append(kit.item(r['key'], kit.bounds(*b), prims))
    by_pair = {(k['from'], k['to']): k for k in result['links']}
    drawn: set[tuple[str, str]] = set()
    badges: list[tuple[float, float]] = []
    link_items: list[dict[str, Any]] = []
    badge_items: list[dict[str, Any]] = []
    for e in ends:
        if e is None:
            continue
        rel, a_rec, z_rec = e
        pair = (a_rec.id, z_rec.id)
        a, z = boxes.get(a_rec.id), boxes.get(z_rec.id)
        link = by_pair.get(pair)
        if a is None or z is None or link is None or pair in drawn:
            continue
        drawn.add(pair)
        ca, cz = (a[0] + a[2] / 2, a[1] + a[3] / 2), (z[0] + z[2] / 2, z[1] + z[3] / 2)
        length = math.hypot(cz[0] - ca[0], cz[1] - ca[1])
        ux, uy = (cz[0] - ca[0]) / length, (cz[1] - ca[1]) / length
        opposite = (pair[1], pair[0]) in by_pair
        sx, sy = (-SHIFT * uy, SHIFT * ux) if opposite else (0.0, 0.0)
        e0, e1 = _edge_point(a, cz), _edge_point(z, ca)
        p0, p1 = (_round(e0[0] + sx), _round(e0[1] + sy)), (_round(e1[0] + sx), _round(e1[1] + sy))
        l2 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / l2, (p1[1] - p0[1]) / l2)
        base = (p1[0] - HEAD * d[0], p1[1] - HEAD * d[1])
        prims = [kit.line(p0, p1, SLATE, 1.5), kit.polygon([p1, (_round(base[0] - HEAD_HALF * d[1]), _round(base[1] + HEAD_HALF * d[0])),
                                                             (_round(base[0] + HEAD_HALF * d[1]), _round(base[1] - HEAD_HALF * d[0]))], SLATE, SLATE, 1)]
        link_items.append(kit.item(rel.id, kit.bounds(min(p0[0], p1[0]), min(p0[1], p1[1]), abs(p1[0] - p0[0]), abs(p1[1] - p0[1])), prims, 'relations'))
        d0 = min(BADGE_AT, l2 / 2)
        at = lambda dist: (_round(p0[0] + d[0] * dist + sx), _round(p0[1] + d[1] * dist + sy))
        candidates = [at(dist) for k in range(4) for dist in (d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k) if 0 < dist < l2]

        def clear(c: tuple[float, float]) -> bool:
            if any(math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2 for o in badges):
                return False
            return not any(math.hypot(c[0] - min(max(c[0], r[0]), r[0] + r[2]), c[1] - min(max(c[1], r[1]), r[1] + r[3])) < BADGE_R + 2 for r in boxes.values())
        spot = next((c for c in candidates if clear(c)), at(d0))
        badges.append(spot)
        bx, by = _round(spot[0] - BADGE_R), _round(spot[1] - BADGE_R)
        badge_items.append(kit.item('view', kit.bounds(bx, by, 2 * BADGE_R, 2 * BADGE_R),
                                    [kit.oval(bx, by, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', INK, 1.5),
                                     kit.label(str(link['number']), spot[0], _round(spot[1] + 4), SMALL, {'font-weight': 600, 'text-anchor': 'middle'})]))
    text = caption(len(result['records']), len(result['links']), result['rounds'])
    wide = kit.estimate(text, 13) + 16
    sy0 = cols_bottom + 24
    out.append(kit.item('view', kit.bounds(left, sy0, wide, 28), [kit.rounded(left, sy0, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, sy0 + 19, 13, {'font-weight': 600})]))
    y = sy0 + 28 + 20
    for link in result['links']:
        if not link['why']:
            continue
        lines = kit.wrap(link['why'], total_w - LIST_INDENT, LIST_SIZE)
        height = LIST_LINE * len(lines)
        out.append(kit.item('view', kit.bounds(left, y, total_w, height),
                            [kit.label('%d.' % link['number'], left, y + 13, LIST_SIZE, {'font-weight': 600}),
                             *[kit.label(ln, left + LIST_INDENT, y + 13 + LIST_LINE * i, LIST_SIZE) for i, ln in enumerate(lines)]]))
        y += height + LIST_GAP
    return column_items + link_items + card_items + badge_items + out + kit.note_items(view, document, right + 24, cols_top), None
