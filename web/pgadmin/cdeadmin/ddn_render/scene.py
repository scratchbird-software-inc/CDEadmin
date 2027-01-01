##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""From SBN text to a scene, for views of cards.

``build_scene(text)`` reads an SBN document, takes the view's selected elements, resolves each element's role and properties into a card (``card``, ``roles``,
``table``) and places it where the view's appearance records say. The result is a scene that :func:`painter.draw_scene` draws.

What this covers, and what it does not (each gap is reported in the scene's ``diagnostics`` so a caller never mistakes it for a complete rendering):
the roles drawn as cards (shape ``card``, ``activity``, ``note``), tables, notes (plain text), sizes, positions, colours, fonts and the type label switch.
Relations are drawn by :mod:`edges` (planned orthogonal routes, authored and curved routes, end marks, captions, numbered and end labels, crossings). Not yet: roles
drawn by the shape function (``profile`` shapes are drawn as a card), the view frame (SBN's rendering chapters do not
describe it; only its title band is honoured for labels), and a layout for elements that have no position (they are placed in rows, which is not one of SBN's
layouts).
"""

from __future__ import annotations

from pathlib import Path
import dataclasses
import math
from typing import Any, Mapping, Sequence

from .layout import LayoutLink, LayoutNode, Settings, graph_layout
from . import proc_kit_quality, fonts, vision, attachment, chart, chart_geo, data_surfaces, record_table, mindmap, profileshape, rack, card as card_module, chen, edges, eventmodel, fishbone, frame, glyph, groups, painter, parse, railroad, roles, sequence, shapes, symbol, timing
from . import graph_view, hand_style, review_rules
from . import relations as relations_module
from . import selection as selection_module
from .card import CardSpec, card_item, layout
from .table import Column, TableSpec

SELECTION_FAULTS = {
    'SBN-SELECTION-RULE': 'The selection rule of this view is not complete or names a rule that is not there',
    'SBN-SELECTION-KEY': 'The selection rule of this view filters on a property that does not exist',
    'SBN-SELECTION-SEED': 'The selection rule of this view starts from something that is not an element',
    'SBN-SELECTION-ENDS': 'The selection rule of this view does not follow connectors with more than two ends',
    'SBN-SELECTION-LIMIT': 'The selection rule of this view reaches more than 10,000 items',
    'SBN-SELECTION-EMPTY': 'The selection rule of this view matches nothing'}
MARGIN = 0.0               # positions are in diagram coordinates; the frame shifts the content into place
DRAWN_SHAPES = ('card', 'activity', 'note', 'frame')


def _num(value: Any, default: float | None = None) -> float | None:
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    return default


def _path(props: Mapping[str, Any], *keys: str) -> Any:
    """A nested property: ``_path(props, 'size', 'width')`` reads ``size.width``; a dotted key is tried as written first."""
    node: Any = props
    for key in keys:
        if isinstance(node, Mapping) and key in node:
            node = node[key]
        else:
            return None
    return node


def _dotted(props: Mapping[str, Any], dotted: str) -> Any:
    if dotted in props:
        return props[dotted]
    return _path(props, *dotted.split('.'))


def _table(data: Any, table_props: Any) -> TableSpec | None:
    if not isinstance(data, Mapping):
        return None
    columns = [Column(str(c.get('id', '')), str(c.get('label') or ''), _num(c.get('percentage')), c.get('min_chars'), c.get('max_chars'), c.get('max_lines'),
                      str(c.get('alignment') or 'lt'))
               for c in (_path(data, 'columns', 'items') or []) if isinstance(c, Mapping)]
    if not columns:
        return None
    rows = [list((r.get('items') if isinstance(r, Mapping) else r) or []) for r in (_path(data, 'rows', 'items') or [])]
    spec = TableSpec(columns, rows)
    if isinstance(table_props, Mapping):
        spec.header = table_props.get('header', True) is not False
        spec.min_chars = int(table_props.get('min_chars') or 1)
        spec.max_lines = int(table_props.get('max_lines') or spec.max_lines)
    return spec


def _card_spec(record: parse.Record, appearance: Mapping[str, Any], view_props: Mapping[str, Any], reference_root: Path | None) -> CardSpec:
    props = record.props
    title = props.get('title')
    inputs: dict[str, Any] = {'target': record.id}
    for source in (props, appearance):                                           # the view's appearance overrides the element's own
        width, height = _num(_path(source, 'size', 'width')), _num(_path(source, 'size', 'height'))
        if width is not None:
            inputs['width'] = width
        if height is not None:
            inputs['height'] = height
        for key, field_name in (('max_width', 'widest'), ('max_height', 'tallest'), ('min_font', 'min_font')):
            value = _num(_path(source, 'text', key))
            if value is not None:
                inputs[field_name] = value
        if isinstance(_path(source, 'text', 'fit'), str):
            inputs['fit'] = _path(source, 'text', 'fit')
        font_size = _num(_path(source, 'style', 'font_size'))
        if font_size is not None:
            inputs['size'] = font_size
        if isinstance(_path(source, 'style', 'font'), str):
            inputs['font'] = _path(source, 'style', 'font')
        if isinstance(_path(source, 'text', 'color'), str):
            inputs['text_colour'] = _path(source, 'text', 'color')
        if isinstance(_path(source, 'border', 'style'), str):
            inputs['border_style'] = _path(source, 'border', 'style')
    if _path(view_props, 'display', 'kind') == 'none':
        inputs['show_type'] = False
    if isinstance(props.get('status'), str):
        inputs['status'] = props['status']
    description = props.get('description')
    if isinstance(description, str) and description:
        inputs['note'] = description
    spec = roles.card_spec(record.role, str(title) if isinstance(title, str) and title != '' else (record.id if title is None else ''), reference_root, **inputs)
    for source in (props, appearance):
        for path, field_name in ((('symbol', 'color'), 'symbol'), (('background', 'color'), 'fill'), (('border', 'color'), 'border')):
            value = _path(source, *path)
            if isinstance(value, str):
                setattr(spec, field_name, value)
        width = _num(_path(source, 'border', 'width'), None) if _num(_path(source, 'border', 'width')) else _num(_path(source, 'symbol', 'width'))
        if width:
            spec.outline_width = width
    spec.table = _table(props.get('data'), props.get('table'))
    return spec


# What a card's table can show of a field (rendering-tables.md section 1): the heading, and where the value is.
FIELD_COLUMNS = {'field': ('Field', None), 'type': ('Type', ('content', 'datatype')), 'domain': ('Domain', ('content', 'domain')), 'key': ('Key', ('content', 'key')),
                 'comment': ('Comment', ('description',))}


def _field_name(record: parse.Record, depth: int) -> str:
    """The name of a field with its depth and marks."""
    content = record.props.get('content') if isinstance(record.props.get('content'), Mapping) else {}
    nullable = content.get('nullable')
    return ('  ' * depth + ('\u21b3 ' if depth else '') + ('\u26bf ' if content.get('key') else '') + str(record.props.get('title') or record.id)
            + (' ?' if nullable is True else ' !' if nullable is False else ''))


def _member_table(record: parse.Record, elements: Mapping[str, parse.Record], appearance: Mapping[str, Any]) -> TableSpec | None:
    """The table of an element's fields, when it has any. Only the field's name is shown unless the view or the element lists its ``columns``."""
    found: list[tuple[int, parse.Record]] = []

    def walk(owner: parse.Record, depth: int, above: frozenset[str]) -> None:
        for item in _path(owner.props, 'members', 'items') or []:
            member = elements.get(str(item.get('id') if isinstance(item, Mapping) else item))
            if member is not None and member.role == 'field' and member.id not in above:
                found.append((depth, member))
                walk(member, depth + 1, above | {member.id})

    walk(record, 0, frozenset((record.id,)))
    if not found:
        return None
    listed = [c for c in (_path(appearance, 'columns', 'items') or _path(record.props, 'columns', 'items') or []) if isinstance(c, Mapping)]
    chosen = [c for c in listed if c.get('id') in FIELD_COLUMNS] or [{'id': 'field'}]
    columns = [Column(str(c['id']), str(c.get('label') or FIELD_COLUMNS[c['id']][0]), _num(c.get('percentage')), c.get('min_chars'), c.get('max_chars'), c.get('max_lines'),
                      str(c.get('alignment') or 'lt')) for c in chosen]
    rows = [[_field_name(member, depth) if c['id'] == 'field' else _path(member.props, *FIELD_COLUMNS[c['id']][1]) for c in chosen] for depth, member in found]
    return TableSpec(columns, rows)


def _symbol_shape(record: parse.Record, appearance: Mapping[str, Any]) -> str | None:
    for source in (appearance, record.props):
        value = _path(source, 'symbol', 'shape')
        if symbol.is_shape(value):
            return value
    return None


def _symbol(record: parse.Record, appearance: Mapping[str, Any], spec: CardSpec, x: float, y: float, diagnostics: list[dict[str, Any]],
            reference_root: Path | None) -> dict[str, Any] | None:
    """A plain labelled shape (``symbol.mode box``, ``symbol.shape`` or ``symbol.like``), or ``None`` when the element is drawn as a card."""
    def pick(*keys: str) -> Any:
        for source in (appearance, record.props):
            value = _path(source, 'symbol', *keys)
            if value is not None:
                return value
        return None

    mode, shape, like = pick('mode'), pick('shape'), pick('like')
    if mode == 'card' or mode in ('image', 'text'):
        return None
    if not (mode == 'box' or symbol.is_shape(shape) or isinstance(like, str)):
        return None
    sized = {k: _num(_path(source, 'size', k)) for k in ('width', 'height') for source in (record.props, appearance) if _num(_path(source, 'size', k)) is not None}
    width, height = sized.get('width', 120.0), sized.get('height', 60.0)
    fill = pick('fill') if isinstance(pick('fill'), str) else spec.fill
    stroke = pick('color') if isinstance(pick('color'), str) else (spec.border or spec.symbol)
    stroke_width = _num(pick('width'), 1.5) or 1.5
    title = spec.title
    label = pick('label') if isinstance(pick('label'), str) else 'auto'
    gap = _num(pick('label_gap'), 6.0)
    if isinstance(like, str):
        if isinstance(shape, str) and symbol.is_shape(shape):
            diagnostics.append({'code': 'symbol-like-and-shape', 'target': record.id})
        try:
            prims = shapes.draw(like, width, height, fill=pick('fill') if isinstance(pick('fill'), str) else None, stroke=stroke, root=reference_root)
        except shapes.ShapeUnsupported:
            diagnostics.append({'code': 'symbol-like-unknown', 'target': record.id, 'like': like})
            return symbol.box_item(record.id, 'rectangle', title, x, y, width, height, fill=fill, stroke=stroke, stroke_width=stroke_width, label=label, gap=gap or 6.0)
        diagnostics.append({'code': 'symbol-like-label-unspecified', 'target': record.id, 'like': like})
        if title and not any(r.get('kind') == 'text' for r in prims):
            prims.append({'kind': 'text', 'runs': [{'text': title, 'x': width / 2, 'y': height + 18, 'fontKey': 'sans', 'style': {'font-size': 13, 'fill': stroke, 'text-anchor': 'middle'}}]})
        for prim in prims:
            for run in prim.get('runs', []):
                if run['text'] == '' and title:
                    run['text'] = title
        return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
    return symbol.box_item(record.id, shape if symbol.is_shape(shape) else 'rectangle', title, x, y, width, height, fill=fill, stroke=stroke, stroke_width=stroke_width,
                           size=spec.size or 16.0, min_font=_num(_path(appearance, 'text', 'min_font'), 8.0) or 8.0, font=spec.font, label=label, gap=gap if gap is not None else 6.0)


def _core_card_item(target: str, role: str, spec: CardSpec, x: float, y: float, w: float = 248.0, h: float = 72.0) -> dict[str, Any]:
    """A core role in a graph profile: the core card (shape chapter, section 5) in the standard card box, with the status dot at the corner."""
    row = roles.element_role(role, None)
    code = {'application': 'APP', 'service': 'SRV', 'object': 'OBJ', 'record': 'REC', 'entity': 'ENT', 'table': 'TBL', 'term': 'TERM'}.get(role) or (str(row['name']).upper() if row else spec.code)
    prims = glyph.core_card(dataclasses.replace(spec, code=code), 0.0, 0.0, w, h)
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
                  'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}


def _graph_kind(role: str, view: Any) -> str | None:
    """How a graph profile draws a role: ``core`` (a role without a dot), ``activity`` (the table says rounded box) or ``None`` (the usual card)."""
    if str(view.props.get('profile') or view.role) not in TREE_PROFILES:
        return None
    if '.' not in role:
        return 'core'
    row = roles.element_role(role, None)
    if role == 'tree.gate':
        return 'gate'
    if role == 'family.person':
        return 'person'
    if row is None:
        return None
    if row['shape'] == 'activity' or row.get('silhouette') == 'round':
        return 'activity'
    return 'circle' if row.get('silhouette') == 'circle' else None


CIRCLE_SIZES = {'tree.event': 140.0, 'family.union': 110.0}


def _activity_item(target: str, spec: CardSpec, x: float, y: float, w: float = 248.0, h: float = 72.0) -> dict[str, Any]:
    r = 12.0
    f = card_module._fmt
    d = 'M%s,0H%sQ%s,0 %s,%sV%sQ%s,%s %s,%sH%sQ0,%s 0,%sV%sQ0,0 %s,0Z' % (f(r), f(w - r), f(w), f(w), f(r), f(h - r), f(w), f(h), f(w - r), f(h), f(r), f(h), f(h - r), f(r), f(r))
    prims = [{'kind': 'path', 'd': d, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': 1.5}},
             {'kind': 'text', 'runs': [{'text': spec.title, 'x': w / 2, 'y': h / 2 + 5, 'fontKey': 'sans', 'style': {'font-size': 15, 'fill': '#1f2933', 'text-anchor': 'middle', 'font-weight': 600}}]},
             {'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
              'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}}]
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}


def _circle_item(target: str, spec: CardSpec, x: float, y: float, size: float) -> dict[str, Any]:
    lines = glyph._wrap(spec.title, size - 20, 15)
    prims: list[dict[str, Any]] = [{'kind': 'ellipse', 'bounds': {'x': 0.0, 'y': 0.0, 'width': size, 'height': size}, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': 1.5}}]
    runs = [{'text': t, 'x': size / 2, 'y': size / 2 + 5 + (i - (len(lines) - 1) / 2) * 18, 'fontKey': 'sans',
             'style': {'font-size': 15, 'fill': '#1f2933', 'text-anchor': 'middle', 'font-weight': 600}} for i, t in enumerate(lines)]
    prims += [{'kind': 'text', 'runs': [r]} for r in runs[:1]] if len(runs) == 1 else [{'kind': 'text', 'runs': runs}]
    prims.append({'kind': 'ellipse', 'bounds': {'x': size - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
                  'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}})
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': size, 'height': size}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}


def _dates(record: parse.Record) -> str | None:
    """The ``birth \u2013 death`` compartment of a family person (``?`` for a missing birth, nothing for a missing death), or ``None`` without either."""
    block = record.props.get('metadata') if isinstance(record.props.get('metadata'), Mapping) else {}
    birth, death = block.get('x_birth'), block.get('x_death')
    if birth in (None, '') and death in (None, ''):
        return None
    return '%s \u2013 %s' % ('?' if birth in (None, '') else birth, '' if death in (None, '') else death)


def _person_item(record: parse.Record, spec: CardSpec, x: float, y: float, w: float = 248.0) -> dict[str, Any]:
    dates = _dates(record)
    if dates is None:
        return _activity_item(record.id, spec, x, y)
    h = 99.0
    item = _activity_item(record.id, spec, x, y, w, h)
    stroke = spec.border or spec.symbol
    prims = item['primitives']
    title = prims[1]
    title['runs'][0]['y'] = 27.0
    prims.insert(1, {'kind': 'text', 'runs': [{'text': '', 'x': w / 2, 'y': h / 2 + 5, 'fontKey': 'sans', 'style': {'font-size': 15, 'fill': '#1f2933', 'text-anchor': 'middle', 'font-weight': 600}}]})
    prims.insert(3, {'kind': 'path', 'd': 'M0,40L%s,40' % card_module._fmt(w), 'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': 0.8}})
    prims.insert(4, {'kind': 'text', 'runs': [{'text': dates, 'x': 10.0, 'y': 62.0, 'fontKey': 'sans', 'style': {'font-size': 13, 'fill': '#1f2933'}}]})
    return item


def _gate_item(record: parse.Record, spec: CardSpec, x: float, y: float, w: float = 248.0, h: float = 72.0) -> dict[str, Any]:
    """A fault tree gate: an AND dome or an OR shield by ``x_gate.type``, its type in the middle and the title under it."""
    f = card_module._fmt
    block = _path(record.props, 'metadata', 'x_gate')
    kind = str(block.get('type') if isinstance(block, Mapping) and block.get('type') else 'and')
    if kind == 'and':
        d = 'M0,%sV%sC0,%s %s,%s %s,%sV%sZ' % (f(h), f(h * .45), f(-h * .15), f(w), f(-h * .15), f(w), f(h * .45), f(h))
    else:
        d = 'M0,%sQ%s,%s %s,%sQ%s,%s %s,0Q0,%s 0,%sZ' % (f(h), f(w / 2), f(h * .65), f(w), f(h), f(w), f(h * .25), f(w / 2), f(h * .25), f(h))
    stroke = spec.border or spec.symbol
    label = lambda text, ty, size: {'kind': 'text', 'runs': [{'text': text, 'x': w / 2, 'y': ty, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': '#1f2933', 'text-anchor': 'middle'}}]}
    prims = [{'kind': 'path', 'd': d, 'paint': {'fill': spec.fill, 'stroke': stroke, 'stroke-width': 1.5}}, label(kind.upper(), h / 2 + 6, 12), label(spec.title, h + 18, 13),
             {'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
              'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}}]
    return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}


SQUARE_CARDS = ('uml.class', 'petri.place', 'petri.transition')


def _square_outline(item: dict[str, Any], role: str) -> dict[str, Any]:
    """A card whose role silhouette is a rectangle keeps its card contents with square corners (class: a rectangle primitive; the others a zero-radius path)."""
    b = item['bounds']
    first = item['primitives'][0]
    if role == 'uml.class':
        item['primitives'][0] = {'kind': 'rect', 'bounds': {'x': 0.0, 'y': 0.0, 'width': b['width'], 'height': b['height']}, 'paint': first['paint']}
        item['primitives'].insert(1, profileshape._empty(b['width'] / 2, b['height'] / 2 + 5))
    else:
        item['primitives'][0] = {**first, 'd': card_module._outline(0, 0, b['width'], b['height'], 0.0)}
    return item


def _shape_size(record: Any, appearance: Mapping[str, Any], spec: CardSpec, usual: tuple[float, float] | None = None) -> tuple[float, float]:
    """The author's size for the element, else the usual one of its role."""
    given = [next((_num(_path(src, 'size', k)) for src in (appearance, record.props) if _num(_path(src, 'size', k)) is not None), None) for k in ('width', 'height')]
    usual = usual or graph_view.size(record.role, len(graph_view.wrap(spec.title, 224.0)))
    return float(given[0] or usual[0]), float(given[1] or usual[1])


TREE_PROFILES = ('org.tree@1', 'wbs.tree@1', 'family.tree@1', 'fault.tree@1', 'event.tree@1')


def _layout_settings(props: Mapping[str, Any], profile: str = '') -> Settings:
    block = _path(props, 'layout') if isinstance(_path(props, 'layout'), Mapping) else {}
    def num(key: str, default: float) -> float:
        v = _num(block.get(key))
        return default if v is None else float(v)
    hubs = [i.get('id') if isinstance(i, Mapping) else i for i in (_path(block, 'hubs', 'items') or [])]
    tree = (profile or str(props.get('profile') or '')) in TREE_PROFILES
    profile = profile or str(props.get('profile') or '')
    mind = profile in mindmap.PROFILES
    shaped = graph_view.is_shaped(profile)
    algorithm = str(block.get('algorithm') or ('tree' if tree else 'mindmap' if mind else (graph_view.default(profile, 'layout.algorithm') or 'auto') if shaped else 'grid'))
    if shaped and algorithm == 'auto':
        algorithm = 'layered'
    if mind and algorithm == 'auto':
        algorithm = 'mindmap'
    if tree and algorithm == 'auto':
        algorithm = 'tree'
    direction = block.get('direction') if isinstance(block.get('direction'), str) else ('down' if tree else graph_view.default(profile, 'layout.direction') if shaped else None)
    return Settings(algorithm=algorithm, gap=num('gap', 64.0), row_gap=num('row_gap', 64.0), columns=int(num('columns', 1 if profile in rack.PROFILES else 3)),
                    direction=direction, root=block.get('root') if isinstance(block.get('root'), str) else None,
                    hubs=[h for h in hubs if isinstance(h, str)], compound=bool(block.get('compound')), group_gap=num('group_gap', 100.0),
                    group_by=block.get('group_by') if isinstance(block.get('group_by'), str) else None, mindmap_profile=mind and algorithm == 'mindmap')


def _group_of(record: Any, appearance: Mapping[str, Any], group_by: str | None = None) -> str | None:
    if group_by:
        value = record.role if group_by == 'role' else (appearance.get(group_by) or record.props.get(group_by))
        return str(value) if value is not None else None
    value = record.props.get('group') or appearance.get('group')
    return value if isinstance(value, str) else None


def _side(record: Any) -> str | None:
    value = record.props.get('side')
    return value if isinstance(value, str) else None


def _sequence_scene(document: Mapping[str, Any], view: parse.Record, chosen: Sequence[parse.Record], relation_records: Sequence[parse.Record],
                    appearance: Mapping[str, Any], diagnostics: list[dict[str, Any]], reference_root: Path | None, selected: Sequence[Any]) -> dict[str, Any]:
    order = {i: n for n, i in enumerate(selected)}
    messages = sorted(relation_records, key=lambda r: order.get(r.id, len(order)))

    def card_for(record: parse.Record, x: float, y: float) -> dict[str, Any]:
        spec = _card_spec(record, appearance.get(record.id, {}), view.props, reference_root)
        if '.' in record.role:
            diagnostics.append({'code': 'glyph-drawn-as-card', 'target': record.id, 'role': record.role})
        return {'primitives': glyph.core_card(spec, x, y, 180.0, 60.0)}

    if str(view.props.get('profile') or view.role) in timing.PROFILES:
        stroke = {r.id: (_card_spec(r, appearance.get(r.id, {}), view.props, reference_root).border or _card_spec(r, appearance.get(r.id, {}), view.props, reference_root).symbol)
                  for r in chosen}
        items = timing.build(chosen, messages, stroke, diagnostics)
    else:
        items = sequence.build(chosen, messages, card_for, diagnostics)
    diagnostics.append({'code': 'view-frame-inferred'})
    paper = _path(view.props, 'background', 'color')
    framed, bounds = frame.finish(items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role or 'sbn@1'),
                                  version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff')
    scene: dict[str, Any] = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
    if isinstance(paper, str):
        scene['paper'] = paper
    return scene


def _child_projector(text: str, view: parse.Record, reference_root: Path | None, inclusion_path: tuple[str, ...], depth: int):
    """The callback a composed panel uses to draw its child view (the reference's ``projectChild``): the child is projected on its own, with its frame, then moved to
    the destination and clipped to it. One child level, and a view never includes a view that already includes it."""
    path = (*inclusion_path, view.id)

    def project(child: parse.Record, destination: Mapping[str, float]) -> dict[str, Any]:
        if child.id in path or depth >= 1:
            return {'entries': [], 'bounds': dict(destination), 'unavailable': ['panel-inclusion:' + child.id],
                    'diagnostics': [{'code': 'panel-inclusion-depth', 'severity': 'error', 'message': 'Composed panels permit one child-view level without cycles.',
                                     'target': child.id}]}
        projected = build_scene(text, child.id, reference_root=reference_root, _inclusion_path=path, _panel_depth=depth + 1)
        items = projected['items']
        left = min((i['bounds']['x'] for i in items), default=0.0)
        top = min((i['bounds']['y'] for i in items), default=0.0)
        right = max((i['bounds']['x'] + i['bounds']['width'] for i in items), default=0.0)
        bottom = max((i['bounds']['y'] + i['bounds']['height'] for i in items), default=0.0)
        tx, ty = destination['x'] - left, destination['y'] - top
        area = {'x': destination['x'], 'y': destination['y'], 'width': right - left, 'height': bottom - top}
        entries = []
        for item in items:
            moved = frame._shift(item, tx, ty)
            clip = moved.get('clip')
            if clip:                                                                 # the intersection of the item's own clip and the child's area
                x0, y0 = max(clip['x'], area['x']), max(clip['y'], area['y'])
                x1, y1 = min(clip['x'] + clip['width'], area['x'] + area['width']), min(clip['y'] + clip['height'], area['y'] + area['height'])
                moved['clip'] = {'x': x0, 'y': y0, 'width': max(0.0, x1 - x0), 'height': max(0.0, y1 - y0)}
            else:
                moved['clip'] = dict(area)
            entries.append(moved)
        reported = [d for d in projected['diagnostics'] if d.get('message')]
        diagnostics = [{'severity': 'error', **d} for d in reported]
        return {'entries': entries, 'bounds': area, 'diagnostics': diagnostics,
                'unavailable': ['%s:%s' % (d['code'], d.get('target', 'view')) for d in diagnostics if d['severity'] == 'error']}
    return project


# The diagram types SBN added from 2026-12-12 that no ScratchBird Studio tool draws yet (the Project Manager and Design & Planning modules have no specification): a view of one
# of them is refused with a message rather than drawn as cards, which would be a wrong picture.
NOT_DRAWN: frozenset[str] = frozenset()


# The process and Agile diagram types, each drawn by its own module with ``build(view, document, diagnostics) -> (items, size) | None`` (``size`` is the fixed size of the
# view, or None to take the extent of the items as the graph diagrams do). A profile whose module does not exist yet is refused (NOT_DRAWN).
PROCESS_MODULES = {
    # Types without reference drawings, written from their rules documents.
    'quadrant.chart@1': 'proc_quadrant_chart', 'cynefin.domains@1': 'proc_cynefin_domains', 'packet.layout@1': 'proc_packet_layout', 'block.grid@1': 'proc_block_grid',
    'git.history@1': 'proc_git_history', 'wireframe.ui@1': 'proc_wireframe', 'wireframe.ui@2': 'proc_wireframe', 'wireframe.flow@1': 'proc_wireframe',
    'dimensional.star@1': 'proc_dimensional_star',
    'kanban.board@1': 'proc_kanban', 'flow.metrics@1': 'proc_flow', 'resource.load@1': 'proc_load', 'lineage.dataset@1': 'proc_lineage',
    'incident.timeline@1': 'proc_incident', 'sipoc.table@1': 'proc_sipoc', 'pdca.cycle@1': 'proc_pdca', 'dmaic.project@1': 'proc_dmaic', 'eightd.report@1': 'proc_eightd',
    'whys.tree@1': 'proc_whys', 'a3.sheet@1': 'proc_a3', 'force.field@1': 'proc_force', 'irel.diagram@1': 'proc_irel', 'pdpc.chart@1': 'proc_pdpc',
    'backlog.list@1': 'proc_backlog', 'daily.board@1': 'proc_daily', 'review.sheet@1': 'proc_review', 'retro.board@1': 'proc_retro', 'dod.sheet@1': 'proc_dod',
    'burndown.chart@1': 'proc_burndown', 'okr.tree@1': 'proc_okr',
    'smap.map@1': 'proc_smap', 'scen.board@1': 'proc_scen',
    'dd.diamond@1': 'proc_dd', 'ost.tree@1': 'proc_ost', 'impact.map@1': 'proc_impact', 'exp.record@1': 'proc_exp',
    # SBN revision 588b47742 (2026-12-20): eleven more; each module is written to the conformance cases 1072 to 1326 and is refused (NOT_DRAWN) until it exists.
    'brain.record@1': 'proc_brain', 'affinity.record@1': 'proc_affinity', 'ngt.record@1': 'proc_ngt', 'mvote.record@1': 'proc_mvote', 'ooo.record@1': 'proc_ooo',
    'check.sheet@1': 'proc_check', 'spc.chart@1': 'proc_spc', 'qfd.house@1': 'proc_qfd', 'kano.model@1': 'proc_kano', 'spag.diagram@1': 'proc_spag',
    'qplan.sheet@1': 'proc_qplan',
    # SBN revision 2c1554e6d (2026-12-21): the architecture decision log, cases 1327 to 1351.
    'adr.log@1': 'proc_adr',
    # SBN revision 2c1554e6d: the threat model, cases 1352 to 1383.
    'tm.model@1': 'proc_tm',
    # SBN revision 2c1554e6d: the control-to-evidence map, cases 1437 to 1460.
    'cte.map@1': 'proc_cte',
    # SBN revision 2c1554e6d: the AI risk assessment record, cases 1411 to 1436.
    'air.risk@1': 'proc_air',
    # SBN revision 2c1554e6d: the risk response plan, cases 1461 to 1488.
    'rrp.plan@1': 'proc_rrp',
    # SBN revision 2c1554e6d: the cybersecurity current and target profile, cases 1384 to 1410.
    'csf.profile@1': 'proc_csf',
    # SBN revision eaa8f8930: the change record log, cases 1570 to 1597.
    'chg.log@1': 'proc_chg',
    # SBN revision eaa8f8930: the monitoring snapshot, cases 1539 to 1569.
    'mon.board@1': 'proc_mon',
    # SBN revision eaa8f8930: the postmortem record, cases 1489 to 1513.
    'pm.record@1': 'proc_pm',
    # SBN revision eaa8f8930: the service request record, cases 1514 to 1538.
    'req.board@1': 'proc_req',
    # SBN revision cf2f2c8b7: the service-level review, cases 1598 to 1623.
    'slr.review@1': 'proc_slr',
    # SBN revision 6d7d3b87c and the eight left from earlier ones: one module each, named after the type.
    'attribution.record@1': 'proc_attribution_record',
    'bim.issues@1': 'proc_bim_issues',
    'bim.requirements@1': 'proc_bim_requirements',
    'calendar.events@1': 'proc_calendar_events',
    'capability.plan@1': 'proc_capability_plan',
    'causal.loop@1': 'proc_causal_loop',
    'circular.returns@1': 'proc_circular_returns',
    'cohort.retention@1': 'proc_cohort_retention',
    'decision.history@1': 'proc_decision_history',
    'doc.explain@1': 'proc_doc_explain',
    'doc.howto@1': 'proc_doc_howto',
    'doc.publish@1': 'proc_doc_publish',
    'doc.reference@1': 'proc_doc_reference',
    'doc.topicmap@1': 'proc_doc_topicmap',
    'doc.tutorial@1': 'proc_doc_tutorial',
    'emissions.inventory@1': 'proc_emissions_inventory',
    'olap.cube@1': 'proc_olap_cube',
    'org.change@1': 'proc_org_change',
    'process.conformance@1': 'proc_process_conformance',
    'process.discovery@1': 'proc_process_discovery',
    'process.performance@1': 'proc_process_performance',
    'procurement.flow@1': 'proc_procurement_flow',
    'production.flow@1': 'proc_production_flow',
    'role.resp@1': 'proc_role_resp',
    'scenario.calc@1': 'proc_scenario_calc',
    'scor.map@1': 'proc_scor_map',
    'stakeholder.map@1': 'proc_stakeholder_map',
    'stock.flow@1': 'proc_stock_flow',
    'wardley.map@1': 'proc_wardley_map',
    'sup.record@1': 'proc_sup_record',
    'val.plan@1': 'proc_val_plan',
    'prov.record@1': 'proc_prov_record',
    'rbac.record@1': 'proc_rbac_record',
    'term.glossary@1': 'proc_term_glossary',
    'runlin.record@1': 'proc_runlin_record',
    'chebotko.conceptual@1': 'proc_chebotko_conceptual',
    'chebotko.logical@1': 'proc_chebotko_logical'}


def _with_cards(items: list[dict[str, Any]], cards: Mapping[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Each note item keeps its box and takes the drawing of its card (``proc_kit_quality.note_cards``)."""
    return [{**i, 'primitives': cards[i['target']]['primitives']} if i['target'] in cards and i['layer'] == 'content' else i for i in items]


def process_profile(profile: str):
    """The module that draws a process or Agile diagram type, or None while there is none."""
    name = PROCESS_MODULES.get(profile)
    if name is None:
        return None
    import importlib
    try:
        return importlib.import_module('.' + name, __package__)
    except ModuleNotFoundError as error:
        if error.name and error.name.endswith(name):
            return None
        raise


def _title_wide(size: tuple[float, float], title: str) -> tuple[float, float]:
    """The view is at least as wide as its title (24 high) and 40 (project-core.ts: the width of a view that has not a fixed size)."""
    return (max(size[0], fonts.text_width(title, 'sans', 24, 400) + 40) if title else size[0], size[1])


def _view_target(scene: dict[str, Any], view_id: str) -> dict[str, Any]:
    """The items of the view itself (its frame, its surface) are targeted at the view's own id, as the reference does; ``view`` is the name the drawing code uses."""
    if view_id != 'view':
        for item in scene['items']:
            if item.get('target') == 'view':
                item['target'] = view_id
            if item.get('contributors') == ['view']:
                item['contributors'] = [view_id]
    return scene


def apply_review(diagnostics: Sequence[dict[str, Any]], review: bool) -> None:
    """A diagnostic marked ``incomplete`` says something is only missing (a value, a prompt, a baseline): a warning while the file is a draft or in progress and an
    error when it is in review (``completeProfileDiagnostics(..., review)`` in the reference). A wrong value is an error either way and carries no mark."""
    for d in diagnostics:
        if d.get('incomplete'):
            d['severity'] = 'error' if review else 'warning'


def build_scene(text: str, view_id: str | None = None, *, reference_root: Path | None = None, _inclusion_path: Sequence[str] = (), _panel_depth: int = 0,
                geography: Mapping[str, Any] | None = None, review: bool = False) -> dict[str, Any]:
    """The scene of a view. ``review`` is True when the document is being reviewed (the status In-review or a check before it): the diagnostics marked ``incomplete``
    are then errors instead of warnings (:func:`apply_review`)."""
    with parse.remembered():
        return _finished_scene(text, view_id, reference_root, _inclusion_path, _panel_depth, geography, review)


def _finished_scene(text: str, view_id: str | None, reference_root: Path | None, _inclusion_path: Sequence[str], _panel_depth: int,
                    geography: Mapping[str, Any] | None, review: bool) -> dict[str, Any]:
    scene = _build_scene(text, view_id, reference_root=reference_root, _inclusion_path=_inclusion_path, _panel_depth=_panel_depth, geography=geography)
    apply_review(scene.get('diagnostics') or (), review)
    review_rules.apply(scene, text, review)                                    # the structural rules that depend on the review flag (semantic.ts completeProfileDiagnostics)
    scene = _view_target(scene, scene['view'])
    records = parse.read_document(text)['records']
    own = next((r for r in records if r.kind == 'view' and r.id == scene['view']), None)
    theme = _path(own.props, 'style', 'theme') if own is not None else None
    if vision.theme_info(theme):                                               # a dark or high-contrast theme repaints the drawing (vision-aids.ts)
        scene['items'] = vision.apply(scene['items'], theme, own.props)
    if own is not None:                                                        # the hand-drawn look, once, on the finished drawing (rendering-handdrawn.md)
        view_look = hand_style.own_look(own.props)
        looks = {r.id: look for r in records if r.kind in ('element', 'relation') and (look := hand_style.own_look(r.props))}
        for use in own.uses:
            if look := hand_style.own_look(use['props']):
                looks[use['target']] = {**looks.get(use['target'], {}), **look}
        if _panel_depth:
            scene['items'] = hand_style.mark(scene['items'], view_look, looks)
        elif view_look or looks or any('look' in item for item in scene['items']):
            scene['items'] = hand_style.apply(scene['items'], view_look, looks)
    return scene


def _build_scene(text: str, view_id: str | None = None, *, reference_root: Path | None = None, _inclusion_path: Sequence[str] = (), _panel_depth: int = 0,
                geography: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """The scene of a view of cards. ``diagnostics`` lists what was left out or approximated. The underscore parameters belong to a composed panel's child view
    (:func:`_child_projector`): the views that include it and how deep it lies."""
    document = parse.read_document(text)
    views = [r for r in document['records'] if r.kind == 'view']
    if not views:
        raise parse.DDNParseError('the document has no view')
    view = next((v for v in views if v.id == view_id), views[0]) if view_id else views[0]
    whole, (view, unselected) = view, selection_module.explicit(view, document['records'])
    document = {**document, 'records': [view if r is whole else r for r in document['records']]}
    views = [r for r in document['records'] if r.kind == 'view']
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    selected = [i.get('id') for i in (_path(view.props, 'selection', 'include', 'items') or []) if isinstance(i, Mapping)]
    # a view that lists nothing shows everything; one whose list is written empty (a new diagram) shows nothing
    listed = isinstance(_path(view.props, 'selection', 'include'), Mapping)
    chosen = [elements[i] for i in selected if i in elements] if listed else list(elements.values())
    appearance = {u['target']: u['props'] for u in view.uses}
    diagnostics: list[dict[str, Any]] = [{'message': SELECTION_FAULTS.get(d['code'], 'The selection rule of this view is not right'), **d} for d in unselected]
    wanted = set(selected)
    relation_records = [r for r in document['records'] if r.kind == 'relation' and (not listed or r.id in wanted)]
    diagnostics.append({'code': 'view-frame-inferred'})
    items: list[dict[str, Any]] = []
    data_records = {r.id: r for r in document['records'] if r.kind == 'data'}
    process = process_profile(str(view.props.get('profile') or view.role))
    if process is not None:                                                  # the process and Agile diagrams: one module each (``proc_*.py``), see PROCESS_MODULES
        drawn = process.build(view, document, diagnostics)
        if drawn is not None:
            items, size = drawn
            paper = _path(view.props, 'background', 'color')
            title = str(view.props.get('title') or '')
            framed, bounds = frame.finish(items, title=title, profile=str(view.props.get('profile') or view.role), version=document['version'] or 'sbnd_v1.00',
                                          paper=paper if isinstance(paper, str) else '#ffffff', fixed=None if size is None else _title_wide(size, title))
            scene = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
            if getattr(process, 'MOVABLE', False):                            # the module places its elements where ``position`` says, so a person can move them
                scene['origins'] = {i['target']: (i['bounds']['x'], i['bounds']['y']) for i in reversed(items) if i.get('target') in elements}
            if isinstance(paper, str):
                scene['paper'] = paper
            return scene
    if str(view.props.get('profile') or view.role) in NOT_DRAWN:
        profile = str(view.props.get('profile') or view.role)
        message = 'The %s diagram is not drawn by this version; no ScratchBird Studio tool uses it yet.' % profile
        diagnostics.append({'code': 'SBN-PROFILE-NOT-DRAWN', 'severity': 'error', 'message': message, 'target': view.id})
        text = {'kind': 'text', 'runs': [{'text': message, 'x': 40.0, 'y': 82.0, 'fontKey': 'sans', 'style': {'font-size': 12, 'fill': '#1f2933'}}]}
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish([{'target': view.id, 'layer': 'content', 'bounds': {'x': 32.0, 'y': 58.0, 'width': 896.0, 'height': 40.0}, 'transform': [1, 0, 0, 1, 0, 0],
                                        'primitives': [text]}], title=str(view.props.get('title') or ''), profile=profile, version=document['version'] or 'sbnd_v1.00',
                                      paper=paper if isinstance(paper, str) else '#ffffff', fixed=_title_wide((960.0, 160.0), str(view.props.get('title') or '')))
        return {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
    if str(view.props.get('profile') or view.role) == 'table.records@1':
        table_items, table_size = record_table.build(view.props, view.id, list(document['records']), diagnostics)
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(table_items, title=str(view.props.get('title') or ''), profile='table.records@1',
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff',
                                      fixed=_title_wide(table_size, str(view.props.get('title') or '')))
        scene = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
        if isinstance(paper, str):
            scene['paper'] = paper
        return scene
    if str(view.props.get('profile') or view.role).startswith('chart.'):
        chart_items, chart_size = chart.build(view.props, {**data_records, **elements}, diagnostics)
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(chart_items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff', fixed=chart_size)
        scene = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
        if isinstance(paper, str):
            scene['paper'] = paper
        return scene
    if chart_geo.is_geo(str(view.props.get('profile') or view.role)):
        geo_items, geo_size = chart_geo.build({**view.props, 'profile': str(view.props.get('profile') or view.role)}, {**data_records, **elements}, diagnostics, geography)
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(geo_items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff', fixed=geo_size)
        scene = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
        if isinstance(paper, str):
            scene['paper'] = paper
        return scene
    if data_surfaces.is_surface(str(view.props.get('profile') or view.role)):
        surface_items, surface_size = data_surfaces.draw(str(view.props.get('profile') or view.role), view.props, {**data_records, **elements},
                                                         {r.id: r for r in document['records'] if r.kind == 'relation'}, diagnostics,
                                                         {r.id: r for r in views},
                                                         _child_projector(text, view, reference_root, tuple(_inclusion_path), _panel_depth),
                                                         {r.id: r for r in document['records'] if r.kind == 'selection'})
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(surface_items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff',
                                      fixed=_title_wide(surface_size, str(view.props.get('title') or '')))
        scene = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
        if isinstance(paper, str):
            scene['paper'] = paper
        return scene
    if str(view.props.get('profile') or view.role) in chen.PROFILES:
        every = {r.id: r for r in document['records'] if r.kind == 'element'}
        def entity_style(record: parse.Record) -> dict[str, Any]:
            spec = _card_spec(record, appearance.get(record.id, {}), view.props, reference_root)
            return {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'status': spec.status, 'status_fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER)}
        layout_block = _path(view.props, 'layout') if isinstance(_path(view.props, 'layout'), Mapping) else {}
        items = chen.build(chosen, relation_records, every, layout_block, entity_style, diagnostics)
        left = min((i['bounds']['x'] for i in items), default=32.0)
        if left < 32.0:
            items = [frame._shift(i, 32.0 - left, 0.0) for i in items]
        diagnostics.append({'code': 'view-frame-inferred'})
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role or 'sbn@1'),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff')
        return {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', ''), **({'paper': paper} if isinstance(paper, str) else {})}
    if str(view.props.get('profile') or view.role) in eventmodel.PROFILES:
        plan = eventmodel.plan(chosen, relation_records)
        specs = {r.id: _card_spec(r, appearance.get(r.id, {}), view.props, reference_root) for r in plan['items']}
        cards = proc_kit_quality.note_cards(view, chosen, appearance)
        heights = {r.id: cards[r.id]['bounds']['height'] for r in plan['notes'] if r.id in cards}
        placed_items = [eventmodel.element_item(r, plan['boxes'][r.id], specs[r.id].fill, specs[r.id].border or specs[r.id].symbol) for r in plan['items']]
        nodes_ = [edges.Node(r.id, r.role, plan['boxes'][r.id]) for r in plan['items']]
        by_id = {r.id: r for r in relation_records}
        rels = []
        for rid in plan['order']:
            rec = by_id[rid]
            route = plan['routes'][rid]
            via = {'items': [{'x': x, 'y': y} for x, y in route['via']]}
            app = {**appearance.get(rid, {}), 'route': {**(_path(appearance.get(rid, {}), 'route') or {}), 'via': via}}
            rels.append(edges.Relation(rec.id, rec.role, rec.endpoints[0], rec.endpoints[1], rec.props, app, ends=route['ends']))
        drawn, notes_ = edges.draw_relations(nodes_, rels, profile='event.model@1', view=view.props, page='#ffffff', root=reference_root)
        diagnostics.extend(notes_)
        owner = plan['items'][0].id if plan['items'] else 'view'
        em_items = [eventmodel.backdrop(plan, owner), *drawn, *placed_items, *_with_cards(eventmodel.note_items(plan, heights), cards)]
        diagnostics.append({'code': 'view-frame-inferred'})
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(em_items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role or 'sbn@1'),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff')
        return {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', ''), **({'paper': paper} if isinstance(paper, str) else {})}
    if str(view.props.get('profile') or view.role) in fishbone.PROFILES:
        spec = next((_card_spec(r, appearance.get(r.id, {}), view.props, reference_root) for r in chosen if r.role == 'quality.effect'), None)
        table = relations_module.relation_role('quality.cause', reference_root)
        def bone_colour(edge: parse.Record) -> str:
            value = _path(edge.props, 'stroke', 'color')
            return value if isinstance(value, str) else str((table or {}).get('colour') or '#334155')
        bones = fishbone.build(chosen, relation_records, appearance, {'fill': spec.fill, 'stroke': spec.border or spec.symbol} if spec else {}, bone_colour, diagnostics,
                               captions=_path(view.props, 'label', 'visible') is True, page=str(_path(view.props, 'background', 'color') or '#fff'))
        if bones is not None:
            diagnostics.append({'code': 'view-frame-inferred'})
            paper = _path(view.props, 'background', 'color')
            framed, bounds = frame.finish(bones, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role or 'sbn@1'),
                                          version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff')
            return {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', ''), **({'paper': paper} if isinstance(paper, str) else {})}
    if str(view.props.get('profile') or view.role) in railroad.PROFILES:
        rules = [r for r in chosen if r.role == 'rr.rule']
        notes = [r for r in chosen if r.role != 'rr.rule']
        cards = proc_kit_quality.note_cards(view, chosen, appearance)
        heights = {r.id: cards[r.id]['bounds']['height'] for r in notes if r.id in cards}
        items = _with_cards(railroad.build(rules, notes, heights), cards)
        diagnostics.append({'code': 'view-frame-inferred'})
        paper = _path(view.props, 'background', 'color')
        framed, bounds = frame.finish(items, title=str(view.props.get('title') or ''), profile=str(view.props.get('profile') or view.role or 'sbn@1'),
                                      version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff')
        return {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', ''), **({'paper': paper} if isinstance(paper, str) else {})}
    if str(view.props.get('profile') or view.role) in sequence.PROFILES + timing.PROFILES:
        return _sequence_scene(document, view, chosen, relation_records, appearance, diagnostics, reference_root, selected)
    profile_id = str(view.props.get('profile') or view.role)
    rack_mode = profile_id in rack.PROFILES
    nodes: list[edges.Node] = []
    pinned_devices: dict[str, tuple[float, float, float, float]] = {}
    specs = {record.id: _card_spec(record, appearance.get(record.id, {}), view.props, reference_root) for record in chosen}
    fish_graph = str(view.props.get('profile') or view.role) in fishbone.PROFILES          # a fishbone without an effect is laid out as an ordinary graph (rendering-fishbone.md section 2)
    if fish_graph:
        for record in chosen:
            if record.role in fishbone.ROLES:
                specs[record.id] = dataclasses.replace(specs[record.id], native=False, show_type=False, role_label=record.role, icon=())
    for record in chosen:
        if specs[record.id].table is None:
            specs[record.id].table = _member_table(record, elements, appearance.get(record.id, {}))
    # the elements drawn in the shape of their role: all of a graph type's, but for the ones that list fields, which are cards with a table
    details = graph_view.module(profile_id)
    if hasattr(details, 'plan') and graph_view.is_shaped(profile_id):
        appearance = details.plan(chosen, relation_records, appearance, view, document, diagnostics)
    shaped = {r.id: _shape_size(r, appearance.get(r.id, {}), specs[r.id], getattr(details, 'size', None) and details.size(r, specs[r.id], view))
              for r in chosen if hasattr(details, 'element') or (specs[r.id].table is None and '.' in r.role)} if graph_view.is_shaped(profile_id) else {}
    placed: dict[str, tuple[float, float]] = {}
    free: list[Any] = []
    for record in chosen:
        position = _path(appearance.get(record.id, {}), 'position')
        if isinstance(position, Mapping) and _num(position.get('x')) is not None and _num(position.get('y')) is not None:
            placed[record.id] = (float(position['x']), float(position['y']))
        else:
            free.append(record)
    if free:
        settings = _layout_settings(view.props, str(view.props.get('profile') or view.role))
        graph_profile = str(view.props.get('profile') or view.role) in TREE_PROFILES
        sizes = {r.id: ({'width': 248.0, 'height': 99.0 if _dates(r) is not None else 72.0} if graph_profile and r.role == 'family.person' else {'width': CIRCLE_SIZES.get(r.role, 110.0), 'height': CIRCLE_SIZES.get(r.role, 110.0)} if graph_profile and _graph_kind(r.role, view) == 'circle'
                  else {'width': 248.0, 'height': 72.0} if graph_profile and _graph_kind(r.role, view) else layout(specs[r.id])) for r in chosen}
        for r in chosen:
            if r.id in shaped:
                sizes[r.id] = {'width': shaped[r.id][0], 'height': shaped[r.id][1]}
            if rack_mode and r.role == 'network.rack':
                sizes[r.id] = {'width': rack.RACK_WIDTH, 'height': rack.RACK_HEIGHT}
        lnodes = [LayoutNode(r.id, (placed[r.id][0], placed[r.id][1], sizes[r.id]['width'], sizes[r.id]['height']) if r.id in placed
                             else (0.0, 0.0, sizes[r.id]['width'], sizes[r.id]['height']), pinned=r.id in placed,
                             group=_group_of(r, appearance.get(r.id, {}), settings.group_by)) for r in chosen]
        mind = str(view.props.get('profile') or view.role) in mindmap.PROFILES
        topic_ids = {r.id for r in chosen if r.role in mindmap.TOPIC_ROLES or r.role in ('', 'element')}

        def authored(rel: Any) -> str | None:
            value = _path(appearance.get(rel.id, {}), 'route', 'source_side')
            return {'west': 'left', 'east': 'right'}.get(str(value)) or _side(rel)
        links = [LayoutLink(rel.endpoints[0], rel.endpoints[1], authored(rel)) for rel in relation_records
                 if len(rel.endpoints) >= 2 and (not mind or (rel.endpoints[0] in topic_ids and rel.endpoints[1] in topic_ids))]
        result = graph_layout(lnodes, links, settings)
        widest = max((sizes[r.id]['width'] for r in chosen), default=0.0)
        for r in free:
            placed[r.id] = (result[r.id][0] + ((widest - sizes[r.id]['width']) / 2 if rack_mode else 0.0), result[r.id][1])
        diagnostics.append({'code': 'layout-computed', 'algorithm': settings.algorithm})
    if rack_mode:
        by_id = {r.id: r for r in chosen}
        for r in chosen:
            unit = rack.unit_of(r.props)
            if unit is None or r.role in ('network.rack', 'network.bus'):
                continue
            home = None
            for g in (_path(view.props, 'regions', 'items') or []):
                if isinstance(g, Mapping) and isinstance(g.get('scope'), Mapping) and by_id.get(g['scope'].get('id')) is not None and by_id[g['scope']['id']].role == 'network.rack':
                    mem = g.get('members')
                    if r.id in [i.get('id') if isinstance(i, Mapping) else i for i in ((mem.get('items') if isinstance(mem, Mapping) else None) or [])]:
                        home = by_id[g['scope']['id']]
                        break
            if home is None:
                for c in chosen:
                    mem = c.props.get('members')
                    if c.role == 'network.rack' and r.id in [i.get('id') if isinstance(i, Mapping) else i for i in ((mem.get('items') if isinstance(mem, Mapping) else None) or [])]:
                        home = c
                        break
            if home is not None and home.id in placed:
                pinned_devices[r.id] = rack.device_box(placed[home.id][0], placed[home.id][1], rack.units_of(home.props), unit)
    for record in chosen:
        spec = specs[record.id]
        row = roles.element_role(record.role, reference_root)
        if row is not None and row['shape'] not in DRAWN_SHAPES and record.id not in shaped:
            diagnostics.append({'code': 'shape-drawn-as-card', 'target': record.id, 'role': record.role, 'shape': row['shape']})
        x, y = placed[record.id]
        if rack_mode and record.role == 'network.rack':
            item = rack.rack_item(record.id, spec, record.props, x, y)
            items.append(item)
            b = item['bounds']
            nodes.append(edges.Node(record.id, record.role, (b['x'] - MARGIN, b['y'] - MARGIN, b['width'], b['height'])))
            continue
        if record.id in pinned_devices:
            bx, by, bw, bh = pinned_devices[record.id]
            item = rack.device_item(record.id, record.role, spec, bx, by, bw, bh)
            items.append(item)
            nodes.append(edges.Node(record.id, record.role, (bx, by, bw, bh)))
            continue
        if rack_mode and record.role in rack.DEVICE_ROLES:
            item = rack.device_item(record.id, record.role, spec, x, y, 248.0, 72.0)
            items.append(item)
            nodes.append(edges.Node(record.id, record.role, (x, y, 248.0, 72.0)))
            continue
        sym = _symbol(record, appearance.get(record.id, {}), spec, x, y, diagnostics, reference_root)
        own = None
        if sym is None and record.id in shaped:
            own = details.element(record, spec, x, y, *shaped[record.id], view) if hasattr(details, 'element') else None
            if own is None and specs[record.id].table is None and '.' in record.role:
                own = graph_view.element(record.id, record.role, spec, x, y, *shaped[record.id])
        if own is not None:
            item = own
        elif sym is None and record.role in profileshape.ROLES:
            given = {k: _num(_path(src, 'size', k)) for k in ('width', 'height') for src in (appearance.get(record.id, {}), record.props) if _num(_path(src, 'size', k)) is not None}
            item = profileshape.draw(spec, record.role, x, y, float(given.get('width', profileshape.WIDTH)), float(given.get('height', profileshape.HEIGHT)))
            item['target'] = record.id
            diagnostics.append({'code': 'profile-role-drawing-inferred', 'target': record.id, 'role': record.role})
        elif sym is None and _graph_kind(record.role, view) == 'core':
            item = _core_card_item(record.id, record.role, spec, x, y)
        elif sym is None and _graph_kind(record.role, view) == 'activity':
            item = _activity_item(record.id, spec, x, y)
        elif sym is None and _graph_kind(record.role, view) == 'person':
            item = _person_item(record, spec, x, y)
        elif sym is None and _graph_kind(record.role, view) == 'gate':
            item = _gate_item(record, spec, x, y)
        elif sym is None and _graph_kind(record.role, view) == 'circle':
            item = _circle_item(record.id, spec, x, y, CIRCLE_SIZES.get(record.role, 110.0))
        else:
            item = sym if sym is not None else card_item(spec, x, y)
            if sym is None and fish_graph and record.role in fishbone.ROLES:
                size = {k: item['bounds'][k] for k in ('width', 'height')}
                item['primitives'][0] = {'kind': 'rect', 'bounds': {'x': 0.0, 'y': 0.0, **size}, 'paint': item['primitives'][0]['paint']}
            if sym is None and record.role in SQUARE_CARDS:
                item = _square_outline(item, record.role)
                diagnostics.append({'code': 'profile-role-drawing-inferred', 'target': record.id, 'role': record.role})
        items.append(item)
        shape_name = _symbol_shape(record, appearance.get(record.id, {}))
        b = item['bounds']
        ellipse = (shape_name in ('ellipse', 'circle') or _graph_kind(record.role, view) == 'circle'
                   or attachment.draws_ellipse(item, (b['x'], b['y'], b['width'], b['height'])))
        nodes.append(edges.Node(record.id, record.role, (b['x'] - MARGIN, b['y'] - MARGIN, b['width'], b['height']),
                                plain=shape_name in (None, 'rectangle', 'rounded') and not ellipse, item=item, ellipse=ellipse))
    mind_rels: list[Any] = []
    branch_items: list[dict[str, Any]] = []
    if str(view.props.get('profile') or view.role) in mindmap.PROFILES and relation_records:
        topic_ids = {n.id for n in nodes if n.role in mindmap.TOPIC_ROLES or n.role in ('', 'element')}
        internal = [r for r in relation_records if len(r.endpoints) >= 2 and r.endpoints[0] in topic_ids and r.endpoints[1] in topic_ids]
        box_of = {n.id: n.box for n in nodes}
        external = []
        for r in relation_records:
            if len(r.endpoints) < 2 or r in internal:
                continue
            ends_in = [e in topic_ids for e in r.endpoints[:2]]
            if sum(ends_in) == 1 and all(e in box_of for e in r.endpoints[:2]):
                topic = r.endpoints[0] if ends_in[0] else r.endpoints[1]
                other = r.endpoints[1] if ends_in[0] else r.endpoints[0]
                external.append((r, topic, box_of[other]))
        branch_items, ext, branch_samples = mindmap.build({n.id: n.box for n in nodes if n.id in topic_ids}, internal, appearance, diagnostics, reference_root, external)
        items[0:0] = branch_items
        context_specs = []
        for r, topic, other_box in external:
            info = ext[r.id]
            a = info['a']
            b, _unused = attachment.end_point(other_box, box_of[topic])
            if info['topic_first']:
                context_specs.append({'rel': edges.Relation(r.id, r.role, r.endpoints[0], r.endpoints[1], r.props, appearance.get(r.id, {}), None, (a, b)),
                                      'normals': (info['normal'], None)})
            else:
                context_specs.append({'rel': edges.Relation(r.id, r.role, r.endpoints[0], r.endpoints[1], r.props, appearance.get(r.id, {}), None, (b, a)),
                                      'normals': (None, info['normal'])})
        relation_records = [r for r in relation_records if r not in internal and r not in [m for m, _t, _o in external]]
        for spec in context_specs:
            spec['topic_nodes'] = (spec['rel'].source, spec['rel'].target)       # the two ends of a relation are the only cards it may touch
        context_items, context_notes = edges.draw_context_relations(nodes, context_specs, branch_samples, view=view.props,
                                                                    page=_path(view.props, 'background', 'color') if isinstance(_path(view.props, 'background', 'color'), str) else '#ffffff', root=reference_root)
        diagnostics.extend(context_notes)
        items[len(branch_items):len(branch_items)] = context_items
        mind_rels = context_items
    if relation_records:
        rels = [edges.Relation(r.id, r.role, r.endpoints[0], r.endpoints[1], r.props, appearance.get(r.id, {})) for r in relation_records if len(r.endpoints) >= 2]
        page = _path(view.props, 'background', 'color')
        drawn, notes = edges.draw_relations(nodes, rels, profile=str(view.props.get('profile') or view.role), view=view.props, page=page if isinstance(page, str) else '#ffffff',
                                            root=reference_root)
        diagnostics.extend(notes)
        for item in drawn:
            b = item['bounds']
            item['bounds'] = {**b, 'x': b['x'] + MARGIN, 'y': b['y'] + MARGIN}
            item['transform'] = [1, 0, 0, 1, MARGIN, MARGIN]
        at = len(branch_items) + len(mind_rels)
        items[at:at] = drawn
    if hasattr(details, 'finish'):
        items.extend(details.finish(nodes, relation_records, document, view))
    frames: list[dict[str, Any]] = []
    boxes = {n.id: n.box for n in nodes}
    regions = _path(view.props, 'regions', 'items') or []
    region_side, region_profile = _path(view.props, 'region', 'title', 'side'), str(view.props.get('profile') or view.role or '')
    edges_by_group = groups.band_edges(regions, boxes, region_side, region_profile)
    frame_boxes = groups.nested_bounds(regions, boxes)
    for group_at, group in enumerate(regions):
        if not isinstance(group, Mapping):
            continue
        box = frame_boxes.get(group_at)
        if box is not None:
            gi = groups.group_item(group, groups.with_edge(box, edges_by_group.get(group_at)), region_side, _path(view.props, 'region', 'title', 'align'), group.get('role'),
                                   region_profile)
            if isinstance(group.get('scope'), Mapping) and isinstance(group['scope'].get('id'), str):
                gi['target'] = group['scope']['id']
                for prim in gi['primitives']:                                   # the reference inks the title of a scoped region like a label (finding)
                    for run in prim.get('runs', []):
                        run['style']['fill'] = '#1f2933'
            frames.append(gi)
    items[0:0] = frames
    if fish_graph:
        fish_note = fishbone.note(items)
        if fish_note:
            items.append(fish_note)
    paper = _path(view.props, 'background', 'color')
    legend_rows: list[tuple[str, str]] = []
    legend_width = _num(_path(view.props, 'legend', 'width'))
    profile_name = str(view.props.get('profile') or view.role or 'sbn@1')
    if (_path(view.props, 'legend', 'mode') == 'numbers' and _path(view.props, 'legend', 'placement') != 'none' and _path(view.props, 'chrome', 'legend') != 'off'
            and profile_name in ('sbn@1', 'mindmap.basic@1', 'concept.map@1')):
        titles = {r.id: str(r.props.get('title') or r.id) for r in chosen}
        for number, rel in enumerate([r for r in relation_records if len(r.endpoints) >= 2 and r.endpoints[0] in titles and r.endpoints[1] in titles], 1):
            semantic = str(rel.props.get('title') or rel.props.get('description') or rel.role)
            colour = relations_module.style(rel.role, root=reference_root)['stroke']
            legend_rows.append(('%d  %s \u2192 %s: %s' % (number, titles[rel.endpoints[0]], titles[rel.endpoints[1]], semantic), colour))
    framed, bounds = frame.finish(items, title=str(view.props.get('title') or ''), profile=profile_name,
                                  version=document['version'] or 'sbnd_v1.00', paper=paper if isinstance(paper, str) else '#ffffff', legend=legend_rows,
                                  legend_width=float(legend_width) if legend_width else 310.0)
    scene: dict[str, Any] = {'bounds': bounds, 'items': framed, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', ''),
                             'origins': placed}                            # where each element stands in the diagram's own coordinates, which ``position`` uses
    if isinstance(paper, str):
        scene['paper'] = paper
    return scene


def render_svg(text: str, view_id: str | None = None, *, zoom: float = 1.0, reference_root: Path | None = None) -> tuple[str, list[dict[str, Any]]]:
    """The SVG of a view and the diagnostics of what the drawing leaves out."""
    scene = build_scene(text, view_id, reference_root=reference_root)
    return painter.draw_scene(scene, zoom=zoom), scene['diagnostics']
