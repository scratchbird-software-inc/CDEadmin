##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Capability development plans, ``capability.plan@1`` (``rendering-capability-plan.md``, the rules in ``CAPABILITY-PLAN-RULES.md``).

One panel for each capability in the order written (its description, the scale of levels the author named with the current level and the target, its evidence
and its actions), then the table of the gaps and the counts. Levels, targets and gaps are the author's assessment and the picture says so: nothing is scored,
ranked or certified."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_planning_common as p
from . import proc_shared_lii as s
from .proc_support import clean_text, widest_word, wrap_text

STATUSES = ('planned', 'in-progress', 'done', 'dropped')
SENTENCE = "Author's assessment: the levels, the current and target levels and the gaps are as written by the author; nothing is scored or certified."
RULE = 'Gap is the position of the target minus the position of the current level in the scale; the action counts are of the actions whose status is read.'
TABLE, EVERY, NO_TEXT, NO_TITLE, NONE = 'Gap, evidence and actions for each capability', 'All capabilities', 'no text', 'no title', 'None written'
COLUMNS = ('Gap', 'Evidence', *STATUSES, 'Actions')
OUTLINE = {'planned': '#94a3b8', 'in-progress': '#3b82f6', 'done': '#16a34a', 'dropped': '#7c3aed'}
LIGHT = {'planned': '#e2e8f0', 'in-progress': '#dbeafe', 'done': '#dcfce7', 'dropped': '#ede9fe', 'heavy': '#e2e8f0', 'shaded': '#dbeafe', 'marker': '#1e293b'}
DARK = {'planned': '#16233a', 'in-progress': '#1e3a5f', 'done': '#1a3d2b', 'dropped': '#2e1f5b', 'heavy': '#16233a', 'shaded': '#1e3a5f', 'marker': '#94a3b8'}
NOTE_W, NOTE_WRAP, MARKER_H, CARD_GAP, PANEL_GAP = 480.0, 468.0, 22.0, 8.0, 16.0
SEMI = {'font-weight': 600}


def read_scale(text: str) -> tuple[list[str], str]:
    """The names of the scale, or none and the reason it is not read."""
    names = [n.strip() for n in text.split(';')]
    if not all(names):
        return [], 'A level of the scale has no name'
    if not 2 <= len(names) <= 9:
        return [], 'The scale must have from 2 to 9 levels'
    if len({p.fold(n) for n in names}) < len(names):
        return [], 'A level of the scale is written twice'
    return names, ''


