##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The shape of each element role (DDN rendering part 3, ``rendering-shapes.md``).

The per-role geometry is data that DDN generates from its reference code: every number of every primitive written as ``c + kw*w + kh*h`` of the box width and height
(``reference/shapes.json``, vendored by the DDN intake as ``shape-formulas.json`` without the raw drawings). This module evaluates those formulas for a box and returns
the primitives in painting order. The numbers that are not of that form (a minimum, the actor figure) follow the rules of section 4 of the chapter; a role whose
rule this module does not implement raises :class:`ShapeUnsupported` rather than being drawn approximately.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path
from typing import Any, Mapping

REFERENCE_ROOT = Path(__file__).resolve().parents[2] / 'static' / 'vendor' / 'ddn' / 'current' / 'reference'
_TERM = re.compile(r'([+-]?)(\d*\.?\d+)?([wh])?')
_lock = threading.Lock()
_cache: dict[str, dict[str, Any]] = {}


class ShapeUnsupported(Exception):
    """The role is not a plain formula and no rule of section 4 of the shapes chapter is implemented for it."""


def evaluate(expression: Any, w: float, h: float) -> float:
    """A formula number: ``c``, ``kw``, ``kh`` or a sum of them (``-12+h``, ``5+0.5h``, ``w-0.25h``)."""
    if isinstance(expression, (int, float)):
        return float(expression)
    text = str(expression).replace(' ', '')
    total = 0.0
    position = 0
    while position < len(text):
        match = _TERM.match(text, position)
        if match is None or match.end() == position:
            raise ValueError('bad shape formula %r' % expression)
        sign, number, unit = match.groups()
        value = float(number) if number else 1.0
        if sign == '-':
            value = -value
        total += value * (w if unit == 'w' else h if unit == 'h' else 1.0)
        position = match.end()
    return total


def _fmt(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return '0' if text in ('', '-0') else text


def load(root: Path | None = None) -> dict[str, Any]:
    base = root or REFERENCE_ROOT
    with _lock:
        key = str(base)
        if key not in _cache:
            _cache[key] = json.loads((base / 'shape-formulas.json').read_text(encoding='utf-8'))
        return _cache[key]


def has_formulas(role: str, root: Path | None = None) -> bool:
    entry = load(root).get(role)
    return bool(entry and entry.get('formulas') and not entry.get('nonlinear'))


def _actor_numbers(w: float, h: float) -> dict[tuple[int, int], float]:
    """Section 4: the actor figure's numbers that are not plain formulas (the head's radius and centre, the arms' height)."""
    r = min(16.0, h / 6)
    yy = r + 5
    return {(0, 0): w / 2 - r, (0, 1): yy - r, (0, 2): 2 * r, (0, 3): 2 * r, (1, 1): yy + r, (2, 1): max(yy + r + 5, 0.4 * h), (2, 3): max(yy + r + 5, 0.4 * h)}


def _package_numbers(w: float, h: float) -> dict[tuple[int, int], float]:
    """Section 4: the package tab is ``min(90, 0.4 w)`` wide."""
    return {(1, 2): min(90.0, 0.4 * w)}


def _fact_type_numbers(w: float, h: float) -> dict[tuple[int, int], float]:
    """The two role boxes of an ORM fact type share the width left after the 12 pixel margins, up to 80 each. The chapter does not state this rule: it is read from
    the reference numbers (63 and 63 at a 150 box, 80 and 80 at a 240 box) and is reported to DDN as an open point."""
    segment = min(80.0, (w - 24) / 2)
    return {(1, 2): segment, (2, 0): 12 + segment, (2, 2): segment}


RULES = {'uml.package': _package_numbers, 'orm.facttype': _fact_type_numbers}


def draw(role: str, w: float, h: float, *, fill: str | None = None, stroke: str | None = None, root: Path | None = None) -> list[dict[str, Any]]:
    """The primitives of a role's shape in a box of ``w`` by ``h`` whose top-left corner is the origin; ``fill`` and ``stroke`` replace the role's own colours."""
    entry = load(root).get(role)
    if not entry or not entry.get('formulas'):
        raise ShapeUnsupported('role %s has no formula shape (a core card or a role the table does not hold)' % role)
    special: dict[tuple[int, int], float] = {}
    if entry.get('nonlinear'):
        if role in RULES:
            special = RULES[role](w, h)
        elif _is_actor(entry):
            special = _actor_numbers(w, h)
        else:
            raise ShapeUnsupported('role %s has numbers that depend on a minimum or on text (shapes chapter section 4) and no rule is implemented for it' % role)
    out: list[dict[str, Any]] = []
    for index, formula in enumerate(entry['formulas']):
        numbers = [special.get((index, i)) if expression is None else evaluate(expression, w, h) for i, expression in enumerate(formula['numbers'])]
        if any(n is None for n in numbers):
            raise ShapeUnsupported('role %s: a number of primitive %d has no rule' % (role, index))
        paint = dict(formula.get('paint') or {})
        if fill is not None and paint.get('fill') not in (None, 'none'):
            paint['fill'] = fill
        elif fill is None and stroke is not None and paint.get('fill') not in (None, 'none') and paint.get('fill') == paint.get('stroke'):
            paint['fill'] = stroke                                              # a filled marker follows the colour
        if stroke is not None and paint.get('stroke') not in (None, 'none'):
            paint['stroke'] = stroke
        kind = formula['kind']
        if kind == 'path':
            values = iter(numbers)
            d = re.sub('#', lambda _: _fmt(next(values)), formula['d'])
            out.append({'kind': 'path', 'd': d, 'paint': paint})
        elif kind in ('rect', 'ellipse'):
            x, y, bw, bh = numbers
            out.append({'kind': kind, 'bounds': {'x': x, 'y': y, 'width': bw, 'height': bh}, 'paint': paint})
        elif kind == 'text':
            runs = []
            for i, (text, style) in enumerate(formula['text']):
                runs.append({'text': text, 'x': numbers[2 * i], 'y': numbers[2 * i + 1], 'style': dict(style)})
            out.append({'kind': 'text', 'runs': runs})
        else:
            raise ShapeUnsupported('unknown primitive kind %s' % kind)
    return out


def _is_actor(entry: Mapping[str, Any]) -> bool:
    """The actor figure: a head ellipse then four lines, then a label (the silhouette of ``uml.actor``, ``c4.person``, ``vsm.operator``)."""
    formulas = entry['formulas']
    return len(formulas) == 6 and formulas[0]['kind'] == 'ellipse' and all(f['kind'] == 'path' for f in formulas[1:5]) and formulas[5]['kind'] == 'text'
