##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Screen wireframes and screen flows, ``wireframe.ui@1``, ``wireframe.ui@2`` and ``wireframe.flow@1`` (``WIREFRAME-RULES.md``; the shape of each control is
the one ``rendering-shapes.md`` gives its role, the frame of a screen the one of ``group-titles.md``, the region's arrow end rule 3 of
``rendering-attachment.md``).

A screen is a ``ui.frame`` that scopes a region of the view: it is drawn as that region's frame, with its controls from top to bottom; several screens stand
side by side. A screen flow adds ``navigation`` arrows. Nothing here describes behaviour: it draws labels, placeholders, options, ticks, column headers and
marked regions.

The rules give no sizes or positions for the following, so they are Studio's own choice, not the standard's: the size of a control (``HEIGHTS``, 240 to 420
wide, lists, grids and tab rows up to 640), 16 between controls, 64 between screens, the boxes of a screen as wide as its widest control and buttons, labels,
ticks and radios as wide as their text, three empty rows in a grid, the type hint at 9 under a column name at 11, the small title of an input at 11, tabs
that are cut when they do not fit, and the whole path of a navigation arrow: it leaves its control sideways, runs in the space between two screens, or above
the screens when it passes one, and enters at the top of the screen it leads to, with its label on the line beside the control; more than three arrows into
one side of a screen share one arrowhead. Controls that are in no region stand in columns of their own after the screens."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import card as card_module, edges, fonts, groups, parse, proc_members as members_of, relations as relations_module, routing, shapes
from . import proc_shared_lii as s

MOVABLE = True                                              # a screen or control stands where its ``position`` says
CONTROLS = ('ui.label', 'ui.input', 'ui.button', 'ui.checkbox', 'ui.list', 'ui.image')
CONTROLS_2 = ('ui.radio', 'ui.dropdown', 'ui.grid', 'ui.tabs')
FITTED = ('ui.button', 'ui.label', 'ui.checkbox', 'ui.radio')        # as wide as their text; the others fill the screen's column
ROLE_COLOUR = '#6D4C91'
HINT, INK, SLATE, RULE = '#94a3b8', '#1e293b', '#64748b', '#cbd5e1'
HEIGHTS = {'ui.label': 28.0, 'ui.input': 40.0, 'ui.button': 36.0, 'ui.checkbox': 28.0, 'ui.radio': 28.0,
           'ui.dropdown': 36.0, 'ui.list': 76.0, 'ui.image': 140.0, 'ui.tabs': 90.0}
NARROW, WIDE, WIDEST = 240.0, 420.0, 640.0
SIDE, HEAD, FOOT = 30.0, 40.0, 30.0                         # the room of a group around its members (group-titles.md)
GAP, SCREEN_GAP, COLUMN_HEIGHT = 16.0, 64.0, 720.0
LEFT, TOP = 32.0, 64.0
LINE, TITLE_BAND, HEADER, ROW, TAB_W, TAB_H = 18.0, 22.0, 24.0, 20.0, 118.0, 24.0
CHANNEL, LABEL_SIZE, LABEL_WIDE, LABEL_LINES = 12.0, 12.0, 180.0, 6
TRUNK = 3                                                   # more arrows than this into one side of a screen share one arrowhead
Box = tuple[float, float, float, float]


@dataclass
class Block:
    """A frame with what it holds: a region of the view, a screen without a region, or the controls that are in no region."""
    name: str = ''
    frame: parse.Record | None = None                       # the ui.frame it is the picture of
    group: Mapping[str, Any] | None = None
    parts: list[Any] = field(default_factory=list)          # records and blocks, in order
    framed: bool = True
    box: Box = (0.0, 0.0, 0.0, 0.0)


def _meta(record: parse.Record) -> Mapping[str, Any]:
    return s.metadata(record, 'x_ui')


def _width(text: str, size: float, weight: float = 400, font: str = 'sans') -> float:
    return fonts.text_width(text, font, size, weight)


def _cut(text: str, width: float, size: float, weight: float = 400, font: str = 'sans') -> str:
    return card_module.cut_with_ellipsis(text, max(8.0, width), lambda t: _width(t, size, weight, font))


def _lines(text: str, width: float, size: float, weight: float = 400, font: str = 'sans') -> list[str]:
    return card_module.cut_lines(text, max(20.0, width), lambda t: _width(t, size, weight, font), 64, True)[0]


def columns(record: parse.Record) -> list[dict[str, Any]]:
    """The header columns of a grid: ``name``, ``datatype`` and the relative ``width`` (1 when none is written)."""
    found = _meta(record).get('columns')
    out = []
    for c in (found.get('items') if isinstance(found, Mapping) else None) or []:
        if isinstance(c, Mapping):
            width = c.get('width')
            good = isinstance(width, (int, float)) and not isinstance(width, bool) and width > 0
            out.append({'name': str(c.get('name', '')), 'datatype': str(c.get('datatype') or ''), 'width': float(width) if good else 1.0})
    return out


def rows_of(record: parse.Record, elements: Mapping[str, parse.Record]) -> list[str]:
    """What a list lists. The rules do not say where its rows are written, so the three places that can hold them are read: its members, its data, its
    ``options``."""
    listed = [s.title_of(elements[i]) for i in members_of.ids(record.props.get('members')) if i in elements]
    if listed:
        return listed
    data = s.deep(record.props, 'data', 'rows', 'items')
    if isinstance(data, list):
        return [' · '.join(members_of.texts(row)) for row in data]
    return members_of.texts(_meta(record).get('options'))


def label_of(relation: parse.Record) -> str:
    """The label of a connector: its title, and for a navigation arrow the trigger, action and url after it, joined with a middle dot."""
    title = relation.props.get('title') or relation.props.get('name')
    if relation.role != 'navigation':
        return str(title or '')
    return ' · '.join(str(p) for p in (title, *(_meta(relation).get(k) for k in ('trigger', 'action', 'url'))) if p not in (None, '', True))


