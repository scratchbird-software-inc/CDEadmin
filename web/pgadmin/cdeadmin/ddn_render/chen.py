##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Chen entity-relationship diagrams (``rendering-chen.md``): entities placed by the layout, attributes in a fan below them, relationships as diamonds."""

from __future__ import annotations

from typing import Any, Callable, Mapping, Sequence

from . import parse
from .layout import LayoutLink, LayoutNode, Settings, graph_layout
from .sequence import INK, _fmt, _id, _items, _label, _line, _path

PROFILES = ('chen.basic@1', 'chen.binary@2', 'chen.nary@3')
ATTRIBUTE_W, ATTRIBUTE_H = 135.0, 48.0
MIN_SPAN = 155.0
ENTITY_W = 280.0


def _x(record: parse.Record, key: str) -> Any:
    md = record.props.get('metadata')
    block = md.get('x_chen') if isinstance(md, Mapping) else None
    return block.get(key) if isinstance(block, Mapping) else None


def entity_height(members: int) -> float:
    return 72.0 if members == 0 else 76.8 + 28.8 * members


def entity_width(members: int) -> float:
    """The card's natural width: 248, and 280 once the card holds members (the card chapter's table minimum)."""
    return 248.0 if members == 0 else 280.0


def _parent_id(record: parse.Record) -> str | None:
    p = record.props.get('parent')
    if p is None:
        content = record.props.get('content')
        p = content.get('parent') if isinstance(content, Mapping) else None
    return _id(p)


def members_of(record: parse.Record, elements: Mapping[str, parse.Record]) -> list[parse.Record]:
    out = []
    for m in _items(record.props.get('members')):
        e = elements.get(_id(m) or '')
        if e is not None and _parent_id(e) in (None, record.id):
            out.append(e)
    if not out:                                                      # an attribute's own attributes are the elements that name it as their parent
        out = [e for e in elements.values() if _parent_id(e) == record.id]
    return out


def span(record: parse.Record, elements: Mapping[str, parse.Record], depth: int = 0, seen: tuple[str, ...] = ()) -> float:
    if depth > 8 or record.id in seen:
        return MIN_SPAN
    kids = members_of(record, elements)
    if not kids:
        return MIN_SPAN
    return max(MIN_SPAN, sum(span(k, elements, depth + 1, (*seen, record.id)) for k in kids))


def _exit(rect: tuple[float, float, float, float], toward: tuple[float, float]) -> tuple[float, float]:
    x, y, w, h = rect
    cx, cy = x + w / 2, y + h / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    scale = min((w / 2) / abs(dx) if dx else float('inf'), (h / 2) / abs(dy) if dy else float('inf'))
    return cx + dx * scale, cy + dy * scale


def _ellipse(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint}


