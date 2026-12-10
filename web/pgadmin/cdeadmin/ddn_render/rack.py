##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Rack elevations (``rendering-rack.md``): the rack frame with its unit scale, and the devices pinned across their unit."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .card import CardSpec, STATUS_FILL, STATUS_OTHER, _fmt

PROFILES = ('network.rack@1',)
RACK_WIDTH, RACK_HEIGHT, TITLE_BAND = 300.0, 560.0, 30.0
DEVICE_ROLES = ('network.server', 'network.switch')


def units_of(props: Mapping[str, Any], cap: bool = False) -> float:
    block = (props.get('metadata') or {}).get('x_rack') if isinstance(props.get('metadata'), Mapping) else None
    value = block.get('units') if isinstance(block, Mapping) else None
    try:
        n = float(value) if value is not None else 42.0
    except (TypeError, ValueError):
        n = 42.0
    n = n if n > 0 else 42.0
    return min(100.0, n) if cap else n


def unit_of(props: Mapping[str, Any]) -> float | None:
    block = (props.get('metadata') or {}).get('x_rack') if isinstance(props.get('metadata'), Mapping) else None
    value = block.get('unit') if isinstance(block, Mapping) else None
    try:
        n = float(value) if value is not None else 0.0
    except (TypeError, ValueError):
        return None
    return n if n else None


def device_box(rack_x: float, rack_y: float, units: float, unit: float) -> tuple[float, float, float, float]:
    u = (RACK_HEIGHT - TITLE_BAND) / units
    return rack_x + 32, rack_y + RACK_HEIGHT - u * unit, RACK_WIDTH - 45, max(8.0, u)


def _dot(x: float, y: float, w: float, spec: CardSpec) -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': x + w - 10, 'y': y - 4, 'width': 8.0, 'height': 8.0},
            'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'ddn-design-status': spec.status}}


def rack_item(target: str, spec: CardSpec, props: Mapping[str, Any], x: float, y: float) -> dict[str, Any]:
    stroke = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': 0.0, 'y': 0.0, 'width': RACK_WIDTH, 'height': RACK_HEIGHT}, 'paint': {'fill': '#f8fafc', 'stroke': stroke, 'stroke-width': 2}}]
    units = units_of(props, cap=True)
    u = (RACK_HEIGHT - TITLE_BAND) / units
    for i in range(1, int(units) + 1):
        ly = RACK_HEIGHT - i * u
        prims.append({'kind': 'path', 'd': 'M25,%sL290,%s' % (_fmt(ly), _fmt(ly)), 'paint': {'fill': 'none', 'stroke': '#cbd5e1', 'stroke-width': 0.5}})
        prims.append({'kind': 'text', 'runs': [{'text': str(i), 'x': 4.0, 'y': RACK_HEIGHT - (i - 0.5) * u, 'fontKey': 'sans', 'style': {'font-size': 9, 'fill': '#1f2933'}}]})
    prims.append({'kind': 'text', 'runs': [{'text': spec.title, 'x': 10.0, 'y': 20.0, 'fontKey': 'sans', 'style': {'font-size': 14, 'fill': '#1f2933'}}]})
    prims.append(_dot(0.0, 0.0, RACK_WIDTH, spec))
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': RACK_WIDTH, 'height': RACK_HEIGHT}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}


def device_item(target: str, role: str, spec: CardSpec, x: float, y: float, w: float, h: float) -> dict[str, Any]:
    stroke = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': 0.0, 'y': 0.0, 'width': w, 'height': h}, 'paint': {'fill': spec.fill, 'stroke': stroke, 'stroke-width': 1.5}}]
    if role in DEVICE_ROLES:
        for k in range(3):
            prims.append({'kind': 'path', 'd': 'M10,%sL44,%s' % (_fmt(h - 12 - 8 * k), _fmt(h - 12 - 8 * k)), 'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': 1.5}})
            prims.append({'kind': 'ellipse', 'bounds': {'x': w - 16, 'y': h - 16 - 8 * k, 'width': 4.0, 'height': 4.0}, 'paint': {'fill': '#16a34a', 'stroke': '#16a34a', 'stroke-width': 1.5}})
    prims.append({'kind': 'text', 'runs': [{'text': spec.title, 'x': w / 2, 'y': h / 2 + 5, 'fontKey': 'sans', 'style': {'font-size': 15, 'fill': '#1f2933', 'text-anchor': 'middle', 'font-weight': 600}}]})
    prims.append(_dot(0.0, 0.0, w, spec))
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims}
