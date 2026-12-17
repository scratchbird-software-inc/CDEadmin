##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the stage, phase and discipline diagrams share: PDCA, DMAIC and eight disciplines (``rendering-pdca.md``, ``rendering-dmaic.md``,
``rendering-eight-disciplines.md``).

Each of the three draws containers that name a place (``x_pdca.stage``, ``x_dmaic.phase``, ``x_eightd.discipline``) with the objects written under them as entries.
This module reads that input (which container is the place, which entries are in it, which are left over), counts text with the label estimate of
``rendering-labels.md`` section 2 (never the font), wraps it, builds the drawing primitives the reference draws them with (``graph-glyphs.ts``) and draws the notes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse, relations
from .sequence import _fmt

INK = '#1f2933'
SLATE = '#64748b'
LINE_GREY = '#94a3b8'
GREEN = '#15803d'
RED = '#dc2626'
Prim = dict[str, Any]


# ---- text -------------------------------------------------------------------------------------------------------------------------------------------------

def estimate(text: str, size: float) -> float:
    """The label estimate (section 2): a factor per character times the size, plus 8."""
    return relations.label_width(text, size)


def wrap(text: str, limit: float, size: float) -> list[str]:
    """Break at white space: a word is added while the estimate of the line stays within the limit; a word is never split; no words is one empty line."""
    lines: list[str] = []
    current = ''
    for word in text.split():
        if current and estimate(current + ' ' + word, size) > limit:
            lines.append(current)
            current = word
        else:
            current = current + ' ' + word if current else word
    if current:
        lines.append(current)
    return lines or ['']


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value == value and abs(value) != float('inf')


def figure(value: float) -> str:
    """The shortest decimal that reads back as the same number, with no thousands separator and no unit."""
    if float(value).is_integer():
        return str(int(value))
    return repr(float(value))


def text_of(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ''


# ---- primitives ---------------------------------------------------------------------------------------------------------------------------------------------

def _paint(fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': width}
    if dash:
        paint['stroke-dasharray'] = dash
    return paint


def label(text: str, x: float, y: float, size: float = 14, ink: str = INK, **extra: Any) -> Prim:
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': ink, **extra}}]}


def box(x: float, y: float, w: float, h: float, fill: str = '#fff', stroke: str = '#475569', width: float = 1.5, dash: str | None = None) -> Prim:
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': _paint(fill, stroke, width, dash)}


def oval(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1.5) -> Prim:
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': _paint(fill, stroke, width)}


def path(d: str, fill: str, stroke: str, width: float, dash: str | None = None) -> Prim:
    return {'kind': 'path', 'd': d, 'paint': _paint(fill, stroke, width, dash)}


def line(a: tuple[float, float], b: tuple[float, float], stroke: str = '#475569', width: float = 1.5, dash: str | None = None) -> Prim:
    return path('M%s,%sL%s,%s' % (_fmt(a[0]), _fmt(a[1]), _fmt(b[0]), _fmt(b[1])), 'none', stroke, width, dash)


def polygon(points: Sequence[tuple[float, float]], fill: str, stroke: str, width: float = 1.5) -> Prim:
    return path('M' + 'L'.join('%s,%s' % (_fmt(x), _fmt(y)) for x, y in points) + 'Z', fill, stroke, width)


def rounded(x: float, y: float, w: float, h: float, fill: str, stroke: str, radius: float = 12, width: float = 1.5, dash: str | None = None) -> Prim:
    r = min(radius, w / 2, h / 2)
    f = _fmt
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r), f(x), f(y + h), f(x), f(y + h - r),
            f(y + r), f(x), f(y), f(x + r), f(y)))
    return path(d, fill, stroke, width, dash)


def item(target: str, x: float, y: float, w: float, h: float, prims: list[Prim]) -> dict[str, Any]:
    return {'target': target, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}


def caption_item(target: str, text: str, left: float, y: float, colour: str) -> dict[str, Any]:
    """A line under the picture: a small square (``colour`` outline) and the text after it, size 13; the item is 18 high from ``y - 14``."""
    return item(target, left, y - 14, estimate(text, 13) + 22, 18, [box(left, y - 10, 10, 10, 'none', colour, 1.2), label(text, left + 16, y, 13)])


# ---- the input ----------------------------------------------------------------------------------------------------------------------------------------------

def _path(props: Any, *keys: str) -> Any:
    for key in keys:
        if not isinstance(props, Mapping):
            return None
        props = props.get(key)
    return props


def setting(record: parse.Record, key: str) -> Mapping[str, Any]:
    value = _path(record.props, 'metadata', key)
    return value if isinstance(value, Mapping) else {}


def title_of(record: parse.Record) -> str:
    value = record.props.get('title')
    return value if isinstance(value, str) else record.id


def _member_ids(container: parse.Record, elements: Sequence[parse.Record]) -> list[str]:
    ids: list[str] = []
    members = container.props.get('members')
    listed = members.get('items') if isinstance(members, Mapping) else members
    for entry in listed if isinstance(listed, list) else []:
        found = entry.get('id') if isinstance(entry, Mapping) else entry
        if isinstance(found, str) and found not in ids:
            ids.append(found)
    for other in elements:                                                  # an element that names the container as its parent is a member too
        parent = other.props.get('parent') or _path(other.props, 'content', 'parent') or _path(other.props, 'content', 'owner')
        parent = parent.get('id') if isinstance(parent, Mapping) else parent
        if parent == container.id and other.id not in ids:
            ids.append(other.id)
    return ids


