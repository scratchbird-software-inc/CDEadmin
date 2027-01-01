##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Draw an SBN scene as SVG (SBN rendering-foundations, sections 1 to 5).

A scene is an ordered list of items; each item has a ``transform``, an optional ``clip`` (a box in scene space) and the ordered ``primitives`` it draws: ``path``,
``rect``, ``ellipse`` and ``text``, plus ``image``. This module follows the specification and nothing else: it never reorders, never wraps text (the layout already
chose the lines), draws only the paint keys the specification names, and replaces a value that could carry markup or a reference with ``none``. Layout is not done
here; a scene comes from the layout engine or from SBN's conformance set.
"""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence
from xml.sax.saxutils import escape, quoteattr

PAINT_KEYS = ('fill', 'fill-rule', 'stroke', 'stroke-width', 'stroke-dasharray', 'stroke-linecap', 'stroke-linejoin', 'opacity', 'fill-opacity', 'stroke-opacity',
              'rx', 'ry')
STYLE_KEYS = ('font-size', 'font-weight', 'font-style', 'font-variant', 'text-decoration', 'text-anchor', 'fill', 'opacity')
RECT_RADIUS = 4                      # added by the viewer unless the paint gives rx and ry (foundations section 3)
LINE_HEIGHT = 1.25                   # a line break U+2028 starts a line 1.25 times the font size lower (section 4)
DEFAULT_SIZE = 16
LINE_BREAK = '\u2028'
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


def _draw_item(item: Mapping[str, Any], primitives: Sequence[Any], clip_id: str) -> tuple[str, str]:
    """One item's markup and the clip definition it needs (empty when it has none)."""
    inner = ''.join(_primitive(p) for p in primitives if isinstance(p, Mapping))
    transform = item.get('transform')
    if isinstance(transform, Sequence) and len(transform) == 6 and list(transform) != [1, 0, 0, 1, 0, 0]:
        inner = '<g transform="matrix(%s)">%s</g>' % (' '.join(number(v) for v in transform), inner)
    clip = item.get('clip')
    if not isinstance(clip, Mapping):
        return inner, ''
    cx, cy, cw, ch = _box(clip)
    return ('<g clip-path="url(#%s)">%s</g>' % (clip_id, inner),
            '<clipPath id="%s"><rect x="%s" y="%s" width="%s" height="%s"/></clipPath>' % (clip_id, number(cx), number(cy), number(cw), number(ch)))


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
        inner, clip = _draw_item(item, item.get('primitives') or (), 'c%d' % index)
        body.append(inner)
        if clip:
            clips.append(clip)
    if clips:
        out.append('<defs>%s</defs>' % ''.join(clips))
    out.extend(body)
    out.append('</svg>')
    return ''.join(out)


_PATH_PART = re.compile(r'([MmLlHhVvCcSsQqTtAaZz])([^MmLlHhVvCcSsQqTtAaZz]*)')
_NUMBER = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_STEP = {'M': 2, 'L': 2, 'T': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'A': 7}
Extent = tuple[float, float, float, float]                       # left, top, right, bottom


def _path_extents(d: str) -> list[Extent]:
    """A box for each segment of a path. A curve's box holds its control points, an arc's box its radii, so a box is never too small."""
    out: list[Extent] = []
    x = y = start_x = start_y = 0.0
    for command, body in _PATH_PART.findall(d):
        letter, moved = command.upper(), command.islower()
        if letter == 'Z':
            out.append((min(x, start_x), min(y, start_y), max(x, start_x), max(y, start_y)))
            x, y = start_x, start_y
            continue
        values = [float(n) for n in _NUMBER.findall(body)]
        step = _STEP[letter]
        for at in range(0, len(values) - step + 1, step):
            part = values[at:at + step]
            base_x, base_y = (x, y) if moved else (0.0, 0.0)
            reach = 0.0
            if letter == 'H':
                points = [(base_x + part[0], y)]
            elif letter == 'V':
                points = [(x, base_y + part[0])]
            elif letter == 'A':
                points = [(base_x + part[5], base_y + part[6])]
                reach = 2 * max(abs(part[0]), abs(part[1]))
            else:
                points = [(base_x + part[i], base_y + part[i + 1]) for i in range(0, step, 2)]
            if letter == 'M' and at == 0:
                x, y = points[0]
                start_x, start_y = x, y
                continue
            xs, ys = [x] + [p[0] for p in points], [y] + [p[1] for p in points]
            out.append((min(xs) - reach, min(ys) - reach, max(xs) + reach, max(ys) + reach))
            x, y = points[-1]
    return out


