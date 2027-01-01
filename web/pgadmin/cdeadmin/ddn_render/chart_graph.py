"""Hierarchy and link marks of the chart profiles: treemap, tidytree, radialtree, circlepack, sunburst, packedbubble (hierarchy) and sankey, arc, force,
edgebundle (weighted links). ScratchBird Studio's own implementation of the layouts that SBN's ``rendering-chart-common.md`` and the reference tool describe; every
layout is deterministic (fixed iteration counts, fixed seed, fixed tie-breaks), and items are added in the reference's order."""
from __future__ import annotations

import functools
import math
import re
from typing import Any, Mapping, Sequence

from . import jsmath
from .datascene import (COLORS, Datum, arc_path, bounds_of, box, ellipse, finite, label, number_label, path, points_path, unique, _n)

NAN = float('nan')


# -- JavaScript arithmetic -----------------------------------------------------------------------------------------------
def _sum(values: Sequence[float]) -> float:
    """``reduce((a, b) => a + b, 0)``: plain left-to-right addition (``sum`` of Python 3.12 compensates)."""
    total = 0.0
    for v in values:
        total += v
    return total


def _div(a: float, b: float) -> float:
    """IEEE division: a zero divisor gives infinity or NaN, not an exception."""
    try:
        return a / b
    except ZeroDivisionError:
        return NAN if a == 0 or a != a else math.copysign(math.inf, a) * (math.copysign(1.0, b))


def _min(*values: float) -> float:
    """``Math.min``: NaN wins."""
    if any(v != v for v in values):
        return NAN
    return min(values)


def _max(*values: float) -> float:
    if any(v != v for v in values):
        return NAN
    return max(values)


def _js(value: Any) -> str:
    """JavaScript's ``String(value)`` for the numbers and strings of a record."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, (int, float)):
        value = float(value)
        if value != value:
            return 'NaN'
        if math.isinf(value):
            return 'Infinity' if value > 0 else '-Infinity'
        if value.is_integer() and abs(value) < 1e21:
            return str(int(value))
        text = repr(value)
        if 'e' in text:
            mantissa, exponent = text.split('e')
            text = '%se%s%d' % (mantissa.rstrip('0').rstrip('.') if '.' in mantissa else mantissa, '+' if int(exponent) > 0 else '-', abs(int(exponent)))
        return text
    return str(value)


def _str(value: Any, fallback: str = '') -> str:
    return value if isinstance(value, str) else fallback


def _num(value: Any, fallback: float = 0.0) -> float:
    return float(value) if finite(value) else fallback


def _hypot(a: float, b: float) -> float:
    """V8's ``Math.hypot`` for two arguments (scaled, compensated sum of squares)."""
    largest = max(abs(a), abs(b))
    if largest == 0:
        return 0.0
    total = 0.0
    compensation = 0.0
    for v in (a, b):
        n = abs(v) / largest
        summand = n * n - compensation
        preliminary = total + summand
        compensation = (preliminary - total) - summand
        total = preliminary
    return math.sqrt(total) * largest


def _unit(scene) -> str:
    unit = scene.settings.get('unit')
    return ' ' + _js(unit) if unit not in (None, '', 0, False) else ''


def _wrap(scene, text: str, width: float, size: float = 11) -> list[str]:
    """DataScene.wrap: break after whitespace, ``/`` and ``-``; a segment too wide for a line is broken between characters."""
    lines: list[str] = []
    current = ''
    for segment in re.split(r'(?<=[\s/-])', text):
        if current and scene.measure(current + segment, size) > width:
            lines.append(current.rstrip())
            current = ''
        for character in segment:
            if current and scene.measure(current + character, size) > width:
                lines.append(current.rstrip())
                current = ''
            current += character
    if current:
        lines.append(current.rstrip())
    return lines


# -- hierarchy ---------------------------------------------------------------------------------------------------------------
class Tree:
    def __init__(self, key: str = '', name: str = '', depth: int = 0) -> None:
        self.key = key
        self.name = name
        self.children: list[Tree] = []
        self.value = 0.0
        self.records: list[Datum] = []
        self.depth = depth
        self.slot = 0.0
        self.radius = 0.0
        self.x = 0.0
        self.y = 0.0


