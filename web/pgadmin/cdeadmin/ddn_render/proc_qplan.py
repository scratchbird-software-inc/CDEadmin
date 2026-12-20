##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Quality plans, ``qplan.sheet@1`` (``rendering-quality-plan.md``, ``qplanSheet`` in ``graph-profiles.ts``, the checks in ``profiles/src/qplan.ts``, the rules in ``QPLAN-RULES.md``).

A header band with the plan name and the scope, one table (Step, Characteristic, Method, Acceptance criterion, Owner, Evidence) with a block of rows for each step, a flow column to the
left of the table with a small arrow and a number badge for each link, the caption and the numbered list of links, and the notes at the right. It records what the author wrote: nothing
here certifies a plan or says that a criterion was met. Every number is a fixed constant or the label estimate (``relations.label_width``)."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s

KIND = 'step'
HEADS = ('Step', 'Characteristic', 'Method', 'Acceptance criterion', 'Owner', 'Evidence')
BASE = (160.0, 160.0, 140.0, 160.0, 110.0, 140.0)
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP = 12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0
LANE0, LANE_STEP, BADGE_R, HEAD, HEAD_HALF, LIST_LINE, LIST_GAP, LIST_INDENT, LIST_SIZE = 16.0, 22.0, 9.0, 10.0, 4.0, 17.0, 6.0, 28.0, 13.0
INK, SLATE, LINE_COLOUR, PALE, BLUE = '#1e293b', '#64748b', '#94a3b8', '#cbd5e1', '#1d4ed8'


