##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Where the elements of a view go when the author has not placed them (SBN rendering part 7, ``rendering-layout.md``).

``graph_layout(nodes, links, ...)`` is pure and deterministic: every loop is bounded by the number of elements or a fixed count and declaration order breaks every tie.
Algorithms: grid, ladder, circular, grouped, tree, spanning_tree, radial, mindmap, layered (with bands by group), star, fit_grid and organic. A pinned element keeps
its bounds; the rest are moved clear of the pinned ones.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Sequence

Box = tuple[float, float, float, float]            # x, y, width, height


@dataclass
class LayoutNode:
    id: str
    bounds: Box
    pinned: bool = False
    group: Optional[str] = None


@dataclass
class LayoutLink:
    source: str
    target: str
    side: Optional[str] = None


@dataclass
class Settings:
    algorithm: str = 'grid'
    gap: float = 64.0
    row_gap: float = 64.0
    columns: int = 3
    direction: Optional[str] = None
    root: Optional[str] = None
    mindmap_profile: bool = False
    hubs: Sequence[str] = field(default_factory=tuple)
    compound: bool = False
    group_gap: float = 100.0
    group_by: Optional[str] = None


def graph_layout(nodes: Sequence[LayoutNode], links: Sequence[LayoutLink], settings: Settings | None = None) -> dict[str, Box]:
    settings = settings or Settings()
    positions: dict[str, Box] = {}
    if not nodes:
        return positions
    n = len(nodes)
    index = {node.id: i for i, node in enumerate(nodes)}
    outgoing: list[list[int]] = [[] for _ in nodes]
    incoming: list[list[int]] = [[] for _ in nodes]
    for link in links:
        a, b = index.get(link.source), index.get(link.target)
        if a is not None and b is not None and a != b and b not in outgoing[a]:
            outgoing[a].append(b)
            incoming[b].append(a)
    gap, row_gap = max(8.0, settings.gap), max(8.0, settings.row_gap)
    width, height = max(node.bounds[2] for node in nodes), max(node.bounds[3] for node in nodes)
    step_x, step_y = width + gap, height + row_gap
    if settings.algorithm == 'auto':                                   # the standard, rendering-layout.md section 2
        settings.algorithm = 'layered' if links else 'grid'
    algorithm = settings.algorithm or 'grid'
    columns = max(1, int(settings.columns))
    direction = settings.direction or 'right'
    intrinsic = False
    preserve_world = False
    xy = [[(i % columns) * step_x, (i // columns) * step_y] for i in range(n)]
    roots = [i for i in range(n) if not incoming[i]]
    declared = index.get(settings.root) if settings.root is not None else None
    if declared is not None:
        if declared in roots:
            roots.remove(declared)
            roots.insert(0, declared)
        else:
            pass
    if not roots:
        roots.append(0)
    parents: dict[int, int] = {}
    depths: dict[int, int] = {}
    for root in [*roots, *range(n)]:
        if root in depths:
            continue
        depths[root] = 0
        queue = [root]
        at = 0
        while at < len(queue):
            for child in outgoing[queue[at]]:
                if child not in depths:
                    parents[child] = queue[at]
                    depths[child] = depths[queue[at]] + 1
                    queue.append(child)
            at += 1
    groups_of = [node.group if node.group is not None else '' for node in nodes]
    compound = settings.compound and len(set(groups_of)) > 1

    if algorithm == 'fit_grid':
        intrinsic = True
        adjacent = [list(dict.fromkeys([*outgoing[i], *incoming[i]])) for i in range(n)]
        pins = [i for i in range(n) if nodes[i].pinned]
        degree = lambda i: len(adjacent[i])
        seed = pins if pins else [declared if declared is not None else sorted(range(n), key=lambda i: (-degree(i), nodes[i].id))[0]]
        distance = {i: 0 for i in seed}
        queue = list(seed)
        at = 0
        while at < len(queue):
            for i in adjacent[queue[at]]:
                if i not in distance:
                    distance[i] = distance[queue[at]] + 1
                    queue.append(i)
            at += 1
        order = sorted((i for i in range(n) if not nodes[i].pinned), key=lambda i: (distance.get(i, n), -degree(i), nodes[i].id))
        if pins:
            anchor = ((min(nodes[i].bounds[0] for i in pins) + max(nodes[i].bounds[0] + nodes[i].bounds[2] for i in pins)) / 2,
                      (min(nodes[i].bounds[1] for i in pins) + max(nodes[i].bounds[1] + nodes[i].bounds[3] for i in pins)) / 2)
        else:
            anchor = (0.0, 0.0)
        placed = set(pins)
        for i in pins:
            xy[i] = [nodes[i].bounds[0], nodes[i].bounds[1]]
        preserve_world = bool(pins)
        sum_x = sum_y = 0.0
        count = 0
        for i in order:
            best = None
            w, h = nodes[i].bounds[2], nodes[i].bounds[3]
            ring = 0
            while ring <= n and best is None:
                for col in range(-ring, ring + 1):
                    for row in range(-ring, ring + 1):
                        if max(abs(col), abs(row)) != ring:
                            continue
                        cx, cy = anchor[0] + col * step_x, anchor[1] + row * step_y
                        x, y = cx - w / 2, cy - h / 2
                        if any(x < nodes[j].bounds[2] + xy[j][0] + gap / 2 and x + w > xy[j][0] - gap / 2 and y < nodes[j].bounds[3] + xy[j][1] + row_gap / 2
                               and y + h > xy[j][1] - row_gap / 2 for j in placed):
                            continue
                        peers = [j for j in adjacent[i] if j in placed]
                        links_cost = sum(math.hypot(cx - xy[j][0] - nodes[j].bounds[2] / 2, cy - xy[j][1] - nodes[j].bounds[3] / 2) for j in peers) / max(1, len(peers))
                        cost = math.hypot(cx - anchor[0], cy - anchor[1]) + 0.7 * math.hypot(sum_x + cx - anchor[0], sum_y + cy - anchor[1]) / (count + 1) + 0.12 * links_cost
                        if best is None or cost < best[2] - 0.001:
                            best = (x, y, cost)
                ring += 1
            xy[i] = [best[0] if best else anchor[0] + (n + 1) * step_x, best[1] if best else anchor[1] + count * step_y]
            placed.add(i)
            sum_x += xy[i][0] + w / 2 - anchor[0]
            sum_y += xy[i][1] + h / 2 - anchor[1]
            count += 1
    elif algorithm == 'ladder':
        for i, p in enumerate(xy):
            p[0], p[1] = 0.0, i * step_y
    elif algorithm == 'layered':
        intrinsic = True
        out_, in_ = [list(v) for v in outgoing], [list(v) for v in incoming]
        if compound:
            open_ = set(range(n))
            front: list[int] = []
            end: list[int] = []
            ins = lambda i: sum(1 for p in in_[i] if p in open_)
            outs = lambda i: sum(1 for c in out_[i] if c in open_)
            while open_:
                moved = True
                while moved:
                    moved = False
                    for i in list(open_):
                        if not outs(i):
                            end.insert(0, i)
                            open_.discard(i)
                            moved = True
                        elif not ins(i):
                            front.append(i)
                            open_.discard(i)
                            moved = True
                if not open_:
                    break
                reached = lambda i: sum(1 for p in in_[i] if p not in open_ and p in front)
                nxt = sorted(open_, key=lambda i: (-(outs(i) - ins(i)), -reached(i), i))[0]
                front.append(nxt)
                open_.discard(nxt)
            position = {i: k for k, i in enumerate([*front, *end])}
            back = {(i, child) for i in range(n) for child in out_[i] if position[child] < position[i]}
            out_ = [[c for c in out_[i] if (i, c) not in back] for i in range(n)]
            in_ = [[p for p in in_[i] if (p, i) not in back] for i in range(n)]
        seen: set[int] = set()
        finished: list[int] = []
        for root in range(n):
            if root in seen:
                continue
            seen.add(root)
            stack = [[root, 0]]
            while stack:
                top = stack[-1]
                i, nxt = top
                if nxt >= len(out_[i]):
                    stack.pop()
                    finished.append(i)
                    continue
                top[1] += 1
                child = out_[i][nxt]
                if child not in seen:
                    seen.add(child)
                    stack.append([child, 0])
        component_of: dict[int, int] = {}
        comps: list[list[int]] = []
        for root in reversed(finished):
            if root in component_of:
                continue
            cid = len(comps)
            members_: list[int] = []
            stack2 = [root]
            component_of[root] = cid
            while stack2:
                i = stack2.pop()
                members_.append(i)
                for parent in in_[i]:
                    if parent not in component_of:
                        component_of[parent] = cid
                        stack2.append(parent)
            comps.append(sorted(members_))
        forward = [set() for _ in comps]
        backward = [set() for _ in comps]
        for i in range(n):
            for child in out_[i]:
                a, b = component_of[i], component_of[child]
                if a != b:
                    forward[a].add(b)
                    backward[b].add(a)
        pending = [len(p) for p in backward]
        levels = [0] * len(comps)
        queue2 = sorted((i for i in range(len(comps)) if not pending[i]), key=lambda i: comps[i][0])
        at = 0
        while at < len(queue2):
            i = queue2[at]
            at += 1
            for child in forward[i]:
                levels[child] = max(levels[child], levels[i] + 1)
                pending[child] -= 1
                if not pending[child]:
                    queue2.append(child)
        ranks: list[list[int]] = [[] for _ in range(max(levels) + 1)]
        for i in range(len(comps)):
            ranks[levels[i]].append(i)
        for level, rank in enumerate(ranks):
            rank.sort(key=lambda a: ((len(forward[a]) if level == 0 else 0), comps[a][0]))
        order_: dict[int, int] = {}

        def refresh() -> None:
            for rank in ranks:
                for k, cid in enumerate(rank):
                    order_[cid] = k

        refresh()
        for _sweep in range(4):
            for descending in (False, True):
                for rank in (list(reversed(ranks)) if descending else ranks):
                    neighbours = forward if descending else backward

                    def score(cid: int) -> float:
                        peers = list(neighbours[cid])
                        return sum(order_.get(k, 0) for k in peers) / len(peers) if peers else order_.get(cid, 0)

                    rank.sort(key=lambda cid: (score(cid), order_.get(cid, 0)))
                    refresh()
        vertical = direction in ('down', 'up')
        spacing = gap if vertical else row_gap
        dimension = (lambda i: nodes[i].bounds[2]) if vertical else (lambda i: nodes[i].bounds[3])
        members = [[m for cid in rank for m in comps[cid]] for rank in ranks]
        spans = [sum(dimension(i) for i in rank) + max(0, len(rank) - 1) * spacing for rank in members]
        max_span = max(spans)

        def place(i: int, cursor: float, level: int) -> None:
            xy[i] = [cursor, level * step_y + (height - nodes[i].bounds[3]) / 2] if vertical else [level * step_x + (width - nodes[i].bounds[2]) / 2, cursor]

        if compound:
            bands = list(dict.fromkeys(groups_of))
            band_gap = max(spacing, settings.group_gap)
            start = 0.0
            for band in bands:
                rows = [[i for i in rank if groups_of[i] == band] for rank in members]
                span = max([0.0, *[sum(dimension(i) for i in row) + max(0, len(row) - 1) * spacing for row in rows]])
                for level, row in enumerate(rows):
                    cursor = start + (span - (sum(dimension(i) for i in row) + max(0, len(row) - 1) * spacing)) / 2
                    for i in row:
                        place(i, cursor, level)
                        cursor += dimension(i) + spacing
                start += span + band_gap
        else:
            for level, rank in enumerate(members):
                cursor = (max_span - spans[level]) / 2
                for i in rank:
                    place(i, cursor, level)
                    cursor += dimension(i) + spacing
    elif algorithm in ('tree', 'spanning_tree', 'mindmap', 'radial'):
        children: list[list[int]] = [[] for _ in nodes]
        for child, parent in parents.items():
            children[parent].append(child)
        breadth: dict[int, float] = {}
        leaf = 0
        for root in (i for i in range(n) if i not in parents):
            stack: list[tuple[int, bool]] = [(root, False)]
            while stack:
                i, done = stack.pop()
                kids = children[i]
                if not done and kids:
                    stack.append((i, True))
                    for child in reversed(kids):
                        stack.append((child, False))
                else:
                    if kids:
                        breadth[i] = (breadth[kids[0]] + breadth[kids[-1]]) / 2
                    else:
                        breadth[i] = leaf
                        leaf += 1
        for i, p in enumerate(xy):
            p[0], p[1] = depths.get(i, 0) * step_x, breadth.get(i, 0) * step_y
        if algorithm == 'mindmap':
            intrinsic = True
            root = roots[0]
            branches = children[root]
            spans_: dict[int, float] = {}
            for i in sorted(range(n), key=lambda i: -depths.get(i, 0)):
                kids = children[i]
                spans_[i] = max(nodes[i].bounds[3], sum(spans_[k] for k in kids) + max(0, len(kids) - 1) * row_gap)
            xy[root] = [(width - nodes[root].bounds[2]) / 2, -nodes[root].bounds[3] / 2]

            def place_branch(branch: int, top: float, side: int) -> None:
                stack3 = [(branch, top)]
                while stack3:
                    i, start = stack3.pop()
                    span = spans_[i]
                    kids = children[i]
                    xy[i] = [depths.get(i, 0) * step_x * side + (width - nodes[i].bounds[2]) / 2, start + (span - nodes[i].bounds[3]) / 2]
                    ch = sum(spans_[k] for k in kids) + max(0, len(kids) - 1) * row_gap
                    cur = start + (span - ch) / 2
                    for child in kids:
                        stack3.append((child, cur))
                        cur += spans_[child] + row_gap

            sides: dict[int, int] = {}
            for k, branch in enumerate(branches):
                explicit = None
                if settings.mindmap_profile:
                    explicit = next((l.side for l in links if l.source == nodes[root].id and l.target == nodes[branch].id), None)
                sides[branch] = -1 if explicit == 'left' else 1 if explicit == 'right' else (-1 if k % 2 else 1) * (-1 if settings.mindmap_profile and direction == 'left' else 1)
            for side in (1, -1):
                peers = [b for b in branches if sides[b] == side]
                total = sum(spans_[i] for i in peers) + max(0, len(peers) - 1) * row_gap
                top = -total / 2
                for branch in peers:
                    place_branch(branch, top, side)
                    top += spans_[branch] + row_gap
            bottom = max(p[1] + nodes[i].bounds[3] for i, p in enumerate(xy)) + row_gap
            for other in (i for i in range(n) if i not in parents and i != root):
                place_branch(other, bottom, 1)
                bottom += spans_[other] + row_gap
        if algorithm == 'radial':
            per_depth: dict[int, list[int]] = {}
            for i in range(n):
                per_depth.setdefault(depths.get(i, 0), []).append(i)
            for depth, peers in per_depth.items():
                for j, i in enumerate(peers):
                    radius = 0.0 if depth == 0 else max(depth * step_x, len(peers) * step_x / (2 * math.pi))
                    angle = j / len(peers) * 2 * math.pi - math.pi / 2
                    xy[i] = [radius * math.cos(angle), radius * math.sin(angle)]
    elif algorithm == 'star':
        intrinsic = True
        near = [list(dict.fromkeys([*outgoing[i], *incoming[i]])) for i in range(n)]
        diag = math.hypot(width, height) + gap / 2
        hubs = [index[h] for h in settings.hubs if h in index]
        if not hubs:
            hubs = [r for r in roots if outgoing[r]]
        if not hubs:
            hubs = [roots[0]]
        is_hub = set(hubs)
        shared = [i for i in range(n) if i not in is_hub and sum(1 for j in near[i] if j in is_hub) > 1]
        done = set([*hubs, *shared])
        radius = [max(diag, sum(1 for i in near[h] if i not in done) * diag / (2 * math.pi)) for h in hubs]
        x = 0.0
        centre = []
        for k, h in enumerate(hubs):
            if k:
                x += radius[k - 1] + radius[k] + 2 * diag
            centre.append(x)

        def put(i: int, cx: float, cy: float) -> None:
            xy[i] = [cx - nodes[i].bounds[2] / 2, cy - nodes[i].bounds[3] / 2]
            done.add(i)

        for k, h in enumerate(hubs):
            put(h, centre[k], 0.0)
            ring = [i for i in near[h] if i not in done]
            queue3: list[tuple[int, float, float]] = []
            for j, i in enumerate(ring):
                a = j / len(ring) * 2 * math.pi - math.pi / 2
                put(i, centre[k] + radius[k] * math.cos(a), radius[k] * math.sin(a))
                queue3.append((i, a, radius[k]))
            q = 0
            while q < len(queue3):
                p, a, r = queue3[q]
                q += 1
                kids = [i for i in near[p] if i not in done and i not in is_hub]
                for j, i in enumerate(kids):
                    b = a + (j - (len(kids) - 1) / 2) * diag / (r + diag)
                    c = r + diag
                    put(i, centre[k] + c * math.cos(b), c * math.sin(b))
                    queue3.append((i, b, c))
        columns_at: dict[float, list[int]] = {}
        for i in shared:
            ks = [k for k, h in enumerate(hubs) if h in near[i]]
            cx = (centre[ks[0]] + centre[ks[-1]]) / 2
            lst = columns_at.setdefault(cx, [])
            lst.append(i)
            q = len(lst) - 1
            while q < len(lst):
                for j in near[lst[q]]:
                    if j not in done and j not in is_hub and j not in lst:
                        lst.append(j)
                q += 1
            for j in lst:
                done.add(j)
        for cx, lst in columns_at.items():
            for j, i in enumerate(lst):
                put(i, cx, (j - (len(lst) - 1) / 2) * step_y)
        bottom = max(xy[i][1] + nodes[i].bounds[3] for i in done) + row_gap
        c = 0
        for i in range(n):
            if i not in done:
                xy[i] = [(c % columns) * step_x, bottom + (c // columns) * step_y]
                c += 1
    elif algorithm == 'circular':
        radius_ = max(step_x, n * step_x / (2 * math.pi))
        for i, p in enumerate(xy):
            angle = i / n * 2 * math.pi - math.pi / 2
            p[0], p[1] = radius_ * math.cos(angle), radius_ * math.sin(angle)
    elif algorithm == 'grouped':
        by_group: dict[str, list[int]] = {}
        for i, node in enumerate(nodes):
            by_group.setdefault(node.group if node.group is not None else 'ungrouped', []).append(i)
        offset = 0.0
        for peers in by_group.values():
            count = min(columns, len(peers))
            for j, i in enumerate(peers):
                xy[i] = [offset + (j % count) * step_x, (j // count) * step_y]
            offset += count * step_x + gap
    elif algorithm == 'organic':
        radius_ = max(step_x, n * step_x / (2 * math.pi))
        for i, p in enumerate(xy):
            angle = i / n * 2 * math.pi
            p[0], p[1] = radius_ * math.cos(angle), radius_ * math.sin(angle)
        span = min(128, n - 1)
        for _iteration in range(48):
            force = [[0.0, 0.0] for _ in nodes]
            for i in range(n):
                for offset in range(1, span + 1):
                    j = (i + offset) % n
                    dx, dy = xy[i][0] - xy[j][0], xy[i][1] - xy[j][1]
                    length = max(1.0, math.hypot(dx, dy))
                    repel = step_x * step_y / (length * length)
                    force[i][0] += dx / length * repel
                    force[i][1] += dy / length * repel
            for link in links:
                a, b = index.get(link.source), index.get(link.target)
                if a is None or b is None:
                    continue
                dx, dy = xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]
                length = max(1.0, math.hypot(dx, dy))
                pull = (length - step_x) * 0.018
                force[a][0] += dx / length * pull
                force[a][1] += dy / length * pull
                force[b][0] -= dx / length * pull
                force[b][1] -= dy / length * pull
            for i, p in enumerate(xy):
                if not nodes[i].pinned:
                    p[0] += max(-step_x / 10, min(step_x / 10, force[i][0]))
                    p[1] += max(-step_y / 10, min(step_y / 10, force[i][1]))

    if algorithm in ('tree', 'spanning_tree') and direction in ('down', 'up'):
        for p in xy:
            x0 = p[0]
            p[0] = p[1] / step_y * step_x
            p[1] = x0 / step_x * step_y
    if not intrinsic and algorithm in ('layered', 'tree', 'spanning_tree', 'mindmap', 'radial', 'circular'):
        for i, p in enumerate(xy):
            p[0] += (width - nodes[i].bounds[2]) / 2
            p[1] += (height - nodes[i].bounds[3]) / 2
    mirror = algorithm != 'fit_grid' and not (algorithm == 'mindmap' and settings.mindmap_profile)
    if direction == 'left' and mirror:
        for i, p in enumerate(xy):
            p[0] = -p[0] - nodes[i].bounds[2]
    if direction == 'up' and mirror:
        for i, p in enumerate(xy):
            p[1] = -p[1] - nodes[i].bounds[3]
    min_x, min_y = min(p[0] for p in xy), min(p[1] for p in xy)
    for i, node in enumerate(nodes):
        if node.pinned:
            positions[node.id] = node.bounds
        else:
            positions[node.id] = (xy[i][0] - (0 if preserve_world else min_x - 32), xy[i][1] - (0 if preserve_world else min_y - 64), node.bounds[2], node.bounds[3])
    if any(node.pinned for node in nodes) and algorithm != 'fit_grid':
        occupied = [node.bounds for node in nodes if node.pinned]
        padding = min(gap, row_gap) / 2
        vertical = direction in ('down', 'up')

        def overlaps(a: Box, b: Box) -> bool:
            return a[0] < b[0] + b[2] + padding and a[0] + a[2] > b[0] - padding and a[1] < b[1] + b[3] + padding and a[1] + a[3] > b[1] - padding

        for node in nodes:
            if node.pinned:
                continue
            initial = positions[node.id]
            chosen = initial
            attempt = 0
            while attempt <= n * 2 and any(overlaps(chosen, b) for b in occupied):
                offset = (attempt // 2 + 1) * (-1 if attempt % 2 else 1)
                chosen = (initial[0] + (offset * step_x if vertical else 0), initial[1] + (0 if vertical else offset * step_y), initial[2], initial[3])
                attempt += 1
            positions[node.id] = chosen
            occupied.append(chosen)
    return positions