class HierarchyError(Exception):
    """A hierarchy the reference refuses; the diagnostic is its message."""


def hierarchy(records: Sequence[Datum]) -> Tree:
    root = Tree()
    for record in records:
        name = _str(record.values.get('label'))
        value = record.values.get('value')
        if not name or any(not part for part in name.split('.')) or not finite(value) or value < 0:
            raise HierarchyError('Hierarchy needs nonempty dotted paths and nonnegative finite leaf weights.')
        node = root
        parts = name.split('.')
        if len(parts) > 3:
            raise HierarchyError('Hierarchy depth exceeds three levels.')
        for part in parts:
            if node.records:
                raise HierarchyError('A declared hierarchy leaf cannot also be a parent.')
            key = '%s.%s' % (node.key, part) if node.key else part
            nxt = next((c for c in node.children if c.key == key), None)
            if nxt is None:
                nxt = Tree(key, part, node.depth + 1)
                node.children.append(nxt)
            node = nxt
        if node.children or node.records:
            raise HierarchyError('Hierarchy paths must identify unique leaves.')
        node.records.append(record)
        node.value = float(value)
    leaf = [0]

    def calculate(node: Tree) -> None:
        for c in node.children:
            calculate(c)
        if node.children:
            node.value = _sum([c.value for c in node.children])
            node.records = [r for c in node.children for r in c.records]
            node.slot = (node.children[0].slot + node.children[-1].slot) / 2
        else:
            node.slot = leaf[0]
            leaf[0] += 1
    calculate(root)
    return root


