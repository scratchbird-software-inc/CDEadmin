##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Drawing the relations of a view of boxes (SBN rendering parts 6a to 6c).

``draw_relations(nodes, relations, ...)`` takes the placed elements (as boxes in diagram coordinates) and the relations between them, plans the routes of all the
orthogonal connectors together (``planner``), draws every connector with its line, end marks and label, and keeps the plan only when the view scores no worse
than with the per-connector routing (``rendering-planner.md`` section 6). It returns one scene item per relation, in diagram coordinates, and diagnostics for what
it does not draw (curved and string routes, end labels' sources, numbered legends and the profile-specific text of some roles).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import attachment, nearby, planner, relations, routing
from .card import _fmt

Point = tuple[float, float]
Box = tuple[float, float, float, float]
BAND = 45.0                                            # the title band of the frame: labels stay below it
STEREOTYPES = {'uml.include': 'include', 'uml.extend': 'extend', 'uml.import': 'import', 'uml.access': 'access', 'uml.merge': 'merge', 'uml.deploy': 'deploy',
               'uml.manifest': 'manifest', 'uml.application': 'apply', 'sysml.derive': 'deriveReqt', 'sysml.satisfy': 'satisfy', 'sysml.verify': 'verify',
               'sysml.refine': 'refine', 'sysml.trace': 'trace', 'sysml.copy': 'copy', 'sysml.master': 'master', 'sysml.allocate': 'allocate',
               'req.satisfies': 'satisfies', 'req.verifies': 'verifies'}
FRAME_ROLES = ('uml.subject', 'network.rack')
DIAMOND_ROLES = ('flow.decision', 'flow.gateway', 'flow.merge', 'state.choice', 'cmmn.sentry', 'chen.association')
UNPLANNED_PROFILES = ('mindmap.basic@1', 'event.model@1', 'org.tree@1', 'wbs.tree@1', 'family.tree@1', 'fault.tree@1', 'event.tree@1')


@dataclass
class Node:
    """A placed element: its id, role and box in diagram coordinates, and whether its outline is a plain box (straight sides)."""
    id: str
    role: str
    box: Box
    plain: bool = True
    ellipse: bool = False
    item: Mapping[str, Any] | None = None                              # the drawn item: its outline decides where a connector meets a shaped element


@dataclass
class Relation:
    id: str
    role: str
    source: str
    target: str
    props: Mapping[str, Any] = field(default_factory=dict)            # the relation's own properties
    appearance: Mapping[str, Any] = field(default_factory=dict)       # the view's appearance of the relation
    controls: tuple[Point, Point] | None = None                       # the Bézier control points a profile gives its curved relations (mind-map context)
    ends: tuple[Point, Point] | None = None                           # end points given by the view's own layout (the event model), used as they are


def _get(source: Mapping[str, Any], *path: str) -> Any:
    node: Any = source
    for key in path:
        if isinstance(node, Mapping) and key in node:
            node = node[key]
        else:
            return None
    return node


def _via(rel: 'Relation') -> list[Mapping[str, Any]]:
    """The author-drawn waypoints (``route.via``): the reader gives a list of ``item`` records as ``{'items': [...]}``."""
    via = _get(rel.appearance, 'route', 'via')
    if isinstance(via, Mapping):
        via = via.get('items')
    return [p for p in via if isinstance(p, Mapping)] if isinstance(via, list) else []


def _styled(rel: Relation, *path: str) -> Any:
    """Section 1 of the relations chapter: the appearance's value, else the relation's own."""
    value = _get(rel.appearance, *path)
    return value if value is not None else _get(rel.props, *path)


def _centre(b: Box) -> Point:
    return b[0] + b[2] / 2, b[1] + b[3] / 2


def caption(rel: Relation) -> str:
    """The text of a connector (labels chapter section 1, the roles that need no other record): the title or name, with a stereotype in front for those roles."""
    text = str(_get(rel.appearance, 'route', 'callout') or rel.props.get('title') or rel.props.get('name') or rel.id)
    stereotype = STEREOTYPES.get(rel.role) or (rel.role.split('.', 1)[1] if rel.role.startswith('uaf.') else None)
    if stereotype:
        plain = lambda s: ''.join(ch for ch in s.lower() if ch not in '«» _-')
        text = '«%s»' % stereotype + ('' if plain(text) == plain(stereotype) else ' ' + text)
    return text


def draw_relations(nodes: Sequence[Node], rels: Sequence[Relation], *, profile: str = 'sbn@1', view: Mapping[str, Any] | None = None, page: str = '#ffffff',
                   root: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The scene items of the relations (diagram coordinates) and their diagnostics."""
    view = view or {}
    diagnostics: list[dict[str, Any]] = []
    index = {n.id: i for i, n in enumerate(nodes)}
    drawn = [r for r in rels if r.source in index and r.target in index]
    for r in rels:
        if r not in drawn:
            diagnostics.append({'code': 'relation-end-not-drawn', 'target': r.id})
    if not drawn:
        return [], diagnostics
    clearance = max(0.0, float(_get(view, 'layout', 'object_clearance') or 16))
    port_clearance = max(0.0, float(_get(view, 'layout', 'port_clearance') or 28))
    crossings = _get(view, 'layout', 'crossings') or 'gap'
    default_routing = _get(view, 'layout', 'routing') or 'orthogonal'
    obstacle_nodes = [n for n in nodes if n.role not in FRAME_ROLES]
    boxes = [n.box for n in nodes]

    def routing_of(rel: Relation) -> str:
        return str(_get(rel.appearance, 'route', 'routing') or default_routing)

    # ---- the plan ----------------------------------------------------------------------------------------------------------------------------------
    plan: dict[str, list[Point]] = {}
    if profile not in UNPLANNED_PROFILES and not profile.startswith(('org.', 'wbs.', 'family.', 'fault.', 'event.')):
        plan_nodes = [n for n in nodes if n.role not in FRAME_ROLES]
        plan_index = {n.id: i for i, n in enumerate(plan_nodes)}
        planned: list[Relation] = []
        connectors: list[planner.Connector] = []
        spreadable: list[tuple[int, int, Node, Node, str]] = []
        for rel in drawn:
            if _via(rel) or routing_of(rel) != 'orthogonal' or rel.source not in plan_index or rel.target not in plan_index:
                continue
            ends = []
            for at, (own, other) in enumerate(((rel.source, rel.target), (rel.target, rel.source))):
                node, peer = nodes[index[own]], nodes[index[other]]
                chosen = _get(rel.appearance, 'route', 'source_side' if at == 0 else 'target_side')
                fraction = _get(rel.appearance, 'route', 'source_fraction' if at == 0 else 'target_fraction')
                facing = attachment.automatic_side(node.box, peer.box)
                mid = attachment.side_point(node.box, facing, 0.5)
                if node.item is not None and not node.ellipse:         # a drawn element follows its outline (rendering-attachment.md section 3)
                    point, side = attachment.end_point(node.box, peer.box, side=chosen, fraction=fraction, shaped=True, outlines=attachment.item_outlines(node.item, node.box))
                    straight = attachment.straight_side(node.item, node.box, facing)
                else:
                    point, side = attachment.end_point(node.box, peer.box, side=chosen, fraction=fraction, ellipse=node.ellipse, shaped=not node.plain)
                    straight = node.plain
                if chosen is None and fraction is None and straight and math.hypot(point[0] - mid[0], point[1] - mid[1]) < 0.5:
                    ends.append(planner.End(plan_index[own]) if own == other else planner.End(plan_index[own], None, facing))
                else:
                    ends.append(planner.End(plan_index[own], point, side))
                    if chosen is None and fraction is None and own != other and node.role in DIAMOND_ROLES and node.item is not None:
                        spreadable.append((len(connectors), at, node, peer, facing))
            if rel.source == rel.target and ((ends[0].point is None and ends[1].point is None)
                                              or (ends[0].point and ends[1].point and math.hypot(ends[0].point[0] - ends[1].point[0], ends[0].point[1] - ends[1].point[1]) < 0.5)):
                continue
            connectors.append(planner.Connector(ends[0], ends[1]))
            planned.append(rel)
        groups: dict[tuple[str, str], list[tuple[int, int, Node, Node, str]]] = {}
        for entry in spreadable:
            groups.setdefault((entry[2].id, entry[4]), []).append(entry)
        for group in groups.values():                       # rendering-planner.md section 2.1: ends on one side of a diamond are spread by fractions
            if len(group) < 2:
                continue
            vertical = group[0][4] in ('north', 'south')
            order = sorted(range(len(group)), key=lambda i: (_centre(group[i][3].box)[0 if vertical else 1], i))
            for rank, i in enumerate(order):
                k, at, node, peer, facing = group[i]
                fraction = max(0.15, min(0.85, (rank + 1) / (len(group) + 1)))
                point = attachment.side_point(node.box, facing, fraction, outlines=attachment.item_outlines(node.item, node.box))
                old = connectors[k]
                moved = planner.End(old.source.box if at == 0 else old.target.box, point, facing)
                connectors[k] = planner.Connector(moved, old.target) if at == 0 else planner.Connector(old.source, moved)
        if connectors:
            routed = planner.route_connectors([n.box for n in plan_nodes], connectors, margin=clearance)
            if routed:
                for rel, route in zip(planned, routed):
                    if route.routed:
                        plan[rel.id] = [(float(x), float(y)) for x, y in route.points]

    fan_out: dict[str, int] = {}
    fan_in: dict[str, int] = {}
    for rel in drawn:
        fan_out[rel.source] = fan_out.get(rel.source, 0) + 1
        fan_in[rel.target] = fan_in.get(rel.target, 0) + 1
    band = (-1e6, 0.0, 2e6, BAND)
    obstacles = nearby.Boxes([band, *[b for n in nodes for b in (n.item or {}).get('holds') or ([] if n.role == 'uml.subject' else [n.box])]])
    bodies = nearby.Boxes([n.box for n in nodes if n.role not in FRAME_ROLES], [n.id for n in nodes if n.role not in FRAME_ROLES])
    planned_boxes = nearby.Boxes()                                       # the planned lines as boxes 3 wider, which a caption keeps off
    for key, line in plan.items():
        for p, q in zip(line, line[1:]):
            planned_boxes.append((min(p[0], q[0]) - 3, min(p[1], q[1]) - 3, abs(q[0] - p[0]) + 6, abs(q[1] - p[1]) + 6), key)

    # ---- one drawing -------------------------------------------------------------------------------------------------------------------------------
    def draw(use: bool, captions: bool = True) -> tuple[list[dict[str, Any]], list[list[Point]]]:
        reserved, prior = nearby.Boxes(), nearby.Lines()
        items: list[dict[str, Any]] = []
        for number, rel in enumerate(drawn, 1):
            items.append(_edge_item(rel, nodes, index, bodies, obstacles, reserved, prior, plan.get(rel.id) if use else None, planned_boxes.without(rel.id) if use else None,
                                    fan_out, fan_in, view, clearance, port_clearance, crossings, routing_of(rel), page, root, diagnostics, number,
                                    profile == 'event.model@1', captions))
        return items, prior

    if not plan:
        return draw(False)[0], diagnostics
    _, before_routes = draw(False, False)                                    # only the routes are compared, so the captions are left out
    noted = len(diagnostics)
    after, after_routes = draw(True)
    if _score(after_routes, obstacle_nodes) <= _score(before_routes, obstacle_nodes):
        return after, diagnostics
    del diagnostics[noted:]
    return draw(False)[0], diagnostics


def _corners(b: Box) -> tuple[float, float, float, float]:
    return b[0], b[1], b[0] + b[2], b[1] + b[3]


def _score(routes: Sequence[Sequence[Point]], nodes: Sequence[Node]) -> int:
    """Section 6: ``3 x crossings + 5 x lines through boxes they do not join`` (a box that contains another is not counted)."""
    every = nearby.Boxes([n.box for n in nodes])
    lines = [r for r in routes if len(r) > 1]
    crossings = planner._crossing_count(lines)
    near = nearby.Boxes([n.box for n in nodes if not any(i is not n.box and i[0] >= n.box[0] and i[1] >= n.box[1] and i[0] + i[2] <= n.box[0] + n.box[2]
                                                         and i[1] + i[3] <= n.box[1] + n.box[3] for i in every.near(*_corners(n.box)))]).without()

    def inside(p: Point, r: Box, m: float) -> bool:
        return r[0] - m < p[0] < r[0] + r[2] + m and r[1] - m < p[1] < r[1] + r[3] + m

    through = 0
    for line in lines:
        for r in near.along(line):
            if inside(line[0], r, 14) or inside(line[-1], r, 14):
                continue
            hit = False
            for i in range(1, len(line)):
                p, q = line[i - 1], line[i]
                s = 0.1
                while s < 1:
                    if inside((p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s), r, -1):
                        hit = True
                        break
                    s += 0.1
                if hit:
                    break
            through += hit
    return crossings * 3 + through * 5


def _end_point(node: Node, peer: Node, side: Any = None, fraction: Any = None) -> tuple[Point, str]:
    """Where a connector meets ``node``: an element that draws its own outline is met on that outline (rendering-attachment.md section 3)."""
    if node.item is not None and not node.ellipse:
        return attachment.end_point(node.box, peer.box, side=side, fraction=fraction, shaped=True, outlines=attachment.item_outlines(node.item, node.box))
    return attachment.end_point(node.box, peer.box, side=side, fraction=fraction, ellipse=node.ellipse, shaped=not node.plain)


def _edge_item(rel: Relation, nodes: Sequence[Node], index: Mapping[str, int], bodies: nearby.Boxes, obstacles: nearby.Boxes, reserved: nearby.Boxes,
               prior: nearby.Lines, planned: Sequence[Point] | None, other_planned: nearby.Around | None, fan_out: Mapping[str, int],
               fan_in: Mapping[str, int], view: Mapping[str, Any], clearance: float, port_clearance: float, crossing_mode: str, routing_kind: str, page: str, root: Path | None,
               diagnostics: list[dict[str, Any]], number: int = 0, drawn_routes_block: bool = False, captions: bool = True) -> dict[str, Any]:
    source, target = nodes[index[rel.source]], nodes[index[rel.target]]
    sources = {'side': _get(rel.appearance, 'route', 'source_side'), 'fraction': _get(rel.appearance, 'route', 'source_fraction')}
    targets = {'side': _get(rel.appearance, 'route', 'target_side'), 'fraction': _get(rel.appearance, 'route', 'target_fraction')}
    a, side_a = _end_point(source, target, **sources)
    b, side_b = _end_point(target, source, **targets)
    if rel.ends is not None:
        a, b = rel.ends
    same = rel.source == rel.target or a == b
    if rel.source == rel.target:
        if not sources['side']:
            a, side_a = attachment.side_point(source.box, 'east', 0.35, ellipse=source.ellipse), 'east'
        if not targets['side']:
            b, side_b = attachment.side_point(target.box, 'east', 0.65, ellipse=target.ellipse), 'east'
    normals = {'north': (0.0, -1.0), 'south': (0.0, 1.0), 'east': (1.0, 0.0), 'west': (-1.0, 0.0)}
    via = _via(rel)
    equal = lambda p, q: math.hypot(p[0] - q[0], p[1] - q[1]) < 0.01
    parallel = sum(1 for r in prior.starting(a, b) if (equal(r[0], a) and equal(r[-1], b)) or (equal(r[0], b) and equal(r[-1], a)))
    endpoint_routing = not via and (same or routing_kind == 'orthogonal')
    direct = False
    points = [a, *[(float(p.get('x', 0)), float(p.get('y', 0))) for p in via if isinstance(p, Mapping)], b] if via else [a, b]
    if endpoint_routing:
        if planned and len(planned) >= 2:
            a, b = planned[0], planned[-1]
            points = list(planned)
        else:
            points = routing.port_route(a, b, normals[side_a], normals[side_b], source.box, target.box, bodies.without(source.id, target.id), port_clearance, clearance, 0.0, parallel, prior)
    elif routing_kind in ('curved', 'string') and not via:
        direct = True
        if routing_kind == 'string':
            diagnostics.append({'code': 'string-route-drawn-as-curve', 'target': rel.id})
    cleaned = routing.clean(points)
    curve_d = None
    if direct:
        tension = float(_get(rel.appearance, 'route', 'curve_tension') or _get(view, 'layout', 'curve_tension') or 0.5)
        horizontal = abs(b[0] - a[0]) >= abs(b[1] - a[1])
        length = max(1.0, math.hypot(b[0] - a[0], b[1] - a[1]))
        normal = (-(b[1] - a[1]) / length, (b[0] - a[0]) / length)
        offset = math.ceil(parallel / 2) * (1 if parallel % 2 else -1) * 64 if parallel else 0
        c1 = [a[0] + (b[0] - a[0]) * tension, a[1]] if horizontal else [a[0], a[1] + (b[1] - a[1]) * tension]
        c2 = [b[0] - (b[0] - a[0]) * tension, b[1]] if horizontal else [b[0], b[1] - (b[1] - a[1]) * tension]
        if rel.controls is not None:
            c1, c2 = list(rel.controls[0]), list(rel.controls[1])
            offset = 0
        for c in (c1, c2):
            c[0] += normal[0] * offset
            c[1] += normal[1] * offset
        curve_d = 'M%s,%sC%s,%s %s,%s %s,%s' % tuple(_fmt(v) for v in (a[0], a[1], c1[0], c1[1], c2[0], c2[1], b[0], b[1]))
        cleaned = [(((1 - t) ** 3) * a[0] + 3 * (1 - t) ** 2 * t * c1[0] + 3 * (1 - t) * t * t * c2[0] + t ** 3 * b[0],
                    ((1 - t) ** 3) * a[1] + 3 * (1 - t) ** 2 * t * c1[1] + 3 * (1 - t) * t * t * c2[1] + t ** 3 * b[1]) for t in (i / 32 for i in range(33))]
        points = [a, b]
        tangent_pair = (tuple(c1), tuple(c2))
    rounded_d = None
    if routing_kind in ('curved', 'string') and not direct and not endpoint_routing:           # a curved connector with waypoints turns its corners with rounded joins
        radius = float(_get(rel.appearance, 'route', 'curve_radius') or _get(view, 'layout', 'curve_radius') or 32)
        rounded_d = routing.rounded(cleaned, radius)
        cleaned = routing.rounded_points(cleaned, radius)
    d = curve_d if curve_d else rounded_d if rounded_d else routing.crossing(cleaned, prior, crossing_mode)
    prior.append(cleaned)
    marks = [str(m) for m in (_styled(rel, 'marks') or []) if isinstance(m, (str, int))] if isinstance(_styled(rel, 'marks'), list) else []
    look = relations.style(rel.role, colour=_styled(rel, 'stroke', 'color'), width=_styled(rel, 'stroke', 'weight') or _styled(rel, 'stroke', 'width'),
                           dash=_styled(rel, 'stroke', 'dash'), marks=marks, root=root)
    paint: dict[str, Any] = {'fill': 'none', 'stroke': look['stroke'], 'stroke-width': look['width']}
    if look['dash']:
        paint['stroke-dasharray'] = look['dash']
    prims: list[dict[str, Any]] = [{'kind': 'path', 'd': d, 'paint': paint}]
    qualifiers = rel.props.get('qualifiers') if isinstance(rel.props.get('qualifiers'), Mapping) else {}
    mark_source = str(_get(qualifiers, 'source', 'mark') or _get(rel.props, 'properties', 'source_mark') or _styled(rel, 'stroke', 'source_mark') or '')
    mark_target = str(_get(qualifiers, 'target', 'mark') or _get(rel.props, 'properties', 'target_mark') or _styled(rel, 'stroke', 'target_mark') or '')
    start_mark, end_mark = relations.end_marks(rel.role, source=mark_source, target=mark_target, root=root)
    tangent_start, tangent_end = tangent_pair if direct else (points[1] if len(points) > 1 else b, points[-2] if len(points) > 1 else a)
    prims += relations.mark_primitives(start_mark, a, tangent_start, look['stroke'], root)
    prims += relations.mark_primitives(end_mark, points[-1], tangent_end, look['stroke'], root)
    label_boxes: list[Box] = []
    visible = _styled(rel, 'label', 'visible')
    mode = str(_styled(rel, 'label', 'mode') or _get(view, 'legend', 'mode') or 'text')
    label_route = cleaned

    def add_label(value: str, at: Sequence[Point], font: float, numeric: bool = False) -> None:
        if not value:
            return
        size = font * (float(_get(rel.props, 'style', 'font_size') or 16) / 16)
        lines = relations.label_lines(value, at, size)
        if drawn_routes_block:                                           # the event model keeps a caption off the lines drawn before it
            others = nearby.Boxes([(min(p[0], q[0]) - 3, min(p[1], q[1]) - 3, abs(q[0] - p[0]) + 6, abs(q[1] - p[1]) + 6)
                                   for route in prior if route is not label_route for p, q in zip(route, route[1:])])
        else:
            others = other_planned
        placement = relations.place_label('\n'.join(lines), at, obstacles if others is None else nearby.Together(obstacles, others), reserved, size,
                                          avoid_route=endpoint_routing, start=fan_out.get(rel.source, 0) > 1, end=fan_in.get(rel.target, 0) > 1,
                                          routes=nearby.Others(prior, label_route))
        if 'leader' in placement:
            (p0, p1) = placement['leader']
            prims.append({'kind': 'path', 'd': 'M%s,%sL%s,%s' % (_fmt(p0[0]), _fmt(p0[1]), _fmt(p1[0]), _fmt(p1[1])),
                          'paint': {'fill': 'none', 'stroke': '#94a3b8', 'stroke-width': 0.7, 'stroke-dasharray': '2 2'}})
        box = placement['box']
        label_boxes.append(box)
        if numeric:
            cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
            prims.append({'kind': 'ellipse', 'bounds': {'x': cx - 11, 'y': cy - 11, 'width': 22, 'height': 22}, 'paint': {'fill': page, 'stroke': '#64748b', 'stroke-width': 0.8}})
            prims.append({'kind': 'text', 'runs': [{'text': value, 'x': cx, 'y': cy + 4, 'fontKey': 'sans', 'style': {'font-size': 11, 'fill': '#1f2933', 'text-anchor': 'middle'}}]})
            return
        prims.append({'kind': 'rect', 'bounds': {'x': box[0], 'y': box[1], 'width': box[2], 'height': box[3]}, 'paint': {'fill': page, 'stroke': 'none', 'stroke-width': 0}})
        tx, ty = placement['text_at']
        for i, line in enumerate(lines):
            prims.append({'kind': 'text', 'runs': [{'text': line, 'x': tx, 'y': ty + i * size * 1.25, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': '#1f2933'}}]})

    if visible is not False and captions:
        if mode == 'numbers':
            add_label(str(number), cleaned, 12.0, True)
        else:
            add_label(caption(rel), cleaned, 12.0)
    labels = _get(rel.props, 'metadata', 'x_endlabels')
    if isinstance(labels, Mapping) and captions:
        for key, p in (('source', a), ('target', b)):
            part = labels.get(key)
            if isinstance(part, Mapping):
                words = [str(part.get('role') or ''), str(part.get('multiplicity') or ''), ('[%s]' % part['qualifier']) if part.get('qualifier') else '']
                add_label(' '.join(w for w in words if w), [p, p], 11.0)
    xs = [p[0] for p in cleaned] + [v for b_ in label_boxes for v in (b_[0], b_[0] + b_[2])]
    ys = [p[1] for p in cleaned] + [v for b_ in label_boxes for v in (b_[1], b_[1] + b_[3])]
    bounds = {'x': min(xs) - 18, 'y': min(ys) - 18, 'width': max(1.0, max(xs) - min(xs)) + 36, 'height': max(1.0, max(ys) - min(ys)) + 36}
    return {'target': rel.id, 'layer': 'relations', 'bounds': bounds, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def _routes_cross(a: Sequence[Point], b: Sequence[Point]) -> bool:
    """Proper interior crossings of two routes; touching end points are not crossovers (the mind map's ``routesCross``)."""
    if not a or not b or max(p[0] for p in a) < min(p[0] for p in b) or max(p[0] for p in b) < min(p[0] for p in a) \
            or max(p[1] for p in a) < min(p[1] for p in b) or max(p[1] for p in b) < min(p[1] for p in a):
        return False
    for i in range(1, len(a)):
        for j in range(1, len(b)):
            p, q, r, s = a[i - 1], a[i], b[j - 1], b[j]
            dx, dy, ux, uy = q[0] - p[0], q[1] - p[1], s[0] - r[0], s[1] - r[1]
            den = dx * uy - dy * ux
            if abs(den) < 1e-8:
                if abs((r[0] - p[0]) * dy - (r[1] - p[1]) * dx) < 1e-8:
                    axis = 0 if abs(dx) >= abs(dy) else 1
                    if min(max(p[axis], q[axis]), max(r[axis], s[axis])) - max(min(p[axis], q[axis]), min(r[axis], s[axis])) > 1e-6:
                        return True
                continue
            t = ((r[0] - p[0]) * uy - (r[1] - p[1]) * ux) / den
            u = ((r[0] - p[0]) * dy - (r[1] - p[1]) * dx) / den
            if 0 <= t <= 1 and 0 <= u <= 1 and not (i == 1 and t == 0 or i == len(a) - 1 and t == 1) and not (j == 1 and u == 0 or j == len(b) - 1 and u == 1):
                return True
    return False


def draw_context_relations(nodes: Sequence[Node], specs: Sequence[Mapping[str, Any]], branches: Sequence[Sequence[Point]], *, view: Mapping[str, Any], page: str = '#ffffff',
                           root: Path | None = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The external (context) relations of a mind map, rendering-mindmap.md section 4. Each ``spec`` has ``rel`` (a relation whose ``ends`` are the two end points),
    ``normals`` (the outward direction of each end that is on a topic, else ``None``) and ``topic_nodes`` (the ids of its two end elements). The relations are tried in order:
    the curve itself, then six routes through the stubs 20 beyond each end; the first that is clear is taken, else the curve is kept with a warning."""
    diagnostics: list[dict[str, Any]] = []
    index = {n.id: i for i, n in enumerate(nodes)}
    clearance = max(0.0, float(_get(view, 'layout', 'object_clearance') or 16))
    port_clearance = max(0.0, float(_get(view, 'layout', 'port_clearance') or 28))
    boxes = [n.box for n in nodes]
    obstacles = nearby.Boxes([(-1e6, 0.0, 2e6, BAND), *[b for n in nodes for b in (n.item or {}).get('holds') or ([] if n.role == 'uml.subject' else [n.box])]])
    bodies = nearby.Boxes([n.box for n in nodes if n.role not in FRAME_ROLES], [n.id for n in nodes if n.role not in FRAME_ROLES])
    fan_out: dict[str, int] = {}
    fan_in: dict[str, int] = {}
    for spec in specs:
        fan_out[spec['rel'].source] = fan_out.get(spec['rel'].source, 0) + 1
        fan_in[spec['rel'].target] = fan_in.get(spec['rel'].target, 0) + 1
    prior: list[list[Point]] = [list(b) for b in branches]
    reserved: list[Box] = []
    items: list[dict[str, Any]] = []
    for number, spec in enumerate(specs, 1):
        base: Relation = spec['rel']
        a, b = base.ends
        tension = float(_get(base.appearance, 'route', 'curve_tension') or _get(view, 'layout', 'curve_tension') or 0.5)
        reach = max(24.0, math.hypot(b[0] - a[0], b[1] - a[1]) * tension)
        n0, n1 = spec['normals']
        c1 = (a[0] + n0[0] * reach, a[1] + n0[1] * reach) if n0 else (a[0] + (b[0] - a[0]) * tension, a[1])
        c2 = (b[0] + n1[0] * reach, b[1] + n1[1] * reach) if n1 else (b[0] - (b[0] - a[0]) * tension, b[1])
        route = dict(_get(base.appearance, 'route') or {})
        route['routing'] = 'curved'
        authored = bool(_via(base))

        def render(via: Sequence[Point] | None = None):
            tracks = nearby.Lines(prior)
            labels = nearby.Boxes(reserved)
            record = {**route, 'via': {'items': [{'x': x, 'y': y} for x, y in via]}} if via else route
            rel = Relation(base.id, base.role, base.source, base.target, base.props, {**base.appearance, 'route': record}, None if via else (c1, c2), base.ends)
            local: list[dict[str, Any]] = []
            item = _edge_item(rel, nodes, index, bodies, obstacles, labels, tracks, None, None, fan_out, fan_in, view, clearance, port_clearance, 'none', 'curved', page, root, local, number)
            return item, tracks[-1], labels, local

        def clear(points: Sequence[Point]) -> bool:
            interior = list(points)
            if len(interior) > 1:
                for at, neighbour in ((0, 1), (len(interior) - 1, len(interior) - 2)):
                    p, q = points[at], points[neighbour]
                    distance = max(1.0, math.hypot(q[0] - p[0], q[1] - p[1]))
                    interior[at] = (p[0] + (q[0] - p[0]) * 0.01 / distance, p[1] + (q[1] - p[1]) * 0.01 / distance)
            for node in nodes:
                x, y, w, h = node.box
                if node.id in spec['topic_nodes']:
                    if routing.route_intersects(interior, (x + 0.1, y + 0.1, w - 0.2, h - 0.2)):
                        return False
                elif routing.route_intersects(points, node.box):
                    return False
            return not any(_routes_cross(points, track) for track in prior)

        chosen = render()
        is_clear = clear(chosen[1])
        if not is_clear and not authored:
            def stub(point: Point, box: Box) -> Point:
                if point[0] <= box[0] + 0.01:
                    return point[0] - 20, point[1]
                if point[0] >= box[0] + box[2] - 0.01:
                    return point[0] + 20, point[1]
                return point[0], point[1] + (-20 if point[1] <= box[1] + 0.01 else 20)

            start, end = stub(a, nodes[index[base.source]].box), stub(b, nodes[index[base.target]].box)
            margin = 36 + number * 14
            top, bottom = min(bx[1] for bx in boxes) - margin, max(bx[1] + bx[3] for bx in boxes) + margin
            left, right = min(bx[0] for bx in boxes) - margin, max(bx[0] + bx[2] for bx in boxes) + margin
            for via in ([start, (start[0], end[1]), end], [start, (end[0], start[1]), end], [start, (start[0], top), (end[0], top), end], [start, (start[0], bottom), (end[0], bottom), end],
                        [start, (left, start[1]), (left, end[1]), end], [start, (right, start[1]), (right, end[1]), end]):
                candidate = render(via)
                if clear(candidate[1]):
                    chosen, is_clear = candidate, True
                    break
        if not is_clear:
            diagnostics.append({'code': 'mindmap-route-conflict', 'target': base.id})
        item, points, labels, local = chosen
        diagnostics.extend(local)
        prior.append(points)
        reserved[:] = labels
        items.append(item)
    return items, diagnostics
