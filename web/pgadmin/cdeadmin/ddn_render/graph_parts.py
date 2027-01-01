##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the UML, SysML, C4, SoaML and UAF graph types share: elements with compartments and ports, elements inside their owner, lanes, and the text of a
connector.

A module of a method writes ``describe(record, ctx) -> Content | None`` (what an element says) and takes its four hooks of ``graph_view.MODULES`` from
:func:`hooks`.

From the standard: the shape of every role (``rendering-shapes.md``), the text of a connector (``rendering-labels.md`` section 1), where a connector meets a
port (``rendering-attachment.md`` section 1, rule 4: input on the left edge, output on the right, at ``(i + 1) / (n + 1)``), the frame of a region (``group-
titles.md``) and the layout (``rendering-layout.md``). The standard has no reference drawing for these types. These are Studio's own choices, not the
standard's: names 15, keywords and small lines 11, compartment rows 12 on lines of 15, a box at least 160 by 72, a port 14 square, the room inside an owner
24, an n-ary diamond 40, a port without a direction on the right edge (on the left when connectors only arrive at it), and a region with a ``scope`` drawn as
the outline of its owner instead of a second frame around it."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, Mapping, Sequence

from . import card as card_module
from . import fonts, graph_view, planner, roles, shapes
from .layout import LayoutLink, LayoutNode, Settings, graph_layout

INK, SOFT, LINE = '#1f2933', '#475569', '#334155'
NAME, SMALL, ROW = 15.0, 11.0, 12.0
NAME_STEP, SMALL_STEP, ROW_STEP = 18.0, 14.0, 15.0
PAD, PORT, JUNCTION = 24.0, 14.0, 40.0
WIDEST = 380.0
PORT_ROLES = ('core::Port', 'port')
LANE_ROLES = ('lane', 'partition', 'pool')
Box = tuple[float, float, float, float]
_held = threading.local()


@dataclass
class Row:
    text: str
    underline: bool = False
    italic: bool = False


@dataclass
class Content:
    """What an element says. ``inset`` is the room its shape takes (left, top, right, bottom); ``outline`` replaces the shape of the role ('dashed' for a
    boundary)."""
    name: str
    above: list[str] = field(default_factory=list)                     # keywords, over the name
    below: list[str] = field(default_factory=list)                     # small lines under the name
    rows: list[tuple[str, list[Row]]] = field(default_factory=list)    # compartments: a heading (may be empty) and its rows
    parts: list[str] = field(default_factory=list)                     # small boxes inside the element
    chips: list[str] = field(default_factory=list)
    underline: bool = False
    left: bool = False                                                 # the heading stands at the left
    outline: str = ''
    corner: str = ''                                                   # the text of the dashed box at the top right (template parameters)
    badge: str = ''                                                    # the text of the tab at the top left ('ref')
    double: bool = False                                               # a second outline inside the first
    centred_rows: bool = False
    top: bool = False                                                  # the heading stands at the top, over a drawing of the method's own


# ---- reading records -------------------------------------------------------------------------------------------------------------------------------------

def items(value: Any) -> list[Any]:
    if isinstance(value, Mapping) and 'items' in value:
        return list(value['items'] or [])
    return list(value) if isinstance(value, (list, tuple)) else []


def ref(value: Any) -> str | None:
    if isinstance(value, Mapping):
        value = value.get('id') or value.get('name')
    return value if isinstance(value, str) else None


def get(record: Any, *path: str) -> Any:
    node: Any = record.props if hasattr(record, 'props') else record
    for key in path:
        node = node.get(key) if isinstance(node, Mapping) else None
    return node


def meta(record: Any, *path: str) -> Any:
    return get(record, 'metadata', *path)


def words(value: Any) -> str:
    """A value as the notation writes it (true and false in small letters)."""
    if value is None or isinstance(value, (Mapping, list)):
        return ''
    return str(value).lower() if isinstance(value, bool) else '%g' % value if isinstance(value, float) else str(value)


def title(record: Any) -> str:
    value = record.props.get('title')
    return record.id if value is None or value is True else str(value)


def width(text: str, px: float, weight: float = 400, font: str = 'sans') -> float:
    return fonts.text_width(text, font, px, weight)


class Context:
    """The records of the document by id, who owns what, and what :func:`hooks` worked out for the drawing in hand."""

    def __init__(self, document: Mapping[str, Any], elements: Sequence[Any], relations: Sequence[Any], view: Any, appearance: Mapping[str, Any]) -> None:
        self.view, self.appearance = view, appearance
        self.describe: Callable[[Any, 'Context'], Content | None] = lambda _record, _ctx: None
        self.profile = str(view.props.get('profile') or view.role)
        self.chosen = {r.id: r for r in elements}
        self.relations = list(relations)
        self.records = {r.id: r for r in document['records']}
        self.owned: dict[str, list[Any]] = {}
        for r in document['records']:
            if r.kind == 'element' and (r.role == 'field' or r.role in PORT_ROLES):
                owner = ref(get(r, 'content', 'parent')) or ref(get(r, 'content', 'owner'))
                if owner:
                    self.owned.setdefault(owner, []).append(r)
        self._members: dict[str, list[Any]] = {}
        self._ports: dict[str, dict[str, tuple[Any, str, float]]] = {}
        self._contents: dict[str, Content | None] = {}
        arriving, leaving = set(), set()
        for rel in self.relations:
            for at, item in enumerate(items(rel.props.get('endpoints'))[:2]):
                member = ref(get(item, 'member'))
                if member:
                    (arriving if at else leaving).add(member)
        self.arriving = arriving - leaving
        self.containers: dict[str, dict[str, Any]] = {}
        self.boxes: dict[str, Box] = {}
        self.junctions: dict[str, dict[str, Any]] = {}
        self.middles: dict[str, tuple[float, float]] = {}

    room: Callable[[Any, 'Context'], tuple[float, float] | None] | None = None
    lanes = False                                                     # whether ``x_partition`` lanes that no region names are drawn

    def content(self, record: Any) -> Content | None:
        if record.id not in self._contents:
            self._contents[record.id] = self.describe(record, self)
        return self._contents[record.id]

    def name(self, value: Any) -> str:
        """The title of what a reference names, or the name as written."""
        key = ref(value) or ''
        return title(self.records[key]) if key in self.records else key

    def members(self, record: Any) -> list[Any]:
        """The fields and ports of an element: those it lists, then those that name it as their owner."""
        if record.id not in self._members:
            listed = [self.records.get(ref(i) or '') for i in items(record.props.get('members'))]
            found = {m.id: m for m in listed if m is not None}
            for m in sorted(self.owned.get(record.id, ()), key=lambda m: get(m, 'content', 'ordinal') if isinstance(get(m, 'content', 'ordinal'),
                    (int, float)) else 0):
                found.setdefault(m.id, m)
            self._members[record.id] = list(found.values())
        return self._members[record.id]

    def fields(self, record: Any) -> list[Any]:
        return [m for m in self.members(record) if m.role == 'field']

    def ports(self, record: Any) -> dict[str, tuple[Any, str, float]]:
        """The ports of an element by id: the record, its side and its fraction along it."""
        if record.id not in self._ports:
            found = [m for m in self.members(record) if m.role in PORT_ROLES and m.id not in self.chosen]
            self._ports[record.id] = {m.id: (m, self.side(m), (i + 1) / (len(found) + 1)) for i, m in enumerate(found)}
        return self._ports[record.id]

    def side(self, member: Any) -> str:
        direction = str(get(member, 'content', 'direction') or '')
        for side, names in (('north', ('north', 'top', 'control')), ('south', ('south', 'bottom', 'mechanism')), ('west', ('west', 'left', 'input')),
                            ('east', ('east', 'right', 'output'))):
            if direction in names:
                return side
        return 'west' if member.id in self.arriving else 'east'

    def font(self, record: Any) -> str:
        value = get(self.appearance.get(record.id, {}), 'style', 'font') or get(record, 'style', 'font')
        return value if isinstance(value, str) else 'sans'


