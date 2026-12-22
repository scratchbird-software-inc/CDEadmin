##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Impact maps, ``impact.map@1`` (``rendering-impact-map.md``, ``impactMap`` in ``graph-profiles.ts``, the kinds, checks and tree in ``profiles/src/impact.ts``, the rules in ``IMPACT-RULES.md``).

One goal at the top, under it the actors, their impacts and their deliverables, one row for each step down, with the words Goal, Who, How and What in the margin. Every node
hangs under its first linked node of the allowed kind (``tree``); the places across the page are the tree layout of ``rendering-layout.md`` section 5 and the rows are stacked
by the arithmetic of the chapter. The experiment records of ``proc_exp.py`` are the same drawing with other kinds, a decision badge and no margin, so they use ``tree`` and
``draw`` from here. Nothing is scored or judged: every text is drawn as the author wrote it."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from .layout import LayoutLink, LayoutNode, Settings, graph_layout
from . import proc_kit_quality as kit

PAD, MIN_W, GAP, LEVEL, HEAD, DETAIL, MARGIN = 10.0, 232.0, 24.0, 48.0, 16.0, 14.0, 56.0
SLATE, LINE, RED = '#64748b', '#94a3b8', '#b91c1c'
# size, line height, smallest height, weight, fill, outline, outline width
Style = tuple[float, float, float, int, str, str, float]
PLAIN: Style = (14.0, 18.0, 52.0, 600, '#ffffff', '#64748b', 1.5)
KINDS: dict[str, Style] = {
    'goal': (15.0, 19.0, 56.0, 700, '#eff6ff', '#1d4ed8', 2.5), 'actor': (14.0, 18.0, 52.0, 600, '#f5f3ff', '#6d28d9', 1.5),
    'impact': (14.0, 18.0, 52.0, 600, '#f0fdfa', '#0f766e', 1.5), 'deliverable': (14.0, 18.0, 52.0, 600, '#fffbeb', '#b45309', 1.5)}
PARENT_KINDS = {'goal': (), 'actor': ('goal',), 'impact': ('actor',), 'deliverable': ('impact',)}
STATUS = ('idea', 'planned', 'building', 'shipped')
LEVELS = ('Goal', 'Who', 'How', 'What')
NAMES = {'goal': 'Goal', 'actor': 'Actor', 'impact': 'Impact', 'deliverable': 'Deliverable'}


def clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


def caption(actors: int, impacts: int, deliverables: int, shipped: int) -> str:
    """"3 actors, 4 impacts, 6 deliverables (2 shipped)" (the singular when the number is 1)."""
    return '%d actor%s, %d impact%s, %d deliverable%s (%d shipped)' % (actors, '' if actors == 1 else 's', impacts, '' if impacts == 1 else 's', deliverables, '' if deliverables == 1 else 's', shipped)


def tree(inputs: Sequence[Mapping[str, Any]], links: Sequence[tuple[str, str]], known: Sequence[str], parent_kinds: Mapping[str, Sequence[str]]) -> dict[str, Any]:
    """The kinds, the linked-from/linked-to lists, the tree parent (the first linked node of an allowed kind that does not close a circle) and the depth of every node.
    ``inputs`` carry ``key`` and ``kind``; the result maps each key to ``kind``, ``parents``, ``children``, ``parent`` and ``depth``."""
    keys = [n['key'] for n in inputs]
    present = set(keys)
    children: dict[str, list[str]] = {k: [] for k in keys}
    parents: dict[str, list[str]] = {k: [] for k in keys}
    for a, z in links:
        if a not in present or z not in present:
            continue
        if z not in children[a]:
            children[a].append(z)
        if a not in parents[z]:
            parents[z].append(a)
    kinds = {n['key']: (clean(n['kind']) if clean(n['kind']) in known else '') for n in inputs}
    parent_of: dict[str, str] = {}

    def reaches(start: str, target: str) -> bool:
        at: str | None = start
        seen: set[str] = set()
        while at is not None and at not in seen:
            if at == target:
                return True
            seen.add(at)
            at = parent_of.get(at)
        return False
    for n in inputs:
        kind = kinds[n['key']]
        if not kind:
            continue
        for p in parents[n['key']]:
            if kinds[p] and kinds[p] in parent_kinds[kind] and not reaches(p, n['key']):
                parent_of[n['key']] = p
                break

    def depth(key: str) -> int:
        count, at = 0, parent_of.get(key)
        while at is not None:
            count += 1
            at = parent_of.get(at)
        return count
    return {k: {'kind': kinds[k], 'parents': parents[k], 'children': children[k], 'parent': parent_of.get(k), 'depth': depth(k)} for k in keys}


