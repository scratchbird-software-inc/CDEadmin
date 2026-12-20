##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Affinity grouping records, ``affinity.record@1`` (``rendering-affinity.md``, ``affinityRecord`` in ``graph-profiles.ts``, the blocks and checks in ``profiles/src/affinity.ts``,
the rules in ``AFFINITY-RULES.md``).

Group blocks in rows of four, each with a heading, a count line and a remark, and the notes as numbered cards stacked inside; the notes outside every group stand in a dashed
Ungrouped block. The drawing records what the author wrote: it never counts a pin as a vote, never ranks and never renumbers a note."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit

NOTE_KIND, GROUP_KIND, PER_ROW, UNGROUPED = 'note', 'group', 4, 'Ungrouped'
SLATE, LINE, PALE, AMBER, ROSE, SKY = '#64748b', '#94a3b8', '#cbd5e1', '#b45309', '#be123c', '#0369a1'
LEFT, TOP, PAD, CARD_W, GAP, CARD_PAD, TITLE, TITLE_LINE, SMALL, SMALL_LINE, NUM_LINE, MIN_CARD = 32.0, 64.0, 12.0, 200.0, 8.0, 10.0, 13.0, 17.0, 11.0, 14.0, 16.0, 48.0
HEAD_SIZE, HEAD_LINE_H, BLOCK_GAP, TAG_PAD, TAG_GAP = 14.0, 18.0, 16.0, 6.0, 4.0


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def _same(text: str) -> str:
    return text.strip().lower()


def _plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def caption(groups: int, notes: int, pins: int) -> str:
    return '%s, %s, %s' % (_plural(groups, 'group', 'groups'), _plural(notes, 'note', 'notes'), _plural(pins, 'pin', 'pins'))


def count_line(notes: int, also: int) -> str:
    return _plural(notes, 'note', 'notes') + (' (+%d also)' % also if also > 0 else '')


def names(value: Any) -> list[str]:
    """The names of an ``also`` text: split at commas, trimmed, empty names dropped, a name once (ignoring case)."""
    seen: set[str] = set()
    out: list[str] = []
    for part in _clean(value).split(','):
        name = part.strip()
        if name and _same(name) not in seen:
            seen.add(_same(name))
            out.append(name)
    return out


def _issue(code: str, message: str, key: str | None, error: bool = False, incomplete: bool = False) -> dict[str, Any]:
    # ``incomplete``: only missing, a warning in a draft and an error in a review (``scene.build_scene(review=True)``)
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key, **({'incomplete': True} if incomplete else {})}


