##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""From DDN text to a scene, for views of cards.

``build_scene(text)`` reads a DDN document, takes the view's selected elements, resolves each element's role and properties into a card (``card``, ``roles``,
``table``) and places it where the view's appearance records say. The result is a scene that :func:`painter.draw_scene` draws.

What this covers, and what it does not (each gap is reported in the scene's ``diagnostics`` so a caller never mistakes it for a complete rendering):
the roles drawn as cards (shape ``card``, ``activity``, ``note``), tables, notes (plain text), sizes, positions, colours, fonts and the type label switch.
Relations are drawn by :mod:`edges` (planned orthogonal routes, authored and curved routes, end marks, captions, numbered and end labels, crossings). Not yet: roles
drawn by the shape function (``profile`` shapes are drawn as a card, so a diamond role's connectors are not spread), the view frame (DDN's rendering chapters do not
describe it; only its title band is honoured for labels), and a layout for elements that have no position (they are placed in rows, which is not one of DDN's
layouts).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from . import edges, painter, parse, roles, shapes, symbol
from .card import CardSpec, card_item, layout
from .table import Column, TableSpec

MARGIN = 20.0              # the space around the drawing (the view frame is not specified, so this is not DDN's frame)
GAP = 40.0                 # between elements placed by the row fallback
ROW_LIMIT = 1100.0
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
            prims = shapes.draw(like, width, height, fill=fill, stroke=stroke, root=reference_root)
        except shapes.ShapeUnsupported:
            diagnostics.append({'code': 'symbol-like-unknown', 'target': record.id, 'like': like})
            return symbol.box_item(record.id, 'rectangle', title, x, y, width, height, fill=fill, stroke=stroke, stroke_width=stroke_width, label=label, gap=gap or 6.0)
        diagnostics.append({'code': 'symbol-like-label-unspecified', 'target': record.id, 'like': like})
        for prim in prims:
            for run in prim.get('runs', []):
                if run['text'] == '' and title:
                    run['text'] = title
        return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
    return symbol.box_item(record.id, shape if symbol.is_shape(shape) else 'rectangle', title, x, y, width, height, fill=fill, stroke=stroke, stroke_width=stroke_width,
                           size=spec.size or 16.0, min_font=_num(_path(appearance, 'text', 'min_font'), 8.0) or 8.0, font=spec.font, label=label, gap=gap if gap is not None else 6.0)


def build_scene(text: str, view_id: str | None = None, *, reference_root: Path | None = None) -> dict[str, Any]:
    """The scene of a view of cards. ``diagnostics`` lists what was left out or approximated."""
    document = parse.read_document(text)
    views = [r for r in document['records'] if r.kind == 'view']
    if not views:
        raise parse.DDNParseError('the document has no view')
    view = next((v for v in views if v.id == view_id), views[0]) if view_id else views[0]
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    selected = [i.get('id') for i in (_path(view.props, 'selection', 'include', 'items') or []) if isinstance(i, Mapping)]
    chosen = [elements[i] for i in selected if i in elements] if selected else list(elements.values())
    appearance = {u['target']: u['props'] for u in view.uses}
    diagnostics: list[dict[str, Any]] = []
    relation_records = [r for r in document['records'] if r.kind == 'relation' and (not selected or r.id in selected)]
    diagnostics.append({'code': 'view-frame-not-specified'})
    items: list[dict[str, Any]] = []
    nodes: list[edges.Node] = []
    cursor_x = cursor_y = row_height = 0.0
    fallback = False
    for record in chosen:
        spec = _card_spec(record, appearance.get(record.id, {}), view.props, reference_root)
        row = roles.element_role(record.role, reference_root)
        if row is not None and row['shape'] not in DRAWN_SHAPES:
            diagnostics.append({'code': 'shape-drawn-as-card', 'target': record.id, 'role': record.role, 'shape': row['shape']})
        position = _path(appearance.get(record.id, {}), 'position')
        if isinstance(position, Mapping) and _num(position.get('x')) is not None and _num(position.get('y')) is not None:
            x, y = MARGIN + float(position['x']), MARGIN + float(position['y'])
        else:
            fallback = True
            size = layout(spec)
            if cursor_x and cursor_x + size['width'] > ROW_LIMIT:
                cursor_x, cursor_y, row_height = 0.0, cursor_y + row_height + GAP, 0.0
            x, y = MARGIN + cursor_x, MARGIN + cursor_y
            cursor_x += size['width'] + GAP
            row_height = max(row_height, size['height'])
        sym = _symbol(record, appearance.get(record.id, {}), spec, x, y, diagnostics, reference_root)
        item = sym if sym is not None else card_item(spec, x, y)
        items.append(item)
        shape_name = _symbol_shape(record, appearance.get(record.id, {}))
        b = item['bounds']
        nodes.append(edges.Node(record.id, record.role, (b['x'] - MARGIN, b['y'] - MARGIN, b['width'], b['height']),
                                plain=shape_name in (None, 'rectangle', 'rounded'), ellipse=shape_name in ('ellipse', 'circle')))
    if fallback:
        diagnostics.append({'code': 'layout-fallback-rows'})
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
        items[0:0] = drawn
    if items:
        left = min(i['bounds']['x'] for i in items) - MARGIN
        top = min(i['bounds']['y'] for i in items) - MARGIN
        right = max(i['bounds']['x'] + i['bounds']['width'] for i in items) + MARGIN
        bottom = max(i['bounds']['y'] + i['bounds']['height'] for i in items) + MARGIN
        bounds = {'x': min(0.0, left), 'y': min(0.0, top), 'width': right - min(0.0, left), 'height': bottom - min(0.0, top)}
    else:
        bounds = {'x': 0, 'y': 0, 'width': 2 * MARGIN, 'height': 2 * MARGIN}
    paper = _path(view.props, 'background', 'color')
    scene: dict[str, Any] = {'bounds': bounds, 'items': items, 'diagnostics': diagnostics, 'view': view.id, 'title': view.props.get('title', '')}
    if isinstance(paper, str):
        scene['paper'] = paper
    return scene


def render_svg(text: str, view_id: str | None = None, *, zoom: float = 1.0, reference_root: Path | None = None) -> tuple[str, list[dict[str, Any]]]:
    """The SVG of a view and the diagnostics of what the drawing leaves out."""
    scene = build_scene(text, view_id, reference_root=reference_root)
    return painter.draw_scene(scene, zoom=zoom), scene['diagnostics']