def draw_hierarchy(scene, mark, rows):
    try:
        root = hierarchy(rows)
    except HierarchyError as error:
        scene.issue(str(error))
        return
    if not root.value > 0 or not math.isfinite(root.value):
        scene.issue('The hierarchy needs a positive total weight.')
        return
    display_depth = 3 if scene.settings.get('iso') is True else _num(scene.settings.get('depth'), 3)
    if not float(display_depth).is_integer() or display_depth < 0 or display_depth > 3:
        scene.issue('Hierarchy display depth must be an integer in 0..3.')
        return
    display_depth = int(display_depth)
    if display_depth == 0:
        scene.add('Hierarchy summary: %s' % _js(root.value), scene.bounds,
                  [box(scene.bounds, '#eff6ff'), label('Total %s' % _js(root.value), scene.bounds['x'] + scene.bounds['width'] / 2, scene.bounds['y'] + scene.bounds['height'] / 2, 18,
                                                      **{'text-anchor': 'middle'})],
                  root.records[0].source, [c for r in root.records for c in r.contributors], 'Collapsed display at depth zero; all source contributors are retained.')
        scene.caption('Total only (depth 0).')
        return

    def collapse(node: Tree) -> None:
        if node.depth >= display_depth:
            node.children = []
        else:
            for c in node.children:
                collapse(c)
    collapse(root)
    next_slot = [0]

    def slots(node: Tree) -> None:
        for c in node.children:
            slots(c)
        if node.children:
            node.slot = (node.children[0].slot + node.children[-1].slot) / 2
        else:
            node.slot = next_slot[0]
            next_slot[0] += 1
    slots(root)
    sb = scene.bounds
    bounds = {'x': sb['x'] + 24, 'y': sb['y'] + 24, 'width': max(80.0, sb['width'] - 48), 'height': max(80.0, sb['height'] - 88)}
    every: list[Tree] = []

    def collect(node: Tree) -> None:
        every.append(node)
        for c in node.children:
            collect(c)
    collect(root)
    maximum_depth = max(n.depth for n in every)

    def sources(node: Tree) -> list[str]:
        return [c for r in node.records for c in r.contributors]
    leaves = [n for n in every if not n.children]          # kept as it is even if packedbubble regroups below, as the reference's closure does

    def fill(node: Tree) -> str:
        if node.children:
            index = next((i for i, c in enumerate(root.children) if c is node), -1)
        else:
            index = next((i for i, leaf in enumerate(leaves) if leaf.key == node.key), -1)
        return COLORS[max(0, index) % len(COLORS)]

    def value_label(node: Tree) -> str:
        return '%s%s' % (number_label(node.value), _unit(scene))

    if mark == 'treemap':
        def draw(node: Tree, b: Mapping[str, float]) -> None:
            if node is not root:
                title = '%s: %s' % (node.name, value_label(node))
                lines = _wrap(scene, title, b['width'] - 10, 11)[:max(0, math.floor((b['height'] - 5) / 14))] if b['width'] >= 18 else []
                scene.add('%s: %s' % (node.key, _js(node.value)), b,
                          [box(b, '#edf2f8' if node.children else fill(node), '#fff', **{'fill-opacity': 1 if node.children else .8, 'stroke-width': 2}),
                           *[label(line, b['x'] + 5, b['y'] + 15 + i * 14, 11, fill='#243449' if node.children else '#ffffff') for i, line in enumerate(lines)]],
                          node.records[0].source, sources(node))
            if node is not root and node.children:
                header = min(b['height'], max(24.0, len(_wrap(scene, '%s: %s' % (node.name, value_label(node)), max(8.0, b['width'] - 10), 11)) * 14 + 10))
                b = {**b, 'y': b['y'] + header, 'height': max(0.0, b['height'] - header)}
            offset = 0.0
            horizontal = node.depth % 2 == 0
            for child in node.children:
                share = child.value / node.value if node.value else 0.0
                if horizontal:
                    child_bounds = {'x': b['x'] + offset, 'y': b['y'], 'width': b['width'] * share, 'height': b['height']}
                    offset += child_bounds['width']
                else:
                    child_bounds = {'x': b['x'], 'y': b['y'] + offset, 'width': b['width'], 'height': b['height'] * share}
                    offset += child_bounds['height']
                if share:
                    draw(child, child_bounds)
        draw(root, bounds)
        scene.caption('Rectangle area encodes weight; header strips identify parent groups.')
        return

    if mark in ('tidytree', 'radialtree'):
        count = len([n for n in every if not n.children])
        radius = min(bounds['width'], bounds['height']) * .42

        def position(node: Tree) -> list[float]:
            if mark == 'tidytree':
                y = bounds['y'] + bounds['height'] / 2 if maximum_depth == 1 else bounds['y'] + 12 + (node.depth - 1) * (bounds['height'] - 50) / (maximum_depth - 1)
                return [bounds['x'] + (node.slot + .5) * bounds['width'] / count, y]
            angle = (node.slot + .5) / count * math.pi * 2 - math.pi / 2
            return [bounds['x'] + bounds['width'] / 2 + jsmath.cos(angle) * node.depth / maximum_depth * radius,
                    bounds['y'] + bounds['height'] / 2 + jsmath.sin(angle) * node.depth / maximum_depth * radius]
        for node in [n for n in every if n is not root]:
            p = position(node)
            for child in node.children:
                q = position(child)
                scene.add('%s → %s' % (node.key or 'root', child.key), bounds_of([p, q]), [path(points_path([p, q]), fill(child))], child.records[0].source, sources(child))
            scene.add(node.key or 'root', {'x': p[0] - 5, 'y': p[1] - 5, 'width': 10, 'height': 10},
                      [ellipse(p[0], p[1], 6 if node.children else 4, '#1E2D43' if node.children else fill(node)), label(node.name, p[0], p[1] + 20, 11, **{'text-anchor': 'middle'})],
                      node.records[0].source, sources(node))
        scene.caption('%s hierarchy; named roots remain separate; position encodes hierarchy, not weight.' % ('Radial' if mark == 'radialtree' else 'Tidy'))
        return

    if mark == 'sunburst':
        cx = bounds['x'] + bounds['width'] / 2
        cy = bounds['y'] + bounds['height'] / 2
        ring = min(bounds['width'], bounds['height']) / (2 * max(1, maximum_depth))

        def draw_ring(node: Tree, start: float, end: float, group: int = -1) -> None:
            if node is not root and end > start:
                mid = (start + end) / 2
                scene.add('%s: %s' % (node.key, _js(node.value)), bounds,
                          [path(arc_path(cx, cy, ring * node.depth, start, end, ring * (node.depth - 1)), '#fff', COLORS[group % len(COLORS)], **{'fill-opacity': .45 + .5 * node.depth / maximum_depth}),
                           label(node.name, cx + jsmath.cos(mid) * ring * (node.depth - .5), cy + jsmath.sin(mid) * ring * (node.depth - .5) + 4, 11, **{'text-anchor': 'middle'})],
                          node.records[0].source, sources(node))
            angle = start
            for child in node.children:
                nxt = angle + (end - start) * child.value / node.value
                if child.value:
                    draw_ring(child, angle, nxt, root.children.index(child) if node is root else group)
                angle = nxt
        draw_ring(root, -math.pi / 2, math.pi * 1.5)
        scene.caption('Sector angle encodes weight; concentric rings encode hierarchy depth.')
        return

    # circlepack and packedbubble: deterministic ring packing, one global scale so that leaf areas keep their ratios.
    def order(a: Tree, c: Tree) -> int:
        diff = c.radius - a.radius
        if diff:
            return -1 if diff < 0 else 1
        return -1 if a.key < c.key else 1

    def pack(node: Tree) -> None:
        for c in node.children:
            pack(c)
        if not node.children:
            node.radius = math.sqrt(node.value / math.pi)
            return
        children = sorted(node.children, key=functools.cmp_to_key(order))
        if len(children) == 1:
            children[0].x = children[0].y = 0.0
            node.radius = children[0].radius * 1.08
            return
        maximum = max(c.radius for c in children)
        circumference = _sum([2 * c.radius + maximum * .1 for c in children])
        ring = _max(_div(maximum * 1.05, jsmath.sin(math.pi / len(children))), circumference / (2 * math.pi))
        angle = 0.0
        for child in children:
            half = jsmath.asin(_min(1.0, _div(child.radius + maximum * .05, ring)))
            angle += half
            child.x = ring * jsmath.cos(angle)
            child.y = ring * jsmath.sin(angle)
            angle += half
        node.radius = (ring + maximum) * 1.06

    if mark == 'packedbubble' and any('.' in _str(d.values.get('label')) for d in rows):
        grouped: dict[str, list[Datum]] = {}
        for datum in rows:
            grouped.setdefault(_str(datum.values.get('label')).split('.')[0], []).append(datum)
        root.children = []
        for i, (name, members) in enumerate(grouped.items()):
            group = Tree(name, name, 1)
            group.value = _sum([_num(r.values.get('value')) for r in members])
            group.records = members
            group.slot = i
            for index, row in enumerate(members):
                text = _str(row.values.get('label'))
                leaf = Tree(text, text.split('.')[-1], 2)
                leaf.value = _num(row.values.get('value'))
                leaf.records = [row]
                leaf.slot = index
                group.children.append(leaf)
            root.children.append(group)
        collapse(root)
    pack(root)
    gap = 24.0
    group_width = _sum([2 * c.radius for c in root.children])
    count = len(root.children)
    factor = _min(_div(bounds['width'] - gap * max(0, count - 1), max(1.0, group_width)), _div(bounds['height'] - 40, max(1.0, 2 * _max(*[c.radius for c in root.children]))))

    def draw_circle(node: Tree, x: float, y: float) -> None:
        if node is not root and node.value > 0 and (mark == 'circlepack' or not node.children):
            r = node.radius * factor
            prims = [ellipse(x, y, r, '#ffffff' if node.children else fill(node), **{'fill-opacity': 0 if node.children else .78, 'stroke': '#C6D5E6' if node.children else '#ffffff'})]
            if not node.children:
                prims.append(label(node.name, x, y + (-3 if mark == 'packedbubble' else 4), 10, **{'text-anchor': 'middle'}))
                if mark == 'packedbubble':
                    prims.append(label(value_label(node), x, y + 13, 10, **{'text-anchor': 'middle'}))
            scene.add('%s: %s' % (node.key, _js(node.value)), {'x': x - r, 'y': y - r, 'width': r * 2, 'height': r * 2}, prims, node.records[0].source, sources(node),
                      'Padded approximate container; area is not the sum of child areas.' if node.children else 'Leaf area encodes weight.')
        for child in node.children:
            draw_circle(child, x + child.x * factor, y + child.y * factor)
    left = bounds['x'] + (bounds['width'] - group_width * factor - gap * (count - 1)) / 2
    for child in root.children:
        x = left + child.radius * factor
        y = bounds['y'] + bounds['height'] / 2
        draw_circle(child, x, y)
        if child.children:
            scene.add('%s total' % child.name, {'x': left, 'y': y - child.radius * factor - 25, 'width': child.radius * factor * 2, 'height': 20},
                      [label('%s: %s' % (child.name, value_label(child)), x, y - child.radius * factor - 10, 12, **{'text-anchor': 'middle'})])
        left += 2 * child.radius * factor + gap
    scene.caption('Leaf circle area encodes weight; parent outlines group leaves and include packing space.')


