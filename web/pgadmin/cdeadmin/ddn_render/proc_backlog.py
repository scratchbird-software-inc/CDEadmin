##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Product backlogs, ``backlog.list@1`` (``rendering-backlog.md``; ``backlogList`` in ``graph-profiles.ts``, rules in ``BACKLOG-RULES.md``).

A header band with the product goal (and the sprint goal), then the items in the order written as numbered rows, grouped under the sprint they were selected into
and then under "Backlog". Every size is a fixed number or the label estimate of ``rendering-labels.md``, section 2."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from . import parse
from . import proc_agile_common as c
from .proc_support import make_issue

W, PAD, TX, TL, HEAD, ROW_GAP, GROUP_GAP, MIN_ROW = 720.0, 10.0, 44.0, 360.0, 28.0, 6.0, 20.0, 40.0
BADGE_H, BADGE_MAX, BADGE_MIN, MARK_X, HEAD_LIMIT = 20.0, 240.0, 32.0, 26.0, 580.0
RULE, SLATE, LINE_, GREEN, BLUE, PALE, PALE_BLUE = '#cbd5e1', '#64748b', '#94a3b8', '#15803d', '#1d4ed8', '#f1f5f9', '#eff6ff'


@dataclass
class _Item:
    record: parse.Record
    rank: int
    title: str
    size: str
    ready: str
    sprint: str
    owner: str
    note: str
    evidence: str


