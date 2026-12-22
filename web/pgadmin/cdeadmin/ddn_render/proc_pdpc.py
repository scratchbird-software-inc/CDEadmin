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


PARENT_KIND = {'step': 'objective', 'failure': 'step', 'countermeasure': 'failure'}


def _issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    """``completeProfileDiagnostics``: DDN-PDPC-OBJECTIVE, -PARENT and -CYCLE are errors unless marked ``incomplete`` (a warning in a draft, an error in a review);
    the others are warnings."""
    always = code in ('DDN-PDPC-OBJECTIVE', 'DDN-PDPC-PARENT', 'DDN-PDPC-CYCLE') and not flags.get('incomplete')
    out: dict[str, Any] = {'code': code, 'severity': 'error' if always else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def _diagnose(view: parse.Record, objects: list[parse.Record], relation_records: list[parse.Record], diagnostics: list[dict[str, Any]]) -> None:
    """``computePdpc`` (pdpc.ts): the issues of the chart, in the order the reference finds them."""
    def clean(v: Any) -> str:
        return v.strip() if isinstance(v, str) else ''

    keys = [r.id for r in objects]
    children: dict[str, list[str]] = {k: [] for k in keys}
    parents: dict[str, list[str]] = {k: [] for k in keys}
    for rel in relation_records:
        if rel.role != 'assoc' or len(rel.endpoints) < 2:
            continue
        a, z = rel.endpoints[0], rel.endpoints[1]
        if a not in children or z not in children:
            continue
        if z not in children[a]:
            children[a].append(z)
        if a not in parents[z]:
            parents[z].append(a)
    meta = {r.id: setting(r, 'x_pdpc') for r in objects}
    kinds = {k: (clean(meta[k].get('kind')) if clean(meta[k].get('kind')) in KINDS else 'step') for k in keys}
    issues: list[dict[str, Any]] = []
    objectives = [k for k in keys if kinds[k] == 'objective']
    if len(objectives) > 1:
        issues.append(_issue('DDN-PDPC-OBJECTIVE', 'A chart has exactly one objective, and %d nodes are kind objective' % len(objectives), objectives[1]))
    elif not objectives and keys:
        issues.append(_issue('DDN-PDPC-OBJECTIVE', 'A chart needs one node with x_pdpc.kind objective', keys[0], incomplete=True))
    for k in keys:
        wanted = PARENT_KIND.get(kinds[k])
        if not wanted:
            if parents[k]:
                issues.append(_issue('DDN-PDPC-PARENT', 'The objective is the top of the chart and cannot have a parent', k))
            continue
        if any(kinds[p] != wanted for p in parents[k]):
            issues.append(_issue('DDN-PDPC-PARENT', 'A %s hangs under a %s, and this one is linked from something else' % (kinds[k], wanted), k))
        elif len(parents[k]) > 1:
            issues.append(_issue('DDN-PDPC-PARENT', 'This node has %d parents; a %s hangs under exactly one %s' % (len(parents[k]), kinds[k], wanted), k))
        elif not parents[k]:
            issues.append(_issue('DDN-PDPC-ORPHAN', 'This %s has no parent: connect it to the %s it hangs under' % (kinds[k], wanted), k))

    def reaches(start: str, target: str) -> bool:
        seen: set[str] = set()
        stack = list(children[start])
        while stack:
            at = stack.pop()
            if at == target:
                return True
            if at in seen:
                continue
            seen.add(at)
            stack.extend(children[at])
        return False

    in_cycle = [k for k in keys if reaches(k, k)]
    if in_cycle:
        issues.append(_issue('DDN-PDPC-CYCLE', 'The links go round in a circle through %s: a node cannot hang under itself' % ('one node' if len(in_cycle) == 1 else '%d nodes' % len(in_cycle)), in_cycle[0]))
    for k in keys:
        if kinds[k] == 'failure' and not any(kinds[c] == 'countermeasure' for c in children[k]):
            issues.append(_issue('DDN-PDPC-UNCOVERED', 'This failure has no countermeasure under it', k))
    for k in keys:
        written = clean(meta[k].get('feasible'))
        if not written:
            continue
        if kinds[k] != 'countermeasure':
            issues.append(_issue('DDN-PDPC-FEASIBLE', 'A feasible mark is read on a countermeasure only', k))
        elif written not in ('yes', 'no'):
            issues.append(_issue('DDN-PDPC-FEASIBLE', 'feasible is yes or no; any other word is not drawn', k))
    for issue in issues:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    chosen, relation_records = members(view, document)
    objects = [r for r in chosen if r.role == 'object']
    notes = [r for r in chosen if r.role == 'note']
    _diagnose(view, objects, relation_records, diagnostics)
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
