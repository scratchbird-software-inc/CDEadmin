##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the two Chebotko drawings (``proc_chebotko_conceptual``, ``proc_chebotko_logical``) share: the resolved cards, the members of an element, the bare
label estimate and the size of the view, which is at least as wide as its title (``rendering-chebotko-logical.md`` section 5), the title measured as it is
drawn."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import chen, fonts, frame, parse, vision
from . import proc_shared_lii as s
from .card import STATUS_FILL, STATUS_OTHER, CardSpec

TITLE_SIZE, TITLE_WEIGHT, TITLE_PAD = 24, 700, 40.0


def estimate(text: str, size: float) -> float:
    """The label estimate of the text alone, without the 8 of a label's box."""
    return s.estimate(text, size) - 8


def title_width(title: str) -> float:
    """The drawn title in its bold weight, word by word (the kerning of a comma or a full stop with the space after it is not counted)."""
    def width(text: str) -> float:
        return fonts.text_width(text, 'sans', TITLE_SIZE, TITLE_WEIGHT)
    return sum(map(width, title.split(' '))) + title.count(' ') * width(' ')


def framed(items: Sequence[dict[str, Any]], view: parse.Record) -> tuple[list[dict[str, Any]], tuple[float, float]]:
    """The items inside the margins of a view and the size of that view."""
    left, top = min(i['bounds']['x'] for i in items), min(i['bounds']['y'] for i in items)
    dx, dy = max(0.0, frame.MIN_LEFT - left), max(0.0, frame.MIN_TOP - top)
    moved = [frame._shift(i, dx, dy) for i in items] if dx or dy else list(items)
    right = max(i['bounds']['x'] + i['bounds']['width'] for i in moved)
    bottom = max(i['bounds']['y'] + i['bounds']['height'] for i in moved)
    return moved, (max(right + frame.RIGHT, title_width(str(view.props.get('title') or '')) + TITLE_PAD), bottom + frame.BOTTOM)


def card_specs(view: parse.Record, elements: Sequence[parse.Record]) -> dict[str, CardSpec]:
    """The resolved card of each element. A strict theme gives its surface and its line colour wherever the file chose no colour."""
    from . import scene
    looks = {u['target']: u['props'] for u in view.uses}
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    out = {}
    for e in elements:
        look = looks.get(e.id, {})
        spec = scene._card_spec(e, look, view.props, None)
        if theme is not None and theme.strict:
            for name, value, path in (('fill', theme.surface, ('background', 'color')), ('symbol', theme.rule, ('symbol', 'color'))):
                if not any(isinstance(s.deep(source, *path), str) for source in (e.props, look)):
                    setattr(spec, name, value)
        out[e.id] = spec
    return out


def status_dot(spec: CardSpec, x: float, y: float, width: float) -> dict[str, Any]:
    """The dot of the design status over the top right corner of a box."""
    return {'kind': 'ellipse', 'bounds': {'x': x + width - 10, 'y': y - 4, 'width': 8, 'height': 8},
            'paint': {'fill': STATUS_FILL.get(spec.status, STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1, 'sbn-design-status': spec.status}}


def members_of(record: parse.Record, elements: Mapping[str, parse.Record], by_parent: Mapping[str, Sequence[parse.Record]]) -> list[parse.Record]:
    """The member elements an element lists and that name no other parent, in their order; without any, the elements that name it as their parent."""
    out = []
    for m in chen._items(record.props.get('members')):
        e = elements.get(chen._id(m) or '')
        if e is not None and chen._parent_id(e) in (None, record.id):
            out.append(e)
    return out or list(by_parent.get(record.id, ()))


def parents(elements: Mapping[str, parse.Record]) -> dict[str, list[parse.Record]]:
    """The elements by the parent they name, read once."""
    out: dict[str, list[parse.Record]] = {}
    for e in elements.values():
        parent = chen._parent_id(e)
        if parent is not None and parent != e.id:
            out.setdefault(parent, []).append(e)
    return out


def title_of(record: parse.Record) -> str:
    return str(record.props.get('title') or record.props.get('name') or record.id)
