##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Draw an SBN scene as a PNG with PIL alone (no SVG library, no external tool).

The input is the scene that :func:`painter.draw_scene` draws as SVG and this module honours the same keys and meanings: items are drawn in list order; an item's
``transform`` (a 2D matrix) applies to its primitives and its ``clip`` (a box in scene space, outside the transform) cuts them; a primitive is a ``path`` (M L H V C S
Q T A Z, absolute and relative; curves and arcs are flattened), a ``rect`` (corner radius 4 unless the paint gives ``rx``/``ry``), an ``ellipse``, a ``text`` or an
``image``. Paint keys: ``fill`` (default black, as in SVG), ``fill-rule`` (nonzero or evenodd), ``stroke`` (default none), ``stroke-width`` (default 1),
``stroke-dasharray``, ``stroke-linecap``, ``opacity``, ``fill-opacity`` and ``stroke-opacity``. Text honours ``font-size``, ``font-weight``, ``font-style``,
``text-anchor``, ``text-decoration``, ``fill``, ``opacity`` and ``rotate``; a line break (U+2028) starts a line 1.25 times the font size lower. Fonts are the SBN
fonts (:mod:`fonts`), with the bundled Roboto for a character they do not hold.

Anti-aliasing is by supersampling: the scene is drawn ``SUPERSAMPLE`` (4) times larger and averaged down (a box filter, so a pixel's value is exactly the covered
fraction). Not drawn faithfully: ``opacity`` is applied to fill and stroke separately (SVG composites the element as a group, so an overlapping fill and stroke
differ at the overlap); ``stroke-linejoin`` is always round; a gradient or ``url()`` paint is refused by the painter and is skipped here; ``font-variant`` is
ignored; text is not shaped with the SBN width model, it is laid out by FreeType/Raqm in the same font, so a glyph run can differ from the SVG by sub-pixel amounts.
"""

from __future__ import annotations

import base64
import io
import math
import re
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence

from PIL import Image, ImageColor, ImageDraw, ImageFont

from . import fonts, painter

SUPERSAMPLE = 4
MAX_CANVAS_PIXELS = 36_000_000          # the supersampled canvas; a taller scene is drawn with a smaller factor
MAX_OUTPUT_PIXELS = 12_000_000
LINE_HEIGHT = painter.LINE_HEIGHT
LINE_BREAK = ' '
DEFAULT_SIZE = float(painter.DEFAULT_SIZE)
_TOKEN = re.compile(r'([MmLlHhVvCcSsQqTtAaZz])|(-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)')
_ARGS = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'T': 2, 'A': 7, 'Z': 0}
_FALLBACK = Path(__file__).resolve().parents[2] / 'static' / 'fonts'

Point = tuple[float, float]


# -- colours ---------------------------------------------------------------------------------------------------------------------------------------------
@lru_cache(maxsize=512)
def _colour(value: Any) -> tuple[int, int, int, float] | None:
    """(r, g, b, alpha 0..1) of a CSS colour, or None for none/unparsable/reference paints."""
    text = str(value or '').strip()
    if not text or text.lower() in ('none', 'transparent') or 'url(' in text:
        return None
    if text.lower() == 'currentcolor':
        text = '#1f2933'
    try:
        parsed = ImageColor.getcolor(text, 'RGBA')
    except ValueError:
        return None
    return parsed[0], parsed[1], parsed[2], parsed[3] / 255.0


def _num(value: Any, default: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def _fraction(paint: Mapping[str, Any], key: str) -> float:
    return min(1.0, max(0.0, _num(paint.get(key), 1.0)))


# -- paths -----------------------------------------------------------------------------------------------------------------------------------------------
def _tokens(d: str) -> list[Any]:
    out: list[Any] = []
    for command, number in _TOKEN.findall(d or ''):
        out.append(command if command else float(number))
    return out


def _arc(p0: Point, rx: float, ry: float, phi: float, large: bool, sweep: bool, p1: Point, steps_per_radian: float) -> list[Point]:
    """The points of an SVG elliptical arc from ``p0`` to ``p1`` (endpoint to centre conversion, SVG implementation notes F.6.5), ``p0`` excluded."""
    if p0 == p1:
        return []
    rx, ry = abs(rx), abs(ry)
    if rx == 0 or ry == 0:
        return [p1]
    cos_p, sin_p = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2
    x1, y1 = cos_p * dx + sin_p * dy, -sin_p * dx + cos_p * dy
    scale = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    numerator = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    denominator = rx * rx * y1 * y1 + ry * ry * x1 * x1
    factor = math.sqrt(max(0.0, numerator / denominator)) if denominator else 0.0
    if large == sweep:
        factor = -factor
    cx1, cy1 = factor * rx * y1 / ry, -factor * ry * x1 / rx
    cx = cos_p * cx1 - sin_p * cy1 + (p0[0] + p1[0]) / 2
    cy = sin_p * cx1 + cos_p * cy1 + (p0[1] + p1[1]) / 2
    start = math.atan2((y1 - cy1) / ry, (x1 - cx1) / rx)
    end = math.atan2((-y1 - cy1) / ry, (-x1 - cx1) / rx)
    delta = end - start
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi
    steps = max(4, int(math.ceil(abs(delta) * steps_per_radian)))
    out = []
    for i in range(1, steps + 1):
        angle = start + delta * i / steps
        ex, ey = rx * math.cos(angle), ry * math.sin(angle)
        out.append((cos_p * ex - sin_p * ey + cx, sin_p * ex + cos_p * ey + cy))
    out[-1] = p1
    return out


def _bezier(points: Sequence[Point], steps: int) -> list[Point]:
    """Points of a quadratic or cubic Bezier (given with its start), start excluded."""
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        if len(points) == 4:
            a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
            out.append((a * points[0][0] + b * points[1][0] + c * points[2][0] + d * points[3][0],
                        a * points[0][1] + b * points[1][1] + c * points[2][1] + d * points[3][1]))
        else:
            a, b, c = u * u, 2 * u * t, t * t
            out.append((a * points[0][0] + b * points[1][0] + c * points[2][0], a * points[0][1] + b * points[1][1] + c * points[2][1]))
    return out


def flatten_path(d: str, scale: float = 1.0) -> list[tuple[list[Point], bool]]:
    """The subpaths of a path as ``(points, closed)``; curves and arcs become short segments fine enough for ``scale`` device pixels per unit."""
    tokens = _tokens(d)
    subpaths: list[tuple[list[Point], bool]] = []
    current: list[Point] = []
    pos: Point = (0.0, 0.0)
    start: Point = (0.0, 0.0)
    last_control: Point | None = None
    last_kind = ''
    command = ''
    i = 0

    def finish(closed: bool) -> None:
        nonlocal current
        if len(current) >= 1:
            subpaths.append((current, closed))
        current = []

    def curve_steps(points: Sequence[Point]) -> int:
        length = sum(math.dist(points[k], points[k + 1]) for k in range(len(points) - 1)) * scale
        return max(6, min(96, int(length / 3) + 1))

    while i < len(tokens):
        token = tokens[i]
        if isinstance(token, str):
            command = token
            i += 1
            if command in 'Zz':
                if current:
                    current.append(start) if current[-1] != start else None
                    finish(True)
                    current = [start]
                    pos = start
                last_control, last_kind = None, 'Z'
                continue
        elif not command:
            i += 1
            continue
        upper = command.upper()
        need = _ARGS[upper]
        if upper == 'Z' or i + need > len(tokens) or any(isinstance(t, str) for t in tokens[i:i + need]):
            i += 1
            continue
        a = tokens[i:i + need]
        i += need
        rel = command.islower()
        ox, oy = pos if rel else (0.0, 0.0)
        if upper == 'M':
            if current:
                finish(False)
            pos = (a[0] + ox, a[1] + oy)
            start = pos
            current = [pos]
            command = 'l' if rel else 'L'          # further pairs after a moveto are linetos
            last_control, last_kind = None, 'M'
            continue
        if not current:
            current = [pos]
        if upper == 'L':
            pos = (a[0] + ox, a[1] + oy)
            current.append(pos)
            last_control, last_kind = None, 'L'
        elif upper == 'H':
            pos = (a[0] + (pos[0] if rel else 0.0), pos[1])
            current.append(pos)
            last_control, last_kind = None, 'L'
        elif upper == 'V':
            pos = (pos[0], a[0] + (pos[1] if rel else 0.0))
            current.append(pos)
            last_control, last_kind = None, 'L'
        elif upper in 'CS':
            if upper == 'C':
                c1 = (a[0] + ox, a[1] + oy)
                c2 = (a[2] + ox, a[3] + oy)
                end = (a[4] + ox, a[5] + oy)
            else:
                c1 = (2 * pos[0] - last_control[0], 2 * pos[1] - last_control[1]) if last_control and last_kind == 'C' else pos
                c2 = (a[0] + ox, a[1] + oy)
                end = (a[2] + ox, a[3] + oy)
            pts = [pos, c1, c2, end]
            current.extend(_bezier(pts, curve_steps(pts)))
            pos, last_control, last_kind = end, c2, 'C'
        elif upper in 'QT':
            if upper == 'Q':
                c1 = (a[0] + ox, a[1] + oy)
                end = (a[2] + ox, a[3] + oy)
            else:
                c1 = (2 * pos[0] - last_control[0], 2 * pos[1] - last_control[1]) if last_control and last_kind == 'Q' else pos
                end = (a[0] + ox, a[1] + oy)
            pts = [pos, c1, end]
            current.extend(_bezier(pts, curve_steps(pts)))
            pos, last_control, last_kind = end, c1, 'Q'
        elif upper == 'A':
            end = (a[5] + ox, a[6] + oy)
            current.extend(_arc(pos, a[0], a[1], a[2], bool(a[3]), bool(a[4]), end, max(2.0, max(abs(a[0]), abs(a[1])) * scale / 2)))
            if not current or current[-1] != end:
                current.append(end)
            pos, last_control, last_kind = end, None, 'A'
    if current:
        finish(False)
    return [(pts, closed) for pts, closed in subpaths if pts]


def _rounded_rect(x: float, y: float, w: float, h: float, rx: float, ry: float, scale: float) -> list[Point]:
    rx, ry = min(max(rx, 0.0), w / 2), min(max(ry, 0.0), h / 2)
    if rx <= 0 or ry <= 0:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    steps = max(3, min(24, int(max(rx, ry) * scale / 2) + 2))
    out: list[Point] = []
    for cx, cy, start in ((x + w - rx, y + ry, -90), (x + w - rx, y + h - ry, 0), (x + rx, y + h - ry, 90), (x + rx, y + ry, 180)):
        for k in range(steps + 1):
            angle = math.radians(start + 90 * k / steps)
            out.append((cx + rx * math.cos(angle), cy + ry * math.sin(angle)))
    return out


def _ellipse(cx: float, cy: float, rx: float, ry: float, scale: float) -> list[Point]:
    steps = max(16, min(240, int(max(rx, ry) * scale * 1.2) + 8))
    return [(cx + rx * math.cos(2 * math.pi * k / steps), cy + ry * math.sin(2 * math.pi * k / steps)) for k in range(steps)]


# -- fonts -----------------------------------------------------------------------------------------------------------------------------------------------
_font_lock = threading.Lock()


@lru_cache(maxsize=16)
def _font_bytes(category: str, italic: bool) -> tuple[bytes, frozenset[int]] | None:
    """A SBN font as TrueType bytes (the woff2 file decompressed) and the code points it holds, or None when the pack is not there."""
    try:
        from fontTools.ttLib import TTFont
        family = next((f for f in fonts.manifest()['families'] if f['category'] == category), None)
        if family is None:
            return None
        wanted = 'italic' if italic else 'normal'
        entry = next((f for f in family['files'] if f.get('style') == wanted), None) or family['files'][0]
        tt = TTFont(str(fonts.FONT_ROOT / entry['path']))
        tt.flavor = None
        data = io.BytesIO()
        tt.save(data)
        return data.getvalue(), frozenset((tt.getBestCmap() or {}))
    except Exception:                                       # noqa: BLE001 - a missing pack falls back to the bundled font
        return None


@lru_cache(maxsize=512)
def _font(category: str, italic: bool, logical: float, size: float, weight: float, text_key: str = ''):
    """A PIL font at ``size`` device pixels (``logical`` is the size before scaling, which sets the optical-size axis) for an SBN font category; ``text_key`` is only there
    so a string with a character the SBN font lacks gets the fallback font."""
    loaded = _font_bytes(category, italic)
    if loaded is not None and all(ord(c) in loaded[1] for c in text_key if c != ' '):
        font = ImageFont.truetype(io.BytesIO(loaded[0]), size=max(1.0, size))
        try:
            axes = font.get_variation_axes()
            values = []
            for axis in axes:
                name = axis['name'].decode() if isinstance(axis['name'], bytes) else str(axis['name'])
                low, high = axis['minimum'], axis['maximum']
                if 'eight' in name:
                    values.append(min(max(weight, low), high))
                elif 'ptical' in name:
                    values.append(min(max(logical, low), high))
                else:
                    values.append(axis['default'])
            font.set_variation_by_axes(values)
        except (OSError, KeyError, ValueError):
            pass
        return font
    name = 'Roboto-Bold.ttf' if weight >= 600 else 'Roboto-Regular.ttf'
    try:
        return ImageFont.truetype(str(_FALLBACK / name), size=max(1.0, size))
    except OSError:
        return ImageFont.load_default()


def _weight(value: Any) -> float:
    if isinstance(value, str):
        named = {'normal': 400.0, 'bold': 700.0, 'bolder': 800.0, 'lighter': 300.0}
        if value.lower() in named:
            return named[value.lower()]
    return min(900.0, max(100.0, _num(value, 400.0)))


# -- the canvas ------------------------------------------------------------------------------------------------------------------------------------------
class _Canvas:
    def __init__(self, width: int, height: int, background: tuple[int, int, int, int]) -> None:
        self.image = Image.new('RGBA', (width, height), background)
        self.width, self.height = width, height
        self.opaque = background[3] == 255

    def composite(self, mask: Image.Image, origin: tuple[int, int], colour: tuple[int, int, int], alpha: float) -> None:
        """Lay a colour through an L mask (at ``origin``) with an opacity."""
        if alpha <= 0:
            return
        box = (origin[0], origin[1], origin[0] + mask.width, origin[1] + mask.height)
        if alpha < 1:
            mask = mask.point(lambda v: int(v * alpha + 0.5))
        if self.opaque:                                    # over an opaque ground a mask-weighted paste is the same as compositing, and much cheaper
            self.image.paste(colour + (255,), box, mask)
            return
        layer = Image.new('RGBA', mask.size, colour + (255,))
        layer.putalpha(mask)
        region = self.image.crop(box)
        self.image.paste(Image.alpha_composite(region, layer), box)


class _Space:
    """Scene to canvas: the item transform, then the scene's origin and the device scale."""

    def __init__(self, origin: Point, scale: float) -> None:
        self.origin, self.scale = origin, scale
        self.matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    def use(self, matrix: Any) -> None:
        if isinstance(matrix, Sequence) and len(matrix) == 6:
            self.matrix = tuple(_num(v, 0.0) for v in matrix)       # type: ignore[assignment]
        else:
            self.matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)

    @property
    def unit(self) -> float:
        """Device pixels per scene unit under the current transform (the square root of its determinant)."""
        a, b, c, d = self.matrix[:4]
        return self.scale * math.sqrt(abs(a * d - b * c)) or self.scale

    @property
    def angle(self) -> float:
        return math.degrees(math.atan2(self.matrix[1], self.matrix[0]))

    def point(self, x: float, y: float) -> Point:
        a, b, c, d, e, f = self.matrix
        return ((a * x + c * y + e - self.origin[0]) * self.scale, (b * x + d * y + f - self.origin[1]) * self.scale)

    def points(self, pts: Sequence[Point]) -> list[Point]:
        return [self.point(x, y) for x, y in pts]


