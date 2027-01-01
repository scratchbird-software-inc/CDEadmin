##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the modules of ``graph_view.MODULES`` share: reading metadata, filling in the appearance, placing a whole view, and small drawing pieces.

Placing follows the standard: ``rendering-layout.md`` section 10 (a layered layout) and ``compound-layout.md`` (regions and partition lanes are bands of one
layered layout, 100 apart). Where lanes lie inside a pool the frames need more room than 100, so the bands are then 170 apart unless the author gives
``group_gap``: that number is Studio's. A value the author wrote is never replaced."""

from __future__ import annotations

import dataclasses
from typing import Any, Callable, Mapping, Sequence

from . import card as card_module
from . import fonts, graph_view, parse
from .graph_view import INK, size as role_size, wrap

Box = tuple[float, float, float, float]
SMALL_INK = '#475569'
CRITICAL = '#b91c1c'


# ---- reading ------------------------------------------------------------------------------------------------------------------------------------------------

def path(source: Any, *keys: str) -> Any:
    node = source
    for key in keys:
        if not isinstance(node, Mapping) or key not in node:
            return None
        node = node[key]
    return node


def meta(record: parse.Record, key: str) -> Mapping[str, Any]:
    """A metadata group of a record (``x_event`` and so on), empty when it has none."""
    found = path(record.props, 'metadata', key)
    return found if isinstance(found, Mapping) else {}


def scalar(record: parse.Record, key: str) -> Any:
    return path(record.props, 'metadata', key)


def listed(value: Any) -> list[Any]:
    """A list property: the reader gives ``{'items': [...]}``."""
    if isinstance(value, Mapping):
        value = value.get('items')
    return list(value) if isinstance(value, (list, tuple)) else []


def reference(value: Any) -> str | None:
    """The identity a reference names (``id "x"``), or the text itself."""
    if isinstance(value, Mapping):
        value = value.get('id') or value.get('name')
    return value if isinstance(value, str) else None


def references(value: Any) -> list[str]:
    return [r for r in (reference(v) for v in listed(value)) if r]


