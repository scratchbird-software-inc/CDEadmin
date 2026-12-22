##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Control-to-evidence maps, ``cte.map@1`` (``rendering-control-evidence.md``, ``cteMap`` in ``graph-profiles.ts``, the checks in ``profiles/src/cte.ts``, the rules in ``CTE-RULES.md``).

A header band (map name, scope, note), two columns of cards (controls left, evidence right) with a numbered straight line for each mapping, the caption and the numbered list of the
mappings, and the notes at the right. It records what the author wrote: it never certifies a control, never judges evidence and never reads a mapping as an equivalence. Every number
is a fixed constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_support import clean_text, move_prim, round2, sized_note, squash_text, widest_word, wrap_text

REVIEWS = ('draft', 'in review', 'reviewed', 'rejected')
DOT = {'draft': '#64748b', 'in review': '#d97706', 'reviewed': '#16a34a', 'rejected': '#dc2626'}
PAD, STRIPE, CARD_MIN, GAP_X, GAP_Y, MIN_H, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, HEAD = 10.0, 5.0, 260.0, 150.0, 16.0, 48.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 24.0
CHIP_H, CHIP_GAP, BADGE_R, BADGE_AT, BADGE_STEP, HEAD_LEN, HEAD_HALF, LINK_STEP = 20.0, 6.0, 9.0, 24.0, 20.0, 10.0, 4.0, 8.0
LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE, NAME, NAME_LINE, BAND_PAD, BAND_GAP = 17.0, 6.0, 28.0, 13.0, 16.0, 20.0, 8.0, 16.0
INK, SLATE, LINE_COLOUR, BLUE = '#1e293b', '#64748b', '#94a3b8', '#1d4ed8'


