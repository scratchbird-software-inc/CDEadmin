##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The SIPOC table (``sipoc.table@1``), drawn as ``rendering-sipoc.md`` and ``sipoc`` in graph-profiles.ts say.

Five columns side by side (Suppliers, Inputs, Process, Outputs, Customers): stacked boxes, numbered down-pointing chevrons for the process, captions above and below the
chain, thin links across the gap between adjacent columns, unplaced entries listed under the table and notes to the right. Every size is a fixed number or the label
estimate (``relations.label_width``).
"""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from . import proc_shared_lii as s
from .proc_support import make_issue

COLUMNS = ('supplier', 'input', 'process', 'output', 'customer')
HEADINGS = {'supplier': ('Suppliers', 'Who gives us what we need'), 'input': ('Inputs', 'What we need to start'), 'process': ('Process', 'The main steps, in order'),
            'output': ('Outputs', 'What the process produces'), 'customer': ('Customers', 'Who receives the outputs')}
W, GAP, PAD, HEAD, BOX_GAP, LINE, NOTE_LINE, MIN, NOTCH, CHAIN_GAP, NUM = 180.0, 44.0, 10.0, 54.0, 10.0, 17.0, 14.0, 36.0, 12.0, 4.0, 24.0
SLATE, BLUE = '#64748b', '#3b82f6'


def issues(containers: list[parse.Record], objects: list[parse.Record], relations: list[parse.Record]) -> list[dict[str, Any]]:
    """``computeSipoc`` issues. A missing column name or an entry in no column is marked ``incomplete`` (a warning in a draft, an error in a review); a name that is not a
    column, a second container for a column and an entry in two columns are errors; an empty column, the step count and a link that is not drawn are warnings
    (``completeProfileDiagnostics``: ``DDN-SIPOC-COLUMN`` is an error unless incomplete, the rest warnings)."""
    out: list[dict[str, Any]] = []
    by_id = {o.id for o in objects}
    placed: dict[str, str] = {}
    in_container: set[str] = set()
    claimed: dict[str, str] = {}
    held: dict[str, int] = {c: 0 for c in COLUMNS}
    for container in containers:
        written = s.text_of(s.metadata(container, 'x_sipoc').get('column'))
        column = None
        if not written:
            out.append(make_issue('DDN-SIPOC-COLUMN', 'A column needs x_sipoc.column: supplier, input, process, output or customer', container.id, incomplete=True))
        elif written not in COLUMNS:
            out.append(make_issue('DDN-SIPOC-COLUMN', '"%s" is not a SIPOC column: use supplier, input, process, output or customer' % written, container.id, error=True))
        elif written in claimed:
            out.append(make_issue('DDN-SIPOC-COLUMN', 'Two containers are the %s column; their entries are drawn together in it' % written, container.id, error=True))
            column = written
        else:
            claimed[written] = container.id
            column = written
        for member in (m.get('id') if isinstance(m, Mapping) else m for m in (s.deep(container.props, 'members', 'items') or [])):
            if not isinstance(member, str) or member not in by_id:
                continue
            if member in in_container:
                out.append(make_issue('DDN-SIPOC-COLUMN', 'An entry can be in only one column', container.id, error=True))
                continue
            in_container.add(member)
            if column:
                placed[member] = column
                held[column] += 1
    for entry in objects:
        if entry.id not in placed and entry.id not in in_container:
            out.append(make_issue('DDN-SIPOC-COLUMN', 'This entry is in no column; it is listed under the table', entry.id, incomplete=True))
    for column in COLUMNS:
        if not held[column]:
            out.append(make_issue('DDN-SIPOC-EMPTY', 'The %s column has no entries' % column, claimed.get(column)))
    steps = held['process']
    if 0 < steps < 3:
        out.append(make_issue('DDN-SIPOC-STEPS', 'The process has %d %s; a SIPOC process usually has 3 to 8' % (steps, 'step' if steps == 1 else 'steps'), claimed.get('process')))
    if steps > 8:
        out.append(make_issue('DDN-SIPOC-STEPS', 'The process has %d steps; a SIPOC process usually has 3 to 8, so use a flow or BPMN diagram for the detail' % steps, claimed.get('process')))
    for relation in relations:
        if relation.role != 'assoc' or len(relation.endpoints) < 2:
            continue
        a, z = placed.get(relation.endpoints[0]), placed.get(relation.endpoints[1])
        if a is None or z is None:
            out.append(make_issue('DDN-SIPOC-LINK', 'A link must join two entries that are in columns; it is not drawn', relation.id))
        elif abs(COLUMNS.index(a) - COLUMNS.index(z)) != 1:
            out.append(make_issue('DDN-SIPOC-LINK', 'A link must join entries in adjacent columns, not %s and %s; it is not drawn' % (a, z), relation.id))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]):
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    objects = [e for e in elements if e.role == 'object']
    containers = [e for e in elements if e.role == 'container']
    notes = [e for e in elements if e.role == 'note']
    by_id = {e.id: e for e in objects}
    diagnostics.extend(issues(containers, objects, relations))
    # the columns: the first container naming a column is that column; the entries of every container naming it are drawn in it, the first container's first
    claimed: dict[str, parse.Record] = {}
    members: dict[str, list[str]] = {c: [] for c in COLUMNS}
    placed_in: dict[str, str] = {}
    for container in containers:
        column = s.text_of(s.metadata(container, 'x_sipoc').get('column'))
        if column not in COLUMNS:
            continue
        claimed.setdefault(column, container)
        listed = [m.get('id') if isinstance(m, Mapping) else m for m in (s.deep(container.props, 'members', 'items') or [])]
        for key in listed:
            if isinstance(key, str) and key in by_id and key not in placed_in:
                placed_in[key] = column
                members[column].append(key)
    unplaced = [o for o in objects if o.id not in placed_in]
    ink = s.INK
    owner = objects[0] if objects else containers[0] if containers else elements[0] if elements else None
    left, top = 20.0, 64.0

    def caption(name: str, prefix: str) -> list[str]:
        value = s.text_of(opts.get(name))
        return s.wrap(prefix + value, W, 11) if value else []

    starts, ends = caption('starts_when', 'Starts when: '), caption('ends_when', 'Ends when: ')
    starts_h = 14 * len(starts) + 6 if starts else 0
    y0 = top + HEAD + 10 + starts_h
    out: list[dict[str, Any]] = []
    boxes: dict[str, tuple[float, float, float, float, bool]] = {}
    column_of: dict[str, int] = {}
    bottom = y0
    for index, column in enumerate(COLUMNS):
        x = left + index * (W + GAP)
        chain = column == 'process'
        heading, description = HEADINGS[column]
        head = [s.box(x, top, W, HEAD, '#f1f5f9', '#cbd5e1', 1), s.label(heading, x + W / 2, top + 22, 14, s.ink_of(claimed.get(column), view), **{'text-anchor': 'middle', 'font-weight': 600}),
                s.label(description, x + W / 2, top + 40, 11, s.ink_of(claimed.get(column), view), **{'text-anchor': 'middle', 'opacity': 0.7})]
        container = claimed.get(column)
        if container is not None:
            out.append(s.item(container.id, (x, top, W, HEAD), head))
        elif owner is not None:
            out.append(s.item('view', (x, top, W, HEAD), [{**p, 'runs': [{**r, 'style': {**r['style'], 'fill': s.ink_of(owner, view)}} for r in p['runs']]} if p['kind'] == 'text' else p for p in head]))
        keys = members[column]
        y = y0
        if not keys:
            if owner is not None:
                colour = s.ink_of(owner, view)
                out.append(s.item('view', (x, y, W, MIN), [s.rounded(x, y, W, MIN, 'none', '#94a3b8', 4, 1, '4 3'),
                                                           s.label('None written', x + W / 2, y + 23, 12, colour, **{'text-anchor': 'middle', 'opacity': 0.7})]))
            y += MIN
        for number, key in enumerate(keys, 1):
            entry = by_id[key]
            colour = s.ink_of(entry, view)
            limit = W - NUM - PAD - 10 if chain else W - 2 * PAD
            title_lines = s.wrap(s.title_of(entry), limit, 13)
            raw_note = s.text_of(s.metadata(entry, 'x_sipoc').get('note')) if isinstance(s.metadata(entry, 'x_sipoc').get('note'), str) else ''
            note_lines = s.wrap(raw_note, limit, 11) if raw_note else []
            text = LINE * len(title_lines) + (4 + NOTE_LINE * len(note_lines) if note_lines else 0)
            prims: list[dict[str, Any]] = []
            if chain:
                h = 2 * NOTCH + 10 + text
                b = (x, y, W, h)
                prims.append(s.polygon([(x, y), (x + W / 2, y + NOTCH), (x + W, y), (x + W, y + h - NOTCH), (x + W / 2, y + h), (x, y + h - NOTCH)], '#eff6ff', BLUE, 1.2))
                cy = y + NOTCH + 15
                prims.append(s.oval(x + PAD, cy - 9, 18, 18, '#ffffff', BLUE, 1.2))
                prims.append(s.label(str(number), x + PAD + 9, cy + 4, 11, colour, **{'text-anchor': 'middle', 'font-weight': 700}))
                prims += [s.label(t, x + PAD + NUM, y + NOTCH + 19 + LINE * k, 13, colour) for k, t in enumerate(title_lines) if t]
                prims += [s.label(t, x + PAD + NUM, y + NOTCH + 6 + LINE * len(title_lines) + 4 + 11 + NOTE_LINE * k, 11, colour, opacity=0.7) for k, t in enumerate(note_lines)]
                y += h - NOTCH + CHAIN_GAP
            else:
                h = max(MIN, 2 * PAD + text)
                b = (x, y, W, h)
                prims.append(s.box(x, y, W, h, '#ffffff', '#94a3b8', 1))
                prims += [s.label(t, x + PAD, y + 23 + LINE * k, 13, colour) for k, t in enumerate(title_lines) if t]
                prims += [s.label(t, x + PAD, y + PAD + LINE * len(title_lines) + 4 + 11 + NOTE_LINE * k, 11, colour, opacity=0.7) for k, t in enumerate(note_lines)]
                y += h + BOX_GAP
            boxes[key] = (*b, chain)
            column_of[key] = index
            out.append(s.item(key, b, prims))
        end = (y - CHAIN_GAP + NOTCH if chain else y - BOX_GAP) if keys else y
        if chain:
            colour = s.ink_of(owner, view)
            if owner is not None and starts:
                out.append(s.item('view', (x, top + HEAD + 10, W, starts_h), [s.label(t, x + W / 2, top + HEAD + 10 + 11 + 14 * i, 11, colour, **{'text-anchor': 'middle', 'opacity': 0.8})
                                                                                for i, t in enumerate(starts)]))
            if owner is not None and ends:
                out.append(s.item('view', (x, end + 6, W, 14 * len(ends)), [s.label(t, x + W / 2, end + 6 + 11 + 14 * i, 11, colour, **{'text-anchor': 'middle', 'opacity': 0.8})
                                                                             for i, t in enumerate(ends)]))
            bottom = max(bottom, end + (6 + 14 * len(ends) if ends else 0))
        else:
            bottom = max(bottom, end)
    # links: only between entries of adjacent columns, from the right side of the left entry to the left side of the right one
    def anchor(key: str, side: str) -> tuple[float, float]:
        bx, by, bw, bh, chain = boxes[key]
        return (bx if side == 'left' else bx + bw, by + ((bh - NOTCH) / 2 if chain else bh / 2))

    for relation in relations:
        if relation.role != 'assoc' or len(relation.endpoints) < 2:
            continue
        a, z = relation.endpoints[0], relation.endpoints[1]
        if a not in boxes or z not in boxes or abs(column_of[a] - column_of[z]) != 1:
            continue
        forward = column_of[a] < column_of[z]
        p0, p1 = anchor(a, 'right' if forward else 'left'), anchor(z, 'left' if forward else 'right')
        out.append(s.item(relation.id, (min(p0[0], p1[0]) - 4, min(p0[1], p1[1]) - 4, abs(p1[0] - p0[0]) + 8, abs(p1[1] - p0[1]) + 8),
                          [s.line(p0, p1, SLATE, 1), s.oval(p0[0] - 2.5, p0[1] - 2.5, 5, 5, SLATE, SLATE, 1), s.oval(p1[0] - 2.5, p1[1] - 2.5, 5, 5, SLATE, SLATE, 1)], 'relations'))
    # entries in no column, then containers that are not a column, are listed under the table
    row = 0
    for entry in unplaced:
        y = bottom + 28 + row * 22
        row += 1
        text = s.title_of(entry) + ' (no column)'
        out.append(s.item(entry.id, (left, y - 14, s.estimate(text, 13) + 22, 18), [s.box(left, y - 10, 10, 10, 'none', '#94a3b8', 1.2), s.label(text, left + 16, y, 13, s.ink_of(entry, view))]))
    claimed_ids = {c.id for c in claimed.values()}
    for container in containers:
        if container.id in claimed_ids:
            continue
        written = s.text_of(s.metadata(container, 'x_sipoc').get('column'))
        y = bottom + 28 + row * 22
        row += 1
        text = s.title_of(container) + (' (no column set)' if not written else ' (a second %s column)' % written if written in HEADINGS else ' (not a SIPOC column)')
        out.append(s.item(container.id, (left, y - 14, s.estimate(text, 13) + 22, 18), [s.box(left, y - 10, 10, 10, 'none', '#dc2626', 1.2), s.label(text, left + 16, y, 13, s.ink_of(container, view))]))
    note_y = top
    cards = s.note_cards(view, elements, relations)
    for note in notes:
        prims, height = cards[note.id]
        out.append(s.item(note.id, (left + 5 * W + 4 * GAP + 24, note_y, 220.0, height or 80.0), prims or [s.box(left + 5 * W + 4 * GAP + 24, note_y, 220.0, 80.0, '#fff7d6', '#d4b84a', 1)]))
        note_y += (height or 80.0) + 20
    return out, None
