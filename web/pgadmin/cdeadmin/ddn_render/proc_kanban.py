##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Kanban boards, ``kanban.board@1`` (``rendering-kanban.md``; ``kanban`` in ``graph-profiles.ts``): a row of columns with cards stacked in them.

Every size is a fixed number or the label estimate of ``rendering-labels.md``, section 2; the text takes the view's text colour, so meaning sits on the shapes (the
over-limit pill, the blocked stripe, the check mark of a done column)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from . import parse
from . import proc_agile_common as c

W, GAP, PAD, CARD_GAP, LINE, MIN_HEIGHT = 220.0, 16.0, 10.0, 8.0, 17.0, 160.0
CW = W - 2 * PAD
RULE, WARN = '#cbd5e1', '#b91c1c'


@dataclass
class _Card:
    record: parse.Record
    lines: list[str]
    meta: bool
    height: float
    options: Mapping[str, Any]


@dataclass
class _Column:
    record: parse.Record
    x: float
    header: float
    lines: list[str]
    done: bool
    count: str
    over: bool
    cards: list[_Card] = field(default_factory=list)
    stack: float = 0.0


def _members(column: parse.Record, nodes: list[parse.Record]) -> list[parse.Record]:
    """The records written under the column (its ``members`` list), then those that name it as their parent."""
    by_id = {n.id: n for n in nodes}
    members = column.props.get('members')
    declared = [(m.get('id') if isinstance(m, Mapping) else m) for m in ((members.get('items') or []) if isinstance(members, Mapping) else [])]
    found = [by_id[i] for i in declared if isinstance(i, str) and i in by_id]
    for node in nodes:
        parent = node.props.get('parent')
        parent = parent.get('id') if isinstance(parent, Mapping) else parent
        if parent == column.id and node not in found:
            found.append(node)
    return [m for m in found if m.role not in ('note', 'container')]


def issues(chosen: list[parse.Record]) -> list[dict[str, Any]]:
    """The diagnostics of ``completeProfileDiagnostics`` for a board: a card is in one column (an error), a column holds no more cards than its WIP limit and a card in no
    column is listed under the board (warnings). Nothing here is only incomplete, so a review changes no severity."""
    out: list[dict[str, Any]] = []
    owner: dict[str, str] = {}
    for column in (n for n in chosen if n.role == 'container'):
        members = column.props.get('members')
        held = 0
        for m in (members.get('items') or []) if isinstance(members, Mapping) else []:
            member = m.get('id') if isinstance(m, Mapping) else m
            if not isinstance(member, str):
                continue
            first = owner.get(member)
            if first is not None and first != column.id:
                out.append({'code': 'DDN-KANBAN-COLUMN', 'severity': 'error', 'message': 'A card can be in only one column', 'target': column.id})
            elif first is None:
                owner[member] = column.id
                held += 1
        wip = c.settings(column, 'x_kanban').get('wip')
        if isinstance(wip, (int, float)) and not isinstance(wip, bool) and held > wip:
            out.append({'code': 'DDN-KANBAN-WIP', 'severity': 'warning', 'message': 'Column holds %d cards but its limit is %s' % (held, _shown(wip)), 'target': column.id})
    for n in chosen:
        if n.role == 'object' and n.id not in owner:
            out.append({'code': 'DDN-KANBAN-NOCOLUMN', 'severity': 'warning', 'message': 'This card is in no column; it is listed under the board', 'target': n.id})
    return out