def _issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    out: dict[str, Any] = {'code': code, 'severity': 'error' if flags.get('error') else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def analyse(inputs: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]], name: Any, known: Sequence[str] = ()) -> dict[str, Any]:
    """``computeCte``. Each input has ``key``, ``title`` and the texts ``kind``, ``id``, ``version``, ``scope``, ``owner``, ``review``, ``date``, ``source``, ``note``;
    each link has ``key`` (or None), ``from``, ``to`` and ``coverage``. ``known`` holds the keys of every element of the view."""
    issues: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    counts = {w: 0 for w in REVIEWS}
    if not clean_text(name):
        issues.append(_issue('DDN-CTE-MAP', 'No map name is written (cte_map)', None, incomplete=True))
    for node in inputs:
        kind = clean_text(node.get('kind'))
        item = {'key': node['key'], 'title': clean_text(node.get('title')), 'id': clean_text(node.get('id')), 'version': clean_text(node.get('version')),
                'owner': clean_text(node.get('owner')), 'note': clean_text(node.get('note'))}
        if kind == 'evidence':
            evidence.append({**item, 'date': clean_text(node.get('date')), 'source': clean_text(node.get('source'))})
            continue
        if kind and kind != 'control':
            issues.append(_issue('DDN-CTE-KIND', 'The kind of an object must be control or evidence', node['key'], error=True))
        review = clean_text(node.get('review'))
        ok = review in REVIEWS
        if review and not ok:
            issues.append(_issue('DDN-CTE-REVIEW', 'The review word "%s" is not one of draft, in review, reviewed, rejected' % review, node['key'], error=True))
        if ok:
            counts[review] += 1
        controls.append({**item, 'scope': clean_text(node.get('scope')), 'review': review, 'known': ok})
    for items, what in ((controls, 'controls'), (evidence, 'evidence items')):
        seen: set[str] = set()
        for x in items:
            same = squash_text(x['id'])
            if not same:
                continue
            if same in seen:
                issues.append(_issue('DDN-CTE-DUPLICATE', 'Two %s have the same id: %s' % (what, x['id']), x['key']))
            else:
                seen.add(same)
    is_control = {c['key'] for c in controls}
    is_evidence = {e['key'] for e in evidence}
    seen_pair: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for link in links:
        at = link.get('key') or link['from']
        a, z = link['from'], link['to']
        mine = a in is_control or a in is_evidence
        yours = z in is_control or z in is_evidence
        if not mine or not yours:
            if a in known and z in known:
                issues.append(_issue('DDN-CTE-LINK', 'A mapping must join a control to an evidence item: this mapping is not drawn and not counted', at, error=True))
            continue
        if a == z:
            issues.append(_issue('DDN-CTE-LINK', 'An element cannot be mapped to itself: this mapping is not drawn and not counted', at, error=True))
            continue
        if a not in is_control or z not in is_evidence:
            issues.append(_issue('DDN-CTE-LINK', 'A mapping must go from a control to an evidence item: this mapping is not drawn and not counted', at, error=True))
            continue
        if (a, z) in seen_pair:
            issues.append(_issue('DDN-CTE-DUPLICATE', 'This mapping is written twice; it is drawn and counted once', at))
            continue
        seen_pair.add((a, z))
        kept.append({'key': link.get('key') or a + '\u0000' + z, 'from': a, 'to': z, 'number': len(kept) + 1, 'coverage': clean_text(link.get('coverage'))})
    mapped = {lk['from'] for lk in kept}
    used = {lk['to'] for lk in kept}
    for c in controls:
        if c['key'] not in mapped:
            issues.append(_issue('DDN-CTE-UNMAPPED', 'Control without evidence: no evidence item is mapped to this control', c['key']))
            if c['review'] == 'reviewed':
                issues.append(_issue('DDN-CTE-REVIEWED', 'Reviewed without evidence: this control has the review word reviewed and no evidence item', c['key']))
    for e in evidence:
        if e['key'] not in used:
            issues.append(_issue('DDN-CTE-UNUSED', 'This evidence item is mapped to no control', e['key']))
    if not controls:
        issues.append(_issue('DDN-CTE-EMPTY', 'No control is written', None))
    return {'controls': controls, 'evidence': evidence, 'links': kept, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``cteCaption``: zero review counts and the review part when no control has a review word are left out; singular for one."""
    c, e, m = len(result['controls']), len(result['evidence']), len(result['links'])
    parts = ['%d %s' % (result['counts'][w], w) for w in ('reviewed', 'in review', 'draft', 'rejected') if result['counts'][w]]
    return '%d %s, %d %s, %d %s%s' % (c, 'control' if c == 1 else 'controls', e, 'evidence item' if e == 1 else 'evidence items', m, 'mapping' if m == 1 else 'mappings',
                                      '; ' + ', '.join(parts) if parts else '')


def name_of(item: Mapping[str, Any]) -> str:
    """``cteName``: the id when one is written, else the title."""
    return item['id'] or item['title']


def _bold(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _whole(text: str, size: float) -> int:
    return math.ceil(s.estimate(text, size))


def _to_segment(c: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(c[0] - a[0] - t * dx, c[1] - a[1] - t * dy)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    ends = [(r, by_key.get(r.endpoints[0]) if len(r.endpoints) >= 2 else None, by_key.get(r.endpoints[1]) if len(r.endpoints) >= 2 else None) for r in relations]
    ends = [e for e in ends if e[1] is not None and e[2] is not None]
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_cte')
        inputs.append({'key': o.id, 'title': s.text_of(o.props.get('title')) or s.text_of(o.props.get('name')), **{n: x.get(n) for n in ('kind', 'id', 'version', 'scope', 'owner', 'review', 'date', 'source', 'note')}})
    # the drawing reads every relation between two objects; the checks read the sysml.trace relations between any two selected elements (semantic.ts)
    drawn_links = [{'key': r.id, 'from': a.id, 'to': z.id, 'coverage': s.metadata(r, 'x_cte').get('coverage')} for r, a, z in ends]
    known = [e.id for e in elements]
    check_links = [{'key': r.id, 'from': r.endpoints[0], 'to': r.endpoints[1], 'coverage': s.metadata(r, 'x_cte').get('coverage')}
                   for r in relations if r.role == 'sysml.trace' and len(r.endpoints) >= 2 and r.endpoints[0] in known and r.endpoints[1] in known]
    checked = analyse(inputs, check_links, opts.get('cte_map'), known)
    for issue in checked['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    result = analyse(inputs, drawn_links, opts.get('cte_map'))
    map_name, scope, note = s.text_of(opts.get('cte_map')), s.text_of(opts.get('cte_scope')), s.text_of(opts.get('cte_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    left, top = 32.0, 64.0

    def fields(x: Mapping[str, Any]) -> list[str]:
        pairs = (('Version', x['version']), ('Scope', x.get('scope', '')), ('Date', x.get('date', '')), ('Source', x.get('source', '')), ('Owner', x['owner']), ('Note', x['note']))
        return ['%s: %s' % (label, v) for label, v in pairs if v]

    def heading(x: Mapping[str, Any]) -> str:
        return ' '.join(p for p in (x['id'], x['title']) if p) or '-'

    def chip_w(word: str) -> int:
        return _whole(word, SMALL) + 26

    specs = [{'item': c, 'head': heading(c), 'lines': fields(c), 'chip': c['review']} for c in result['controls']]
    specs += [{'item': e, 'head': heading(e), 'lines': fields(e), 'chip': ''} for e in result['evidence']]
    need = max([widest_word('Controls', TITLE), widest_word('Evidence', TITLE),
                *[w + 2 * PAD + STRIPE for sp in specs for w in (widest_word(sp['head'], TITLE), *[widest_word(ln, TEXT) for ln in sp['lines']], chip_w(sp['chip']) if sp['chip'] else 0)]])
    card_w = max(CARD_MIN, float(need))
    text_w = card_w - 2 * PAD - STRIPE
    total_w = 2 * card_w + GAP_X
    xs = [left, left + card_w + GAP_X]
    info: dict[str, dict[str, Any]] = {}
    for sp in specs:
        head_lines = wrap_text(sp['head'], text_w, TITLE)
        field_lines = [ln for t in sp['lines'] for ln in wrap_text(t, text_w, TEXT)]
        height = max(MIN_H, PAD + TITLE_LINE * len(head_lines) + (4 + LINE * len(field_lines) if field_lines else 0) + (CHIP_GAP + CHIP_H if sp['chip'] else 0) + PAD)
        info[sp['item']['key']] = {**sp, 'head_lines': head_lines, 'field_lines': field_lines, 'height': height}
    band_w = max(total_w, widest_word(map_name, NAME) + 2 * PAD, widest_word('Scope: ' + scope if scope else '', TITLE) + 2 * PAD, widest_word(note, SMALL) + 2 * PAD)
    band_text = band_w - 2 * PAD
    name_lines = wrap_text(map_name, band_text, NAME) if map_name else []
    scope_lines = wrap_text('Scope: ' + scope, band_text, TITLE) if scope else []
    note_lines = wrap_text(note, band_text, SMALL) if note else []
    out: list[dict[str, Any]] = []
    cols_top = top
    if name_lines or scope_lines or note_lines:
        parts = [h for h in (NAME_LINE * len(name_lines), TITLE_LINE * len(scope_lines), SMALL_LINE * len(note_lines)) if h > 0]
        height = BAND_PAD + sum(parts) + 4 * (len(parts) - 1) + BAND_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + BAND_PAD
        for j, ln in enumerate(name_lines):
            prims.append(_bold(ln, left + PAD, by + NAME + NAME_LINE * j, NAME, **{'font-weight': 700}))
        by += NAME_LINE * len(name_lines) + 4 if name_lines else 0
        for j, ln in enumerate(scope_lines):
            prims.append(_bold(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        by += TITLE_LINE * len(scope_lines) + 4 if scope_lines else 0
        for j, ln in enumerate(note_lines):
            prims.append(_bold(ln, left + PAD, by + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        out.append(s.item('view', (left, top, band_w, height), prims))
        cols_top = top + height + BAND_GAP
    boxes: dict[str, tuple[float, float, float, float]] = {}
    cols_bottom = cols_top + HEAD
    for c, (name, lst) in enumerate((('Controls', result['controls']), ('Evidence', result['evidence']))):
        out.append(s.item('view', (xs[c], cols_top, card_w, HEAD), [_bold(name, xs[c], cols_top + 16, TITLE, **{'font-weight': 700})]))
        y = cols_top + HEAD
        for it in lst:
            h = info[it['key']]['height']
            boxes[it['key']] = (xs[c], y, card_w, h)
            y += h + GAP_Y
        cols_bottom = max(cols_bottom, y - GAP_Y if lst else cols_top + HEAD)
    card_out: list[dict[str, Any]] = []
    for lst, stripe in ((result['controls'], '#3b82f6'), (result['evidence'], '#10b981')):
        for it in lst:
            card, b = info[it['key']], boxes[it['key']]
            if it['key'] not in by_key:
                continue
            tx = b[0] + PAD + STRIPE
            prims = [s.rounded(*b, '#ffffff', SLATE, 8, 1.5), s.box(b[0] + 1, b[1] + 8, STRIPE, b[3] - 16, stripe, 'none', 0)]
            c = b[1] + PAD
            for i, ln in enumerate(card['head_lines']):
                prims.append(_bold(ln, tx, c + TITLE + TITLE_LINE * i, TITLE, **{'font-weight': 700}))
            c += TITLE_LINE * len(card['head_lines'])
            if card['field_lines']:
                for i, ln in enumerate(card['field_lines']):
                    prims.append(_bold(ln, tx, c + 4 + TEXT + LINE * i, TEXT))
                c += 4 + LINE * len(card['field_lines'])
            if card['chip']:
                colour = DOT.get(card['chip'], LINE_COLOUR)
                cx, cy, cw = tx, c + CHIP_GAP, chip_w(card['chip'])
                prims += [s.rounded(cx, cy, cw, CHIP_H, '#ffffff', colour, 10, 1.5), s.oval(cx + 6, cy + 6, 8, 8, colour, colour, 1),
                          _bold(card['chip'], cx + 18, cy + 14, SMALL, **{'font-weight': 700})]
            card_out.append(s.item(it['key'], b, prims))
    link_out: list[dict[str, Any]] = []
    badge_out: list[dict[str, Any]] = []
    badges: list[tuple[float, float]] = []
    drawn: set[tuple[str, str]] = set()
    by_pair = {(lk['from'], lk['to']): lk for lk in result['links']}
    totals_from: dict[str, int] = {}
    totals_to: dict[str, int] = {}
    for lk in result['links']:
        totals_from[lk['from']] = totals_from.get(lk['from'], 0) + 1
        totals_to[lk['to']] = totals_to.get(lk['to'], 0) + 1
    seen_from: dict[str, int] = {}
    seen_to: dict[str, int] = {}

    def spread(b: tuple[float, float, float, float], n: int, i: int) -> float:
        return round2(b[1] + b[3] / 2 + (i - (n - 1) / 2) * (min(LINK_STEP, math.floor((b[3] - 16) / (n - 1))) if n > 1 else 0))

    placed: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {}
    for lk in result['links']:
        a, z = boxes[lk['from']], boxes[lk['to']]
        i, j = seen_from.get(lk['from'], 0), seen_to.get(lk['to'], 0)
        seen_from[lk['from']], seen_to[lk['to']] = i + 1, j + 1
        placed[lk['key']] = ((a[0] + a[2], spread(a, totals_from[lk['from']], i)), (z[0], spread(z, totals_to[lk['to']], j)))
    for edge, a_rec, z_rec in ends:
        pair = (a_rec.id, z_rec.id)
        link = by_pair.get(pair)
        if link is None or pair in drawn:
            continue
        drawn.add(pair)
        p0, p1 = placed[link['key']]
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
        base = (p1[0] - HEAD_LEN * d[0], p1[1] - HEAD_LEN * d[1])
        prims = [s.line(p0, p1, SLATE, 1.5), s.polygon([p1, (round2(base[0] - HEAD_HALF * d[1]), round2(base[1] + HEAD_HALF * d[0])),
                                                       (round2(base[0] + HEAD_HALF * d[1]), round2(base[1] - HEAD_HALF * d[0]))], SLATE, SLATE, 1)]
        link_out.append(s.item(edge.id, (min(p0[0], p1[0]), min(p0[1], p1[1]), abs(p1[0] - p0[0]), abs(p1[1] - p0[1])), prims, 'relations'))
        d0 = min(BADGE_AT, length / 2)
        dists: list[float] = []
        k = 0
        while d0 + BADGE_STEP * k <= length - d0 - BADGE_STEP * k + 1e-9:
            dists += [d0 + BADGE_STEP * k, length - d0 - BADGE_STEP * k]
            k += 1
        at0 = (round2(p0[0] + d[0] * d0), round2(p0[1] + d[1] * d0))
        at = at0
        for dist in dists:
            if not 0 < dist < length:
                continue
            cand = (round2(p0[0] + d[0] * dist), round2(p0[1] + d[1] * dist))
            if any(math.hypot(o[0] - cand[0], o[1] - cand[1]) < 2 * BADGE_R + 2 for o in badges):
                continue
            if any(math.hypot(cand[0] - min(max(cand[0], r[0]), r[0] + r[2]), cand[1] - min(max(cand[1], r[1]), r[1] + r[3])) < BADGE_R + 2 for r in boxes.values()):
                continue
            if any(key != link['key'] and _to_segment(cand, q[0], q[1]) < BADGE_R + 2 for key, q in placed.items()):
                continue
            at = cand
            break
        badges.append(at)
        bx, by_ = round2(at[0] - BADGE_R), round2(at[1] - BADGE_R)
        badge_out.append(s.item('view', (bx, by_, 2 * BADGE_R, 2 * BADGE_R),
                                [s.oval(bx, by_, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', INK, 1.5),
                                 _bold(str(link['number']), at[0], round2(at[1] + 4), SMALL, **{'font-weight': 600, 'text-anchor': 'middle'})]))
    cap = caption(result)
    strip_w = s.estimate(cap, 13) + 16
    strip_y = cols_bottom + 24
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _bold(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    texts = []
    for lk in result['links']:
        text = '%s evidenced by %s' % (name_of(info[lk['from']]['item']), name_of(info[lk['to']]['item'])) + (' (%s)' % lk['coverage'] if lk['coverage'] else '')
        texts.append((lk, text))
    list_w = max([total_w, *[LIST_INDENT + widest_word(t, LIST_SIZE) for _, t in texts]])
    ly = strip_y + 28.0 + 20
    for lk, text in texts:
        lines = wrap_text(text, list_w - LIST_INDENT, LIST_SIZE)
        out.append(s.item('view', (left, ly, list_w, LIST_LINE * len(lines)),
                          [_bold('%d.' % lk['number'], left, ly + 13, LIST_SIZE, **{'font-weight': 600}), *[_bold(ln, left + LIST_INDENT, ly + 13 + LIST_LINE * i, LIST_SIZE) for i, ln in enumerate(lines)]]))
        ly += LIST_LINE * len(lines) + LIST_GAP
    note_y = cols_top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, total_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return [*card_out, *link_out, *badge_out, *out], None
