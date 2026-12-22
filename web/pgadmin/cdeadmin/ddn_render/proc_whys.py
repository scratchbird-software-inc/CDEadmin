##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Why-trees, ``whys.tree@1`` (``rendering-five-whys.md``, ``whysTree`` in ``graph-profiles.ts``): the problem at the left, its answers, evidence and actions to the right.

The nodes are placed by the tree layout of ``rendering-layout.md`` section 5 (direction right, gap 56, row gap 16) and then each is moved to the left side of its cell;
each link is a bar-and-elbow connector from the parent's right side to the child's left side; the caption counts the deepest level and the supported and rejected whys."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from .layout import LayoutLink, LayoutNode, Settings, graph_layout
from . import proc_kit_quality as kit

# kind: (width, size, line height, minimum height, icon column, right column)
KINDS = {'problem': (250.0, 14.0, 18.0, 52.0, 24.0, 0.0), 'why': (250.0, 13.0, 17.0, 52.0, 24.0, 26.0),
         'evidence': (190.0, 12.0, 15.0, 34.0, 18.0, 0.0), 'action': (220.0, 13.0, 17.0, 44.0, 18.0, 0.0)}
STATUSES = ('proposed', 'supported', 'rejected')
PAD, GAP, ROW_GAP, NOTE_LINE = 10.0, 56.0, 16.0, 14.0
SLATE, GREEN, RED, VIOLET, TEAL, LINE = '#64748b', '#15803d', '#b91c1c', '#6d28d9', '#0f766e', '#94a3b8'


class _Node:
    def __init__(self, record: parse.Record) -> None:
        setting = kit.section(record.props, 'x_whys')
        kind = setting.get('kind')
        self.record = record
        self.kind = kind if kind in KINDS else 'why'
        status = setting.get('status')
        self.status = (status if status in STATUSES else 'proposed') if self.kind == 'why' else ''
        self.title = kit.title_of(record)
        self.note = kit.text_of(setting.get('note'))
        self.owner = kit.text_of(setting.get('owner')) if self.kind == 'action' else ''
        self.level = 0
        self.title_lines: list[str] = []
        self.note_lines: list[str] = []
        self.owner_lines: list[str] = []
        self.width = 0.0
        self.height = 0.0
        self.box: tuple[float, float] = (0.0, 0.0)


def _levels(nodes: list[_Node], links: list[tuple[_Node, _Node]]) -> None:
    """The level of a why: the whys on the way from a problem to it along a breadth-first walk from every problem (evidence and actions pass without counting)."""
    children: dict[int, list[_Node]] = {}
    for parent, child in links:
        children.setdefault(id(parent), []).append(child)
    seen = {id(n) for n in nodes if n.kind == 'problem'}
    queue = [(n, 0) for n in nodes if n.kind == 'problem']
    while queue:
        current, count = queue.pop(0)
        for child in children.get(id(current), []):
            if id(child) in seen:
                continue
            seen.add(id(child))
            here = count + 1 if child.kind == 'why' else count
            if child.kind == 'why':
                child.level = here
            queue.append((child, here))