def _extent(points: Sequence[Point], pad: float) -> tuple[int, int, int, int]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (math.floor(min(xs) - pad), math.floor(min(ys) - pad), math.ceil(max(xs) + pad) + 1, math.ceil(max(ys) + pad) + 1)


def _within(box: tuple[int, int, int, int], limit: tuple[int, int, int, int]) -> tuple[int, int, int, int] | None:
    left, top, right, bottom = max(box[0], limit[0]), max(box[1], limit[1]), min(box[2], limit[2]), min(box[3], limit[3])
    return (left, top, right, bottom) if right > left and bottom > top else None


# -- fills and strokes -----------------------------------------------------------------------------------------------------------------------------------
def _scan(draw: ImageDraw.ImageDraw, size: tuple[int, int], polys: Sequence[Sequence[Point]], evenodd: bool) -> None:
    """Fill closed contours into an L mask by scanline: a pixel is inside when its centre is (winding number not zero, or an odd number of crossings).

    PIL's own polygon fill is inclusive of its edges and rounds them, which makes a shape larger by up to a pixel; sampling at pixel centres makes the mask exact.
    """
    if len(polys) == 1 and len(polys[0]) == 4:                                  # an axis-aligned box (a rect, a grid line) is one rectangle of pixels
        xs, ys = {round(p[0], 6) for p in polys[0]}, {round(p[1], 6) for p in polys[0]}
        if len(xs) == 2 and len(ys) == 2:
            left, right = math.ceil(min(xs) - 0.5), math.ceil(max(xs) - 0.5) - 1
            top, bottom = math.ceil(min(ys) - 0.5), math.ceil(max(ys) - 0.5) - 1
            left, top, right, bottom = max(left, 0), max(top, 0), min(right, size[0] - 1), min(bottom, size[1] - 1)
            if right >= left and bottom >= top:
                draw.rectangle((left, top, right, bottom), fill=255)
            return
    edges = []
    for poly in polys:
        n = len(poly)
        if n < 3:
            continue
        for i in range(n):
            (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
            if y0 != y1:
                edges.append((min(y0, y1), max(y0, y1), x0, y0, x1, y1, 1 if y1 > y0 else -1))
    if not edges:
        return
    edges.sort()
    top = max(0, math.floor(edges[0][0] - 0.5))
    bottom = min(size[1] - 1, math.ceil(max(e[1] for e in edges) - 0.5))
    active: list[tuple] = []
    nxt = 0
    for y in range(top, bottom + 1):
        yc = y + 0.5
        while nxt < len(edges) and edges[nxt][0] <= yc:
            active.append(edges[nxt])
            nxt += 1
        active = [e for e in active if yc < e[1]]
        if not active:
            continue
        crossings = sorted((e[2] + (yc - e[3]) * (e[4] - e[2]) / (e[5] - e[3]), e[6]) for e in active)
        winding = 0
        for k in range(len(crossings) - 1):
            winding += crossings[k][1]
            inside = (k % 2 == 0) if evenodd else winding != 0
            if inside:
                left, right = math.ceil(crossings[k][0] - 0.5), math.ceil(crossings[k + 1][0] - 0.5) - 1
                left, right = max(left, 0), min(right, size[0] - 1)
                if right >= left:
                    draw.line(((left, y), (right, y)), fill=255)


def _fill_mask(polys: Sequence[Sequence[Point]], box: tuple[int, int, int, int], evenodd: bool) -> Image.Image:
    """The L mask of a filled shape in ``box``."""
    size = (box[2] - box[0], box[3] - box[1])
    mask = Image.new('L', size, 0)
    _scan(ImageDraw.Draw(mask), size, [[(x - box[0], y - box[1]) for x, y in poly] for poly in polys], evenodd)
    return mask


def _dashes(points: Sequence[Point], closed: bool, pattern: Sequence[float]) -> list[list[Point]]:
    """A polyline cut into the dashes of a pattern (lengths in device pixels)."""
    pts = list(points) + ([points[0]] if closed and points[0] != points[-1] else [])
    out: list[list[Point]] = []
    index, remaining, drawing = 0, pattern[0], True
    run: list[Point] = [pts[0]] if pts else []
    for a, b in zip(pts, pts[1:]):
        length = math.dist(a, b)
        if length == 0:
            continue
        travelled = 0.0
        while length - travelled > remaining:
            travelled += remaining
            t = travelled / length
            cut = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if drawing:
                run.append(cut)
                out.append(run)
                run = []
            else:
                run = [cut]
            drawing = not drawing
            index = (index + 1) % len(pattern)
            remaining = pattern[index]
        remaining -= length - travelled
        if drawing:
            run.append(b)
    if drawing and len(run) > 1:
        out.append(run)
    return out


def _disc(x: float, y: float, radius: float) -> list[Point]:
    steps = max(8, min(48, int(radius * 3)))
    return [(x + radius * math.cos(2 * math.pi * k / steps), y + radius * math.sin(2 * math.pi * k / steps)) for k in range(steps)]


def _stroke_mask(subpaths: Sequence[tuple[list[Point], bool]], box: tuple[int, int, int, int], width: float, pattern: Sequence[float], cap: str) -> Image.Image:
    """The mask of strokes: each segment is a quad of the line's width, joins and round caps are discs (a thin line needs none: its wedges are under a pixel)."""
    size = (box[2] - box[0], box[3] - box[1])
    mask = Image.new('L', size, 0)
    draw = ImageDraw.Draw(mask)
    half = max(width, 0.5) / 2
    for points, closed in subpaths:
        local = [(x - box[0], y - box[1]) for x, y in points]
        runs = _dashes(local, closed, pattern) if pattern else [local + ([local[0]] if closed and len(local) > 2 and local[0] != local[-1] else [])]
        for run in runs:
            run = [p for k, p in enumerate(run) if k == 0 or p != run[k - 1]]
            if len(run) == 1:
                if cap == 'round':
                    _scan(draw, size, [_disc(run[0][0], run[0][1], half)], False)
                continue
            if cap == 'square' and not closed:
                run = list(run)
                for end, near in ((0, 1), (-1, -2)):
                    dx, dy = run[end][0] - run[near][0], run[end][1] - run[near][1]
                    norm = math.hypot(dx, dy) or 1.0
                    run[end] = (run[end][0] + dx / norm * half, run[end][1] + dy / norm * half)
            quads = []
            for (x0, y0), (x1, y1) in zip(run, run[1:]):
                norm = math.hypot(x1 - x0, y1 - y0)
                nx, ny = -(y1 - y0) / norm * half, (x1 - x0) / norm * half
                quads.append([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])
            for quad in quads:                                                   # each on its own: the union of the quads, not their parity
                _scan(draw, size, [quad], False)
            discs = [p for p in run[1:-1]] if half > 1.5 else []
            if cap == 'round' and not closed:
                discs += [run[0], run[-1]]
            for x, y in discs:
                _scan(draw, size, [_disc(x, y, half)], False)
    return mask


def _dash_pattern(value: Any, unit: float) -> list[float]:
    if value in (None, '', 'none'):
        return []
    try:
        numbers = [float(v) for v in re.split(r'[\s,]+', str(value).strip()) if v]
    except ValueError:
        return []
    if not numbers or any(n < 0 for n in numbers) or sum(numbers) <= 0:
        return []
    if len(numbers) % 2:
        numbers *= 2
    return [max(n * unit, 0.01) for n in numbers]


def _paint_shape(canvas: _Canvas, space: _Space, subpaths: Sequence[tuple[list[Point], bool]], paint: Mapping[str, Any], clip: tuple[int, int, int, int]) -> None:
    """Fill then stroke subpaths given in scene units."""
    if not subpaths:
        return
    device = [(space.points(points), closed) for points, closed in subpaths]
    fill = _colour(paint.get('fill', '#000000'))
    stroke = _colour(paint.get('stroke'))
    width = _num(paint.get('stroke-width'), 1.0) * space.unit
    everything = [p for points, _closed in device for p in points]
    if not everything or any(not math.isfinite(c) for p in everything for c in p):
        return
    group = _fraction(paint, 'opacity')
    if fill is not None:
        box = _within(_extent(everything, 1), clip)
        if box and any(len(points) >= 3 for points, _ in device):
            mask = _fill_mask([points for points, _ in device], box, str(paint.get('fill-rule') or 'nonzero') == 'evenodd')
            canvas.composite(mask, (box[0], box[1]), fill[:3], fill[3] * group * _fraction(paint, 'fill-opacity'))
    if stroke is not None and width > 0:
        box = _within(_extent(everything, width / 2 + 2), clip)
        if box:
            mask = _stroke_mask(device, box, width, _dash_pattern(paint.get('stroke-dasharray'), space.unit), str(paint.get('stroke-linecap') or 'butt'))
            canvas.composite(mask, (box[0], box[1]), stroke[:3], stroke[3] * group * _fraction(paint, 'stroke-opacity'))


# -- primitives ------------------------------------------------------------------------------------------------------------------------------------------
def _box_of(bounds: Any) -> tuple[float, float, float, float]:
    return painter._box(bounds if isinstance(bounds, Mapping) else {})


def _draw_text(canvas: _Canvas, space: _Space, primitive: Mapping[str, Any], clip: tuple[int, int, int, int]) -> None:
    runs = [r for r in primitive.get('runs') or () if isinstance(r, Mapping)]
    if not runs:
        return
    first = runs[0].get('style') or {}
    rotate = _num(first.get('rotate'), 0.0)
    turn = rotate + space.angle
    ox, oy = space.point(_num(runs[0].get('x'), 0.0), _num(runs[0].get('y'), 0.0))
    for run in runs:
        style = run.get('style') or {}
        colour = _colour(style.get('fill', '#000000'))
        if colour is None:
            continue
        size = _num(style.get('font-size'), DEFAULT_SIZE) * space.unit
        if size <= 0:
            continue
        category = fonts.KEYS.get(str(run.get('fontKey') or fonts.DEFAULT_KEY), fonts.KEYS[fonts.DEFAULT_KEY])
        italic = str(style.get('font-style') or '') in ('italic', 'oblique')
        weight = _weight(style.get('font-weight'))
        anchor = str(style.get('text-anchor') or 'start')
        underline = 'underline' in str(style.get('text-decoration') or '')
        strike = 'line-through' in str(style.get('text-decoration') or '')
        alpha = colour[3] * _fraction(style, 'opacity')
        x0, y0 = _num(run.get('x'), 0.0), _num(run.get('y'), 0.0)
        for index, line in enumerate(str(run.get('text', '')).split(LINE_BREAK)):
            if not line.strip() and not (underline or strike):
                continue
            font = _font(category, italic, _num(style.get('font-size'), DEFAULT_SIZE), size, weight, line)
            length = font.getlength(line)
            gx, gy = space.point(x0, y0 + index * _num(style.get('font-size'), DEFAULT_SIZE) * LINE_HEIGHT)
            shift = -length if anchor == 'end' else -length / 2 if anchor == 'middle' else 0.0
            ascent, descent = font.getmetrics()
            pad = int(size) + 4
            # the line is drawn on its own mask around its baseline origin, turned about the run's first point when rotated, then laid on the canvas
            reach = int(length + abs(shift) + size * 2 + pad) if turn else int(length + pad)
            if turn:
                dx, dy = gx - ox, gy - oy
                rad = math.radians(turn)
                cx, cy = ox + dx * math.cos(rad) - dy * math.sin(rad), oy + dx * math.sin(rad) + dy * math.cos(rad)
                limit = reach + size * 2
                box = _within((math.floor(cx - limit), math.floor(cy - limit), math.ceil(cx + limit), math.ceil(cy + limit)), clip)
            else:
                box = _within((math.floor(gx + shift - pad), math.floor(gy - ascent - pad), math.ceil(gx + shift + length + pad), math.ceil(gy + descent + pad)), clip)
            if box is None:
                continue
            if not turn:
                mask = Image.new('L', (box[2] - box[0], box[3] - box[1]), 0)
                draw = ImageDraw.Draw(mask)
                lx, ly = gx + shift - box[0], gy - box[1]
                draw.text((lx, ly), line, font=font, fill=255, anchor='ls')
                if underline:
                    draw.rectangle((lx, ly + size * 0.12, lx + length, ly + size * 0.12 + max(1.0, size / 14)), fill=255)
                if strike:
                    draw.rectangle((lx, ly - size * 0.3, lx + length, ly - size * 0.3 + max(1.0, size / 14)), fill=255)
            else:
                side = int(math.ceil(max(length, size) + size * 2 + abs(shift))) * 2 + 8
                scratch = Image.new('L', (side, side), 0)
                draw = ImageDraw.Draw(scratch)
                lx, ly = side / 2 + shift, side / 2
                draw.text((lx, ly), line, font=font, fill=255, anchor='ls')
                if underline:
                    draw.rectangle((lx, ly + size * 0.12, lx + length, ly + size * 0.12 + max(1.0, size / 14)), fill=255)
                if strike:
                    draw.rectangle((lx, ly - size * 0.3, lx + length, ly - size * 0.3 + max(1.0, size / 14)), fill=255)
                turned = scratch.rotate(-turn, resample=Image.BICUBIC, center=(side / 2, side / 2))
                mask = Image.new('L', (box[2] - box[0], box[3] - box[1]), 0)
                mask.paste(turned, (int(round(cx - side / 2 - box[0])), int(round(cy - side / 2 - box[1]))))
            canvas.composite(mask, (box[0], box[1]), colour[:3], alpha)


def _draw_image(canvas: _Canvas, space: _Space, primitive: Mapping[str, Any], clip: tuple[int, int, int, int]) -> None:
    x, y, w, h = _box_of(primitive.get('bounds'))
    href = str(primitive.get('href') or '')
    picture = None
    if href.startswith('data:image/') and ';base64,' in href:
        try:
            picture = Image.open(io.BytesIO(base64.b64decode(href.split(';base64,', 1)[1]))).convert('RGBA')
        except Exception:                                   # noqa: BLE001 - an unreadable picture is a missing asset
            picture = None
    if picture is None:
        _paint_shape(canvas, space, [([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True)], {'fill': painter.MISSING_IMAGE['fill'], 'stroke': painter.MISSING_IMAGE['stroke']}, clip)
        return
    corners = space.points([(x, y), (x + w, y + h)])
    cw, ch = corners[1][0] - corners[0][0], corners[1][1] - corners[0][1]
    if cw <= 0 or ch <= 0 or picture.width == 0 or picture.height == 0:
        return
    fit = min(cw / picture.width, ch / picture.height)                       # preserveAspectRatio xMidYMid meet
    tw, th = max(1, int(round(picture.width * fit))), max(1, int(round(picture.height * fit)))
    picture = picture.resize((tw, th), Image.LANCZOS)
    px, py = int(round(corners[0][0] + (cw - tw) / 2)), int(round(corners[0][1] + (ch - th) / 2))
    box = _within((px, py, px + tw, py + th), clip)
    if box is None:
        return
    part = picture.crop((box[0] - px, box[1] - py, box[2] - px, box[3] - py))
    region = canvas.image.crop(box)
    canvas.image.paste(Image.alpha_composite(region, part), box)


def _draw_primitive(canvas: _Canvas, space: _Space, primitive: Mapping[str, Any], clip: tuple[int, int, int, int]) -> None:
    kind = primitive.get('kind')
    paint = primitive.get('paint') if isinstance(primitive.get('paint'), Mapping) else {}
    scale = space.unit
    if kind == 'path':
        _paint_shape(canvas, space, flatten_path(str(primitive.get('d', '')), scale), paint, clip)
    elif kind == 'rect':
        x, y, w, h = _box_of(primitive.get('bounds'))
        rx = ry = float(painter.RECT_RADIUS)
        if 'rx' in paint or 'ry' in paint:
            rx = _num(paint.get('rx', paint.get('ry')), painter.RECT_RADIUS)
            ry = _num(paint.get('ry', paint.get('rx')), painter.RECT_RADIUS)
        rest = {k: v for k, v in paint.items() if k not in ('rx', 'ry')}
        _paint_shape(canvas, space, [(_rounded_rect(x, y, w, h, rx, ry, scale), True)], rest, clip)
    elif kind == 'ellipse':
        x, y, w, h = _box_of(primitive.get('bounds'))
        rest = {k: v for k, v in paint.items() if k not in ('rx', 'ry')}
        _paint_shape(canvas, space, [(_ellipse(x + w / 2, y + h / 2, w / 2, h / 2, scale), True)], rest, clip)
    elif kind == 'text':
        _draw_text(canvas, space, primitive, clip)
    elif kind == 'image':
        _draw_image(canvas, space, primitive, clip)


# -- the scene -------------------------------------------------------------------------------------------------------------------------------------------
def render_image(scene: Mapping[str, Any], *, width_px: int = 960, paper: bool = True) -> Image.Image:
    """The scene as a PIL image ``width_px`` wide (the height follows the scene's aspect ratio): RGB on the paper colour, or RGBA on a clear ground without paper."""
    x, y, width, height = painter.scene_bounds(scene)
    if width <= 0 or height <= 0:
        raise ValueError('the scene has no area to draw')
    out_w = max(1, int(width_px))
    out_h = max(1, int(round(out_w * height / width)))
    while out_w * out_h > MAX_OUTPUT_PIXELS and out_w > 16:
        out_w, out_h = out_w // 2, max(1, out_h // 2)
    factor = SUPERSAMPLE
    while factor > 1 and out_w * out_h * factor * factor > MAX_CANVAS_PIXELS:
        factor -= 1
    background = (0, 0, 0, 0)
    if paper:
        shade = _colour(painter.paper_colour(scene)) or (255, 255, 255, 1.0)
        background = (shade[0], shade[1], shade[2], 255)
    canvas = _Canvas(out_w * factor, out_h * factor, background)
    space = _Space((x, y), out_w * factor / width)
    full = (0, 0, canvas.width, canvas.height)
    for item in scene.get('items') or ():
        if not isinstance(item, Mapping):
            continue
        space.use(item.get('transform'))
        clip = full
        cut = item.get('clip')
        if isinstance(cut, Mapping):
            cx, cy, cw, ch = _box_of(cut)
            clip = _within((math.floor((cx - x) * space.scale), math.floor((cy - y) * space.scale), math.ceil((cx + cw - x) * space.scale), math.ceil((cy + ch - y) * space.scale)), full)
            if clip is None:
                continue
        for primitive in item.get('primitives') or ():
            if isinstance(primitive, Mapping):
                _draw_primitive(canvas, space, primitive, clip)
    image = canvas.image
    if factor > 1:
        image = image.resize((out_w, out_h), Image.BOX)
    return image.convert('RGB') if paper else image


def render_png(scene: Mapping[str, Any], *, width_px: int = 960, paper: bool = True) -> bytes:
    """The scene as PNG bytes, ``width_px`` wide. With ``paper`` the ground is the view's paper colour (opaque); without it the ground is transparent."""
    buffer = io.BytesIO()
    render_image(scene, width_px=width_px, paper=paper).save(buffer, 'PNG', optimize=True)
    return buffer.getvalue()