def member_name(member: Any, ctx: Context) -> str:
    """``name : type [multiplicity]`` of a field, a part or a port."""
    about = meta(member, 'x_member') or {}
    part = meta(member, 'x_part') or {}
    kind = get(member, 'content', 'datatype') or part.get('classifier') or get(member, 'content', 'domain') or get(member, 'content', 'schema')
    text = title(member) + (' : ' + ctx.name(kind) if kind else '')
    many = about.get('multiplicity') or part.get('multiplicity') or meta(member, 'x_port', 'multiplicity')
    return text + (' [%s]' % words(many) if many else '')


def member_row(member: Any, ctx: Context) -> Row:
    """A row of a compartment with the adornments of ``x_member``: visibility, derived, static underlined, abstract in italics, the modifiers in braces."""
    about = meta(member, 'x_member') or {}
    sign = {'public': '+ ', 'private': '\u2212 ', 'protected': '# ', 'package': '~ '}.get(str(about.get('visibility')), '')
    text = member_name(member, ctx)
    if about.get('kind') == 'operation' and '(' not in title(member):
        text = text.replace(title(member), title(member) + '()', 1)
    modifiers = [words(m) for m in items(about.get('modifiers'))]
    return Row(sign + ('/' if about.get('derived') is True else '') + text + (' {%s}' % ', '.join(modifiers) if modifiers else ''),
               about.get('static') is True, about.get('abstract') is True)


def port_text(port: Any, ctx: Context) -> str:
    """The name beside a port: SoaML's service or request, SysML's proxy or full, ``~`` for a conjugated type, the multiplicity and the nested ports."""
    about, service = meta(port, 'x_port') or {}, meta(port, 'x_service', 'kind')
    word = {'service': '\u00abService\u00bb ', 'request': '\u00abRequest\u00bb '}.get(str(service)) or ('\u00ab%s\u00bb ' % about['type']
            if about.get('type') else '')
    provided = items(meta(port, 'x_interfaces', 'provides')) or items(meta(port, 'x_interfaces', 'requires'))
    kind = get(port, 'content', 'domain') or get(port, 'content', 'schema') or (provided[0] if provided else None)
    conjugated = '~' if about.get('conjugated') is True or service == 'request' else ''
    text = word + title(port) + (' : ' + conjugated + ctx.name(kind) if kind else ' ' + conjugated if conjugated else '').rstrip()
    if about.get('multiplicity'):
        text += ' [%s]' % words(about['multiplicity'])
    if meta(port, 'x_pin', 'streaming') is True:
        text += ' {stream}'
    nested = [(words(n.get('direction')) + ' ' + words(n.get('name'))).strip() for n in items(about.get('nested')) if isinstance(n, Mapping)]
    return text + (' (%s)' % ', '.join(nested) if nested else '')


# ---- the text of a connector (rendering-labels.md section 1) ------------------------------------------------------------------------------------------------

OPERATORS = {'eq': '=', 'ne': '\u2260', 'gt': '>', 'gte': '\u2265', 'lt': '<', 'lte': '\u2264', 'in': 'in'}


def guard(value: Any) -> str:
    if not isinstance(value, Mapping):
        return ', '.join(guard(v) for v in value) if isinstance(value, list) else words(value)
    if 'field' in value:
        other = value.get('value')
        shown = ', '.join(words(v) for v in items(other)) if items(other) else words(other)
        return ' '.join(w for w in (words(value['field']), OPERATORS.get(str(value.get('op')), words(value.get('op'))), shown) if w)
    for key, joint in (('all', ' and '), ('any', ' or ')):
        if key in value:
            return joint.join(guard(v) for v in items(value[key]))
    if 'not' in value:
        return 'not ' + guard(value['not'])
    return ' and '.join('%s %s %s' % (k, OPERATORS.get(str(v.get('op')), words(v.get('op'))) or '=', words(v.get('value'))) if isinstance(v, Mapping)
            else '%s = %s' % (k, words(v))
                        for k, v in value.items())


def connector_text(rel: Any) -> str:
    """The connector's text without the stereotype ``edges.caption`` puts in front; empty when the author wrote nothing."""
    text = rel.props.get('title') or rel.props.get('name') or ''
    text = '' if text is True else str(text)
    if rel.role == 'state.transition':
        about = meta(rel, 'x_transition') or {}
        event, condition, effect = words(about.get('event')), guard(about.get('guard')) if about.get('guard') is not None else '', words(about.get('effect'))
        text = ' '.join(w for w in (event, '[%s]' % condition if condition else '', '/ ' + effect if effect else '') if w) or text
    elif rel.role == 'uml.message':
        about = meta(rel, 'x_message') or {}
        text = ('\u00ab%s\u00bb ' % about['sort'] if about.get('sort') in ('create', 'delete') and '\u00ab' not in text else '') + text
        text = ('%s: ' % words(about['seq']) if about.get('seq') is not None else '') + text
        text += ''.join(' {%s}' % words(about[k]) for k in ('time', 'duration') if about.get(k))
    elif rel.role == 'c4.rel' and get(rel, 'properties', 'transport'):
        text += ' [%s]' % words(get(rel, 'properties', 'transport'))
    flow, case, sets = meta(rel, 'x_flow') or {}, meta(rel, 'x_usecase') or {}, meta(rel, 'x_genset') or {}
    text += ''.join(' {%s=%s}' % (k, words(flow[k])) for k in ('rate', 'probability', 'continuous') if flow.get(k) is not None)
    if case.get('condition'):
        text += ' [%s]' % words(case['condition'])
    if sets.get('name'):
        text += ' {%s}' % ', '.join([words(sets['name'])] + [w if sets[k] else no for k, w, no in (('disjoint', 'disjoint', 'overlapping'),
                ('complete', 'complete', 'incomplete'))
                                                             if isinstance(sets.get(k), bool)])
    if meta(rel, 'x_compatibility', 'mode'):
        text += ' {%s}' % meta(rel, 'x_compatibility', 'mode')
    if meta(rel, 'x_evidence', 'result'):
        text += ' [%s]' % meta(rel, 'x_evidence', 'result')
    return text.strip()


def _caption(rel: Any, about: Mapping[str, Any]) -> dict[str, Any]:
    """The appearance of a relation with its text: a connector without a text draws none (never its identifier)."""
    from .edges import STEREOTYPES
    if get(about, 'route', 'callout'):
        return dict(about)
    text = connector_text(rel) or STEREOTYPES.get(rel.role) or (rel.role.split('.', 1)[1] if rel.role.startswith('uaf.') else '')
    if text:
        return {**about, 'route': {**(about.get('route') or {}), 'callout': text}}
    return dict(about) if get(about, 'label', 'visible') is not None else {**about, 'label': {**(about.get('label') or {}), 'visible': False}}


def _at_ports(rel: Any, about: dict[str, Any], ctx: Context) -> dict[str, Any]:
    """Rule 4 of the attachment chapter: an end at a port meets the port's side and fraction. A member that is no port keeps the automatic point."""
    route = dict(about.get('route') or {})
    for at, item in enumerate(items(rel.props.get('endpoints'))[:2]):
        owner, member, end = ctx.chosen.get(ref(get(item, 'definition')) or ''), ref(get(item, 'member')), 'target' if at else 'source'
        if owner is not None and member in ctx.ports(owner) and end + '_side' not in route:
            _port, route[end + '_side'], route[end + '_fraction'] = ctx.ports(owner)[member]
    return {**about, 'route': route} if route else about