def _issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    """``completeProfileDiagnostics``: DDN-WHYS-PROBLEM, -CYCLE and -PARENT are errors unless marked ``incomplete`` (a warning in a draft, an error in a review);
    the others are warnings."""
    always = code in ('DDN-WHYS-PROBLEM', 'DDN-WHYS-CYCLE', 'DDN-WHYS-PARENT') and not flags.get('incomplete')
    out: dict[str, Any] = {'code': code, 'severity': 'error' if always else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def _diagnose(view: parse.Record, elements: list[parse.Record], relation_records: list[parse.Record], diagnostics: list[dict[str, Any]]) -> None:
    """``computeWhys`` (whys.ts): the issues of the tree, in the order the reference finds them."""
    def clean(v: Any) -> str:
        return v.strip() if isinstance(v, str) else ''

    objects = [r for r in elements if r.role == 'object']
    keys = [r.id for r in objects]
    children: dict[str, list[str]] = {k: [] for k in keys}
    parents: dict[str, list[str]] = {k: [] for k in keys}
    for rel in relation_records:
        if rel.role != 'assoc' or len(rel.endpoints) < 2:
            continue
        a, z = rel.endpoints[0], rel.endpoints[1]
        if a not in children or z not in children or a == z:
            continue
        if z not in children[a]:
            children[a].append(z)
        if a not in parents[z]:
            parents[z].append(a)
    meta = {r.id: kit.section(r.props, 'x_whys') for r in objects}
    kinds = {k: (clean(meta[k].get('kind')) if clean(meta[k].get('kind')) in KINDS else 'why') for k in keys}
    status = {k: (clean(meta[k].get('status')) if clean(meta[k].get('status')) in STATUSES else 'proposed') if kinds[k] == 'why' else '' for k in keys}
    problems = [k for k in keys if kinds[k] == 'problem']
    issues: list[dict[str, Any]] = []
    if len(problems) > 1:
        issues.append(_issue('DDN-WHYS-PROBLEM', 'A why-tree has exactly one problem, and %d nodes are kind problem' % len(problems), problems[1]))
    elif not problems and keys:
        issues.append(_issue('DDN-WHYS-PROBLEM', 'A why-tree needs one node with x_whys.kind problem', keys[0], incomplete=True))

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
        issues.append(_issue('DDN-WHYS-CYCLE', 'The links go round in a circle through %s: an answer cannot explain itself' % ('one node' if len(in_cycle) == 1 else '%d nodes' % len(in_cycle)), in_cycle[0]))
    for k in keys:
        count = len(parents[k])
        if kinds[k] == 'problem':
            if count:
                issues.append(_issue('DDN-WHYS-PARENT', 'The problem is the start of the tree and cannot have a parent', k))
        elif count > 1:
            issues.append(_issue('DDN-WHYS-PARENT', 'This node has %d parents; a node answers exactly one question' % count, k))
        elif not count:
            issues.append(_issue('DDN-WHYS-PARENT', 'This node has no parent: connect it to the node it answers', k, incomplete=True))
    for k in keys:
        if kinds[k] == 'why' and status[k] == 'supported' and not any(kinds[c] == 'evidence' for c in children[k]):
            issues.append(_issue('DDN-WHYS-EVIDENCE', 'This why is marked supported but has no evidence under it', k))
        if kinds[k] == 'action' and parents[k]:
            parent = parents[k][0]
            if not (kinds[parent] == 'why' and status[parent] == 'supported'):
                issues.append(_issue('DDN-WHYS-ACTION', 'This action is not under a supported why', k))
    for k in keys:
        if clean(meta[k].get('status')) and kinds[k] != 'why':
            issues.append(_issue('DDN-WHYS-STATUS', 'A status is read on a why only', k))
    for issue in issues:
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    _diagnose(view, elements, relation_records, diagnostics)
    nodes = [_Node(r) for r in elements if r.role == 'object']
    by_id = {n.record.id: n for n in nodes}
    links: list[tuple[parse.Record, _Node, _Node]] = []
    for rel in relation_records:
        if len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id and rel.endpoints[0] != rel.endpoints[1]:
            links.append((rel, by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]))
    _levels(nodes, [(a, b) for _r, a, b in links])
    for n in nodes:
        width, size, lh, minimum, icon, right = KINDS[n.kind]
        limit = width - PAD - icon - 8 - PAD - right
        n.title_lines = kit.wrap(n.title, limit, size)
        n.note_lines = kit.wrap(n.note, limit, 11) if n.note else []
        n.owner_lines = kit.wrap('Owner: ' + n.owner, limit, 11) if n.owner else []
        content = PAD + lh * len(n.title_lines) + (4 + NOTE_LINE * len(n.note_lines) if n.note_lines else 0) + (4 + NOTE_LINE * len(n.owner_lines) if n.owner_lines else 0) + PAD
        n.width, n.height = width, max(minimum, content)
    items: list[dict[str, Any]] = []
    if not nodes:
        return items + kit.note_items(view, document, 24.0, 64.0), None
    max_w = max(n.width for n in nodes)
    positions = graph_layout([LayoutNode(n.record.id, (0.0, 0.0, n.width, n.height)) for n in nodes],
                             [LayoutLink(a.record.id, b.record.id) for _r, a, b in links], Settings(algorithm='tree', direction='right', gap=GAP, row_gap=ROW_GAP))
    for n in nodes:
        at = positions[n.record.id]
        n.box = (at[0] - (max_w - n.width) / 2, at[1])
    # the links
    for rel, a, z in links:
        sx, sy = a.box[0] + a.width, a.box[1] + a.height / 2
        ex, ey = z.box[0], z.box[1] + z.height / 2
        bar = ex - GAP / 2
        left, right = min(sx, bar, ex), max(sx, bar, ex)
        items.append(kit.item(rel.id, kit.bounds(left, min(sy, ey), right - left, abs(ey - sy)),
                              [kit.path('M%s,%sH%sV%sH%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(bar), kit.fmt(ey), kit.fmt(ex)), 'none', SLATE, 1.5)], 'relations'))
    # the nodes
    for n in nodes:
        x, y = n.box
        width, size, lh, _minimum, icon, _right = KINDS[n.kind]
        tx, icx = x + PAD + icon + 8, x + PAD + icon / 2
        icy = y + PAD + (9 if n.kind in ('evidence', 'action') else 11)
        if n.kind == 'problem':
            stroke = '#dc2626'
        elif n.kind == 'why':
            stroke = GREEN if n.status == 'supported' else RED if n.status == 'rejected' else SLATE
        else:
            stroke = LINE if n.kind == 'evidence' else TEAL
        fill = {'problem': '#fef2f2', 'evidence': '#f1f5f9', 'action': '#f0fdfa'}.get(n.kind, '#ffffff')
        prims: list[dict[str, Any]] = [kit.rounded(x, y, n.width, n.height, fill, stroke, 8, 2.5 if n.kind == 'problem' else 1.5)]
        if n.kind == 'problem':
            prims += [kit.oval(icx - 12, icy - 12, 24, 24, '#ffffff', '#dc2626', 2), kit.label('?', icx, icy + 5, 15, {'text-anchor': 'middle', 'font-weight': 700})]
        elif n.kind == 'why':
            prims += [kit.oval(icx - 11, icy - 11, 22, 22, '#ffffff', VIOLET, 1.5),
                      kit.label(str(n.level) if n.level else '–', icx, icy + 4.5, 12, {'text-anchor': 'middle', 'font-weight': 700})]
            mx, my = x + n.width - PAD - 9, y + PAD + 11
            mark_fill = GREEN if n.status == 'supported' else '#ffffff'
            mark_stroke = GREEN if n.status == 'supported' else RED if n.status == 'rejected' else SLATE
            prims.append(kit.oval(mx - 9, my - 9, 18, 18, mark_fill, mark_stroke, 2))
            if n.status == 'supported':
                prims += [kit.line((mx - 5, my), (mx - 1.5, my + 4), '#ffffff', 2.5), kit.line((mx - 1.5, my + 4), (mx + 5, my - 4), '#ffffff', 2.5)]
            if n.status == 'rejected':
                prims += [kit.line((mx - 4, my - 4), (mx + 4, my + 4), RED, 2), kit.line((mx - 4, my + 4), (mx + 4, my - 4), RED, 2)]
        elif n.kind == 'evidence':
            x0, y0 = icx - 6, icy - 8
            prims += [kit.path('M%s,%sH%sL%s,%sV%sH%sZ' % (kit.fmt(x0), kit.fmt(y0), kit.fmt(x0 + 8), kit.fmt(x0 + 12), kit.fmt(y0 + 4), kit.fmt(y0 + 15), kit.fmt(x0)), '#ffffff', SLATE, 1.2),
                      kit.line((x0 + 2, y0 + 8), (x0 + 10, y0 + 8), SLATE, 1), kit.line((x0 + 2, y0 + 11), (x0 + 10, y0 + 11), SLATE, 1)]
        else:
            prims += [kit.line((icx - 8, icy), (icx + 4, icy), TEAL, 2), kit.polygon([(icx + 9, icy), (icx + 3, icy - 4.5), (icx + 3, icy + 4.5)], TEAL, TEAL, 1)]
        c = y + PAD
        for k, text in enumerate(n.title_lines):
            if text:
                extra: dict[str, Any] = {'font-weight': 700 if n.kind == 'problem' else 400}
                if n.status == 'rejected':
                    extra.update({'opacity': 0.75, 'text-decoration': 'line-through'})
                prims.append(kit.label(text, tx, c + size + lh * k, size, extra))
        c += lh * len(n.title_lines)
        if n.note_lines:
            prims += [kit.label(t, tx, c + 4 + 11 + NOTE_LINE * k, 11, {'opacity': 0.7}) for k, t in enumerate(n.note_lines)]
            c += 4 + NOTE_LINE * len(n.note_lines)
        if n.owner_lines:
            prims += [kit.label(t, tx, c + 4 + 11 + NOTE_LINE * k, 11, {'font-weight': 600, 'opacity': 0.85}) for k, t in enumerate(n.owner_lines)]
            c += 4 + NOTE_LINE * len(n.owner_lines)
        items.append(kit.item(n.record.id, kit.bounds(x, y, n.width, n.height), prims))
    whys = [n for n in nodes if n.kind == 'why']
    deepest = max([n.level for n in whys], default=0)
    caption = 'Deepest level: %d · %d supported · %d rejected' % (deepest, sum(1 for n in whys if n.status == 'supported'), sum(1 for n in whys if n.status == 'rejected'))
    left = min(n.box[0] for n in nodes)
    right = max(n.box[0] + n.width for n in nodes)
    top = min(n.box[1] for n in nodes)
    bottom = max(n.box[1] + n.height for n in nodes)
    wide = kit.estimate(caption, 13) + 16
    items.append(kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                          [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(caption, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})]))
    items += kit.note_items(view, document, right + 24, top)
    return items, None
