##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""OKR trees, ``okr.tree@1`` (``rendering-okr.md``, ``okrTree`` in ``graph-profiles.ts``, the rules in ``OKR-RULES.md``).

A band names the review period; the objectives stand in a row beneath it (the row of roots of the tree layout, cells 256 wide, gap 48) and under each its key results and
initiatives are stacked in the order written. The one computed value is the linear progress of a key result, ``(current - start) / (target - start)`` as a whole percentage."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

PAD, COL_W, GAP, LEVEL, VGAP, DETAIL, RAIL, BAND_H, BAND_GAP = 10.0, 256.0, 48.0, 28.0, 14.0, 14.0, 12.0, 32.0, 12.0
# kind: (width, title size, line height, smallest height, indent)
KINDS = {'objective': (256.0, 15.0, 19.0, 52.0, 0.0), 'result': (232.0, 14.0, 18.0, 48.0, 24.0), 'initiative': (208.0, 13.0, 17.0, 40.0, 48.0)}
SLATE, GREEN, RED, BLUE, RULE = '#64748b', '#15803d', '#b91c1c', '#1d4ed8', '#94a3b8'
PARENT_KINDS = {'objective': (), 'result': ('objective',), 'initiative': ('result', 'objective')}


def _finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def progress(start: Any, current: Any, target: Any) -> int | None:
    """The linear progress as a whole percentage: 12 significant digits, a half rounds up, minus zero is 0, no clamping."""
    if not (_finite(start) and _finite(current) and _finite(target)) or target == start:
        return None
    percent = float('%.12g' % ((current - start) / (target - start) * 100))
    value = math.floor(percent + 0.5)
    return 0 if value == 0 else int(value)


class _Node:
    def __init__(self, record: parse.Record) -> None:
        setting = kit.section(record.props, 'x_okr')
        self.record = record
        self.written = kit.text_of(setting.get('kind'))
        self.kind = self.written if self.written in KINDS else 'result'
        self.title = kit.title_of(record)
        self.raw = setting
        self.owner = kit.text_of(setting.get('owner'))
        self.note = kit.text_of(setting.get('note'))
        result = self.kind == 'result'
        self.start, self.current, self.target = [setting.get(k) if result and _finite(setting.get(k)) else None for k in ('start', 'current', 'target')]
        self.unit = kit.text_of(setting.get('unit')) if result else ''
        self.status = kit.text_of(setting.get('status')) if self.kind == 'initiative' else ''
        parts = [p % kit.number_text(v) for p, v in (('start %s', self.start), ('now %s', self.current), ('target %s', self.target)) if v is not None]
        self.numbers = (', '.join(parts) + (' ' + self.unit if self.unit else '')) if parts else ''
        self.progress = progress(setting.get('start'), setting.get('current'), setting.get('target')) if result else None
        self.parents: list[_Node] = []
        self.children: list[_Node] = []
        self.title_lines: list[str] = []
        self.detail_lines: list[str] = []
        self.progress_text = ''
        self.width = 0.0
        self.height = 0.0

    @property
    def id(self) -> str:
        return self.record.id


