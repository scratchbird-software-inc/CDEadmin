##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Charts for a report (docs/REPORTING.md RP-TPL-07, RP-D30): a chart block that embeds an Analytics display is drawn here as a picture.

**This is a server-side drawing of the common chart types, not Analytics' own drawing.** Analytics draws its charts in the browser (the shared DDN
viewer); a report is made on the host and has to carry a picture, so the types below are drawn again here with PIL: bar and row (horizontal bar), line and
trend, area, pie and donut, scatter and bubble (as points), and the single-number types (metric, kpi, number, gauge, progress). A display of any other type
(heatmap, boxplot, treemap, funnel, histogram, timeline, pivot, table, ...) is **not drawn**: the report shows the framed "Chart unavailable" note with
its reason and the alternative text. The picture follows the display's mapping (x, y, series) and its colour, number format and axis titles; the rows are
the ones the display's own result policy lets the person see (``bi_jobs.runner.display_table``).


TEMPORARY (owner decision, 2026-12-06): this PIL drawing is a stopgap. Remove it as soon as Robin has a server-side DDN rendering engine; report charts then render through that engine.
"""

from __future__ import annotations

import io
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

from .preview import SourceUnavailable

DRAWN = ('bar', 'row', 'line', 'trend', 'area', 'pie', 'donut', 'scatter', 'bubble', 'metric', 'kpi', 'number', 'gauge', 'progress')
PALETTE = ('#2563eb', '#dc2626', '#059669', '#d97706', '#7c3aed', '#0891b2', '#db2777', '#65a30d', '#475569', '#ea580c', '#0d9488', '#9333ea')
MAX_CATEGORIES = 30
MAX_SERIES = 8
BASE_WIDTH = 960


def _font(size: int, bold: bool = False):
    from PIL import ImageFont
    root = Path(__file__).resolve().parents[2] / 'static' / 'fonts'
    path = root / ('Roboto-Bold.ttf' if bold else 'Roboto-Regular.ttf')
    try:
        return ImageFont.truetype(str(path), size)
    except OSError:
        return ImageFont.load_default()


def _number(value: Any):
    try:
        return float(str(value).replace(',', ''))
    except (TypeError, ValueError):
        return None


def _fmt(value: float, options: Mapping | None = None) -> str:
    fmt = (options or {}).get('number_format') or {}
    decimals = fmt.get('decimals')
    if decimals is None:
        decimals = 0 if abs(value) >= 100 or value == int(value) else 2
    text = '{:,.{d}f}'.format(value, d=int(decimals))
    if fmt.get('percent'):
        text += '%'
    return '%s%s%s' % (fmt.get('prefix', ''), text, fmt.get('suffix', ''))


def _shorten(draw, text: str, font, limit: int) -> str:
    text = str(text)
    if draw.textlength(text, font=font) <= limit:
        return text
    while text and draw.textlength(text + '…', font=font) > limit:
        text = text[:-1]
    return text + '…'


def _series(columns: Sequence[str], rows: Sequence[Sequence[Any]], mapping: Mapping) -> tuple[list[str], dict[str, list[float | None]]]:
    """Categories and one list of numbers per series from the mapping (x, y, series); without a mapping the first column is the category and the rest are series."""
    names = list(columns)
    x = mapping.get('x') if mapping.get('x') in names else names[0]
    y_cols = [mapping['y']] if mapping.get('y') in names else [n for n in names if n != x and any(_number(r[names.index(n)]) is not None for r in rows)]
    if not y_cols:
        raise SourceUnavailable('the display has no numeric column to draw')
    xi = names.index(x)
    series_col = mapping.get('series') if mapping.get('series') in names else None
    categories: list[str] = []
    data: dict[str, dict[str, float | None]] = {}
    for row in rows:
        cat = str(row[xi])
        if cat not in categories:
            categories.append(cat)
        if series_col:
            label = str(row[names.index(series_col)])
            data.setdefault(label, {})[cat] = _number(row[names.index(y_cols[0])])
        else:
            for col in y_cols:
                data.setdefault(col, {})[cat] = _number(row[names.index(col)])
    if len(categories) > MAX_CATEGORIES:
        categories = categories[:MAX_CATEGORIES]
    keys = list(data)[:MAX_SERIES]
    return categories, {k: [data[k].get(c) for c in categories] for k in keys}


def draw_chart(chart_type: str, columns: Sequence[str], rows: Sequence[Sequence[Any]], *, mapping: Mapping | None = None, options: Mapping | None = None,
               title: str = '', width_pct: int = 100) -> bytes:
    """The chart as PNG bytes, or ``SourceUnavailable`` saying why it cannot be drawn."""
    from PIL import Image, ImageDraw
    if chart_type not in DRAWN:
        raise SourceUnavailable('a %s chart is not drawn in reports yet' % chart_type)
    if not rows or not columns:
        raise SourceUnavailable('the display has no rows')
    mapping, options = dict(mapping or {}), dict(options or {})
    width = max(360, int(BASE_WIDTH * min(max(width_pct, 20), 100) / 100))
    height = int(width * 0.52)
    image = Image.new('RGB', (width, height), 'white')
    draw = ImageDraw.Draw(image)
    f_title, f_text, f_small = _font(max(15, width // 48), True), _font(max(12, width // 66)), _font(max(10, width // 80))
    ink, grid = '#1f2937', '#e5e7eb'
    top = 12
    if title:
        draw.text((14, top), _shorten(draw, title, f_title, width - 28), font=f_title, fill=ink)
        top += int(f_title.size * 1.8)
    if chart_type in ('metric', 'kpi', 'number', 'gauge', 'progress'):
        values = [v for v in (_number(r[len(columns) - 1]) for r in rows) if v is not None]
        if not values:
            raise SourceUnavailable('the display has no number to show')
        big = _font(int(height * 0.28), True)
        text = _fmt(values[0], options)
        draw.text(((width - draw.textlength(text, font=big)) / 2, height * 0.38), text, font=big, fill=options.get('color') or PALETTE[0])
        label = str(columns[len(columns) - 1])
        draw.text(((width - draw.textlength(label, font=f_text)) / 2, height * 0.38 + big.size * 1.3), label, font=f_text, fill='#52606d')
        return _png(image)
    if chart_type in ('pie', 'donut'):
        categories, series = _series(columns, rows, mapping)
        values = [max(v or 0.0, 0.0) for v in next(iter(series.values()))]
        total = sum(values)
        if total <= 0:
            raise SourceUnavailable('the display has nothing to divide into a pie')
        size = min(height - top - 20, width // 2)
        box = (30, top + 6, 30 + size, top + 6 + size)
        start = -90.0
        for i, v in enumerate(values):
            sweep = 360.0 * v / total
            if sweep > 0:
                draw.pieslice(box, start, start + sweep, fill=PALETTE[i % len(PALETTE)], outline='white')
            start += sweep
        if chart_type == 'donut':
            pad = size * 0.28
            draw.ellipse((box[0] + pad, box[1] + pad, box[2] - pad, box[3] - pad), fill='white')
        lx, ly = box[2] + 30, top + 10
        for i, (cat, v) in enumerate(zip(categories, values)):
            draw.rectangle((lx, ly + 3, lx + 12, ly + 15), fill=PALETTE[i % len(PALETTE)])
            draw.text((lx + 20, ly), _shorten(draw, '%s  %s (%.0f%%)' % (cat, _fmt(v, options), 100 * v / total), f_text, width - lx - 40), font=f_text, fill=ink)
            ly += int(f_text.size * 1.6)
            if ly > height - 20:
                break
        return _png(image)
    # axes charts
    if chart_type in ('scatter', 'bubble'):
        names = list(columns)
        xi = names.index(mapping['x']) if mapping.get('x') in names else 0
        yi = names.index(mapping['y']) if mapping.get('y') in names else (1 if len(names) > 1 else 0)
        points = [(_number(r[xi]), _number(r[yi])) for r in rows]
        points = [(a, b) for a, b in points if a is not None and b is not None]
        if not points:
            raise SourceUnavailable('the display has no numeric points to draw')
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        cats, series = None, {names[yi]: ys}
        xmin, xmax = min(xs), max(xs) or 1.0
    else:
        cats, series = _series(columns, rows, mapping)
        xmin = xmax = None
    all_values = [v for vals in series.values() for v in vals if v is not None]
    if not all_values:
        raise SourceUnavailable('the display has no numbers to draw')
    low = min(0.0, min(all_values)) if chart_type != 'scatter' and chart_type != 'bubble' else min(all_values)
    high = max(all_values)
    low = options.get('y_min', low)
    high = options.get('y_max', high)
    if high == low:
        high = low + 1.0
    left, right, bottom = 70, 24, 46
    horizontal = chart_type == 'row'
    plot = (left, top + 10, width - right, height - bottom - (len(series) > 1 and 18 or 0))
    x0, y0, x1, y1 = plot
    for i in range(6):
        v = low + (high - low) * i / 5
        yy = y1 - (y1 - y0) * i / 5
        draw.line((x0, yy, x1, yy), fill=grid)
        draw.text((x0 - 8 - draw.textlength(_fmt(v, options), font=f_small), yy - 7), _fmt(v, options), font=f_small, fill='#52606d')
    draw.line((x0, y0, x0, y1), fill='#9ca3af')
    draw.line((x0, y1, x1, y1), fill='#9ca3af')
    colours = [options.get('color') or PALETTE[0]] + list(PALETTE[1:]) if len(series) == 1 else list(PALETTE)

    def ypos(v):
        return y1 - (y1 - y0) * (v - low) / (high - low)
    if cats is None:                                  # scatter and bubble
        for a, b in points:
            px = x0 + (x1 - x0) * ((a - xmin) / ((xmax - xmin) or 1))
            draw.ellipse((px - 4, ypos(b) - 4, px + 4, ypos(b) + 4), fill=colours[0])
        return _png(image)
    n, k = len(cats), len(series)
    slot = (x1 - x0) / max(n, 1)
    for si, (name, values) in enumerate(series.items()):
        col = colours[si % len(colours)]
        if chart_type in ('bar', 'row'):
            bw = max(2, slot * 0.7 / k)
            for i, v in enumerate(values):
                if v is None:
                    continue
                bx = x0 + slot * i + slot * 0.15 + bw * si
                draw.rectangle((bx, min(ypos(v), ypos(0)), bx + bw, max(ypos(v), ypos(0))), fill=col)
                if options.get('show_values', True) and n * k <= 12:
                    label = _fmt(v, options)
                    draw.text((bx + bw / 2 - draw.textlength(label, font=f_small) / 2, ypos(v) - 14), label, font=f_small, fill=ink)
        else:
            pts = [(x0 + slot * i + slot / 2, ypos(v)) for i, v in enumerate(values) if v is not None]
            if chart_type == 'area' and len(pts) > 1:
                draw.polygon([(pts[0][0], y1)] + pts + [(pts[-1][0], y1)], fill=_tint(col))
            if len(pts) > 1:
                draw.line(pts, fill=col, width=3)
            for px, py in pts:
                draw.ellipse((px - 3, py - 3, px + 3, py + 3), fill=col)
    step = max(1, math.ceil(n / 12))
    for i, cat in enumerate(cats):
        if i % step:
            continue
        label = _shorten(draw, cat, f_small, int(slot * step) - 4)
        draw.text((x0 + slot * i + slot / 2 - draw.textlength(label, font=f_small) / 2, y1 + 8), label, font=f_small, fill='#52606d')
    if k > 1:
        lx = x0
        for si, name in enumerate(series):
            draw.rectangle((lx, height - 24, lx + 10, height - 14), fill=colours[si % len(colours)])
            label = _shorten(draw, name, f_small, 160)
            draw.text((lx + 14, height - 26), label, font=f_small, fill=ink)
            lx += 30 + int(draw.textlength(label, font=f_small))
    for key, spot in (('x_title', (x0 + (x1 - x0) / 2, height - 16)), ('y_title', (6, y0 - 4))):
        if options.get(key) and not (key == 'x_title' and k > 1):
            text = str(options[key])[:60]
            draw.text((spot[0] - (draw.textlength(text, font=f_small) / 2 if key == 'x_title' else 0), spot[1]), text, font=f_small, fill='#52606d')
    return _png(image)


def _tint(hex_colour: str) -> tuple[int, int, int]:
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(c + (255 - c) * 0.72) for c in (r, g, b))  # type: ignore[return-value]


def _png(image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, 'PNG', optimize=True)
    return buffer.getvalue()


def chart_for_block(display: Mapping, columns: Sequence[str], rows: Sequence[Sequence[Any]], block: Mapping) -> bytes:
    """The picture for a chart block: the display's type, mapping and options over the rows the person may see, at the block's width."""
    return draw_chart(display.get('chart_type', 'table'), columns, rows, mapping=display.get('mapping'), options=display.get('options'),
                      title=display.get('title') or display.get('name') or '', width_pct=int(block.get('width', 100)))
