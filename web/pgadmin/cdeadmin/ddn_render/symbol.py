##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A plain labelled shape of any size, without card chrome: ``symbol.mode box`` and ``symbol.shape`` (``standard/codex/SYMBOL-PRESENTATION.md``).

``box_item`` draws the named shape (rectangle, rounded, ellipse, circle, diamond, hexagon, parallelogram, trapezoid, cylinder, document, triangle, cloud, actor)
inside the box and fits the title in the shape's label area: the largest whole font size from the element's size down to ``text.min_font`` at which the wrapped
label fits, lines 1.25 times the size high, centred in the area. A label that fits at no size goes below the box (``auto``) or is cut to one line (``inside``).
"""

from __future__ import annotations

import math
from typing import Any, Callable

from . import fonts
from .card import _fmt, _outline

SHAPES = ('rectangle', 'rounded', 'ellipse', 'circle', 'diamond', 'hexagon', 'parallelogram', 'trapezoid', 'cylinder', 'document', 'triangle', 'cloud', 'actor')
CLOUD = 'M.25,.8C.05,.8 .05,.5 .22,.5C.2,.25 .45,.15 .55,.3C.65,.1 .95,.2 .85,.5C1,.55 1,.8 .8,.8Z'
HALF = math.sqrt(0.5)
DEFAULT_FILL, DEFAULT_STROKE, DEFAULT_WIDTH, DEFAULT_TEXT = '#edf3fb', '#42689f', 1.5, '#1f2933'


def is_shape(value: Any) -> bool:
    return isinstance(value, str) and value in SHAPES


def _pt(x: float, y: float) -> str:
    return '%s,%s' % (_fmt(x), _fmt(y))


def _polygon(points: list[tuple[float, float]], paint: dict[str, Any]) -> dict[str, Any]:
    return {'kind': 'path', 'd': 'M' + 'L'.join(_pt(*p) for p in points) + 'Z', 'paint': paint}


def _line(a: tuple[float, float], b: tuple[float, float], stroke: str, width: float) -> dict[str, Any]:
    return {'kind': 'path', 'd': 'M%sL%s' % (_pt(*a), _pt(*b)), 'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': width}}


def _oval(x: float, y: float, w: float, h: float, paint: dict[str, Any]) -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': dict(paint)}


def outline(shape: str, x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float) -> list[dict[str, Any]]:
    """The primitives of a named shape in the box (x, y, w, h)."""
    paint = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    cx, cy = x + w / 2, y + h / 2
    slant, cap, wave = min(20.0, w / 4), min(12.0, h / 4), min(10.0, h / 4)
    if shape == 'rounded':
        return [{'kind': 'path', 'd': _outline(x, y, w, h, 12.0), 'paint': paint}]
    if shape == 'ellipse':
        return [_oval(x, y, w, h, paint)]
    if shape == 'circle':
        s = min(w, h)
        return [_oval(cx - s / 2, cy - s / 2, s, s, paint)]
    if shape == 'diamond':
        return [_polygon([(cx, y), (x + w, cy), (cx, y + h), (x, cy)], paint)]
    if shape == 'hexagon':
        return [_polygon([(x + slant, y), (x + w - slant, y), (x + w, cy), (x + w - slant, y + h), (x + slant, y + h), (x, cy)], paint)]
    if shape == 'parallelogram':
        return [_polygon([(x + slant, y), (x + w, y), (x + w - slant, y + h), (x, y + h)], paint)]
    if shape == 'trapezoid':
        return [_polygon([(x + slant, y), (x + w - slant, y), (x + w, y + h), (x, y + h)], paint)]
    if shape == 'cylinder':
        d = 'M%s,%sC%s,%s %s,%s %s,%sV%sC%s,%s %s,%s %s,%sZ' % tuple(_fmt(v) for v in (
            x, y + cap, x, y - cap / 3, x + w, y - cap / 3, x + w, y + cap, y + h - cap, x + w, y + h + cap / 3, x, y + h + cap / 3, x, y + h - cap))
        return [{'kind': 'path', 'd': d, 'paint': paint}, _oval(x, y, w, 2 * cap, paint)]
    if shape == 'document':
        d = 'M%s,%sH%sV%sC%s,%s %s,%s %s,%sZ' % tuple(_fmt(v) for v in (x, y, x + w, y + h - wave, x + w * 0.66, y + h - 2.6 * wave, x + w * 0.4, y + h + wave, x, y + h - 0.8 * wave))
        return [{'kind': 'path', 'd': d, 'paint': paint}]
    if shape == 'triangle':
        return [_polygon([(cx, y), (x + w, y + h), (x, y + h)], paint)]
    if shape == 'cloud':
        import re
        d = re.sub(r'(-?\.?\d*\.?\d+),(-?\.?\d*\.?\d+)', lambda m: '%s,%s' % (_fmt(x + float(m.group(1)) * w), _fmt(y + float(m.group(2)) * h)), CLOUD)
        return [{'kind': 'path', 'd': d, 'paint': paint}]
    if shape == 'actor':
        r = min(16.0, h / 6)
        head = y + r + 5
        arms = max(head + r + 5, y + h * 0.4)
        a = min(24.0, w / 2)
        neck, hip = head + r, y + h * 0.65
        return [_oval(cx - r, head - r, 2 * r, 2 * r, paint), _line((cx, neck), (cx, hip), stroke, width), _line((cx - a, arms), (cx + a, arms), stroke, width),
                _line((cx, hip), (cx - a * 0.6, y + h), stroke, width), _line((cx, hip), (cx + a * 0.6, y + h), stroke, width)]
    return [{'kind': 'path', 'd': 'M%s,%sH%sV%sH%sZ' % tuple(_fmt(v) for v in (x, y, x + w, y + h, x)), 'paint': paint}]       # rectangle


def label_area(shape: str, x: float, y: float, w: float, h: float) -> tuple[float, float, float, float] | None:
    """The rectangle (x, y, width, height) where a label is fitted; ``None`` when it is always drawn below (an actor)."""
    cx, cy = x + w / 2, y + h / 2
    slant, cap, wave = min(20.0, w / 4), min(12.0, h / 4), min(10.0, h / 4)

    def inner(left: float, top: float, right: float, bottom: float) -> tuple[float, float, float, float]:
        return x + left, y + top, max(0.0, w - left - right), max(0.0, h - top - bottom)

    if shape == 'rectangle':
        return inner(4, 4, 4, 4)
    if shape == 'rounded':
        return inner(6, 6, 6, 6)
    if shape in ('ellipse', 'circle'):
        aw = (min(w, h) if shape == 'circle' else w) * HALF
        ah = (min(w, h) if shape == 'circle' else h) * HALF
        return cx - aw / 2, cy - ah / 2, aw, ah
    if shape == 'diamond':
        return cx - w / 4, cy - h / 4, w / 2, h / 2
    if shape in ('hexagon', 'parallelogram', 'trapezoid'):
        return inner(slant + 2, 4, slant + 2, 4)
    if shape == 'cylinder':
        return inner(4, 2 * cap + 2, 4, cap + 2)
    if shape == 'document':
        return inner(4, 4, 4, wave + 4)
    if shape == 'triangle':
        return x + w / 4, y + h / 2, w / 2, max(0.0, h / 2 - 4)
    if shape == 'cloud':
        return x + 0.2 * w, y + 0.3 * h, 0.6 * w, 0.45 * h
    return None


def _wrap(value: str, width: float, size: float, measure: Callable[[str, float], float]) -> list[str] | None:
    lines: list[str] = []
    for paragraph in value.split('\n'):
        current = ''
        for word in paragraph.split():
            if measure(word, size) > width:
                return None
            candidate = current + ' ' + word if current else word
            if current and measure(candidate, size) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines


def fit_label(value: str, area: tuple[float, float, float, float], size: float, min_font: float, measure: Callable[[str, float], float]) -> tuple[float, list[str]] | None:
    """The largest whole size from ``size`` down to ``min_font`` at which the wrapped label fits the area, with its lines."""
    s = math.floor(size)
    while s >= math.ceil(min_font):
        lines = _wrap(value, area[2], s, measure)
        if lines is not None and len(lines) * s * 1.25 <= area[3] + 1e-6:
            return s, lines
        s -= 1
    return None


def _ellipsize(value: str, width: float, size: float, measure: Callable[[str, float], float]) -> str:
    flat = ' '.join(value.split())
    if measure(flat, size) <= width:
        return flat
    out = flat
    while len(out) > 1 and measure(out + '…', size) > width:
        out = out[:-1]
    return out + '…'


def _text(value: str, x: float, y: float, size: float, colour: str, font: str, centred: bool) -> dict[str, Any]:
    style: dict[str, Any] = {'font-size': size, 'fill': colour}
    if centred:
        style['text-anchor'] = 'middle'
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': font, 'style': style}]}


def box_item(target: str, shape: str, title: str, x: float, y: float, width: float, height: float, *, fill: str = DEFAULT_FILL, stroke: str = DEFAULT_STROKE,
             stroke_width: float = DEFAULT_WIDTH, size: float = 16.0, min_font: float = 8.0, font: str = 'sans', colour: str = DEFAULT_TEXT, label: str = 'auto',
             gap: float = 6.0) -> dict[str, Any]:
    """The scene item of a labelled shape at (x, y). The item's bounds include a label drawn outside the box."""
    def measure(text: str, s: float) -> float:
        return fonts.text_width(text, font, s)

    prims = outline(shape, 0.0, 0.0, width, height, fill, stroke, stroke_width)
    left, top, right, bottom = 0.0, 0.0, width, height

    def caption(where: str) -> None:
        nonlocal left, top, right, bottom
        lines = title.split('\n')
        w = max(1.0, *(measure(line, size) for line in lines))
        h = len(lines) * size * 1.4
        cx = -gap - w if 'left' in where else width + gap if 'right' in where else (width - w) / 2
        cy = -gap - h if 'top' in where else height + gap if 'bottom' in where else (height - h) / 2
        for i, line in enumerate(lines):
            prims.append(_text(line, cx, cy + size + i * size * 1.4, size, colour, font, False))
        left, top, right, bottom = min(left, cx), min(top, cy), max(right, cx + w), max(bottom, cy + h)

    if title and label != 'none':
        area = label_area(shape, 0.0, 0.0, width, height)
        if label in ('auto', 'inside') and area:
            fit = fit_label(title, area, size, min_font, measure)
            if fit:
                s, lines = fit
                block = len(lines) * s * 1.25
                for i, line in enumerate(lines):
                    prims.append(_text(line, area[0] + area[2] / 2, area[1] + (area[3] - block) / 2 + i * s * 1.25 + s, s, colour, font, True))
            elif label == 'inside':
                s = min_font
                prims.append(_text(_ellipsize(title, area[2], s, measure), area[0] + area[2] / 2, area[1] + (area[3] - s * 1.25) / 2 + s, s, colour, font, True))
            else:
                caption('bottom')
        else:
            caption('bottom' if label in ('auto', 'inside') else label)
    return {'target': target, 'layer': 'content', 'bounds': {'x': x + left, 'y': y + top, 'width': right - left, 'height': bottom - top}, 'transform': [1, 0, 0, 1, x, y],
            'primitives': prims}