def _shown(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen = c.chosen_elements(view, document)
    diagnostics.extend(issues(chosen))
    ink = c.text_colour(view)
    columns = [n for n in chosen if n.role == 'container']
    parent_of: dict[str, str] = {}
    for column in columns:
        for card in _members(column, chosen):
            parent_of.setdefault(card.id, column.id)
    left, top = 20.0, 64.0
    laid: list[_Column] = []
    for i, column in enumerate(columns):
        options = c.settings(column, 'x_kanban')
        done = options.get('kind') == 'done'
        wip = options.get('wip')
        wip = wip if isinstance(wip, int) and not isinstance(wip, bool) and wip >= 1 else None
        cards = []
        for card in (m for m in _members(column, chosen) if parent_of.get(m.id) == column.id):
            o = c.settings(card, 'x_kanban')
            lines = c.wrap(c.title_of(card), CW - 24, 13)
            meta = isinstance(o.get('owner'), str) or isinstance(o.get('size'), str) or o.get('blocked') is True
            cards.append(_Card(card, lines, meta, 10 + LINE * len(lines) + (22 if meta else 0) + 10, o))
        lines = c.wrap(c.title_of(column), W - 24 - 64 - (20 if done else 0), 14)
        count = str(len(cards)) if wip is None else '%d / %d' % (len(cards), wip)
        laid.append(_Column(column, left + i * (W + GAP), 22 + 18 * len(lines), lines, done, count, wip is not None and len(cards) > wip, cards,
                            sum(k.height for k in cards) + CARD_GAP * max(0, len(cards) - 1)))
    height = max([MIN_HEIGHT] + [col.header + PAD + col.stack + PAD for col in laid])
    items: list[dict[str, Any]] = []
    card_items: list[dict[str, Any]] = []
    for col in laid:
        x = col.x
        prims = [c.box(x, top, W, height, '#f1f5f9', RULE, 1), c.line((x, top + col.header), (x + W, top + col.header), RULE, 1)]
        if col.done:
            prims.append(c.path('M%s,%sL%s,%sL%s,%s' % (c.num(x + 12), c.num(top + 21), c.num(x + 16), c.num(top + 25), c.num(x + 23), c.num(top + 15)), 'none', '#16a34a', 2))
        for k, text in enumerate(col.lines):
            if text:
                prims.append(c.label(text, x + 12 + (20 if col.done else 0), top + 25 + 18 * k, 14, ink, **{'font-weight': 600}))
        cw = c.estimate(col.count, 13)
        if col.over:
            pill = c.rounded(x + W - 12 - cw, top + 9, cw, 22, WARN, WARN, 11, 1.5)
            pill['paint']['fill-opacity'] = 0.15
            prims += [pill, c.label(col.count, x + W - 12 - cw / 2, top + 25, 13, ink, **{'text-anchor': 'middle', 'font-weight': 700})]
        else:
            prims.append(c.label(col.count, x + W - 12, top + 25, 13, ink, **{'text-anchor': 'end'}))
        items.append(c.item(col.record.id, x, top, W, height, prims))
        y = top + col.header + PAD
        for card in col.cards:
            o = card.options
            cx = x + PAD
            blocked = o.get('blocked') is True
            cp = [c.box(cx, y, CW, card.height, '#ffffff', '#94a3b8', 1)]
            if blocked:
                cp.append(c.box(cx, y, 4, card.height, '#dc2626', 'none', 0))
            for k, text in enumerate(card.lines):
                if text:
                    cp.append(c.label(text, cx + 12, y + 23 + LINE * k, 13, ink))
            base = y + 26 + LINE * len(card.lines)
            if isinstance(o.get('owner'), str):
                cp.append(c.label(o['owner'], cx + 12, base, 11, ink))
            right = cx + CW - 12
            if isinstance(o.get('size'), str):
                cp.append(c.label(o['size'], right, base, 11, ink, **{'text-anchor': 'end'}))
                right -= c.estimate(o['size'], 11) + 6
            if blocked:
                cp.append(c.label('blocked', right, base, 11, ink, **{'text-anchor': 'end', 'font-weight': 700}))
            card_items.append(c.item(card.record.id, cx, y, CW, card.height, cp))
            y += card.height + CARD_GAP
    loose = [n for n in chosen if n.role == 'object' and n.id not in parent_of]
    bottom = top + (height if laid else 0.0)
    listed = []
    for i, node in enumerate(loose):
        title = c.title_of(node)
        y = bottom + 28 + i * 22
        text = title + ' (no column)'
        listed.append(c.item(node.id, left, y - 14, c.estimate(text, 13) + 22, 18,
                             [c.box(left, y - 10, 10, 10, 'none', '#94a3b8', 1.2), c.label(text, left + 16, y, 13, ink)]))
    notes = []
    note_y = top
    for index, note in enumerate(chosen):
        if note.role != 'note':
            continue
        glyph = c.note_glyph(note, view, index, (left + len(laid) * (W + GAP) + 24, note_y, 220.0, 0.0), ink)
        note_y += glyph['bounds']['height'] + 20
        notes.append(glyph)
    return [*items, *card_items, *listed, *notes], None
