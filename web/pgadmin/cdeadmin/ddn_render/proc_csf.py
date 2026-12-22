##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Cybersecurity current and target profiles, ``csf.profile@1`` (``rendering-csf-profile.md``, ``csfProfile`` in ``graph-profiles.ts``, the checks in ``profiles/src/csf.ts``,
the rules in ``CSF-RULES.md``).

A header band with the profile name, the ladder of level names (chips joined by arrows) and the note; one table with the columns Outcome, Current, Target, Gap, Evidence and Action,
full-width function headings where the function changes, a ladder of small boxes in each state cell, and a caption with the counts. It records what the author wrote: nothing here
certifies a profile or scores it. Every number is a fixed constant or the label estimate (``relations.label_width``). The shared helpers of the quality plan (``proc_qplan``) are used."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, move_prim, sized_note, squash_text, widest_word, wrap_text

KIND = 'outcome'
HEADS = ('Outcome', 'Current', 'Target', 'Gap', 'Evidence', 'Action')
BASE = (220.0, 120.0, 120.0, 96.0, 160.0, 160.0)
PAD, CARD_PAD, TITLE, TITLE_LINE, TEXT, LINE, SMALL, SMALL_LINE, CELL_PAD, MIN_ROW, BLOCK_GAP = 12.0, 8.0, 13.0, 17.0, 12.0, 15.0, 11.0, 14.0, 6.0, 28.0, 16.0
BOX, BOX_GAP, CHIP_MAX, CHIP_PAD, ARROW, GAP_SLACK = 10.0, 2.0, 200.0, 8.0, 18.0, 12.0
INK, LINE_COLOUR, PALE, BLUE = '#1e293b', '#94a3b8', '#cbd5e1', '#1d4ed8'


def levels_of(value: Any) -> list[str]:
    """``csfLevels``: split at every semicolon, each name trimmed, empty names dropped."""
    return [p.strip() for p in value.split(';') if p.strip()] if isinstance(value, str) else []


