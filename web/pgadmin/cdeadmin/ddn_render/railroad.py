##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Railroad syntax diagrams (``rendering-railroad.md``): each rule is a track read left to right, built from the rule's syntax text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Sequence

from . import parse, relations
from .sequence import INK, _fmt, _label, _line

PROFILES = ('railroad.syntax@1',)
PAD = 20.0
RAIL_INK = '#334155'


@dataclass
class Node:
    kind: str                       # terminal, rule, sequence, choice, optional, zeroOrMore, oneOrMore
    text: str = ''
    items: Sequence['Node'] = ()
    item: 'Node | None' = None


class RailError(Exception):
    pass


def parse_syntax(source: str) -> tuple[Node | None, str | None]:
    """The tree of a syntax text, or (None, message)."""
    tokens: list[tuple[str, str]] = []
    i = 0
    while i < len(source):
        c = source[i]
        if c.isspace():
            i += 1
            continue
        if c in '\'"':
            end = source.find(c, i + 1)
            if end < 0:
                return None, 'An unclosed quoted terminal'
            if end == i + 1:
                return None, 'An empty quoted terminal'
            tokens.append(('terminal', source[i + 1:end]))
            i = end + 1
            continue
        m = re.match(r'[A-Za-z_][\w-]*', source[i:])
        if m:
            tokens.append(('name', m.group(0)))
            i += len(m.group(0))
            continue
        if c in '|?*+()':
            tokens.append((c, c))
            i += 1
            continue
        return None, 'Unexpected character "%s"' % c
    pos = [0]

    def peek() -> str | None:
        return tokens[pos[0]][0] if pos[0] < len(tokens) else None

    def alternatives() -> Node:
        items = [sequence()]
        while peek() == '|':
            pos[0] += 1
            items.append(sequence())
        return items[0] if len(items) == 1 else Node('choice', items=items)

    def sequence() -> Node:
        items: list[Node] = []
        while pos[0] < len(tokens) and peek() not in ('|', ')'):
            items.append(item())
        return items[0] if len(items) == 1 else Node('sequence', items=items)

    def item() -> Node:
        node = atom()
        suffix = peek()
        if suffix in ('?', '*', '+'):
            pos[0] += 1
            return Node({'?': 'optional', '*': 'zeroOrMore', '+': 'oneOrMore'}[suffix], item=node)
        return node

    def atom() -> Node:
        if pos[0] >= len(tokens):
            raise RailError('An item is missing at the end')
        kind, value = tokens[pos[0]]
        if kind == 'terminal':
            pos[0] += 1
            return Node('terminal', text=value)
        if kind == 'name':
            pos[0] += 1
            return Node('rule', text=value)
        if kind == '(':
            pos[0] += 1
            inner = alternatives()
            if peek() != ')':
                raise RailError('A ( is not closed')
            pos[0] += 1
            return inner
        raise RailError('"%s" cannot start an item' % value)

    try:
        node = alternatives()
        if pos[0] < len(tokens):
            raise RailError('"%s" is not expected here' % tokens[pos[0]][1])
        return node, None
    except RailError as e:
        return None, str(e)


def size(node: Node) -> tuple[float, float, float]:
    """(width, up, down)."""
    if node.kind in ('terminal', 'rule'):
        return relations.label_width(node.text, 12) + 16, 12.0, 12.0
    if node.kind == 'sequence':
        s = [size(i) for i in node.items]
        if not s:
            return 14.0, 0.0, 0.0
        return sum(x[0] for x in s) + (len(s) - 1) * 14, max(x[1] for x in s), max(x[2] for x in s)
    if node.kind == 'choice':
        s = [size(i) for i in node.items]
        return max(x[0] for x in s) + 2 * PAD, s[0][1], s[0][2] + sum(x[1] + x[2] + 12 for x in s[1:])
    w, up, down = size(node.item)                                                                # type: ignore[arg-type]
    if node.kind == 'optional':
        return w + 2 * PAD, up + 12, down
    if node.kind == 'zeroOrMore':
        return w + 2 * PAD, up + 12, down + 12
    return w + 2 * PAD, up, down + 12


def _rounded(x: float, y: float, w: float, h: float, r: float, fill: str, stroke: str) -> dict[str, Any]:
    r = min(r, w / 2, h / 2)
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (_fmt(x + r), _fmt(y), _fmt(x + w - r), _fmt(x + w), _fmt(y), _fmt(x + w), _fmt(y + r), _fmt(y + h - r), _fmt(x + w), _fmt(y + h), _fmt(x + w - r), _fmt(y + h),
            _fmt(x + r), _fmt(x), _fmt(y + h), _fmt(x), _fmt(y + h - r), _fmt(y + r), _fmt(x), _fmt(y), _fmt(x + r), _fmt(y)))
    return {'kind': 'path', 'd': d, 'paint': {'fill': fill, 'stroke': stroke, 'stroke-width': 1.5}}


