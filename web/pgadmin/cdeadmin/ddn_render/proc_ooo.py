##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""1-2-4-All records, ``ooo.record@1`` (``rendering-one-two-four-all.md``, ``oooRecord`` in ``graph-profiles.ts``, the stages, links and checks in ``profiles/src/ooo.ts``,
the rules in ``OOO-RULES.md``).

A header band holds the prompt and the minutes; under it four stage columns stand in the fixed order solo, pairs, fours, all, each holding the entries (cards) of its stage.
The links are straight, with a number badge, and are listed by number under the caption. A stage with an unknown or repeated word and the entries in no stage stand in dashed
extra columns after the four. Nothing here ranks an entry or says that a stage was completed."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

STAGES = ('solo', 'pairs', 'fours', 'all')
KIND = 'stage'
STRIPES = ('#3b82f6', '#f59e0b', '#8b5cf6', '#10b981')
INK, SLATE, LINE, BLUE = '#1e293b', '#64748b', '#94a3b8', '#1d4ed8'

COL_GAP, COL_PAD, CARD_MIN, PAD, STRIPE, GAP_Y, MIN_H, MIN_COL = 16.0, 12.0, 184.0, 10.0, 5.0, 40.0, 56.0, 120.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, NAME, NAME_LINE = 13.0, 17.0, 11.0, 14.0, 14.0, 17.0
BADGE_R, BADGE_AT, BADGE_STEP, HEAD, HEAD_HALF, SHIFT = 9.0, 24.0, 20.0, 10.0, 4.0, 6.0
LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE, PROMPT, PROMPT_LINE, BAND_PAD, BAND_GAP = 17.0, 6.0, 28.0, 13.0, 16.0, 20.0, 8.0, 16.0


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def stage_name(stage: str) -> str:
    return stage[:1].upper() + stage[1:]


def _issue(code: str, message: str, key: str | None = None, incomplete: bool = False, error: bool = False) -> dict[str, Any]:
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key if key else 'view', **({'incomplete': True} if incomplete else {})}