# -- links -------------------------------------------------------------------------------------------------------------------
def _i32(value: int) -> int:
    return ((value + 0x80000000) & 0xFFFFFFFF) - 0x80000000


def force_positions(names: Sequence[str], links: Sequence[Mapping[str, Any]], width: float, height: float) -> dict[str, list[float]]:
    """Fruchterman-Reingold with the reference's seeded generator (mulberry32 on 32-bit integers), 300 iterations and a linearly cooling temperature."""
    seed = [0xB1024]

    def random() -> float:
        seed[0] = _i32(seed[0] + 0x6D2B79F5)
        s = seed[0]
        word = _i32((s ^ ((s & 0xFFFFFFFF) >> 15)) * _i32(s | 1))
        word = _i32(word ^ _i32(word + _i32((word ^ ((word & 0xFFFFFFFF) >> 7)) * _i32(word | 61))))
        return ((word ^ ((word & 0xFFFFFFFF) >> 14)) & 0xFFFFFFFF) / 4294967296
    positions: list[list[float]] = []
    for _ in names:
        x = random() * 2 - 1
        y = random() * 2 - 1
        positions.append([x, y])
    index = {name: i for i, name in enumerate(names)}
    k = math.sqrt(4 / max(1, len(names)))
    for iteration in range(300):
        displacement = [[0.0, 0.0] for _ in names]
        for a in range(len(names)):
            for b in range(a + 1, len(names)):
                dx = positions[a][0] - positions[b][0]
                dy = positions[a][1] - positions[b][1]
                distance = max(1e-6, _hypot(dx, dy))
                force = k * k / distance
                displacement[a][0] += dx / distance * force
                displacement[a][1] += dy / distance * force
                displacement[b][0] -= dx / distance * force
                displacement[b][1] -= dy / distance * force
        for link in links:
            a, b = index[link['source']], index[link['target']]
            dx = positions[a][0] - positions[b][0]
            dy = positions[a][1] - positions[b][1]
            distance = max(1e-6, _hypot(dx, dy))
            force = distance * distance / k
            displacement[a][0] -= dx / distance * force
            displacement[a][1] -= dy / distance * force
            displacement[b][0] += dx / distance * force
            displacement[b][1] += dy / distance * force
        temperature = .1 * (1 - iteration / 300)
        for i, point in enumerate(positions):
            d = displacement[i]
            length = max(1e-6, _hypot(d[0], d[1]))
            point[0] += d[0] / length * min(length, temperature)
            point[1] += d[1] / length * min(length, temperature)
    xs = [p[0] for p in positions]
    ys = [p[1] for p in positions]
    low_x, low_y = min(xs), min(ys)
    span_x = (max(xs) - low_x) or 1.0
    span_y = (max(ys) - low_y) or 1.0
    pad_x = min(70.0, width * .15)
    pad_y = min(35.0, height * .15)
    return {name: [pad_x + (positions[i][0] - low_x) / span_x * (width - 2 * pad_x), pad_y + (positions[i][1] - low_y) / span_y * (height - 2 * pad_y)] for i, name in enumerate(names)}


