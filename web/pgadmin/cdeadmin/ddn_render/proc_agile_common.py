##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the Kanban board, backlog list and daily board drawings share (``rendering-kanban.md``, ``rendering-backlog.md``, ``rendering-daily.md``).

Reference: ``graph-common.ts`` / ``graph-glyphs.ts`` (labels, boxes, rounded rectangles, wrapping at the label estimate of ``rendering-labels.md``, section 2) and the
note that stands to the right of the picture. A note keeps the glyph the generic card layout gives it (its primitives are not moved by the view), so its place is the
grid the reference uses for an element a profile does not place: three to a row, 300 apart, 220 below each other (finding ``agile-note-glyph-inferred``: inferred from
the reference scenes of every profile with a note, the chapters only say where the note's *bounds* stand).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import card, fonts, parse, relations

INK = '#1f2933'
IDENTITY = [1, 0, 0, 1, 0, 0]
NOTE_ROLE_WIDTH = 38.0                       # the width the type column of a note glyph takes in the reference (the generic card layout has 42)
NOTE_GRID = (32.0, 64.0, 300.0, 220.0)       # left, top, column step, row step of an element the profile does not place


def estimate(text: str, size: float) -> float:
    """The label estimate of ``rendering-labels.md``, section 2."""
    return relations.label_width(text, size)


def wrap(text: str, limit: float, size: float) -> list[str]:
    """Break a text at white space: a word is added while the estimate of the line stays within the limit; a text with no words is one empty line."""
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


def cut_end(text: str, limit: float, size: float) -> str:
    """The text cut, two characters at a time, with a closing ellipsis while its estimate is more than the limit."""
    shown = text
    while len(shown) > 1 and estimate(shown, size) > limit:
        shown = shown[:-2] + '…'
    return shown


def num(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text if text not in ('', '-0') else '0'


def label(text: str, x: float, y: float, size: float, colour: str, **extra: Any) -> dict[str, Any]:
    return {'kind': 'text', 'runs': [{'text': text, 'x': x, 'y': y, 'fontKey': 'sans', 'style': {'font-size': size, 'fill': colour, **extra}}]}


def paint(fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    return {'fill': fill, 'stroke': stroke, 'stroke-width': width, **({'stroke-dasharray': dash} if dash else {})}


def box(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float = 1, dash: str | None = None) -> dict[str, Any]:
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint(fill, stroke, width, dash)}


def oval(x: float, y: float, w: float, h: float, fill: str, stroke: str, width: float) -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint(fill, stroke, width)}


def path(d: str, fill: str, stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    return {'kind': 'path', 'd': d, 'paint': paint(fill, stroke, width, dash)}


def line(a: tuple[float, float], b: tuple[float, float], stroke: str, width: float, dash: str | None = None) -> dict[str, Any]:
    return path('M%s,%sL%s,%s' % (num(a[0]), num(a[1]), num(b[0]), num(b[1])), 'none', stroke, width, dash)


def tick(mx: float, my: float, colour: str) -> dict[str, Any]:
    return path('M%s,%sL%s,%sL%s,%s' % (num(mx - 6), num(my), num(mx - 2), num(my + 4), num(mx + 6), num(my - 5)), 'none', colour, 2)


def rounded(x: float, y: float, w: float, h: float, fill: str, stroke: str, radius: float = 12, width: float = 1.5, dash: str | None = None) -> dict[str, Any]:
    r = min(radius, w / 2, h / 2)
    f = num
    d = ('M%s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sH%sQ%s,%s %s,%sV%sQ%s,%s %s,%sZ'
         % (f(x + r), f(y), f(x + w - r), f(x + w), f(y), f(x + w), f(y + r), f(y + h - r), f(x + w), f(y + h), f(x + w - r), f(y + h), f(x + r), f(x), f(y + h), f(x), f(y + h - r),
            f(y + r), f(x), f(y), f(x + r), f(y)))
    return path(d, fill, stroke, width, dash)


def item(target: str, x: float, y: float, w: float, h: float, prims: Sequence[dict[str, Any]], layer: str = 'content') -> dict[str, Any]:
    return {'target': target, 'layer': layer, 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': list(IDENTITY), 'primitives': list(prims)}


def title_of(record: parse.Record) -> str:
    """The text a diagram draws for a record: an explicit title (even an empty one), else its name, else a placeholder naming its role."""
    title = record.props.get('title')
    if isinstance(title, str):
        return title
    name = record.props.get('name')
    if isinstance(name, str) and name:
        return name
    return '<%s>' % (record.role or 'item')


def option(view: parse.Record, name: str) -> str:
    """A view option (``projection.options``) as trimmed text; empty counts as absent."""
    options = ((view.props.get('projection') or {}).get('options') or {}) if isinstance(view.props.get('projection'), Mapping) else {}
    value = options.get(name) if isinstance(options, Mapping) else None
    return value.strip() if isinstance(value, str) else ''


def settings(record: parse.Record, key: str) -> Mapping[str, Any]:
    meta = record.props.get('metadata')
    value = meta.get(key) if isinstance(meta, Mapping) else None
    return value if isinstance(value, Mapping) else {}


def text_field(source: Mapping[str, Any], name: str) -> str:
    value = source.get(name)
    return value.strip() if isinstance(value, str) else ''


def chosen_elements(view: parse.Record, document: Mapping[str, Any]) -> list[parse.Record]:
    """The elements the view draws, in the order of its selection (all elements, in document order, when it selects none)."""
    elements = {r.id: r for r in document['records'] if r.kind == 'element'}
    include = ((view.props.get('selection') or {}).get('include') or {}) if isinstance(view.props.get('selection'), Mapping) else {}
    selected = [i.get('id') for i in (include.get('items') or []) if isinstance(i, Mapping)] if isinstance(include, Mapping) else []
    return [elements[i] for i in selected if i in elements] if selected else list(elements.values())


def selected_relations(view: parse.Record, document: Mapping[str, Any]) -> list[parse.Record]:
    include = ((view.props.get('selection') or {}).get('include') or {}) if isinstance(view.props.get('selection'), Mapping) else {}
    selected = [i.get('id') for i in (include.get('items') or []) if isinstance(i, Mapping)] if isinstance(include, Mapping) else []
    return [r for r in document['records'] if r.kind == 'relation' and (not selected or r.id in selected)]


def text_colour(view: parse.Record) -> str:
    text = view.props.get('text')
    value = text.get('color') if isinstance(text, Mapping) else None
    return value if isinstance(value, str) else INK


def note_glyph(note: parse.Record, view: parse.Record, index: int, at: tuple[float, float, float, float], colour: str) -> dict[str, Any]:
    """A note element: its glyph at the place the generic layout gives its ``index``-th element, in the bounds ``at`` (x, y, width = 220, height = None to take the glyph's).

    The glyph is a plain rectangle with the title from 52 in, wrapped as the card chapter wraps it in a width of the title plus 86 (at least 248, at most 360), and the
    status dot at the top right; its height is the lines of the title (20 each) plus 26, at least 60. Its primitives stay where the generic layout put them.
    """
    from . import scene as host
    spec = host._card_spec(note, {}, view.props, None)              # the colours, outline width, size and status a note has
    measure = lambda text: fonts.text_width(text, spec.font, spec.size, 600)
    words = card._words(spec.title.replace(card.LINE_BREAK, ' '))
    widest = max((measure(line) for line in spec.title.split(card.LINE_BREAK)), default=0.0)
    longest = max((measure(w) for w in words), default=0.0)
    width = max(248.0, min(360.0, widest + NOTE_ROLE_WIDTH + 48))
    width = max(width, longest + NOTE_ROLE_WIDTH + 48)
    width = min(spec.widest, width)
    lines, _dropped, _cut = card.cut_lines(spec.title, max(20.0, width - NOTE_ROLE_WIDTH - 44), measure, 64, width >= spec.widest or width >= 360.0)
    height = max(60.0, 18 + len(lines) * spec.size * 1.25 + 8)
    left, top, step_x, step_y = NOTE_GRID
    gx, gy = left + step_x * (index % 3), top + step_y * (index // 3)
    border = spec.border or spec.symbol
    prims: list[dict[str, Any]] = [box(gx, gy, width, height, spec.fill, border, spec.outline_width)]
    for i, text in enumerate(lines):
        prims.append(label(text, gx + 52, gy + 30.8 + i * spec.size * 1.25, spec.size, colour, **{'font-weight': 600}))
    prims.append({'kind': 'ellipse', 'bounds': {'x': gx + width - 17, 'y': gy + 9, 'width': 7.0, 'height': 7.0},
                  'paint': {'fill': card.STATUS_FILL.get(spec.status, card.STATUS_OTHER), 'stroke': '#ffffff', 'stroke-width': 1, 'ddn-design-status': spec.status}})
    x, y, w, _h = at
    return item(note.id, x, y, w, height, prims)