def analyse(elements: Sequence[parse.Record], options: Mapping[str, Any], issues: p.Issues) -> dict[str, Any]:
    """The scale, the capabilities with their gaps, cards and counts, and the lines of what is not drawn."""
    held = p.Holding(elements)
    meta = {e.id: p.setting(e, 'x_capability') for e in (*held.containers, *held.objects)}
    written = s.text_of(options.get('levels'))
    levels: list[str] = []
    not_drawn: list[str] = []
    if written:
        levels, why = read_scale(written)
        if why:
            issues.wrong('LEVELS', '%s: the scale is not read' % why)
            not_drawn.append('Levels not read: ' + written)
    else:
        issues.missing('LEVELS', 'No scale of levels is written (levels)')
    position = {p.fold(n): k for k, n in enumerate(levels, 1)}
    for key in held.nested:
        issues.wrong('OUTSIDE', 'A capability cannot be inside a capability', key)
    for key in held.inside_object:
        issues.wrong('OUTSIDE', 'Nothing can be inside evidence or an action', key)
    if not held.containers:
        issues.warn('EMPTY', 'No capability is written')
    capabilities: list[dict[str, Any]] = []
    notes: list[str] = []
    for c in held.containers:
        x, title = meta[c.id], s.text_of(c.props.get('title'))
        kind = clean_text(x.get('kind'))
        if kind and kind != 'capability':
            issues.wrong('CAPABILITY', 'The kind of a container must be capability', c.id)
        if not title:
            issues.missing('CAPABILITY', 'This capability has no title', c.id)
        at, said = [], []
        for name, word in (('current', 'current level'), ('target', 'target')):
            level = clean_text(x.get(name))
            place = position.get(p.fold(level)) if level else None
            if not level:
                issues.missing('CAPABILITY', 'This capability has no %s' % word, c.id)
            elif levels and place is None:
                issues.wrong('CAPABILITY', 'The %s "%s" is not a level of the scale' % (word, level), c.id)
            at.append(place)
            said.append((level or 'not written') + (' (not a level of the scale)' if level and levels and place is None else ''))
        gap = at[1] - at[0] if at[0] and at[1] else None
        line = 'Current: %s. Target: %s. ' % tuple(said) + (
            'Gap: not computed (the current level and the target must both be levels of the scale).' if gap is None
            else 'Gap: %d %s (position %d minus position %d).' % (gap, 'level' if abs(gap) == 1 else 'levels', at[1], at[0]))
        name = title or NO_TITLE
        evidence: list[dict[str, Any]] = []
        actions: list[dict[str, Any]] = []
        counts = dict.fromkeys(STATUSES, 0)
        for o in held.held[c.id]:
            y, text = meta[o.id], s.text_of(o.props.get('title'))
            what = clean_text(y.get('kind'))
            if what == 'evidence':
                source = clean_text(y.get('source'))
                for part, word in ((text, 'text'), (source, 'source')):
                    if not part:
                        issues.missing('EVIDENCE', 'This evidence has no %s' % word, o.id)
                evidence.append({'text': text, 'parts': ['Source: ' + (source or 'not written')], 'status': None, 'note': clean_text(y.get('note'))})
            elif what == 'action':
                owner, due, status = (clean_text(y.get(n)) for n in ('owner', 'due', 'status'))
                for part, word in ((text, 'text'), (owner, 'owner'), (due, 'due'), (status, 'status')):
                    if not part:
                        issues.missing('ACTION', 'This action has no %s' % word, o.id)
                if status in counts:
                    counts[status] += 1
                else:
                    if status:
                        issues.wrong('ACTION', 'The status "%s" is not one of %s' % (status, ', '.join(STATUSES)), o.id)
                    not_drawn.append('Not counted (status not %s): %s' % ('read: ' + status if status else 'written', text or NO_TEXT))
                actions.append({'text': text, 'status': status if status in counts else '', 'note': clean_text(y.get('note')),
                                'parts': ['Owner: ' + (owner or 'not written'), 'Due: ' + (due or 'not written'),
                                          'Status: ' + (status + ('' if status in counts else ' (not read)') if status else 'not written')]})
            elif what:
                issues.wrong('KIND', 'The kind of an element inside a capability must be evidence or action', o.id)
                not_drawn.append('%s (kind written: %s)' % (text or NO_TEXT, what))
            else:
                issues.missing('KIND', 'This element has no kind: it is not read', o.id)
                not_drawn.append('No kind written: ' + (text or NO_TEXT))
        if not evidence and not actions:
            issues.warn('EMPTY', 'This capability has no evidence and no action', c.id)
        for items, fallback in ((evidence, 'evidence'), (actions, 'an action')):
            notes += ['%s, %s: %s' % (name, i['text'] or fallback, i['note']) for i in items if i['note']]
        capabilities.append({'key': c.id, 'title': name, 'description': clean_text(x.get('note')), 'at': at, 'gap': gap, 'line': line, 'evidence': evidence,
                             'actions': actions,
                             'counts': counts})
    for key, title in p.repeated_titles((c.id, s.text_of(c.props.get('title'))) for c in held.containers):
        issues.warn('CAPABILITY', 'Two capabilities have the same title: %s' % title, key)
    for o in held.objects:
        if o.id not in held.holder:
            if o.id not in held.inside_object:
                issues.wrong('OUTSIDE', 'Evidence and actions must stand inside a capability', o.id)
            what = clean_text(meta[o.id].get('kind'))
            not_drawn.append('Outside every capability, not read%s: %s' % (' as ' + what if what else '', s.text_of(o.props.get('title')) or NO_TEXT))
    sizes = [(len(c['evidence']), len(c['actions'])) for c in capabilities]
    return {'levels': levels, 'capabilities': capabilities, 'notes': notes, 'not_drawn': not_drawn,
            'caption': ', '.join((p.count_text(len(capabilities), 'capability', 'capabilities'),
                                  p.count_text(sum(e for e, _a in sizes), 'evidence item', 'evidence items'),
                                  p.count_text(sum(a for _e, a in sizes), 'action', 'actions')))}