def radial_hierarchy_positions(names: Sequence[str], bounds: Mapping[str, float]) -> dict[str, list[float]]:
    """Radial tidy hierarchy of dotted names; an endpoint keeps its declared depth, and parents sit between their first and last child."""
    class Node:
        def __init__(self, name: str, depth: int) -> None:
            self.name = name
            self.children: list[Node] = []
            self.depth = depth
            self.slot = 0.0
    root = Node('', 0)
    by_name: dict[str, Node] = {'': root}
    for name in names:
        parent = root
        for segment in name.split('.'):
            prefix = '%s.%s' % (parent.name, segment) if parent.name else segment
            node = by_name.get(prefix)
            if node is None:
                node = Node(prefix, parent.depth + 1)
                parent.children.append(node)
                by_name[prefix] = node
            parent = node
    leaves = [0]

    def place(node: Node) -> None:
        for c in node.children:
            place(c)
        if node.children:
            node.slot = (node.children[0].slot + node.children[-1].slot) / 2
        else:
            node.slot = leaves[0]
            leaves[0] += 1
    place(root)
    maximum = max(n.depth for n in by_name.values())
    radius = min(bounds['width'], bounds['height']) * .4
    out: dict[str, list[float]] = {}
    for name, node in by_name.items():
        angle = (node.slot + .5) / max(1, leaves[0]) * math.pi * 2 - math.pi / 2
        r = node.depth / max(1, maximum) * radius
        out[name] = [bounds['x'] + bounds['width'] / 2 + jsmath.cos(angle) * r, bounds['y'] + bounds['height'] / 2 + jsmath.sin(angle) * r]
    return out