# ---- the size and the drawing of an element ---------------------------------------------------------------------------------------------------------------

INSETS = {'cylinder': (0, 26, 0, 12), 'store': (0, 26, 0, 12), 'node3d': (0, 12, 12, 0), 'package': (0, 14, 0, 0), 'document': (0, 0, 0, 14),
        'artifact': (0, 0, 16, 0),
          'component': (14, 0, 0, 0), 'tag': (0, 0, 20, 0), 'subprocess': (12, 0, 12, 0), 'acceptpent': (24, 0, 0, 0), 'sendpent': (0, 0, 24, 0)}


def silhouette(role: str) -> str:
    row = roles.element_role(role, None) or {}
    return str(row.get('silhouette') or row.get('shape') or 'card')


def _is_oval(role: str) -> bool:
    return silhouette(role) in ('ellipse', 'collab')


@dataclass
class Shape:
    """A measured content: the lines of its heading, its compartments cut to lines, and the room it needs."""
    content: Content
    names: list[str]
    below: list[str]
    rows: list[tuple[str, list[Row]]]
    size: tuple[float, float]
    inset: tuple[float, float, float, float]
    gutters: tuple[float, float]
    head: float


def measure(record: Any, content: Content, ctx: Context) -> Shape:
    font = ctx.font(record)
    names = graph_view.wrap(content.name, 260.0, NAME) or ([''] if content.above else [])
    below = [line for text in content.below for line in (graph_view.wrap(text, 260.0, SMALL) or [''])]
    rows: list[tuple[str, list[Row]]] = []
    for heading, every in content.rows:
        cut: list[Row] = []
        for row in every:
            for n, line in enumerate(graph_view.wrap(row.text, WIDEST - 24, ROW) or ['']):
                cut.append(Row(('   ' if n else '') + line, row.underline, row.italic))
        rows.append((heading, cut))
    wide = [width(t, NAME, 600, font) for t in names] + [width(t, SMALL) for t in content.above + below] + [width(h, SMALL) for h, _ in rows]
    wide += [width(r.text, ROW) for _, every in rows for r in every] + [width(p, ROW) + 24 for p in content.parts] + [sum(width(c, SMALL) + 18
            for c in content.chips)]
    if content.badge:
        wide.append(width(content.name, NAME, 600, font) + 60)
    inset = tuple(float(v) for v in INSETS.get(silhouette(record.role), (0, 0, 0, 0))) if not content.outline else (0.0, 0.0, 0.0, 0.0)
    head = 10 + len(content.above) * SMALL_STEP + len(names) * NAME_STEP + len(below) * SMALL_STEP + 8 + (20 if content.badge else 0)
    tall = head + sum(10 + (SMALL_STEP if h else 0) + len(every) * ROW_STEP for h, every in rows) + len(content.parts) * 30 + (8 if content.parts
            else 0) + (24 if content.chips else 0)
    ports = list(ctx.ports(record).values())
    gutters = tuple(max([width(port_text(p, ctx), SMALL) + 16 for p, side, _f in ports if side == where], default=0.0) for where in ('west', 'east'))
    w = max(160.0, min(WIDEST, max(wide, default=0.0) + 24) + sum(gutters)) + inset[0] + inset[2]
    h = max(72.0, tall + inset[1] + inset[3], (len(ports) + 1) * 24.0 if any(gutters) else 0.0)
    # a port on the left stands below the two lugs of the shape
    if silhouette(record.role) == 'component':
        h = max([h] + [58.0 / fraction for _p, side, fraction in ports if side == 'west'])
    across = sum(width(port_text(p, ctx), SMALL) + 24 for p, side, _f in ports if side in ('north', 'south'))
    if _is_oval(record.role):
        w, h = w * 1.3, max(72.0, tall * 1.45)
    return Shape(content, names, below, rows, (max(w, across), h), inset, gutters, head)


def text(value: str, x: float, y: float, px: float, *, anchor: str = '', fill: str = INK, weight: float | None = None, font: str = 'sans',
        underline: bool = False,
         italic: bool = False, room: float | None = None) -> dict[str, Any]:
    if room is not None and width(value, px, weight or 400, font) > room:
        value = card_module.cut_with_ellipsis(value, max(8.0, room), lambda t: width(t, px, weight or 400, font))
    style: dict[str, Any] = {'font-size': px, 'fill': fill}
    if anchor:
        style['text-anchor'] = anchor
    if weight:
        style['font-weight'] = weight
    if underline:
        style['text-decoration'] = 'underline'
    if italic:
        style['font-style'] = 'italic'
    return {'kind': 'text', 'runs': [{'text': value, 'x': x, 'y': y, 'fontKey': font, 'style': style}]}


def path(points: Sequence[tuple[float, float]], stroke: str, size: float = 1.2, dash: str = '', fill: str = 'none', closed: bool = False) -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': size}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'path', 'd': 'M' + 'L'.join('%s,%s' % (card_module._fmt(x), card_module._fmt(y)) for x, y in points) + ('Z' if closed else ''),
            'paint': paint}


def rect(x: float, y: float, w: float, h: float, fill: str, stroke: str, size: float = 1.2, dash: str = '') -> dict[str, Any]:
    paint: dict[str, Any] = {'fill': fill, 'stroke': stroke, 'stroke-width': size}
    if dash:
        paint['stroke-dasharray'] = dash
    return {'kind': 'rect', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'paint': paint}


def dot(spec: Any, w: float) -> dict[str, Any]:
    return {'kind': 'ellipse', 'bounds': {'x': w - 10, 'y': -4.0, 'width': 8.0, 'height': 8.0},
            'paint': {'fill': card_module.STATUS_FILL.get(spec.status, card_module.STATUS_OTHER), 'stroke': '#fff', 'stroke-width': 1,
                    'sbn-design-status': spec.status}}


def outline(record: Any, spec: Any, w: float, h: float, hollow: bool) -> list[dict[str, Any]]:
    """The shape of the role without its text. An owner that holds elements is not filled, so the connectors inside it stay visible."""
    usual = (roles.element_role(record.role, None) or {}).get('fill')
    try:
        # a core role is a plain box here, without its icon
        if '.' not in record.role:
            raise shapes.ShapeUnsupported(record.role)
        prims = shapes.draw(record.role, w, h, fill=None if spec.fill == usual else spec.fill, stroke=spec.border or spec.symbol)
    except shapes.ShapeUnsupported:
        prims = [rect(0.0, 0.0, w, h, spec.fill, spec.border or spec.symbol, 1.5)]
    prims = [p for p in prims if p['kind'] != 'text']
    for p in prims if hollow else ():
        b = p.get('bounds')
        if b is None or p is prims[0] or b['width'] * b['height'] > w * h / 2:
            p['paint'] = {**p['paint'], 'fill': 'none'}
    return prims