def analyse(stages: Sequence[Mapping[str, Any]], inputs: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]], prompt: Any,
            known: Sequence[str] | set = ()) -> dict[str, Any]:
    """``computeOoo``: the columns, the entries, the numbered links and the diagnostics. Stages have ``key``, ``title``, ``kind``, ``stage``, ``note``, ``members``;
    entries ``key``, ``title``, ``who``, ``note``; links ``from``, ``to`` and an optional ``key``."""
    issues: list[dict[str, Any]] = []
    keys = [n['key'] for n in inputs]
    key_set = set(keys)
    fixed: dict[str, dict[str, Any]] = {}
    extras: list[dict[str, Any]] = []
    taken: set[str] = set()
    for stage in stages:
        kind = stage.get('kind')
        kind = kind.strip() if isinstance(kind, str) else kind
        if kind is not None and kind != '' and kind != KIND:
            issues.append(_issue('DDN-OOO-KIND', 'The kind of a stage must be stage', stage['key'], error=True))
        mine: list[str] = []
        for member in stage['members']:
            if member not in key_set or member in taken:
                continue
            taken.add(member)
            mine.append(member)
        word = clean(stage.get('stage'))
        known_word = word if word in STAGES else None
        if not known_word:
            if word:
                issues.append(_issue('DDN-OOO-STAGE', 'The stage word "%s" is not solo, pairs, fours or all: this stage is drawn after the four' % word, stage['key'], error=True))
            else:
                issues.append(_issue('DDN-OOO-STAGE', 'This stage has no x_ooo.stage: write solo, pairs, fours or all; it is drawn after the four', stage['key'], incomplete=True))
            extras.append({'input': stage, 'role': 'unknown', 'stage': None, 'entries': mine})
            continue
        if known_word in fixed:
            issues.append(_issue('DDN-OOO-STAGE', 'The stage %s is written twice: the second one is drawn after the four' % known_word, stage['key'], error=True))
            extras.append({'input': stage, 'role': 'repeat', 'stage': known_word, 'entries': mine})
            continue
        fixed[known_word] = {'input': stage, 'entries': mine}
    columns: list[dict[str, Any]] = []
    for word in STAGES:
        found = fixed.get(word)
        columns.append({'stage': word, 'key': found['input']['key'] if found else None, 'title': found['input']['title'] if found else '',
                        'note': clean(found['input'].get('note')) if found else '', 'role': 'fixed', 'written': bool(found), 'entries': found['entries'] if found else []})
    for extra in extras:
        columns.append({'stage': extra['stage'], 'key': extra['input']['key'], 'title': extra['input']['title'], 'note': clean(extra['input'].get('note')),
                        'role': extra['role'], 'written': True, 'entries': extra['entries']})
    loose = [k for k in keys if k not in taken]
    if loose:
        columns.append({'stage': None, 'key': None, 'title': '', 'note': '', 'role': 'loose', 'written': True, 'entries': loose})
    holder: dict[str, int] = {}
    for index, column in enumerate(columns):
        for k in column['entries']:
            holder[k] = index
    entries: list[dict[str, Any]] = []
    for index, n in enumerate(inputs):
        column = holder.get(n['key'], len(columns) - 1)
        stage = columns[column]['stage']
        entries.append({'key': n['key'], 'title': n['title'], 'who': clean(n.get('who')), 'note': clean(n.get('note')), 'column': column,
                        'rank': STAGES.index(stage) if stage else None, 'index': index})
    for n in inputs:
        if n['key'] not in taken:
            issues.append(_issue('DDN-OOO-STAGE', 'This entry is in no stage: put it inside one; it is drawn in a column marked No stage', n['key'], error=True))
    rank_of = {e['key']: e['rank'] for e in entries}
    seen: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for link in links:
        at = link.get('key') or link['from']
        if link['from'] not in key_set or link['to'] not in key_set:
            if link['from'] in known and link['to'] in known:
                issues.append(_issue('DDN-OOO-LINK', 'A link must join two entries: this link is not drawn and not counted', at, error=True))
            continue
        if link['from'] == link['to']:
            issues.append(_issue('DDN-OOO-SELF', 'An entry cannot feed itself: this link is not drawn and not counted', at, error=True))
            continue
        pair = (link['from'], link['to'])
        if pair in seen:
            issues.append(_issue('DDN-OOO-DUPLICATE', 'This link is written twice; it is drawn and counted once', at))
            continue
        seen.add(pair)
        a, z = rank_of.get(link['from']), rank_of.get(link['to'])
        if a is not None and z is not None and a >= z:
            issues.append(_issue('DDN-OOO-LINK', 'A link must go from an earlier stage to a later one: this one goes to the same stage or back', at, error=True))
        kept.append({'key': link.get('key') or link['from'] + '\u0000' + link['to'], 'from': link['from'], 'to': link['to'], 'number': len(kept) + 1})
    fed = {l['to'] for l in kept}
    for e in entries:
        if e['rank'] is not None and e['rank'] > 0 and e['key'] not in fed:
            issues.append(_issue('DDN-OOO-ORPHAN', 'Output with no recorded input: no link comes into this entry', e['key']))
    if not inputs:
        issues.append(_issue('DDN-OOO-EMPTY', 'No entry is written'))
    if not clean(prompt):
        issues.append(_issue('DDN-OOO-PROMPT', 'No prompt is written', incomplete=True))
    return {'columns': columns, 'entries': entries, 'links': kept, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``oooCaption``: "3 solo notes, 2 pairs, 1 fours, 1 shared (2 links)"."""
    def count(word: str) -> int:
        return sum(1 for e in result['entries'] if e['rank'] == STAGES.index(word))
    k = len(result['links'])
    return '%d solo notes, %d pairs, %d fours, %d shared (%d %s)' % (count('solo'), count('pairs'), count('fours'), count('all'), k, 'link' if k == 1 else 'links')


def _widest(text: str, size: float) -> float:
    return float(max([0] + [math.ceil(kit.estimate(w, size)) for w in text.split()]))


def _round(v: float) -> float:
    return math.floor(v * 100 + 0.5) / 100


def _edge_point(b: tuple[float, float, float, float], toward: tuple[float, float]) -> tuple[float, float]:
    mx, my = b[0] + b[2] / 2, b[1] + b[3] / 2
    dx, dy = toward[0] - mx, toward[1] - my
    t = min(b[2] / 2 / abs(dx) if dx else math.inf, b[3] / 2 / abs(dy) if dy else math.inf)
    return _round(mx + dx * t), _round(my + dy * t)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    stages_in = [r for r in elements if r.role == 'container']
    notes_in = [r for r in elements if r.role == 'note']
    by_key = {o.id: o for o in objects}
    element_ids = {r.id for r in elements}
    link_ends: list[tuple[parse.Record, tuple[parse.Record, parse.Record] | None]] = []
    link_inputs: list[dict[str, Any]] = []
    for rel in relation_records:
        ok = len(rel.endpoints) >= 2 and rel.endpoints[0] in by_key and rel.endpoints[1] in by_key
        link_ends.append((rel, (by_key[rel.endpoints[0]], by_key[rel.endpoints[1]]) if ok else None))
        if len(rel.endpoints) >= 2 and rel.endpoints[0] in element_ids and rel.endpoints[1] in element_ids:
            link_inputs.append({'key': rel.id, 'from': rel.endpoints[0], 'to': rel.endpoints[1]})
    x_of = lambda r: kit.section(r.props, 'x_ooo')
    prompt_value = kit.option(view, 'prompt')
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': x_of(c).get('kind'), 'stage': x_of(c).get('stage'), 'note': x_of(c).get('note'), 'members': kit.member_ids(c)}
                      for c in stages_in],
                     [{'key': o.id, 'title': kit.title_of(o), 'who': x_of(o).get('who'), 'note': x_of(o).get('note')} for o in objects],
                     link_inputs, prompt_value, element_ids)
    diagnostics.extend(result['issues'])
    prompt, minutes = clean(prompt_value), clean(kit.option(view, 'minutes'))
    nodes_all = [r for r in elements]
    owner = (objects or stages_in or nodes_all or [None])[0]
    if owner is None:
        return None

    def wrap(text: str, limit: float, size: float) -> list[str]:
        return kit.wrap(text, limit, size)

    left, top = 32.0, 64.0
    columns, entries = result['columns'], result['entries']
    card_texts = [t for r in entries for t in ((r['title'], TITLE), (r['who'], SMALL), (r['note'], SMALL))]
    head_texts = [t for c in columns for t in ((c['title'] or (stage_name(c['stage']) if c['stage'] else ''), NAME), (c['note'], SMALL))]
    need = max([_widest(t, s) + 2 * PAD + STRIPE for t, s in card_texts] + [_widest(t, s) for t, s in head_texts] + [-math.inf])
    card_w = max(CARD_MIN, need)
    col_w = card_w + 2 * COL_PAD
    text_w = card_w - 2 * PAD - STRIPE
    n = len(columns)
    total_w = n * col_w + (n - 1) * COL_GAP
    right = left + total_w

    def col_x(i: int) -> float:
        return left + i * (col_w + COL_GAP)

    minutes_text = 'Minutes: ' + minutes if minutes else ''
    band_w = max(total_w, _widest(prompt, PROMPT) + 2 * PAD, _widest(minutes_text, TITLE) + 2 * PAD)
    band_text = band_w - 2 * PAD
    prompt_lines = wrap(prompt, band_text, PROMPT) if prompt else []
    minutes_lines = wrap(minutes_text, band_text, TITLE) if minutes else []
    out: list[dict[str, Any]] = []
    cols_top = top
    if prompt_lines or minutes_lines:
        height = BAND_PAD + (16 + PROMPT_LINE * len(prompt_lines) if prompt_lines else 0) + (4 + TITLE_LINE * len(minutes_lines) if minutes_lines else 0) + BAND_PAD
        prims = [kit.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        cy = top + BAND_PAD
        if prompt_lines:
            prims.append(kit.label('Prompt', left + PAD, cy + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75}))
            cy += 16
            for j, l in enumerate(prompt_lines):
                if l:
                    prims.append(kit.label(l, left + PAD, cy + PROMPT + PROMPT_LINE * j, PROMPT, {'font-weight': 700}))
            cy += PROMPT_LINE * len(prompt_lines)
        for j, l in enumerate(minutes_lines):
            prims.append(kit.label(l, left + PAD, cy + 4 + TITLE + TITLE_LINE * j, TITLE, None))
        out.append(kit.item('view', kit.bounds(left, top, band_w, height), prims))
        cols_top = top + height + BAND_GAP
    info: dict[str, dict[str, Any]] = {}
    for r in entries:
        entry = by_key.get(r['key'])
        if not entry:
            continue
        who_lines = wrap(r['who'], text_w, SMALL) if r['who'] else []
        title_lines = wrap(r['title'], text_w, TITLE)
        note_lines = wrap(r['note'], text_w, SMALL) if r['note'] else []
        height = max(MIN_H, PAD + SMALL_LINE * len(who_lines) + (2 if who_lines else 0) + TITLE_LINE * len(title_lines) + (4 + SMALL_LINE * len(note_lines) if note_lines else 0) + PAD)
        info[r['key']] = {'r': r, 'entry': entry, 'who': who_lines, 'title': title_lines, 'note': note_lines, 'height': height}
    heads: list[dict[str, Any]] = []
    for c in columns:
        lines: list[tuple[str, float, bool]] = []
        name = 'No stage' if c['role'] == 'loose' else (c['title'] or (stage_name(c['stage']) if c['stage'] else '-'))
        for l in wrap(name, card_w, NAME):
            lines.append((l, NAME, False))
        if c['note']:
            for l in wrap(c['note'], card_w, SMALL):
                lines.append((l, SMALL, True))
        heads.append({'lines': lines, 'height': sum(NAME_LINE if s == NAME else SMALL_LINE for _t, s, _i in lines)})
    col_inner = []
    for i, c in enumerate(columns):
        stacked = 0.0
        for j, k in enumerate([k for k in c['entries'] if k in info]):
            stacked += (GAP_Y if j else 0) + info[k]['height']
        col_inner.append(12 + heads[i]['height'] + 8 + stacked + 12)
    col_h = max([MIN_COL] + col_inner)
    boxes: dict[str, tuple[float, float, float, float]] = {}
    col_out: list[dict[str, Any]] = []
    stage_by_key = {c.id: c for c in stages_in}
    for i, c in enumerate(columns):
        x = col_x(i)
        prims = [kit.rounded(x, cols_top, col_w, col_h, '#f1f5f9', LINE, 6, 1, None if c['role'] == 'fixed' and c['written'] else '6 4')]
        y = cols_top + 12
        for text, size, italic in heads[i]['lines']:
            step = NAME_LINE if size == NAME else SMALL_LINE
            extra: dict[str, Any] = {}
            if size == NAME:
                extra['font-weight'] = 600
            if italic:
                extra['font-style'] = 'italic'
            prims.append(kit.label(text, x + COL_PAD, y + size, size, extra))
            y += step
        y += 8
        for k in c['entries']:
            card = info.get(k)
            if not card:
                continue
            boxes[k] = (x + COL_PAD, y, card_w, card['height'])
            y += card['height'] + GAP_Y
        target = c['key'] if c['key'] and c['key'] in stage_by_key else 'view'
        col_out.append(kit.item(target, kit.bounds(x, cols_top, col_w, col_h), prims))
    cols_bottom = cols_top + col_h
    card_out: list[dict[str, Any]] = []
    for r in entries:
        card, b = info.get(r['key']), boxes.get(r['key'])
        if not card or not b:
            continue
        stripe = '#94a3b8' if r['rank'] is None else STRIPES[r['rank']]
        tx = b[0] + PAD + STRIPE
        prims = [kit.rounded(b[0], b[1], b[2], b[3], '#ffffff', SLATE, 8, 1.5), kit.box(b[0] + 1, b[1] + 8, STRIPE, b[3] - 16, stripe, 'none', 0)]
        c = b[1] + PAD
        for i, l in enumerate(card['who']):
            if l:
                prims.append(kit.label(l, tx, c + SMALL + SMALL_LINE * i, SMALL, {'font-weight': 600, 'opacity': 0.75}))
        c += SMALL_LINE * len(card['who']) + (2 if card['who'] else 0)
        for i, l in enumerate(card['title']):
            if l:
                prims.append(kit.label(l, tx, c + TITLE + TITLE_LINE * i, TITLE, {'font-weight': 600}))
        c += TITLE_LINE * len(card['title'])
        for i, l in enumerate(card['note']):
            prims.append(kit.label(l, tx, c + 4 + SMALL + SMALL_LINE * i, SMALL, {'opacity': 0.7}))
        card_out.append(kit.item(card['entry'].id, kit.bounds(*b), prims))
    # the links
    link_out: list[dict[str, Any]] = []
    badge_out: list[dict[str, Any]] = []
    drawn: set[str] = set()
    by_pair = {l['from'] + '\u0000' + l['to']: l for l in result['links']}
    badges: list[tuple[float, float]] = []
    for edge, pair in link_ends:
        a = boxes.get(pair[0].id) if pair else None
        z = boxes.get(pair[1].id) if pair else None
        if not a or not z or not pair:
            continue
        ident = pair[0].id + '\u0000' + pair[1].id
        link = by_pair.get(ident)
        if not link or ident in drawn:
            continue
        drawn.add(ident)
        ca, cz = (a[0] + a[2] / 2, a[1] + a[3] / 2), (z[0] + z[2] / 2, z[1] + z[3] / 2)
        ln = math.hypot(cz[0] - ca[0], cz[1] - ca[1])
        ux, uy = (cz[0] - ca[0]) / ln, (cz[1] - ca[1]) / ln
        opposite = (link['to'] + '\u0000' + link['from']) in by_pair
        sx, sy = (-SHIFT * uy, SHIFT * ux) if opposite else (0.0, 0.0)
        e0, e1 = _edge_point(a, cz), _edge_point(z, ca)
        p0 = (_round(e0[0] + sx), _round(e0[1] + sy))
        p1 = (_round(e1[0] + sx), _round(e1[1] + sy))
        l2 = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / l2, (p1[1] - p0[1]) / l2)
        base = (p1[0] - HEAD * d[0], p1[1] - HEAD * d[1])
        prims = [kit.line(p0, p1, SLATE, 1.5),
                 kit.polygon([p1, (_round(base[0] - HEAD_HALF * d[1]), _round(base[1] + HEAD_HALF * d[0])), (_round(base[0] + HEAD_HALF * d[1]), _round(base[1] - HEAD_HALF * d[0]))], SLATE, SLATE, 1)]
        link_out.append(kit.item(edge.id, kit.bounds(min(p0[0], p1[0]), min(p0[1], p1[1]), abs(p1[0] - p0[0]), abs(p1[1] - p0[1])), prims, 'relations'))
        d0 = min(BADGE_AT, l2 / 2)
        at0 = (_round(p0[0] + d[0] * d0 + sx), _round(p0[1] + d[1] * d0 + sy))
        candidates: list[tuple[float, float]] = []
        for k in range(4):
            for dist in (d0 + BADGE_STEP * k, l2 - d0 - BADGE_STEP * k):
                if 0 < dist < l2:
                    candidates.append((_round(p0[0] + d[0] * dist + sx), _round(p0[1] + d[1] * dist + sy)))

        def clear(c: tuple[float, float]) -> bool:
            if any(math.hypot(o[0] - c[0], o[1] - c[1]) < 2 * BADGE_R + 2 for o in badges):
                return False
            return not any(math.hypot(c[0] - min(max(c[0], r[0]), r[0] + r[2]), c[1] - min(max(c[1], r[1]), r[1] + r[3])) < BADGE_R + 2 for r in boxes.values())
        at = next((c for c in candidates if clear(c)), at0)
        badges.append(at)
        bx, by = _round(at[0] - BADGE_R), _round(at[1] - BADGE_R)
        badge_out.append(kit.item('view', kit.bounds(bx, by, 2 * BADGE_R, 2 * BADGE_R),
                                  [kit.oval(bx, by, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', INK, 1.5),
                                   kit.label(str(link['number']), at[0], _round(at[1] + 4), SMALL, {'font-weight': 600, 'text-anchor': 'middle'})]))
    # the caption, the numbered list and the notes
    text = caption(result)
    strip_w = kit.estimate(text, 13) + 16
    sy0 = cols_bottom + 24
    out.append(kit.item('view', kit.bounds(left, sy0, strip_w, 28),
                        [kit.rounded(left, sy0, strip_w, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left + 8, sy0 + 19, 13, {'font-weight': 600})]))
    y = sy0 + 28 + 20
    list_w = max([total_w] + [w for l in result['links'] if l['from'] in by_key and l['to'] in by_key
                              for w in (LIST_INDENT + _widest(kit.title_of(by_key[l['from']]), LIST_SIZE), LIST_INDENT + _widest(kit.title_of(by_key[l['to']]), LIST_SIZE))])
    for link in result['links']:
        a, z = by_key.get(link['from']), by_key.get(link['to'])
        if not a or not z:
            continue
        lines = wrap('%s to %s' % (kit.title_of(a), kit.title_of(z)), list_w - LIST_INDENT, LIST_SIZE)
        h = LIST_LINE * len(lines)
        out.append(kit.item('view', kit.bounds(left, y, list_w, h),
                            [kit.label('%d.' % link['number'], left, y + 13, LIST_SIZE, {'font-weight': 600})]
                            + [kit.label(l, left + LIST_INDENT, y + 13 + LIST_LINE * i, LIST_SIZE, None) for i, l in enumerate(lines)]))
        y += h + LIST_GAP
    items = col_out + link_out + card_out + badge_out + out + kit.note_items(view, document, max(right, left + band_w) + 24, cols_top)
    return items, None
