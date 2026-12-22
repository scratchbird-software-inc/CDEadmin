##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Threat models, ``tm.model@1`` (``rendering-threat-model.md``, ``tmModel`` in ``graph-profiles.ts``, the checks in ``profiles/src/tm.ts``, the rules in ``TM-RULES.md``).

A header band (checklist, scope, review), the assets as boxes where the author put them (an asset with no position stands in a row under the diagram), a dashed region for each
trust boundary, a straight arrow for each data flow with its label beside it and a bar for each boundary it crosses, a numbered badge for each threat on each target it names, the
table of every threat, the text that has no place in the picture and the caption. It records what the author wrote: nothing here finds a threat, claims coverage or scores a risk.
Every number is a fixed constant, the author's position or the label estimate (``relations.label_width``). It places the flows like the spaghetti diagram (``proc_spag``), whose
line-through-box helper and notes it uses."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit
from . import proc_shared_lii as s
from .proc_support import is_finite_number, line_through, make_issue, note_column, num_text, round2, widest_word, wrap_text

STATUSES = ('open', 'mitigated', 'accepted', 'transferred')
DOT = {'open': '#dc2626', 'mitigated': '#16a34a', 'accepted': '#d97706', 'transferred': '#2563eb'}
DEF_W, DEF_H, LEFT, TOP, BOX_PAD, NAME, NAME_LINE, TYPE, TYPE_LINE, ASSET_TOP = 140.0, 56.0, 32.0, 64.0, 8.0, 12.0, 15.0, 11.0, 14.0, 14.0
BPAD, BTITLE, BLINE, BTITLE_TOP, BGAP = 20.0, 13.0, 16.0, 12.0, 14.0
BADGE_R, BADGE_STEP, FLOW_OFFSET, HEAD, HALF, BAR = 9.0, 22.0, 20.0, 10.0, 4.0, 8.0
FL_LIMIT, FL_NAME, FL_LINE, FL_SMALL, FL_SMALL_LINE, FL_PAD_X, FL_PAD_Y, LABEL_GAP, FALLBACK_DROP, FALLBACK_GAP, ROW_START = 150.0, 12.0, 14.0, 11.0, 13.0, 4.0, 2.0, 10.0, 40.0, 24.0, 20.0
SMALL, SMALL_LINE, TXT, TXT_LINE, CELL_PAD, HEAD_H, ROW_MIN, BLOCK_GAP, BULLET, BAND_PAD, STATUS_DOT = 11.0, 14.0, 12.0, 15.0, 6.0, 28.0, 28.0, 16.0, 10.0, 12.0, 14.0
SLATE, LINE_COLOUR, PALE, BLUE, THREAT, BAR_COLOUR = '#64748b', '#94a3b8', '#cbd5e1', '#1d4ed8', '#dc2626', '#d97706'
HEADS = ('No.', 'Threat', 'Category', 'Target', 'Status', 'Mitigations', 'Evidence')
CAPS = (0, 220, 110, 130, 0, 200, 200)

Box = tuple[float, float, float, float]


def _text(value: Any) -> str:
    """``clean`` of ``tm.ts``: a string, trimmed; anything else is nothing."""
    return value.strip() if isinstance(value, str) else ''