def number(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float('inf') else None


def shown(value: float) -> str:
    return ('%.3f' % value).rstrip('0').rstrip('.') or '0'


def title(record: parse.Record) -> str:
    return str(record.props.get('title') or record.props.get('name') or '')


def profile_of(view: parse.Record) -> str:
    return str(view.props.get('profile') or view.role)


def by_id(document: Mapping[str, Any] | None) -> dict[str, parse.Record]:
    return {r.id: r for r in document['records'] if r.kind == 'element'} if document else {}


def members(record: parse.Record, records: Mapping[str, parse.Record], *kinds: str) -> list[parse.Record]:
    """The members of an element (its pins, ports or role fields) in the order written."""
    return [records[i] for i in references(record.props.get('members')) if i in records and (not kinds or records[i].role in kinds)]


def end_members(relation: parse.Record) -> tuple[str | None, str | None]:
    """The members a relation ends on (``endpoints / item / member``), for its source and its target."""
    found = [reference(path(i, 'member')) if isinstance(i, Mapping) else None for i in listed(relation.props.get('endpoints'))]
    found += [None, None]
    return found[0], found[1]


def linked(relations: Sequence[parse.Record], known: Any) -> list[parse.Record]:
    return [r for r in relations if len(r.endpoints) >= 2 and r.endpoints[0] in known and r.endpoints[1] in known]


def direction(view: parse.Record) -> str:
    value = path(view.props, 'layout', 'direction')
    return value if value in ('right', 'left', 'down', 'up') else 'right'


def own_layout(view: parse.Record) -> bool:
    """Whether the type may use its own placing: the author named no layout (or ``auto``)."""
    return path(view.props, 'layout', 'algorithm') in (None, 'auto')


# ---- appearance ---------------------------------------------------------------------------------------------------------------------------------------------

def fill(appearance: dict[str, Any], target: str, given: Mapping[str, Any], own: Mapping[str, Any] | None = None) -> None:
    """Add ``given`` to the appearance of ``target`` where the author (the view's appearance, or ``own``, the record's properties) says nothing."""
    def merge(have: Any, add: Mapping[str, Any], under: Any) -> dict[str, Any]:
        out = dict(have) if isinstance(have, Mapping) else {}
        for key, value in add.items():
            if isinstance(value, Mapping):
                out[key] = merge(out.get(key), value, path(under, key))
            elif key not in out and path(under, key) is None:
                out[key] = value
        return out

    appearance[target] = merge(appearance.get(target), given, own or {})


def captions(relations: Sequence[parse.Record], appearance: dict[str, Any], text: Callable[[parse.Record], str] = title) -> None:
    """The text of each connector by the rule of its role (``rendering-labels.md`` section 1); a connector without one shows nothing."""
    for r in relations:
        words = text(r)
        if words and words != title(r):
            fill(appearance, r.id, {'route': {'callout': words}})
        elif not words and path(appearance.get(r.id), 'route', 'callout') is None:
            fill(appearance, r.id, {'label': {'visible': False}}, r.props)


def join(appearance: dict[str, Any], relation: str, source: tuple[str, float] | None, target: tuple[str, float] | None) -> None:
    """The side and the place along it (0 to 1) where a connector leaves and arrives."""
    route: dict[str, Any] = {}
    for name, end in (('source', source), ('target', target)):
        if end is not None and path(appearance.get(relation), 'route', name + '_side') is None:
            route.update({name + '_side': end[0], name + '_fraction': end[1]})
    if route:
        fill(appearance, relation, {'route': route})


# ---- placing ------------------------------------------------------------------------------------------------------------------------------------------------

def specs(records: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record, document: Mapping[str, Any] | None) -> dict[str, Any]:
    from . import scene
    known = by_id(document)
    out = {}
    for r in records:
        out[r.id] = scene._card_spec(r, appearance.get(r.id, {}), view.props, None)
        if out[r.id].table is None:
            out[r.id].table = scene._member_table(r, known, appearance.get(r.id, {}))
    return out


def card_size(record: parse.Record, spec: Any) -> tuple[float, float] | None:
    """The size of an element the module leaves to the native card (a note, or an element that lists fields); None for a role with a shape."""
    if '.' in record.role and spec.table is None:
        return None
    found = card_module.layout(spec)
    return found['width'], found['height']


def written_size(record: parse.Record, appearance: Mapping[str, Any]) -> tuple[float | None, float | None]:
    both = [next((v for src in (appearance, record.props) if (v := number(path(src, 'size', k)))), None) for k in ('width', 'height')]
    return both[0], both[1]


def measure(records: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record, document: Mapping[str, Any] | None,
            size: Callable[..., Any]) -> dict[str, tuple[float, float]]:
    found = specs(records, appearance, view, document)
    out = {}
    for r in records:
        usual = size(r, found[r.id], view) or role_size(r.role, len(wrap(found[r.id].title, 224.0)))
        w, h = written_size(r, appearance.get(r.id, {}))
        out[r.id] = (w or usual[0], h or usual[1])
    return out


def written_place(appearance: Mapping[str, Any], target: str) -> tuple[float, float] | None:
    x, y = number(path(appearance.get(target), 'position', 'x')), number(path(appearance.get(target), 'position', 'y'))
    return None if x is None or y is None else (x, y)


def groups_of(records: Sequence[parse.Record], view: parse.Record) -> tuple[dict[str, str], bool]:
    """The band of every element by ``compound-layout.md`` (its smallest region, else its partition lane), and whether regions lie inside regions."""
    regions = [g for g in listed(view.props.get('regions')) if isinstance(g, Mapping) and isinstance(g.get('id'), str)]
    named = {g['id'] for g in regions}
    nested = any(reference(g.get('parent')) in named or any(m in named for m in references(g.get('members'))) for g in regions)
    found: dict[str, tuple[int, str]] = {}
    for g in regions:
        inside = [m for m in references(g.get('members')) if m not in named]
        for m in [*inside, *references({'items': [g.get('scope')]})]:
            if m not in found or len(inside) < found[m][0]:
                found[m] = (len(inside), g['id'])
    out = {m: 'region:' + g for m, (_n, g) in found.items()}
    for r in records:
        lane = meta(r, 'x_partition').get('lane')
        if r.id not in out and isinstance(lane, str):
            out[r.id] = 'lane:' + lane
    return out, nested


def region_order(view: parse.Record) -> dict[str, int]:
    """The order of the regions: by their place in the tree of regions, then as declared."""
    regions = [g for g in listed(view.props.get('regions')) if isinstance(g, Mapping) and isinstance(g.get('id'), str)]
    at = {g['id']: n for n, g in enumerate(regions)}
    above = {m: g['id'] for g in regions for m in references(g.get('members')) if m in at and m != g['id']}
    above.update({g['id']: reference(g['parent']) for g in regions if reference(g.get('parent')) in at})

    def key(name: str) -> tuple[int, ...]:
        line, seen = [at[name]], {name}
        while above.get(name) and above[name] not in seen:
            name = above[name]
            seen.add(name)
            line.append(at[name])
        return tuple(reversed(line))

    return {name: n for n, name in enumerate(sorted(at, key=key))}


def place(records: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any], view: parse.Record,
          sizes: Mapping[str, tuple[float, float]],
          bands: Mapping[str, str] | None = None) -> dict[str, Box]:
    """Every element's box: written positions are kept, the others come from the view's layout (bands by region, lane or the ``bands`` given)."""
    from . import scene
    from .layout import LayoutLink, LayoutNode, graph_layout
    settings = scene._layout_settings(view.props, profile_of(view))
    found, nested = groups_of(records, view)
    groups = found or dict(bands or {})
    if settings.algorithm == 'layered' and len({groups.get(r.id, '') for r in records}) > 1:
        gap = 170.0 if nested and number(path(view.props, 'layout', 'group_gap')) is None else settings.group_gap
        settings = dataclasses.replace(settings, compound=True, group_gap=gap)
    order = {'region:' + k: v for k, v in region_order(view).items()}
    ordered = sorted(records, key=lambda r: order.get(groups.get(r.id, ''), len(order))) if order else list(records)
    at = {r.id: written_place(appearance, r.id) for r in records}
    nodes = [LayoutNode(r.id, (*(at[r.id] or (0.0, 0.0)), *sizes[r.id]), pinned=at[r.id] is not None, group=groups.get(r.id)) for r in ordered]
    return graph_layout(nodes, [LayoutLink(r.endpoints[0], r.endpoints[1]) for r in linked(relations, sizes)], settings)