def analyse(inputs: Sequence[Mapping[str, Any]], profile: Any, levels_text: Any) -> dict[str, Any]:
    """``computeCsf``. Each input has ``key``, ``title`` and the values ``kind``, ``outcome``, ``function``, ``category``, ``current``, ``target``, ``evidence``, ``action``, ``note``."""
    issues: list[dict[str, Any]] = []
    levels = levels_of(levels_text)
    names = [squash_text(n) for n in levels]
    if not clean_text(profile):
        issues.append(make_issue('DDN-CSF-PROFILE', 'No profile name is written', None, incomplete=True))
    if not levels:
        issues.append(make_issue('DDN-CSF-LEVELS', 'No levels are written (csf_levels): no state can be read', None, incomplete=True))
    elif len(set(names)) < 2:
        issues.append(make_issue('DDN-CSF-LEVELS', 'csf_levels needs at least two different names', None, error=True))
    elif len(set(names)) < len(names):
        issues.append(make_issue('DDN-CSF-LEVELS', 'csf_levels names a level twice: the first one is used', None, error=True))
    seen: dict[str, str] = {}
    rows: list[dict[str, Any]] = []
    below = at = above = unset = 0
    last, first = '', True
    for s_ in inputs:
        key = s_['key']
        kind = s_.get('kind')
        kind = kind.strip() if isinstance(kind, str) else kind
        if kind is not None and kind != '' and kind != KIND:
            issues.append(make_issue('DDN-CSF-KIND', 'The kind of an outcome must be outcome', key, error=True))
        current, target = clean_text(s_.get('current')), clean_text(s_.get('target'))

        def at_(text: str) -> int:
            return names.index(squash_text(text)) if levels and text and squash_text(text) in names else -1

        cl, tl = at_(current), at_(target)
        for word, text, level in (('current', current, cl), ('target', target, tl)):
            if not text:
                issues.append(make_issue('DDN-CSF-STATE', 'The %s state is missing' % word, key, incomplete=True))
            elif levels and level < 0:
                issues.append(make_issue('DDN-CSF-STATE', 'The %s state "%s" is not one of the levels' % (word, text), key, error=True))
        gap = '' if cl < 0 or tl < 0 else 'below target' if cl < tl else 'above target' if cl > tl else 'at target'
        if gap == 'below target':
            below += 1
        elif gap == 'at target':
            at += 1
        elif gap == 'above target':
            above += 1
        else:
            unset += 1
        outcome, fn, evidence, action = clean_text(s_.get('outcome')), clean_text(s_.get('function')), clean_text(s_.get('evidence')), clean_text(s_.get('action'))
        if cl > 0 and not evidence:
            issues.append(make_issue('DDN-CSF-EVIDENCE', 'A state is claimed without evidence', key))
        if gap == 'below target' and not action:
            issues.append(make_issue('DDN-CSF-ACTION', 'This outcome is below target and has no improvement action', key))
        if outcome:
            ident = squash_text(outcome)
            if ident in seen:
                issues.append(make_issue('DDN-CSF-DUPLICATE', 'The outcome identifier %s is used twice' % outcome, key))
            else:
                seen[ident] = key
        f = squash_text(fn)
        heading = ('function' if (f != last or first) else 'none') if f else ('no-function' if last else 'none')
        last, first = f, False
        rows.append({'key': key, 'title': s_['title'], 'outcome': outcome, 'function': fn, 'category': clean_text(s_.get('category')), 'note': clean_text(s_.get('note')),
                     'evidence': evidence, 'action': action, 'current': current, 'target': target, 'currentLevel': cl, 'targetLevel': tl, 'gap': gap, 'heading': heading})
    if not rows:
        issues.append(make_issue('DDN-CSF-EMPTY', 'No outcome is written', None))
    return {'levels': levels, 'rows': rows, 'below': below, 'at': at, 'above': above, 'unset': unset, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    """``csfCaption``: "12 outcomes: 5 below target, 4 at target, 2 above target (1 unset)"; zero counts are left out."""
    n = len(result['rows'])
    parts = ['%d %s' % (c, w) for c, w in ((result['below'], 'below target'), (result['at'], 'at target'), (result['above'], 'above target')) if c]
    return '%d %s%s%s' % (n, 'outcome' if n == 1 else 'outcomes', ': ' + ', '.join(parts) if parts else '', ' (%d unset)' % result['unset'] if result['unset'] else '')


def _text(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def _whole(text: str, size: float) -> float:
    return float(math.ceil(s.estimate(text, size)))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    notes = [e for e in elements if e.role == 'note']
    inputs = []
    for o in objects:
        x = s.metadata(o, 'x_csf')
        inputs.append({'key': o.id, 'title': s.title_of(o), **{n: x.get(n) for n in ('kind', 'outcome', 'function', 'category', 'current', 'target', 'evidence', 'action', 'note')}})
    result = analyse(inputs, opts.get('csf_profile'), opts.get('csf_levels'))
    for issue in result['issues']:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    owner = objects[0] if objects else elements[0] if elements else None
    if owner is None:
        return None
    profile = opts.get('csf_profile').strip() if isinstance(opts.get('csf_profile'), str) else ''
    note = opts.get('csf_note').strip() if isinstance(opts.get('csf_note'), str) else ''
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    box_ink = theme.accent if theme is not None and theme.dark else INK
    rows, levels = result['rows'], result['levels']
    n = len(levels)
    left, top = 32.0, 64.0
    strip_w = n * BOX + (n - 1) * BOX_GAP if n else 0.0

    def state_name(r: Mapping[str, Any], which: str) -> str:
        level = r[which + 'Level']
        return levels[level] if level >= 0 else r[which]

    need = lambda w: w + 2 * CELL_PAD
    out_w = max([BASE[0], need(widest_word('Outcome', SMALL)), *[need(w) for r in rows for w in (widest_word(r['outcome'], TITLE), widest_word(r['title'], TEXT),
                widest_word('Category: ' + r['category'] if r['category'] else '', SMALL), widest_word(r['note'], SMALL))]])
    state_w = max([BASE[1], need(strip_w), need(widest_word('Current', SMALL)), *[need(w) for r in rows for w in (widest_word(state_name(r, 'current'), TEXT), widest_word(state_name(r, 'target'), TEXT))]])
    gap_w = max(BASE[3], need(widest_word('Gap', SMALL)), need(max(_whole('below target', TEXT), _whole('at target', TEXT), _whole('above target', TEXT))) + GAP_SLACK)
    ev_w = max([BASE[4], *[need(widest_word(r['evidence'], TEXT)) for r in rows], need(widest_word('Evidence', SMALL))])
    act_w = max([BASE[5], *[need(widest_word(r['action'], TEXT)) for r in rows], need(widest_word('Action', SMALL))])
    heading_need = max([0.0, *[need(widest_word(r['function'], TITLE)) for r in rows], need(widest_word('No function written', TITLE))])
    col_w = [out_w, state_w, state_w, gap_w, ev_w, act_w]
    if sum(col_w) < heading_need:
        col_w = [out_w + heading_need - sum(col_w), state_w, state_w, gap_w, ev_w, act_w]
    table_w, table_x = sum(col_w), left
    col_x = [table_x + sum(col_w[:c]) for c in range(6)]
    chips = []
    for name in levels:
        lines = wrap_text(name, CHIP_MAX - 2 * CHIP_PAD, TEXT)
        chips.append({'name': name, 'lines': lines, 'width': max([0.0, *[_whole(ln, TEXT) for ln in lines]]) + 2 * CHIP_PAD, 'height': max(24.0, 10 + LINE * len(lines))})
    band_w = max([table_w, 360.0, widest_word(profile, 16) + 2 * PAD if _whole(profile, 16) > 0 else 0.0, widest_word(note, TITLE) + 2 * PAD, *[c['width'] + 2 * PAD for c in chips]])
    band_text = band_w - 2 * PAD
    profile_lines = wrap_text(profile, band_text, 16) if profile else []
    note_lines = wrap_text(note, band_text, TITLE) if note else []
    places: list[tuple[float, float, dict[str, Any], bool]] = []
    cx = cy = line_h = ladder_h = 0.0
    for i, c in enumerate(chips):
        if i > 0 and cx + ARROW + c['width'] > band_text:
            cy += line_h + 6
            cx, line_h = 0.0, 0.0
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
    if profile_lines or chips or note_lines:
        parts = [h for h in (20.0 * len(profile_lines), ladder_h, TITLE_LINE * len(note_lines)) if h > 0]
        height = CARD_PAD + sum(parts) + 4 * max(0, len(parts) - 1) + CARD_PAD
        prims = [s.rounded(left, top, band_w, height, '#eff6ff', BLUE, 8, 1.5)]
        by = top + CARD_PAD
        for j, ln in enumerate(profile_lines):
            prims.append(_text(ln, left + PAD, by + 16 + 20 * j, 16, **{'font-weight': 700}))
        by += 20 * len(profile_lines) + 4 if profile_lines else 0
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
    for c in range(6):
        head_prims.append(s.rounded(col_x[c], y, col_w[c], head_h, '#f1f5f9', PALE, 4, 1))
        for j, ln in enumerate(head_lines[c]):
            head_prims.append(_text(ln, col_x[c] + CELL_PAD, y + CELL_PAD + SMALL + SMALL_LINE * j, SMALL, **{'font-weight': 700}))
    body = [s.item('view', (table_x, y, table_w, head_h), head_prims)]
    ry = y + head_h
    for r in rows:
        if r['heading'] != 'none':
            text = r['function'] if r['heading'] == 'function' else 'No function written'
            lines = wrap_text(text, table_w - 2 * CELL_PAD, TITLE)
            height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(lines))
            body.append(s.item('view', (table_x, ry, table_w, height), [s.rounded(table_x, ry, table_w, height, '#f1f5f9', LINE_COLOUR, 4, 1),
                                                                         *[_text(ln, table_x + CELL_PAD, ry + CELL_PAD + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}) for j, ln in enumerate(lines)]]))
            ry += height
        w0 = col_w[0] - 2 * CELL_PAD
        id_lines = wrap_text(r['outcome'], w0, TITLE) if r['outcome'] else []
        title_lines = wrap_text(r['title'], w0, TEXT) if r['title'] else []
        cat_lines = wrap_text('Category: ' + r['category'], w0, SMALL) if r['category'] else []
        note_l = wrap_text(r['note'], w0, SMALL) if r['note'] else []
        cur_lines = wrap_text(state_name(r, 'current'), state_w - 2 * CELL_PAD, TEXT)
        tar_lines = wrap_text(state_name(r, 'target'), state_w - 2 * CELL_PAD, TEXT)
        gap_lines = wrap_text(r['gap'], gap_w - 2 * CELL_PAD, TEXT) if r['gap'] else []
        ev_lines = wrap_text(r['evidence'], ev_w - 2 * CELL_PAD, TEXT)
        act_lines = wrap_text(r['action'], act_w - 2 * CELL_PAD, TEXT)

        def state_h(ls: list[str]) -> float:
            return 2 * CELL_PAD + LINE * len(ls) + (4 if ls else 0) + BOX if n else 2 * CELL_PAD + LINE * len(ls)

        height = max(MIN_ROW, 2 * CELL_PAD + TITLE_LINE * len(id_lines) + LINE * len(title_lines) + SMALL_LINE * (len(cat_lines) + len(note_l)), state_h(cur_lines), state_h(tar_lines),
                     2 * CELL_PAD + LINE * len(gap_lines), 2 * CELL_PAD + LINE * len(ev_lines), 2 * CELL_PAD + LINE * len(act_lines))
        p = [s.rounded(col_x[c], ry, col_w[c], height, '#f1f5f9' if c == 0 else '#ffffff', PALE, 4, 1) for c in range(6)]
        ty = ry + CELL_PAD
        for j, ln in enumerate(id_lines):
            p.append(_text(ln, col_x[0] + CELL_PAD, ty + TITLE + TITLE_LINE * j, TITLE, **{'font-weight': 700}))
        ty += TITLE_LINE * len(id_lines)
        for j, ln in enumerate(title_lines):
            p.append(_text(ln, col_x[0] + CELL_PAD, ty + TEXT + LINE * j, TEXT))
        ty += LINE * len(title_lines)
        for j, ln in enumerate([*cat_lines, *note_l]):
            p.append(_text(ln, col_x[0] + CELL_PAD, ty + SMALL + SMALL_LINE * j, SMALL, opacity=0.75))
        for c, lines, level in ((1, cur_lines, r['currentLevel']), (2, tar_lines, r['targetLevel'])):
            for j, ln in enumerate(lines):
                p.append(_text(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
            sy = ry + CELL_PAD + LINE * len(lines) + (4 if lines else 0)
            for k in range(n):
                p.append(s.rounded(col_x[c] + CELL_PAD + k * (BOX + BOX_GAP), sy, BOX, BOX, box_ink if k <= level else 'none', box_ink, 1, 1))
        for j, ln in enumerate(gap_lines):
            p.append(_text(ln, col_x[3] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT, **{'font-weight': 600}))
        for c, lines in ((4, ev_lines), (5, act_lines)):
            for j, ln in enumerate(lines):
                p.append(_text(ln, col_x[c] + CELL_PAD, ry + CELL_PAD + TEXT + LINE * j, TEXT))
        body.append(s.item(r['key'], (table_x, ry, table_w, height), p))
        ry += height
    cap = caption(result)
    strip_w2, strip_y = s.estimate(cap, 13) + 16, ry + 24
    out += body
    out.append(s.item('view', (left, strip_y, strip_w2, 28.0), [s.rounded(left, strip_y, strip_w2, 28.0, '#f8fafc', LINE_COLOUR, 6, 1), _text(cap, left + 8, strip_y + 19, 13, **{'font-weight': 600})]))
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
        first_rect = next((q for q in prims if q['kind'] == 'rect'), None)
        dx, dy = (bx - first_rect['bounds']['x'], note_y - first_rect['bounds']['y']) if first_rect else (0.0, 0.0)
        out.append(s.item(nt.id, (bx, note_y, 220.0, height), [move_prim(q, dx, dy) for q in prims] or [s.box(bx, note_y, 220.0, height, '#fff7d6', '#d4b84a', 1)]))
        note_y += height + 20
    return out, None
