##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Brainstorm records, ``brain.record@1`` (``rendering-brainstorm.md``, ``brainRecord`` in ``graph-profiles.ts``, the blocks, checks and caption in ``profiles/src/brain.ts``,
the rules in ``BRAIN-RULES.md``).

A header band with the prompt, then blocks one below the other (the unlabelled block, the blocks of round text, the rounds), each with a heading and its ideas as cards, four to a
row. Nothing here ranks, groups or judges an idea; the only derived value is the caption."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit
from . import proc_sheets_common as sheets

IDEA_KIND, ROUND_KIND = 'idea', 'round'
STATUSES = ('kept', 'parked')
PER_ROW = 4
LEFT, TOP, PAD, CARD_W, GAP, CARD_PAD = 32.0, 64.0, 12.0, 200.0, 12.0, 10.0
TITLE, TITLE_LINE, SMALL, SMALL_LINE, HEAD_LINE, MIN_CARD = 13.0, 17.0, 11.0, 14.0, 16.0, 48.0
HEAD_SIZE, HEAD_LINE_H, BLOCK_GAP, PROMPT, PROMPT_LINE = 14.0, 18.0, 16.0, 16.0, 20.0
INK, SLATE, LINE, PALE, BLUE, AMBER = '#1e293b', '#64748b', '#94a3b8', '#cbd5e1', '#1d4ed8', '#b45309'


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def caption(ideas: int, rounds: int, parked: int) -> str:
    def plural(n: int, one: str, many: str) -> str:
        return '%d %s' % (n, one if n == 1 else many)
    return '%s in %s (%d parked)' % (plural(ideas, 'idea', 'ideas'), plural(rounds, 'round', 'rounds'), parked)


def _issue(code: str, message: str, key: str | None = None, error: bool = False, incomplete: bool = False) -> dict[str, Any]:
    # An incomplete record (the prompt) is a warning while the file is a draft; a wrong value is always an error.
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key if key is not None else 'view', **({'incomplete': True} if incomplete else {})}