def _issues(nodes: list[_Node], period: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(code: str, severity: str, message: str, node: _Node | None, incomplete: bool = False) -> None:
        out.append({'code': code, 'severity': severity, 'message': message, 'target': node.id if node else 'view', **({'incomplete': True} if incomplete else {})})
    for n in nodes:
        if not n.written:
            add('DDN-OKR-KIND', 'warning', 'This node has no kind: set x_okr.kind to objective, result or initiative (it is drawn as a key result)', n, True)
        elif n.written not in KINDS:
            add('DDN-OKR-KIND', 'error', '"%s" is not a kind: use objective, result or initiative (it is drawn as a key result)' % n.written, n)
    for n in nodes:
        allowed = PARENT_KINDS[n.kind]
        if not allowed:
            if n.parents:
                add('DDN-OKR-PARENT', 'error', 'An objective is at the top of the tree and cannot have a parent', n)
            continue
        wanted = 'an objective' if len(allowed) == 1 else 'a key result or an objective'
        name = 'key result' if n.kind == 'result' else n.kind
        if any(p.kind not in allowed for p in n.parents):
            add('DDN-OKR-PARENT', 'error', 'A %s hangs under %s, and this one is linked from something else' % (name, wanted), n)
        elif len(n.parents) > 1:
            add('DDN-OKR-PARENT', 'error', 'This node has %d parents; it hangs under exactly one' % len(n.parents), n)
        elif not n.parents:
            add('DDN-OKR-ORPHAN', 'warning', 'This %s has no parent: connect it to %s' % (name, wanted), n)

    def reaches(start: _Node, target: _Node) -> bool:
        seen: set[int] = set()
        stack = list(start.children)
        while stack:
            at = stack.pop()
            if at is target:
                return True
            if id(at) in seen:
                continue
            seen.add(id(at))
            stack.extend(at.children)
        return False
    cyclic = [n for n in nodes if reaches(n, n)]
    if cyclic:
        add('DDN-OKR-CYCLE', 'error', 'The links go round in a circle through %s: a node cannot hang under itself' % ('one node' if len(cyclic) == 1 else '%d nodes' % len(cyclic)), cyclic[0])
    for n in nodes:
        if n.kind != 'result':
            continue
        for name in ('start', 'current', 'target'):
            value = n.raw.get(name)
            if value is not None and not _finite(value):
                shown = str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else '"%s"' % value
                add('DDN-OKR-NUMBER', 'error', '%s is a finite number, and %s is not one' % (name, shown), n)
        if _finite(n.raw.get('start')) and _finite(n.raw.get('target')) and n.raw.get('start') == n.raw.get('target'):
            add('DDN-OKR-TARGET', 'error', 'target equals start, so the progress formula would divide by zero: give the target a different number', n)
        if n.written == 'result' and n.raw.get('target') is None:
            add('DDN-OKR-MEASURE', 'warning', 'This key result is not measurable as written: set a target', n)
    for n in nodes:
        if n.written == 'objective' and not n.owner:
            add('DDN-OKR-OWNER', 'warning', 'This objective has no owner: set x_okr.owner', n)
    if not period and nodes:
        add('DDN-OKR-PERIOD', 'warning', 'This view has no review period: set the view option period, for example "2026 Q1"', None, True)
    return out


def _plural(count: int, word: str) -> str:
    return '%d %s%s' % (count, word, '' if count == 1 else 's')


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    nodes = [_Node(r) for r in elements if r.role == 'object']
    by_id = {n.id: n for n in nodes}
    links: list[tuple[parse.Record, _Node, _Node]] = []
    for rel in relation_records:
        if len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id:
            a, z = by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]
            links.append((rel, a, z))
            if z not in a.children:
                a.children.append(z)
            if a not in z.parents:
                z.parents.append(a)
    period = kit.text_of(kit.option(view, 'period'))
    diagnostics.extend(_issues(nodes, period))
    items: list[dict[str, Any]] = []
    if not nodes:
        return kit.note_items(view, document, 24.0, 64.0), None
    for n in nodes:
        width, size, line, minimum, _indent = KINDS[n.kind]
        limit = width - 2 * PAD
        n.title_lines = kit.wrap(n.title, limit, size)
        details = [t for t in ('Owner: ' + n.owner if n.owner else '', n.numbers, 'Status: ' + n.status if n.status else '', n.note) if t]
        n.detail_lines = [ln for d in details for ln in kit.wrap(d, limit, 11)]
        n.progress_text = 'Progress: %d%%' % n.progress if n.progress is not None else ''
        content = PAD + line * len(n.title_lines) + (4 + DETAIL * len(n.detail_lines) if n.detail_lines else 0) + (4 + 16 if n.progress_text else 0) + PAD
        n.width, n.height = width, max(minimum, content)
    boxes: dict[str, tuple[float, float]] = {}
    objectives = [n for n in nodes if n.kind == 'objective']
    left = 32.0
    band_top = 64.0
    top = band_top + BAND_H + BAND_GAP if period else band_top
    for i, o in enumerate(objectives):
        boxes[o.id] = (left + (COL_W + GAP) * i, top)
    row_height = max((o.height for o in objectives), default=0.0)

    def parent_of(n: _Node) -> _Node | None:
        if n.kind == 'objective':
            return None
        return next((p for p in n.parents if p.kind == 'objective' or (p.kind == 'result' and n.kind == 'initiative')), None)

    def kids_of(parent: _Node) -> list[_Node]:
        return [n for n in nodes if parent_of(n) is parent]

    def stack(members: list[_Node], x: float, y0: float) -> None:
        y = y0
        for n in members:
            boxes[n.id] = (x + KINDS[n.kind][4], y)
            y += n.height + VGAP
    for o in objectives:
        column = [m for c in kids_of(o) for m in ([c] + kids_of(c) if c.kind == 'result' else [c])]
        stack(column, boxes[o.id][0], top + row_height + LEVEL)
    right_of = max((boxes[o.id][0] + o.width for o in objectives), default=left - GAP) + GAP
    loose = [n for n in nodes if n.id not in boxes and parent_of(n) is None]
    stack([m for p in loose for m in ([p] + kids_of(p) if p.kind == 'result' else [p])], right_of, top)
    # the links, behind the boxes
    link_items: list[dict[str, Any]] = []
    for rel, a, z in links:
        if a.id not in boxes or z.id not in boxes:
            continue
        ax, ay = boxes[a.id]
        zx, zy = boxes[z.id]
        if (a.kind == 'objective' and z.kind in ('result', 'initiative')) or (a.kind == 'result' and z.kind == 'initiative'):
            sx, sy, ey = ax + RAIL, ay + a.height, zy + z.height / 2
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, zx), min(sy, ey), abs(zx - sx), abs(ey - sy)),
                                       [kit.path('M%s,%sV%sH%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(ey), kit.fmt(zx)), 'none', SLATE, 1.5)], 'relations'))
        else:
            sx, sy, ex, ey = ax + a.width / 2, ay + a.height, zx + z.width / 2, zy
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, ex), min(sy, ey), abs(ex - sx), abs(ey - sy)),
                                       [kit.path('M%s,%sL%s,%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(ex), kit.fmt(ey)), 'none', RED, 1.5, '4 3')], 'relations'))
    node_items: list[dict[str, Any]] = []
    for n in nodes:
        if n.id not in boxes:
            continue
        x, y = boxes[n.id]
        _w, size, line, _m, _i = KINDS[n.kind]
        stroke = BLUE if n.kind == 'objective' else GREEN if n.kind == 'initiative' else SLATE
        fill = '#eff6ff' if n.kind == 'objective' else '#f0fdf4' if n.kind == 'initiative' else '#ffffff'
        prims: list[dict[str, Any]] = [kit.rounded(x, y, n.width, n.height, fill, stroke, 8, 2.5 if n.kind == 'objective' else 1.5)]
        c = y + PAD
        weight = 700 if n.kind == 'objective' else 600 if n.kind == 'result' else 400
        for k, text in enumerate(n.title_lines):
            if text:
                prims.append(kit.label(text, x + PAD, c + size + line * k, size, {'font-weight': weight}))
        c += line * len(n.title_lines)
        if n.detail_lines:
            prims += [kit.label(t, x + PAD, c + 4 + 11 + DETAIL * k, 11, {'opacity': 0.7}) for k, t in enumerate(n.detail_lines)]
            c += 4 + DETAIL * len(n.detail_lines)
        if n.progress_text:
            prims.append(kit.label(n.progress_text, x + PAD, c + 4 + 12, 12, {'font-weight': 700}))
        node_items.append(kit.item(n.id, kit.bounds(x, y, n.width, n.height), prims))
    placed = [n for n in nodes if n.id in boxes]
    left_all = min(boxes[n.id][0] for n in placed)
    top_all = min(boxes[n.id][1] for n in placed)
    bottom_all = max(boxes[n.id][1] + n.height for n in placed)
    right_all = max(boxes[n.id][0] + n.width for n in placed)
    marks: list[dict[str, Any]] = []
    if period:
        text = 'Review period: ' + period
        width = max(right_all - left_all, kit.estimate(text, 14) + 24)
        right_all = max(right_all, left_all + width)
        marks.append(kit.item('view', kit.bounds(left_all, band_top, width, BAND_H),
                              [kit.rounded(left_all, band_top, width, BAND_H, '#f1f5f9', RULE, 6, 1), kit.label(text, left_all + 12, band_top + 21, 14, {'font-weight': 600})]))
    caption = '%s, %s, %s' % (_plural(sum(n.kind == 'objective' for n in nodes), 'objective'), _plural(sum(n.kind == 'result' for n in nodes), 'key result'),
                              _plural(sum(n.kind == 'initiative' for n in nodes), 'initiative'))
    wide = kit.estimate(caption, 13) + 16
    node_items.append(kit.item('view', kit.bounds(left_all, bottom_all + 24, wide, 28),
                               [kit.rounded(left_all, bottom_all + 24, wide, 28, '#f8fafc', RULE, 6, 1), kit.label(caption, left_all + 8, bottom_all + 24 + 19, 13, {'font-weight': 600})]))
    node_items += kit.note_items(view, document, right_all + 24, band_top if period else top_all)
    return link_items + marks + node_items, None