def reaching_themselves(inputs: Sequence[Mapping[str, Any]], shape: Mapping[str, Any]) -> list[str]:
    def reaches(start: str, target: str) -> bool:
        seen: set[str] = set()
        stack = list(shape[start]['children'])
        while stack:
            at = stack.pop()
            if at == target:
                return True
            if at in seen:
                continue
            seen.add(at)
            stack.extend(shape[at]['children'])
        return False
    return [n['key'] for n in inputs if reaches(n['key'], n['key'])]


def _issue(code: str, message: str, key: str, error: bool = False, incomplete: bool = False) -> dict[str, Any]:
    """``error`` is a wrong value (an error always); ``incomplete`` something only missing (a warning in a draft, an error in a review: ``scene.apply_review``)."""
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key, **({'incomplete': True} if incomplete else {})}


def judge_shape(inputs: Sequence[Mapping[str, Any]], shape: Mapping[str, Any], prefix: str, listing: str, top: str, parent_kinds: Mapping[str, Sequence[str]],
                wanted: Mapping[str, str], article: Mapping[str, str], issues: list[dict[str, Any]]) -> None:
    """The kind, parent, orphan and cycle checks the impact map and the experiment record share (``DDN-<prefix>-KIND``, ``-PARENT``, ``-ORPHAN``, ``-CYCLE``)."""
    for n in inputs:
        written = clean(n['kind'])
        if not written:
            issues.append(_issue('DDN-%s-KIND' % prefix, 'This node has no kind: set x_%s.kind to %s (it is drawn plain)' % (prefix.lower(), listing), n['key'], incomplete=True))
        elif not shape[n['key']]['kind']:
            issues.append(_issue('DDN-%s-KIND' % prefix, '"%s" is not a kind: use %s (it is drawn plain)' % (written, listing), n['key'], True))
    for n in inputs:
        s = shape[n['key']]
        kind, parents = s['kind'], s['parents']
        if not kind:
            if not parents:
                issues.append(_issue('DDN-%s-ORPHAN' % prefix, 'This node has no parent: connect it to the node above it', n['key']))
            continue
        if kind == top:
            if parents:
                issues.append(_issue('DDN-%s-PARENT' % prefix, 'The goal is at the top of the map and cannot have a parent' if prefix == 'IMPACT'
                                     else 'A hypothesis is at the top of its tree and cannot have a parent', n['key'], True))
            continue
        known = [p for p in parents if shape[p]['kind']]
        if any(shape[p]['kind'] not in parent_kinds[kind] for p in known):
            issues.append(_issue('DDN-%s-PARENT' % prefix, '%s %s hangs under %s, and this one is linked from something else' % (article[kind], kind, wanted[kind]), n['key'], True))
        elif len(parents) > 1:
            issues.append(_issue('DDN-%s-PARENT' % prefix, 'This node has %d parents; it hangs under exactly one' % len(parents), n['key'], True))
        elif not parents:
            issues.append(_issue('DDN-%s-ORPHAN' % prefix, 'This %s has no parent: connect it to %s' % (kind, wanted[kind]), n['key']))
    cyclic = reaching_themselves(inputs, shape)
    if cyclic:
        issues.append(_issue('DDN-%s-CYCLE' % prefix, 'The links go round in a circle through %s: a node cannot hang under itself' % ('one node' if len(cyclic) == 1 else '%d nodes' % len(cyclic)), cyclic[0], True))


