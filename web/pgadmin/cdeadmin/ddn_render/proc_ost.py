##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Opportunity solution trees, ``ost.tree@1`` (``rendering-opportunity-tree.md``, ``ostTree`` in ``graph-profiles.ts``, the kinds, checks and tree in ``profiles/src/ost.ts``, the rules in ``OST-RULES.md``).

One outcome at the top, then a row for each step down: opportunities, solutions, assumptions, tests. Each node hangs under the first linked node of an allowed kind that does not close a
circle; the places across the page are the tree layout (a leaf takes the next whole number, a parent the mean of its first and last child), the rows are stacked by fixed arithmetic.
Every authored text is drawn and a card grows to hold it. The only values worked out are the caption counts."""

from __future__ import annotations

import math
from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit

KINDS = ('outcome', 'opportunity', 'solution', 'assumption', 'test')
PARENT_KINDS = {'outcome': (), 'opportunity': ('outcome', 'opportunity'), 'solution': ('opportunity',), 'assumption': ('solution',), 'test': ('assumption',)}
EVIDENCE = ('customer', 'inferred')
STATUSES = ('planned', 'running', 'done')
# kind: (title size, line height, smallest height, weight, fill, outline, outline width)
STYLES = {'outcome': (15.0, 19.0, 56.0, 700, '#eff6ff', '#1d4ed8', 2.5), 'opportunity': (14.0, 18.0, 52.0, 600, '#f5f3ff', '#6d28d9', 1.5),
          'solution': (14.0, 18.0, 52.0, 600, '#f0fdfa', '#0f766e', 1.5), 'assumption': (14.0, 18.0, 52.0, 600, '#fffbeb', '#b45309', 1.5),
          'test': (14.0, 18.0, 52.0, 600, '#f0fdf4', '#15803d', 1.5), 'plain': (14.0, 18.0, 52.0, 600, '#ffffff', '#64748b', 1.5)}
PAD, MIN_W, GAP, LEVEL, HEAD, DETAIL, TAG_PAD = 10.0, 232.0, 24.0, 48.0, 16.0, 14.0, 6.0
SLATE, LINE, RED = '#64748b', '#94a3b8', '#b91c1c'      # the tag word is drawn in the text colour: the reference's #4c1d95 resolves to it
Box = tuple[float, float, float, float]


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def caption(o: int, s: int, a: int, t: int, done: int) -> str:
    return '%d %s, %d solution%s, %d assumption%s, %d test%s (%d done)' % (o, 'opportunity' if o == 1 else 'opportunities', s, '' if s == 1 else 's', a, '' if a == 1 else 's', t, '' if t == 1 else 's', done)


def analyse(inputs: list[dict[str, Any]], links: list[dict[str, Any]]) -> dict[str, Any]:
    """``computeOst``: the kinds, the tree parent of each node, the depths, the counts and the diagnostics. Inputs are dictionaries (nodes: key, title, kind, note, owner, source, evidence,
    status, result; links: from, to)."""
    issues: list[dict[str, Any]] = []

    def issue(code: str, message: str, target: str, severity: str, incomplete: bool = False) -> None:
        issues.append({'code': code, 'severity': severity, 'message': message, 'target': target, **({'incomplete': True} if incomplete else {})})

    keys = {n['key'] for n in inputs}
    children: dict[str, list[str]] = {n['key']: [] for n in inputs}
    parents: dict[str, list[str]] = {n['key']: [] for n in inputs}
    for link in links:
        if link['from'] not in keys or link['to'] not in keys:
            continue
        if link['to'] not in children[link['from']]:
            children[link['from']].append(link['to'])
        if link['from'] not in parents[link['to']]:
            parents[link['to']].append(link['from'])
    written = {n['key']: _clean(n['kind']) for n in inputs}
    kinds = {k: (w if w in KINDS else '') for k, w in written.items()}
    tree_parent: dict[str, str] = {}

    def reaches_back(start: str, target: str) -> bool:
        at: str | None = start
        seen: set[str] = set()
        while at is not None and at not in seen:
            if at == target:
                return True
            seen.add(at)
            at = tree_parent.get(at)
        return False

    for n in inputs:
        kind = kinds[n['key']]
        if not kind:
            continue
        allowed = PARENT_KINDS[kind]
        parent = next((p for p in parents[n['key']] if kinds[p] and kinds[p] in allowed and not reaches_back(p, n['key'])), None)
        if parent is not None:
            tree_parent[n['key']] = parent

    def depth_of(key: str) -> int:
        depth, at = 0, tree_parent.get(key)
        while at is not None:
            depth += 1
            at = tree_parent.get(at)
        return depth

    nodes: list[dict[str, Any]] = []
    for n in inputs:
        kind, evidence = kinds[n['key']], _clean(n['evidence'])
        nodes.append({'key': n['key'], 'title': n['title'], 'kind': kind, 'owner': _clean(n['owner']), 'note': _clean(n['note']), 'source': _clean(n['source']), 'evidence': evidence,
                      'mark': evidence if kind == 'opportunity' and evidence in EVIDENCE else '', 'status': _clean(n['status']), 'result': _clean(n['result']),
                      'parent': tree_parent.get(n['key']), 'parents': parents[n['key']], 'children': children[n['key']], 'depth': depth_of(n['key'])})
    for n in inputs:
        w = written[n['key']]
        if not w:
            issue('DDN-OST-KIND', 'This node has no kind: set x_ost.kind to outcome, opportunity, solution, assumption or test (it is drawn plain)', n['key'], 'warning', True)
        elif not kinds[n['key']]:
            issue('DDN-OST-KIND', '"%s" is not a kind: use outcome, opportunity, solution, assumption or test (it is drawn plain)' % w, n['key'], 'error')
    outcomes = [n for n in nodes if n['kind'] == 'outcome']
    if inputs and len(outcomes) != 1:
        issue('DDN-OST-OUTCOME', 'This tree has %d outcomes; it has exactly one' % len(outcomes) if outcomes else 'This tree has no outcome: set x_ost.kind outcome on the node at the top',
              outcomes[0]['key'] if outcomes else 'view', 'warning', True)
    wanted = {'outcome': 'nothing', 'opportunity': 'the outcome or an opportunity', 'solution': 'an opportunity', 'assumption': 'a solution', 'test': 'an assumption'}
    for n in nodes:
        if not n['kind']:
            if not n['parents']:
                issue('DDN-OST-ORPHAN', 'This node has no parent: connect it to the node above it', n['key'], 'warning')
            continue
        allowed = PARENT_KINDS[n['kind']]
        if n['kind'] == 'outcome':
            if n['parents']:
                issue('DDN-OST-PARENT', 'The outcome is at the top of the tree and cannot have a parent', n['key'], 'error')
            continue
        known = [p for p in n['parents'] if kinds[p]]
        if any(kinds[p] not in allowed for p in known):
            issue('DDN-OST-PARENT', 'A %s hangs under %s, and this one is linked from something else' % (n['kind'], wanted[n['kind']]), n['key'], 'error')
        elif len(n['parents']) > 1:
            issue('DDN-OST-PARENT', 'This node has %d parents; it hangs under exactly one' % len(n['parents']), n['key'], 'error')
        elif not n['parents']:
            issue('DDN-OST-ORPHAN', 'This %s has no parent: connect it to %s' % (n['kind'], wanted[n['kind']]), n['key'], 'warning')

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

    in_cycle = [n for n in inputs if reaches(n['key'], n['key'])]
    if in_cycle:
        issue('DDN-OST-CYCLE', 'The links go round in a circle through %s: a node cannot hang under itself' % ('one node' if len(in_cycle) == 1 else '%d nodes' % len(in_cycle)), in_cycle[0]['key'], 'error')
    for n in nodes:
        article = 'an' if n['kind'] == 'assumption' else 'a'
        if n['evidence']:
            if n['kind'] and n['kind'] != 'opportunity':
                issue('DDN-OST-EVIDENCE', 'Evidence is written on opportunities only, and this node is %s %s' % (article, n['kind']), n['key'], 'warning')
            elif n['kind'] == 'opportunity' and n['evidence'] not in EVIDENCE:
                issue('DDN-OST-EVIDENCE', '"%s" is not an evidence word: use customer (observed from customers directly) or inferred (inferred or machine suggested), or leave evidence out' % n['evidence'], n['key'], 'warning')
        if n['kind'] == 'opportunity' and n['evidence'] == 'customer' and not n['source']:
            issue('DDN-OST-SOURCE', 'This opportunity claims customer evidence but records no source: set x_ost.source, for example "interview 4"', n['key'], 'warning')
        if n['status']:
            if n['kind'] and n['kind'] != 'test':
                issue('DDN-OST-STATUS', 'A status is written on tests only, and this node is %s %s' % (article, n['kind']), n['key'], 'warning')
            elif n['kind'] == 'test' and n['status'] not in STATUSES:
                issue('DDN-OST-STATUS', '"%s" is not a status: use planned, running or done' % n['status'], n['key'], 'warning')
        if n['kind'] == 'assumption' and not any(kinds[c] == 'test' for c in n['children']):
            issue('DDN-OST-UNTESTED', 'This assumption has no test: add a test under it', n['key'], 'warning')
    count = lambda kind: sum(1 for n in nodes if n['kind'] == kind)
    return {'nodes': nodes, 'opportunities': count('opportunity'), 'solutions': count('solution'), 'assumptions': count('assumption'), 'tests': count('test'),
            'done': sum(1 for n in nodes if n['kind'] == 'test' and n['status'] == 'done'), 'issues': issues}


def _numbers(order: list[str], tree: list[tuple[str, str]]) -> dict[str, float]:
    """The tree layout across the page: in a postorder walk of the roots (in the order written) a leaf takes the next whole number, a parent the mean of its first and last child."""
    kids: dict[str, list[str]] = {k: [] for k in order}
    has_parent = set()
    for a, z in tree:
        kids[a].append(z)
        has_parent.add(z)
    number: dict[str, float] = {}
    leaf = 0

    def walk(key: str) -> None:
        nonlocal leaf
        for child in kids[key]:
            walk(child)
        if kids[key]:
            number[key] = (number[kids[key][0]] + number[kids[key][-1]]) / 2
        else:
            number[key] = float(leaf)
            leaf += 1
    for key in order:
        if key not in has_parent:
            walk(key)
    return number


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relation_records = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    by_id = {o.id: o for o in objects}
    ends: list[tuple[parse.Record, parse.Record, parse.Record] | None] = []
    for rel in relation_records:
        ok = len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id
        ends.append((rel, by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]) if ok else None)
    setting = lambda r: kit.section(r.props, 'x_ost')
    result = analyse([{'key': o.id, 'title': kit.title_of(o), **{k: setting(o).get(k) for k in ('kind', 'note', 'owner', 'source', 'evidence', 'status', 'result')}} for o in objects],
                     [{'from': e[1].id, 'to': e[2].id} for e in ends if e])
    diagnostics.extend(result['issues'])
    if not result['nodes']:
        return None
    placed: dict[str, dict[str, Any]] = {}
    for node in result['nodes']:
        size, line, min_h, weight, fill, stroke, stroke_w = STYLES[node['kind'] or 'plain']
        details = [d for d in ('Owner: ' + node['owner'] if node['owner'] else '', 'Source: ' + node['source'] if node['source'] else '',
                               'Evidence: ' + node['evidence'] if node['evidence'] and not node['mark'] else '', 'Status: ' + node['status'] if node['status'] else '',
                               'Result: ' + node['result'] if node['result'] else '', node['note']) if d]
        widest = max([0.0, *[kit.estimate(w, size) for w in node['title'].split()], *[kit.estimate(w, 11) for d in details for w in d.split()]])
        width = max(MIN_W, math.ceil(widest) + 2 * PAD)
        limit = width - 2 * PAD
        title_lines = kit.wrap(node['title'], limit, size)
        detail_lines = [ln for d in details for ln in kit.wrap(d, limit, 11)]
        head = HEAD if node['kind'] else 0
        height = max(min_h, PAD + (head + 2 if head else 0) + line * len(title_lines) + (4 + DETAIL * len(detail_lines) if detail_lines else 0) + PAD)
        placed[node['key']] = {'node': node, 'style': (size, line, weight, fill, stroke, stroke_w), 'title': title_lines, 'details': detail_lines, 'head': head, 'width': width, 'height': height}
    cell = max(p['width'] for p in placed.values())
    tree: list[tuple[str, str]] = []
    for e in ends:
        if e is None:
            continue
        a, z = e[1].id, e[2].id
        if placed[z]['node']['parent'] == a and (a, z) not in tree:
            tree.append((a, z))
    number = _numbers([n['key'] for n in result['nodes']], tree)
    top = 64.0
    rows = max(p['node']['depth'] for p in placed.values()) + 1
    row_height = [max([0.0, *[p['height'] for p in placed.values() if p['node']['depth'] == r]]) for r in range(rows)]
    row_top: list[float] = []
    for r, h in enumerate(row_height):
        row_top.append(row_top[r - 1] + row_height[r - 1] + LEVEL if r else top)
    boxes: dict[str, Box] = {}
    for key, p in placed.items():
        boxes[key] = (32.0 + number[key] * (cell + GAP) + (cell - p['width']) / 2, row_top[p['node']['depth']], p['width'], p['height'])
    out: list[dict[str, Any]] = []
    for key, p in placed.items():
        node, (size, line, weight, fill, stroke, stroke_w) = p['node'], p['style']
        b = boxes[key]
        tx = b[0] + PAD
        prims = [kit.rounded(b[0], b[1], b[2], b[3], fill, stroke, 8, stroke_w, '6 4' if node['mark'] == 'inferred' else None)]
        c = b[1] + PAD
        if p['head']:
            prims.append(kit.label(node['kind'].capitalize(), tx, c + 11, 11, {'font-weight': 600, 'opacity': 0.75}))
            if node['mark']:
                pw = math.ceil(kit.estimate(node['mark'], 10)) + 2 * TAG_PAD
                px = b[0] + b[2] - PAD - pw
                prims.append(kit.rounded(px, c - 2, pw, 16, '#ffffff', stroke, 8, 1, '3 2' if node['mark'] == 'inferred' else None))
                prims.append(kit.label(node['mark'], px + TAG_PAD, c - 2 + 12, 10, {'font-weight': 600}))
            c += p['head'] + 2
        for i, text in enumerate(p['title']):
            if text:
                prims.append(kit.label(text, tx, c + size + line * i, size, {'font-weight': weight}))
        c += line * len(p['title'])
        prims += [kit.label(text, tx, c + 4 + 11 + DETAIL * i, 11, {'opacity': 0.7}) for i, text in enumerate(p['details'])]
        out.append(kit.item(key, kit.bounds(*b), prims))
    link_items: list[dict[str, Any]] = []
    for e in ends:
        if e is None:
            continue
        rel, a_rec, z_rec = e
        a, z = boxes[a_rec.id], boxes[z_rec.id]
        sx, sy, ex = a[0] + a[2] / 2, a[1] + a[3], z[0] + z[2] / 2
        if placed[z_rec.id]['node']['parent'] == a_rec.id:
            depth = placed[a_rec.id]['node']['depth']
            bar = row_top[depth] + row_height[depth] + LEVEL / 2
            d = 'M%s,%sV%sH%sV%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(bar), kit.fmt(ex), kit.fmt(z[1]))
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, ex), sy, abs(ex - sx), z[1] - sy), [kit.path(d, 'none', SLATE, 1.5)], 'relations'))
        else:
            d = 'M%s,%sL%s,%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(ex), kit.fmt(z[1]))
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, ex), min(sy, z[1]), abs(ex - sx), abs(z[1] - sy)), [kit.path(d, 'none', RED, 1.5, '4 3')], 'relations'))
    every = list(boxes.values())
    left_all, right_all = min(b[0] for b in every), max(b[0] + b[2] for b in every)
    top_all, bottom_all = min(b[1] for b in every), max(b[1] + b[3] for b in every)
    text = caption(result['opportunities'], result['solutions'], result['assumptions'], result['tests'], result['done'])
    wide = kit.estimate(text, 13) + 16
    y = bottom_all + 24
    out.append(kit.item('view', kit.bounds(left_all, y, wide, 28), [kit.rounded(left_all, y, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(text, left_all + 8, y + 19, 13, {'font-weight': 600})]))
    return link_items + out + kit.note_items(view, document, right_all + 24, top_all), None