def port_prims(record: Any, spec: Any, w: float, h: float, ctx: Context) -> list[dict[str, Any]]:
    """The ports on the border: a square with its name inside the element, an arrow for its direction, a small square for each nested port, streaming pins
    filled."""
    prims: list[dict[str, Any]] = []
    stroke = spec.border or spec.symbol
    for port, side, fraction in ctx.ports(record).values():
        x, y = {'north': (w * fraction, 0.0), 'south': (w * fraction, h), 'west': (0.0, h * fraction), 'east': (w, h * fraction)}[side]
        full = meta(port, 'x_port', 'type') == 'full'
        fill = stroke if meta(port, 'x_pin', 'streaming') is True else spec.fill if full else '#ffffff'
        prims.append(rect(x - PORT / 2, y - PORT / 2, PORT, PORT, fill, stroke))
        direction = str(get(port, 'content', 'direction') or '')
        if direction in ('input', 'output') and not meta(port, 'x_pin') and side in ('west', 'east'):
            prims += [path([(x - 4, y), (x + 4, y)], stroke), path([(x + 1, y - 3), (x + 4, y), (x + 1, y + 3)], stroke)]
        elif direction == 'inout' and side in ('west', 'east'):
            prims += [path([(x - 4, y), (x + 4, y)], stroke), path([(x + 1, y - 3), (x + 4, y), (x + 1, y + 3)], stroke), path([(x - 1, y - 3),
                    (x - 4, y), (x - 1, y + 3)], stroke)]
        nested = items(meta(port, 'x_port', 'nested'))[:6]
        for n in range(len(nested)):
            shift = (n - (len(nested) - 1) / 2) * 8
            nx, ny = (x + (PORT / 2 if side == 'east' else -PORT / 2), y + shift) if side in ('east', 'west') else (x + shift, y + (PORT / 2
                    if side == 'south' else -PORT / 2))
            prims.append(rect(nx - 3, ny - 3, 6.0, 6.0, '#ffffff', stroke, 1.0))
        name = port_text(port, ctx)
        if side in ('west', 'east'):
            prims.append(text(name, x + 12 if side == 'west' else x - 12, y - 15 if record.id in ctx.containers else y + 4, SMALL, anchor=''
                    if side == 'west' else 'end', fill=SOFT, room=w - 30))
        else:
            prims.append(text(name, x, y + 20 if side == 'north' else y - 12, SMALL, anchor='middle', fill=SOFT))
    return prims


def _walls(x: float, y: float, w: float, h: float, head: float) -> list[Box]:
    """What a label keeps off in an element that holds others: its border, 8 wide, and its heading. The room inside is free."""
    return [(x, y, w, max(8.0, head)), (x, y + h - 4, w, 8.0), (x - 4, y, 8.0, h), (x + w - 4, y, 8.0, h)]


def draw(record: Any, spec: Any, x: float, y: float, w: float, h: float, ctx: Context) -> dict[str, Any] | None:
    """The element with its heading, compartments, parts and ports; the plain shape of its role when the method has nothing to add."""
    content = ctx.content(record)
    holder = ctx.containers.get(record.id)
    if content is None:
        if '.' not in record.role:
            return None
        item = graph_view.element(record.id, record.role, spec, x, y, w, h)
        # its name stands under it, as under the other pseudostates
        if item is not None and record.role == 'state.choice':
            item['primitives'] = [p for p in item['primitives'] if p['kind'] != 'text'] + [
                text(line, w / 2, h + NAME_STEP * (n + 1), NAME, anchor='middle', fill=spec.text_colour or INK, weight=600, font=spec.font)
                for n, line in enumerate(graph_view.wrap(spec.title, 160.0))]
        if item is not None:
            item['primitives'] += port_prims(record, spec, w, h, ctx)
        return item
    shape = measure(record, content, ctx)
    stroke = spec.border or spec.symbol
    if silhouette(record.role) == 'actor':
        return _figure(record, spec, shape, x, y, w, h)
    if content.outline == 'dashed':
        prims = [rect(0.0, 0.0, w, h, 'none' if holder else spec.fill, stroke, 1.5, '8 5')]
    else:
        prims = outline(record, spec, w, h, holder is not None)
    if content.double:
        prims.append(rect(4.0, 4.0, w - 8, h - 8, 'none', stroke, 1.0))
    left, top, right, bottom = shape.inset
    x0, x1 = left + shape.gutters[0], w - right - shape.gutters[1]
    middle, room = (x0 + x1) / 2, max(20.0, x1 - x0 - 12)
    oval = _is_oval(record.role)
    if oval:
        room = max(20.0, room * 0.8)
    ink = spec.text_colour or INK
    at = top + 10 + (20 if content.badge else 0)
    if holder is None and not content.top and not shape.rows and not content.parts and not content.chips:
        at = top + max(6.0, (h - top - bottom - shape.head + 18) / 2) + (10 if content.badge else 0)                # a heading alone stands in the middle
    elif oval:
        at += h * 0.1
    lx, anchor = (x0 + 12, '') if content.left else (middle, 'middle')
    for line in content.above:
        prims.append(text(line, lx, at + 10, SMALL, anchor=anchor, fill=SOFT, room=room))
        at += SMALL_STEP
    for line in shape.names:
        prims.append(text(line, lx, at + 14, NAME, anchor=anchor, fill=ink, weight=600, font=spec.font, underline=content.underline, room=room))
        prims[-1]['runs'][0]['style'].update(spec.text_style)
        at += NAME_STEP
    for line in shape.below:
        prims.append(text(line, lx, at + 10, SMALL, anchor=anchor, fill=SOFT, room=room))
        at += SMALL_STEP
    at += 8
    limit = h - bottom - 2
    for heading, every in shape.rows:
        if at + 14 > limit:
            break
        edge = w * 0.12 if oval else 0.0
        prims.append(path([(edge, at), (w - right - edge, at)], stroke))
        at += 5
        if heading:
            prims.append(text(heading, middle, at + 10, SMALL, anchor='middle', fill=SOFT, italic=True, room=room))
            at += SMALL_STEP
        for row in every:
            if at + ROW_STEP > limit + 4:
                prims.append(text('\u2026', x0 + 8, limit, ROW, fill=SOFT))
                break
            centred = content.centred_rows or oval
            prims.append(text(row.text, middle if centred else x0 + 8, at + 11, ROW, anchor='middle' if centred else '', fill=ink,
                    underline=row.underline, italic=row.italic, room=room))
            at += ROW_STEP
        at += 5
    if content.parts:
        at += 4
        for part in content.parts:
            if at + 26 > limit + 4:
                break
            prims += [rect(x0 + 12, at, x1 - x0 - 24, 24.0, '#ffffff', stroke), text(part, middle, at + 16, ROW, anchor='middle', fill=ink, room=x1 - x0 - 32)]
            at += 30
    if content.chips:
        cx = x0 + 8
        for chip in content.chips:
            cw = width(chip, SMALL) + 12
            if cx + cw > x1 - 4:
                break
            prims += [rect(cx, limit - 20, cw, 16.0, '#ffffff', stroke, 1.0), text(chip, cx + 6, limit - 8, SMALL, fill=SOFT)]
            cx += cw + 6
    if content.badge:
        prims += [path([(0, 0), (40, 0), (40, 12), (32, 20), (0, 20)], stroke, 1.2, '', '#ffffff', True), text(content.badge, 8, 14, SMALL)]
    if content.corner:
        cw = min(w * 0.7, width(content.corner, SMALL) + 14)
        prims += [rect(w - cw - 14, -12.0, cw, 18.0, '#ffffff', stroke, 1.2, '4 3'), text(content.corner, w - cw - 7, 1.0, SMALL, room=cw - 12)]
    for offset, label, parted in (holder or {}).get('regions', ()):
        if parted:
            prims.append(path([(0, offset), (w - right, offset)], stroke, 1.2, '7 5'))
        if label:
            prims.append(text(label, 8, offset + 14, SMALL, fill=SOFT))
    if holder and holder['head'] and not content.outline and not shape.rows and record.role.startswith('state.'):
        prims.append(path([(0, holder['head']), (w, holder['head'])], stroke))
    prims += port_prims(record, spec, w, h, ctx)
    prims.append(dot(spec, w - right))
    return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y], 'primitives': prims,
            **({'holds': _walls(x, y, w, h, top + holder['head'])} if holder else {})}


