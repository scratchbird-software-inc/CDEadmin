##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Process decision program charts, ``pdpc.chart@1`` (``rendering-pdpc.md``): the objective at the top, the steps in a row beneath it joined by sequence arrows, the
failures stacked under their step and the countermeasures under their failure, with rails for the links and a caption.

The text estimate, wrapping, outlines and notes are the helpers of ``proc_irel`` (the same chapters)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from . import parse
from .proc_irel import (NOTE_LINE, SLATE, estimate, fmt, item, line, members, note_items, path, polygon, rounded, setting, text, wrap)

PAD, COL_W, GAP, ROW_GAP, LEVEL, FIRST, VGAP, MARK, RAIL, ARROW, STEP_MID = 10.0, 232.0, 48.0, 56.0, 56.0, 28.0, 14.0, 26.0, 12.0, 8.0, 28.0
# kind: (width, title size, line height, smallest height, indent, room kept for the mark)
KINDS = {'objective': (300.0, 15.0, 19.0, 52.0, 0.0, 0.0), 'step': (232.0, 14.0, 18.0, 56.0, 0.0, 0.0),
         'failure': (208.0, 13.0, 17.0, 40.0, 24.0, 0.0), 'countermeasure': (184.0, 12.0, 15.0, 34.0, 48.0, MARK)}
GREEN, RED, BLUE = '#15803d', '#b91c1c', '#1d4ed8'
FILLS = {'objective': '#eff6ff', 'step': '#ffffff', 'failure': '#fef2f2', 'countermeasure': '#f0fdf4'}
STROKES = {'objective': BLUE, 'step': SLATE, 'failure': RED, 'countermeasure': GREEN}


@dataclass
class Node:
    record: parse.Record
    kind: str
    title: str
    note: str
    feasible: str
    parents: list[str] = field(default_factory=list)
    failures: int = 0
    lines: list[str] = field(default_factory=list)
    note_lines: list[str] = field(default_factory=list)
    count: str = ''
    width: float = 0.0
    height: float = 0.0


