##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Daily progress boards, ``daily.board@1`` (``rendering-daily.md``; ``dailyBoard`` in ``graph-profiles.ts``, rules in ``DAILY-RULES.md``).

A header band with the sprint goal and the day, three columns of cards ("Work in progress", "Impediments", "Updates", and "Unsorted" when an entry has no valid kind),
plain lines from impediments to the work they block, and a caption. Every size is a fixed number or the label estimate of ``rendering-labels.md``, section 2."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from . import parse
from . import proc_agile_common as c
from .proc_support import make_issue

COL_W, GAP, PAD, CPAD, HEAD, CARD_GAP, MIN_CARD, MARK_W, EMPTY, DAY_MAX, BAND_GAP = 240.0, 24.0, 10.0, 8.0, 32.0, 8.0, 44.0, 22.0, 40.0, 300.0, 20.0
CARD_W = COL_W - 2 * CPAD
SLATE, LINE_, RED, GREEN, BLUE, PALE, RULE, PALE_BLUE = '#64748b', '#94a3b8', '#b91c1c', '#15803d', '#1d4ed8', '#f8fafc', '#cbd5e1', '#eff6ff'
KINDS = (('work', 'Work in progress'), ('impediment', 'Impediments'), ('update', 'Updates'))


@dataclass
class _Entry:
    record: parse.Record
    title: str
    kind: str
    state: str
    owner: str
    note: str
    raised: str
    status: str


@dataclass
class _Card:
    entry: _Entry
    title_lines: list[str]
    small: list[str]
    height: float


def _cards(entries: list[_Entry]) -> list[_Card]:
    out = []
    for e in entries:
        title_lines = c.wrap(e.title, CARD_W - 2 * PAD - (MARK_W if e.kind == 'impediment' else 0), 14)
        status_word = {'open': 'Open', 'resolved': 'Resolved'}.get(e.status, '')
        lines: list[str] = []
        if e.kind == 'work' and e.state:
            lines.append('State: ' + e.state)
        if e.kind == 'impediment':
            joined = ', '.join(p for p in (status_word, ('raised ' if status_word else 'Raised ') + e.raised if e.raised else '') if p)
            if joined:
                lines.append(joined)
        if e.owner:
            lines.append('Owner: ' + e.owner)
        if e.note:
            lines.append(e.note)
        small = [w for line in lines for w in c.wrap(line, CARD_W - 2 * PAD, 11)]
        out.append(_Card(e, title_lines, small, max(MIN_CARD, PAD + 18 * len(title_lines) + (4 + 14 * len(small) if small else 0) + PAD)))
    return out