FIGURE = 84.0


def _figure(record: Any, spec: Any, shape: Shape, x: float, y: float, w: float, h: float) -> dict[str, Any]:
    """The actor figure with its keyword, name and lines under it."""
    prims = [p for p in shapes.draw(record.role, w, FIGURE, stroke=spec.border or spec.symbol) if p['kind'] != 'text']
    at = FIGURE - 8
    for line, px, step, weight in ([(t, SMALL, SMALL_STEP, None) for t in shape.content.above] + [(t, NAME, NAME_STEP, 600) for t in shape.names]
                                   + [(t, SMALL, SMALL_STEP, None) for t in shape.below]):
        prims.append(text(line, w / 2, at + step - 4, px, anchor='middle', fill=(spec.text_colour or INK) if weight else SOFT, weight=weight, room=w))
        at += step
    return {'target': record.id, 'layer': 'content', 'bounds': {'x': x, 'y': y, 'width': w, 'height': h}, 'transform': [1, 0, 0, 1, x, y],
            'primitives': prims + [dot(spec, w)]}


# ---- elements inside their owner, lanes and junctions ------------------------------------------------------------------------------------------------------

def _given(ctx: Context, record: Any, block: str, *keys: str) -> tuple[float, ...] | None:
    for source in (ctx.appearance.get(record.id, {}), record.props):
        found = [get(source, block, k) for k in keys]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in found):
            return tuple(float(v) for v in found)
    return None


def _natural(record: Any, ctx: Context) -> tuple[float, float]:
    special = ctx.room(record, ctx) if ctx.room else None
    if special:
        return special
    if record.role == 'state.choice':
        return 48.0, 48.0
    content = ctx.content(record)
    if content is not None:
        shape = measure(record, content, ctx)
        if silhouette(record.role) == 'actor':
            return max([64.0] + [width(t, NAME, 600) + 8 for t in shape.names] + [width(t, SMALL) + 8
                    for t in shape.content.above + shape.below]), FIGURE - 4 + shape.head - 18
        return shape.size
    if '.' in record.role:
        return graph_view.size(record.role, len(graph_view.wrap(title(record), 224.0)))
    from . import scene
    spec = scene._card_spec(record, ctx.appearance.get(record.id, {}), ctx.view.props, None)
    if spec.table is None:
        spec.table = scene._member_table(record, ctx.records, ctx.appearance.get(record.id, {}))
    measured = card_module.layout(spec)
    return measured['width'], measured['height']


def _own_size(record: Any, ctx: Context) -> tuple[float, float]:
    return _given(ctx, record, 'size', 'width', 'height') or _natural(record, ctx)


def _owners(ctx: Context, regions: Sequence[Any]) -> tuple[dict[Any, Any], dict[str, int]]:
    """Who holds each element: a region's ``scope``, else the region itself, the element that lists it as a member, a use case's subject, a package. Keys are
    element
    ids and, for a region without a scope, its number."""
    held: dict[Any, Any] = {}
    region_of: dict[str, int] = {}
    numbers = {g.get('id'): n for n, g in enumerate(regions) if isinstance(g, Mapping) and isinstance(g.get('id'), str)}
    for n, group in enumerate(regions):
        if not isinstance(group, Mapping) or isinstance(group.get('bounds'), Mapping):
            continue
        scope = ref(group.get('scope'))
        owner: Any = scope if scope in ctx.chosen else n
        for member in items(group.get('members')):
            key: Any = ref(member)
            if key in numbers and key not in ctx.chosen:
                key = numbers[key]
            if (key in ctx.chosen or isinstance(key, int)) and key != owner:
                held.setdefault(key, owner)
                if isinstance(key, str):
                    region_of.setdefault(key, n)
        if owner == n and group.get('parent') in numbers:
            held.setdefault(n, numbers[group['parent']])
    for record in ctx.chosen.values():
        for member in items(record.props.get('members')):
            key = ref(member)
            if key in ctx.chosen and key != record.id:
                held.setdefault(key, record.id)
        subjects = items(meta(record, 'x_usecase', 'subjects'))
        for owner in [ref(s) for s in subjects[:1]] + [ref(meta(record, 'x_pack', 'package'))]:
            if owner in ctx.chosen and owner != record.id:
                held.setdefault(record.id, owner)
    for key in list(held):                                                                                    # a ring of owners is cut where it closes
        seen, at = {key}, key
        while at in held:
            if held[at] in seen:
                del held[at]
                break
            at = held[at]
            seen.add(at)
    return held, region_of


def _chain(key: Any, held: Mapping[Any, Any]) -> list[Any]:
    out = [key]
    while out[-1] in held:
        out.append(held[out[-1]])
    return out


def _spread(keys: Sequence[Any], sizes: Mapping[Any, tuple[float, float]], links: Sequence[tuple[Any, Any]], settings: Settings) -> dict[Any,
        tuple[float, float]]:
    """The elements of one owner laid out on their own, from (0, 0)."""
    names = {k: str(n) for n, k in enumerate(keys)}
    placed = graph_layout([LayoutNode(names[k], (0.0, 0.0, *sizes[k])) for k in keys], [LayoutLink(names[a], names[b]) for a, b in links
            if a in names and b in names], settings)
    spot = {k: [placed[n][0], placed[n][1]] for k, n in names.items()}
    # the layout gives every rank the room of the widest element
    if settings.algorithm == 'layered':
        main = 1 if settings.direction in ('down', 'up') else 0
        at = 0.0
        for _centre, rank in _ranks(keys, sizes, spot, main):
            room = max(sizes[k][main] for k in rank)
            for k in rank:
                spot[k][main] = at + (room - sizes[k][main]) / 2
            at += room + max(8.0, settings.row_gap if main else settings.gap)
    left, top = min(p[0] for p in spot.values()), min(p[1] for p in spot.values())
    return {k: (p[0] - left, p[1] - top) for k, p in spot.items()}


def _ranks(keys: Sequence[Any], sizes: Mapping[Any, tuple[float, float]], spot: Mapping[Any, Sequence[float]], main: int) -> list[tuple[float, list[Any]]]:
    """The ranks of a layered layout: the elements of a rank share their middle along the flow."""
    ranks: list[tuple[float, list[Any]]] = []
    for key in sorted(keys, key=lambda k: spot[k][main] + sizes[k][main] / 2):
        centre = spot[key][main] + sizes[key][main] / 2
        if ranks and centre - ranks[-1][0] < 6:
            ranks[-1][1].append(key)
        else:
            ranks.append((centre, [key]))
    return ranks