def analyse(rounds_in: Sequence[Mapping[str, Any]], ideas_in: Sequence[Mapping[str, Any]], prompt_in: Any) -> dict[str, Any]:
    """``computeBrain``. A round has ``key``, ``title``, ``kind`` and ``members``; an idea has ``key``, ``title``, ``kind``, ``contributor``, ``round``, ``note``, ``status``, ``members``."""
    issues: list[dict[str, Any]] = []
    prompt = clean(prompt_in)
    if not prompt:
        issues.append(_issue('DDN-BRAIN-PROMPT', 'This record has no prompt: write the question the group was asked as the view option prompt', incomplete=True))
    round_keys = {r['key'] for r in rounds_in}
    idea_keys = {i['key'] for i in ideas_in}
    by_key = {i['key']: i for i in ideas_in}
    for r in rounds_in:
        kind = clean(r.get('kind'))
        if kind and kind != ROUND_KIND:
            issues.append(_issue('DDN-BRAIN-KIND', 'The kind of a round must be %s, and "%s" is not' % (ROUND_KIND, kind), r['key'], True))
    for i in ideas_in:
        kind = clean(i.get('kind'))
        if kind and kind != IDEA_KIND:
            issues.append(_issue('DDN-BRAIN-KIND', 'The kind of an idea must be %s, and "%s" is not' % (IDEA_KIND, kind), i['key'], True))
    nested: set[str] = set()
    for r in rounds_in:
        for m in r['members']:
            if m in round_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-BRAIN-NEST', 'A round cannot be inside another round: it is drawn as a round of its own, after the others; write it at the top level', m, True))
    for i in ideas_in:
        for m in i.get('members') or []:
            if m in idea_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-BRAIN-NEST', 'An idea cannot be inside another idea: it is drawn after its holder; write it beside it', m, True))
            elif m in round_keys and m not in nested:
                nested.add(m)
                issues.append(_issue('DDN-BRAIN-NEST', 'A round cannot be inside an idea: it is drawn as a round of its own; write it at the top level', m, True))
    holder: dict[str, str] = {}
    for r in rounds_in:
        for m in r['members']:
            if m in idea_keys and m not in holder:
                holder[m] = r['key']
    in_idea: set[str] = set()
    for i in ideas_in:
        for m in i.get('members') or []:
            if m in idea_keys and m not in holder:
                in_idea.add(m)
    placed: set[str] = set()

    def to_idea(i: Mapping[str, Any]) -> dict[str, Any]:
        status = clean(i.get('status'))
        return {'key': i['key'], 'text': clean(i['title']), 'contributor': clean(i.get('contributor')), 'note': clean(i.get('note')), 'status': status, 'parked': status == 'parked'}

    def walk(key: str, into: list[dict[str, Any]]) -> None:
        if key in placed:
            return
        idea = by_key.get(key)
        if idea is None:
            return
        placed.add(key)
        into.append(to_idea(idea))
        for m in idea.get('members') or []:
            if m in idea_keys and m not in holder:
                walk(m, into)

    container_blocks: list[dict[str, Any]] = []
    for r in rounds_in:
        ideas: list[dict[str, Any]] = []
        for m in r['members']:
            if m in idea_keys and holder.get(m) == r['key']:
                walk(m, ideas)
        container_blocks.append({'key': r['key'], 'heading': clean(r['title']), 'source': 'container', 'ideas': ideas})
    plain: list[dict[str, Any]] = []
    by_text: dict[str, list[dict[str, Any]]] = {}
    for i in ideas_in:
        if i['key'] in holder or i['key'] in in_idea or i['key'] in placed:
            continue
        text = clean(i.get('round'))
        walk(i['key'], by_text.setdefault(text, []) if text else plain)
    for i in ideas_in:
        if i['key'] not in placed:
            walk(i['key'], plain)
    loose: list[dict[str, Any]] = []
    if plain:
        loose.append({'key': None, 'heading': '', 'source': 'unlabelled', 'ideas': plain})
    for text, ideas in by_text.items():
        loose.append({'key': None, 'heading': text, 'source': 'text', 'ideas': ideas})
    blocks = [*loose, *container_blocks]
    every = [i for b in blocks for i in b['ideas']]
    for idea in every:
        if idea['status'] and idea['status'] not in STATUSES:
            issues.append(_issue('DDN-BRAIN-STATUS', 'The status "%s" is not kept or parked: it is drawn as written' % idea['status'], idea['key']))
    if not every:
        issues.append(_issue('DDN-BRAIN-EMPTY', 'This record has no idea yet: add the ideas that were written'))
    for b in container_blocks:
        if not b['ideas'] and b['key']:
            issues.append(_issue('DDN-BRAIN-EMPTY', 'This round has no idea: put the ideas written in this round inside it', b['key']))
    seen: set[str] = set()
    for idea in every:
        same = idea['text'].lower()
        if not same:
            continue
        if same in seen:
            issues.append(_issue('DDN-BRAIN-DUPLICATE', 'This idea has the same text as an earlier idea (ignoring capitals)', idea['key']))
        seen.add(same)
    return {'prompt': prompt, 'blocks': blocks, 'ideas': len(every), 'rounds': sum(1 for b in blocks if b['source'] != 'unlabelled'),
            'parked': sum(1 for i in every if i['parked']), 'issues': issues}


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _links = kit.selected_records(view, document)
    objects = [e for e in elements if e.role == 'object']
    rounds_in = [e for e in elements if e.role == 'container']
    setting = lambda r: kit.section(r.props, 'x_brain')
    result = analyse([{'key': c.id, 'title': kit.title_of(c), 'kind': setting(c).get('kind'), 'members': kit.member_ids(c)} for c in rounds_in],
                     [{'key': n.id, 'title': kit.title_of(n), 'kind': setting(n).get('kind'), 'contributor': setting(n).get('contributor'), 'round': setting(n).get('round'),
                       'note': setting(n).get('note'), 'status': setting(n).get('status'), 'members': kit.member_ids(n)} for n in objects],
                     kit.option(view, 'prompt'))
    diagnostics.extend(result['issues'])
    if not (objects or rounds_in or any(e.role == 'note' for e in elements)):
        return None
    items = draw(view, elements, result, {c.id for c in rounds_in}, {n.id for n in objects})
    return (items, None) if items else None