def build(entities: Sequence[parse.Record], relations_: Sequence[parse.Record], elements: Mapping[str, parse.Record], layout_block: Mapping[str, Any],
          entity_style: Callable[[parse.Record], Mapping[str, Any]], diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    widest = max([240.0] + [span(e, elements) for e in entities])
    algo = layout_block.get('algorithm')
    cols = layout_block.get('columns')
    settings = Settings(algorithm=algo if isinstance(algo, str) and algo != 'auto' else 'layered', gap=widest + 80, row_gap=360.0,
                        columns=int(cols) if isinstance(cols, (int, float)) else 3,
                        direction=layout_block.get('direction') if isinstance(layout_block.get('direction'), str) else None)
    heights = {e.id: entity_height(len(members_of(e, elements))) for e in entities}
    widths = {e.id: entity_width(len(members_of(e, elements))) for e in entities}
    ids = {e.id for e in entities}
    links = [LayoutLink(r.endpoints[0], r.endpoints[1]) for r in relations_ if len(r.endpoints) >= 2 and r.endpoints[0] in ids and r.endpoints[1] in ids]
    placed = graph_layout([LayoutNode(e.id, (0.0, 0.0, widths[e.id], heights[e.id])) for e in entities], links, settings)
    rects = {e.id: (placed[e.id][0], placed[e.id][1], widths[e.id], heights[e.id]) for e in entities}
    items: list[dict[str, Any]] = []

    def attributes(parent: parse.Record, box: tuple[float, float, float, float], depth: int, seen: tuple[str, ...]) -> None:
        if depth > 8 or parent.id in seen:
            diagnostics.append({'code': 'chen-attribute-depth', 'target': parent.id})
            return
        kids = members_of(parent, elements)
        if not kids:
            return
        spans = [span(k, elements) for k in kids]
        cursor = box[0] + box[2] / 2 - sum(spans) / 2
        for k, s in zip(kids, spans):
            ax, ay = cursor + (s - ATTRIBUTE_W) / 2, box[1] + box[3] + 70
            cursor += s
            arect = (ax, ay, ATTRIBUTE_W, ATTRIBUTE_H)
            start = _exit(box, (ax + ATTRIBUTE_W / 2, ay + ATTRIBUTE_H / 2))
            end = _exit(arect, (box[0] + box[2] / 2, box[1] + box[3] / 2))
            prims = [_line(start, end, '#475569', 1.5),
                     _ellipse(ax, ay, ATTRIBUTE_W, ATTRIBUTE_H, '#fff', '#64748b', 1.3, '5 3' if _x(k, 'derived') else None)]
            if _x(k, 'multivalued'):
                prims.append(_ellipse(ax + 4, ay + 4, ATTRIBUTE_W - 8, ATTRIBUTE_H - 8, 'none', '#64748b', 1.5))
            title = _label(str(k.props.get('title') or k.props.get('name') or k.id), ax + 67.5, ay + 29, 13, 'middle')
            content = k.props.get('content')
            if _x(k, 'key') or (isinstance(content, Mapping) and content.get('key') == 'primary'):
                title['runs'][0]['style']['text-decoration'] = 'underline'
            prims.append(title)
            if _x(k, 'partial_key'):
                prims.append(_line((ax + 18, ay + 34), (ax + 117, ay + 34), '#475569', 1, '4 3'))
            items.append({'target': k.id, 'layer': 'content', 'bounds': {'x': ax, 'y': ay, 'width': ATTRIBUTE_W, 'height': ATTRIBUTE_H}, 'transform': [1, 0, 0, 1, 0, 0],
                          'primitives': prims})
            attributes(k, arect, depth + 1, (*seen, parent.id))

    for e in entities:
        x, y, w, h = rects[e.id]
        style = entity_style(e)
        prims = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': style['fill'], 'stroke': style['stroke'], 'stroke-width': 1.5}},
                 _label(str(e.props.get('title') or e.id), x + w / 2, y + h / 2 + 5, 15, 'middle')]
        prims[1]['runs'][0]['style']['font-weight'] = 600
        prims.append({'kind': 'ellipse', 'bounds': {'x': x + w - 10, 'y': y - 4, 'width': 8, 'height': 8},
                      'paint': {'fill': style['status_fill'], 'stroke': '#fff', 'stroke-width': 1, 'ddn-design-status': style['status']}})
        if _x(e, 'weak'):
            prims.append({'kind': 'rect', 'bounds': {'x': x + 5, 'y': y + 5, 'width': w - 10, 'height': h - 10}, 'paint': {'fill': 'none', 'stroke': '#475569', 'stroke-width': 1.5}})
        items.append({'target': e.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
        attributes(e, rects[e.id], 0, ())
    for r in relations_:
        ends = [x for x in r.endpoints[:2]]
        nary = []
        md = r.props.get('metadata')
        block = md.get('x_nary') if isinstance(md, Mapping) else None
        for end in _items(block.get('ends')) if isinstance(block, Mapping) else []:
            if isinstance(end, Mapping):
                nary.append(end)
                eid = _id(end.get('element'))
                if eid and eid not in ends:
                    ends.append(eid)
        parts = [i for i in ends if i in rects]
        if len(parts) < 2:
            continue
        centres = [(rects[i][0] + rects[i][2] / 2, rects[i][1] + rects[i][3] / 2) for i in parts]
        cx, cy = sum(c[0] for c in centres) / len(centres), sum(c[1] for c in centres) / len(centres)
        dia = (cx, cy, 116.0, 64.0)
        drect = (cx - 58, cy - 32, 116.0, 64.0)
        prims = []
        x_chen = md.get('x_chen') if isinstance(md, Mapping) else None
        for k, (pid, centre) in enumerate(zip(parts, centres)):
            prims.append(_line(_exit(drect, centre), _exit(rects[pid], (cx, cy)), '#475569', 1.5))
            text = ''
            if len(parts) == 2 and k < 2:
                card = x_chen.get('from' if k == 0 else 'to') if isinstance(x_chen, Mapping) else None
                if isinstance(card, Mapping) and (card.get('min') is not None or card.get('max') is not None):
                    text = '(%s,%s)' % (card.get('min') if card.get('min') is not None else '?', card.get('max') if card.get('max') is not None else '?')
            elif k >= 2 or len(parts) > 2:
                if k >= 2 and k - 2 < len(nary):
                    text = ' '.join(str(nary[k - 2].get(f)) for f in ('role', 'multiplicity') if nary[k - 2].get(f))
                elif k < 2 and isinstance(x_chen, Mapping):
                    card = x_chen.get('from' if k == 0 else 'to')
                    if isinstance(card, Mapping) and (card.get('min') is not None or card.get('max') is not None):
                        text = '(%s,%s)' % (card.get('min') if card.get('min') is not None else '?', card.get('max') if card.get('max') is not None else '?')
            if text:
                prims.append(_label(text, (cx + centre[0]) / 2, (cy + centre[1]) / 2 - 5, 11))
        prims.append(_path('M%s,%sL%s,%sL%s,%sL%s,%sZ' % (_fmt(cx), _fmt(cy - 32), _fmt(cx + 58), _fmt(cy), _fmt(cx), _fmt(cy + 32), _fmt(cx - 58), _fmt(cy)), '#475569', 1.5, '#fff'))
        if isinstance(x_chen, Mapping) and x_chen.get('identifying'):
            prims.append(_path('M%s,%sL%s,%sL%s,%sL%s,%sZ' % (_fmt(cx), _fmt(cy - 27), _fmt(cx + 50), _fmt(cy), _fmt(cx), _fmt(cy + 27), _fmt(cx - 50), _fmt(cy)), '#475569', 1.5))
        caption = str(r.props.get('title') or r.props.get('name') or '')
        if caption:
            prims.append(_label(caption, cx, cy + 4, 11, 'middle'))
        xs = [cx - 58, cx + 58] + [c[0] for c in centres]
        ys = [cy - 32, cy + 32] + [c[1] for c in centres]
        items.append({'target': r.id, 'layer': 'relations', 'bounds': {'x': min(xs) - 12, 'y': min(ys) - 12, 'width': max(xs) - min(xs) + 24, 'height': max(ys) - min(ys) + 24},
                      'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
    return items