def _lanes(keys: Sequence[Any], sizes: Mapping[Any, tuple[float, float]], links: Sequence[tuple[Any, Any]], settings: Settings, lane_of: Mapping[Any, int],
           count: int) -> tuple[dict[Any, tuple[float, float]], list[Box]]:
    """Swimlanes: the steps keep the order of the layered layout along the flow; across it each stands in its lane. Lanes are columns when the flow goes down
    or up, else rows."""
    vertical = settings.direction in ('down', 'up')
    plain = _spread(keys, sizes, links, settings)
    main, cross = (1, 0) if vertical else (0, 1)
    ranks = _ranks(keys, sizes, plain, main)
    extent = [180.0] * (count + 1)
    for _c, rank in ranks:
        for lane in range(count + 1):
            inside = [sizes[k][cross] for k in rank if lane_of.get(k, count) == lane]
            if inside:
                extent[lane] = max(extent[lane], sum(inside) + 24 * (len(inside) - 1) + 60)
    starts = [sum(extent[:lane]) for lane in range(count + 1)]
    placed: dict[Any, tuple[float, float]] = {}
    for centre, rank in ranks:
        for lane in range(count + 1):
            inside = sorted((k for k in rank if lane_of.get(k, count) == lane), key=lambda k: plain[k][cross])
            at = starts[lane] + (extent[lane] - sum(sizes[k][cross] for k in inside) - 24 * (len(inside) - 1)) / 2
            for key in inside:
                along = centre - sizes[key][main] / 2
                placed[key] = (at, along) if vertical else (along, at)
                at += sizes[key][cross] + 24
    far = max((placed[k][main] + sizes[k][main] for k in keys), default=0.0)
    lead = 62.0
    bands = [(starts[n], -lead, extent[n], far + lead + 46) if vertical else (-lead, starts[n], far + lead + 46, extent[n]) for n in range(count)]
    return placed, bands


def _arrange(ctx: Context, appearance: dict[str, Any], settings: Settings) -> None:
    """Places for every element when the picture has owners, lanes or junctions. The author's places and sizes win; what is inside an element the author
    moved moves with it."""
    regions = list(items(ctx.view.props.get('regions')))
    lanes = [n for n, g in enumerate(regions) if isinstance(g, Mapping) and str(g.get('role')) in LANE_ROLES and ref(g.get('scope')) not in ctx.chosen]
    wanted = {r.id: words(meta(r, 'x_partition', 'lane')) for r in ctx.chosen.values() if meta(r, 'x_partition', 'lane')}
    if wanted and not lanes and ctx.lanes:
        for name in dict.fromkeys(wanted.values()):
            lanes.append(len(regions))
            regions.append({'id': 'lane:' + name, 'name': name, 'role': 'lane', 'members': {'items': [{'id': k} for k, v in wanted.items() if v == name]}})
    held, region_of = _owners(ctx, regions)
    lane_of: dict[Any, int] = {}
    for at, n in enumerate(lanes):
        for member in items(regions[n].get('members')):
            if ref(member) in ctx.chosen:
                lane_of[ref(member)] = at
                held.pop(ref(member), None) if held.get(ref(member)) == n else None
        for key, name in wanted.items():
            if name in (regions[n].get('id'), regions[n].get('name')):
                lane_of.setdefault(key, at)
    nary = {r.id: [ref(e.get('element')) for e in items(meta(r, 'x_nary', 'ends')) if isinstance(e, Mapping) and ref(e.get('element')) in ctx.chosen]
            for r in ctx.relations}
    nary = {k: v for k, v in nary.items() if len(v) > 2 and not get(appearance.get(k, {}), 'route', 'via')}
    bent = [r for r in ctx.relations if (meta(r, 'x_interrupt') is True or meta(r, 'x_exception') is True or ref(meta(r, 'x_association_class',
            'class')) in ctx.chosen)
            and r.id not in nary and not get(appearance.get(r.id, {}), 'route', 'via')]
    if not held and not lanes and not nary and not bent:
        return
    children: dict[Any, list[Any]] = {}
    junctions = {('junction', k): v for k, v in nary.items()}
    shared = {}
    # a junction stands in the smallest owner of all its ends
    for key, ends in junctions.items():
        chains = [_chain(e, held)[1:] for e in ends]
        shared[key] = next((o for o in chains[0] if all(o in c for c in chains[1:])), None)
    for key in [*ctx.chosen, *(n for n, g in enumerate(regions) if isinstance(g, Mapping) and n not in lanes and n in set(held.values()) | set(held))]:
        children.setdefault(held.get(key), []).append(key)
    for key, owner in shared.items():
        children.setdefault(owner, []).append(key)
        if owner is not None:
            held[key] = owner
    links: dict[Any, list[tuple[Any, Any]]] = {}

    def link(a: Any, b: Any) -> None:
        first, second = _chain(a, held), _chain(b, held)
        common = next((k for k in first if k in second), None)
        if common in (a, b):
            return
        one = first[first.index(common) - 1] if common is not None else first[-1]
        two = second[second.index(common) - 1] if common is not None else second[-1]
        links.setdefault(common, []).append((one, two))

    for rel in ctx.relations:
        if rel.id not in nary and len(rel.endpoints) > 1 and rel.endpoints[0] in ctx.chosen \
                and rel.endpoints[1] in ctx.chosen and rel.endpoints[0] != rel.endpoints[1]:
            link(rel.endpoints[0], rel.endpoints[1])
            extra = ref(meta(rel, 'x_association_class', 'class'))
            if extra in ctx.chosen:
                link(rel.endpoints[0], extra)
    for key, ends in junctions.items():
        for n, end in enumerate(ends):
            link(*((end, key) if n == 0 else (key, end)))
    sizes: dict[Any, tuple[float, float]] = {}
    inner: dict[Any, dict[Any, tuple[float, float]]] = {}
    bands: list[Box] = []
    order: list[Any] = []
    stack: list[Any] = [None]
    while stack:
        key = stack.pop()
        order.append(key)
        stack.extend(k for k in children.get(key, ()))
    for key in reversed(order):                                                                               # the innermost first
        inside = children.get(key, [])
        if key is None:
            if inside and lanes:
                inner[None], bands = _lanes(inside, sizes, links.get(None, ()), settings, lane_of, len(lanes))
            elif inside:
                inner[None] = _spread(inside, sizes, links.get(None, ()), settings)
        elif isinstance(key, tuple):
            sizes[key] = (JUNCTION, JUNCTION)
        elif not inside:
            sizes[key] = _own_size(ctx.chosen[key], ctx) if isinstance(key, str) else (120.0, 60.0)
        elif isinstance(key, int):
            at = _spread(inside, sizes, links.get(key, ()), settings)
            inner[key] = {k: (x + 30, y + 40) for k, (x, y) in at.items()}
            sizes[key] = (max(x + sizes[k][0] for k, (x, _y) in at.items()) + 60, max(y + sizes[k][1] for k, (_x, y) in at.items()) + 70)
        else:
            record = ctx.chosen[key]
            content = ctx.content(record)
            shape = measure(record, content, ctx) if content is not None else None
            own = shape.size if shape else _natural(record, ctx)
            left, top, right, bottom = shape.inset if shape else (0.0, 0.0, 0.0, 0.0)
            room = shape.gutters if shape else (0.0, 0.0)
            extra = sum(10 + (SMALL_STEP if h else 0) + len(rows) * ROW_STEP for h, rows in shape.rows) + len(shape.content.parts) * 30 if shape else 0.0
            head = top + (shape.head if shape else 40.0) + extra
            groups: dict[int, list[Any]] = {}
            for child in inside:
                groups.setdefault(region_of.get(child, -1)
                        if ref((regions[region_of[child]].get('scope')) if child in region_of else None) == key else -1, []).append(child)
            places: dict[Any, tuple[float, float]] = {}
            # a region: its top, its name, and whether a line parts it
            marks: list[tuple[float, str, bool]] = []
            down, across = head, 0.0
            for n, group in enumerate(groups.values()):
                number = list(groups)[n]
                label = str(regions[number].get('name') or '') if number >= 0 else ''
                shown = '' if label == title(record) else label
                if n or shown:
                    marks.append((down, shown, n > 0))
                at = _spread(group, sizes, links.get(key, ()), settings)
                lead = PAD if not shown else PAD + 8
                places.update({k: (x + left + room[0] + PAD, y + down + lead) for k, (x, y) in at.items()})
                tail = 18.0 if any(isinstance(k, str) and graph_view.is_marker(ctx.chosen[k].role) for k in group) else 0.0
                across = max(across, max(x + sizes[k][0] for k, (x, _y) in at.items()))
                down += lead + max(y + sizes[k][1] for k, (_x, y) in at.items()) + PAD + tail
            needed = max(own[0], across + 2 * PAD + left + right + sum(room)), down + bottom
            slack = (needed[0] - left - right - sum(room) - 2 * PAD - across) / 2
            inner[key] = {k: (x + slack, y) for k, (x, y) in places.items()}
            given = _given(ctx, record, 'size', 'width', 'height')
            sizes[key] = (max(needed[0], given[0]), max(needed[1], given[1])) if given else needed
            ctx.containers[key] = {'regions': marks, 'head': head}
    at_: dict[Any, tuple[float, float]] = {None: (0.0, 0.0)}
    for key in order[1:]:
        base = inner.get(held.get(key), {}).get(key, (0.0, 0.0))
        origin = at_[held.get(key)]
        fixed = _given(ctx, ctx.chosen[key], 'position', 'x', 'y') if isinstance(key, str) else None
        at_[key] = fixed or (origin[0] + base[0], origin[1] + base[1])
    for key in reversed(order):
        if key is None or isinstance(key, tuple):
            continue
        x, y = at_[key]
        w, h = sizes[key]
        # an element moved out of its owner's box widens it
        if key in ctx.containers:
            inside = [ctx.boxes[k] for k in children[key] if k in ctx.boxes]
            x0, y0 = min([x] + [b[0] - PAD for b in inside]), min([y] + [b[1] - ctx.containers[key]['head'] for b in inside])
            w, h = max([x + w] + [b[0] + b[2] + PAD for b in inside]) - x0, max([y + h] + [b[1] + b[3] + PAD for b in inside]) - y0
            x, y = x0, y0
        ctx.boxes[key] = (x, y, w, h)
        if isinstance(key, str):
            about = {**appearance.get(key, {}), 'position': {'x': x, 'y': y}}
            if key in ctx.containers:
                about['size'] = {**(about.get('size') or {}), 'width': w, 'height': h}
            appearance[key] = about
    for at, n in enumerate(lanes):
        if at < len(bands) and not isinstance(regions[n].get('bounds'), Mapping):
            x, y, w, h = bands[at]
            own = regions[n].get('title')
            regions[n] = {**regions[n], 'bounds': {'x': x, 'y': y, 'width': w, 'height': h},
                          'title': own if isinstance(own, Mapping) and own.get('side') or settings.direction in ('down', 'up')
                                  else {**(own if isinstance(own, Mapping) else {}), 'side': 'left'}}
    kept = [g for g in regions if not (isinstance(g, Mapping) and ref(g.get('scope')) in ctx.containers)]      # its owner's outline is that region's frame
    if regions:
        ctx.view.props = {**ctx.view.props, 'regions': {'items': kept}}
    for rel in ctx.relations:
        if len(rel.endpoints) > 1 and not get(appearance.get(rel.id, {}), 'route', 'via'):
            _inward(ctx, appearance, rel, held)
    if nary or bent:
        _routes(ctx, appearance, nary, {r.id for r in bent}, {k: at_[k] for k in junctions})


