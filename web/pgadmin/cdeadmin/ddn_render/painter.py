##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Draw a DDN scene as SVG (DDN rendering-foundations, sections 1 to 5).

A scene is an ordered list of items; each item has a ``transform``, an optional ``clip`` (a box in scene space) and the ordered ``primitives`` it draws: ``path``,
``rect``, ``ellipse`` and ``text``, plus ``image``. This module follows the specification and nothing else: it never reorders, never wraps text (the layout already
chose the lines), draws only the paint keys the specification names, and replaces a value that could carry markup or a reference with ``none``. Layout is not done
here; a scene comes from the layout engine or from DDN's conformance set.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence
from xml.sax.saxutils import escape, quoteattr

PAINT_KEYS = ('fill', 'fill-rule', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-linecap', 'stroke-linejoin', 'opacity', 'fill-opacity', 'stroke-opacity',
              'rx', 'ry')
STYLE_KEYS = ('font-size', 'font-weight', 'font-style', 'font-variant', 'text-decoration', 'text-anchor', 'fill', 'opacity')
RECT_RADIUS = 4                      # added by the viewer unless the paint gives rx and ry (foundations section 3)
LINE_HEIGHT = 1.25                   # a line break U+2028 starts a line 1.25 times the font size lower (section 4)
DEFAULT_SIZE = 16
MISSING_IMAGE = {'fill': '#e5e7eb', 'stroke': '#94a3b8'}
PAPER = '#ffffff'
FONT_FAMILIES = {'sans': "Inter, sans-serif", 'serif': "'Source Serif 4', serif", 'monospace': "'JetBrains Mono', monospace",
                 'mono': "'JetBrains Mono', monospace", 'handwriting': "Caveat, cursive"}


def number(value: Any) -> str:
    """A number as short text: three decimals at most and no trailing zeros, as the scenes write them."""
    text = ('%.3f' % float(value)).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def _safe(value: Any) -> str:
    text = str(value)
    return 'none' if any(bad in text for bad in ('url(', 'expression(', '<', '>')) else text


def _attrs(values: Mapping[str, Any], allowed: Sequence[str]) -> str:
    return ''.join(' %s=%s' % (key, quoteattr(_safe(values[key]))) for key in allowed if key in values and values[key] is not None)


def _box(bounds: Mapping[str, Any]) -> tuple[float, float, float, float]:
    return float(bounds.get('x', 0)), float(bounds.get('y', 0)), float(bounds.get('width', 0)), float(bounds.get('height', 0))


def _paint(primitive: Mapping[str, Any]) -> Mapping[str, Any]:
    paint = primitive.get('paint')
    return paint if isinstance(paint, Mapping) else {}


def _text(primitive: Mapping[str, Any]) -> str:
    runs = [run for run in primitive.get('runs') or () if isinstance(run, Mapping)]
    if not runs:
        return ''
    first = runs[0].get('style') or {}
    rotate = first.get('rotate')
    turn = ' transform="rotate(%s %s %s)"' % (number(rotate), number(runs[0].get('x', 0)), number(runs[0].get('y', 0))) if rotate else ''
    spans = []
    for run in runs:
        style = run.get('style') or {}
        size = float(style.get('font-size') or DEFAULT_SIZE)
        family = FONT_FAMILIES.get(str(run.get('fontKey') or 'sans'), FONT_FAMILIES['sans'])
        shared = ' font-family=%s%s' % (quoteattr(family), _attrs(style, STYLE_KEYS))
        x, y = float(run.get('x', 0)), float(run.get('y', 0))
        lines = str(run.get('text', '')).split(' ')
        for index, line in enumerate(lines):
            spans.append('<tspan x="%s" y="%s"%s>%s</tspan>' % (number(x), number(y + index * size * LINE_HEIGHT), shared, escape(line)))
    return '<text%s>%s</text>' % (turn, ''.join(spans))