def _same(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def items_of(value: Any) -> list[str]:
    """``tmItems``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def analyse(items_in: Sequence[Mapping[str, Any]], boundaries_in: Sequence[Mapping[str, Any]], flows_in: Sequence[Mapping[str, Any]], checklist: Any, known: Sequence[str] = ()) -> dict[str, Any]:
    """``computeTm``. An item (asset or threat) has ``key``, ``title``, ``kind``, ``type``, ``note``, ``category``, ``target``, ``status``, ``mitigations``, ``evidence``, ``members``;
    a boundary ``key``, ``title``, ``kind``, ``members``; a flow ``key``, ``from``, ``to``, ``kind``, ``name``, ``data``, ``protocol``; ``known`` holds the keys of every element of the view."""
    issues: list[dict[str, Any]] = []
    unread: list[dict[str, str]] = []
    known_set = set(known)

    def add(code: str, message: str, key: str | None = None, error: bool = False, incomplete: bool = False) -> None:
        issues.append(make_issue(code, message, key, error=error, incomplete=incomplete))

    if not _text(checklist):
        add('DDN-TM-CHECKLIST', 'No tm_checklist is written', None, False, True)
    assets_in: list[Mapping[str, Any]] = []
    threats_in: list[Mapping[str, Any]] = []
    boundaries: list[Mapping[str, Any]] = []
    for b in boundaries_in:
        k = _text(b.get('kind'))
        if k and k != 'boundary':
            add('DDN-TM-KIND', 'The kind of a container must be boundary', b['key'], True)
            unread.append({'title': _text(b.get('title')), 'why': 'kind ' + k})
        else:
            boundaries.append(b)
    for it in items_in:
        k = _text(it.get('kind'))
        if k == 'threat':
            threats_in.append(it)
        elif not k or k == 'asset':
            assets_in.append(it)
        else:
            add('DDN-TM-KIND', 'The kind of an object must be asset or threat', it['key'], True)
            unread.append({'title': _text(it.get('title')), 'why': 'kind ' + k})
    asset_keys = {a['key'] for a in assets_in}
    threat_keys = {t['key'] for t in threats_in}
    boundary_keys = {b['key'] for b in boundaries}
    flow_keys = {f['key'] for f in flows_in}
    flagged: set[str] = set()

    def flag(k: str, message: str) -> None:
        if k not in flagged:
            flagged.add(k)
            add('DDN-TM-NEST', message, k, True)

    holder: dict[str, str] = {}
    for b in boundaries:
        for m in b.get('members') or []:
            if m in threat_keys:
                flag(m, 'A threat cannot be inside a container: it is written outside and names its target')
            elif m in flow_keys:
                flag(m, 'A flow cannot be inside a container')
            elif (m in asset_keys or m in boundary_keys) and m not in holder:
                holder[m] = b['key']
    for it in items_in:
        if it.get('members'):
            flag(it['key'], 'Nothing can be inside an asset or a threat')

    def depth_of(key: str) -> int:
        seen: set[str] = set()
        d, at = 0, key
        while at is not None and at in boundary_keys:
            if at in seen:
                return 99
            seen.add(at)
            d += 1
            at = holder.get(at)
        return d

    def chain_of(key: str) -> list[str]:
        out: list[str] = []
        at = holder.get(key)
        while at is not None and at not in out:
            out.append(at)
            at = holder.get(at)
        return out

    for b in boundaries:
        d = depth_of(b['key'])
        if d > 2:
            flag(b['key'], 'Boundaries cannot hold each other' if d == 99 else 'A boundary can be inside one boundary but not inside two')
    title_of = {x['key']: _text(x.get('title')) for x in [*items_in, *boundaries]}
    assets = [{'key': a['key'], 'title': _text(a.get('title')), 'type': _text(a.get('type')), 'note': _text(a.get('note')), 'chain': chain_of(a['key'])} for a in assets_in]
    bounds = [{'key': b['key'], 'title': _text(b.get('title')), 'depth': min(depth_of(b['key']), 3), 'parent': holder.get(b['key']),
               'members': [m for m in (b.get('members') or []) if m in asset_keys or m in boundary_keys]} for b in boundaries]
    flows: list[dict[str, Any]] = []
    names: set[str] = set()
    chains = {a['key']: a['chain'] for a in assets}
    for f in flows_in:
        k = _text(f.get('kind'))
        ends = '%s to %s' % (title_of.get(f['from'], ''), title_of.get(f['to'], ''))
        if k and k != 'flow':
            add('DDN-TM-KIND', 'The kind of a connect must be flow', f['key'], True)
            unread.append({'title': ends, 'why': 'kind ' + k})
            continue
        if f['from'] not in asset_keys or f['to'] not in asset_keys:
            if f['from'] in known_set and f['to'] in known_set:
                add('DDN-TM-FLOW', 'A flow must join two assets: it is not drawn and not counted', f['key'], True)
                unread.append({'title': ends, 'why': 'an end is not an asset'})
            continue
        if f['from'] == f['to']:
            add('DDN-TM-FLOW', 'A flow cannot start and end at the same asset: it is not drawn and not counted', f['key'], True)
            unread.append({'title': ends, 'why': 'from an asset to itself'})
            continue
        name = _text(f.get('name'))
        ident = _same(name)
        if ident:
            if ident in names:
                add('DDN-TM-DUPLICATE', 'Two flows have the same name: ' + name, f['key'])
            else:
                names.add(ident)
        a, b = chains[f['from']], chains[f['to']]
        flows.append({'key': f['key'], 'from': f['from'], 'to': f['to'], 'name': name, 'data': _text(f.get('data')), 'protocol': _text(f.get('protocol')),
                      'crossings': [*[x for x in a if x not in b], *reversed([x for x in b if x not in a])]})
    titles: set[str] = set()
    for a in assets:
        ident = _same(a['title'])
        if ident:
            if ident in titles:
                add('DDN-TM-DUPLICATE', 'Two assets have the same title: ' + a['title'], a['key'])
            else:
                titles.add(ident)

    def lookup(text: str) -> str:
        return text.strip().lower()

    targets = [*[('asset', a['key'], lookup(a['title'])) for a in assets], *[('boundary', b['key'], lookup(b['title'])) for b in bounds], *[('flow', f['key'], lookup(f['name'])) for f in flows]]
    seen: set[str] = set()
    badges: dict[str, list[int]] = {}
    threats: list[dict[str, Any]] = []
    for i, t in enumerate(threats_in):
        target, status, mitigations, evidence, title = _text(t.get('target')), _text(t.get('status')), items_of(t.get('mitigations')), _text(t.get('evidence')), _text(t.get('title'))
        matches = [{'type': ty, 'key': k} for ty, k, ident in targets if ident and ident == lookup(target)] if target else []
        if not target:
            add('DDN-TM-TARGET', 'A threat needs a target: an asset, a boundary or a flow name', t['key'], True)
        elif not matches:
            add('DDN-TM-TARGET', 'The target "%s" matches no asset, boundary or flow name' % target, t['key'], True)
        elif len(matches) > 1:
            add('DDN-TM-TARGET', 'The target "%s" matches more than one thing: a badge is drawn on each' % target, t['key'])
        if not status:
            add('DDN-TM-STATUS', 'This threat has no status', t['key'], False, True)
        elif status not in STATUSES:
            add('DDN-TM-STATUS', 'The status "%s" is not one of open, mitigated, accepted, transferred' % status, t['key'], True)
        if status == 'mitigated' and not mitigations:
            add('DDN-TM-MITIGATION', 'A mitigated threat with no mitigations', t['key'])
        if status in ('mitigated', 'accepted') and not evidence:
            add('DDN-TM-EVIDENCE', 'A %s threat with no evidence' % status, t['key'])
        ident = _same(title)
        if ident:
            if ident in seen:
                add('DDN-TM-DUPLICATE', 'The threat is written twice: ' + title, t['key'])
            else:
                seen.add(ident)
        for m in matches:
            badges.setdefault(m['key'], []).append(i + 1)
        threats.append({'key': t['key'], 'number': i + 1, 'title': title, 'category': _text(t.get('category')), 'target': target, 'status': status, 'mitigations': mitigations,
                        'evidence': evidence, 'note': _text(t.get('note')), 'matches': matches})
    if not assets:
        add('DDN-TM-EMPTY', 'No asset is written')
    return {'assets': assets, 'boundaries': bounds, 'flows': flows, 'threats': threats, 'badges': badges, 'unread': unread, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``tmCaption``: "6 assets, 7 flows, 2 boundaries, 9 threats: 4 open, 3 mitigated, 1 accepted, 1 transferred"; a count of zero is left out."""
    def one(n: int, a: str, b: str) -> list[str]:
        return ['%d %s' % (n, a if n == 1 else b)] if n else []

    head = [*one(len(result['assets']), 'asset', 'assets'), *one(len(result['flows']), 'flow', 'flows'), *one(len(result['boundaries']), 'boundary', 'boundaries'),
            *one(len(result['threats']), 'threat', 'threats')]
    status = ['%d %s' % (n, st) for st in STATUSES for n in [sum(1 for t in result['threats'] if t['status'] == st)] if n]
    return (', '.join(head) if head else '0 assets') + (': ' + ', '.join(status) if status else '')


def _whole(text: str, size: float) -> int:
    return math.ceil(s.estimate(text, size))


def _union(boxes: Sequence[Box]) -> Box:
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    return (x0, y0, max(b[0] + b[2] for b in boxes) - x0, max(b[1] + b[3] for b in boxes) - y0)


def _title(record: parse.Record) -> str:
    """``titleOf``: the title when it is text, else the name, else the identifier."""
    title = record.props.get('title')
    if isinstance(title, str):
        return title
    name = record.props.get('name')
    return name if isinstance(name, str) else record.id


def _sign(v: float) -> float:
    return 1.0 if v > 0 else -1.0 if v < 0 else 0.0


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    in_view = {e.id for e in elements}
    objects = [e for e in elements if e.role == 'object']
    containers = [e for e in elements if e.role == 'container']
    notes = [e for e in elements if e.role == 'note']
    by_key = {e.id: e for e in elements}
    flow_records = [r for r in relations if r.role == 'assoc' and len(r.endpoints) >= 2 and r.endpoints[0] in in_view and r.endpoints[1] in in_view]
    inputs = [{'key': o.id, 'title': _title(o), 'members': kit.member_ids(o), **{n: s.metadata(o, 'x_tm').get(n) for n in ('kind', 'type', 'note', 'category', 'target', 'status', 'mitigations', 'evidence')}} for o in objects]
    boundary_inputs = [{'key': c.id, 'title': _title(c), 'kind': s.metadata(c, 'x_tm').get('kind'), 'members': kit.member_ids(c)} for c in containers]
    flow_inputs = [{'key': r.id, 'from': r.endpoints[0], 'to': r.endpoints[1], **{n: s.metadata(r, 'x_tm').get(n) for n in ('kind', 'name', 'data', 'protocol')}} for r in flow_records]
    result = analyse(inputs, boundary_inputs, flow_inputs, opts.get('tm_checklist'), [e.id for e in elements])
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    owner = objects[0] if objects else containers[0] if containers else elements[0] if elements else None
    if owner is None:
        return None
    left, top = LEFT, TOP
    appearance = {u['target']: u['props'] for u in view.uses}
    checklist, scope, review = _text(opts.get('tm_checklist')), _text(opts.get('tm_scope')), _text(opts.get('tm_review'))
    line_texts = [('Checklist: ' + checklist) if checklist else '', ('Scope: ' + scope) if scope else '', ('Review: ' + review) if review else '']
    assets, bounds_list, flows, threats = result['assets'], result['boundaries'], result['flows'], result['threats']
    badges = result['badges']
    # The diagram in plan coordinates: the drawn box of each asset, then the region of each boundary, then the row of what has no position.
    spec: dict[str, dict[str, Any]] = {}
    for a in assets:
        props = appearance.get(a['key'], {})
        at = props.get('position') if isinstance(props.get('position'), Mapping) else {}
        size = props.get('size') if isinstance(props.get('size'), Mapping) else {}
        placed = is_finite_number(at.get('x')) and is_finite_number(at.get('y'))
        spec[a['key']] = {'x': float(at['x']) if placed else 0.0, 'y': float(at['y']) if placed else 0.0, 'placed': placed,
                          'w': float(size['width']) if is_finite_number(size.get('width')) and size['width'] > 0 else DEF_W, 'h': float(size['height']) if is_finite_number(size.get('height')) and size['height'] > 0 else DEF_H}
    lines: dict[str, dict[str, Any]] = {}
    for a in assets:
        sp = spec[a['key']]
        w = max(sp['w'], max(widest_word(a['title'], NAME), widest_word(a['type'], TYPE)) + 2 * BOX_PAD)
        n, t = wrap_text(a['title'], w - 2 * BOX_PAD, NAME), wrap_text(a['type'], w - 2 * BOX_PAD, TYPE)
        lines[a['key']] = {'w': w, 'n': n, 't': t, 'h': max(sp['h'], ASSET_TOP + NAME_LINE * len(n) + ((2 + TYPE_LINE * len(t)) if t else 0) + BOX_PAD)}
    boxes: dict[str, Box] = {}
    rect: dict[str, Box] = {}
    for a in assets:
        sp, ln = spec[a['key']], lines[a['key']]
        if sp['placed']:
            boxes[a['key']] = (sp['x'] + sp['w'] / 2 - ln['w'] / 2, sp['y'] + sp['h'] / 2 - ln['h'] / 2, ln['w'], ln['h'])
    btitle: dict[str, list[str]] = {}
    building: set[str] = set()
    by_boundary = {b['key']: b for b in bounds_list}

    def region_of(k: str) -> Box | None:
        if k in rect:
            return rect[k]
        b = by_boundary.get(k)
        if b is None or k in building:
            return None
        building.add(k)
        parts = []
        for m in b['members']:
            r = boxes.get(m) or region_of(m)
            if r is not None:
                parts.append(r)
        building.discard(k)
        if not parts:
            return None
        u = _union(parts)
        width = max(u[2] + 2 * BPAD, widest_word(b['title'], BTITLE) + 2 * BOX_PAD)
        t = wrap_text(b['title'], width - 2 * BOX_PAD, BTITLE)
        height = BTITLE_TOP + BLINE * len(t)
        btitle[k] = t
        rect[k] = (u[0] - BPAD, u[1] - height - BGAP, width, u[3] + height + BGAP + BPAD)
        return rect[k]

    for b in bounds_list:
        region_of(b['key'])
    placed_all = [*boxes.values(), *rect.values()]
    base_left = min(b[0] for b in placed_all) if placed_all else 0.0
    base_bottom = max(b[1] + b[3] for b in placed_all) if placed_all else 0.0
    fx = base_left
    loose: list[str] = []
    loose_boundaries: list[str] = []
    for a in assets:
        if not spec[a['key']]['placed']:
            ln = lines[a['key']]
            inside = by_boundary[a['chain'][0]]['title'] if a['chain'] and a['chain'][0] in by_boundary else ''
            boxes[a['key']] = (fx, base_bottom + FALLBACK_DROP, ln['w'], ln['h'])
            fx += ln['w'] + FALLBACK_GAP
            loose.append('%s (written inside %s)' % (a['title'] or '-', inside) if inside else a['title'] or '-')
    for b in bounds_list:
        if b['key'] not in rect:
            w = max(DEF_W, widest_word(b['title'], BTITLE) + 2 * BOX_PAD)
            t = wrap_text(b['title'], w - 2 * BOX_PAD, BTITLE)
            h = max(DEF_H, BTITLE_TOP + BLINE * len(t) + BPAD)
            btitle[b['key']] = t
            rect[b['key']] = (fx, base_bottom + FALLBACK_DROP, w, h)
            fx += w + FALLBACK_GAP
            loose_boundaries.append(b['title'] or '-')
    ext: list[Box] = [*boxes.values(), *rect.values()]
    # The badges of every target: along the top edge, from the left of an asset and from the right of a boundary; a full row is followed by a row above it.
    badge_spots: dict[str, list[tuple[float, float]]] = {}

    def top_spots(r: Box, count: int, from_right: bool) -> list[tuple[float, float]]:
        cap = max(1, math.floor((r[2] - 4) / BADGE_STEP))
        return [((r[0] + r[2] - BADGE_R - 4 - BADGE_STEP * (i % cap)) if from_right else (r[0] + BADGE_R + 4 + BADGE_STEP * (i % cap)), r[1] - BADGE_STEP * (i // cap)) for i in range(count)]

    for a in assets:
        if a['key'] in badges:
            badge_spots[a['key']] = top_spots(boxes[a['key']], len(badges[a['key']]), False)
    for b in bounds_list:
        if b['key'] in badges:
            badge_spots[b['key']] = top_spots(rect[b['key']], len(badges[b['key']]), True)
    for spots in badge_spots.values():
        for cx, cy in spots:
            ext.append((cx - BADGE_R, cy - BADGE_R, 2 * BADGE_R, 2 * BADGE_R))
    # The flows: a straight arrow between the facing edges of the two boxes; flows between the same two assets (in either direction) are side by side, FLOW_OFFSET apart.
    order = {a['key']: i for i, a in enumerate(assets)}

    def pair_key(f: Mapping[str, Any]) -> str:
        return '/'.join(str(v) for v in sorted((order[f['from']], order[f['to']])))

    pairs: dict[str, list[str]] = {}
    for f in flows:
        pairs.setdefault(pair_key(f), []).append(f['key'])
    label_rows: dict[str, dict[str, Any]] = {}
    for f in flows:
        small = ' | '.join(x for x in (f['data'], f['protocol']) if x)
        rows = [*[{'text': t, 'size': FL_NAME, 'weight': 600, 'h': FL_LINE} for t in wrap_text(f['name'], FL_LIMIT, FL_NAME)], *[{'text': t, 'size': FL_SMALL, 'weight': 400, 'h': FL_SMALL_LINE} for t in wrap_text(small, FL_LIMIT, FL_SMALL)]]
        label_rows[f['key']] = {'rows': rows, 'w': max(_whole(r['text'], r['size']) for r in rows) + 2 * FL_PAD_X if rows else 0.0, 'h': sum(r['h'] for r in rows) + 2 * FL_PAD_Y if rows else 0.0}
    spacing = {k: FLOW_OFFSET if len(group) < 3 else max([FLOW_OFFSET, *[label_rows[g]['h'] + 2 * LABEL_GAP for g in group]]) for k, group in pairs.items()}
    draws: list[dict[str, Any]] = []
    same_place: list[str] = []
    asset_title = {a['key']: a['title'] for a in assets}
    asset_chain = {a['key']: a['chain'] for a in assets}
    for f in flows:
        ba, bb = boxes[f['from']], boxes[f['to']]
        a = (ba[0] + ba[2] / 2, ba[1] + ba[3] / 2)
        b = (bb[0] + bb[2] / 2, bb[1] + bb[3] / 2)
        group = pairs[pair_key(f)]
        k, m = group.index(f['key']), len(group)
        first = a if order[f['from']] < order[f['to']] else b
        second = b if first is a else a
        span = math.hypot(second[0] - first[0], second[1] - first[1])
        if span == 0:
            same_place.append('Flow %s joins two assets at the same position and is not drawn: %s to %s' % (f['name'] or '-', asset_title[f['from']] or '-', asset_title[f['to']] or '-'))
            continue
        off = (k - (m - 1) / 2) * spacing[pair_key(f)]
        nx, ny = -(second[1] - first[1]) / span, (second[0] - first[0]) / span
        p0 = (a[0] + nx * off, a[1] + ny * off)
        p1 = (b[0] + nx * off, b[1] + ny * off)
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
        grow = abs(off)

        def grown(r: Box) -> Box:
            return (r[0] - grow, r[1] - grow, r[2] + 2 * grow, r[3] + 2 * grow)

        leave = line_through(p0, d, ba) or line_through(p0, d, grown(ba))
        enter = line_through(p0, d, bb) or line_through(p0, d, grown(bb))
        t0 = max(0.0, leave[1]) if leave else 0.0
        t1 = min(length, enter[0]) if enter else length
        if t1 - t0 < 2 * HEAD:
            t0, t1 = 0.0, length

        def at(t: float, p0: tuple[float, float] = p0, d: tuple[float, float] = d) -> tuple[float, float]:
            return (p0[0] + d[0] * t, p0[1] + d[1] * t)

        start, tip, base = at(t0), at(t1), at(t1 - HEAD)
        span_len = t1 - t0
        mid = at((t0 + t1) / 2)
        lr = label_rows[f['key']]
        label = None
        if lr['rows']:
            w, h = lr['w'], lr['h']
            acc = 0.0
            ux, uy = d[1], -d[0]
            if uy > 1e-9 or (abs(uy) <= 1e-9 and ux < 0):
                ux, uy = -ux, -uy
            side = 1.0 if off == 0 else _sign(off * (nx * ux + ny * uy))
            away = abs(ux) * w / 2 + abs(uy) * h / 2 + LABEL_GAP
            cx, cy = mid[0] + side * ux * away, mid[1] + side * uy * away
            rows = []
            for r in lr['rows']:
                acc += r['h']
                rows.append({'text': r['text'], 'size': r['size'], 'weight': r['weight'], 'dy': acc - r['h'] + FL_PAD_Y + r['size']})
            label = {'box': (cx - w / 2, cy - h / 2, w, h), 'lines': rows}
            ext.append(label['box'])
        bars: list[tuple[float, float]] = []
        fallback = 0
        for bk in f['crossings']:
            r = rect.get(bk)
            member_end = 0 if bk in asset_chain[f['from']] else 1
            hit = line_through(p0, d, r) if r is not None else None
            cand = [t for t in hit if t >= t0 - 1e-6 and t <= t1 + 1e-6] if hit else []
            if cand:
                bars.append(at(min(cand) if member_end == 0 else max(cand)))
            else:
                bars.append(at(t0 + span_len * 0.7 - 14 * fallback))
                fallback += 1
        nums = badges.get(f['key'], [])
        flow_badges = [at(t0 + ROW_START + BADGE_STEP * i) for i in range(len(nums))]
        for cx, cy in flow_badges:
            ext.append((cx - BADGE_R, cy - BADGE_R, 2 * BADGE_R, 2 * BADGE_R))
        for p in (start, tip):
            ext.append((p[0], p[1], 0.0, 0.0))
        for p in bars:
            ext.append((p[0] - BAR, p[1] - BAR, 2 * BAR, 2 * BAR))
        draws.append({'f': f, 'start': start, 'tip': tip, 'base': base, 'd': d, 'label': label, 'bars': bars, 'badges': flow_badges})
    bbox = _union(ext) if ext else (0.0, 0.0, 0.0, 0.0)
    # The table: every cell is wrapped to its column and the rows grow.
    def cell_text(t: Mapping[str, Any]) -> list[list[str]]:
        return [[str(t['number'])], [t['title']], [t['category']], [t['target']], [t['status']], list(t['mitigations']), [t['evidence']]]

    def indent(c: int) -> float:
        return STATUS_DOT if c == 4 else BULLET if c == 5 else 0.0

    col_w: list[float] = []
    for c, h in enumerate(HEADS):
        cells_c = [x for t in threats for x in cell_text(t)[c] if x]
        w_min = max([widest_word(h, SMALL), *[widest_word(x, TXT) for x in cells_c]]) + indent(c) + 2 * CELL_PAD
        w_full = max([_whole(h, SMALL), *[_whole(x, TXT) for x in cells_c]]) + indent(c) + 2 * CELL_PAD
        col_w.append(max(40.0 if c == 0 else 0.0, w_min, min(w_full, CAPS[c]) if CAPS[c] else w_full))
    table_w = sum(col_w)
    text_limit = max(bbox[2], table_w, 360.0)
    y = top
    band_lines = [ln for t in line_texts if t for ln in wrap_text(t, text_limit - 2 * BAND_PAD, NAME + 1)]
    out: list[dict[str, Any]] = []
    if band_lines:
        height = 2 * BOX_PAD + 18 * len(band_lines)
        prims = [s.rounded(left, y, text_limit, height, '#eff6ff', BLUE, 8, 1.5)]
        for j, ln in enumerate(band_lines):
            prims.append(s.label(ln, left + BAND_PAD, y + BOX_PAD + 14 + 18 * j, NAME + 1, **{'font-weight': 700 if j == 0 and checklist else 400}))
        out.append(s.item('view', (left, y, text_limit, height), prims))
        y += height + BLOCK_GAP
    dx, dy = left - bbox[0], y - bbox[1]

    def X(v: float) -> float:
        return round2(v + dx)

    def Y(v: float) -> float:
        return round2(v + dy)

    def P(p: tuple[float, float]) -> tuple[float, float]:
        return (X(p[0]), Y(p[1]))

    def moved(b: Box) -> Box:
        return (X(b[0]), Y(b[1]), b[2], b[3])

    region_out: list[dict[str, Any]] = []
    asset_out: list[dict[str, Any]] = []
    flow_out: list[dict[str, Any]] = []
    badge_out: list[dict[str, Any]] = []

    def badge(spot: tuple[float, float], n: int) -> None:
        x0, y0 = X(spot[0] - BADGE_R), Y(spot[1] - BADGE_R)
        badge_out.append(s.item('view', (x0, y0, 2 * BADGE_R, 2 * BADGE_R), [s.oval(x0, y0, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', THREAT, 1.5),
                                                                              s.label(str(n), X(spot[0]), Y(spot[1]) + 3.5, 10, **{'text-anchor': 'middle', 'font-weight': 700})]))

    for b in sorted(bounds_list, key=lambda q: q['depth']):
        r = moved(rect[b['key']])
        prims = [s.rounded(r[0], r[1], r[2], r[3], 'none', SLATE, 12, 1.5, '6 4')]
        for j, ln in enumerate(btitle.get(b['key'], [])):
            prims.append(s.label(ln, r[0] + BOX_PAD, r[1] + BTITLE_TOP + BTITLE + BLINE * j - 2, BTITLE, **{'font-weight': 700}))
        region_out.append(s.item(b['key'], r, prims))
        for i, n in enumerate(badges.get(b['key'], [])):
            badge(badge_spots[b['key']][i], n)
    for a in assets:
        r = moved(boxes[a['key']])
        ln = lines[a['key']]
        cx = r[0] + r[2] / 2
        prims = [s.rounded(r[0], r[1], r[2], r[3], '#f8fafc', SLATE, 8, 1.5)]
        for j, t in enumerate(ln['n']):
            prims.append(s.label(t, cx, r[1] + ASSET_TOP + NAME + NAME_LINE * j - 2, NAME, **{'text-anchor': 'middle', 'font-weight': 600}))
        for j, t in enumerate(ln['t']):
            prims.append(s.label(t, cx, r[1] + ASSET_TOP + NAME_LINE * len(ln['n']) + 2 + TYPE + TYPE_LINE * j - 2, TYPE, **{'text-anchor': 'middle', 'opacity': 0.8}))
        asset_out.append(s.item(a['key'], r, prims))
        for i, n in enumerate(badges.get(a['key'], [])):
            badge(badge_spots[a['key']][i], n)
    for w in draws:
        st, tip, base, d = P(w['start']), P(w['tip']), P(w['base']), w['d']
        prims = [s.line(st, base, SLATE, 2)]
        lb = moved(w['label']['box']) if w['label'] else None
        if w['label'] and lb:
            for ln in w['label']['lines']:
                prims.append(s.label(ln['text'], lb[0] + lb[2] / 2, round2(lb[1] + ln['dy'] - 1), ln['size'], **{'text-anchor': 'middle', 'font-weight': ln['weight']}))
        prims.append(s.path('M%s,%sL%s,%sL%s,%sZ' % (num_text(tip[0]), num_text(tip[1]), num_text(round2(base[0] - d[1] * HALF)), num_text(round2(base[1] + d[0] * HALF)), num_text(round2(base[0] + d[1] * HALF)),
                                                    num_text(round2(base[1] - d[0] * HALF))), SLATE, SLATE, 1))
        for q in w['bars']:
            p = P(q)
            prims.append(s.line((round2(p[0] - d[1] * BAR), round2(p[1] + d[0] * BAR)), (round2(p[0] + d[1] * BAR), round2(p[1] - d[0] * BAR)), BAR_COLOUR, 3))
        xs = [st[0], tip[0], *([lb[0], lb[0] + lb[2]] if lb else [])]
        ys = [st[1], tip[1], *([lb[1], lb[1] + lb[3]] if lb else [])]
        flow_out.append(s.item(w['f']['key'], (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)), prims, 'relations'))
        for i, n in enumerate(badges.get(w['f']['key'], [])):
            badge(w['badges'][i], n)
    bottom = y + bbox[3]
    cells: list[dict[str, Any]] = []
    if not assets:
        my = bottom + BLOCK_GAP
        cells.append(s.item('view', (left, my, _whole('No asset is written', 14), 18.0), [s.label('No asset is written', left, my + 14, 14, **{'opacity': 0.7})]))
        bottom = my + 18
    if threats:
        ty = bottom + BLOCK_GAP
        tp: list[dict[str, Any]] = []

        def cell(cx: float, cy: float, w: float, h: float, fill: str) -> dict[str, Any]:
            return s.rounded(cx, cy, w, h, fill, PALE, 4, 1)

        x = left
        for c, h in enumerate(HEADS):
            tp.append(cell(x, ty, col_w[c], HEAD_H, '#f1f5f9'))
            tp.append(s.label(h, x + CELL_PAD, ty + HEAD_H / 2 + SMALL / 3, SMALL, **{'font-weight': 700}))
            x += col_w[c]
        ry = ty + HEAD_H
        for t in threats:
            wrapped = [[wrap_text(p, col_w[c] - 2 * CELL_PAD - indent(c), TXT) for p in paras if p] for c, paras in enumerate(cell_text(t))]
            row_h = max(ROW_MIN, TXT_LINE * max([1, *[sum(len(ls) for ls in w) for w in wrapped]]) + 2 * CELL_PAD + 1)
            cx = left
            for c, paras in enumerate(wrapped):
                tp.append(cell(cx, ry, col_w[c], row_h, '#ffffff'))
                ly = ry + CELL_PAD
                for p in paras:
                    for j, ln in enumerate(p):
                        if not j and c == 5:
                            tp.append(s.oval(cx + CELL_PAD + 1, ly + TXT - 8, 5, 5, LINE_COLOUR, LINE_COLOUR, 1))
                        if not j and c == 4:
                            tp.append(s.oval(cx + CELL_PAD, ly + TXT - 9, 8, 8, DOT.get(t['status'], LINE_COLOUR), DOT.get(t['status'], LINE_COLOUR), 1))
                        tp.append(s.label(ln, cx + CELL_PAD + indent(c), ly + TXT - 1, TXT, **({'font-weight': 700} if c == 0 else {})))
                        ly += TXT_LINE
                cx += col_w[c]
            ry += row_h
        cells.append(s.item('view', (left, ty, table_w, ry - ty), tp))
        bottom = ry
    extra: list[str] = []
    for a in assets:
        if a['note']:
            extra += wrap_text('Asset %s: %s' % (a['title'] or '-', a['note']), text_limit, SMALL)
    for t in threats:
        if t['note']:
            extra += wrap_text('Threat %d: %s' % (t['number'], t['note']), text_limit, SMALL)
    for u in result['unread']:
        extra += wrap_text('Not read (%s): %s' % (u['why'], u['title'] or '-'), text_limit, SMALL)
    for t in same_place:
        extra += wrap_text(t, text_limit, SMALL)
    if loose:
        extra += wrap_text('No position is written, so these assets stand in a row under the diagram, outside every drawn boundary: ' + ', '.join(loose), text_limit, SMALL)
    if loose_boundaries:
        extra += wrap_text('These boundaries have no asset with a position inside them, so each stands as an empty region in the row: ' + ', '.join(loose_boundaries), text_limit, SMALL)
    if extra:
        ey = bottom + BLOCK_GAP
        cells.append(s.item('view', (left, ey, text_limit, SMALL_LINE * len(extra)), [s.label(t, left, ey + SMALL + SMALL_LINE * j, SMALL, **{'opacity': 0.8}) for j, t in enumerate(extra)]))
        bottom = ey + SMALL_LINE * len(extra)
    cap = caption(result)
    strip = (left, bottom + 24, _whole(cap, 13) + 16, 28.0)
    caption_out = s.item('view', strip, [s.rounded(*strip, '#f8fafc', LINE_COLOUR, 6, 1), s.label(cap, strip[0] + 8, strip[1] + 19, 13, **{'font-weight': 600})])
    return [*out, *region_out, *flow_out, *asset_out, *badge_out, *cells, caption_out, *note_column(view, notes, left + text_limit + 24, top)], None
