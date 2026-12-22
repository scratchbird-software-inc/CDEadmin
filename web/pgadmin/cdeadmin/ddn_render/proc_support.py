##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Helpers shared by the profile modules (text and number formatting, diagnostics, moving a drawn note, the sized note card, a line through a rectangle).

Each is a faithful port of the reference's helper of the same job; a module that needs one imports it from here, never from another profile's module."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_kit_quality as kit
from . import proc_shared_lii as s


def clean_text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return str(int(value)) if float(value).is_integer() else repr(float(value))
    return ''


def squash_text(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())


def make_issue(code: str, message: str, key: str | None, **flags: bool) -> dict[str, Any]:
    out: dict[str, Any] = {'code': code, 'severity': 'error' if flags.get('error') else 'warning', 'message': message, 'target': key}
    if flags.get('incomplete'):
        out['incomplete'] = True
    return out


def round2(v: float) -> float:
    return math.floor(v * 100 + 0.5) / 100


def num_text(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def wrap_text(text: str, limit: float, size: float) -> list[str]:
    lines: list[str] = []
    current = ''
    for word in text.split():
        if current and s.estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines


def widest_word(text: str, size: float) -> float:
    return max([0.0, *(math.ceil(s.estimate(w, size)) for w in text.split())])


def bold_label(text: str, x: float, y: float, size: float, **extra: Any) -> dict[str, Any]:
    return s.label(text, x, y, size, s.INK, **extra)


def move_prim(prim: dict[str, Any], dx: float, dy: float) -> dict[str, Any]:
    """The note's own drawing moves with the note: text, rectangles and ellipses by the difference of the places; other shapes stay."""
    if prim['kind'] == 'text':
        return {**prim, 'runs': [{**r, 'x': r['x'] + dx, 'y': r['y'] + dy} for r in prim['runs']]}
    if prim['kind'] in ('rect', 'ellipse'):
        b = prim['bounds']
        return {**prim, 'bounds': {**b, 'x': b['x'] + dx, 'y': b['y'] + dy}}
    return prim


def sized_note(note: parse.Record, appearance: Mapping[str, Any], view: parse.Record) -> tuple[list[dict[str, Any]], float] | None:
    """A note that has a declared size is the standard card laid out by the card chapter (width, lines, overflow), drawn as the plain note box at (0, 0); the ellipsis
    over the corner marks a title or body that does not fit."""
    from . import card as card_module, scene
    spec = scene._card_spec(note, appearance, view.props, None)
    if spec.width is None and spec.height is None:
        return None
    from . import fonts
    text = note.props.get('title')
    text = str(text) if isinstance(text, str) else note.id
    size = float(spec.size)
    measure = lambda value: fonts.text_width(value, spec.font, size, 600)
    n = card_module.layout(spec)
    w, h, offset = n['width'], n['height'], 14 + 26.0 + 12                  # the plain note's type column is 26 wide
    declared = spec.height if spec.height is not None else spec.tallest
    room = min(spec.tallest, declared) - (38 if spec.show_type else 22)
    max_lines = max(1, min(64, math.floor(room / (size * 1.25))))
    lines = card_module.cut_lines(text, max(20.0, w - 38 - 44), measure, max_lines, True)[0]
    prims = [s.box(0.0, 0.0, w, h, spec.fill, spec.border or spec.symbol, spec.outline_width)]
    for i, row in enumerate(lines):
        prims.append(s.label(row, offset, 18 + 0.8 * size + 1.25 * size * i, size, spec.text_colour, **{'font-weight': 600}))
    prims.append({'kind': 'ellipse', 'bounds': {'x': w - 17, 'y': 9, 'width': 7, 'height': 7},
                  'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if n['overflow']:
        prims.append(s.box(w - 26, h - 20, 24, 18, spec.fill, 'none', 0))
        prims.append(s.label(card_module.ELLIPSIS, w - 23, h - 7, 14, spec.text_colour))
    return prims, h


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def line_through(p: tuple[float, float], d: tuple[float, float], r: tuple[float, float, float, float]) -> tuple[float, float] | None:
    """The part of the line ``p + t d`` inside the rectangle (x, y, width, height), as (enter, exit)."""
    lo, hi = -math.inf, math.inf
    for o, v, a, b in ((p[0], d[0], r[0], r[0] + r[2]), (p[1], d[1], r[1], r[1] + r[3])):
        if abs(v) < 1e-9:
            if o < a or o > b:
                return None
        else:
            t1, t2 = (a - o) / v, (b - o) / v
            lo, hi = max(lo, min(t1, t2)), min(hi, max(t1, t2))
    return (lo, hi) if lo <= hi else None


def is_finite_number(v: Any) -> bool:
    return is_number(v) and math.isfinite(v)


def note_column(view: parse.Record, notes: Sequence[parse.Record], x: float, top: float) -> list[dict[str, Any]]:
    """Notes stand 24 right of the widest block, 220 wide and 20 apart; the note's own card is moved to its place (the reference moves text, rectangles and ellipses)."""
    from . import scene as host
    appearance = {u['target']: u['props'] for u in view.uses}
    out: list[dict[str, Any]] = []
    y = top
    for note in notes:
        prims, height = note_card(host._card_spec(note, appearance.get(note.id, {}), view.props, None), x, y)
        height = height or 80.0
        out.append(kit.item(note.id, kit.bounds(x, y, 220.0, height), prims))
        y += height + 20
    return out


def note_card(spec: Any, x: float, y: float) -> tuple[list[dict[str, Any]], float]:
    """The core card of a note (title 52 in, no type label): as ``proc_phases._core_note`` but a written size is kept, the title is cut to it and a cut shows the ellipsis chip."""
    from . import card
    size = float(spec.size)
    measure = card._measure(spec.font, size, 600)
    if spec.width is not None:
        width = float(spec.width)
    else:
        widest = max((measure(t) for t in spec.title.split(card.LINE_BREAK)), default=0.0)
        longest = max((measure(w) for w in card._words(spec.title.replace(card.LINE_BREAK, ' '))), default=0.0)
        width = min(spec.widest, max(248.0, min(360.0, widest + 86), longest + 86))
    room = min(spec.tallest, spec.height or spec.tallest) - 22
    lines, dropped, _cut = card.cut_lines(spec.title, max(20.0, width - 82), measure, max(1, min(64, math.floor(room / (size * 1.25)))), spec.width is not None or width >= spec.widest)
    header = max(40.0, 18 + len(lines) * size * 1.25)
    height = min(spec.tallest, float(spec.height)) if spec.height is not None else max(60.0, header + 8)
    prims: list[dict[str, Any]] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': spec.outline_width}}]
    for k, text in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': text, 'x': x + 52, 'y': y + 18 + 0.8 * size + 1.25 * size * k, 'fontKey': spec.font,
                                                'style': {'font-size': size, 'fill': spec.text_colour, 'font-weight': 600, **dict(spec.text_style)}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    if dropped or header > height:
        prims.append({'kind': 'rect', 'bounds': {'x': x + width - 26, 'y': y + height - 20, 'width': 24, 'height': 18}, 'paint': {'fill': spec.fill, 'stroke': 'none', 'stroke-width': 0}})
        prims.append({'kind': 'text', 'runs': [{'text': card.ELLIPSIS, 'x': x + width - 23, 'y': y + height - 7, 'fontKey': spec.font, 'style': {'font-size': 14, 'fill': spec.text_colour}}]})
    return prims, height


def js_text(value: Any) -> str:
    """JavaScript ``String(value)`` for what a document can hold."""
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e21:
        return str(int(value))
    return value if isinstance(value, str) else str(value)


def shown_number(value: float) -> str:
    """``monNumber``: at most 4 decimals, trailing zeros removed, never ``-0``."""
    text = ('%.4f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def range_fraction(value: float, rng: Mapping[str, float]) -> float:
    """``monFraction``: the position of a number on a gauge, 0 to 1, clamped."""
    return min(1.0, max(0.0, (round12(value) - round12(rng['min'])) / (round12(rng['max']) - round12(rng['min']))))


def round12(value: float) -> float:
    return float('%.12g' % value)