def _primitive(primitive: Mapping[str, Any]) -> str:
    kind = primitive.get('kind')
    paint = _paint(primitive)
    if kind == 'path':
        return '<path d=%s%s/>' % (quoteattr(_safe(primitive.get('d', ''))), _attrs(paint, PAINT_KEYS))
    if kind == 'rect':
        x, y, width, height = _box(primitive.get('bounds') or {})
        radius = {'rx': RECT_RADIUS, 'ry': RECT_RADIUS}
        radius.update({key: paint[key] for key in ('rx', 'ry') if key in paint})
        rest = {key: value for key, value in paint.items() if key not in ('rx', 'ry')}
        return '<rect x="%s" y="%s" width="%s" height="%s"%s%s/>' % (number(x), number(y), number(width), number(height), _attrs(radius, ('rx', 'ry')),
                                                                     _attrs(rest, PAINT_KEYS))
    if kind == 'ellipse':
        x, y, width, height = _box(primitive.get('bounds') or {})
        return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s"%s/>' % (number(x + width / 2), number(y + height / 2), number(width / 2), number(height / 2),
                                                                  _attrs({k: v for k, v in paint.items() if k not in ('rx', 'ry')}, PAINT_KEYS))
    if kind == 'text':
        return _text(primitive)
    if kind == 'image':
        x, y, width, height = _box(primitive.get('bounds') or {})
        href = str(primitive.get('href') or '')
        if href.startswith('data:image/'):                       # only an embedded picture is drawn; a reference to anywhere else is a missing asset
            return '<image x="%s" y="%s" width="%s" height="%s" href=%s preserveAspectRatio="xMidYMid meet"/>' % (number(x), number(y), number(width),
                                                                                                                number(height), quoteattr(href))
        return '<rect x="%s" y="%s" width="%s" height="%s"%s/>' % (number(x), number(y), number(width), number(height), _attrs(MISSING_IMAGE, ('fill', 'stroke')))
    return ''


def scene_bounds(scene: Mapping[str, Any]) -> tuple[float, float, float, float]:
    """The scene's box: its own ``bounds`` when it has them, otherwise the union of its items' boxes (the view frame is normally the whole)."""
    if isinstance(scene.get('bounds'), Mapping):
        return _box(scene['bounds'])
    boxes = [_box(item['bounds']) for item in scene.get('items') or () if isinstance(item.get('bounds'), Mapping)]
    if not boxes:
        return 0.0, 0.0, 0.0, 0.0
    left = min(b[0] for b in boxes)
    top = min(b[1] for b in boxes)
    return left, top, max(b[0] + b[2] for b in boxes) - left, max(b[1] + b[3] for b in boxes) - top


def paper_colour(scene: Mapping[str, Any]) -> str:
    """The paper behind the diagram (section 5): the view's declared background colour, else its frame's fill, else white."""
    declared = scene.get('paper')
    if isinstance(declared, str) and declared not in ('', 'none', 'transparent'):
        return _safe(declared)
    for item in scene.get('items') or ():
        if item.get('layer') == 'views':
            for primitive in item.get('primitives') or ():
                fill = _paint(primitive).get('fill')
                if primitive.get('kind') == 'rect' and isinstance(fill, str) and fill not in ('', 'none', 'transparent'):
                    return _safe(fill)
            break
    return PAPER


def draw_scene(scene: Mapping[str, Any], *, zoom: float = 1.0, paper: bool = True) -> str:
    """The SVG of a scene: the viewBox is the scene's bounds, the size is the bounds times the zoom, items are drawn in list order."""
    x, y, width, height = scene_bounds(scene)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="%s %s %s %s" width="%s" height="%s">' % (
        number(x), number(y), number(width), number(height), number(width * zoom), number(height * zoom))]
    if paper:
        out.append('<rect x="%s" y="%s" width="%s" height="%s" fill=%s/>' % (number(x), number(y), number(width), number(height), quoteattr(paper_colour(scene))))
    clips = []
    body = []
    for index, item in enumerate(scene.get('items') or ()):
        inner = ''.join(_primitive(p) for p in item.get('primitives') or () if isinstance(p, Mapping))
        transform = item.get('transform')
        if isinstance(transform, Sequence) and len(transform) == 6 and list(transform) != [1, 0, 0, 1, 0, 0]:
            inner = '<g transform="matrix(%s)">%s</g>' % (' '.join(number(v) for v in transform), inner)
        clip = item.get('clip')
        if isinstance(clip, Mapping):
            cx, cy, cw, ch = _box(clip)
            clips.append('<clipPath id="c%d"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath>' % (index, number(cx), number(cy), number(cw), number(ch)))
            inner = '<g clip-path="url(#c%d)">%s</g>' % (index, inner)
        body.append(inner)
    if clips:
        out.append('<defs>%s</defs>' % ''.join(clips))
    out.extend(body)
    out.append('</svg>')
    return ''.join(out)