def draw(view: parse.Record, elements: Sequence[parse.Record], result: Mapping[str, Any], round_ids: set[str], idea_ids: set[str]) -> list[dict[str, Any]]:
    est, wrap = kit.estimate, kit.wrap

    def widest(text: str, size: float) -> float:
        return max([0.0] + [est(w, size) for w in text.split()])

    def details_of(idea: Mapping[str, Any]) -> list[str]:
        return [t for t in ('From: ' + idea['contributor'] if idea['contributor'] else '', idea['note']) if t]

    blocks = result['blocks']
    every = [i for b in blocks for i in b['ideas']]
    card_w = CARD_W
    for i in every:
        for text, size in [(i['text'], TITLE), (i['status'], SMALL), *[(d, SMALL) for d in details_of(i)]]:
            card_w = max(card_w, math.ceil(widest(text, size)) + 2 * CARD_PAD)
    block_w = PER_ROW * card_w + (PER_ROW - 1) * GAP + 2 * PAD
    for text, size in [(result['prompt'], PROMPT), *[(b['heading'], HEAD_SIZE) for b in blocks]]:
        block_w = max(block_w, math.ceil(widest(text, size)) + 2 * PAD)
    left, top = LEFT, TOP
    text_limit, card_limit = block_w - 2 * PAD, card_w - 2 * CARD_PAD
    y = top
    out: list[dict[str, Any]] = []
    lab = kit.label
    if result['prompt']:
        lines = wrap(result['prompt'], text_limit, PROMPT)
        h = CARD_PAD + HEAD_LINE + PROMPT_LINE * len(lines) + CARD_PAD
        prims = [kit.rounded(left, y, block_w, h, '#eff6ff', BLUE, 8, 1.5), lab('Prompt', left + PAD, y + CARD_PAD + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75})]
        prims += [lab(ln, left + PAD, y + CARD_PAD + HEAD_LINE + PROMPT + PROMPT_LINE * j, PROMPT, {'font-weight': 700}) for j, ln in enumerate(lines) if ln]
        out.append(kit.item('view', kit.bounds(left, y, block_w, h), prims))
        y += h + BLOCK_GAP
    block_items: list[dict[str, Any]] = []
    card_items: list[dict[str, Any]] = []
    bottom = y - (BLOCK_GAP if result['prompt'] else 0)
    right = left + block_w
    for block in blocks:
        head_lines = wrap(block['heading'], text_limit, HEAD_SIZE) if block['heading'] else []
        head_h = CARD_PAD + HEAD_LINE_H * len(head_lines) + 6 if head_lines else 0.0
        cards_top = y + (head_h + 4 if head_lines else PAD)
        cards = []
        for idea in block['ideas']:
            title_lines = wrap(idea['text'], card_limit, TITLE)
            small = [ln for d in details_of(idea) for ln in wrap(d, card_limit, SMALL)]
            height = max(MIN_CARD, CARD_PAD + (HEAD_LINE if idea['status'] else 0) + TITLE_LINE * len(title_lines) + (4 + SMALL_LINE * len(small) if small else 0) + CARD_PAD)
            cards.append((idea, title_lines, small, height))
        placed: list[tuple[Any, tuple[float, float, float, float]]] = []
        row_top = cards_top
        for r in range(0, (len(cards) + PER_ROW - 1) // PER_ROW):
            row = cards[r * PER_ROW:(r + 1) * PER_ROW]
            height = max(c[3] for c in row)
            for c, card in enumerate(row):
                placed.append((card, (left + PAD + c * (card_w + GAP), row_top, card_w, height)))
            row_top += height + GAP
        block_bottom = (row_top - GAP if cards else cards_top - 4) + PAD
        bh = block_bottom - y
        prims = [kit.rounded(left, y, block_w, bh, '#f8fafc', PALE, 8, 1)]
        prims += [lab(ln, left + PAD, y + CARD_PAD + HEAD_SIZE + HEAD_LINE_H * j, HEAD_SIZE, {'font-weight': 600}) for j, ln in enumerate(head_lines) if ln]
        target = block['key'] if block['key'] in round_ids else 'view'
        block_items.append(kit.item(target, kit.bounds(left, y, block_w, bh), prims))
        for (idea, title_lines, small, _h), (x, cy, w, h) in placed:
            if idea['key'] not in idea_ids:
                continue
            parked = idea['parked']
            p = [kit.rounded(x, cy, w, h, '#f8fafc' if parked else '#fffbeb', SLATE if parked else AMBER, 6, 1.5, '4 3' if parked else None)]
            c = cy + CARD_PAD
            if idea['status']:
                p.append(lab(idea['status'], x + CARD_PAD, c + SMALL, SMALL, {'font-weight': 600, 'opacity': 0.75}))
                c += HEAD_LINE
            p += [lab(ln, x + CARD_PAD, c + TITLE + TITLE_LINE * j, TITLE) for j, ln in enumerate(title_lines) if ln]
            c += TITLE_LINE * len(title_lines)
            p += [lab(ln, x + CARD_PAD, c + 4 + SMALL + SMALL_LINE * j, SMALL, {'opacity': 0.7}) for j, ln in enumerate(small)]
            card_items.append(kit.item(idea['key'], kit.bounds(x, cy, w, h), p))
        y = block_bottom + BLOCK_GAP
        bottom = block_bottom
    text = caption(result['ideas'], result['rounds'], result['parked'])
    wide = est(text, 13) + 16
    strip = kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                     [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), lab(text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})])
    return [*out, *block_items, *card_items, strip, *sheets.placed_notes(view, elements, [e for e in elements if e.role == 'note'], right + 24, top)]