@dataclass
class Gathered:
    """The records of a view drawn by a place diagram."""
    containers: list[parse.Record]
    objects: list[parse.Record]
    notes: list[parse.Record]
    claimed: dict[str, parse.Record] = field(default_factory=dict)            # place name -> the container that is the place (the first one written)
    entries: dict[str, list[parse.Record]] = field(default_factory=dict)      # place name -> its entries, the first container's first
    unplaced: list[parse.Record] = field(default_factory=list)                # objects in no place, in the order written
    rejected: list[tuple[parse.Record, str]] = field(default_factory=list)    # containers that are not a place, with the name they wrote
    chosen: list[parse.Record] = field(default_factory=list)


def chosen_elements(view: parse.Record, document: Mapping[str, Any]) -> list[parse.Record]:
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    selected = [i.get('id') for i in (_path(view.props, 'selection', 'include', 'items') or []) if isinstance(i, Mapping)]
    return [elements[i] for i in selected if i in elements] if selected else list(elements.values())


def gather(view: parse.Record, document: Mapping[str, Any], key: str, field_name: str, places: Sequence[str]) -> Gathered:
    """Containers naming a place (``metadata.<key>.<field_name>`` among ``places``), their entries and the rest.

    The first container written for a place is the place; the entries of a later one for the same place are added after. An entry belongs to the first place
    that lists it. An entry under a container that is not a place, or under none, is unplaced."""
    chosen = chosen_elements(view, document)
    elements = [r for r in document['records'] if r.kind == 'element']
    result = Gathered([r for r in chosen if r.role == 'container'], [r for r in chosen if r.role == 'object'], [r for r in chosen if r.role == 'note'], chosen=chosen)
    by_id = {r.id: r for r in result.objects}
    taken: set[str] = set()
    for place in places:
        result.entries[place] = []
    for container in result.containers:
        name = text_of(setting(container, key).get(field_name))
        if name in places:
            if name not in result.claimed:
                result.claimed[name] = container
            else:
                result.rejected.append((container, name))
            for member in _member_ids(container, elements):
                if member in by_id and member not in taken:
                    taken.add(member)
                    result.entries[name].append(by_id[member])
        else:
            result.rejected.append((container, name))
    result.unplaced = [o for o in result.objects if o.id not in taken]
    return result


# ---- notes ----------------------------------------------------------------------------------------------------------------------------------------------------

def _core_note(spec: Any, x: float, y: float) -> tuple[list[Prim], float, float]:
    """The card the reference draws for a note in these views: a core card without type label or icon (the title starts 52 in), as a plain rectangle.

    Width and height follow the card chapter with a 38 wide icon column: ``max(248, min(360, widest line + 38 + 48))``, lines cut at ``width - 82``, and
    ``max(60, max(40, 18 + 1.25 x size x lines) + 8)`` high."""
    import math
    from . import card
    size = float(spec.size)
    measure = card._measure(spec.font, size, 600)
    widest = max((measure(t) for t in spec.title.split(card.LINE_BREAK)), default=0.0)
    longest = max((measure(w) for w in card._words(spec.title.replace(card.LINE_BREAK, ' '))), default=0.0)
    width = min(spec.widest, max(248.0, min(360.0, widest + 86), longest + 86))
    room = spec.tallest - 22
    lines, _dropped, _cut = card.cut_lines(spec.title, max(20.0, width - 82), measure, max(1, min(64, math.floor(room / (size * 1.25)))), width >= spec.widest)
    height = max(60.0, max(40.0, 18 + len(lines) * size * 1.25) + 8)
    prims: list[Prim] = [{'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': width, 'height': height}, 'paint': {'fill': spec.fill, 'stroke': spec.border or spec.symbol, 'stroke-width': spec.outline_width}}]
    for k, text in enumerate(lines):
        prims.append({'kind': 'text', 'runs': [{'text': text, 'x': x + 52, 'y': y + 18 + 0.8 * size + 1.25 * size * k, 'fontKey': spec.font,
                                                'style': {'font-size': size, 'fill': spec.text_colour, 'font-weight': 600, **dict(spec.text_style)}}]})
    prims.append({'kind': 'ellipse', 'bounds': {'x': x + width - 17, 'y': y + 9, 'width': 7, 'height': 7},
                  'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    return prims, width, height


def note_items(view: parse.Record, document: Mapping[str, Any], gathered: Gathered, x: float, y: float, diagnostics: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Notes stand at ``x``, from ``y`` down, 220 wide and as high as the note's own card, 20 apart (the chapters).

    The note's card is drawn where the generic layout of the view puts the note: cell ``index`` of the grid of the selected elements (containers included, in the order
    of the selection; 300 by 220 from (32, 64) by default), while the item's box stays where the chapter says (the reference's own scenes, finding 133)."""
    if not gathered.notes:
        return []
    from . import scene as scene_module                                       # late: scene imports this module's siblings
    appearance = {u['target']: u['props'] for u in view.uses}
    settings = scene_module._layout_settings(view.props, str(view.props.get('profile') or view.role))
    columns = max(1, settings.columns)
    out: list[dict[str, Any]] = []
    top = y
    for index, note in enumerate(gathered.chosen):
        if note.role != 'note':
            continue
        cx = 32.0 + (index % columns) * (236.0 + settings.gap)
        cy = 64.0 + (index // columns) * (156.0 + settings.row_gap)
        prims, _width, height = _core_note(scene_module._card_spec(note, appearance.get(note.id, {}), view.props, None), cx, cy)
        out.append(item(note.id, x, top, 220.0, height, prims))
        top += height + 20
    return out
