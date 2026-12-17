##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Themes and vision aids of the drawn items (DDN ``vision-aids.ts`` and the theme table of the defaults package).

Under a theme marked ``dark`` the fixed light colours of the drawing are mapped to the theme (a near-white fill becomes the surface, a light grey fill the background, dark
text the ink, light lines the line colour; mid-tones, series and authored accents are left alone). A high-contrast theme thickens lines, replaces the chart series colours
by a colour-blind-safe set, gives each series its own dash and hatching, and brings text under 7:1 and lines under 7:1 to the theme's ink and line colours.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .datascene import COLORS


@dataclass(frozen=True)
class Theme:
    background: str
    surface: str
    ink: str
    rule: str
    accent: str
    dark: bool = False
    strict: bool = False
    line_scale: float | None = None
    palette: tuple[str, ...] | None = None


THEMES = {
    'base': Theme('#ffffff', '#ffffff', '#17263d', '#d8e1eb', '#244cb4'),
    'neutral': Theme('#ffffff', '#ffffff', '#222222', '#bbbbbb', '#303030', strict=True),
    'dark': Theme('#202c3e', '#2a3a50', '#edf3fc', '#7389a5', '#abcbff', dark=True, strict=True),
    'night': Theme('#2d3b50', '#394b63', '#f1f5fc', '#93a8c1', '#c3daff', dark=True, strict=True),
    'forest': Theme('#f2f6ef', '#fbfdf9', '#20342b', '#d6e0d0', '#375a42'),
    'high-contrast-light': Theme('#ffffff', '#ffffff', '#000000', '#000000', '#000000', strict=True, line_scale=2,
                                  palette=('#0072B2', '#C24A00', '#007A5A', '#A8458A', '#000000', '#8A6100', '#3D6E99')),
    'high-contrast-dark': Theme('#000000', '#000000', '#ffffff', '#ffffff', '#ffe600', dark=True, strict=True, line_scale=2,
                                palette=('#56B4E9', '#E69F00', '#2FCB9C', '#F0E442', '#E58CC4', '#FF7A33', '#FFFFFF')),
}
SERIES_DASHES = ('', '8 4', '2 3', '10 3 2 3', '4 4', '12 6', '6 2 1 2')
SERIES_HATCHING = ((), (45,), (-45,), (0,), (90,), (45, -45), (0, 90))


def theme_info(name: Any) -> Theme | None:
    return THEMES.get(name) if isinstance(name, str) else None


def _luminance(value: Any) -> float | None:
    if not isinstance(value, str) or not re.fullmatch(r'#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})', value):
        return None
    hex_ = ''.join(c + c for c in value[1:]) if len(value) == 4 else value[1:]
    r, g, b = ((lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4)(int(hex_[i:i + 2], 16) / 255) for i in (0, 2, 4))
    return .2126 * r + .7152 * g + .0722 * b


def contrast_ratio(foreground: Any, background: Any) -> float | None:
    a, b = _luminance(foreground), _luminance(background)
    return None if a is None or b is None else (max(a, b) + .05) / (min(a, b) + .05)


def _lightness(value: Any) -> float | None:
    ratio = contrast_ratio(value, '#000000')
    return None if ratio is None else ratio * .05 - .05


def dark_surfaces(item: dict[str, Any], info: Theme) -> dict[str, Any]:
    if not info.dark:
        return item

    def fill(value: Any) -> Any:
        light = _lightness(value)
        return value if light is None else info.surface if light > .97 else info.background if light > .85 else value

    def line(value: Any) -> Any:
        light = _lightness(value)
        return value if light is None else info.rule if light > .6 else value
    primitives = []
    for p in item['primitives']:
        if p['kind'] == 'text':
            runs = []
            for run in p['runs']:
                light = _lightness(run['style'].get('fill'))
                runs.append({**run, 'style': {**run['style'], 'fill': info.ink}} if light is not None and light < .25 else run)
            primitives.append({**p, 'runs': runs})
        elif 'paint' in p:
            paint = dict(p['paint'])
            if paint.get('fill') is not None:
                paint['fill'] = fill(paint['fill'])
            if paint.get('stroke') is not None:
                paint['stroke'] = line(paint['stroke'])
            primitives.append({**p, 'paint': paint})
        else:
            primitives.append(p)
    return {**item, 'primitives': primitives}


def _series_index(value: Any) -> int:
    if not isinstance(value, str):
        return -1
    low = value.lower()
    return next((i for i, c in enumerate(COLORS) if c.lower() == low), -1)