def _clean(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return str(int(value)) if float(value).is_integer() else repr(float(value))
    return ''


def items_of(value: Any) -> list[str]:
    """``qplanItems``: split at every semicolon, each item trimmed; empty items at the end are dropped, empty items in the middle are kept."""
    items = [p.strip() for p in value.split(';')] if isinstance(value, str) else []
    while items and not items[-1]:
        items.pop()
    return items


def _same(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def _issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    out: dict[str, Any] = {'code': code, 'severity': 'error' if flags.get('error') else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def analyse(inputs: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]], plan: Any, known: Sequence[str] = ()) -> dict[str, Any]:
    """``computeQplan``. Each input has ``key``, ``title`` and the texts ``kind``, ``number``, ``owner``, ``note``, ``characteristics``, ``methods``, ``criteria``, ``evidence``;
    each link has ``key`` (or None), ``from`` and ``to``."""
    issues: list[dict[str, Any]] = []
    steps: list[dict[str, Any]] = []
    for index, node in enumerate(inputs):
        key = node['key']
        kind = node.get('kind')
        kind = kind.strip() if isinstance(kind, str) else kind
        if kind is not None and kind != '' and kind != KIND:
            issues.append(_issue('DDN-QPLAN-KIND', 'The kind of a step must be step', key, error=True))
        lists = [items_of(node.get(n)) for n in ('characteristics', 'methods', 'criteria', 'evidence')]
        c, m, k, e = lists
        longer = [n for n, lst in (('methods', m), ('criteria', k), ('evidence', e)) if len(lst) > len(c)]
        if longer:
            issues.append(_issue('DDN-QPLAN-LISTS', '%s %s more items than characteristics (%d): the extra items are drawn with an empty characteristic'
                                 % (', '.join(longer), 'have' if len(longer) > 1 else 'has', len(c)), key, error=True))
        rows = [{'characteristic': c[i] if i < len(c) else '', 'method': m[i] if i < len(m) else '', 'criterion': k[i] if i < len(k) else '',
                 'evidence': e[i] if i < len(e) else ''} for i in range(max(len(lst) for lst in lists))]
        for i, r in enumerate(rows):
            if not r['characteristic']:
                continue
            if not r['criterion']:
                issues.append(_issue('DDN-QPLAN-CRITERION', 'Characteristic without an acceptance criterion (item %d: %s)' % (i + 1, r['characteristic']), key))
            if not r['method']:
                issues.append(_issue('DDN-QPLAN-METHOD', 'Characteristic without a method (item %d: %s)' % (i + 1, r['characteristic']), key))
        controls = sum(1 for x in c if x)
        owner = _clean(node.get('owner'))
        if controls and not owner:
            issues.append(_issue('DDN-QPLAN-OWNER', 'This step has controls but no owner', key))
        steps.append({'key': key, 'title': node['title'], 'number': _clean(node.get('number')) or str(index + 1), 'owner': owner, 'note': _clean(node.get('note')),
                      'rows': rows, 'controls': controls})
    seen_number: dict[str, str] = {}
    for st in steps:
        n = _same(st['number'])
        if n in seen_number:
            issues.append(_issue('DDN-QPLAN-DUPLICATE', 'The step number %s is used twice' % st['number'], st['key']))
        else:
            seen_number[n] = st['key']
    order = {st['key']: i for i, st in enumerate(steps)}
    seen: set[tuple[str, str]] = set()
    kept: list[dict[str, Any]] = []
    for link in links:
        at = link.get('key') or link['from']
        a, z = link['from'], link['to']
        if a not in order or z not in order:
            if a in known and z in known:
                issues.append(_issue('DDN-QPLAN-LINK', 'A link must join two steps: this link is not drawn and not counted', at, error=True))
            continue
        if a == z:
            issues.append(_issue('DDN-QPLAN-LINK', 'A step cannot feed itself: this link is not drawn and not counted', at, error=True))
            continue
        if order[z] < order[a]:
            issues.append(_issue('DDN-QPLAN-LINK', 'A link must go to a later step in the order written: this link is not drawn and not counted', at, error=True))
            continue
        if (a, z) in seen:
            issues.append(_issue('DDN-QPLAN-DUPLICATE', 'This link is written twice; it is drawn and counted once', at))
            continue
        seen.add((a, z))
        kept.append({'key': link.get('key') or a + '\u0000' + z, 'from': a, 'to': z, 'number': len(kept) + 1})
    if not steps:
        issues.append(_issue('DDN-QPLAN-EMPTY', 'No step is written', None))
    if not _clean(plan):
        issues.append(_issue('DDN-QPLAN-PLAN', 'No plan name is written', None, incomplete=True))
    return {'steps': steps, 'links': kept, 'controls': sum(st['controls'] for st in steps), 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    n, c = len(result['steps']), result['controls']
    return '%d %s, %d %s' % (n, 'step' if n == 1 else 'steps', c, 'control' if c == 1 else 'controls')


def _round(v: float) -> float:
    return math.floor(v * 100 + 0.5) / 100


def _n(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def _wrap(text: str, limit: float, size: float) -> list[str]:
    lines: list[str] = []
    current = ''
    for word in text.split():
        if current and s.estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines


def _widest(text: str, size: float) -> float:
    return max([0.0, *(math.ceil(s.estimate(w, size)) for w in text.split())])


def _bold(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _moved(prim: dict[str, Any], dx: float, dy: float) -> dict[str, Any]:
    """The note's own drawing moves with the note: text, rectangles and ellipses by the difference of the places; other shapes stay."""
    if prim['kind'] == 'text':
        return {**prim, 'runs': [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in prim['runs']]}
    if prim['kind'] in ('rect', 'ellipse'):
        b = prim['bounds']
        return {**prim, 'bounds': {**b, 'x': b['x'] + dx, 'y': b['y'] + dy}}
    return prim


def _sized_note(note: parse.Record, appearance: Mapping[str, Any], view: parse.Record) -> tuple[list[dict[str, Any]], float] | None:
    """A note that has a declared size is the standard card laid out by the card chapter (width, lines, overflow), drawn as the plain note box at (0, 0); the ellipsis
    over the corner marks a title or body that does not fit."""
    from . import card as card_module, scene
    spec = scene._card_spec(note, appearance, view.props, None)
    if spec.width is None and spec.height is None:
        return None
    from . import fonts
    text = note.props.get('title')
    text = str(text) if isinstance(text, str) else note.id
    size = float(spec.size)
    measure = lambda value: fonts.text_width(value, spec.font, size, 600)
    n = card_module.layout(spec)
    w, h, offset = n['width'], n['height'], 14 + 26.0 + 12                  # the plain note's type column is 26 wide
    declared = spec.height if spec.height is not None else spec.tallest
    room = min(spec.tallest, declared) - (38 if spec.show_type else 22)
    max_lines = max(1, min(64, math.floor(room / (size * 1.25))))
    lines = card_module.cut_lines(text, max(20.0, w - 38 - 44), measure, max_lines, True)[0]
    prims = [s.box(0.0, 0.0, w, h, spec.fill, spec.border or spec.symbol, spec.outline_width)]
    for i, row in enumerate(lines):
        prims.append(s.label(row, offset, 18 + 0.8 * size + 1.25 * size * i, size, spec.text_colour, **{'font-weight': 600}))
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 17, 'y': 9, 'width': 7, 'height': 7},
                  'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if n['overflow']:
        prims.append(s.box(w - 26, h - 20, 24, 18, spec.fill, 'none', 0))
        prims.append(s.label(card_module.ELLIPSIS, w - 23, h - 7, 14, spec.text_colour))
    return prims, h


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
        x = s.metadata(o, 'x_qplan')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'number', 'owner', 'note', 'characteristics', 'methods', 'criteria', 'evidence')}})
    result = analyse(inputs, [{'key': r.id, 'from': a.id, 'to': z.id} for r, a, z in ends], opts.get('plan'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    plan, scope = s.text_of(opts.get('plan')), s.text_of(opts.get('qplan_scope'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    steps = result['steps']
    left, top = 32.0, 64.0
    col_w = []
    for c, h in enumerate(HEADS):
        words = [_widest(h, SMALL) + 2 * CELL_PAD]
        for st in steps:
            if c == 0:
                words += [_widest(st['number'], TITLE), _widest(st['title'], TITLE), _widest(st['note'], SMALL)]
            elif c == 4:
                words.append(_widest(st['owner'], TEXT))
            else:
                words += [_widest(r[('characteristic', 'method', 'criterion', 'evidence')[(c - 1) if c < 4 else 3]], TEXT) for r in st['rows']]
        col_w.append(max([BASE[c], words[0], *[w + 2 * CELL_PAD for w in words[1:]]]))
    table_w = sum(col_w)
    n_links = len(result['links'])
    flow_w = LANE0 + LANE_STEP * (n_links - 1) + BADGE_R + 12 if n_links else 0.0
    total_w = flow_w + table_w
    table_x = left + flow_w
    col_x = [table_x + sum(col_w[:c]) for c in range(6)]
    band_w = max(total_w, 360.0, _widest(plan, 16) + 2 * PAD, _widest('Scope: ' + scope if scope else '', TITLE) + 2 * PAD)
    band_text = band_w - 2 * PAD
    plan_lines = _wrap(plan, band_text, 16) if plan else []
    scope_lines = _wrap('Scope: ' + scope, band_text, TITLE) if scope else []
    out: list[dict[str, Any]] = []
    y = top
    if plan_lines or scope_lines:
        height = CARD_PAD + 20 * len(plan_lines) + (4 if plan_lines and scope_lines else 0) + TITLE_LINE * len(scope_lines) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        for j, ln in enumerate(plan_lines):
            prims.append(_bold(ln, left + PAD, top + CARD_PAD + 16 + 20 * j, 16, **{'font-weight': 700}))
        sy = top + CARD_PAD + 20 * len(plan_lines) + (4 if plan_lines else 0)
        for j, ln in enumerate(scope_lines):
            prims.append(_bold(ln, left + PAD, sy + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    head_lines = [_wrap(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    head_prims: list[dict[str, Any]] = []
    for c in range(6):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_bold(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    block_out = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    blocks: dict[str, tuple[float, float]] = {}
    for i, st in enumerate(steps):
        grid = [[_wrap(t, col_w[(1, 2, 3, 5)[k]] - 2 * CELL_PAD, TEXT) if t else [] for k, t in enumerate((r['characteristic'], r['method'], r['criterion'], r['evidence']))]
                for r in st['rows']]
        count = max(1, len(st['rows']))
        heights = [max(MIN_ROW, 2 * CELL_PAD + LINE * max([0, *(len(c) for c in (grid[j] if j < len(grid) else []))])) for j in range(count)]
        title_lines = _wrap(st['title'], col_w[0] - 2 * CELL_PAD, TITLE) if st['title'] else []
        note_lines = _wrap(st['note'], col_w[0] - 2 * CELL_PAD, SMALL) if st['note'] else []
        owner_lines = _wrap(st['owner'], col_w[4] - 2 * CELL_PAD, TEXT) if st['owner'] else []
        need = max(2 * CELL_PAD + TITLE_LINE * (1 + len(title_lines)) + SMALL_LINE * len(note_lines), 2 * CELL_PAD + LINE * len(owner_lines))
        have = sum(heights)
        if have < need:
            heights[count - 1] += need - have
        height = max(have, need)
        p = [s.rounded(col_x[0], ry, col_w[0], height, '#f1f5f9', PALE, 4, 1)]
        ty = ry + CELL_PAD
        p.append(_bold(st['number'], col_x[0] + CELL_PAD, ty + TITLE, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE
        for j, ln in enumerate(title_lines):
            p.append(_bold(ln, col_x[0] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 600}))
        ty += TITLE_LINE * len(title_lines)
        for j, ln in enumerate(note_lines):
            p.append(_bold(ln, col_x[0] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        p.append(s.rounded(col_x[4], ry, col_w[4], height, '#ffffff', PALE, 4, 1))
        for j, ln in enumerate(owner_lines):
            p.append(_bold(ln, col_x[4] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        row_y = ry
        for j in range(count):
            for k, c in enumerate((1, 2, 3, 5)):
                p.append(s.rounded(col_x[c], row_y, col_w[c], heights[j], '#ffffff', PALE, 4, 1))
                for m, ln in enumerate(grid[j][k] if j < len(grid) else []):
                    p.append(_bold(ln, col_x[c] + CELL_PAD, row_y + CELL_PAD + TEXT + LINE * m, TEXT))
            row_y += heights[j]
        blocks[st['key']] = (ry, height)
        block_out.append(s.item(st['key'], (table_x, ry, table_w, height), p))
        ry += height
    table_bottom = ry
    link_out: list[dict[str, Any]] = []
    badge_out: list[dict[str, Any]] = []
    drawn: set[tuple[str, str]] = set()
    by_pair = {(link['from'], link['to']): link for link in result['links']}
    titles = {o.id: s.title_of(o) for o in objects}
    for edge, a_rec, z_rec in ends:
        pair = (a_rec.id, z_rec.id)
        link = by_pair.get(pair)
        a, z = blocks.get(pair[0]), blocks.get(pair[1])
        if link is None or a is None or z is None or pair in drawn:
            continue
        drawn.add(pair)

        def spread(side: str) -> float:
            group = [lk for lk in result['links'] if lk[side] == link[side]]
            return (group.index(link) - (len(group) - 1) / 2) * 8

        lane = left + LANE0 + LANE_STEP * (link['number'] - 1)
        ya = _round(a[0] + a[1] / 2 + spread('from'))
        yz = _round(z[0] + z[1] / 2 + spread('to'))
        base = table_x - HEAD
        d = 'M%s,%sH%sV%sH%s' % (_n(table_x), _n(ya), _n(lane), _n(yz), _n(base))
        prims = [s.path(d, 'none', SLATE, 1.5), s.polygon([(table_x, yz), (base, yz - HEAD_HALF), (base, yz + HEAD_HALF)], SLATE, SLATE, 1)]
        link_out.append(s.item(edge.id, (lane, ya, table_x - lane, yz - ya), prims, 'relations'))
        mid = _round((ya + yz) / 2)
        badge_out.append(s.item('view', (lane - BADGE_R, mid - BADGE_R, 2 * BADGE_R, 2 * BADGE_R),
                                [s.oval(lane - BADGE_R, mid - BADGE_R, 2 * BADGE_R, 2 * BADGE_R, '#ffffff', INK, 1.5),
                                 s.label(str(link['number']), lane, _round(mid + 4), SMALL, s.INK, **{'font-weight': 600, 'text-anchor': 'middle'})]))
    cap = caption(result)
    strip_w = s.estimate(cap, 13) + 16
    strip_y = table_bottom + 24
    out.append(s.item('view', (left, strip_y, strip_w, 28.0), [s.rounded(left, strip_y, strip_w, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _bold(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
    named = {st['key']: ('%s %s' % (st['number'], st['title']) if st['title'] else st['number']) for st in steps}
    list_w = max([total_w, *[LIST_INDENT + _widest(named.get(k, ''), LIST_SIZE) for link in result['links'] for k in (link['from'], link['to'])]])
    ly = strip_y + 28.0 + 20
    for link in result['links']:
        text = '%s feeds %s' % (named.get(link['from']), named.get(link['to']))
        lines = _wrap(text, list_w - LIST_INDENT, LIST_SIZE)
        out.append(s.item('view', (left, ly, list_w, LIST_LINE * len(lines)),
                          [_bold('%d.' % link['number'], left, ly + 13, LIST_SIZE, **{'font-weight': 600}), *[_bold(ln, left + LIST_INDENT, ly + 13 + LIST_LINE * i, LIST_SIZE) for i, ln in enumerate(lines)]]))
        ly += LIST_LINE * len(lines) + LIST_GAP
    note_out: list[dict[str, Any]] = []
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for note in notes:
        prims, height = cards[note.id]
        sized = _sized_note(note, appearance.get(note.id, {}), view)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, total_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        note_out.append(s.item(note.id, (bx, note_y, 220.0, height), [_moved(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return [*out, *block_out, *link_out, *badge_out, *note_out], None