def _anchor(box: Box, point: tuple[float, float]) -> tuple[str, float]:
    side = planner.side_of_point(box, point)
    fraction = (point[0] - box[0]) / (box[2] or 1) if side in ('north', 'south') else (point[1] - box[1]) / (box[3] or 1)
    return side, max(0.0, min(1.0, fraction))


def _pin(appearance: dict[str, Any], rel_id: str, points: Sequence[tuple[float, float]], a: Box, b: Box) -> None:
    """The route of a relation as the author's own would be written."""
    (side_a, at_a), (side_b, at_b) = _anchor(a, points[0]), _anchor(b, points[-1])
    about = appearance.get(rel_id, {})
    appearance[rel_id] = {**about, 'route': {'source_side': side_a, 'source_fraction': at_a,
            'target_side': side_b, 'target_fraction': at_b, **(about.get('route') or {}),
                                             'via': {'items': [{'x': x, 'y': y} for x, y in points[1:-1]]}}}


def _inward(ctx: Context, appearance: dict[str, Any], rel: Any, held: Mapping[Any, Any]) -> None:
    """A connector between an element and what it holds runs inside it: from its border, straight or with one step, to the near side of the inner one."""
    a, b = rel.endpoints[:2]
    if a == b or a not in ctx.boxes or b not in ctx.boxes:
        return
    reverse = a in _chain(b, held)[1:]
    if not reverse and b not in _chain(a, held)[1:]:
        return
    outer, inner = (ctx.boxes[a], ctx.boxes[b]) if reverse else (ctx.boxes[b], ctx.boxes[a])
    route = get(appearance.get(rel.id, {}), 'route') or {}
    far, near = ('source', 'target') if reverse else ('target', 'source')
    gaps = {'west': inner[0] - outer[0], 'east': outer[0] + outer[2] - inner[0] - inner[2], 'north': inner[1] - outer[1],
            'south': outer[1] + outer[3] - inner[1] - inner[3]}
    side = route.get(far + '_side') or route.get(near + '_side') or min(('west', 'east', 'south'), key=lambda k: gaps[k])
    inside = route.get(near + '_side') or side

    def point(box: Box, where: str, fraction: Any) -> tuple[float, float]:
        f = float(fraction if fraction is not None else 0.5)
        return {'west': (box[0], box[1] + box[3] * f), 'east': (box[0] + box[2], box[1] + box[3] * f), 'north': (box[0] + box[2] * f, box[1]),
                'south': (box[0] + box[2] * f, box[1] + box[3])}[where]
    end = point(inner, inside, route.get(near + '_fraction'))
    flat = side in ('west', 'east')
    if route.get(far + '_side'):
        start = point(outer, side, route.get(far + '_fraction'))
    else:
        start = (point(outer, side, 0.5)[0], end[1]) if flat else (end[0], point(outer, side, 0.5)[1])
    if flat:
        mx = (start[0] + end[0]) / 2
        points = [start, (mx, start[1]), (mx, end[1]), end]
    else:
        my = (start[1] + end[1]) / 2
        points = [start, (start[0], my), (end[0], my), end]
    _pin(appearance, rel.id, points if reverse else points[::-1], ctx.boxes[a], ctx.boxes[b])


