##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Service request records, ``req.board@1`` (``rendering-request-management.md``, ``reqBoard`` in ``graph-profiles.ts``, the checks in ``profiles/src/req.ts``, the rules in
``REQ-RULES.md``).

A header band (the record name, the ladder of stage names and the note) over one table with the columns No., Request, Requester, Owner, Information, Progress and Evidence,
a caption and the notes at the right. It records what the author wrote: nothing here provisions or fulfils a request, decides that it is complete or measures a service
level. Every number is a fixed constant or the label estimate (``relations.label_width``). The tick of a provided item is a filled shape with no outline, because the
dark-surface and high-contrast mappings recolour lines."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import make_issue, move_prim, sized_note, widest_word, wrap_text

KIND = 'request'
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP, BOX, BOX_GAP, IGAP, CHIP_MAX, CHIP_PAD, ARROW = (
    12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0, 10.0, 2.0, 6.0, 200.0, 8.0, 18.0)
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'
HEADS = ('No.', 'Request', 'Requester', 'Owner', 'Information', 'Progress', 'Evidence')
BASE = (44.0, 220.0, 120.0, 110.0, 230.0, 150.0, 180.0)
NOT = ' (not in needs)'


def _clean(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return str(int(value)) if float(value).is_integer() else repr(float(value))
    return ''


def items_of(value: Any) -> list[str]:
    """``pmList``: split at every semicolon, each item trimmed, empty items dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def _same(text: str) -> str:
    return text.strip().lower()


def analyse(inputs: Sequence[Mapping[str, Any]], board: Any, stages_text: Any) -> dict[str, Any]:
    """``computeReq``. Each input has ``key``, ``title`` and the texts ``kind``, ``id``, ``requester``, ``owner``, ``needs``, ``provided``, ``stage``, ``evidence``, ``note``."""
    issues: list[dict[str, Any]] = []
    stages = items_of(stages_text)
    names = [_same(t) for t in stages]
    counts = [0] * len(stages)
    seen: set[str] = set()
    if not _clean(board):
        issues.append(make_issue('DDN-REQ-BOARD', 'No record name is written (req_board)', None, incomplete=True))
    if not stages:
        issues.append(make_issue('DDN-REQ-STAGES', 'No stages are written (req_stages): no stage can be read', None, incomplete=True))
    elif len(set(names)) < 2:
        issues.append(make_issue('DDN-REQ-STAGES', 'req_stages needs at least two different names', None, error=True))
    elif len(set(names)) < len(names):
        issues.append(make_issue('DDN-REQ-STAGES', 'req_stages names a stage twice: the first one is used', None, error=True))
    rows: list[dict[str, Any]] = []
    for i, node in enumerate(inputs):
        key = node['key']
        kind, stage, owner, evidence, ident = (_clean(node.get(n)) for n in ('kind', 'stage', 'owner', 'evidence', 'id'))
        if kind and kind != KIND:
            issues.append(make_issue('DDN-REQ-KIND', 'The kind of a request must be request', key, error=True))
        written = items_of(node.get('provided'))
        have = {_same(t) for t in written}
        listed = items_of(node.get('needs'))
        wanted = {_same(t) for t in listed}
        needs = [{'text': t, 'provided': _same(t) in have} for t in listed]
        extras = [t for t in written if _same(t) not in wanted]
        for t in extras:
            issues.append(make_issue('DDN-REQ-PROVIDED', 'The provided item "%s" matches no needs item' % t, key))
        at = names.index(_same(stage)) if stage and stages and _same(stage) in names else -1
        if not stage:
            issues.append(make_issue('DDN-REQ-STAGE', 'This request has no stage', key))
        elif stages and at < 0:
            issues.append(make_issue('DDN-REQ-STAGE', 'The stage "%s" is not one of the stages' % stage, key, error=True))
        if at >= 0:
            counts[at] += 1
        p = sum(1 for n in needs if n['provided'])
        if stages and stage and _same(stage) == names[-1]:
            if p < len(needs):
                issues.append(make_issue('DDN-REQ-FULFILLED', 'Fulfilled with information outstanding', key))
            if not evidence:
                issues.append(make_issue('DDN-REQ-FULFILLED', 'Fulfilled without evidence', key))
        if not owner:
            issues.append(make_issue('DDN-REQ-OWNER', 'This request has no owner', key))
        if ident:
            k = _same(ident)
            if k in seen:
                issues.append(make_issue('DDN-REQ-DUPLICATE', 'The request identifier %s is used twice' % ident, key))
            else:
                seen.add(k)
        rows.append({'key': key, 'number': i + 1, 'title': _clean(node.get('title')), 'id': ident, 'requester': _clean(node.get('requester')), 'owner': owner,
                     'needs': needs, 'extras': extras, 'provided': p, 'stage': stage, 'stage_index': at, 'evidence': evidence, 'note': _clean(node.get('note'))})
    if not rows:
        issues.append(make_issue('DDN-REQ-EMPTY', 'No request is written', None))
    return {'stages': stages, 'rows': rows, 'counts': counts, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``reqCaption``: "6 requests: received 1, information needed 2": each stage name as written followed by its count, zero counts left out."""
    n = len(result['rows'])
    parts = ['%s %d' % (name, result['counts'][i]) for i, name in enumerate(result['stages']) if result['counts'][i]]
    return '%d %s%s' % (n, 'request' if n == 1 else 'requests', ': ' + ', '.join(parts) if parts else '')


def _text(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    by_key = {o.id: o for o in objects}
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_req')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'id', 'requester', 'owner', 'needs', 'provided', 'stage', 'evidence', 'note')}})
    result = analyse(inputs, opts.get('req_board'), opts.get('req_stages'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    board, note = s.text_of(opts.get('req_board')), s.text_of(opts.get('req_note'))
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    dark = theme is not None and theme.dark
    box_ink = theme.accent if dark else INK
    tick_ink = theme.surface if dark else '#ffffff'
    rows, stages = result['rows'], result['stages']
    n = len(stages)
    left, top = 32.0, 64.0
    strip_w = n * BOX + (n - 1) * BOX_GAP if n else 0.0

    def stage_name(r: Mapping[str, Any]) -> str:
        return stages[r['stage_index']] if r['stage_index'] >= 0 else r['stage']

    def info_of(r: Mapping[str, Any]) -> list[tuple[str, bool]]:
        return [*[(x['text'], x['provided']) for x in r['needs']], *[(t + NOT, True) for t in r['extras']]]

    def need(w: float) -> float:
        return w + 2 * CELL_PAD

    def col_max(c: int, *widths: float) -> float:
        return max(BASE[c], need(widest_word(HEADS[c], SMALL)), *[need(w) for w in widths])

    col_w = [
        col_max(0, _whole(str(len(rows)), TITLE)),
        col_max(1, *[w for r in rows for w in (widest_word(r['id'], TITLE), widest_word(r['title'], TEXT), widest_word(r['note'], SMALL))]),
        col_max(2, *[widest_word(r['requester'], TEXT) for r in rows]),
        col_max(3, *[widest_word(r['owner'], TEXT) for r in rows]),
        col_max(4, *[BOX + IGAP + widest_word(t, TEXT) for r in rows for t, _on in info_of(r)],
                *[_whole('%d of %d' % (r['provided'], len(r['needs'])), SMALL) for r in rows if r['needs']]),
        col_max(5, strip_w, *[widest_word(stage_name(r), TEXT) for r in rows]),
        col_max(6, *[widest_word(r['evidence'], TEXT) for r in rows]),
    ]
    table_w = sum(col_w)
    table_x = left
    col_x = [table_x + sum(col_w[:c]) for c in range(len(col_w))]
    chips = []
    for name in stages:
        lines = wrap_text(name, CHIP_MAX - 2 * CHIP_PAD, TEXT)
        chips.append({'name': name, 'lines': lines, 'width': max(_whole(ln, TEXT) for ln in lines) + 2 * CHIP_PAD, 'height': max(24.0, 10 + LINE * len(lines))})
    band_w = max(table_w, 360.0, widest_word(board, 16) + 2 * PAD, widest_word(note, TITLE) + 2 * PAD, *[c['width'] + 2 * PAD for c in chips])
    band_text = band_w - 2 * PAD
    board_lines = wrap_text(board, band_text, 16) if board else []
    note_lines = wrap_text(note, band_text, TITLE) if note else []
    places: list[tuple[float, float, dict[str, Any], bool]] = []
    cx = cy = line_h = ladder_h = 0.0
    for i, c in enumerate(chips):
        if i > 0 and cx + ARROW + c['width'] > band_text:
            cy += line_h + 6
            cx = 0.0
            line_h = 0.0
            places.append((cx, cy, c, False))
        elif i > 0:
            cx += ARROW
            places.append((cx, cy, c, True))
        else:
            places.append((0.0, 0.0, c, False))
        cx += c['width']
        line_h = max(line_h, c['height'])
        ladder_h = cy + line_h
    out: list[dict[str, Any]] = []
    y = top
    if board_lines or chips or note_lines:
        parts = [h for h in (20.0 * len(board_lines), ladder_h, TITLE_LINE * len(note_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(board_lines):
            prims.append(_text(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(board_lines) + 4 if board_lines else 0
        for px, py, c, arrow in places:
            bx = left + PAD + px
            prims.append(s.rounded(bx, by + py, c['width'], c['height'], '#ffffff', PALE, 6, 1))
            for j, ln in enumerate(c['lines']):
                prims.append(_text(ln, bx + CHIP_PAD, by + py + 5 + TEXT + LINE * j, TEXT))
            if arrow:
                ay = by + py + c['height'] / 2
                prims.append(s.path('M%s,%sH%s' % (s._n(bx - ARROW + 3), s._n(ay), s._n(bx - 3)), 'none', box_ink, 1.5))
                prims.append(s.polygon([(bx - 2, ay), (bx - 7, ay - 3), (bx - 7, ay + 3)], box_ink, box_ink, 1))
        by += ladder_h + 4 if ladder_h else 0
        for j, ln in enumerate(note_lines):
            prims.append(_text(ln, left + PAD, by + TITLE + TITLE_LINE * j, TITLE))
        out.append(s.item('view', (left, top, band_w, height), prims))
        y = top + height + BLOCK_GAP
    head_lines = [wrap_text(h, col_w[c] - 2 * CELL_PAD, SMALL) for c, h in enumerate(HEADS)]
    head_h = max(28.0, 2 * CELL_PAD + SMALL_LINE * max(len(h) for h in head_lines))
    head_prims: list[dict[str, Any]] = []
    for c in range(len(HEADS)):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_text(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    body_out: list[dict[str, Any]] = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    for i, r in enumerate(rows):
        def inner(c: int) -> float:
            return col_w[c] - 2 * CELL_PAD
        id_l = wrap_text(r['id'], inner(1), TITLE) if r['id'] else []
        title_l = wrap_text(r['title'], inner(1), TEXT)
        note_l = wrap_text(r['note'], inner(1), SMALL)
        info_l = [(on, wrap_text(t, inner(4) - BOX - IGAP, TEXT)) for t, on in info_of(r)]
        info_n = sum(len(ln) for _on, ln in info_l)
        tally = '%d of %d' % (r['provided'], len(r['needs'])) if r['needs'] else ''
        plain = [(c, wrap_text(t, inner(c), TEXT)) for c, t in ((2, r['requester']), (3, r['owner']), (6, r['evidence']))]
        st_l = wrap_text(stage_name(r), inner(5), TEXT)
        st_h = 2 * CELL_PAD + LINE * len(st_l) + (4 if st_l else 0) + BOX if n else 2 * CELL_PAD + LINE * len(st_l)
        height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(id_l) + LINE * len(title_l) + SMALL_LINE * len(note_l),
                     2 * CELL_PAD + LINE * info_n + (4 + SMALL_LINE if tally else 0), st_h, *[2 * CELL_PAD + LINE * len(ln) for _c, ln in plain])
        p: list[dict[str, Any]] = []
        for c in range(len(HEADS)):
            p.append(s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c < 2 else '#ffffff', PALE, 4, 1))
        p.append(_text(str(r['number']), col_x[0] + CELL_PAD, ry + CELL_PAD + TITLE, TITLE, **{'font-weight': 700}))
        ty = ry + CELL_PAD
        for j, ln in enumerate(id_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE * len(id_l)
        for j, ln in enumerate(title_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(title_l)
        for j, ln in enumerate(note_l):
            p.append(_text(ln, col_x[1] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        for c, lines in plain:
            for j, ln in enumerate(lines):
                p.append(_text(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        ii = 0
        for on, lines in info_l:
            top_ = ry + CELL_PAD + LINE * ii
            bx, by = col_x[4] + CELL_PAD, top_ + 3
            p.append(s.rounded(bx, by, BOX, BOX, box_ink if on else 'none', box_ink, 1, 1))
            if on:
                p.append(s.polygon([(bx + 1.2, by + 5.2), (bx + 2.4, by + 4), (bx + 4.2, by + 5.8), (bx + 7.6, by + 1.8), (bx + 8.8, by + 3), (bx + 4.2, by + 8.2)], tick_ink, 'none', 0))
            for j, ln in enumerate(lines):
                p.append(_text(ln, bx + BOX + IGAP, top_ + TEXT + LINE * j, TEXT))
            ii += len(lines)
        if tally:
            p.append(_text(tally, col_x[4] + CELL_PAD, ry + CELL_PAD + LINE * info_n + 4 + SMALL, SMALL, opacity=0.75))
        for j, ln in enumerate(st_l):
            p.append(_text(ln, col_x[5] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        sy = ry + CELL_PAD + LINE * len(st_l) + (4 if st_l else 0)
        for k in range(n):
            p.append(s.rounded(col_x[5] + CELL_PAD + k * (BOX + BOX_GAP), sy, BOX, BOX, box_ink if k <= r['stage_index'] else 'none', box_ink, 1, 1))
        body_out.append(s.item(r['key'] if r['key'] in by_key else 'view', (table_x, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    strip_w2, strip_y = s.estimate(cap, 13) + 16, ry + 24
    summary = s.item('view', (left, strip_y, strip_w2, 28.0), [s.rounded(left, strip_y, strip_w2, 28.0, '#f8fafc', LINE_COLOUR, 6, 1),
                                                                  _text(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})])
    note_out: list[dict[str, Any]] = []
    note_y = top
    cards = s.note_cards(view, elements, relations) if notes else {}
    appearance = {u['target']: u['props'] for u in view.uses}
    for nt in notes:
        prims, height = cards[nt.id]
        sized = sized_note(nt, appearance.get(nt.id, {}), view)      # the declared size of a note: the shared note card ignores it (open issue with the DDN team)
        if sized is not None:
            prims, height = sized
        height = height or 80.0
        bx = left + max(band_w, table_w) + 24
        first = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first['bounds']['x'], note_y - first['bounds']['y']) if first else (0.0, 0.0)
        note_out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return [*out, *body_out, summary, *note_out], None
