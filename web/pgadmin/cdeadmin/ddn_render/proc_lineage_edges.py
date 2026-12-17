##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The connectors of a dataset lineage view: the shared connector drawing of :mod:`edges` with the one thing lineage adds (``rendering-lineage.md`` section 4, ``addLabel`` in
graph-common.ts): a second, smaller block of text under the caption of an arrow (the extraction day and the source), placed in the same label box.

The body of :func:`edges.draw_relations` and :func:`edges._edge_item` is kept as it is (the routing, the planner and the label placement are the shared ones); only the label
is drawn from two blocks. When :mod:`edges` gains the second block the two functions here are retired.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import attachment, planner, relations, routing
from .card import _fmt
from .edges import BAND, FRAME_ROLES, UNPLANNED_PROFILES, Box, Node, Point, Relation, _get, _score, _styled, _via, caption


@dataclass
class LineageRelation(Relation):
    detail: str = ''                                              # the smaller second block of the label: the extraction day and the source


def draw_lineage_relations(nodes: Sequence[Node], rels: Sequence[LineageRelation], *, profile: str = 'ddn@1', view: Mapping[str, Any] | None = None, page: str = '#ffffff',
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

    def routing_of(rel: LineageRelation) -> str:
        return str(_get(rel.appearance, 'route', 'routing') or default_routing)

    # ---- the plan ----------------------------------------------------------------------------------------------------------------------------------
    plan: dict[str, list[Point]] = {}
    if profile not in UNPLANNED_PROFILES and not profile.startswith(('org.', 'wbs.', 'family.', 'fault.', 'event.')):
        plan_nodes = [n for n in nodes if n.role not in FRAME_ROLES]
        plan_index = {n.id: i for i, n in enumerate(plan_nodes)}
        planned: list[LineageRelation] = []
        connectors: list[planner.Connector] = []
        for rel in drawn:
            if _via(rel) or routing_of(rel) != 'orthogonal' or rel.source not in plan_index or rel.target not in plan_index:
                continue
            ends = []
            for at, (own, other) in enumerate(((rel.source, rel.target), (rel.target, rel.source))):
                node, peer = nodes[index[own]], nodes[index[other]]
                chosen = _get(rel.appearance, 'route', 'source_side' if at == 0 else 'target_side')
                fraction = _get(rel.appearance, 'route', 'source_fraction' if at == 0 else 'target_fraction')
                point, side = attachment.end_point(node.box, peer.box, side=chosen, fraction=fraction, ellipse=node.ellipse, shaped=not node.plain)
                facing = attachment.automatic_side(node.box, peer.box)
                mid = attachment.side_point(node.box, facing, 0.5)
                if chosen is None and fraction is None and node.plain and math.hypot(point[0] - mid[0], point[1] - mid[1]) < 0.5:
                    ends.append(planner.End(plan_index[own]) if own == other else planner.End(plan_index[own], None, facing))
                else:
                    ends.append(planner.End(plan_index[own], point, side))
            if rel.source == rel.target and ((ends[0].point is None and ends[1].point is None)
                                              or (ends[0].point and ends[1].point and math.hypot(ends[0].point[0] - ends[1].point[0], ends[0].point[1] - ends[1].point[1]) < 0.5)):
                continue
            connectors.append(planner.Connector(ends[0], ends[1]))
            planned.append(rel)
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
    obstacles: list[Box] = [band, *[n.box for n in nodes if n.role != 'uml.subject']]

    # ---- one drawing -------------------------------------------------------------------------------------------------------------------------------
    def draw(use: bool) -> tuple[list[dict[str, Any]], list[list[Point]]]:
        reserved: list[Box] = []
        prior: list[list[Point]] = []
        items: list[dict[str, Any]] = []
        other_planned = {rel.id: [p for k, p in plan.items() if k != rel.id] for rel in drawn} if use else {}
        for number, rel in enumerate(drawn, 1):
            items.append(_lineage_edge_item(rel, nodes, index, boxes, obstacles, reserved, prior, plan.get(rel.id) if use else None, other_planned.get(rel.id),
                                    fan_out, fan_in, view, clearance, port_clearance, crossings, routing_of(rel), page, root, diagnostics, number))
        return items, prior

    before, before_routes = draw(False)
    if not plan:
        return before, diagnostics
    after, after_routes = draw(True)
    if _score(after_routes, obstacle_nodes) <= _score(before_routes, obstacle_nodes):
        return after, diagnostics
    return before, diagnostics


def _lineage_edge_item(rel: LineageRelation, nodes: Sequence[Node], index: Mapping[str, int], boxes: Sequence[Box], obstacles: Sequence[Box], reserved: list[Box],
               prior: list[list[Point]], planned: Sequence[Point] | None, other_planned: Sequence[Sequence[Point]] | None, fan_out: Mapping[str, int],
               fan_in: Mapping[str, int], view: Mapping[str, Any], clearance: float, port_clearance: float, crossing_mode: str, routing_kind: str, page: str, root: Path | None,
               diagnostics: list[dict[str, Any]], number: int = 0) -> dict[str, Any]:
    source, target = nodes[index[rel.source]], nodes[index[rel.target]]
    sources = {'side': _get(rel.appearance, 'route', 'source_side'), 'fraction': _get(rel.appearance, 'route', 'source_fraction')}
    targets = {'side': _get(rel.appearance, 'route', 'target_side'), 'fraction': _get(rel.appearance, 'route', 'target_fraction')}
    a, side_a = attachment.end_point(source.box, target.box, ellipse=source.ellipse, shaped=not source.plain, **sources)
    b, side_b = attachment.end_point(target.box, source.box, ellipse=target.ellipse, shaped=not target.plain, **targets)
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
    parallel = sum(1 for r in prior if (equal(r[0], a) and equal(r[-1], b)) or (equal(r[0], b) and equal(r[-1], a)))
    endpoint_routing = not via and (same or routing_kind == 'orthogonal')
    direct = False
    points = [a, *[(float(p.get('x', 0)), float(p.get('y', 0))) for p in via if isinstance(p, Mapping)], b] if via else [a, b]
    if endpoint_routing:
        if planned and len(planned) >= 2:
            a, b = planned[0], planned[-1]
            points = list(planned)
        else:
            obstacle_boxes = [n.box for n in nodes if n is not source and n is not target and n.role not in FRAME_ROLES]
            points = routing.port_route(a, b, normals[side_a], normals[side_b], source.box, target.box, obstacle_boxes, port_clearance, clearance, 0.0, parallel, prior)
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
    d = curve_d if curve_d else routing.crossing(cleaned, prior, crossing_mode)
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

    def add_label(value: str, at: Sequence[Point], font: float, numeric: bool = False, detail: str = '') -> None:
        if not value and not detail:
            return
        size = font * (float(_get(rel.props, 'style', 'font_size') or 16) / 16)
        lines = relations.label_lines(value, at, size) if value else []
        detail_lines = relations.label_lines(detail, at, 10 * size / font) if detail else []
        route_boxes = [(min(p[0], q[0]) - 3, min(p[1], q[1]) - 3, abs(q[0] - p[0]) + 6, abs(q[1] - p[1]) + 6) for route in (other_planned or ()) for p, q in zip(route, route[1:])]
        placement = relations.place_label('\n'.join([*lines, *detail_lines]), at, [*obstacles, *route_boxes] if route_boxes else obstacles, reserved, size, avoid_route=endpoint_routing,
                                          start=fan_out.get(rel.source, 0) > 1, end=fan_in.get(rel.target, 0) > 1, routes=[r for r in prior if r is not label_route])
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
        for j, line in enumerate(detail_lines):
            prims.append({'kind': 'text', 'runs': [{'text': line, 'x': tx, 'y': ty + (len(lines) + j) * size * 1.25, 'fontKey': 'sans', 'style': {'font-size': 10 * size / font, 'fill': '#1f2933'}}]})

    if visible is not False:
        if mode == 'numbers':
            add_label(str(number), cleaned, 12.0, True)
        else:
            add_label(caption(rel), cleaned, 12.0, False, rel.detail)
    labels = _get(rel.props, 'metadata', 'x_endlabels')
    if isinstance(labels, Mapping):
        for key, p in (('source', a), ('target', b)):
            part = labels.get(key)
            if isinstance(part, Mapping):
                words = [str(part.get('role') or ''), str(part.get('multiplicity') or ''), ('[%s]' % part['qualifier']) if part.get('qualifier') else '']
                add_label(' '.join(w for w in words if w), [p, p], 11.0)
    xs = [p[0] for p in cleaned] + [v for b_ in label_boxes for v in (b_[0], b_[0] + b_[2])]
    ys = [p[1] for p in cleaned] + [v for b_ in label_boxes for v in (b_[1], b_[1] + b_[3])]
    bounds = {'x': min(xs) - 18, 'y': min(ys) - 18, 'width': max(1.0, max(xs) - min(xs)) + 36, 'height': max(1.0, max(ys) - min(ys)) + 36}
    return {'target': rel.id, 'layer': 'relations', 'bounds': bounds, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}