def _routes(ctx: Context, appearance: dict[str, Any], nary: Mapping[str, list[str]], bent: set[str], junctions: Mapping[Any, tuple[float, float]]) -> None:
    """The lines of a picture in which one goes through a point the drawing needs to know: an n-ary diamond, the middle an association class hangs from, the
    zigzag of an
    interrupting edge. All are planned together, so they keep clear of each other."""
    keys = [k for k in ctx.chosen if k in ctx.boxes]
    number: dict[str, int] = {k: n for n, k in enumerate(keys)}
    boxes = [ctx.boxes[k] for k in keys]
    legs: list[tuple[str, str, str]] = []                                                                     # the relation, from, to
    for rel in ctx.relations:
        if rel.id in nary:
            x, y = junctions[('junction', rel.id)]
            number[rel.id] = len(boxes)
            boxes.append((x, y, JUNCTION, JUNCTION))
            legs += [(rel.id, end, rel.id) for end in nary[rel.id]]
        elif len(rel.endpoints) > 1 and rel.endpoints[0] in number and rel.endpoints[1] in number and rel.endpoints[0] != rel.endpoints[1] \
                and not get(appearance.get(rel.id, {}), 'route', 'via'):
            legs.append((rel.id, rel.endpoints[0], rel.endpoints[1]))
    wanted = []
    for rel_id, a, b in legs:
        route = get(appearance.get(rel_id, {}), 'route') or {}
        ends = []
        for key, end in ((a, 'source'), (b, 'target')):
            side = route.get(end + '_side') if rel_id not in nary else None
            box = boxes[number[key]]
            f = float(route.get(end + '_fraction', 0.5)) if side else 0.5
            at = {'north': (box[0] + box[2] * f, box[1]), 'south': (box[0] + box[2] * f, box[1] + box[3]), 'west': (box[0], box[1] + box[3] * f),
                  'east': (box[0] + box[2], box[1] + box[3] * f)}.get(str(side))
            ends.append(planner.End(number[key], at, side if at else None))
        wanted.append(planner.Connector(*ends))
    planned = planner.route_connectors(boxes, wanted) if wanted else None
    lines: dict[str, list[tuple[str, list[tuple[float, float]]]]] = {}
    for n, (rel_id, a, b) in enumerate(legs):
        if planned and planned[n].routed and len(planned[n].points) > 1:
            points = [(float(x), float(y)) for x, y in planned[n].points]
        else:
            one, two = boxes[number[a]], boxes[number[b]]
            points = [planner.side_mid(one, planner.facing_side(one, two)), planner.side_mid(two, planner.facing_side(two, one))]
        lines.setdefault(rel_id, []).append((a, points))
    records = {r.id: r for r in ctx.relations}
    for rel_id, found in lines.items():
        rel = records[rel_id]
        if rel_id in nary:
            x, y = junctions[('junction', rel_id)]
            centre = (x + JUNCTION / 2, y + JUNCTION / 2)
            legs_of = dict(found)
            first, second = rel.endpoints[:2]
            if first not in legs_of or second not in legs_of:
                continue
            _pin(appearance, rel_id, [*legs_of[first], centre, *reversed(legs_of[second])], ctx.boxes[first], ctx.boxes[second])
            ctx.junctions[rel_id] = {'centre': centre, 'spokes': {k: [*v, centre] for k, v in found if k not in (first, second)}}
            continue
        points = found[0][1]
        if rel_id in bent:
            n = max(range(1, len(points)), key=lambda i: abs(points[i][0] - points[i - 1][0]) + abs(points[i][1] - points[i - 1][1]))
            p, q = points[n - 1], points[n]
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            if ref(meta(rel, 'x_association_class', 'class')) in ctx.chosen:
                ctx.middles[rel_id] = (mx, my)
                points.insert(n, (mx, my))
            elif abs(q[0] - p[0]) + abs(q[1] - p[1]) > 24:
                flat, sign = abs(q[0] - p[0]) > abs(q[1] - p[1]), 1 if q[0] + q[1] > p[0] + p[1] else -1
                points[n:n] = [(mx + along * sign, my + aside)
                        if flat else (mx + aside, my + along * sign) for along, aside in ((-10, 0), (5, -10), (-5, 10), (10, 0))]
        _pin(appearance, rel_id, points, ctx.boxes[rel.endpoints[0]], ctx.boxes[rel.endpoints[1]])


# ---- the hooks ---------------------------------------------------------------------------------------------------------------------------------------------

def context(view: Any = None) -> Context | None:
    """The context of the drawing in hand (set by ``plan``)."""
    ctx = getattr(_held, 'context', None)
    return ctx if ctx is not None and (view is None or ctx.view.id == view.id) else None


def _finish(ctx: Context) -> Iterator[dict[str, Any]]:
    """The dashed line of an association class, and the diamond and the further ends of an n-ary association."""
    page = get(ctx.view.props, 'background', 'color')
    page = page if isinstance(page, str) else '#ffffff'

    def item(target: str, points: Sequence[tuple[float, float]], prims: list[dict[str, Any]], grow: float = 12.0) -> dict[str, Any]:
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        return {'target': target, 'layer': 'relations', 'bounds': {'x': min(xs) - grow, 'y': min(ys) - grow,
                'width': max(xs) - min(xs) + 2 * grow, 'height': max(ys) - min(ys) + 2 * grow},
                'transform': [1, 0, 0, 1, 0, 0], 'primitives': prims}

    records = {r.id: r for r in ctx.relations}
    for rel_id, (x, y) in ctx.middles.items():
        box = ctx.boxes[ref(meta(records[rel_id], 'x_association_class', 'class'))]
        near = (x, y, 0.0, 0.0)
        end = planner.side_mid(box, planner.facing_side(box, near))
        yield item(rel_id, [(x, y), end], [path([(x, y), end], LINE, 1.5, '6 4')])
    for rel_id, about in ctx.junctions.items():
        x, y = about['centre']
        ends = {ref(e.get('element')): e for e in items(meta(records[rel_id], 'x_nary', 'ends')) if isinstance(e, Mapping)}
        for end, spoke in about['spokes'].items():
            words_ = ' '.join(w for w in (words(ends[end].get('role')), words(ends[end].get('multiplicity'))) if w)
            dx, dy = spoke[1][0] - spoke[0][0], spoke[1][1] - spoke[0][1]
            label = [text(words_, spoke[0][0] + (6 if dx >= 0 else -6), spoke[0][1] + (-6 if abs(dx) >= abs(dy) or dy < 0 else 16),
                    SMALL, anchor='' if dx >= 0 else 'end')] if words_ else []
            yield item(rel_id, spoke, [path(spoke, LINE, 2.0), *label], 18.0)
        half = JUNCTION / 2
        diamond = [(x, y - half), (x + half, y), (x, y + half), (x - half, y)]
        yield item(rel_id, diamond, [path(diamond, LINE, 1.5, '', page, True)], 2.0)


def hooks(describe: Callable[[Any, Context], Content | None], extra: Callable[..., list[dict[str, Any]]] | None = None, lanes: bool = False,
          room: Callable[[Any, Context], tuple[float, float] | None] | None = None) -> tuple[Callable[..., Any], ...]:
    """``plan``, ``size``, ``element`` and ``finish`` for a module of ``graph_view.MODULES``. ``extra(ctx, nodes, document)`` adds what only that method
    draws; ``room(record, ctx)`` is the size of an
    element that holds such a drawing."""

    def plan(elements: Sequence[Any], relations: Sequence[Any], appearance: Mapping[str, Any], view: Any,
            document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> dict[str, Any]:
        from . import scene
        ctx = Context(document, elements, relations, view, appearance)
        ctx.lanes, ctx.describe, ctx.room = lanes, describe, room
        _held.context = ctx
        out = dict(appearance)
        for rel in relations:
            out[rel.id] = _at_ports(rel, _caption(rel, out.get(rel.id, {})), ctx)
        _arrange(ctx, out, scene._layout_settings(view.props, ctx.profile))
        return out

    def size(record: Any, spec: Any, view: Any) -> tuple[float, float] | None:
        ctx = context(view)
        return _natural(record, ctx) if ctx else None

    def element(record: Any, spec: Any, x: float, y: float, w: float, h: float, view: Any) -> dict[str, Any] | None:
        ctx = context(view)
        return draw(record, spec, x, y, w, h, ctx) if ctx else None

    def finish(nodes: Sequence[Any], relations: Sequence[Any], document: Mapping[str, Any], view: Any) -> list[dict[str, Any]]:
        ctx = context(view)
        if ctx is None:
            return []
        ctx.boxes.update({n.id: n.box for n in nodes})
        out = list(_finish(ctx)) + (extra(ctx, nodes, document) if extra else [])
        _held.context = None
        return out

    return plan, size, element, finish
