##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Shared by the quadrant chart, the Cynefin framework, the packet layout, the block grid and the git history.

The selection of the view, text that must fit a box, the arrows, the notes beside the picture and the list of what has no place in it. The rules documents of these types give
no sizes for the notes and the lists: a note is the native card with its own size, 24 right of the picture and 20 apart, and a list is set in lines of 20. Text is measured
with the font. An arrow is an open arrowhead at the target and carries its title; an arrow without a title carries nothing (an id is not a title)."""

from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, NamedTuple, Sequence

from . import card, edges, fonts, parse
from . import proc_kit_quality as kit
from .proc_support import clean_text

LEFT, TOP = 32.0, 64.0
NOTE_GAP, NOTE_STEP = 24.0, 20.0
LIST_LINE, LIST_SIZE, LIST_ROWS = 20.0, 12.0, 12
FRAME, CAPTION_ONLY = edges.FRAME_ROLES              # connectors run through both; captions may stand in the first and keep off the second
MUTED, ERROR = '#475569', '#b91c1c'
Box = tuple[float, float, float, float]


class Chosen(NamedTuple):
    elements: list[parse.Record]
    relations: list[parse.Record]
    notes: list[parse.Record]
    appearance: dict[str, Mapping[str, Any]]


def chosen(view: parse.Record, document: Mapping[str, Any]) -> Chosen:
    """What the view shows, in source order. A view that lists nothing shows everything; one whose list is written empty (a new diagram) shows nothing."""
    include = (view.props.get('selection') or {}).get('include') if isinstance(view.props.get('selection'), Mapping) else None
    listed = isinstance(include, Mapping)
    ids = {i.get('id') if isinstance(i, Mapping) else i for i in include.get('items') or []} if listed else set()
    records = [r for r in document['records'] if r.kind in ('element', 'relation') and (not listed or r.id in ids)]
    return Chosen([r for r in records if r.kind == 'element' and r.role != 'note'], [r for r in records if r.kind == 'relation'],
                  [r for r in records if r.kind == 'element' and r.role == 'note'], {u['target']: u['props'] for u in view.uses})


def card_spec(record: parse.Record, found: Chosen, view: parse.Record) -> card.CardSpec:
    """The colours, font and title of an element, as the native card resolves them."""
    from . import scene
    return scene._card_spec(record, found.appearance.get(record.id, {}), view.props, None)


def issue(code: str, severity: str, message: str, target: str) -> dict[str, Any]:
    return {'code': code, 'severity': severity, 'message': message, 'target': target}


def option_text(view: parse.Record, name: str) -> str:
    return clean_text(kit.option(view, name))


def whole(value: Any) -> int | None:
    """A whole number, written as a number or as text (the cells of a data table are often quoted); None for anything else."""
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str):
        value = value.strip()
        return int(value) if value.isascii() and value.lstrip('-').isdigit() and len(value) < 16 and value.rfind('-') <= 0 else None
    return value if isinstance(value, int) else None


def members(record: parse.Record) -> list[str]:
    block = record.props.get('members')
    out = []
    for entry in (block.get('items') if isinstance(block, Mapping) else None) or []:
        ident = entry
        if isinstance(entry, Mapping):
            ident = entry.get('id') or (entry.get('definition') or {}).get('id') if isinstance(entry.get('definition') or {}, Mapping) else None
        if isinstance(ident, str):
            out.append(ident)
    return out


# ---- text ---------------------------------------------------------------------------------------------------------------------------------------------------

def width_of(text: str, size: float, weight: float = 400, font: str = 'sans') -> float:
    return fonts.text_width(text, font, size, weight)


def cut(text: str, room: float, size: float, weight: float = 400, font: str = 'sans') -> str:
    return card.cut_with_ellipsis(text, room, lambda t: width_of(t, size, weight, font))


def lines_of(text: str, room: float, size: float, weight: float = 400, font: str = 'sans', most: int = 0) -> list[str]:
    """The text in lines no wider than ``room``; a word that is wider, and what is left after ``most`` lines, ends with an ellipsis."""
    out: list[str] = []
    for word in text.split():
        if out and width_of(out[-1] + ' ' + word, size, weight, font) <= room:
            out[-1] += ' ' + word
        else:
            out.append(word)
    dropped = bool(most) and len(out) > most
    out = out[:most] if dropped else out
    out = [cut(line, room, size, weight, font) for line in out]
    if dropped and not out[-1].endswith(card.ELLIPSIS):
        out[-1] = card.cut_with_ellipsis(out[-1], room, lambda t: width_of(t, size, weight, font), True)
    return out


def text_lines(lines: Sequence[str], x: float, first: float, size: float, step: float, font: str = 'sans', **style: Any) -> list[dict[str, Any]]:
    return [{'kind': 'text', 'runs': [{'text': line, 'x': x, 'y': first + n * step, 'fontKey': font, 'style': {'font-size': size, 'fill': kit.INK, **style}}]}
            for n, line in enumerate(lines)]


def centred_lines(lines: Sequence[str], box: Box, size: float, font: str = 'sans', **style: Any) -> list[dict[str, Any]]:
    """The lines in the middle of a box."""
    step = size * 1.25
    first = box[1] + box[3] / 2 - (len(lines) - 1) * step / 2 + size * 0.36
    return text_lines(lines, box[0] + box[2] / 2, first, size, step, font, **{'text-anchor': 'middle', **style})


def status_dot(spec: card.CardSpec, x: float, y: float) -> dict[str, Any]:
    """The design status of an element, as the native card shows it."""
    return {'kind': 'ellipse', 'bounds': {'x': x - 3.5, 'y': y - 3.5, 'width': 7.0, 'height': 7.0},
            'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'sbn-design-status': spec.status}}


def text_block(spec: card.CardSpec, box: Box, size: float, radius: float, most: int = 0) -> list[dict[str, Any]]:
    """A box with the title of an element in its middle and its status in the corner."""
    fill_dash = {'dashed': '6 4', 'dotted': '2 3'}.get(spec.border_style)
    lines = lines_of(spec.title, box[2] - 24, size, 600, spec.font, most)
    return [kit.rounded(*box, spec.fill, spec.border or spec.symbol, radius, spec.outline_width, fill_dash),
            *centred_lines(lines, box, size, spec.font, fill=spec.text_colour, **{'font-weight': 600}), status_dot(spec, box[0] + box[2] - 9, box[1] + 9)]


# ---- arrows -------------------------------------------------------------------------------------------------------------------------------------------------

def ends_of(relation: parse.Record) -> tuple[str, str] | None:
    return (relation.endpoints[0], relation.endpoints[1]) if len(relation.endpoints) >= 2 else None


def page_of(view: parse.Record) -> str:
    block = view.props.get('background')
    colour = block.get('color') if isinstance(block, Mapping) else None
    return colour if isinstance(colour, str) else '#ffffff'


def arrows(view: parse.Record, found: Chosen, nodes: Sequence[edges.Node], diagnostics: list[dict[str, Any]], defaults: Mapping[str, Any],
           routes: Mapping[str, Sequence[tuple[float, float]]] | None = None, taken: Iterable[Box] = (), edging: Iterable[Box] = ()) -> list[dict[str, Any]]:
    """The connectors of the view between the placed elements. ``defaults`` are the type's own layout settings, used where the view sets none; ``routes`` gives the whole line of
    a connector whose course the type fixes; ``taken`` are boxes (titles, tags, names) that captions and planned lines keep off, ``edging`` boxes only captions keep off."""
    profile = str(view.props.get('profile') or view.role)
    layout = view.props.get('layout')
    settings = {**view.props, 'layout': {**defaults, **(layout if isinstance(layout, Mapping) else {})}}
    placed = {n.id for n in nodes}
    numbered = kit.section({'metadata': view.props}, 'legend').get('mode') == 'numbers'          # the captions are then the numbers of the connectors in their order
    drawn: list[edges.Relation] = []
    for record in found.relations:
        ends = ends_of(record)
        if ends is None or ends[0] not in placed or ends[1] not in placed:
            diagnostics.append(issue('relation-end-not-drawn', 'warning', 'A connector is not drawn because one of its ends is not an item of this diagram', record.id))
            continue
        props = dict(record.props)
        look = dict(found.appearance.get(record.id, {}))
        own = props.get('properties') if isinstance(props.get('properties'), Mapping) else {}
        stroke = [s.get('stroke') for s in (props, look) if isinstance(s.get('stroke'), Mapping)]
        if 'target_mark' not in own and not any('target_mark' in s for s in stroke):
            props['properties'] = {**own, 'target_mark': 'open'}
        route = look.get('route') if isinstance(look.get('route'), Mapping) else {}
        if not numbered and not (props.get('title') or props.get('name') or route.get('callout')):
            look['label'] = {**(look.get('label') if isinstance(look.get('label'), Mapping) else {}), 'visible': False}
        fixed = None
        line = (routes or {}).get(record.id)
        if line and not route.get('via'):
            fixed = (line[0], line[-1])
            look['route'] = {**route, 'routing': 'straight', 'via': {'items': [{'x': x, 'y': y} for x, y in line[1:-1]]}}
        drawn.append(edges.Relation(record.id, record.role, ends[0], ends[1], props, look, ends=fixed))
    if not numbered:                                                            # lines with a caption last, so a caption sees the others
        drawn.sort(key=lambda r: bool((r.appearance.get('label') or {}).get('visible', True)))
    blocks = [edges.Node('taken %d' % n, 'text', box) for n, box in enumerate(taken)]
    blocks += [edges.Node('edging %d' % n, CAPTION_ONLY, box) for n, box in enumerate(edging)]
    items, more = edges.draw_relations([*nodes, *blocks], drawn, profile=profile, view=settings, page=page_of(view))
    diagnostics.extend(more)
    return items


def around(box: Box) -> list[Box]:
    """Four wide bands outside a box, which keep a caption inside it."""
    x, y, w, h = box
    return [(x - 200, y, 200, h), (x + w, y, 200, h), (x, y - 40, w, 40), (x, y + h, w, 12)]            # a caption that fits nowhere goes under the lowest of them


# ---- beside and under the picture ---------------------------------------------------------------------------------------------------------------------------

def notes(view: parse.Record, found: Chosen, x: float, top: float) -> list[dict[str, Any]]:
    """The notes of the view under one another, each the native note card."""
    out = []
    y = top
    for record in found.notes:
        spec = card_spec(record, found, view)
        text = (record.props.get('content') or {}).get('text') if isinstance(record.props.get('content'), Mapping) else None
        if not spec.note and isinstance(text, str):
            spec.note = text
        drawn = card.card_item(spec, x, y)
        out.append(drawn)
        y += drawn['bounds']['height'] + NOTE_STEP
    return out


def listing(view: parse.Record, found: Chosen, entries: Sequence[tuple[parse.Record, str, bool]], x: float, top: float, room: float
            ) -> tuple[list[dict[str, Any]], list[edges.Node], float]:
    """The elements with no place in the picture, each with the reason in brackets (in red when it is an error): the items, their boxes and the bottom. More than twelve are
    set in as many columns as fit ``room``."""
    if not entries:
        return [], [], top
    texts = []
    for record, reason, wrong in entries:
        spec = card_spec(record, found, view)
        mark = ' (%s)' % reason
        name = cut(spec.title, max(80.0, room - 14 - width_of(mark, LIST_SIZE)), LIST_SIZE, 600, spec.font)
        texts.append((record, spec, name, mark, wrong, 14 + width_of(name, LIST_SIZE, 600, spec.font) + width_of(mark, LIST_SIZE) + 4))
    wide = max(t[5] for t in texts)
    columns = max(1, min(math.ceil(len(texts) / LIST_ROWS), int((room + 24) // (wide + 24))))
    rows = math.ceil(len(texts) / columns)
    items, nodes = [], []
    for n, (record, spec, name, mark, wrong, width) in enumerate(texts):
        lx, ly = x + (n // rows) * (wide + 24), top + (n % rows) * LIST_LINE
        colour = ERROR if wrong else MUTED
        prims = [kit.oval(lx, ly + 6.5, 7, 7, '#ffffff', colour, 1.2), *text_lines([name], lx + 14, ly + 14, LIST_SIZE, 0, spec.font, fill=spec.text_colour, **{'font-weight': 600}),
                 *text_lines([mark.strip()], lx + 14 + width_of(name + ' ', LIST_SIZE, 600, spec.font), ly + 14, LIST_SIZE, 0, fill=colour)]
        items.append(kit.item(record.id, kit.bounds(lx, ly, width, LIST_LINE), prims))
        nodes.append(edges.Node(record.id, record.role, (lx, ly, width, LIST_LINE)))
    return items, nodes, top + rows * LIST_LINE


def finished(view: parse.Record, found: Chosen, items: list[dict[str, Any]], top: float = TOP) -> tuple[list[dict[str, Any]], None]:
    """The picture with its notes to the right of it."""
    right = max((i['bounds']['x'] + i['bounds']['width'] for i in items), default=LEFT - NOTE_GAP)
    return items + notes(view, found, right + NOTE_GAP, top), None