def _groups(items: list[_Item]) -> list[tuple[str, list[_Item]]]:
    """One group for each different sprint text, in the order the texts first appear, then "Backlog" for the items with no sprint."""
    out: list[tuple[str, list[_Item]]] = []
    seen: dict[str, list[_Item]] = {}
    for it in items:
        if it.sprint:
            if it.sprint not in seen:
                seen[it.sprint] = []
                out.append((it.sprint, seen[it.sprint]))
            seen[it.sprint].append(it)
    rest = [it for it in items if not it.sprint]
    if rest:
        out.append(('Backlog', rest))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen = c.chosen_elements(view, document)
    ink = c.text_colour(view)
    objects = [n for n in chosen if n.role == 'object']
    owner = objects[0] if objects else (chosen[0] if chosen else None)
    out: list[dict[str, Any]] = []
    if owner is None:
        return out, None
    items = []
    for rank, n in enumerate(objects, 1):
        x = c.settings(n, 'x_backlog')
        ready = c.text_field(x, 'ready')
        items.append(_Item(n, rank, c.title_of(n), c.text_field(x, 'size'), ready if ready in ('yes', 'no') else '', c.text_field(x, 'sprint'), c.text_field(x, 'owner'),
                           c.text_field(x, 'note'), c.text_field(x, 'evidence')))
    product, sprint_goal = c.option(view, 'product_goal'), c.option(view, 'sprint_goal')
    # `computeBacklog`: a missing product goal is incomplete (warning in a draft, error in a review); every other issue is a warning.
    if not product:
        diagnostics.append(make_issue('DDN-BACKLOG-GOAL', 'A backlog needs a product goal: set the view option product_goal', None, incomplete=True))
    if not items:
        diagnostics.append(make_issue('DDN-BACKLOG-EMPTY', 'The backlog has no items', None))
    first_with: set[str] = set()
    for it in items:
        written = c.text_field(c.settings(it.record, 'x_backlog'), 'ready')
        if written and written not in ('yes', 'no'):
            diagnostics.append(make_issue('DDN-BACKLOG-VALUE', 'ready is yes or no; any other word draws no mark', it.record.id))
        if it.sprint and it.ready != 'yes':
            diagnostics.append(make_issue('DDN-BACKLOG-READY', 'This item is selected into %s but is not marked ready' % it.sprint, it.record.id))
        title = c.text_field(it.record.props, 'title') or c.text_field(it.record.props, 'name')
        if title:
            if title in first_with:
                diagnostics.append(make_issue('DDN-BACKLOG-DUPLICATE', 'Another item already has the title "%s"' % title, it.record.id))
            else:
                first_with.add(title)
    left, top = 20.0, 64.0
    # The header band: the product goal, then the sprint goal when there is one.
    goal_lines = c.wrap(product or 'No product goal written', W - 2 * PAD, 15)
    sprint_lines = c.wrap(sprint_goal, W - 2 * PAD, 14) if sprint_goal else []
    header = PAD + 15 + 19 * len(goal_lines) + (6 + 15 + 18 * len(sprint_lines) if sprint_lines else 0) + PAD
    prims = [c.rounded(left, top, W, header, PALE_BLUE, BLUE, 8, 1.5, None if product else '4 3'),
             c.label('Product goal', left + PAD, top + PAD + 11, 11, ink, **{'font-weight': 600, 'opacity': 0.7})]
    cursor = top + PAD + 15
    for i, text in enumerate(goal_lines):
        prims.append(c.label(text, left + PAD, cursor + 15 + 19 * i, 15, ink, **({'font-weight': 700} if product else {'font-weight': 400, 'opacity': 0.7})))
    cursor += 19 * len(goal_lines)
    if sprint_lines:
        cursor += 6
        prims.append(c.label('Sprint goal', left + PAD, cursor + 11, 11, ink, **{'font-weight': 600, 'opacity': 0.7}))
        cursor += 15
        for i, text in enumerate(sprint_lines):
            prims.append(c.label(text, left + PAD, cursor + 14 + 18 * i, 14, ink, **{'font-weight': 600}))
    out.append(c.item('view', left, top, W, header, prims))
    y = top + header + GROUP_GAP
    if not items:
        out.append(c.item('view', left, y, W, MIN_ROW, [c.rounded(left, y, W, MIN_ROW, 'none', LINE_, 6, 1, '4 3'),
                                                         c.label('No items written', left + W / 2, y + 25, 13, ink, **{'text-anchor': 'middle', 'opacity': 0.7})]))
        y += MIN_ROW
    for heading, group in _groups(items):
        name_lines = c.wrap(heading, HEAD_LIMIT, 13)
        head_h = HEAD + 17 * (len(name_lines) - 1)
        count = '1 item' if len(group) == 1 else '%d items' % len(group)
        hp = [c.box(left, y, W, head_h, PALE, RULE, 1)]
        hp += [c.label(text, left + PAD, y + 19 + 17 * i, 13, ink, **{'font-weight': 600}) for i, text in enumerate(name_lines)]
        hp.append(c.label(count, left + W - PAD, y + 19, 12, ink, **{'text-anchor': 'end', 'opacity': 0.8}))
        out.append(c.item('view', left, y, W, head_h, hp))
        y += head_h + ROW_GAP
        for it in group:
            title_lines = c.wrap(it.title, TL, 14)
            small = []
            if it.owner:
                small += c.wrap('Owner: ' + it.owner, TL, 11)
            if it.note:
                small += c.wrap(it.note, TL, 11)
            if it.evidence:
                small += c.wrap('Evidence: ' + it.evidence, TL, 11)
            height = max(MIN_ROW, PAD + 18 * len(title_lines) + (4 + 14 * len(small) if small else 0) + PAD)
            rp = [c.rounded(left, y, W, height, '#ffffff', LINE_, 6, 1), c.label(str(it.rank), left + 22, y + 24, 13, ink, **{'text-anchor': 'middle', 'font-weight': 700})]
            for i, text in enumerate(title_lines):
                if text:
                    rp.append(c.label(text, left + TX, y + PAD + 14 + 18 * i, 14, ink, **{'font-weight': 600}))
            for i, text in enumerate(small):
                rp.append(c.label(text, left + TX, y + PAD + 18 * len(title_lines) + 4 + 11 + 14 * i, 11, ink, **{'opacity': 0.7}))
            if it.size:
                shown = c.cut_end(it.size, BADGE_MAX, 12)
                bw = max(BADGE_MIN, c.estimate(shown, 12))
                bx = left + W - 46 - bw
                rp += [c.rounded(bx, y + PAD, bw, BADGE_H, PALE, LINE_, 10, 1), c.label(shown, bx + bw / 2, y + PAD + 14, 12, ink, **{'text-anchor': 'middle', 'font-weight': 600})]
            mx, my = left + W - MARK_X, y + 20
            if it.ready == 'yes':
                rp.append(c.tick(mx, my, GREEN))
            elif it.ready == 'no':
                rp.append(c.oval(mx - 8, my - 8, 16, 16, 'none', SLATE, 2))
            out.append(c.item(it.record.id, left, y, W, height, rp))
            y += height + ROW_GAP
        y += GROUP_GAP - ROW_GAP
    note_y = top
    for index, note in enumerate(chosen):
        if note.role != 'note':
            continue
        glyph = c.note_glyph(note, view, index, (left + W + 24, note_y, 220.0, 0.0), ink)
        note_y += glyph['bounds']['height'] + 20
        out.append(glyph)
    return out, None
