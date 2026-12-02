##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Standalone SVG of a display or a dashboard, drawn on the host (docs/ANALYTICS_MODULE.md AN-DLV-08; owner direction 2026-12-02).

An embed shows a picture, not an application: no script of the dashboard runs in the frame, and the browser is given finished vector graphics.  Every
chart type is covered: the ones ``bi_chart_marks`` computes, plus bar, line, area, pie, table and metric here.  Text is escaped; nothing from the data is
ever put into markup unescaped.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence
from xml.sax.saxutils import escape, quoteattr

from pgadmin.cdeadmin.design_store import bi_chart_marks as m

CARD_W, CARD_H = 960.0, 540.0
GRID_COLUMNS, CELL_W, CELL_H, GAP = 24, 40.0, 36.0, 8.0
THEMES = {'light': {'bg': '#ffffff', 'ink': '#0f172a', 'muted': '#64748b', 'line': '#e2e8f0'},
          'dark': {'bg': '#0f172a', 'ink': '#e2e8f0', 'muted': '#94a3b8', 'line': '#334155'}}


def chart_marks(chart_type: str, rows: Sequence[Sequence[Any]], settings: Mapping | None, w: float, h: float) -> list[dict]:
    """The marks of any chart type in a body of ``w`` by ``h``."""
    settings = dict(settings or {})
    drawn = m.compute_marks(chart_type, rows, settings, w, h)
    if drawn is not None:
        return drawn
    rows = [list(r) if isinstance(r, (list, tuple)) else [r] for r in (rows or [])]
    w, h = max(120.0, float(w)), max(56.0, float(h))
    if not rows:
        return [m._text(w / 2, h / 2, 'No data', anchor='middle', fill=m.MUTED)]
    items = m._pairs(rows)
    if chart_type == 'pie':
        return m._donut(items, w, h, settings, inner=0)
    if chart_type in ('metric', 'kpi'):
        return m._number(items, w, h, settings)
    if chart_type == 'table':
        head = max(len(r) for r in rows)
        step = min(24.0, (h - 4) / max(1, min(len(rows), 40)))
        out = []
        for i, r in enumerate(rows[:int(h // max(step, 1))]):
            y = 4 + (i + 1) * step
            out.append(m._line(0, y, w, y))
            cell_w = w / max(1, head)
            for c, v in enumerate(r[:head]):
                out.append(m._text(c * cell_w + 4, y - 7, m._short('' if v is None else str(v), max(4, int(cell_w / 6.5))), size=11, anchor='start'))
        return out
    values = [v for _, v in items]
    if chart_type in ('line', 'area'):
        plot = m._Plot(w, h, *m._scale(values, settings))
        out = plot.grid(settings)
        slot = (plot.x1 - plot.x0) / max(1, len(items))
        pts = [(plot.x0 + i * slot + slot / 2, plot.y(v)) for i, (_, v) in enumerate(items)]
        colour = m._colour(settings, 0)
        if len(pts) > 1:
            d = 'M ' + ' L '.join(f'{x:.1f} {y:.1f}' for x, y in pts)
            if chart_type == 'area':
                out.append(m._path(d + f' L {pts[-1][0]:.1f} {plot.y(0):.1f} L {pts[0][0]:.1f} {plot.y(0):.1f} Z', fill=colour, opacity=0.18))
            out.append(m._path(d, stroke=colour, width=2))
        out += [m._circle(x, y, 3.2, colour, label=items[i][0], value=items[i][1]) for i, (x, y) in enumerate(pts)]
        out += [m._text(x, h - 10, m._short(items[i][0], 10), size=9.5, fill=m.MUTED, anchor='middle') for i, (x, _) in enumerate(pts)]
        return out
    return m._bars(items, w, h, settings)                    # bar, and anything else a bar can honestly show


def _el(mark: Mapping, theme: Mapping) -> str:
    k = mark['kind']
    if k == 'rect':
        return (f'<rect x="{mark["x"]}" y="{mark["y"]}" width="{mark["w"]}" height="{mark["h"]}" rx="{mark.get("rx", 0)}" fill={quoteattr(str(mark["fill"]))}/>')
    if k == 'circle':
        return (f'<circle cx="{mark["cx"]}" cy="{mark["cy"]}" r="{mark["r"]}" fill={quoteattr(str(mark["fill"]))} opacity="{mark.get("opacity", 1)}"/>')
    if k == 'path':
        return (f'<path d={quoteattr(str(mark["d"]))} fill={quoteattr(str(mark["fill"]))} stroke={quoteattr(str(mark["stroke"]))} '
                f'stroke-width="{mark.get("width", 2)}" opacity="{mark.get("opacity", 1)}" stroke-linejoin="round"/>')
    if k == 'line':
        stroke = theme['line'] if mark['stroke'] == m.GRID else mark['stroke']
        dash = f' stroke-dasharray={quoteattr(str(mark["dash"]))}' if mark.get('dash') else ''
        return f'<line x1="{mark["x1"]}" y1="{mark["y1"]}" x2="{mark["x2"]}" y2="{mark["y2"]}" stroke={quoteattr(str(stroke))} stroke-width="{mark.get("width", 1)}"{dash}/>'
    if k == 'text':
        fill = theme['ink'] if mark['fill'] == m.INK else theme['muted'] if mark['fill'] == m.MUTED else mark['fill']
        return (f'<text x="{mark["x"]}" y="{mark["y"]}" font-size="{mark["size"]}" fill={quoteattr(str(fill))} text-anchor={quoteattr(str(mark["anchor"]))} '
                f'font-weight="{mark["weight"]}">{escape(str(mark["text"]))}</text>')
    return ''


def card_svg(title: str, chart_type: str, rows: Sequence[Sequence[Any]], settings: Mapping | None, *, width: float = CARD_W, height: float = CARD_H,
             theme: str = 'light', show_title: bool = True, border: bool = True, x: float = 0, y: float = 0, nested: bool = False) -> str:
    """One chart card as an SVG fragment (a ``<g>``), or a whole ``<svg>`` when it is not nested."""
    palette = THEMES.get(theme, THEMES['light'])
    head = 34.0 if show_title and title else 6.0
    marks = chart_marks(chart_type, rows, settings, width - 24, height - head - 14)
    body = ''.join(_el(mark, palette) for mark in marks)
    frame = f'<rect width="{width}" height="{height}" rx="8" fill={quoteattr(palette["bg"])} stroke={quoteattr(palette["line"])} stroke-width="{1.5 if border else 0}"/>'
    caption = f'<text x="14" y="22" font-size="13" font-weight="700" fill={quoteattr(palette["ink"])}>{escape(title[:120])}</text>' if show_title and title else ''
    group = f'<g transform="translate({x} {y})">{frame}{caption}<g transform="translate(12 {head})">{body}</g></g>'
    if nested:
        return group
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img" aria-label={quoteattr(title[:120] or "chart")}>{group}</svg>')


def text_svg(text: str, width: float, height: float, x: float, y: float, theme: str = 'light') -> str:
    palette = THEMES.get(theme, THEMES['light'])
    lines = [ln.lstrip('# ').rstrip() for ln in str(text or '').splitlines() if ln.strip()][:int(max(1, (height - 12) // 18))]
    inner = ''.join(f'<text x="12" y="{22 + i * 18}" font-size="{13 if i == 0 else 12}" font-weight="{700 if i == 0 else 400}" fill={quoteattr(palette["ink"])}>'
                    f'{escape(ln[:max(10, int(width // 7))])}</text>' for i, ln in enumerate(lines))
    return f'<g transform="translate({x} {y})"><rect width="{width}" height="{height}" rx="8" fill={quoteattr(palette["bg"])} stroke={quoteattr(palette["line"])}/>{inner}</g>'


def dashboard_svg(title: str, cards: Sequence[Mapping], theme: str = 'light', show_title: bool = True, border: bool = True) -> str:
    """A dashboard as one SVG: each card at its place on the 24-column grid.  ``cards`` are ``{x, y, w, h, kind, title, chart_type, rows, settings, markdown}``."""
    palette = THEMES.get(theme, THEMES['light'])
    top = 30.0 if show_title and title else 0.0
    parts, bottom, right = [], top, 0.0
    for card in cards:
        cx, cy = card['x'] * (CELL_W + GAP), top + card['y'] * (CELL_H + GAP) / 1.0
        cw, ch = card['w'] * CELL_W + (card['w'] - 1) * GAP, card['h'] * CELL_H + (card['h'] - 1) * GAP
        if card['kind'] == 'text':
            parts.append(text_svg(card.get('markdown') or '', cw, ch, cx, cy, theme))
        else:
            parts.append(card_svg(card.get('title') or '', card.get('chart_type') or 'table', card.get('rows') or [], card.get('settings'), width=cw, height=ch,
                                  theme=theme, show_title=True, border=border, x=cx, y=cy, nested=True))
        bottom, right = max(bottom, cy + ch), max(right, cx + cw)
    width, height = max(right, 320.0), max(bottom, 120.0) + 6
    heading = f'<text x="2" y="20" font-size="16" font-weight="700" fill={quoteattr(palette["ink"])}>{escape(title[:160])}</text>' if show_title and title else ''
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'font-family="system-ui, -apple-system, Segoe UI, sans-serif" role="img" aria-label={quoteattr(title[:120] or "dashboard")}>'
            f'<rect width="{width}" height="{height}" fill={quoteattr(palette["bg"])}/>{heading}{"".join(parts)}</svg>')


__all__ = ['card_svg', 'dashboard_svg', 'chart_marks', 'text_svg']