def draw(node: Node, x: float, y: float, out: list[dict[str, Any]]) -> None:
    w, up, down = size(node)

    def seg(a: tuple[float, float], b: tuple[float, float]) -> None:
        out.append(_line(a, b, RAIL_INK, 1.5))

    if node.kind in ('terminal', 'rule'):
        term = node.kind == 'terminal'
        out.append(_rounded(x, y - 12, w, 24, 12, '#ecfdf5', '#047857') if term else
                   {'kind': 'rect', 'bounds': {'x': x, 'y': y - 12, 'width': w, 'height': 24}, 'paint': {'fill': '#eff6ff', 'stroke': '#1d4ed8', 'stroke-width': 1.5}})
        label = _label(node.text, x + w / 2, y + 4, 12, 'middle')
        if term:
            label['runs'][0]['style']['font-family'] = 'monospace'
        out.append(label)
        return
    if node.kind == 'sequence':
        if not node.items:
            seg((x, y), (x + w, y))
            return
        cx = x
        for i, it in enumerate(node.items):
            if i:
                seg((cx, y), (cx + 14, y))
                cx += 14
            draw(it, cx, y, out)
            cx += size(it)[0]
        return
    if node.kind == 'choice':
        by, right = y, x + w
        for i, it in enumerate(node.items):
            iw, iu, idn = size(it)
            if i:
                by += size(node.items[i - 1])[2] + 12 + iu
                seg((x + PAD / 2, y), (x + PAD / 2, by))
                seg((right - PAD / 2, by), (right - PAD / 2, y))
            seg((x + PAD / 2 if i else x, by), (x + PAD, by))
            draw(it, x + PAD, by, out)
            seg((x + PAD + iw, by), (right - PAD / 2 if i else right, by))
        return
    iw, iu, idn = size(node.item)                                                                # type: ignore[arg-type]
    right = x + w
    seg((x, y), (x + PAD, y))
    draw(node.item, x + PAD, y, out)                                                             # type: ignore[arg-type]
    seg((x + PAD + iw, y), (right, y))
    if node.kind != 'oneOrMore':
        top = y - iu - 12
        seg((x + PAD / 2, y), (x + PAD / 2, top))
        seg((x + PAD / 2, top), (right - PAD / 2, top))
        seg((right - PAD / 2, top), (right - PAD / 2, y))
    if node.kind != 'optional':
        low = y + idn + 12
        seg((right - PAD / 2, y), (right - PAD / 2, low))
        seg((right - PAD / 2, low), (x + PAD / 2, low))
        seg((x + PAD / 2, low), (x + PAD / 2, y))
        ax, ay = x + w / 2, low
        out.append({'kind': 'path', 'd': 'M%s,%sL%s,%sL%s,%s' % (_fmt(ax + 4), _fmt(ay - 4), _fmt(ax), _fmt(ay), _fmt(ax + 4), _fmt(ay + 4)),
                    'paint': {'fill': 'none', 'stroke': RAIL_INK, 'stroke-width': 1.5}})


def _bar(x: float, base: float) -> dict[str, Any]:
    return _line((x, base - 8), (x, base + 8), RAIL_INK, 2)


def build(rules: Sequence[parse.Record], notes: Sequence[parse.Record], note_height: dict[str, float]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    left = 24.0
    name_col = max([80.0] + [relations.label_width(str(r.props.get('title') or r.id), 14) + 12 for r in rules])
    start = left + name_col
    y, right = 64.0, start
    for r in rules:
        title = str(r.props.get('title') or r.id)
        props = r.props.get('properties')
        syntax = props.get('syntax') if isinstance(props, dict) else None
        node, error = parse_syntax(syntax) if isinstance(syntax, str) and syntax else (Node('sequence'), None)
        node = node or Node('sequence')
        w, up, down = size(node)
        base = y + up + 6
        prims: list[dict[str, Any]] = [_label(title, left, base + 5, 14)]
        prims[0]['runs'][0]['style']['font-weight'] = 600
        prims += [_bar(start, base), _bar(start + 5, base), _line((start + 5, base), (start + 20, base), RAIL_INK, 1.5)]
        draw(node, start + 20, base, prims)
        end = start + 20 + w
        prims += [_line((end, base), (end + 15, base), RAIL_INK, 1.5), _bar(end + 15, base), _bar(end + 20, base)]
        if error:
            prims.append(_label('syntax error: ' + error, start + 30, base + 26, 11))
        height = up + down + 12 + (20 if error else 0)
        items.append({'target': r.id, 'layer': 'content', 'bounds': {'x': left, 'y': y, 'width': end + 20 - left, 'height': height}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims})
        right = max(right, end + 20)
        y += height + 28
    ny = 64.0
    for n in notes:
        h = note_height.get(n.id) or 80.0
        items.append({'target': n.id, 'layer': 'content', 'bounds': {'x': right + 40, 'y': ny, 'width': 220.0, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0],
                      'primitives': [{'kind': 'rect', 'bounds': {'x': right + 40, 'y': ny, 'width': 220.0, 'height': h}, 'paint': {'fill': '#fff7d6', 'stroke': '#d4b84a', 'stroke-width': 1}}]})
        ny += h + 20
    return items