def settle(appearance: dict[str, Any], boxes: Mapping[str, Box], sized: bool = False) -> None:
    for key, (x, y, w, h) in boxes.items():
        fill(appearance, key, {'position': {'x': x, 'y': y}, **({'size': {'width': w, 'height': h}} if sized else {})})


def start(elements: Sequence[parse.Record], relations: Sequence[parse.Record], appearance: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of the appearance a ``plan`` may fill in."""
    return dict(appearance)


# ---- drawing ------------------------------------------------------------------------------------------------------------------------------------------------

def n(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def paint(fill_colour: str | None, stroke: str | None, width: float = 1.5, dash: str = '') -> dict[str, Any]:
    return {'fill': fill_colour or 'none', 'stroke': stroke or 'none', 'stroke-width': width, **({'stroke-dasharray': dash} if dash else {})}


def rect(x: float, y: float, w: float, h: float, fill_colour: str | None, stroke: str | None, width: float = 1.5, dash: str = '') -> dict[str, Any]:
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint(fill_colour, stroke, width, dash)}


def oval(x: float, y: float, w: float, h: float, fill_colour: str | None, stroke: str | None, width: float = 1.5, dash: str = '') -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint(fill_colour, stroke, width, dash)}


def disc(cx: float, cy: float, r: float, fill_colour: str | None, stroke: str | None, width: float = 1.5, dash: str = '') -> dict[str, Any]:
    return oval(cx - r, cy - r, 2 * r, 2 * r, fill_colour, stroke, width, dash)


def line(points: Sequence[tuple[float, float]], stroke: str | None, width: float = 1.5, dash: str = '', fill_colour: str | None = None,
         closed: bool = False) -> dict[str, Any]:
    return {'kind': 'path', 'd': 'M' + 'L'.join('%s,%s' % (n(x), n(y)) for x, y in points) + ('Z' if closed else ''),
            'paint': paint(fill_colour, stroke, width, dash)}


def rounded(x: float, y: float, w: float, h: float, r: float, fill_colour: str | None, stroke: str | None, width: float = 1.5, dash: str = '') -> dict[str,
        Any]:
    r = min(r, w / 2, h / 2)
    a = [n(v) for v in (x + r, y, x + w - r, x + w, y, x + w, y + r, y + h - r, x + w, y + h, x + w - r, y + h, x + r, x, y + h, x, y + h - r, y + r, x, y,
                        x + r, y)]
    return {'kind': 'path', 'd': 'M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ' % tuple(a),
            'paint': paint(fill_colour, stroke, width, dash)}


def label(text: str, x: float, y: float, px: float = 11, *, anchor: str = 'start', colour: str = INK, weight: int = 400, font: str = 'sans',
          **style: Any) -> dict[str, Any]:
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': font,
                                      'style': {'font-size': px, 'fill': colour, 'text-anchor': anchor, **({'font-weight': weight} if weight != 400 else {}),
                                                **style}}]}


def cut(text: str, width: float, px: float = 11, weight: int = 400) -> str:
    """The text, shortened with an ellipsis when it is wider than ``width``."""
    if fonts.text_width(text, 'sans', px, weight) <= width:
        return text
    low, high = 0, len(text)
    while low < high:
        mid = (low + high + 1) // 2
        if fonts.text_width(text[:mid].rstrip() + '…', 'sans', px, weight) <= width:
            low = mid
        else:
            high = mid - 1
    return text[:low].rstrip() + '…'


def name_style(spec: Any) -> dict[str, Any]:
    return {'font-size': 15, 'fill': spec.text_colour or INK, 'text-anchor': 'middle', 'font-weight': 600, **spec.text_style}


def name(spec: Any, cx: float, cy: float, width: float, height: float | None = None) -> list[dict[str, Any]]:
    """The element's name centred on (cx, cy): smaller type, then fewer lines, when it would not fit."""
    style = name_style(spec)
    px = float(style['font-size'])
    lines = wrap(spec.title, width, px)
    while px > 10 and (height is not None and len(lines) * px * 1.2 > height or any(fonts.text_width(t, spec.font, px, 600) > width for t in lines)):
        px -= 1
        lines = wrap(spec.title, width, px)
    if height is not None and len(lines) > (most := max(1, int(height / (px * 1.2)))):
        lines = [*lines[:most - 1], ' '.join(lines[most - 1:])]
    style['font-size'] = px
    first = cy + px / 3 - (len(lines) - 1) * px * 0.6
    return [{'kind': 'text', 'runs': [{'text': cut(t, width, px, 600), 'x': cx, 'y': first + i * px * 1.2, 'fontKey': spec.font, 'style': dict(style)}]}
            for i, t in enumerate(lines)]


def few(text: str, width: float, px: float, lines: int = 3) -> list[str]:
    """A text in at most ``lines`` lines; the last one tells that there is more."""
    found = wrap(text, width, px)
    return found if len(found) <= lines else [*found[:lines - 1], cut(' '.join(found[lines - 1:]), width, px, 600)]


def fitted(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, *, across: float = 0.0, down: float = 0.0,
           lower: float = 0.0) -> dict[str, Any] | None:
    """The shape of a role from ``graph_view`` with its name made to fit (``across`` by ``down``) when the lines of the name are higher than the shape leaves
    room for;
    None when the shape is right as it is."""
    across, down = across or w - 24, down or h - 12
    lines = wrap(spec.title, w - 24, 15)
    if len(lines) * 18 <= down and max((fonts.text_width(t, 'sans', 15, 600) for t in lines), default=0.0) <= across:
        return None
    found = graph_view.element(record.id, record.role, spec, x, y, w, h)
    if found is None:
        return None
    outline = [p for p in found['primitives'] if p['kind'] != 'text'][:-1]          # without the name and the status dot, which are added again
    return item(record, spec, x, y, w, h, [*outline, *name(spec, w / 2, h / 2 + lower, across, down)])


def name_under(spec: Any, w: float, h: float, width: float = 130.0) -> list[dict[str, Any]]:
    """The name under a small symbol, in at most three lines of ``width``, so that it stays clear of what stands below."""
    style = {**name_style(spec), 'font-size': min(13.0, float(name_style(spec)['font-size']))}
    px = style['font-size']
    return [{'kind': 'text', 'runs': [{'text': t, 'x': w / 2, 'y': h + px * 1.25 * (i + 1), 'fontKey': spec.font, 'style': dict(style)}]} for i,
            t in enumerate(few(spec.title, width, px))]


def ink_of(spec: Any) -> str:
    return spec.border or spec.symbol


def item(record: parse.Record, spec: Any, x: float, y: float, w: float, h: float, prims: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The scene item of an element: its primitives in its own coordinates and the dot of its design status."""
    dot = {'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
           'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1,
                     'sbn-design-status': spec.status}}
    return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y],
            'primitives': [*prims, dot]}


def overlay(target: str, box: Box, prims: Sequence[dict[str, Any]], layer: str = 'content') -> dict[str, Any]:
    """An item in the diagram's own coordinates (what ``finish`` returns)."""
    return {'target': target, 'layer': layer, 'bounds': {'x': box[0], 'y': box[1], 'width': box[2], 'height': box[3]}, 'transform': [1, 0, 0, 1, 0, 0],
            'primitives': list(prims)}