def _card(card: Mapping[str, Any], x: float, y: float, w: float, tone: Mapping[str, str]) -> tuple[dict[str, Any], float]:
    title = wrap_text(card['text'] or NO_TEXT, w - 18, 12)
    parts = [ln for part in card['parts'] for ln in wrap_text(part, w - 18, 11)]
    h = 16.0 + 15 * len(title) + 14 * len(parts)
    status = card['status']
    if status is None:                                                       # a piece of evidence
        prims, stripe = [p.cell(x, y, w, h)], '#0077b6'
    elif status:
        stripe = OUTLINE[status]
        prims = [p.cell(x, y, w, h, tone[status], stripe, 1.5)]
    else:
        stripe = '#94a3b8'
        prims = [s.rounded(x, y, w, h, p.PLAIN, stripe, 4, 1.5, '4 3')]
    prims += [s.box(x, y + 1, 6, h - 2, stripe, stripe, 1), *p.rows(title, x + 12, y + 6, 12, 15, **p.BOLD),
              *p.rows(parts, x + 12, y + 10 + 15 * len(title), 11, 14)]
    return s.item('view', (x, y, w, h), prims), h


def _panel(c: Mapping[str, Any], levels: Sequence[str], y: float, panel_w: float, col_w: float, level_w: float, strip_h: float, tone: Mapping[str, str]
           ) -> tuple[list[dict[str, Any]], float]:
    left, x = p.LEFT, p.LEFT + 12
    title = wrap_text(c['title'], panel_w - 24, 13)
    head_h = max(32.0, 12.0 + 17 * len(title))
    prims = [p.cell(left, y, panel_w, head_h, tone['heavy'], p.LINE, 1.5, 8), *p.rows(title, x, y + 6, 13, 17, **p.BOLD)]
    at = y + head_h + 8
    if c['description']:
        lines = wrap_text(c['description'], panel_w - 24, 11)
        prims += p.rows(lines, x, at, 11, 14)
        at += 14 * len(lines) + 8
    if levels:
        known = [k for k in c['at'] if k]
        for k, name in enumerate(levels, 1):
            shaded = bool(known) and min(known) <= k <= max(known)
            cx = x + level_w * (k - 1)
            prims += [p.cell(cx, at, level_w, strip_h, tone['shaded'] if shaded else p.PLAIN),
                      *p.rows(wrap_text(name, level_w - 12, 11), cx + level_w / 2, at + 6, 11, 14, **p.MIDDLE)]
        at += strip_h
        for place, word, fill, width in ((c['at'][0], 'Current', tone['marker'], 1), (c['at'][1], 'Target', '#ffffff', 2)):
            if place:
                cx = x + level_w * (place - 1)
                prims += [s.oval(cx + 8, at + 6, 10, 10, fill, tone['marker'], width), s.label(word, cx + 24, at + 15, 11)]
            at += MARKER_H
        at += 8
    lines = wrap_text(c['line'], panel_w - 24, 12)
    prims += p.rows(lines, x, at, 12, 15, **SEMI)
    at += 15 * len(lines) + 8
    second = left + 24 + col_w
    prims += [s.label('Evidence', x, at + 12, 12, **p.BOLD), s.label('Actions', second, at + 12, 12, **p.BOLD)]
    at += 21
    cards: list[dict[str, Any]] = []
    tallest = 0.0
    for cx, items in ((x, c['evidence']), (second, c['actions'])):
        cy = at
        for entry in items:
            item, h = _card(entry, cx, cy, col_w, tone)
            cards.append(item)
            cy += h + CARD_GAP
        if items:
            tallest = max(tallest, cy - CARD_GAP - at)
        else:
            prims.append(s.label(NONE, cx, at + 11, 11))
            tallest = max(tallest, 14.0)
    h = at - y + tallest + 12
    box = p.cell(left, y, panel_w, h, p.CAPTION_FILL, p.LINE, 1.5, 8)
    return [s.item('view', (left, y, panel_w, h), [box, *prims]), *cards], h