class Wireframe:
    def __init__(self, view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> None:
        from . import scene as host
        self.view, self.document, self.diagnostics, self.host = view, document, diagnostics, host
        self.profile = str(view.props.get('profile') or view.role)
        self.elements = {r.id: r for r in document['records'] if r.kind == 'element'}
        self.chosen, self.relations = members_of.chosen(view, document)
        self.appearance = {u['target']: u['props'] for u in view.uses}
        self.regions = members_of.owned(document, 'ui.region')
        self.listed = {r.id: image for image, found in self.regions.items() if self.elements[image].role == 'ui.image' for r in found}
        self.specs: dict[str, Any] = {}
        self.boxes: dict[str, Box] = {}                                     # every drawn element, screens and image regions included
        self.blocks: dict[str, Block] = {}                                  # a screen's block by the id of its ui.frame
        self.parent: dict[int, Block] = {}
        self.holder: dict[str, Block] = {}                                  # the block a control is in
        layout = view.props.get('layout') if isinstance(view.props.get('layout'), Mapping) else {}

        def number(key: str, usual: float) -> float:
            value = host._num(layout.get(key))
            return usual if value is None else value

        self.across = layout.get('direction') in ('right', 'left')
        self.gap, self.screen_gap = max(8.0, number('row_gap', GAP)), max(8.0, number('gap', SCREEN_GAP))

    # ---- what stands where ------------------------------------------------------------------------------------------------------------------------------
    def spec(self, record: parse.Record) -> Any:
        if record.id not in self.specs:
            self.specs[record.id] = self.host._card_spec(record, self.appearance.get(record.id, {}), self.view.props, None)
        return self.specs[record.id]

    def position(self, record: parse.Record | None) -> tuple[float, float] | None:
        at = self.appearance.get(record.id, {}).get('position') if record is not None else None
        x, y = (self.host._num(at.get('x')), self.host._num(at.get('y'))) if isinstance(at, Mapping) else (None, None)
        return (x, y) if x is not None and y is not None else None

    def issue(self, code: str, message: str, target: str, severity: str = 'warning') -> None:
        self.diagnostics.append({'code': code, 'severity': severity, 'message': message, 'target': target})

    def blocks_of_view(self) -> list[Block]:
        """The regions of the view as nested blocks, the screens that scope no region, and the controls that are in no region."""
        groups_ = [g for g in (s.deep(self.view.props, 'regions', 'items') or []) if isinstance(g, Mapping)]
        drawable = {r.id: r for r in self.chosen if r.id not in self.listed}
        made: list[Block] = []
        by_id: dict[str, Block] = {}
        for g in groups_:
            scope = g.get('scope')
            key = str(scope.get('id') or scope.get('name')) if isinstance(scope, Mapping) else None
            frame = self.elements.get(key) if key else None
            frame = frame if frame is not None and frame.role == 'ui.frame' and frame.id not in self.blocks else None
            block = Block(str(g.get('name') or (s.title_of(frame) if frame is not None else '')), frame, g)
            made.append(block)
            if isinstance(g.get('id'), str):
                by_id[g['id']] = block
            if frame is not None:
                self.blocks[frame.id] = block
        used: set[str] = set()

        def put(block: Block, inner: Block) -> None:
            above: Block | None = block
            while above is not None:                                        # a region never goes inside itself
                if above is inner:
                    return
                above = self.parent.get(id(above))
            if id(inner) not in self.parent:
                self.parent[id(inner)] = block
                block.parts.append(inner)

        for g, block in zip(groups_, made):
            for member in members_of.ids(g.get('members')):
                if block.frame is not None and member == block.frame.id:
                    continue
                if member in self.blocks:
                    put(block, self.blocks[member])
                elif member in drawable and member not in used:
                    used.add(member)
                    block.parts.append(drawable[member])
                elif member in by_id:
                    put(block, by_id[member])
        for g, block in zip(groups_, made):
            if g.get('parent') in by_id:
                put(by_id[g['parent']], block)
        top = [b for b in made if id(b) not in self.parent]
        loose = Block(framed=False)
        for record in drawable.values():
            if record.id in used or record.id in self.blocks:
                continue
            if record.role == 'ui.frame':
                self.blocks[record.id] = Block(s.title_of(record), record)
                top.append(self.blocks[record.id])
            else:
                loose.parts.append(record)
        if loose.parts:
            top.append(loose)
        self.check(top)
        return top

    def check(self, top: Sequence[Block]) -> None:
        """The warnings of the rules: a control outside every screen, and a region that no image lists."""
        known = (*CONTROLS, *CONTROLS_2)

        def walk(block: Block, inside: bool) -> None:
            inside = inside or (block.frame is not None and block.group is not None)
            for part in block.parts:
                if isinstance(part, Block):
                    walk(part, inside)
                elif part.role == 'ui.region':
                    self.issue('SBN-UI-REGION', 'A region belongs to an image: list it as a member of the image it marks', part.id)
                elif part.role in known and not inside:
                    self.issue('SBN-UI-FRAME', 'This control is not in a view region that is scoped to a ui.frame', part.id)

        for block in top:
            walk(block, False)

    def natural(self, r: parse.Record) -> tuple[float, float]:
        """The width a control needs, and the width it may grow to."""
        spec, x = self.spec(r), _meta(r)
        title = _width(spec.title, 15, 600, spec.font)
        if r.role == 'ui.grid':
            found = columns(r)
            unit = max((max(48.0, _width(c['name'], 11, 600) + 16, _width(c['datatype'], 9) + 16) / c['width'] for c in found), default=0.0)
            return min(WIDEST, max(NARROW, _width(spec.title, 12, 600, spec.font) + 16, unit * sum(c['width'] for c in found))), WIDEST
        if r.role == 'ui.tabs':
            return min(WIDEST, max(NARROW, sum(max(TAB_W, _width(t, 12, 600) + 16) for t in members_of.texts(x.get('options')) or [spec.title]))), WIDEST
        if r.role == 'ui.list':
            widest = max((_width(t, 13) for t in rows_of(r, self.elements)), default=0.0)
            return min(WIDE, max(NARROW, title + 24, widest + 24)), WIDE
        if r.role == 'ui.button':
            return min(WIDE, max(96.0, title + 32)), WIDE
        if r.role in FITTED:
            return min(WIDE, _width(spec.title, 14, 400, spec.font) + (10 if r.role == 'ui.label' else 36)), WIDE
        if r.role == 'ui.dropdown':
            return min(WIDE, max(NARROW, _width(self.shown(r)[0], 14) + 48)), WIDE
        hint = _width(str(x.get('placeholder') or ''), 14)
        return min(WIDE, max(NARROW, title + 24, hint + 24)), WIDE

    def shown(self, r: parse.Record) -> tuple[str, str]:
        """What a closed dropdown shows, and its colour: its first option, else its placeholder in grey, else its title."""
        options = members_of.texts(_meta(r).get('options'))
        if options:
            return options[0], INK
        hint = _meta(r).get('placeholder')
        return (str(hint), HINT) if hint not in (None, '', True) else (self.spec(r).title, INK)

    def size(self, r: parse.Record, width: float) -> tuple[float, float]:
        """The box of a control in a column of this width. A size that the author wrote wins."""
        spec = self.spec(r)
        if r.role not in (*CONTROLS, *CONTROLS_2, 'ui.region'):
            n = card_module.layout(spec)
            return n['width'], n['height']
        w = float(spec.width or (self.natural(r)[0] if r.role in FITTED else width))
        h = HEIGHTS.get(r.role, 90.0)
        if r.role in ('ui.label', 'ui.checkbox', 'ui.radio'):
            h += LINE * (len(_lines(spec.title, w - (8 if r.role == 'ui.label' else 32), 14, 400, spec.font)) - 1)
        elif r.role == 'ui.input' and _meta(r).get('placeholder'):
            h = 50.0
        elif r.role == 'ui.list' and (found := len(rows_of(r, self.elements))):
            h = TITLE_BAND + ROW * found + 4
        elif r.role == 'ui.grid':
            h = TITLE_BAND + HEADER + 3 * ROW
        return w, float(spec.height or h)

    def arrange(self, block: Block) -> None:
        """Sizes the block with its left top at (0, 0) and puts its parts, in the block's own coordinates, in ``self.local``."""
        room = (SIDE, HEAD, SIDE, FOOT) if block.framed else (0.0, 0.0, 0.0, 0.0)
        for part in block.parts:
            if isinstance(part, Block):
                self.arrange(part)
            else:
                self.holder[part.id] = block
        wanted = [part.box[2] for part in block.parts if isinstance(part, Block)]
        wanted += [float(self.spec(p).width or self.natural(p)[0]) if p.role.startswith('ui.') else self.size(p, 0)[0]
                   for p in block.parts if not isinstance(p, Block)]
        widest = max(wanted, default=0.0)
        x, y, right, bottom = room[0], room[1], room[0], room[1]
        for part in block.parts:
            if isinstance(part, Block):
                w, h = part.box[2:]
            else:
                w, h = self.size(part, self.natural(part)[0] if self.across or not block.framed else min(widest, self.natural(part)[1]))
            if not block.framed and y > 0 and y + h > COLUMN_HEIGHT:          # the controls in no region fill columns
                x, y = right + self.screen_gap, 0.0
            if isinstance(part, Block):
                part.box = (x, y, w, h)
            else:
                self.boxes[part.id] = (x, y, w, h)
            right, bottom = max(right, x + w), max(bottom, y + h)
            if self.across and block.framed:
                x = right + self.gap
            else:
                y += h + self.gap
        spec = self.spec(block.frame) if block.frame is not None else None
        title = _width(block.name, 13, 600) + 18 if block.framed else 0.0
        given = block.group.get('bounds') if block.group is not None and groups._explicit(block.group) else None
        w = max(right + room[2], title, NARROW if block.framed and not block.parts else 0.0, float((spec and spec.width) or 0))
        h = max(bottom + room[3], 120.0 if block.framed and not block.parts else 0.0, float((spec and spec.height) or 0))
        block.box = (0.0, 0.0, float(given['width']), float(given['height'])) if given else (0.0, 0.0, w, h)

    def records_in(self, block: Block) -> list[parse.Record]:
        return [r for p in block.parts for r in (self.records_in(p) if isinstance(p, Block) else [p])]

    def settle(self, block: Block, x: float, y: float) -> None:
        """Moves the block to its place; the positions the author gave its controls win, and its frame then goes round them."""
        block.box = (x, y, block.box[2], block.box[3])
        moved = False
        for part in block.parts:
            if isinstance(part, Block):
                at = self.anchor(part) or (x + part.box[0], y + part.box[1])
                moved = moved or at != (x + part.box[0], y + part.box[1])
                self.settle(part, *at)
            else:
                b = self.boxes[part.id]
                at = self.position(part)
                moved = moved or at is not None
                self.boxes[part.id] = (*(at or (x + b[0], y + b[1])), b[2], b[3])
        if moved and block.framed and not (block.group is not None and groups._explicit(block.group)):
            inner = [p.box if isinstance(p, Block) else self.boxes[p.id] for p in block.parts]
            x0, y0 = min(b[0] for b in inner) - SIDE, min(b[1] for b in inner) - HEAD
            right = max(b[0] + b[2] for b in inner) + SIDE
            block.box = (x0, y0, max(right - x0, _width(block.name, 13, 600) + 18), max(b[1] + b[3] for b in inner) + FOOT - y0)
        if block.frame is not None:
            self.boxes[block.frame.id] = block.box

    def anchor(self, block: Block) -> tuple[float, float] | None:
        """Where the author put a block: the bounds of its region, the position of its frame, or the place that puts its first placed control where it was
        written."""
        if block.group is not None and groups._explicit(block.group):
            b = block.group['bounds']
            return float(b['x']), float(b['y'])
        at = self.position(block.frame)
        if at is not None:
            return at
        for part in block.parts:
            if not isinstance(part, Block) and (at := self.position(part)) is not None:
                b = self.boxes[part.id]
                return at[0] - b[0], at[1] - b[1]
        return None

    # ---- the connectors ----------------------------------------------------------------------------------------------------------------------------------
    def part_boxes(self) -> None:
        """The boxes of the image regions: fractions of the drawn box of their image."""
        for region, image in self.listed.items():
            b = _meta(self.elements[region]).get('bounds')
            box = self.boxes.get(image)
            if box is None:
                continue
            f = [self.host._num(b.get(k)) for k in ('x', 'y', 'width', 'height')] if isinstance(b, Mapping) else [None]
            if any(v is None for v in f) or not (0 <= f[0] <= 1 and 0 <= f[1] <= 1 and 0 < f[2] <= 1 and 0 < f[3] <= 1):
                self.issue('region-bounds', 'This region is not drawn: its bounds must be fractions of the image '
                           '(x and y 0 to 1, width and height above 0, at most 1)', region)
                continue
            self.boxes[region] = (box[0] + f[0] * box[2], box[1] + f[1] * box[3], f[2] * box[2], f[3] * box[3])

    def end_of(self, end: tuple[str, str | None]) -> str:
        """The element a connector's end is drawn at: a region of an image when the end names one, else the element."""
        key, member = end
        if member is not None:
            found = members_of.named(member, self.regions.get(key, ()))
            if found is not None:
                return found.id
        return key

    def draw(self) -> tuple[list[dict[str, Any]], None]:
        top = self.blocks_of_view()
        for block in top:
            self.arrange(block)
        anchors = {id(b): self.anchor(b) for b in top}
        links = []
        for r in self.relations:
            e = members_of.ends(r)
            pair = (self.end_of(e[0]), self.end_of(e[1])) if e else ('', '')
            if r.role == 'navigation' and e and pair[1] in self.elements and self.elements[pair[1]].role != 'ui.frame':
                self.issue('navigation-target', 'A navigation arrow leads to a screen: its target must be a ui.frame', r.id, 'error')
            links.append((r, *pair))
        home = {r.id: b for b in top for r in self.records_in(b)}
        home.update({f: self.top_of(b) for f, b in self.blocks.items()})
        home.update({region: home[image] for region, image in self.listed.items() if image in home})
        by_author = any(a is not None for a in anchors.values())             # placed by hand: no row of screens for the planned lines to run between
        planned = None if by_author else self.plan(top, [a for a in links if a[1] in home and a[2] in home], home)
        x = max((anchors[id(b)][0] + b.box[2] + self.screen_gap for b in top if anchors[id(b)] is not None), default=LEFT)
        y = TOP
        if planned is not None:
            x, y = LEFT + planned.width(0), TOP + planned.lanes()
        for n, block in enumerate(top):
            if anchors[id(block)] is not None:
                self.settle(block, *anchors[id(block)])
                continue
            self.settle(block, x, y)
            x = block.box[0] + block.box[2] + (planned.width(n + 1) if planned is not None else self.screen_gap)
        self.part_boxes()
        drawn = planned.draw() if planned is not None else {}
        items = [i for b in top for i in self.frames(b)] + [i for b in top for i in self.contents(b)]
        rest = [a for a in links if a[0].id not in drawn]
        items += members_of.connect(self.nodes(rest), [self.relation(*a) for a in rest], self.view, self.profile, self.diagnostics,
                                    {'object_clearance': self.gap * 0.35, 'port_clearance': self.gap * 0.75})
        lines, labels = [d[0] for d in drawn.values()], [d[1] for d in drawn.values() if d[1] is not None]
        return [*items, *lines, *labels], None

    def top_of(self, block: Block) -> Block:
        while id(block) in self.parent:
            block = self.parent[id(block)]
        return block

    def plan(self, top: Sequence[Block], arrows: Sequence[tuple[parse.Record, str, str]], home: Mapping[str, Block]) -> 'Gutters | None':
        at = {id(b): n for n, b in enumerate(top)}
        plan = Gutters(self, top)
        props = self.view.props
        numbered = s.deep(props, 'legend', 'mode') == 'numbers' or s.deep(props, 'layout', 'routing') not in (None, 'orthogonal')
        for r, a, z in arrows:
            look = self.appearance.get(r.id, {})
            route = look.get('route')
            own = isinstance(route, Mapping) and any(route.get(k) for k in ('via', 'source_side', 'target_side', 'routing', 'callout'))
            if own or numbered or s.metadata(r, 'x_endlabels') or 'numbers' in (s.deep(look, 'label', 'mode'), s.deep(r.props, 'label', 'mode')):
                continue                                                    # what the author chose for a line is drawn by the shared connector drawing
            plan.add(r, a, z, at[id(home[a])], at[id(home[z])])
        return plan if plan.arrows else None

    def nodes(self, rest: Sequence[tuple[parse.Record, str, str]]) -> list[edges.Node]:
        """What the shared connector drawing sees: screens are frames (a line may cross them, a label may not stand on them), and so is an image one of whose
        regions is an end."""
        ends = {e for _r, a, z in rest for e in (a, z)}
        open_ = {*self.blocks, *(self.listed[e] for e in ends if e in self.listed)}
        return [edges.Node(key, 'network.rack' if key in open_ else self.elements[key].role, box)
                for key, box in self.boxes.items() if key not in self.listed or key in ends]

    def relation(self, r: parse.Record, a: str, z: str) -> edges.Relation:
        title = label_of(r)
        appearance = dict(self.appearance.get(r.id, {}))
        route = dict(appearance.get('route') or {}) if isinstance(appearance.get('route') or {}, Mapping) else {}
        for end, other, key in ((a, z, 'source_side'), (z, a, 'target_side')):
            if end in self.listed and end in self.boxes and other in self.boxes and not route.get(key):
                route[key] = region_side(self.boxes[end], self.boxes[other])
        return edges.Relation(r.id, r.role, a, z, members_of.captioned(r, title), {**appearance, 'route': route} if route else appearance)

    # ---- the drawing of what stands there ---------------------------------------------------------------------------------------------------------------
    def frames(self, block: Block) -> list[dict[str, Any]]:
        out = []
        if block.framed:
            if block.group is None and not block.parts:
                spec = self.spec(block.frame)
                out.append(s.item(block.frame.id, block.box, self.placed(self.shape(block.frame, 'ui.frame', *block.box[2:], [spec.title]), block.box)))
            else:
                group = {**(block.group or {}), 'name': block.name}
                title = s.deep(self.view.props, 'region', 'title')
                item = groups.group_item(group, block.box, s.deep(title, 'side'), s.deep(title, 'align'), group.get('role'), self.profile)
                if block.frame is not None:
                    item['target'] = block.frame.id
                    self.paint_frame(item, block.frame)
                out.append(item)
        return out + [i for part in block.parts if isinstance(part, Block) for i in self.frames(part)]

    def paint_frame(self, item: dict[str, Any], frame: parse.Record) -> None:
        """The author's own colours of a screen; the usual frame has a plain outline and no fill."""
        for source in (frame.props, self.appearance.get(frame.id, {})):
            fill, stroke = s.deep(source, 'background', 'color'), s.deep(source, 'border', 'color')
            if isinstance(fill, str):
                item['primitives'][0]['paint']['fill'] = fill
            if isinstance(stroke, str):
                item['primitives'][0]['paint']['stroke'] = stroke
        for prim in item['primitives']:
            for run in prim.get('runs', ()):
                run['style']['fill'] = self.spec(frame).text_colour

    def contents(self, block: Block) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for part in block.parts:
            if isinstance(part, Block):
                out += self.contents(part)
                continue
            box = self.boxes[part.id]
            if part.role not in (*CONTROLS, *CONTROLS_2, 'ui.region'):
                out.append(card_module.card_item(self.spec(part), box[0], box[1]))
                continue
            out.append(s.item(part.id, box, self.placed(self.control(part, box[2], box[3]), box)))
            for region in self.regions.get(part.id, ()) if part.role == 'ui.image' else ():
                if region.id in self.boxes:
                    b = self.boxes[region.id]
                    out.append(s.item(region.id, b, self.placed(self.control(region, b[2], b[3]), b)))
        return out

    @staticmethod
    def placed(prims: Sequence[dict[str, Any]], box: Box) -> list[dict[str, Any]]:
        x, y = box[0], box[1]
        out = []
        for p in prims:
            if p['kind'] == 'text':
                out.append({**p, 'runs': [{**r, 'x': r['x'] + x, 'y': r['y'] + y} for r in p['runs']]})
            elif p['kind'] == 'path':
                out.append({**p, 'd': card_module.translate_path(p['d'], x, y)})
            else:
                out.append({**p, 'bounds': {**p['bounds'], 'x': p['bounds']['x'] + x, 'y': p['bounds']['y'] + y}})
        return out

    def shape(self, r: parse.Record, role: str, w: float, h: float, lines: Sequence[str]) -> list[dict[str, Any]]:
        """The shape of the role with these lines at its text, about the same middle; the author's own colours replace the shape's."""
        spec = self.spec(r)
        usual = (self.host.roles.element_role(role, None) or {}).get('fill')
        colour = spec.border or (spec.symbol if spec.symbol != ROLE_COLOUR else None)
        prims = shapes.draw(role, w, h, fill=None if spec.fill == usual else spec.fill, stroke=colour)
        out = [p for p in prims if p['kind'] != 'text']
        run = next(p for p in prims if p['kind'] == 'text')['runs'][0]
        style = {**run['style'], **({'fill': spec.text_colour} if spec.text_colour != card_module.TEXT_COLOUR else {}), **spec.text_style}
        for n, text in enumerate(lines):
            y = run['y'] + (n - (len(lines) - 1) / 2) * LINE
            out.append({'kind': 'text', 'runs': [{'text': text, 'x': run['x'], 'y': y, 'fontKey': spec.font, 'style': dict(style)}]})
        return out

    def control(self, r: parse.Record, w: float, h: float) -> list[dict[str, Any]]:
        spec, x, role = self.spec(r), _meta(r), r.role
        title = spec.title
        if role in ('ui.checkbox', 'ui.radio'):
            prims = self.shape(r, role, w, h, _lines(title, w - 32, 14, 400, spec.font))
            if x.get('checked') is True:
                prims.append(s.path('M4,%sL9,%sL16,%s' % tuple(card_module._fmt(h / 2 + d) for d in (0, 5, -5)), 'none', INK, 2) if role == 'ui.checkbox'
                             else s.oval(5, h / 2 - 5, 10, 10, INK, 'none', 0))
            return prims
        if role == 'ui.label':
            return self.shape(r, role, w, h, _lines(title, w - 8, 14, 400, spec.font))
        if role == 'ui.input' and x.get('placeholder'):
            return [*self.shape(r, role, w, h, ()), s.label(_cut(title, w - 20, 11, 600, spec.font), 10, 17, 11, INK, **{'font-weight': 600}),
                    s.label(_cut(str(x['placeholder']), w - 20, 14), 10, h - 14, 14, HINT)]
        if role == 'ui.dropdown':
            text, colour = self.shown(r)
            prims = self.shape(r, role, w, h, [_cut(text, w - 40, 14)])
            if colour == HINT:
                prims[-1]['runs'][0]['style']['fill'] = HINT
            return prims
        if role == 'ui.region':
            return self.shape(r, role, w, h, [_cut(title, w - 12, 12)])
        if role == 'ui.list' and (found := rows_of(r, self.elements)):
            prims = [self.shape(r, role, w, h, ())[0], s.label(_cut(title, w - 16, 12, 600, spec.font), 8, 15, 12, '#334155', **{'font-weight': 600})]
            room = max(1, int((h - TITLE_BAND) // ROW))
            shown = found if len(found) <= room else [*found[:room - 1], card_module.ELLIPSIS]
            for n, text in enumerate(shown):
                top = TITLE_BAND + n * ROW
                prims += [s.line((12, top), (w - 12, top), RULE, 1), s.label(_cut(text, w - 24, 13), 12, top + 15, 13, INK)]
            return prims
        if role == 'ui.grid':
            return self.grid(r, w, h)
        if role == 'ui.tabs':
            return self.tabs(r, w, h)
        return self.shape(r, role, w, h, [_cut(title, w - 16, 15, 600, spec.font)])

    def grid(self, r: parse.Record, w: float, h: float) -> list[dict[str, Any]]:
        spec = self.spec(r)
        found = columns(r)
        prims = [s.box(0, 0, w, h, '#fff', SLATE), s.label(_cut(spec.title, w - 16, 12, 600, spec.font), 8, 15, 12, '#334155', **{'font-weight': 600}),
                 s.box(0, TITLE_BAND, w, HEADER, '#f1f5f9', SLATE)]
        total, x = sum(c['width'] for c in found) or 1.0, 0.0
        for n, c in enumerate(found):
            wide = w * c['width'] / total
            if n:
                prims.append(s.line((x, TITLE_BAND), (x, h), RULE, 1))
            if wide >= 16:
                prims.append(s.label(_cut(c['name'], wide - 12, 11, 600), x + 6, TITLE_BAND + (11 if c['datatype'] else 16), 11, INK, **{'font-weight': 600}))
                if c['datatype']:
                    prims.append(s.label(_cut(c['datatype'], wide - 12, 9), x + 6, TITLE_BAND + 21, 9, SLATE))
            x += wide
        y = TITLE_BAND + HEADER + ROW
        while y < h:
            prims.append(s.line((0, y), (w, y), '#e2e8f0', 1))
            y += ROW
        return prims

    def tabs(self, r: parse.Record, w: float, h: float) -> list[dict[str, Any]]:
        names = members_of.texts(_meta(r).get('options')) or [self.spec(r).title]
        room = max(1, int(w // 40))
        names = names if len(names) <= room else [*names[:room - 1], card_module.ELLIPSIS]
        wanted = [max(TAB_W, _width(t, 12, 600) + 16) for t in names]
        scale = min(1.0, w / sum(wanted))
        square = lambda x, y, wide, high, fill: s.polygon([(x, y), (x + wide, y), (x + wide, y + high), (x, y + high)], fill, SLATE)  # noqa: E731
        prims = [square(0, TAB_H, w, h - TAB_H, '#fff')]
        x = 0.0
        for n, (text, wide) in enumerate(zip(names, wanted)):
            wide *= scale
            active = {'font-weight': 600} if n == 0 else {}
            prims += [square(x, 0, wide, TAB_H, '#fff' if n == 0 else '#f1f5f9'),
                      s.label(_cut(text, wide - 12, 12, 600), x + 8, 16, 12, '#334155' if n == 0 else SLATE, **active)]
            x += wide
        prims.append(s.line((1, TAB_H), (wanted[0] * scale - 1, TAB_H), '#fff', 2))            # the active tab opens into its panel
        return prims


def region_side(region: Box, other: Box) -> str:
    """Rule 3 of the attachment chapter: the right edge when the other end's centre is at or to the right of the region's centre, otherwise the left edge."""
    return 'east' if other[0] + other[2] / 2 >= region[0] + region[2] / 2 else 'west'


@dataclass
class Arrow:
    relation: parse.Record
    source: str
    target: str
    leaves: int                                             # the space it leaves into, and on which side of that space its control is
    side: str
    enters: int
    into: str                                               # the side of that space on which the target screen is
    label: list[str]
    label_box: tuple[float, float] = (0.0, 0.0)
    exit: tuple[float, float] = (0.0, 0.0)
    entry: tuple[float, float] = (0.0, 0.0)                 # for a control: its height in its screen; for a screen: set when the arrows that enter are known
    label_top: float = 0.0
    lane: int = -1


class Gutters:
    """The connectors between screens that stand in a row, and between their controls. Space ``n`` is the one before screen ``n``; a line uses the space
    beside its source and the one beside its target, and a lane above the screens when these are not the same."""

    def __init__(self, frame: Wireframe, blocks: Sequence[Block]) -> None:
        self.frame, self.blocks, self.arrows = frame, blocks, []
        self.zones: dict[tuple[int, str], float] = {}
        self.lane_count = 0

    def add(self, r: parse.Record, a: str, z: str, i: int, j: int) -> None:
        if a == z or not self.reaches(a, i, a, 'west' if j < i else 'east') or not self.reaches(z, j, a, 'east' if j <= i else 'west'):
            return
        text = label_of(r)
        shown = s.deep(self.frame.appearance.get(r.id, {}), 'label', 'visible')
        shown = s.deep(r.props, 'label', 'visible') if shown is None else shown
        lines = self.wrapped(text) if text and shown is not False else []
        side = 'west' if j < i else 'east'
        if i == j and a in self.frame.listed:                                # a region of the target's own screen: the side its rule gives
            region, screen = self.local(a), self.local(z)
            side = region_side(region, screen) if region and screen else side
        arrow = Arrow(r, a, z, i + (side == 'east'), side, j + (side == 'east' if i == j else j < i), side if i == j else 'east' if j < i else 'west', lines)
        if lines:
            arrow.label_box = (max(relations_module.label_width(t, LABEL_SIZE) for t in lines), len(lines) * LABEL_SIZE * 1.25 + 5)
        self.arrows.append(arrow)

    @staticmethod
    def wrapped(text: str) -> list[str]:
        """The label in lines of at most 180 by the label estimate; a longer word, such as an address, is broken, and a seventh line is not drawn."""
        fits = lambda t: relations_module.label_width(t, LABEL_SIZE) <= LABEL_WIDE  # noqa: E731
        lines: list[str] = []
        for word in text[:1000].split():
            if lines and fits(lines[-1] + ' ' + word):
                lines[-1] += ' ' + word
                continue
            while not fits(word):
                n = next(k for k in range(len(word), 0, -1) if fits(word[:k]))
                lines.append(word[:n])
                word = word[n:]
            lines.append(word)
        if len(lines) > LABEL_LINES:
            lines = lines[:LABEL_LINES]
            lines[-1] = lines[-1][:-1] + card_module.ELLIPSIS
        return lines

    def local(self, key: str) -> Box | None:
        """The box of an element inside its top block, before the blocks are placed."""
        f = self.frame
        if key in f.listed:
            image, b = self.local(f.listed[key]), _meta(f.elements[key]).get('bounds')
            values = [f.host._num(b.get(k)) for k in ('x', 'y', 'width', 'height')] if isinstance(b, Mapping) else [None]
            if image is None or None in values:
                return None
            return image[0] + values[0] * image[2], image[1] + values[1] * image[3], values[2] * image[2], values[3] * image[3]
        block = f.blocks.get(key)
        box = block.box if block is not None else f.boxes.get(key)
        block = f.parent.get(id(block)) if block is not None else f.holder.get(key)
        while block is not None and id(block) in f.parent:
            box = (box[0] + block.box[0], box[1] + block.box[1], box[2], box[3])
            block = f.parent[id(block)]
        return box

    def reaches(self, key: str, at: int, source: str, side: str) -> bool:
        """Nothing stands between the element and that side of its top block, so a straight line gets out."""
        box = self.local(key)
        if box is None:
            return False
        middle = box[1] + box[3] / 2 if key not in self.frame.blocks else box[1] + HEAD / 2
        own = {key, self.frame.listed.get(key)}
        for other in self.frame.records_in(self.blocks[at]):
            b = self.local(other.id)
            if other.id in own or b is None or not b[1] - 2 < middle < b[1] + b[3] + 2:
                continue
            if b[0] >= box[0] + box[2] - 1 if side == 'east' else b[0] + b[2] <= box[0] + 1:
                return False
        return True

    def width(self, n: int) -> float:
        """The space before screen ``n``: the labels of the arrows that leave on either side, and a channel for every arrow that runs in it."""
        if not self.zones:
            self.measure()
        used = [a for a in self.arrows if n in (a.leaves, a.enters)]
        edge = n in (0, len(self.blocks))
        if not used:
            return 0.0 if edge else self.frame.screen_gap
        return max(0.0 if edge else self.frame.screen_gap, self.zones.get((n, 'east'), 16.0) + self.zones.get((n, 'west'), 16.0) + CHANNEL * (len(used) + 1))

    def measure(self) -> None:
        """Where every arrow leaves its control, and the columns its label stands in so that no two labels overlap."""
        self.columns: dict[int, float] = {}
        leaving: dict[tuple[int, str], list[Arrow]] = {}
        shared: dict[tuple[str, str], list[Arrow]] = {}
        for a in self.arrows:
            leaving.setdefault((a.leaves, a.side), []).append(a)
            shared.setdefault((a.source, a.side), []).append(a)
        for found in shared.values():
            box = self.local(found[0].source)
            for k, a in enumerate(found):
                f = (k + 1) / (len(found) + 1)
                y = box[1] + box[3] - 24 + 20 * f if a.source in self.frame.blocks else box[1] + box[3] * f    # a screen's own leave below its controls
                a.exit = (0.0, y)
        self.part()
        for a in self.arrows:
            a.label_top = a.exit[1] - a.label_box[1] / 2
            if self.blocks[a.leaves - (a.side == 'east')].framed:            # a tall label hangs lower, clear of the arrows that enter above
                a.label_top = max(a.label_top, HEAD + 4)
        for key, found in leaving.items():
            filled: list[list[Arrow]] = []
            for a in sorted(found, key=lambda a: a.label_top):
                if not a.label:
                    continue
                for column in filled:
                    last = column[-1]
                    if a.label_top >= last.label_top + last.label_box[1] + 2:
                        column.append(a)
                        break
                else:
                    filled.append([a])
            x = 16.0
            for column in filled:
                for a in column:
                    self.columns[id(a)] = x
                x += max(a.label_box[0] for a in column) + 8
            self.zones[key] = x
        self.spans()

    def part(self) -> None:
        """Two lines that leave into one space at nearly the same height would read as one: the later one is moved along its control's side."""
        used: dict[int, list[float]] = {}

        def free(key: str, space: int, y: float) -> float:
            box, others = self.local(key), used.setdefault(space, [])
            low, high = (box[1] + box[3] - FOOT + 4 if key in self.frame.blocks else box[1] + 4), box[1] + box[3] - 4
            tries = [y, *(y + d for step in range(1, 8) for d in (step * 5, -step * 5) if low <= y + d <= high)]
            y = next((t for t in tries if all(abs(t - o) >= 9 for o in others)), y)
            others.append(y)
            return y

        for a in self.arrows:
            a.exit = (0.0, free(a.source, a.leaves, a.exit[1]))
            if a.target not in self.frame.blocks:
                box = self.local(a.target)
                a.entry = (0.0, free(a.target, a.enters, box[1] + box[3] / 2))

    def spans(self) -> None:
        """A lane above the screens for every arrow that passes one; arrows that do not meet share a lane."""
        ends: list[int] = []
        for a in sorted((a for a in self.arrows if a.leaves != a.enters), key=lambda a: min(a.leaves, a.enters)):
            first, last = min(a.leaves, a.enters), max(a.leaves, a.enters)
            a.lane = next((k for k, e in enumerate(ends) if e < first), len(ends))
            ends[a.lane:a.lane + 1] = [last]
        self.lane_count = len(ends)

    def lanes(self) -> float:
        if not self.zones:
            self.measure()
        return CHANNEL * (self.lane_count + 1) if self.lane_count else 0.0

    def draw(self) -> dict[str, tuple[dict[str, Any], dict[str, Any] | None]]:
        f = self.frame
        top = min((b.box[1] for b in self.blocks), default=TOP)
        channels: dict[tuple[int, int], float] = {}
        for n in range(len(self.blocks) + 1):
            used = [a for a in self.arrows if n in (a.leaves, a.enters)]
            if not used:
                continue
            left = self.blocks[n - 1].box[0] + self.blocks[n - 1].box[2] if n else self.blocks[0].box[0] - self.width(0)

            def order(a: Arrow) -> tuple[int, float]:                        # the order that crosses least
                y = a.exit[1]
                if a.leaves != n:
                    return (0, y) if a.into == 'east' else (5, -y)
                if a.enters != n:
                    return (2, y) if a.side == 'east' else (4, -y)
                return (1, y) if a.into == a.side == 'east' else (3, y if a.side == 'east' else -y)

            used.sort(key=order)
            for k, a in enumerate(used):
                channels[id(a), n] = left + self.zones.get((n, 'east'), 16.0) + CHANNEL * (k + 1)
            for into in ('east', 'west'):                                    # where the arrows enter: one under the other in the title band of the screen
                by_target: dict[str, list[Arrow]] = {}
                for a in used:
                    if a.enters == n and a.into == into and a.target in f.blocks:
                        by_target.setdefault(a.target, []).append(a)
                for target, arriving in by_target.items():
                    box = f.boxes[target]
                    edge = box[0] + (box[2] if into == 'east' else 0.0)      # from the lanes above, the nearest on top; then from beside, the farthest on top
                    arriving.sort(key=lambda a: (a.leaves == n, abs(channels[id(a), n] - edge) * (-1 if a.leaves == n else 1)))
                    for k, a in enumerate(arriving):
                        one = len(arriving) > TRUNK                          # many lines to one screen join into one
                        a.entry = (edge, box[1] + (HEAD / 2 if one else HEAD * (k + 1) / (len(arriving) + 1)))
        out: dict[str, tuple[dict[str, Any], dict[str, Any] | None]] = {}
        prior: list[list[tuple[float, float]]] = []
        page = s.deep(f.view.props, 'background', 'color')
        for a in self.arrows:
            box = f.boxes[a.source]
            start = (box[0] + (box[2] if a.side == 'east' else 0.0), self.blocks[a.leaves - (a.side == 'east')].box[1] + a.exit[1])
            points = [start, (channels[id(a), a.leaves], start[1])]
            if a.leaves != a.enters:
                lane = top - CHANNEL * (a.lane + 1)
                points += [(points[-1][0], lane), (channels[id(a), a.enters], lane)]
            end = a.entry
            if a.target not in f.blocks:
                box = f.boxes[a.target]
                end = (box[0] + (box[2] if a.into == 'east' else 0.0), self.blocks[a.enters - (a.into == 'east')].box[1] + a.entry[1])
            points += [(channels[id(a), a.enters], end[1]), end]
            points = routing.clean(points)
            rel = f.relation(a.relation, a.source, a.target)
            pick = lambda *keys: edges._styled(rel, 'stroke', *keys)  # noqa: E731
            given = a.relation.props
            mark = lambda key: str(s.deep(given, 'qualifiers', key[:6], 'mark') or s.deep(given, 'properties', key) or pick(key) or '')  # noqa: E731
            look = relations_module.style(a.relation.role, colour=pick('color'), width=pick('weight') or pick('width'), dash=pick('dash'))
            paint = {'fill': 'none', 'stroke': look['stroke'], 'stroke-width': look['width'], **({'stroke-dasharray': look['dash']} if look['dash'] else {})}
            crossed = [p[:-1] if p[-1] == points[-1] else p for p in prior]  # lines that end at one point join there and do not cross
            mode = str(s.deep(f.view.props, 'layout', 'crossings') or 'gap')
            prims = [{'kind': 'path', 'd': routing.crossing(points, crossed, mode), 'paint': paint}]
            marks = relations_module.end_marks(a.relation.role, source=mark('source_mark'), target=mark('target_mark'))
            prims += relations_module.mark_primitives(marks[0], points[0], points[1], look['stroke'])
            prims += relations_module.mark_primitives(marks[1], points[-1], points[-2], look['stroke'])
            prior.append(points)
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            line = s.item(a.relation.id, (min(xs), min(ys), max(1.0, max(xs) - min(xs)), max(1.0, max(ys) - min(ys))), prims, 'relations')
            out[a.relation.id] = (line, self.label(a, page if isinstance(page, str) else '#ffffff'))
        return out

    def label(self, a: Arrow, page: str) -> dict[str, Any] | None:
        if not a.label:
            return None
        w, h = a.label_box
        edge = self.blocks[a.leaves - (a.side == 'east')].box
        x = edge[0] + edge[2] + self.columns[id(a)] - 4 if a.side == 'east' else edge[0] - self.columns[id(a)] + 4 - w
        y = edge[1] + a.label_top
        prims = [s.box(x, y, w, h, page, 'none', 0)]
        prims += [s.label(t, x + w / 2, y + LABEL_SIZE + 2 + n * LABEL_SIZE * 1.25, LABEL_SIZE, **{'text-anchor': 'middle'}) for n, t in enumerate(a.label)]
        return s.item(a.relation.id, (x, y, w, h), prims, 'relations')


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    return Wireframe(view, document, diagnostics).draw()
