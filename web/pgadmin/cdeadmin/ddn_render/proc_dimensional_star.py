##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Dimensional models, ``dimensional.star@1`` (``DIMENSIONAL-RULES.md``; the star layout of ``rendering-layout.md`` section 7, the marks of
``rendering-relations.md`` section 3).

Facts, dimensions and bridges are boxes: the head of the role's card, the grain in italics, then the fields in groups (measures and keys of a fact; keys,
levels and attributes of a dimension) with their tags. The levels of a dimension are ordered fine to coarse and joined by a tree at the right edge of the
box. A ``ref`` is drawn many at its source and one at its target unless the author wrote other marks. The context items (metrics, cubes ...) are the cards of
native SBN.

The rules do not give these, so they are Studio's own choice: rows 20 high at 13, group names at 10, tags at 9 in a rounded outline, the grain at 12 on as
many lines as it needs at the width of the box, 14 between two lanes of the level tree with a dot of 7 at each level, boxes 200 to 420 wide, a field without
``kind`` on a bridge as an attribute, fields of a kind that the rules do not name for a box in a group of their own after the others, and a box that two
facts push onto another moved down to free ground."""

from __future__ import annotations

import dataclasses
import heapq
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import card as card_module, edges, fonts, groups, parse, proc_members as members_of
from . import proc_shared_lii as s
from .layout import LayoutLink, LayoutNode, graph_layout

MOVABLE = True                                              # a box stands where its ``position`` says
BOXES = ('fact', 'dimension', 'bridge')
GROUPS = {'fact': ('measure', 'key', 'level', 'attribute'), 'dimension': ('key', 'level', 'attribute', 'measure'),
          'bridge': ('key', 'attribute', 'measure', 'level')}
NAMES = {'measure': 'Measures', 'key': 'Keys', 'level': 'Levels', 'attribute': 'Attributes'}
NARROW, WIDE, PAD = 200.0, 420.0, 12.0
ROW, HEADING, TEXT, SMALL, TAG, GRAIN, GRAIN_LINE = 20.0, 18.0, 13.0, 10.0, 9.0, 12.0, 16.0
LANE, DOT, TAG_H = 14.0, 7.0, 13.0
MUTED = '#475569'
Box = tuple[float, float, float, float]


@dataclass
class Path:
    """One line of the level tree: from the row of ``start`` to the row of ``end``, running in ``lane``."""
    start: str
    end: str
    lane: int = 0


@dataclass
class Tree:
    order: list[str] = field(default_factory=list)
    lanes: dict[str, int] = field(default_factory=dict)
    paths: list[Path] = field(default_factory=list)
    width: int = 0


@dataclass
class Row:
    key: str
    text: str
    tags: list[str]


@dataclass
class Shape:
    record: parse.Record
    spec: Any
    width: float
    height: float
    grain: list[str]
    grain_top: float
    groups: list[tuple[str, list[Row]]]
    tree: Tree | None


def kind_of(item: parse.Record, owner: str, joined: bool) -> str:
    """The group of a field: its ``kind``; without one a field that a ``part`` connector joins is a level, one with a key is a key, and the rest are measures
    of a fact and attributes of any other box."""
    kind = s.metadata(item, 'x_dim').get('kind')
    if kind in ('measure', 'key', 'level', 'attribute', 'degenerate'):
        return str(kind)
    return 'level' if joined else 'key' if s.deep(item.props, 'content', 'key') not in (None, False, '') else 'measure' if owner == 'fact' else 'attribute'


def tags_of(item: parse.Record, kind: str) -> list[str]:
    x = s.metadata(item, 'x_dim')
    out = ['DD'] if kind == 'degenerate' else []
    if x.get('additivity') in ('semi', 'non'):
        out.append(str(x['additivity']))
    scd = x.get('scd')
    if isinstance(scd, int) and not isinstance(scd, bool) and 0 <= scd <= 7:
        out.append('SCD%d' % scd)
    return out


def level_tree(levels: Sequence[str], parts: Sequence[tuple[str, str]]) -> Tree | None:
    """The levels fine to coarse, and the lanes of the lines that join them; None when they form a cycle. A path of levels keeps one lane, a branch takes the
    next free one, and no line runs through a level that it does not join."""
    at = {key: n for n, key in enumerate(levels)}
    up: dict[str, list[str]] = {k: [] for k in levels}
    waiting = dict.fromkeys(levels, 0)
    for a, b in dict.fromkeys(parts):
        up[a].append(b)
        waiting[b] += 1
    ready = [at[k] for k in levels if not waiting[k]]
    heapq.heapify(ready)
    order: list[str] = []
    while ready:
        key = levels[heapq.heappop(ready)]
        order.append(key)
        for b in up[key]:
            waiting[b] -= 1
            if not waiting[b]:
                heapq.heappush(ready, at[b])
    if len(order) < len(levels):
        return None
    row = {k: n for n, k in enumerate(order)}
    tree = Tree(order)
    free: list[int] = []                                                     # the last row each lane is used at

    def lane(first: int, last: int) -> int:
        n = next((k for k, end in enumerate(free) if end <= first), len(free))
        free[n:n + 1] = [last]
        return n

    chains: list[list[str]] = []
    in_chain: set[str] = set()
    joined: set[tuple[str, str]] = set()
    for key in order:
        if key in in_chain:
            continue
        chain = [key]
        in_chain.add(key)
        while (after := next((b for b in sorted(up[chain[-1]], key=row.get) if b not in in_chain), None)) is not None:
            joined.add((chain[-1], after))
            chain.append(after)
            in_chain.add(after)
        chains.append(chain)
    below: dict[str, list[str]] = {}
    for a in order:
        for b in up[a]:
            below.setdefault(b, []).append(a)
    spans = []
    for chain in chains:
        source = next((a for a in below.get(chain[0], ()) if (a, chain[0]) not in joined), None)
        target = next((b for b in sorted(up[chain[-1]], key=row.get) if (chain[-1], b) not in joined), None)
        if source is not None:
            joined.add((source, chain[0]))
        if target is not None:
            joined.add((chain[-1], target))
        spans.append((row[source] if source is not None else row[chain[0]], row[target] if target is not None else row[chain[-1]], chain, source, target))
    for a in order:
        for b in up[a]:
            if (a, b) not in joined:
                spans.append((row[a], row[b], [], a, b))
    for first, last, chain, source, target in sorted(spans, key=lambda p: (p[0], -len(p[2]))):
        n = lane(first, max(last, first + 1))
        tree.lanes.update(dict.fromkeys(chain, n))
        stops = [k for k in (source, *chain, target) if k is not None]
        tree.paths += [Path(a, b, n) for a, b in zip(stops, stops[1:])]
    tree.width = len(free)
    return tree


class Star:
    def __init__(self, view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> None:
        from . import scene as host
        self.host, self.view, self.diagnostics = host, view, diagnostics
        self.profile = str(view.props.get('profile') or view.role)
        self.elements = {r.id: r for r in document['records'] if r.kind == 'element'}
        self.appearance = {u['target']: u['props'] for u in view.uses}
        chosen, self.relations = members_of.chosen(view, document)
        self.fields = self.nested(members_of.owned(document, 'field'))
        self.owner = {f.id: key for key, found in self.fields.items() for f in found if self.elements[key].role != 'field'}
        here = {r.id for r in chosen}
        self.chosen = [r for r in chosen if self.owner.get(r.id) not in here]                 # a field is a row of its owner's box
        self.trees: dict[str, Tree] = {}
        self.inside: set[str] = set()                                                         # the connectors that are drawn in a box

    @staticmethod
    def nested(owned: dict[str, list[parse.Record]]) -> dict[str, list[parse.Record]]:
        """Every field of an element, a field's own fields after it."""
        def walk(key: str, above: frozenset[str]) -> list[parse.Record]:
            return [f for m in owned.get(key, ()) if m.id not in above for f in (m, *walk(m.id, above | {m.id}))]
        return {key: list({f.id: f for f in walk(key, frozenset((key,)))}.values()) for key in owned}

    def ends(self, r: parse.Record) -> list[tuple[str, parse.Record | None]]:
        """The ends of a connector as the element that is drawn and the field it names, if any."""
        out = []
        for key, member in members_of.ends(r):
            own = members_of.named(member, self.fields.get(key, ())) if member is not None else None
            if own is None and key in self.owner:
                key, own = self.owner[key], self.elements[key]
            out.append((key, own))
        return out

    def levels(self) -> None:
        """Splits the ``part`` connectors into the level trees of the dimensions and the ones that cannot be part of one (``SBN-DIM-LEVEL``)."""
        found: dict[str, list[tuple[str, str, parse.Record]]] = {}
        for r in self.relations:
            e = self.ends(r) if r.role == 'part' else []
            if not e:
                continue
            (a, fine), (b, coarse) = e
            if a == b and fine is not None and coarse is not None and self.elements[a].role == 'dimension':
                found.setdefault(a, []).append((fine.id, coarse.id, r))
            else:
                self.warn(r, 'A roll-up joins two levels of the same dimension; this one does not, so it is drawn as an arrow')
        for key, parts in found.items():
            joined = {k for a, b, _r in parts for k in (a, b)}
            levels = [f.id for f in self.fields[key] if f.id in joined or kind_of(f, 'dimension', False) == 'level']
            tree = level_tree(levels, [(a, b) for a, b, _r in parts])
            if tree is None:
                for _a, _b, r in parts:
                    self.warn(r, 'The levels of this dimension form a cycle, so their connectors are drawn as arrows')
            else:
                self.trees[key] = tree
                self.inside.update(r.id for _a, _b, r in parts)

    def warn(self, r: parse.Record, message: str) -> None:
        self.diagnostics.append({'code': 'SBN-DIM-LEVEL', 'severity': 'warning', 'message': message, 'target': r.id})

    def shape(self, record: parse.Record) -> Shape:
        spec = self.host._card_spec(record, self.appearance.get(record.id, {}), self.view.props, None)
        tree = self.trees.get(record.id)
        found: dict[str, list[Row]] = {}
        for f in self.fields.get(record.id, ()):
            kind = kind_of(f, record.role, tree is not None and f.id in tree.lanes)
            if tree is not None and f.id in tree.lanes:
                group = 'level'                                              # a field in the level tree is drawn with the levels, whatever its kind
            else:
                group = 'key' if kind == 'degenerate' else kind
            found.setdefault(group, []).append(Row(f.id, s.title_of(f), tags_of(f, kind)))
        if tree is not None:
            at = {k: n for n, k in enumerate(tree.order)}
            found['level'].sort(key=lambda r: at[r.key])
        groups = [(g, found[g]) for g in GROUPS[record.role] if g in found]
        need = max((PAD * 2 + 8 + fonts.text_width(r.text, 'sans', TEXT) + sum(self.tag_width(t) + 4 for t in r.tags)
                    + (self.tree_width(tree) if g == 'level' else 0)
                    for g, rows in groups for r in rows), default=0.0)
        natural = card_module.layout(dataclasses.replace(spec, height=None, table=None, note='', widest=WIDE))['width']
        width = float(spec.width or min(WIDE, max(NARROW, need, natural if spec.show_type or need == 0 else 0.0)))
        head = card_module.layout(dataclasses.replace(spec, width=width, height=None, table=None, note=''))
        grain = s.metadata(record, 'x_dim').get('grain')
        lines = []
        if grain not in (None, '', True):
            lines = card_module.cut_lines(str(grain), width - 2 * PAD, lambda t: fonts.text_width(t, 'sans', GRAIN, 400, True), 8, True)[0]
        height = head['header'] + (GRAIN_LINE * len(lines) + 6 if lines else 0) + sum(HEADING + ROW * len(rows) + 4 for _g, rows in groups)
        if not groups:
            height = max(height + 8, 72.0)
        return Shape(record, spec, width, max(height, float(spec.height or 0)), lines, head['header'], groups, tree)

    @staticmethod
    def tag_width(text: str) -> float:
        return fonts.text_width(text, 'sans', TAG, 600) + 8

    @staticmethod
    def tree_width(tree: Tree | None) -> float:
        return LANE * tree.width + 4 if tree is not None else 0.0

    def paint(self, b: Shape, x: float, y: float) -> dict[str, Any]:
        spec = dataclasses.replace(b.spec, width=b.width, height=b.height, table=None, note='', tallest=max(b.spec.tallest, b.height))
        item = card_module.card_item(spec, x, y)
        line, text, w = spec.border or spec.symbol, spec.text_colour, b.width
        prims, top = item['primitives'], b.grain_top
        for n, t in enumerate(b.grain):
            prims.append(s.label(t, PAD, top + GRAIN + n * GRAIN_LINE, GRAIN, text, **{'font-style': 'italic'}))
        top += GRAIN_LINE * len(b.grain) + 6 if b.grain else 0
        for group, rows in b.groups:
            prims += [s.line((0, top), (w, top), line, 0.8), s.label(NAMES[group], PAD, top + 13, SMALL, MUTED, **{'font-weight': 600})]
            first = top + HEADING
            tree = b.tree if group == 'level' else None
            right = w - PAD - self.tree_width(tree)
            for n, r in enumerate(rows):
                base, at = first + n * ROW + 14, right
                for tag in reversed(r.tags):
                    wide = self.tag_width(tag)
                    at -= wide
                    prims += [s.rounded(at, base - 10.5, wide, TAG_H, 'none', line, 4, 0.8),
                              s.label(tag, at + wide / 2, base - 0.8, TAG, text, **{'font-weight': 600, 'text-anchor': 'middle'})]
                    at -= 4
                name = card_module.cut_with_ellipsis(r.text, max(24.0, at - PAD - 4), lambda t: fonts.text_width(t, 'sans', TEXT))
                prims.append(s.label(name, PAD, base, TEXT, text))
            if tree is not None:
                prims += self.tree(tree, {r.key: first + n * ROW + ROW / 2 for n, r in enumerate(rows)}, right + 4 + LANE / 2, line, spec.fill)
            top = first + ROW * len(rows) + 4
        return item

    @staticmethod
    def tree(tree: Tree, rows: Mapping[str, float], left: float, line: str, page: str) -> list[dict[str, Any]]:
        """The lines of the levels, then a dot on each: a line leaves its lane for another one in the half row next to the level."""
        at = lambda lane: left + LANE * lane  # noqa: E731
        prims = []
        for p in tree.paths:
            a, b, x = (at(tree.lanes[p.start]), rows[p.start]), (at(tree.lanes[p.end]), rows[p.end]), at(p.lane)
            points = [a, *([(x, a[1] + ROW / 2)] if x != a[0] else []), *([(x, b[1] - ROW / 2)] if x != b[0] else []), b]
            prims += [s.line(p0, p1, line, 1.4) for p0, p1 in zip(points, points[1:]) if p0 != p1]
        return prims + [s.oval(at(lane) - DOT / 2, rows[key] - DOT / 2, DOT, DOT, page, line, 1.4) for key, lane in tree.lanes.items()]

    # ---- the whole --------------------------------------------------------------------------------------------------------------------------------------
    def places(self, sizes: Mapping[str, tuple[float, float]], links: Sequence[LayoutLink]) -> dict[str, tuple[float, float]]:
        written = s.deep(self.view.props, 'layout', 'algorithm')
        settings = self.host._layout_settings(self.view.props, self.profile)
        settings.algorithm = {None: 'star', 'auto': 'layered'}.get(written, str(written))
        if not settings.hubs:
            settings.hubs = [r.id for r in self.chosen if r.role == 'fact']
        nodes, pinned = [], set()
        for r in self.chosen:
            at = self.appearance.get(r.id, {}).get('position')
            x, y = (self.host._num(at.get('x')), self.host._num(at.get('y'))) if isinstance(at, Mapping) else (None, None)
            fixed = x is not None and y is not None
            if fixed:
                pinned.add(r.id)
            nodes.append(LayoutNode(r.id, (x if fixed else 0.0, y if fixed else 0.0, *sizes[r.id]), pinned=fixed))
        found = {key: (b[0], b[1]) for key, b in graph_layout(nodes, links, settings).items()}
        if settings.algorithm == 'star':
            self.apart(found, sizes, pinned | set(settings.hubs), settings.row_gap)
        return found

    @staticmethod
    def apart(places: dict[str, tuple[float, float]], sizes: Mapping[str, tuple[float, float]], fixed: set[str], gap: float) -> None:
        """The column of a dimension that an odd number of facts share is the one of the fact in the middle: what stands on another box is moved down to free
        ground."""
        taken = [(*places[k], *sizes[k]) for k in places if k in fixed]
        for key in sorted((k for k in places if k not in fixed), key=lambda k: places[k][1]):
            x, y = places[key]
            w, h = sizes[key]
            while (hit := next((b for b in taken if x < b[0] + b[2] and b[0] < x + w and y < b[1] + b[3] and b[1] < y + h), None)) is not None:
                y = hit[1] + hit[3] + gap
            places[key] = (x, y)
            taken.append((x, y, w, h))

    def relation(self, r: parse.Record, e: Sequence[tuple[str, parse.Record | None]]) -> edges.Relation:
        """The connector with the marks of the type and the title as its label; a roll-up that is drawn as an arrow says which levels it joins."""
        title = str(r.props.get('title') or r.props.get('name') or '')
        if not title and r.role == 'part':
            title = ' \u2192 '.join(s.title_of(f) if f is not None else s.title_of(self.elements[k]) for k, f in e)
        props = dict(members_of.captioned(r, title))
        look = self.appearance.get(r.id, {})
        if r.role == 'ref':
            marks = dict(props.get('properties') or {})
            for key, end, usual in (('source_mark', 'source', 'many'), ('target_mark', 'target', 'one')):
                written = s.deep(props, 'qualifiers', end, 'mark') or marks.get(key) or s.deep(look, 'stroke', key) or s.deep(props, 'stroke', key)
                if not written:
                    marks[key] = usual
            props['properties'] = marks
        return edges.Relation(r.id, r.role, e[0][0], e[1][0], props, look)

    def regions(self, boxes: Mapping[str, Box]) -> list[dict[str, Any]]:
        """The groups of the view, as frames round their members."""
        found = [g for g in (s.deep(self.view.props, 'regions', 'items') or []) if isinstance(g, Mapping)]
        title = s.deep(self.view.props, 'region', 'title')
        moved = groups.band_edges(found, boxes, s.deep(title, 'side'), self.profile)
        side, align = s.deep(title, 'side'), s.deep(title, 'align')
        return [groups.group_item(found[n], groups.with_edge(box, moved.get(n)), side, align, found[n].get('role'), self.profile)
                for n, box in sorted(groups.nested_bounds(found, boxes).items())]

    def draw(self) -> tuple[list[dict[str, Any]], None]:
        self.levels()
        shapes = {r.id: self.shape(r) for r in self.chosen if r.role in BOXES}
        cards = {}
        for r in self.chosen:
            if r.id not in shapes:
                spec = self.host._card_spec(r, self.appearance.get(r.id, {}), self.view.props, None)
                if spec.table is None:
                    spec.table = self.host._member_table(r, self.elements, self.appearance.get(r.id, {}))
                cards[r.id] = card_module.card_item(spec)
        sizes = {key: (b.width, b.height) for key, b in shapes.items()}
        sizes.update({key: (c['bounds']['width'], c['bounds']['height']) for key, c in cards.items()})
        joined = [(r, e) for r in self.relations if r.id not in self.inside and (e := self.ends(r))]
        places = self.places(sizes, [LayoutLink(e[0][0], e[1][0]) for _r, e in joined])
        items, nodes = [], []
        for r in self.chosen:
            x, y = places[r.id]
            if r.id in shapes:
                item = self.paint(shapes[r.id], x, y)
            else:
                item = {**cards[r.id], 'bounds': {**cards[r.id]['bounds'], 'x': x, 'y': y}, 'transform': [1, 0, 0, 1, x, y]}
                if 'clip' in item:
                    item['clip'] = dict(item['bounds'])
            items.append(item)
            nodes.append(edges.Node(r.id, r.role, (x, y, *sizes[r.id])))
        lines = members_of.connect(nodes, [self.relation(r, e) for r, e in joined], self.view, self.profile, self.diagnostics)
        return [*self.regions({n.id: n.box for n in nodes}), *lines, *items], None


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], None]:
    return Star(view, document, diagnostics).draw()