def _table(capabilities: Sequence[Mapping[str, Any]], y: float, tone: Mapping[str, str]) -> tuple[list[dict[str, Any]], float, float]:
    """The table of the gaps and the counts, its width and its bottom."""
    rows = [(c['title'], ['-' if c['gap'] is None else str(c['gap']), str(len(c['evidence'])), *(str(n) for n in c['counts'].values()),
                          str(sum(c['counts'].values()))])
            for c in capabilities]
    sums = ['-', *(str(sum(int(cells[k]) for _name, cells in rows)) for k in range(1, len(COLUMNS)))]
    rows.append((EVERY, sums))
    name_w = max(120.0, 12.0 + max(widest_word('Capability', 11), *(widest_word(name, 12) for name, _cells in rows)))
    col_w = max(56.0, 12.0 + max(*(widest_word(t, 11) for t in COLUMNS), *(p.whole(t, 12) for _name, cells in rows for t in cells)))
    wide = name_w + col_w * len(COLUMNS)
    left = p.LEFT
    at = [left + name_w + col_w * k for k in range(len(COLUMNS))]
    out = [s.item('view', (left, y, p.whole(TABLE, 13), 15.0), [s.label(TABLE, left, y + 13, 13, **p.BOLD)])]
    y += 21
    heads = [wrap_text(t, col_w - 12, 11) for t in COLUMNS]
    h = max(24.0, 12.0 + 14 * max(len(t) for t in heads))
    prims = [p.cell(left, y, name_w, h, p.HEAD_FILL), s.label('Capability', left + 6, y + 17, 11, **p.BOLD)]
    for x, lines in zip(at, heads):
        prims += [p.cell(x, y, col_w, h, p.HEAD_FILL), *p.rows(lines, x + col_w / 2, y + 6, 11, 14, **p.MIDDLE, **p.BOLD)]
    out.append(s.item('view', (left, y, wide, h), prims))
    y += h
    for k, (name, cells) in enumerate(rows, 1):
        last = k == len(rows)
        look = (tone['heavy'], p.LINE, 1.5) if last else (p.PLAIN, p.PALE, 1)
        lines = wrap_text(name, name_w - 12, 12)
        h = max(28.0, 12.0 + 15 * len(lines))
        prims = [p.cell(left, y, name_w, h, *look), *p.rows(lines, left + 6, y + 6, 12, 15, **(p.BOLD if last else SEMI))]
        for x, title, text in zip(at, COLUMNS, cells):
            prims += [p.cell(x, y, col_w, h, *look), s.label(text, x + col_w / 2, y + h / 2 + 4, 12, **p.MIDDLE,
                                                             **(p.BOLD if last or title in ('Gap', 'Actions') else {}))]
        out.append(s.item('view', (left, y, wide, h), prims))
        y += h
    lines = wrap_text(RULE, max(wide, 360.0) - 12, 11)
    out.append(s.item('view', (left, y + 8, max(wide, 360.0), 14.0 * len(lines)), p.rows(lines, left, y + 8, 11, 14)))
    return out, wide, y + 8 + 14 * len(lines)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    result = analyse(elements, s.options(view), p.Issues('SBN-CAPABILITY-', view.id, diagnostics))
    if not elements:
        return None
    tone = DARK if p.is_dark(view) else LIGHT
    caption, caption_w = p.caption(result['caption'])
    levels, capabilities = result['levels'], result['capabilities']
    sentence = wrap_text(SENTENCE, NOTE_WRAP, 11)
    y = p.TOP + p.CAPTION_H + 6
    out = [caption, s.item('view', (p.LEFT, y, NOTE_W, 14.0 * len(sentence)), p.rows(sentence, p.LEFT, y, 11, 14))]
    bottom = y + 14 * len(sentence)
    wide = max(caption_w, NOTE_W)
    if capabilities:
        cards = [i for c in capabilities for i in (*c['evidence'], *c['actions'])]
        col_w = max([220.0, *(18.0 + max(widest_word(i['text'] or NO_TEXT, 12), *(widest_word(t, 11) for t in i['parts'])) for i in cards)])
        level_w = max([96.0, *(12.0 + widest_word(n, 11) for n in levels)])
        strip_h = max([28.0, *(12.0 + 14 * len(wrap_text(n, level_w - 12, 11)) for n in levels)])
        words = (max(widest_word(c['title'], 13), widest_word(c['description'], 11), widest_word(c['line'], 12)) for c in capabilities)
        panel_w = max(24 + len(levels) * level_w, 2 * col_w + 36, *(24.0 + w for w in words))
        y = bottom + p.GAP
        for c in capabilities:
            items, h = _panel(c, levels, y, panel_w, col_w, level_w, strip_h, tone)
            out += items
            bottom = y + h
            y = bottom + PANEL_GAP
        items, table_w, bottom = _table(capabilities, bottom + 24, tone)
        out += items
        wide = max(wide, panel_w, table_w)
    items, _bottom = p.listings((('Notes', result['notes']), ('Not drawn', result['not_drawn'])), bottom, wide)
    return [*out, *items, *p.notes(view, elements, wide)], None