def _hatch(bounds: Mapping[str, float], angle: float, spacing: float) -> str:
    radians = angle * math.pi / 180
    dx, dy = math.cos(radians), math.sin(radians)
    nx, ny = -dy, dx
    cx, cy = bounds['x'] + bounds['width'] / 2, bounds['y'] + bounds['height'] / 2
    reach = math.hypot(bounds['width'], bounds['height']) / 2
    out = ''
    offset = -reach + spacing / 2
    while offset < reach:
        px, py = cx + nx * offset, cy + ny * offset
        low, high = -math.inf, math.inf
        for p, q in ((-dx, px - bounds['x']), (dx, bounds['x'] + bounds['width'] - px), (-dy, py - bounds['y']), (dy, bounds['y'] + bounds['height'] - py)):
            if abs(p) < 1e-9:
                if q < 0:
                    low, high = 1, 0
                continue
            t = q / p
            if p < 0:
                low = max(low, t)
            else:
                high = min(high, t)
        if high - low > .5:
            out += 'M%.2f %.2fL%.2f %.2f' % (px + dx * low, py + dy * low, px + dx * high, py + dy * high)
        offset += spacing
    return out


def high_contrast(item: dict[str, Any], info: Theme) -> dict[str, Any]:
    if not info.line_scale and not info.palette:
        return item
    scale = info.line_scale or 1
    palette = info.palette
    out: list[dict[str, Any]] = []
    for p in item['primitives']:
        if p['kind'] == 'text':
            runs = []
            for run in p['runs']:
                ratio = contrast_ratio(run['style'].get('fill'), info.surface)
                runs.append({**run, 'style': {**run['style'], 'fill': info.ink}} if ratio is not None and ratio < 7 else run)
            out.append({**p, 'runs': runs})
            continue
        if 'paint' not in p:
            out.append(p)
            continue
        paint = dict(p['paint'])
        fill, stroke = _series_index(paint.get('fill')), _series_index(paint.get('stroke'))
        if palette and fill >= 0:
            paint['fill'] = palette[fill % len(palette)]
        if palette and stroke >= 0:
            paint['stroke'] = palette[stroke % len(palette)]
        white = contrast_ratio(p['paint'].get('stroke'), '#ffffff')
        faint = white is not None and white < 3
        if not (palette and stroke >= 0):
            ratio = contrast_ratio(paint.get('stroke'), info.surface)
            if ratio is not None and ratio < 7:
                paint['stroke'] = info.rule
        if isinstance(paint.get('stroke-width'), (int, float)) and not isinstance(paint.get('stroke-width'), bool) and not faint:
            paint['stroke-width'] = paint['stroke-width'] * scale
        if (palette and stroke >= 0 and paint.get('fill') in ('none', None) or palette and stroke >= 0 and float(paint.get('fill-opacity', 1)) < .5) \
                and paint.get('stroke-dasharray') is None and SERIES_DASHES[stroke % len(SERIES_DASHES)]:
            paint['stroke-dasharray'] = SERIES_DASHES[stroke % len(SERIES_DASHES)]
        out.append({**p, 'paint': paint})
        if palette and fill >= 0 and p['kind'] == 'rect' and p['bounds']['width'] > 4 and p['bounds']['height'] > 4:
            lines = ''.join(_hatch(p['bounds'], angle, 6) for angle in SERIES_HATCHING[fill % len(SERIES_HATCHING)])
            if lines:
                out.append({'kind': 'path', 'd': lines, 'paint': {'fill': 'none', 'stroke': info.surface, 'stroke-width': 1.25, 'pointer-events': 'none'}})
    return {**item, 'primitives': out}


def _authored(props: Mapping[str, Any], *path: str) -> bool:
    node: Any = props
    for key in path:
        if not isinstance(node, Mapping) or key not in node:
            return False
        node = node[key]
    return True


def _themed_frame(item: dict[str, Any], info: Theme, props: Mapping[str, Any]) -> dict[str, Any]:
    """The frame of the view takes the colours of the theme where the file wrote none: the paper is the background, the outline the line colour, the chrome text the ink."""
    chrome = '#1f2933'
    primitives = []
    for index, p in enumerate(item['primitives']):
        if index == 0 and p['kind'] == 'rect':
            paint = dict(p['paint'])
            if not _authored(props, 'background', 'color'):
                paint['fill'] = info.background
            if not _authored(props, 'border', 'color'):
                paint['stroke'] = info.rule
            p = {**p, 'paint': paint}
        elif not _authored(props, 'text', 'color'):
            if p['kind'] == 'text':
                p = {**p, 'runs': [{**r, 'style': {**r['style'], 'fill': info.ink}} if r['style'].get('fill') == chrome else r for r in p['runs']]}
            elif 'paint' in p and p['paint'].get('stroke') == chrome:             # the rule above the footer is black under a theme (the reference's chrome colour of a themed view)
                p = {**p, 'paint': {**p['paint'], 'stroke': '#000000'}}
        primitives.append(p)
    return {**item, 'primitives': primitives}


def apply(items: Sequence[dict[str, Any]], name: Any, props: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every item of a view under its theme: the frame's own colours, dark surfaces, then the high-contrast aids."""
    info = theme_info(name)
    if info is None or not (info.dark or info.line_scale or info.palette):
        return list(items)
    props = props or {}
    return [high_contrast(dark_surfaces(_themed_frame(item, info, props) if item.get('layer') == 'views' else item, info), info) for item in items]