def _plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def _issues(view: parse.Record, document: Mapping[str, Any], objects: list[parse.Record], entries: list[_Entry]) -> list[dict[str, Any]]:
    """``computeDaily`` issues with the severities of ``completeProfileDiagnostics``: a missing goal or kind is ``incomplete`` (warning in a draft, error in a review);
    an unknown kind and a link not from an impediment to a work item are errors; the rest warnings."""
    out: list[dict[str, Any]] = []
    if not c.option(view, 'sprint_goal'):
        out.append(make_issue('DDN-DAILY-GOAL', 'A daily board needs a sprint goal: set the view option sprint_goal', None, incomplete=True))
    for n, e in zip(objects, entries):
        x = c.settings(n, 'x_daily')
        written, status = c.text_field(x, 'kind'), c.text_field(x, 'status')
        if not written:
            out.append(make_issue('DDN-DAILY-KIND', 'This entry has no kind: set x_daily.kind to work, impediment or update', n.id, incomplete=True))
        elif not e.kind:
            out.append(make_issue('DDN-DAILY-KIND', 'kind is work, impediment or update, and "%s" is none of them' % written, n.id, error=True))
        if status:
            if e.kind and e.kind != 'impediment':
                out.append(make_issue('DDN-DAILY-STATUS', 'A status is read on an impediment only', n.id))
            elif status not in ('open', 'resolved'):
                out.append(make_issue('DDN-DAILY-STATUS', 'status is open or resolved; any other word draws no mark', n.id))
        if e.status == 'open' and not e.raised:
            out.append(make_issue('DDN-DAILY-STALE', 'This open impediment says nothing about when it was raised: set raised', n.id))
    by_key = {e.record.id: e for e in entries}
    seen: set[tuple[str, str]] = set()
    for rel in c.selected_relations(view, document):
        if len(rel.endpoints) < 2 or rel.endpoints[0] not in by_key or rel.endpoints[1] not in by_key or (rel.endpoints[0], rel.endpoints[1]) in seen:
            continue
        seen.add((rel.endpoints[0], rel.endpoints[1]))
        a, z = by_key[rel.endpoints[0]], by_key[rel.endpoints[1]]
        if a.kind != 'impediment':
            out.append(make_issue('DDN-DAILY-LINK', 'A link starts at an impediment and ends at the work item it blocks, and this one starts at something else', rel.endpoints[0], error=True))
        elif z.kind != 'work':
            out.append(make_issue('DDN-DAILY-LINK', 'A link starts at an impediment and ends at the work item it blocks, and this one ends at something else', rel.endpoints[1], error=True))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen = c.chosen_elements(view, document)
    ink = c.text_colour(view)
    objects = [n for n in chosen if n.role == 'object']
    owner = objects[0] if objects else (chosen[0] if chosen else None)
    out: list[dict[str, Any]] = []
    if owner is None:
        return out, None
    entries = []
    for n in objects:
        x = c.settings(n, 'x_daily')
        kind = c.text_field(x, 'kind')
        kind = kind if kind in ('work', 'impediment', 'update') else ''
        status = c.text_field(x, 'status')
        entries.append(_Entry(n, c.title_of(n), kind, c.text_field(x, 'state'), c.text_field(x, 'owner'), c.text_field(x, 'note'), c.text_field(x, 'raised'),
                              status if kind == 'impediment' and status in ('open', 'resolved') else ''))
    diagnostics.extend(_issues(view, document, objects, entries))
    columns: list[tuple[str, str, list[_Entry]]] = [(kind, heading, [e for e in entries if e.kind == kind]) for kind, heading in KINDS]
    if any(not e.kind for e in entries):
        columns.append(('', 'Unsorted', [e for e in entries if not e.kind]))
    goal, day = c.option(view, 'sprint_goal'), c.option(view, 'day')
    left, top = 20.0, 64.0
    width = 3 * COL_W + 2 * GAP
    # The header band: the sprint goal, with the day at the right of the first line.
    goal_lines = c.wrap(goal or 'No sprint goal written', width - 2 * PAD, 15)
    header = PAD + 15 + 19 * len(goal_lines) + PAD
    prims = [c.rounded(left, top, width, header, PALE_BLUE, BLUE, 8, 1.5, None if goal else '4 3'),
             c.label('Sprint goal', left + PAD, top + PAD + 11, 11, ink, **{'font-weight': 600, 'opacity': 0.7})]
    if day:
        prims.append(c.label(c.cut_end(day, DAY_MAX, 13), left + width - PAD, top + PAD + 12, 13, ink, **{'text-anchor': 'end', 'font-weight': 700}))
    for i, text in enumerate(goal_lines):
        prims.append(c.label(text, left + PAD, top + PAD + 15 + 15 + 19 * i, 15, ink, **({'font-weight': 700} if goal else {'font-weight': 400, 'opacity': 0.7})))
    out.append(c.item('view', left, top, width, header, prims))
    laid = [(kind, heading, _cards(group)) for kind, heading, group in columns]
    column_h = HEAD + CARD_GAP + max(sum(k.height + CARD_GAP for k in cards) if cards else EMPTY for _k, _h, cards in laid)
    col_top = top + header + BAND_GAP
    boxes: dict[str, tuple[float, float, float, float]] = {}
    card_items: list[dict[str, Any]] = []
    for index, (kind, heading, cards) in enumerate(laid):
        x = left + index * (COL_W + GAP)
        count = '1 entry' if len(cards) == 1 else '%d entries' % len(cards)
        cp = [c.rounded(x, col_top, COL_W, column_h, PALE, RULE, 8, 1, None if kind else '4 3'), c.label(heading, x + PAD, col_top + 21, 13, ink, **{'font-weight': 600}),
              c.label(count, x + COL_W - PAD, col_top + 21, 12, ink, **{'text-anchor': 'end', 'opacity': 0.8})]
        if not cards:
            cp.append(c.label('No entries written', x + COL_W / 2, col_top + HEAD + CARD_GAP + 25, 12, ink, **{'text-anchor': 'middle', 'opacity': 0.7}))
        out.append(c.item('view', x, col_top, COL_W, column_h, cp))
        y = col_top + HEAD + CARD_GAP
        for card in cards:
            e = card.entry
            cx = x + CPAD
            boxes[e.record.id] = (cx, y, CARD_W, card.height)
            resolved = e.kind == 'impediment' and e.status == 'resolved'
            fill = ('#f0fdf4' if resolved else '#fef2f2') if e.kind == 'impediment' else PALE_BLUE if e.kind == 'update' else '#ffffff'
            stroke = (GREEN if resolved else RED) if e.kind == 'impediment' else BLUE if e.kind == 'update' else LINE_
            ep = [c.rounded(cx, y, CARD_W, card.height, fill, stroke, 6, 1.5, None if e.kind else '4 3')]
            if e.kind == 'impediment' and e.status:
                mx, my = cx + CARD_W - PAD - 6, y + PAD + 8
                ep.append(c.oval(mx - 6, my - 6, 12, 12, RED, RED, 1.5) if e.status == 'open' else c.tick(mx, my, GREEN))
            for i, text in enumerate(card.title_lines):
                if text:
                    ep.append(c.label(text, cx + PAD, y + PAD + 14 + 18 * i, 14, ink, **{'font-weight': 600}))
            for i, text in enumerate(card.small):
                ep.append(c.label(text, cx + PAD, y + PAD + 18 * len(card.title_lines) + 4 + 11 + 14 * i, 11, ink, **{'opacity': 0.7}))
            card_items.append(c.item(e.record.id, cx, y, CARD_W, card.height, ep))
            y += card.height + CARD_GAP
    # The links: a straight line between the facing edges of the two cards, at the height of their middles; one the rules do not allow is dashed and red.
    kinds = {e.record.id: e.kind for e in entries}
    link_items = []
    for rel in c.selected_relations(view, document):
        if len(rel.endpoints) < 2 or rel.endpoints[0] not in boxes or rel.endpoints[1] not in boxes:
            continue
        a, z = boxes[rel.endpoints[0]], boxes[rel.endpoints[1]]
        allowed = kinds[rel.endpoints[0]] == 'impediment' and kinds[rel.endpoints[1]] == 'work'
        sx = a[0] if a[0] > z[0] else a[0] + a[2] if a[0] < z[0] else a[0] + a[2] / 2
        ex = z[0] + z[2] if a[0] > z[0] else z[0] if a[0] < z[0] else z[0] + z[2] / 2
        sy, ey = a[1] + a[3] / 2, z[1] + z[3] / 2
        link_items.append(c.item(rel.id, min(sx, ex), min(sy, ey), abs(ex - sx), abs(ey - sy),
                                 [c.line((sx, sy), (ex, ey), SLATE if allowed else RED, 1.5, None if allowed else '4 3')], 'relations'))
    # The caption under the columns.
    work = len(laid[0][2])
    impediments = [e for e in entries if e.kind == 'impediment']
    caption = '%s, %s (%d open), %s' % (_plural(work, 'work item', 'work items'), _plural(len(impediments), 'impediment', 'impediments'),
                                         sum(1 for e in impediments if e.status == 'open'), _plural(len(laid[2][2]), 'update', 'updates'))
    cw = c.estimate(caption, 13) + 16
    cy = col_top + column_h + 24
    caption_item = c.item('view', left, cy, cw, 28, [c.rounded(left, cy, cw, 28, PALE, LINE_, 6, 1), c.label(caption, left + 8, cy + 19, 13, ink, **{'font-weight': 600})])
    right_all = left + len(laid) * COL_W + (len(laid) - 1) * GAP
    notes = []
    note_y = top
    for index, note in enumerate(chosen):
        if note.role != 'note':
            continue
        glyph = c.note_glyph(note, view, index, (right_all + 24, note_y, 220.0, 0.0), ink)
        note_y += glyph['bounds']['height'] + 20
        notes.append(glyph)
    return [*out, *link_items, *card_items, caption_item, *notes], None