def _extents(primitive: Mapping[str, Any]) -> list[Extent]:
    """Boxes that together hold everything a primitive paints, its outline included."""
    kind, paint = primitive.get('kind'), _paint(primitive)
    if kind == 'text':
        out = []
        for run in primitive.get('runs') or ():
            style = run.get('style') or {}
            size = float(style.get('font-size') or DEFAULT_SIZE)
            lines = str(run.get('text', '')).split(LINE_BREAK)
            x, y = float(run.get('x', 0)), float(run.get('y', 0))
            wide = max(len(line) for line in lines) * size                # wider than any font draws it
            tall = len(lines) * size * LINE_HEIGHT
            if style.get('rotate'):
                out.append((x - wide - tall, y - wide - tall, x + wide + tall, y + wide + tall))
                continue
            anchor = style.get('text-anchor')
            left = x - wide if anchor == 'end' else x - wide / 2 if anchor == 'middle' else x
            out.append((left, y - size * LINE_HEIGHT, left + wide, y + tall))
        return out
    pad = 0.0
    if paint.get('stroke') not in (None, '', 'none'):
        try:
            pad = float(paint.get('stroke-width') or 1) * 2                # a mitred corner reaches further than half the width
        except (TypeError, ValueError):
            pad = 2.0
    if kind == 'path':
        found = _path_extents(str(primitive.get('d', '')))
        if paint.get('fill', 'black') not in ('none', 'transparent') and found:   # a filled shape covers its inside too
            found = [(min(e[0] for e in found), min(e[1] for e in found), max(e[2] for e in found), max(e[3] for e in found))]
    else:
        x, y, width, height = _box(primitive.get('bounds') or {})
        found = [(x, y, x + width, y + height)]
    return [(e[0] - pad, e[1] - pad, e[2] + pad, e[3] + pad) for e in found]


def _turned(extents: list[Extent], transform: Any) -> list[Extent]:
    """Boxes after an item's transform."""
    if not (isinstance(transform, Sequence) and len(transform) == 6) or list(transform) == [1, 0, 0, 1, 0, 0]:
        return extents
    a, b, c, d, e, f = (float(v) for v in transform)
    out = []
    for left, top, right, bottom in extents:
        xs = [a * x + c * y + e for x in (left, right) for y in (top, bottom)]
        ys = [b * x + d * y + f for x in (left, right) for y in (top, bottom)]
        out.append((min(xs), min(ys), max(xs), max(ys)))
    return out


PIECE_PRIMITIVES = 100                # a large item is cut into pieces of this many primitives, so a tile carries only what it needs


def draw_pieces(scene: Mapping[str, Any], key: str) -> list[dict[str, Any]]:
    """A scene as pieces that can be sent one at a time. Each has an ``id``, its place in the drawing order ``z``, the ``target`` and ``layer`` of its item, its
    ``markup``, the ``extents`` it paints, and the ``shape`` its lines and areas cover (the extents of text are generous). Drawing all pieces in the order of ``z`` gives the same picture as :func:`draw_scene`. ``key`` keeps the clip names of
    two scenes on one page apart."""
    out: list[dict[str, Any]] = []
    for index, item in enumerate(scene.get('items') or ()):
        primitives = [p for p in item.get('primitives') or () if isinstance(p, Mapping)]
        clip = _box(item['clip']) if isinstance(item.get('clip'), Mapping) else None
        for at in range(0, len(primitives), PIECE_PRIMITIVES):
            part = primitives[at:at + PIECE_PRIMITIVES]
            name = '%s-%d' % (key, len(out))
            inner, definition = _draw_item(item, part, name)
            extents = _turned([e for p in part for e in _extents(p)], item.get('transform'))
            if clip is not None:                                         # nothing outside the clip is seen
                extents = [(max(e[0], clip[0]), max(e[1], clip[1]), min(e[2], clip[0] + clip[2]), min(e[3], clip[1] + clip[3])) for e in extents]
                extents = [e for e in extents if e[0] <= e[2] and e[1] <= e[3]]
            if not extents:
                continue
            shape = _turned([e for p in part if p.get('kind') != 'text' for e in _extents(p)], item.get('transform')) or extents
            out.append({'id': name, 'z': len(out), 'item': index, 'target': str(item.get('target') or ''), 'layer': str(item.get('layer') or ''),
                        'markup': '<defs>%s</defs>%s' % (definition, inner) if definition else inner, 'extents': extents,
                        'shape': (min(e[0] for e in shape), min(e[1] for e in shape), max(e[2] for e in shape), max(e[3] for e in shape))})
    return out