def analyse(groups_in: Sequence[Mapping[str, Any]], notes_in: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """``computeAffinity``: the blocks, the counts and the diagnostics. Groups have ``key``, ``title``, ``kind``, ``note``, ``members``; notes ``key``, ``title``, ``kind``, ``also``,
    ``pin``, ``contributor``, ``members``."""
    issues: list[dict[str, Any]] = []
    group_keys = {g['key'] for g in groups_in}
    note_keys = {n['key'] for n in notes_in}
    by_key = {n['key']: n for n in notes_in}
    number_of = {n['key']: i + 1 for i, n in enumerate(notes_in)}
    for g in groups_in:
        kind = _clean(g.get('kind'))
        if kind and kind != GROUP_KIND:
            issues.append(_issue('DDN-AFFINITY-KIND', 'The kind of a group must be %s, and "%s" is not' % (GROUP_KIND, kind), g['key'], True))
    for n in notes_in:
        kind = _clean(n.get('kind'))
        if kind and kind != NOTE_KIND:
            issues.append(_issue('DDN-AFFINITY-KIND', 'The kind of a note must be %s, and "%s" is not' % (NOTE_KIND, kind), n['key'], True))
    nested: set[str] = set()
    for g in groups_in:
        for m in g.get('members') or []:
            if m in group_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-AFFINITY-NEST', 'A group cannot be inside another group: it is drawn as a group of its own, after the others; write it at the top level', m, True))
    for n in notes_in:
        for m in n.get('members') or []:
            if m in note_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-AFFINITY-NEST', 'A note cannot be inside another note: it is drawn after its holder; write it beside it', m, True))
            elif m in group_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-AFFINITY-NEST', 'A group cannot be inside a note: it is drawn as a group of its own; write it at the top level', m, True))
    holder: dict[str, str] = {}
    for g in groups_in:
        for m in g.get('members') or []:
            if m in note_keys and m not in holder:
                holder[m] = g['key']
    in_note: set[str] = set()
    for n in notes_in:
        for m in n.get('members') or []:
            if m in note_keys and m not in holder:
                in_note.add(m)
    placed: set[str] = set()

    def to_note(n: Mapping[str, Any]) -> dict[str, Any]:
        return {'key': n['key'], 'number': number_of[n['key']], 'text': _clean(n.get('title')), 'contributor': _clean(n.get('contributor')), 'pin': _clean(n.get('pin')),
                'also': names(n.get('also'))}

    def walk(key: str, into: list[dict[str, Any]]) -> None:
        if key in placed:
            return
        note = by_key.get(key)
        if note is None:
            return
        placed.add(key)
        into.append(to_note(note))
        for m in note.get('members') or []:
            if m in note_keys and m not in holder:
                walk(m, into)

    group_blocks: list[dict[str, Any]] = []
    for g in groups_in:
        notes: list[dict[str, Any]] = []
        for m in g.get('members') or []:
            if m in note_keys and holder.get(m) == g['key']:
                walk(m, notes)
        group_blocks.append({'key': g['key'], 'heading': _clean(g.get('title')), 'notes': notes, 'remark': _clean(g.get('note'))})
    loose: list[dict[str, Any]] = []
    for n in notes_in:
        if n['key'] not in holder and n['key'] not in in_note and n['key'] not in placed:
            walk(n['key'], loose)
    for n in notes_in:
        if n['key'] not in placed:
            walk(n['key'], loose)
    first_with_title: dict[str, int] = {}
    for i, b in enumerate(group_blocks):
        t = _same(b['heading'])
        if t and t not in first_with_title:
            first_with_title[t] = i
    also_counts = [0] * len(group_blocks)

    def check_also(note: Mapping[str, Any], own: int | None) -> None:
        for name in note['also']:
            at = first_with_title.get(_same(name))
            if at is None:
                issues.append(_issue('DDN-AFFINITY-ALSO', 'The also name "%s" matches no group: write the title of a group' % name, note['key']))
                continue
            if own is not None and _same(group_blocks[own]['heading']) == _same(name):
                issues.append(_issue('DDN-AFFINITY-ALSO', 'The also name "%s" is the group this note is already in: name another group' % name, note['key'], True))
                continue
            also_counts[at] += 1

    for i, b in enumerate(group_blocks):
        for n in b['notes']:
            check_also(n, i)
    for n in loose:
        check_also(n, None)
    blocks = [{'key': b['key'], 'heading': b['heading'], 'source': 'group', 'remark': b['remark'], 'notes': b['notes'], 'alsoCount': also_counts[i]} for i, b in enumerate(group_blocks)]
    if loose:
        blocks.append({'key': None, 'heading': UNGROUPED, 'source': 'ungrouped', 'remark': '', 'notes': loose, 'alsoCount': 0})
    every = [n for b in blocks for n in b['notes']]
    titles: set[str] = set()
    for b in group_blocks:
        t = _same(b['heading'])
        if not t:
            continue
        if t in titles:
            issues.append(_issue('DDN-AFFINITY-DUPLICATE', 'This group has the same title as an earlier group (ignoring capitals)', b['key']))
        titles.add(t)
    for b in group_blocks:
        seen: set[str] = set()
        for n in b['notes']:
            t = _same(n['text'])
            if not t:
                continue
            if t in seen:
                issues.append(_issue('DDN-AFFINITY-DUPLICATE', 'This note has the same text as an earlier note in the same group (ignoring capitals)', n['key']))
            seen.add(t)
    if not every:
        issues.append(_issue('DDN-AFFINITY-EMPTY', 'This record has no note yet: add the notes that were written', None))
    for b in group_blocks:
        if not b['notes']:
            issues.append(_issue('DDN-AFFINITY-EMPTY', 'This group has no note: put the notes written for this group inside it', b['key']))
    for n in loose:
        issues.append(_issue('DDN-AFFINITY-UNGROUPED', 'This note is in no group: write it inside a group', n['key'], incomplete=True))
    return {'blocks': blocks, 'groups': len(group_blocks), 'notes': len(every), 'pins': sum(1 for n in every if n['pin']), 'issues': issues}


def _widest(text: str, size: float) -> float:
    return max([0.0] + [kit.estimate(w, size) for w in text.split()])


def _card_layout(n: Mapping[str, Any], card_limit: float) -> dict[str, Any]:
    title = kit.wrap(n['text'], card_limit, TITLE)
    from_lines = kit.wrap('From: ' + n['contributor'], card_limit, SMALL) if n['contributor'] else []
    pin_lines = kit.wrap('Pin: ' + n['pin'], card_limit, SMALL) if n['pin'] else []
    tags = []
    for a in n['also']:
        lines = kit.wrap('also: ' + a, card_limit - 2 * TAG_PAD, SMALL)
        tags.append({'lines': lines, 'width': math.ceil(max(kit.estimate(l, SMALL) for l in lines)) + 2 * TAG_PAD, 'height': SMALL_LINE * len(lines) + 6})
    height = max(MIN_CARD, CARD_PAD + NUM_LINE + TITLE_LINE * len(title) + (4 + SMALL_LINE * len(from_lines) if from_lines else 0) + (4 + SMALL_LINE * len(pin_lines) if pin_lines else 0)
                 + (4 + sum(t['height'] for t in tags) + TAG_GAP * (len(tags) - 1) if tags else 0) + CARD_PAD)
    return {'note': n, 'title': title, 'from': from_lines, 'pin': pin_lines, 'tags': tags, 'height': height}


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _links = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    groups_in = [r for r in elements if r.role == 'container']
    notes_in = [r for r in elements if r.role == 'note']
    if not (objects or groups_in or notes_in):
        return None
    setting = lambda r: kit.section(r.props, 'x_affinity')
    result = analyse([{'key': g.id, 'title': kit.title_of(g), 'kind': setting(g).get('kind'), 'note': setting(g).get('note'), 'members': kit.member_ids(g)} for g in groups_in],
                     [{'key': n.id, 'title': kit.title_of(n), 'kind': setting(n).get('kind'), 'also': setting(n).get('also'), 'pin': setting(n).get('pin'),
                       'contributor': setting(n).get('contributor'), 'members': kit.member_ids(n)} for n in objects])
    diagnostics.extend(result['issues'])
    by_key = {o.id: o for o in objects}
    group_by_key = {g.id: g for g in groups_in}
    notes = [n for b in result['blocks'] for n in b['notes']]
    card_w = CARD_W
    for n in notes:
        texts = [(n['text'], TITLE, 0.0)]
        if n['contributor']:
            texts.append(('From: ' + n['contributor'], SMALL, 0.0))
        if n['pin']:
            texts.append(('Pin: ' + n['pin'], SMALL, 0.0))
        texts += [('also: ' + a, SMALL, 2 * TAG_PAD) for a in n['also']]
        for text, size, extra in texts:
            card_w = max(card_w, math.ceil(_widest(text, size)) + 2 * CARD_PAD + extra)
    block_w = card_w + 2 * PAD
    for b in result['blocks']:
        block_w = max(block_w, math.ceil(_widest(b['heading'], HEAD_SIZE)) + 2 * PAD, math.ceil(_widest(b['remark'], SMALL)) + 2 * PAD)
    card_w = block_w - 2 * PAD
    text_limit, card_limit = block_w - 2 * PAD, card_w - 2 * CARD_PAD
    layouts = []
    for block in result['blocks']:
        head = kit.wrap(block['heading'], text_limit, HEAD_SIZE) if block['heading'] else []
        remark = kit.wrap(block['remark'], text_limit, SMALL) if block['remark'] else []
        cards_top = CARD_PAD + HEAD_LINE_H * len(head) + 2 + SMALL_LINE + SMALL_LINE * len(remark) + 8
        cards = [_card_layout(n, card_limit) for n in block['notes']]
        layouts.append({'block': block, 'head': head, 'remark': remark, 'cards_top': cards_top, 'cards': cards,
                        'height': cards_top + sum(c['height'] for c in cards) + GAP * max(0, len(cards) - 1) + PAD})
    block_out: list[dict[str, Any]] = []
    card_out: list[dict[str, Any]] = []
    y = bottom = TOP
    right = LEFT + block_w
    for r in range(0, len(layouts), PER_ROW):
        row = layouts[r:r + PER_ROW]
        height = max(b['height'] for b in row)
        for c, layout in enumerate(row):
            block = layout['block']
            bx = LEFT + c * (block_w + BLOCK_GAP)
            right = max(right, bx + block_w)
            ungrouped = block['source'] == 'ungrouped'
            prims = [kit.rounded(bx, y, block_w, height, '#f8fafc', SLATE if ungrouped else PALE, 8, 1, '4 3' if ungrouped else None)]
            for j, text in enumerate(layout['head']):
                if text:
                    prims.append(kit.label(text, bx + PAD, y + CARD_PAD + HEAD_SIZE + HEAD_LINE_H * j, HEAD_SIZE, {'font-weight': 600}))
            count_y = y + CARD_PAD + HEAD_LINE_H * len(layout['head']) + 2 + SMALL
            prims.append(kit.label(count_line(len(block['notes']), block['alsoCount']), bx + PAD, count_y, SMALL, {'opacity': 0.75}))
            for j, text in enumerate(layout['remark']):
                prims.append(kit.label(text, bx + PAD, count_y + SMALL_LINE * (j + 1), SMALL, {'opacity': 0.7}))
            block_out.append(kit.item(block['key'] if block['key'] in group_by_key else 'view', kit.bounds(bx, y, block_w, height), prims))
            cy = y + layout['cards_top']
            for card in layout['cards']:
                n = card['note']
                cx, ch = bx + PAD, card['height']
                top = cy
                cy += ch + GAP
                if n['key'] not in by_key:
                    continue
                p = [kit.rounded(cx, top, card_w, ch, '#fffbeb', AMBER, 6, 1.5),
                     kit.label('#%d' % n['number'], cx + CARD_PAD, top + CARD_PAD + SMALL, SMALL, {'font-weight': 700, 'opacity': 0.75})]
                if n['pin']:
                    px, py = cx + card_w - CARD_PAD - 5, top + CARD_PAD
                    p += [kit.oval(px - 4, py, 8, 8, ROSE, ROSE, 1), kit.line((px, py + 8), (px, py + 14), ROSE, 1.5)]
                c2 = top + CARD_PAD + NUM_LINE
                for j, text in enumerate(card['title']):
                    if text:
                        p.append(kit.label(text, cx + CARD_PAD, c2 + TITLE + TITLE_LINE * j, TITLE))
                c2 += TITLE_LINE * len(card['title'])
                if card['from']:
                    p += [kit.label(t, cx + CARD_PAD, c2 + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.7}) for j, t in enumerate(card['from'])]
                    c2 += 4 + SMALL_LINE * len(card['from'])
                if card['pin']:
                    p += [kit.label(t, cx + CARD_PAD, c2 + 4 + SMALL + SMALL_LINE * j, SMALL, {'font-weight': 600}) for j, t in enumerate(card['pin'])]
                    c2 += 4 + SMALL_LINE * len(card['pin'])
                if card['tags']:
                    c2 += 4
                    for t in card['tags']:
                        p.append(kit.rounded(cx + CARD_PAD, c2, t['width'], t['height'], '#e0f2fe', SKY, 8, 1))
                        p += [kit.label(l, cx + CARD_PAD + TAG_PAD, c2 + 2 + SMALL + SMALL_LINE * j, SMALL) for j, l in enumerate(t['lines'])]
                        c2 += t['height'] + TAG_GAP
                card_out.append(kit.item(n['key'], kit.bounds(cx, top, card_w, ch), p))
        y += height + BLOCK_GAP
        bottom = y - BLOCK_GAP
    text = caption(result['groups'], result['notes'], result['pins'])
    wide = kit.estimate(text, 13) + 16
    strip = kit.item('view', kit.bounds(LEFT, bottom + 24, wide, 28),
                     [kit.rounded(LEFT, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, LEFT + 8, bottom + 24 + 19, 13, {'font-weight': 600})])
    return block_out + card_out + [strip] + kit.note_items(view, document, right + 24, TOP), None
