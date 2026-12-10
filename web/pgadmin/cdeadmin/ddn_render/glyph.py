##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The glyph of an element in a profile view: the box a profile draws for a participant, a node or a block.

Only the core-card glyph (a role without a dot: application, service, object, record, entity, table, term) is drawn here; it is what the reference scenes of the
sequence diagrams show. The glyphs of the profile roles are drawn as the same card (diagnostic ``glyph-drawn-as-card``) until their chapters are written.
Text widths in a glyph are the estimate ``characters x size x 0.6``, not the font measurement (as the reference does).
"""

from __future__ import annotations

from typing import Any

from .card import CardSpec, scale_icon

INK = '#1f2933'


def _wrap(text: str, width: float, size: float, weight_clip: bool = False) -> list[str]:
    words = text.split()
    if not words:
        return ['']
    lines: list[str] = []
    for word in words:
        trial = (lines[-1] + ' ' + word) if lines else word
        if lines and len(trial) * size * 0.6 > width:
            lines.append(word)
        elif lines:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines


def core_card(spec: CardSpec, x: float, y: float, w: float, h: float) -> list[dict[str, Any]]:
    stroke = spec.border or spec.symbol
    width = 1.5
    if spec.shape == 'card':
        r = 5.0
        d = ('M%s %sH%sQ%s %s %s %sV%sQ%s %s %s %sH%sQ%s %s %s %sV%sQ%s %s %s %sZ'
             % (_f(x + r), _f(y), _f(x + w - r), _f(x + w), _f(y), _f(x + w), _f(y + r), _f(y + h - r), _f(x + w), _f(y + h), _f(x + w - r), _f(y + h), _f(x + r),
                _f(x), _f(y + h), _f(x), _f(y + h - r), _f(y + r), _f(x), _f(y), _f(x + r), _f(y)))
        d = d.replace('V%s Q' % '', 'V')
        outline = {'kind': 'path', 'd': d, 'paint': {'fill': spec.fill, 'stroke': stroke, 'stroke-width': width}}
    else:
        outline = {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': {'fill': spec.fill, 'stroke': stroke, 'stroke-width': width}}
    prims = [outline]
    if spec.shape == 'frame':
        prims.append({'kind': 'rect', 'bounds': {'x': x + 5, 'y': y + 5, 'width': w - 10, 'height': h - 10}, 'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': 0.7,
                                                                                                                       'stroke-dasharray': '3 3'}})
    for d in spec.icon:
        prims.append({'kind': 'path', 'd': scale_icon(d, x + 10, y + 10, 19), 'paint': {'fill': 'none', 'stroke': stroke, 'stroke-width': 1.52, 'stroke-linecap': 'round',
                                                                                          'stroke-linejoin': 'round'}})
    code = spec.code
    available = max(8.0, w - 20)
    code_width = len(code) * 9 * 0.6
    type_width = max(min(max(20.0, code_width), max(20.0, min(96.0, available * 0.32))), min(available * 0.5, max((len(t) for t in code.split()), default=0) * 9 * 0.6))
    offset = 10 + type_width + 12
    title_width = max(8.0, w - 10 - offset)
    for i, line in enumerate(_wrap(code, type_width, 9)):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': x + 10, 'y': y + 38 + 9 + i * 11, 'fontKey': 'sans', 'style': {'font-size': 9, 'fill': INK, 'font-weight': 600}}]})
    lines = _wrap(spec.title, title_width, 15)
    for i, line in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': line, 'x': x + offset + title_width / 2, 'y': y + h / 2 + (i - (len(lines) - 1) / 2) * 18 + 5, 'fontKey': 'sans',
                                                'style': {'font-size': 15, 'fill': INK, 'text-anchor': 'middle', 'font-weight': 600}}]})
    return prims


def _f(v: float) -> str:
    text = ('%.3f' % v).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'
