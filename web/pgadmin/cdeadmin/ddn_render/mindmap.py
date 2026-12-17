##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Mind-map branches (``rendering-mindmap.md``, sections 1 and 3): a single curve from the parent's side to the child's side, with no mark and no caption."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import relations as relations_module
from .card import _fmt

PROFILES = ('mindmap.basic@1',)
TOPIC_ROLES = ('domain', 'entity', 'object', 'term')
Box = tuple[float, float, float, float]


def _side_of(value: Any) -> str | None:
    return {'west': 'left', 'east': 'right'}.get(str(value)) if value else None


def build(topics: Mapping[str, Box], links: Sequence[Any], appearance: Mapping[str, Mapping[str, Any]], diagnostics: list[dict[str, Any]], root_dir: Any = None,
          externals: Sequence[tuple[Any, str, Box]] = ()) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], list[list[tuple[float, float]]]]:
    """``links`` are the internal relations (records with ``id``, ``endpoints`` and ``props``); returns one item per branch, in the order of the relations."""
    def route(rid: str, key: str) -> Any:
        block = appearance.get(rid, {}).get('route')
        return block.get(key) if isinstance(block, Mapping) else None

    parents: dict[str, str] = {}
    for link in links:
        parents.setdefault(link.endpoints[1], link.endpoints[0])
    centre = lambda t: topics[t][0] + topics[t][2] / 2
    outward: dict[str, str] = {}
    cycle = bool(topics) and all(t in parents for t in topics)                  # no root: no outward side exists

    def outward_of(topic: str, seen: tuple[str, ...] = ()) -> str | None:
        if topic in outward:
            return outward[topic]
        parent = parents.get(topic)
        if parent is None or topic in seen:
            return None
        link = next(l for l in links if l.endpoints[1] == topic and l.endpoints[0] == parent)
        if parents.get(parent) is None or parent in seen:                     # the parent is a root of the tree
            side = _side_of(route(link.id, 'source_side')) or ('left' if centre(topic) < centre(parent) else 'right')
        else:
            side = outward_of(parent, seen + (topic,)) or 'right'
        outward[topic] = side
        return side

    end_side: dict[tuple[str, str], str] = {}
    for link in links:
        p, c = link.endpoints
        if p not in topics or c not in topics:
            continue
        facing = lambda a, b: 'left' if centre(b) < centre(a) else 'right'
        child_out = None if cycle else outward_of(c)
        parent_out = None if cycle else outward_of(p)
        if child_out is None:                                                  # a cycle: no outward side exists
            ps, cs = _side_of(route(link.id, 'source_side')) or facing(p, c), _side_of(route(link.id, 'target_side')) or facing(c, p)
        else:
            ps = parent_out or _side_of(route(link.id, 'source_side')) or facing(p, c)
            cs = 'right' if child_out == 'left' else 'left'
        end_side[(link.id, 'p')], end_side[(link.id, 'c')] = ps, cs
    # the places on a side: sorted by the y of the other end's centre, then by relation order
    slots: dict[tuple[str, str], list[tuple[float, int, str, str]]] = {}
    for order, link in enumerate(links):
        p, c = link.endpoints
        if (link.id, 'p') not in end_side:
            continue
        for who, other, role_key in ((p, c, 'p'), (c, p, 'c')):
            ob = topics[other]
            slots.setdefault((who, end_side[(link.id, role_key)]), []).append((ob[1] + ob[3] / 2, order, link.id, role_key))
    # an external relation (one topic end, the other a context element) shares the sides of its topic with the branches (section 4)
    roots = [t for t in topics if t not in parents]
    only_root = roots[0] if len(roots) == 1 else None
    ext_side: dict[str, str] = {}
    for order, (rel, topic, other) in enumerate(externals, start=len(links)):
        tb = topics[topic]
        topic_second = rel.endpoints[1] == topic and rel.endpoints[0] != topic
        authored_vertical = route(rel.id, 'target_side' if topic_second else 'source_side')
        if topic_second and topic == only_root and authored_vertical in ('north', 'south'):      # the only vertical end of a mind map (mm-context-north)
            ext_side[rel.id] = str(authored_vertical)
            slots.setdefault((topic, str(authored_vertical)), []).append((other[0] + other[2] / 2, order, rel.id, 'x'))
            continue
        if authored_vertical in ('north', 'south'):
            diagnostics.append({'code': 'mindmap-horizontal-attachment', 'target': rel.id})
        side = outward_of(topic) if not cycle else None
        if side is None:
            authored = _side_of(route(rel.id, 'source_side' if rel.endpoints[0] == topic else 'target_side'))
            side = authored or ('left' if other[0] + other[2] / 2 < tb[0] + tb[2] / 2 else 'right')
        ext_side[rel.id] = side
        slots.setdefault((topic, side), []).append((other[1] + other[3] / 2, order, rel.id, 'x'))
    place: dict[tuple[str, str], float] = {}
    for (who, side), entries in slots.items():
        entries.sort(key=lambda e: (e[0], e[1]))
        for k, (_, _, rid, role_key) in enumerate(entries, start=1):
            bx, by, bw, bh = topics[who]
            place[(rid, role_key)] = k / (len(entries) + 1) if side in ('north', 'south') else by + bh * k / (len(entries) + 1)
    items: list[dict[str, Any]] = []
    samples: list[list[tuple[float, float]]] = []
    for link in links:
        p, c = link.endpoints
        if (link.id, 'p') not in end_side:
            continue
        pb, cb = topics[p], topics[c]
        a = (pb[0] if end_side[(link.id, 'p')] == 'left' else pb[0] + pb[2], place[(link.id, 'p')])
        b = (cb[0] if end_side[(link.id, 'c')] == 'left' else cb[0] + cb[2], place[(link.id, 'c')])
        reach = max(24.0, abs(b[0] - a[0]) / 2)
        d = -1.0 if end_side[(link.id, 'p')] == 'left' else 1.0
        c1, c2 = (a[0] + d * reach, a[1]), (b[0] - d * reach, b[1])
        if d * (b[0] - a[0]) < 0:
            diagnostics.append({'code': 'mindmap-route-conflict', 'target': link.id})
        path = 'M%s,%sC%s,%s %s,%s %s,%s' % tuple(_fmt(v) for v in (a[0], a[1], c1[0], c1[1], c2[0], c2[1], b[0], b[1]))
        pts = []
        for i in range(0, 33):
            t = i / 32
            pts.append(((1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * c1[0] + 3 * (1 - t) * t * t * c2[0] + t ** 3 * b[0],
                        (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * c1[1] + 3 * (1 - t) * t * t * c2[1] + t ** 3 * b[1]))
        samples.append(pts)
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        look = relations_module.style(link.role, colour=_get(link, appearance, 'stroke', 'color'), width=_get(link, appearance, 'stroke', 'weight') or _get(link, appearance, 'stroke', 'width'),
                                      dash=_get(link, appearance, 'stroke', 'dash'), marks=[], root=root_dir)
        paint: dict[str, Any] = {'fill': 'none', 'stroke': look['stroke'], 'stroke-width': look['width']}
        if look['dash']:
            paint['stroke-dasharray'] = look['dash']
        items.append({'target': link.id, 'layer': 'relations', 'bounds': {'x': min(xs) - 8, 'y': min(ys) - 8, 'width': max(xs) - min(xs) + 16, 'height': max(ys) - min(ys) + 16},
                      'transform': [1, 0, 0, 1, 0, 0], 'primitives': [{'kind': 'path', 'd': path, 'paint': paint}]})
    ext: dict[str, dict[str, Any]] = {}
    for rel, topic, other in externals:
        tb, side = topics[topic], ext_side[rel.id]
        if side in ('north', 'south'):
            a = (tb[0] + tb[2] * place[(rel.id, 'x')], tb[1] + (tb[3] if side == 'south' else 0.0))
            ext[rel.id] = {'a': a, 'side': side, 'topic_first': rel.endpoints[0] == topic, 'normal': (0.0, -1.0 if side == 'north' else 1.0)}
            continue
        a = (tb[0] if side == 'left' else tb[0] + tb[2], place[(rel.id, 'x')])
        ext[rel.id] = {'a': a, 'side': side, 'topic_first': rel.endpoints[0] == topic, 'normal': (-1.0 if side == 'left' else 1.0, 0.0)}
    return items, ext, samples


def _get(link: Any, appearance: Mapping[str, Mapping[str, Any]], *path: str) -> Any:
    for source in (appearance.get(link.id, {}), link.props):
        node: Any = source
        for key in path:
            node = node.get(key) if isinstance(node, Mapping) else None
        if node is not None:
            return node
    return None