def draw_links(scene, mark, rows):
    links = [{'datum': d, 'source': _str(d.values.get('source')), 'target': _str(d.values.get('target')), 'value': _num(d.values.get('value'))} for d in rows]
    if any(not l['source'] or not l['target'] or l['source'] == l['target'] or not l['value'] > 0 for l in links):
        scene.issue('Weighted links require distinct nonempty endpoints and positive finite weights.')
        return
    names = unique([n for l in links for n in (l['source'], l['target'])])
    bound = 500 if mark == 'edgebundle' else 1000
    if len(names) > 200 or len(links) > bound:
        scene.issue('Link projection exceeds 200 nodes or %d links.' % bound)
        return
    sb = scene.bounds
    b = {'x': sb['x'] + 72, 'y': sb['y'] + 32, 'width': max(80.0, sb['width'] - 144), 'height': max(80.0, sb['height'] - 100)}
    weights = {n: _sum([l['value'] for l in links if l['source'] == n or l['target'] == n]) for n in names}
    maximum_weight = max([*weights.values(), 1.0])
    maximum_link = max([*[l['value'] for l in links], 1.0])
    unit = _unit(scene)
    colour = lambda link: COLORS[links.index(link) % len(COLORS)]       # noqa: E731

    if mark == 'sankey':
        indegree = {n: len([l for l in links if l['target'] == n]) for n in names}
        depth = {n: 0 for n in names}
        queue = [n for n in names if indegree[n] == 0]
        processed = 0
        while queue:
            name = queue.pop(0)
            processed += 1
            for link in [l for l in links if l['source'] == name]:
                depth[link['target']] = max(depth[link['target']], depth[name] + 1)
                indegree[link['target']] -= 1
                if indegree[link['target']] == 0:
                    queue.append(link['target'])
        if processed != len(names):
            scene.issue('Sankey flows must form a directed acyclic graph.')
            return
        columns = max([*depth.values(), 0])
        heights = {n: max(_sum([l['value'] for l in links if l['source'] == n]), _sum([l['value'] for l in links if l['target'] == n])) for n in names}
        levels = [[n for n in names if depth[n] == i] for i in range(columns + 1)]
        gap = min(16.0, b['height'] / (2 * max([*[len(level) for level in levels], 1])))
        factor = _min(*[_div(b['height'] - max(0, len(level) - 1) * gap, _sum([heights[n] for n in level])) for level in levels])
        positions: dict[str, dict[str, float]] = {}
        for index, level in enumerate(levels):
            y = b['y']
            for name in level:
                box_ = {'x': b['x'] + index * (b['width'] - 18) / max(1, columns), 'y': y, 'width': 18.0, 'height': heights[name] * factor}
                positions[name] = box_
                y += box_['height'] + gap
        out = {n: 0.0 for n in names}
        incoming = dict(out)
        for link in links:
            a, target = positions[link['source']], positions[link['target']]
            thickness = link['value'] * factor
            y1 = a['y'] + out[link['source']] + thickness / 2
            y2 = target['y'] + incoming[link['target']] + thickness / 2
            x1 = a['x'] + a['width']
            x2 = target['x']
            out[link['source']] += thickness
            incoming[link['target']] += thickness
            mid = (x1 + x2) / 2
            d = 'M%s,%sC%s,%s %s,%s %s,%s' % (_n(x1), _n(y1), _n(mid), _n(y1), _n(mid), _n(y2), _n(x2), _n(y2))
            ribbon = {'x': min(x1, x2), 'y': min(y1, y2) - thickness / 2, 'width': abs(x2 - x1), 'height': abs(y2 - y1) + thickness}
            scene.add('%s → %s: %s' % (link['source'], link['target'], _js(link['value'])), ribbon,
                      [path(d, colour(link), 'none', **{'stroke-width': thickness, 'stroke-opacity': .45})], link['datum'].source, link['datum'].contributors)
        for name in names:
            node = positions[name]
            touching = [l for l in links if l['source'] == name or l['target'] == name]
            last = depth[name] == columns
            scene.add(name, node, [box(node, '#1E2D43', 'none'),
                                   label('%s: %s%s' % (name, number_label(heights[name]), unit), node['x'] - 8 if last else node['x'] + 26, node['y'] + node['height'] / 2 + 4, 11,
                                         **{'text-anchor': 'end' if last else 'start'})],
                      touching[0]['datum'].source, [c for l in touching for c in l['datum'].contributors])
        scene.caption('Ribbon thickness encodes flow; node totals are the greater of incoming and outgoing flow.')
        return

    hierarchy_positions: dict[str, list[float]] | None = None
    if mark == 'force':
        positions2 = {name: [p[0] + b['x'], p[1] + b['y']] for name, p in force_positions(names, links, b['width'], b['height']).items()}
    elif mark == 'arc':
        def by_weight(a: str, c: str) -> int:
            diff = weights[c] - weights[a]
            if diff:
                return -1 if diff < 0 else 1
            return -1 if a < c else (1 if a > c else 0)
        ordered = sorted(names, key=functools.cmp_to_key(by_weight))
        x = {name: b['x'] + (i + .5) * b['width'] / len(ordered) for i, name in enumerate(ordered)}
        upper = max([0.0, *[abs(x[l['target']] - x[l['source']]) / 2 for l in links if x[l['target']] > x[l['source']]]])
        lower = max([0.0, *[abs(x[l['target']] - x[l['source']]) / 2 for l in links if x[l['target']] < x[l['source']]]])
        baseline = b['y'] + upper + 12
        b['height'] = upper + lower + 48
        positions2 = {name: [x[name], baseline] for name in ordered}
        scene.add('Arc node axis', b, [path('M%s,%sH%s' % (_n(b['x']), _n(baseline), _n(b['x'] + b['width'])), '#1E2D43', 'none', **{'stroke-width': 1})])
    else:
        if any(len(n.split('.')) > 3 for n in names):
            scene.issue('Edge bundles are bounded to three hierarchy levels.')
            return
        hierarchy_positions = radial_hierarchy_positions(names, b)
        positions2 = {n: hierarchy_positions[n] for n in names}

    for link in links:
        a, target = positions2[link['source']], positions2[link['target']]
        width = 1 + (2.5 if mark == 'edgebundle' else 5 if mark == 'arc' else 4) * link['value'] / maximum_link
        if mark == 'arc':
            radius = abs(target[0] - a[0]) / 2
            d = 'M%s,%sA%s,%s 0 0 1 %s,%s' % (_n(a[0]), _n(a[1]), _n(radius), _n(radius), _n(target[0]), _n(target[1]))
        elif mark == 'edgebundle':
            source, dest = link['source'].split('.'), link['target'].split('.')
            common = 0
            while common < len(source) and common < len(dest) and source[common] == dest[common]:
                common += 1
            route = [hierarchy_positions['.'.join(source[:depth])] for depth in range(len(source), common - 1, -1)]
            route += [hierarchy_positions['.'.join(dest[:depth])] for depth in range(common + 1, len(dest) + 1)]
            d = 'M%s,%s' % (_n(route[0][0]), _n(route[0][1]))
            for i in range(1, len(route) - 1):
                current, nxt = route[i], route[i + 1]
                d += 'Q%s,%s %s,%s' % (_n(current[0]), _n(current[1]), _n((current[0] + nxt[0]) / 2), _n((current[1] + nxt[1]) / 2))
            d += 'L%s,%s' % (_n(route[-1][0]), _n(route[-1][1]))
        else:
            d = points_path([a, target])
        item_bounds = b
        if mark == 'arc':                                       # the half circle itself, not the whole plot
            radius = abs(target[0] - a[0]) / 2
            item_bounds = {'x': min(a[0], target[0]) - width / 2, 'y': (a[1] - radius if target[0] > a[0] else a[1]) - width / 2,
                           'width': radius * 2 + width, 'height': radius + width}
        scene.add('%s → %s: %s' % (link['source'], link['target'], _js(link['value'])), item_bounds,
                  [path(d, '#CBD7E6' if mark == 'force' else colour(link), 'none', **{'stroke-width': width, 'stroke-opacity': 1 if mark == 'force' else .6})],
                  link['datum'].source, link['datum'].contributors)
    for i, name in enumerate(names):
        p = positions2[name]
        r = 3.5 if mark == 'edgebundle' else (5 if mark == 'force' else 4) + (12 if mark == 'force' else 10) * math.sqrt(weights[name] / maximum_weight)
        touching = [l for l in links if l['source'] == name or l['target'] == name]
        angle = jsmath.atan2(p[1] - b['y'] - b['height'] / 2, p[0] - b['x'] - b['width'] / 2)
        outside_x = p[0] + jsmath.cos(angle) * 12
        outside_y = p[1] + jsmath.sin(angle) * 12
        bundle = mark == 'edgebundle'
        scene.add(name, {'x': p[0] - r, 'y': p[1] - r, 'width': r * 2, 'height': r * 2},
                  [ellipse(p[0], p[1], r, COLORS[i % len(COLORS)] if mark == 'force' else '#1E2D43'),
                   label(name.split('.')[-1] if bundle else name, outside_x if bundle else p[0], outside_y + 4 if bundle else p[1] + r + 16, 11,
                         **{'text-anchor': ('end' if jsmath.cos(angle) < 0 else 'start') if bundle else 'middle'})],
                  touching[0]['datum'].source, [c for l in touching for c in l['datum'].contributors], 'Position has no quantitative meaning.')
    if mark == 'arc':
        scene.caption('%d nodes · %d links · nodes ordered by total weight; arc thickness encodes value; arc height encodes distance only.' % (len(names), len(links)))
    elif mark == 'edgebundle':
        scene.caption('Links follow smooth paths through their lowest common ancestor; thickness encodes weight.')
    else:
        scene.caption('Deterministic force layout (seed 0xB1024); node size and link width encode weight; position has no quantitative meaning.')