def analyse(inputs: Sequence[Mapping[str, Any]], links: Sequence[tuple[str, str]]) -> dict[str, Any]:
    """``computeImpact``: the tree, the counts and the diagnostics. Each input has ``key``, ``title``, ``kind``, ``note``, ``owner``, ``measure``, ``status``, ``evidence``."""
    shape = tree(inputs, links, tuple(KINDS), PARENT_KINDS)
    issues: list[dict[str, Any]] = []
    nodes = [{**n, 'owner': clean(n.get('owner')), 'note': clean(n.get('note')), 'measure': clean(n.get('measure')), 'status': clean(n.get('status')),
              'evidence': clean(n.get('evidence')), **shape[n['key']]} for n in inputs]
    judge_shape(inputs, shape, 'IMPACT', 'goal, actor, impact or deliverable', 'goal', PARENT_KINDS,
                {'goal': 'nothing', 'actor': 'the goal', 'impact': 'an actor', 'deliverable': 'an impact'}, {'actor': 'An', 'impact': 'An', 'deliverable': 'A'}, issues)
    goals = [n for n in nodes if n['kind'] == 'goal']
    if inputs and len(goals) != 1:
        issues.append(_issue('DDN-IMPACT-GOAL', 'This map has %d goals; it has exactly one' % len(goals) if goals else 'This map has no goal: set x_impact.kind goal on the node at the top',
                             goals[0]['key'] if goals else 'view', incomplete=True))
    for n in nodes:
        kind = n['kind']
        if n['status']:
            if kind and kind != 'deliverable':
                issues.append(_issue('DDN-IMPACT-STATUS', 'A status is written on deliverables only, and this node is %s %s' % ('an' if kind in ('actor', 'impact') else 'a', kind), n['key']))
            elif kind == 'deliverable' and n['status'] not in STATUS:
                issues.append(_issue('DDN-IMPACT-STATUS', '"%s" is not a status word: use idea, planned, building or shipped (it is drawn as written)' % n['status'], n['key']))
        if kind == 'goal' and not n['measure']:
            issues.append(_issue('DDN-IMPACT-MEASURE', 'This goal has no measure: set x_impact.measure to say how you will know', n['key']))
        if kind == 'deliverable' and n['status'] == 'shipped' and not n['evidence']:
            issues.append(_issue('DDN-IMPACT-EVIDENCE', 'This deliverable is shipped, with no recorded evidence of the intended change; this does not claim that the impact was or was not realised: '
                                 'set x_impact.evidence to say what was observed', n['key']))
        if kind == 'actor' and not any(shape[c]['kind'] == 'impact' for c in n['children']):
            issues.append(_issue('DDN-IMPACT-EMPTY', 'This actor has no impact: add the change in behaviour you intend under it', n['key']))
        if kind == 'impact' and not any(shape[c]['kind'] == 'deliverable' for c in n['children']):
            issues.append(_issue('DDN-IMPACT-EMPTY', 'This impact has no deliverable: add what you plan to build to support it', n['key']))

    def count(kind: str) -> int:
        return sum(1 for n in nodes if n['kind'] == kind)
    return {'nodes': nodes, 'actors': count('actor'), 'impacts': count('impact'), 'deliverables': count('deliverable'),
            'shipped': sum(1 for n in nodes if n['kind'] == 'deliverable' and n['status'] == 'shipped'), 'issues': issues}