def _plural(n: int, one: str, many: str) -> str:
    return '%d %s' % (n, one if n == 1 else many)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen, relation_records = members(view, document)
    objects = [r for r in chosen if r.role == 'object']
    notes = [r for r in chosen if r.role == 'note']
    nodes: list[Node] = []
    for r in objects:
        x = setting(r, 'x_pdpc')
        kind = x.get('kind') if x.get('kind') in KINDS else 'step'
        feasible = x.get('feasible') if kind == 'countermeasure' and x.get('feasible') in ('yes', 'no') else ''
        note = x.get('note')
        nodes.append(Node(r, kind, str(r.props.get('title') or ''), note if isinstance(note, str) else '', feasible))
    by_id = {n.record.id: n for n in nodes}
    links: list[tuple[parse.Record, Node, Node]] = []
    for rel in relation_records:
        if rel.role != 'assoc' or len(rel.endpoints) < 2:
            continue
        a, z = by_id.get(rel.endpoints[0]), by_id.get(rel.endpoints[1])
        if a is None or z is None:
            continue
        links.append((rel, a, z))
        if a.record.id not in z.parents:
            z.parents.append(a.record.id)
    for n in nodes:
        n.failures = len({z.record.id for _rel, a, z in links if a is n and z.kind == 'failure'})
    for n in nodes:
        width, size, row, least, _indent, kept = KINDS[n.kind]
        limit = width - 2 * PAD - kept
        n.lines = wrap(n.title, limit, size)
        n.note_lines = wrap(n.note, limit, 11) if n.note else []
        n.count = 'Failures listed: %d' % n.failures if n.kind == 'step' else ''
        n.width = width
        n.height = max(least, PAD + row * len(n.lines) + (4 + NOTE_LINE * len(n.note_lines) if n.note_lines else 0) + (4 + NOTE_LINE if n.count else 0) + PAD)
    if not nodes:
        return note_items(view, document, notes, 0.0, 0.0), None
    objective = next((n for n in nodes if n.kind == 'objective'), None)
    steps = [n for n in nodes if n.kind == 'step']
    boxes: dict[str, dict[str, float]] = {}
    top, left = 64.0, 32.0
    cell_left = lambda i: left + (COL_W + GAP) * i
    if objective is not None:
        cell = left + (COL_W + GAP) * (len(steps) - 1) / 2 if steps else left
        boxes[objective.record.id] = {'x': cell + (COL_W - objective.width) / 2, 'y': top, 'width': objective.width, 'height': objective.height}
    row_top = top + objective.height + ROW_GAP if objective is not None else top
    row_height = max((s.height for s in steps), default=0.0)
    for i, s in enumerate(steps):
        boxes[s.record.id] = {'x': cell_left(i), 'y': row_top, 'width': s.width, 'height': s.height}

    def parent_of(n: Node, kind: str) -> str | None:
        return next((k for k in n.parents if by_id[k].kind == kind), None)

    def measures_under(failure: Node) -> list[Node]:
        return [n for n in nodes if n.kind == 'countermeasure' and parent_of(n, 'failure') == failure.record.id]

    def stack(entries: list[Node], x: float, y0: float) -> None:
        y = y0
        for n in entries:
            boxes[n.record.id] = {'x': x + KINDS[n.kind][4], 'y': y, 'width': n.width, 'height': n.height}
            y += n.height + VGAP

    for s in steps:
        column: list[Node] = []
        for f in (n for n in nodes if n.kind == 'failure' and parent_of(n, 'step') == s.record.id):
            column += [f, *measures_under(f)]
        stack(column, boxes[s.record.id]['x'], row_top + row_height + FIRST)
    beyond = max((boxes[s.record.id]['x'] + s.width for s in steps), default=left - GAP) + GAP
    loose = [n for n in nodes if n.record.id not in boxes and (n.kind == 'objective' or (n.kind == 'failure' and not parent_of(n, 'step'))
                                                                or (n.kind == 'countermeasure' and not parent_of(n, 'failure')))]
    column = []
    for n in loose:
        column += [n, *measures_under(n)] if n.kind == 'failure' else [n]
    stack(column, beyond, row_top if steps else top)
    drawn: list[dict[str, Any]] = []
    for rel, a, z in links:
        pa, pz = boxes.get(a.record.id), boxes.get(z.record.id)
        if pa is None or pz is None:
            continue
        if a.kind == 'objective' and z.kind == 'step':
            sx, sy, ex = pa['x'] + pa['width'] / 2, pa['y'] + pa['height'], pz['x'] + pz['width'] / 2
            bar = sy + LEVEL / 2
            drawn.append(item(rel.id, 'relations', {'x': min(sx, ex), 'y': sy, 'width': abs(ex - sx), 'height': pz['y'] - sy},
                              [path('M%s,%sV%sH%sV%s' % (fmt(sx), fmt(sy), fmt(bar), fmt(ex), fmt(pz['y'])), 'none', SLATE, 1.5)]))
        elif (a.kind, z.kind) in (('step', 'failure'), ('failure', 'countermeasure')):
            sx, sy, ey = pa['x'] + RAIL, pa['y'] + pa['height'], pz['y'] + pz['height'] / 2
            drawn.append(item(rel.id, 'relations', {'x': min(sx, pz['x']), 'y': min(sy, ey), 'width': abs(pz['x'] - sx), 'height': abs(ey - sy)},
                              [path('M%s,%sV%sH%s' % (fmt(sx), fmt(sy), fmt(ey), fmt(pz['x'])), 'none', SLATE, 1.5)]))
        else:
            sx, sy, ex, ey = pa['x'] + pa['width'] / 2, pa['y'] + pa['height'], pz['x'] + pz['width'] / 2, pz['y']
            drawn.append(item(rel.id, 'relations', {'x': min(sx, ex), 'y': min(sy, ey), 'width': abs(ex - sx), 'height': abs(ey - sy)}, [line((sx, sy), (ex, ey), RED, 1.5, '4 3')]))
    for i in range(1, len(steps)):
        pa, pz = boxes[steps[i - 1].record.id], boxes[steps[i].record.id]
        y, x0, x1 = row_top + STEP_MID, pa['x'] + pa['width'], pz['x']
        drawn.append(item('view', 'content', {'x': x0, 'y': y - ARROW / 2, 'width': x1 - x0, 'height': ARROW},
                          [line((x0, y), (x1 - ARROW, y), SLATE, 1.5), polygon([(x1, y), (x1 - ARROW, y - ARROW / 2), (x1 - ARROW, y + ARROW / 2)], SLATE, SLATE, 1)]))
    for n in nodes:
        b = boxes.get(n.record.id)
        if b is None:
            continue
        _w, size, row, _least, _indent, _kept = KINDS[n.kind]
        tx = b['x'] + PAD
        prims = [rounded(b['x'], b['y'], b['width'], b['height'], 8, FILLS[n.kind], STROKES[n.kind], 2.5 if n.kind == 'objective' else 1.5)]
        if n.feasible:
            mx, my = b['x'] + b['width'] - PAD - 9, b['y'] + PAD + 9
            if n.feasible == 'yes':
                prims.append({'kind': 'ellipse', 'bounds': {'x': mx - 8, 'y': my - 8, 'width': 16, 'height': 16}, 'paint': {'fill': 'none', 'stroke': GREEN, 'stroke-width': 2}})
            else:
                prims += [line((mx - 6, my - 6), (mx + 6, my + 6), RED, 2), line((mx - 6, my + 6), (mx + 6, my - 6), RED, 2)]
        c = b['y'] + PAD
        weight = 700 if n.kind == 'objective' else 600 if n.kind == 'step' else 400
        for j, row_text in enumerate(n.lines):
            if row_text:
                prims.append(text(row_text, tx, c + size + row * j, size, {'font-weight': weight}))
        c += row * len(n.lines)
        if n.note_lines:
            for j, row_text in enumerate(n.note_lines):
                prims.append(text(row_text, tx, c + 4 + 11 + NOTE_LINE * j, 11, {'opacity': 0.7}))
            c += 4 + NOTE_LINE * len(n.note_lines)
        if n.count:
            prims.append(text(n.count, tx, c + 4 + 11, 11, {'font-weight': 600, 'opacity': 0.85}))
        drawn.append(item(n.record.id, 'content', b, prims))
    every = list(boxes.values())
    left_all, right_all = min(b['x'] for b in every), max(b['x'] + b['width'] for b in every)
    top_all, bottom_all = min(b['y'] for b in every), max(b['y'] + b['height'] for b in every)
    caption = '%s, %s, %s' % (_plural(sum(n.kind == 'step' for n in nodes), 'step', 'steps'), _plural(sum(n.kind == 'failure' for n in nodes), 'possible failure', 'possible failures'),
                              _plural(sum(n.kind == 'countermeasure' for n in nodes), 'countermeasure', 'countermeasures'))
    strip = {'x': left_all, 'y': bottom_all + 24, 'width': estimate(caption, 13) + 16, 'height': 28.0}
    drawn.append(item('view', 'content', strip, [rounded(strip['x'], strip['y'], strip['width'], 28, 6, '#f8fafc', '#94a3b8', 1), text(caption, left_all + 8, bottom_all + 24 + 19, 13, {'font-weight': 600})]))
    drawn.extend(note_items(view, document, notes, right_all, top_all))
    return drawn, None