def draw(view: parse.Record, document: Mapping[str, Any], objects: list[parse.Record], ends: list[tuple[parse.Record, parse.Record, parse.Record] | None], nodes: Sequence[Mapping[str, Any]],
         styles: Mapping[str, Style], details: Mapping[str, list[str]], caption_text: str, margin: float, levels: Sequence[str] | None, badges: Mapping[str, str] | None = None,
         badge_colours: Mapping[str, tuple[str, str]] | None = None, kind_names: Mapping[str, str] = NAMES) -> list[dict[str, Any]]:
    """The cards, the links, the caption, the margin words and the notes of a tree of cards (``impactMap`` and ``expRecord``): ``nodes`` carry key, title, kind, parent and
    depth, ``details`` the detail texts of each node and ``badges`` the decision text of the nodes that have one."""
    badges = badges or {}
    by_key = {o.id: o for o in objects}
    BADGE_PAD, BADGE_LINE = 6.0, 14.0
    words = lambda text: text.split()
    placed: list[dict[str, Any]] = []
    for n in nodes:
        style = styles[n['kind']] if n['kind'] else PLAIN
        size, line = style[0], style[1]
        texts, badge = details[n['key']], badges.get(n['key'], '')
        widest = max([0.0] + [kit.estimate(w, size) for w in words(n['title'])] + [kit.estimate(w, 11) for d in texts for w in words(d)]
                     + [kit.estimate(w, 11) + 2 * BADGE_PAD for w in words(badge)])
        width = max(MIN_W, math.ceil(widest) + 2 * PAD)
        limit = width - 2 * PAD
        title_lines = kit.wrap(n['title'], limit, size)
        detail_lines = [ln for d in texts for ln in kit.wrap(d, limit, 11)]
        badge_lines = kit.wrap(badge, limit - 2 * BADGE_PAD, 11) if badge else []
        head = HEAD if n['kind'] else 0.0
        content = (PAD + (head + 2 if head else 0) + line * len(title_lines) + (4 + 2 * BADGE_PAD + BADGE_LINE * len(badge_lines) if badge_lines else 0)
                   + (4 + DETAIL * len(detail_lines) if detail_lines else 0) + PAD)
        placed.append({'node': n, 'style': style, 'title': title_lines, 'badge': badge_lines, 'details': detail_lines, 'head': head, 'width': width, 'height': max(style[2], content)})
    if not placed:
        return []
    by_node = {p['node']['key']: p for p in placed}
    cell = max(p['width'] for p in placed)
    tree_links: list[tuple[str, str]] = []
    for e in ends:
        if e is None:
            continue
        a, z = e[1].id, e[2].id
        if by_node[z]['node']['parent'] == a and (a, z) not in tree_links:
            tree_links.append((a, z))
    positions = graph_layout([LayoutNode(p['node']['key'], (0.0, 0.0, cell, 48.0)) for p in placed], [LayoutLink(a, z) for a, z in tree_links],
                             Settings(algorithm='tree', direction='down', gap=GAP, row_gap=0.0))
    rows = max(p['node']['depth'] for p in placed) + 1
    row_height = [max([0.0] + [p['height'] for p in placed if p['node']['depth'] == r]) for r in range(rows)]
    row_top: list[float] = []
    for r, h in enumerate(row_height):
        row_top.append(row_top[r - 1] + row_height[r - 1] + LEVEL if r else 64.0)
    boxes: dict[str, tuple[float, float, float, float]] = {}
    for p in placed:
        at = positions[p['node']['key']]
        boxes[p['node']['key']] = (margin + at[0] + (cell - p['width']) / 2, row_top[p['node']['depth']], p['width'], p['height'])
    cards: list[dict[str, Any]] = []
    for p in placed:
        n, style = p['node'], p['style']
        size, line, _min, weight, fill, stroke, outline = style
        x, y, w, h = boxes[n['key']]
        tx = x + PAD
        prims = [kit.rounded(x, y, w, h, fill, stroke, 8, outline)]
        c = y + PAD
        if p['head']:
            prims.append(kit.label(kind_names[n['kind']], tx, c + 11, 11, {'font-weight': 600, 'opacity': 0.75}))
            c += p['head'] + 2
        prims += [kit.label(t, tx, c + size + line * i, size, {'font-weight': weight}) for i, t in enumerate(p['title']) if t]
        c += line * len(p['title'])
        if p['badge']:
            fill_b, stroke_b = (badge_colours or {}).get(n.get('decision'), ('#ffffff', SLATE))
            bw = min(w - 2 * PAD, math.ceil(max(kit.estimate(t, 11) for t in p['badge'])) + 2 * BADGE_PAD)
            bh = 2 * BADGE_PAD + BADGE_LINE * len(p['badge'])
            prims.append(kit.rounded(tx, c + 4, bw, bh, fill_b, stroke_b, 6, 1))
            prims += [kit.label(t, tx + BADGE_PAD, c + 4 + BADGE_PAD + 11 + BADGE_LINE * i, 11, {'font-weight': 700}) for i, t in enumerate(p['badge'])]
            c += 4 + bh
        prims += [kit.label(t, tx, c + 4 + 11 + DETAIL * i, 11, {'opacity': 0.7}) for i, t in enumerate(p['details'])]
        cards.append(kit.item(n['key'], kit.bounds(x, y, w, h), prims))
    link_items: list[dict[str, Any]] = []
    for e in ends:
        if e is None:
            continue
        rel, a_rec, z_rec = e
        a, z = boxes[a_rec.id], boxes[z_rec.id]
        sx, sy, ex = a[0] + a[2] / 2, a[1] + a[3], z[0] + z[2] / 2
        if by_node[z_rec.id]['node']['parent'] == a_rec.id:
            depth = by_node[a_rec.id]['node']['depth']
            bar = row_top[depth] + row_height[depth] + LEVEL / 2
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, ex), sy, abs(ex - sx), z[1] - sy),
                                       [kit.path('M%s,%sV%sH%sV%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(bar), kit.fmt(ex), kit.fmt(z[1])), 'none', SLATE, 1.5)], 'relations'))
        else:
            link_items.append(kit.item(rel.id, kit.bounds(min(sx, ex), min(sy, z[1]), abs(ex - sx), abs(z[1] - sy)),
                                       [kit.path('M%s,%sL%s,%s' % (kit.fmt(sx), kit.fmt(sy), kit.fmt(ex), kit.fmt(z[1])), 'none', RED, 1.5, '4 3')], 'relations'))
    every = list(boxes.values())
    left, right = min(b[0] for b in every), max(b[0] + b[2] for b in every)
    top, bottom = min(b[1] for b in every), max(b[1] + b[3] for b in every)
    wide = kit.estimate(caption_text, 13) + 16
    marks = [kit.item('view', kit.bounds(left, bottom + 24, wide, 28),
                      [kit.rounded(left, bottom + 24, wide, 28, '#f8fafc', LINE, 6, 1), kit.label(caption_text, left + 8, bottom + 24 + 19, 13, {'font-weight': 600})])]
    if levels:
        marks.append(kit.item('view', kit.bounds(0.0, top, margin - 8, bottom - top),
                              [kit.label(w, 0.0, row_top[r] + PAD + 12, 12, {'font-weight': 700}) for r, w in enumerate(levels[:rows])]))
    return link_items + cards + marks + kit.note_items(view, document, right + 24, top)


def objects_and_ends(view: parse.Record, document: Mapping[str, Any]) -> tuple[list[parse.Record], list[tuple[parse.Record, parse.Record, parse.Record] | None]]:
    elements, relation_records = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    by_id = {o.id: o for o in objects}
    ends: list[tuple[parse.Record, parse.Record, parse.Record] | None] = []
    for rel in relation_records:
        ok = len(rel.endpoints) >= 2 and rel.endpoints[0] in by_id and rel.endpoints[1] in by_id
        ends.append((rel, by_id[rel.endpoints[0]], by_id[rel.endpoints[1]]) if ok else None)
    return objects, ends


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    objects, ends = objects_and_ends(view, document)
    setting = lambda r: kit.section(r.props, 'x_impact')
    result = analyse([{'key': o.id, 'title': kit.title_of(o), 'kind': setting(o).get('kind'), 'note': setting(o).get('note'), 'owner': setting(o).get('owner'),
                       'measure': setting(o).get('measure'), 'status': setting(o).get('status'), 'evidence': setting(o).get('evidence')} for o in objects],
                     [(e[1].id, e[2].id) for e in ends if e])
    diagnostics.extend(result['issues'])
    details = {n['key']: [t for t in ('Owner: ' + n['owner'] if n['owner'] else '', 'Measure: ' + n['measure'] if n['measure'] else '', 'Status: ' + n['status'] if n['status'] else '',
                                      'Evidence: ' + n['evidence'] if n['evidence'] else '', n['note']) if t] for n in result['nodes']}
    text = caption(result['actors'], result['impacts'], result['deliverables'], result['shipped'])
    items = draw(view, document, objects, ends, result['nodes'], KINDS, details, text, MARGIN, LEVELS)
    return (items, None) if items else None
