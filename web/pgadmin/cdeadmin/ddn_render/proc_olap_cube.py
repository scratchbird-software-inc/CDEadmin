##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""OLAP cube and measure model, ``olap.cube@1`` (``rendering-olap.md``, the rules and checks in ``OLAP-RULES.md``).

The dimensions with their member trees and the measures stand in a panel at the left; beside it is a pivot of the facts the author wrote, with a subtotal for
every member that has children. One rule makes every cell: the aggregation word of the measure over the values of the facts that match the row, the column and
the slice. It is not a query engine: no query language is read, nothing is inferred, a cell without a fact is blank, and what cannot be read is listed under
the picture."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_process_common as p
from . import proc_shared_lii as s
from .proc_support import make_issue, num_text, squash_text, wrap_text

AGGREGATIONS = ('sum', 'count', 'min', 'max', 'none')
LEFT, TOP = 32.0, 108.0
PANEL_MIN, PANEL_PAD, PANEL_GAP, INDENT = 140.0, 6.0, 24.0, 12.0
STEPS = {13: 17.0, 12: 15.0, 11: 14.0}                            # the line height of each text size
ROW_HEAD_MIN, CELL_MIN, LINE_MIN = 120.0, 64.0, 360.0
BOTH_LIGHT, BOTH_DARK = '#cbd5e1', '#0a1628'
NUMBER = re.compile(r'-?[0-9]+(?:\.[0-9]+)?')
NO_PIVOT = 'The pivot is not drawn: rows and columns are not both readable'


@dataclass
class Member:
    key: str
    title: str
    note: str
    parent: 'Member | None' = None
    children: list['Member'] = field(default_factory=list)
    depth: int = 0


@dataclass
class Dimension:
    key: str
    title: str
    note: str
    members: dict[str, Member] = field(default_factory=dict)        # by the name without capitals and extra spaces, in the order written
    tree: list[Member] = field(default_factory=list)                # depth first


@dataclass
class Measure:
    key: str
    title: str
    unit: str
    aggregation: str
    note: str

    @property
    def readable(self) -> bool:
        return self.aggregation in AGGREGATIONS

    @property
    def heading(self) -> str:
        return '%s (%s)' % (self.title, self.unit) if self.unit else self.title


@dataclass
class Fact:
    key: str
    label: str
    title: str
    note: str
    at: dict[str, Member] = field(default_factory=dict)             # by the name of the dimension
    values: dict[str, float] = field(default_factory=dict)          # by the name of the measure
    used: bool = True


@dataclass
class Cube:
    dimensions: dict[str, Dimension] = field(default_factory=dict)
    measures: dict[str, Measure] = field(default_factory=dict)
    facts: list[Fact] = field(default_factory=list)
    rows: Dimension | None = None
    columns: Dimension | None = None
    slice: list[tuple[Dimension, Member]] = field(default_factory=list)
    shown: list[Measure] = field(default_factory=list)
    totals: bool = True
    issues: list[dict[str, Any]] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)                  # what is listed under the picture as not drawn

    @property
    def pivot(self) -> bool:
        return self.rows is not None and self.columns is not None and bool(self.shown)


def build_tree(members: Sequence[Member]) -> tuple[list[Member], list[Member]]:
    """The members depth first with their depth, and the members on a parent cycle, each of which becomes a top member."""
    state: dict[str, int] = {}
    cycle: list[Member] = []
    for start in members:
        path: list[Member] = []
        m: Member | None = start
        while m is not None and m.key not in state:
            state[m.key] = 1
            path.append(m)
            m = m.parent
        if m is not None and state[m.key] == 1:
            cycle += path[path.index(m):]
        for done in path:
            state[done.key] = 2
    for m in cycle:
        m.parent = None
    for m in members:
        if m.parent is not None:
            m.parent.children.append(m)
    tree: list[Member] = []
    stack = [m for m in reversed(members) if m.parent is None]
    while stack:
        m = stack.pop()
        m.depth = m.parent.depth + 1 if m.parent else 0
        tree.append(m)
        stack.extend(reversed(m.children))
    found = {m.key for m in cycle}
    return tree, [m for m in members if m.key in found]


def pairs(text: str) -> list[tuple[str, str, str]]:
    """The parts of ``Name=Value, Name=Value`` as (part, name, value); the name is empty when a part does not read."""
    out = []
    for part in (t.strip() for t in text.split(',')):
        if part:
            name, _, value = (t.strip() for t in part.partition('='))
            out.append((part, name, value) if name and value and '=' not in value else (part, '', ''))
    return out


def analyse(elements: Sequence[parse.Record], options: Mapping[str, Any], view_id: str) -> Cube:
    """Read the cube of a view: what is used, what is listed as not drawn and the diagnostics of the rules."""
    cube = Cube()

    def issue(code: str, message: str, key: str | None = None, **flags: bool) -> None:
        cube.issues.append(make_issue('SBN-OLAP-' + code, message, key or view_id, **flags))

    inside: list[str] = []                                            # the lists under the picture, in the order of section 7
    kinds: list[str] = []
    left: list[str] = []
    orphans: list[str] = []
    undrawn: list[str] = []
    by_id = {e.id: e for e in elements}
    title_of = lambda e: p.written(e.props.get('title'))  # noqa: E731
    meta = lambda e, name: p.written(s.metadata(e, 'x_olap').get(name))  # noqa: E731
    home: dict[str, str] = {}
    nested: set[str] = set()
    for e in elements:
        for m in p.member_ids(e):
            held = by_id.get(m)
            if held is None or m == e.id:
                continue
            if e.role == 'container':
                if held.role == 'container':
                    issue('OUTSIDE', 'A dimension cannot stand inside a dimension: it is drawn as a dimension of its own', m, error=True)
                elif held.role == 'object':
                    home.setdefault(m, e.id)
            elif e.role == 'object' and held.role == 'object':
                nested.add(m)
    for e in (e for e in elements if e.role == 'container'):
        kind, title = meta(e, 'kind'), title_of(e)
        if kind and kind != 'dimension':
            issue('DIMENSION', 'The kind of a container must be dimension; %s is written' % kind, e.id, error=True)
        if not title:
            issue('DIMENSION', 'This dimension has no title: it is not read', e.id, incomplete=True)
            left.append('Dimension left out (no title)')
        elif squash_text(title) in cube.dimensions:
            issue('DIMENSION', 'Two dimensions have the title %s: the second is left out' % title, e.id)
            left.append('Dimension left out (same title as another): ' + title)
        else:
            cube.dimensions[squash_text(title)] = Dimension(e.id, title, meta(e, 'note'))
    dimension_by_id = {d.key: d for d in cube.dimensions.values()}
    parents: dict[str, str] = {}
    fact_elements: list[parse.Record] = []
    for e in (e for e in elements if e.role == 'object'):
        kind, title = meta(e, 'kind'), title_of(e)
        shown = title or 'Untitled'
        if e.id in home:
            dimension = dimension_by_id.get(home[e.id])
            if kind in ('fact', 'measure'):
                issue('OUTSIDE', 'A %s cannot stand inside a dimension: it is not read' % kind, e.id, error=True)
                inside.append('Inside a dimension, not read as a %s: %s' % (kind, shown))
            elif kind not in ('', 'member'):
                issue('MEMBER', 'An object inside a dimension must be a member; the kind %s is written' % kind, e.id, error=True)
                inside.append('%s (kind written: %s)' % (shown, kind))
            elif dimension is None:
                continue                                              # its dimension is left out, which is already listed
            elif not title:
                issue('MEMBER', 'This member has no title: it is not read', e.id, incomplete=True)
                left.append('Member left out (no title in %s)' % dimension.title)
            elif squash_text(title) in dimension.members:
                issue('MEMBER', 'Two members of %s have the title %s: the second is left out' % (dimension.title, title), e.id, error=True)
                left.append('Member left out (same title in %s): %s' % (dimension.title, title))
            else:
                dimension.members[squash_text(title)] = Member(e.id, title, meta(e, 'note'))
                parents[e.id] = meta(e, 'parent')
            continue
        if e.id in nested:
            issue('OUTSIDE', 'An object cannot stand inside an object: it is not read', e.id, error=True)
            kinds.append('Inside an object, not read as a %s: %s' % (kind, shown) if kind in ('fact', 'measure') else 'Outside every dimension: ' + shown)
        elif kind == 'member':
            issue('MEMBER', 'This member is outside every dimension: it is not read', e.id, error=True)
            kinds.append('Outside every dimension: ' + shown)
        elif kind == 'fact':
            fact_elements.append(e)
        elif kind != 'measure':
            if kind:
                issue('MEASURE', 'The kind of an object outside every dimension must be member, measure or fact; %s is written' % kind, e.id, error=True)
            else:
                issue('MEASURE', 'This object is outside every dimension and has no kind: it is not read', e.id, incomplete=True)
            kinds.append('%s (kind written: %s)' % (shown, kind) if kind else 'No kind written: ' + shown)
        elif not title:
            issue('MEASURE', 'This measure has no title: it is not read', e.id, incomplete=True)
            left.append('Measure left out (no title)')
        elif squash_text(title) in cube.measures:
            issue('MEASURE', 'Two measures have the title %s: the second is left out' % title, e.id)
            left.append('Measure left out (same title as another): ' + title)
        else:
            measure = cube.measures[squash_text(title)] = Measure(e.id, title, meta(e, 'unit'), meta(e, 'aggregation'), meta(e, 'note'))
            if not measure.readable:
                if measure.aggregation:
                    issue('MEASURE', 'The aggregation %s is not one of sum, count, min, max and none' % measure.aggregation, e.id, error=True)
                else:
                    issue('MEASURE', 'This measure has no aggregation: it is not drawn', e.id, incomplete=True)
                undrawn.append('Measure not drawn: %s (aggregation not %s)' % (title, 'read: ' + measure.aggregation if measure.aggregation else 'written'))
    for d in cube.dimensions.values():
        for m in d.members.values():
            name = parents[m.key]
            m.parent = d.members.get(squash_text(name)) if name else None
            if name and m.parent is None:
                issue('MEMBER', 'The parent %s is not a member of %s: the member is drawn as a top member' % (name, d.title), m.key, error=True)
                orphans.append('Parent not read: %s (parent of %s in %s); it is drawn as a top member' % (name, m.title, d.title))
        d.tree, cycle = build_tree(list(d.members.values()))
        for m in cycle:
            issue('MEMBER', 'The parents of this member form a cycle: it is drawn as a top member', m.key, error=True)
        if not d.members:
            issue('DIMENSION', 'The dimension %s has no member' % d.title, d.key)
    cube.lines = inside + kinds + left + orphans + undrawn
    _read_view(cube, options, issue)
    _read_facts(cube, fact_elements, issue)
    if cube.rows and cube.columns and not cube.shown:
        cube.lines.append('No measure to show: the pivot is not drawn')
    if not cube.measures:
        issue('MEASURE', 'No measure is written')
    if not cube.dimensions:
        issue('EMPTY', 'No dimension is written')
    if not fact_elements:
        issue('EMPTY', 'No fact is written')
    return cube


def _read_view(cube: Cube, options: Mapping[str, Any], issue: Any) -> None:
    for side in ('rows', 'columns'):
        name = p.written(options.get(side))
        found = cube.dimensions.get(squash_text(name))
        if not name:
            issue('VIEW', 'The %s of the pivot are not written' % side, incomplete=True)
        elif found is None:
            issue('VIEW', 'The %s name %s, which is not a dimension' % (side, name), error=True)
        elif side == 'columns' and found is cube.rows:
            issue('VIEW', 'The rows and the columns name the same dimension', error=True)
        else:
            setattr(cube, side, found)
    parts = pairs(p.written(options.get('slice')))
    for part, name, _ in parts:
        if not name:
            issue('VIEW', 'The slice part %s does not read: write Dimension=Member' % part, error=True)
            cube.lines.append('Slice part not read: ' + part)
    taken = {id(d) for d in (cube.rows, cube.columns) if d is not None}
    for _, name, value in parts:
        if not name:
            continue
        dimension = cube.dimensions.get(squash_text(name))
        member = dimension.members.get(squash_text(value)) if dimension else None
        if dimension is None or member is None or id(dimension) in taken:
            why = 'an unknown dimension' if dimension is None else 'a dimension that is already used' if id(dimension) in taken else 'an unknown member'
            issue('VIEW', 'The slice part %s = %s names %s' % (name, value, why), error=True)
            cube.lines.append('Slice part not read: %s = %s' % (name, value))
            continue
        taken.add(id(dimension))
        cube.slice.append((dimension, member))
    wanted = p.written(options.get('measures'))
    if not wanted:
        cube.shown = [m for m in cube.measures.values() if m.readable]
    seen: set[str] = set()
    for name in (t.strip() for t in wanted.split(',')):
        measure = cube.measures.get(squash_text(name))
        if not name:
            continue
        if measure is None:
            issue('VIEW', 'The measures name %s, which is not a measure' % name, error=True)
            cube.lines.append('Measure not read in measures: ' + name)
        elif measure.key in seen:
            issue('VIEW', 'The measures list %s twice' % name, error=True)
            cube.lines.append('Measure listed twice in measures: ' + name)
        else:
            seen.add(measure.key)
            if measure.readable:
                cube.shown.append(measure)
    totals = options.get('show_totals')
    if totals in (False, 'false'):
        cube.totals = False
    elif totals not in (None, True, 'true'):
        issue('VIEW', 'show_totals must be true or false; the totals are drawn', error=True)


def _read_fact(cube: Cube, fact: Fact, at: str, values: str) -> list[tuple[str, bool]]:
    """Fill the coordinates and the values of a fact; the reasons it cannot be read, each with whether it is only missing."""
    why: list[tuple[str, bool]] = [('%s is not written' % name, True) for name, text in (('at', at), ('values', values)) if not text]
    if why:
        return why
    for name, text in (('at', at), ('values', values)):
        parts = pairs(text)
        if not parts or any(not n for _, n, _ in parts):
            why.append(('%s does not read' % name, False))
            continue
        for _, key, value in parts:
            key = squash_text(key)
            if name == 'at':
                dimension = cube.dimensions.get(key)
                member = dimension.members.get(squash_text(value)) if dimension else None
                problem = 'unknown dimension' if dimension is None else 'a dimension twice in at' if key in fact.at else ''
                problem = problem or ('unknown member' if member is None else '')
                if member is not None and not problem:
                    fact.at[key] = member
            else:
                problem = 'unknown measure' if key not in cube.measures else 'a measure twice in values' if key in fact.values else ''
                problem = problem or ('' if NUMBER.fullmatch(value) else 'a value is not a number')
                if not problem:
                    fact.values[key] = float(value)
            if problem:
                why.append((problem, False))
    return why


def _read_facts(cube: Cube, elements: Sequence[parse.Record], issue: Any) -> None:
    placed: set[tuple[Any, str]] = set()
    needed = [d for d in (cube.rows, cube.columns, *(d for d, _ in cube.slice)) if d is not None]
    for k, e in enumerate(elements, 1):
        meta = s.metadata(e, 'x_olap')
        title = p.written(e.props.get('title'))
        fact = Fact(e.id, title or 'Fact %d' % k, title, p.written(meta.get('note')))
        cube.facts.append(fact)
        why = _read_fact(cube, fact, p.written(meta.get('at')), p.written(meta.get('values')))
        spot = frozenset((name, m.key) for name, m in fact.at.items())
        if not why and any((spot, name) in placed for name in fact.values):
            why = [('the same coordinates and measure as an earlier fact', False)]
        if why:
            fact.used = False
            for reason, missing in why:
                issue('FACT', 'This fact is left out: ' + reason, e.id, **({'incomplete': True} if missing else {'error': True}))
            cube.lines.append('Fact left out: %s (%s)' % (fact.label, why[0][0]))
            continue
        placed |= {(spot, name) for name in fact.values}
        parents = [m.title for m in fact.at.values() if m.children]
        if parents:
            issue('FACT', 'This fact names %s, which has members under it: it counts there and in none of them' % ', '.join(parents), e.id)
        lacking = [d.title for d in needed if squash_text(d.title) not in fact.at]
        if lacking:
            fact.used = False
            issue('FACT', 'This fact does not name %s: it is left out of the pivot' % ', '.join(lacking), e.id)
            cube.lines.append('Fact left out: %s (it does not name %s)' % (fact.label, ', '.join(lacking)))


def aggregate(word: str, values: Sequence[float]) -> str:
    """The text of a cell: blank without a value, and ``n/a`` where a measure that cannot be added has more than one."""
    if not values:
        return ''
    if word == 'none' and len(values) > 1:
        return 'n/a'
    result = {'sum': sum, 'count': len, 'min': min, 'max': max, 'none': lambda v: v[0]}[word](values)
    return num_text(math.floor(result * 100 + 0.5 + 1e-9) / 100)


def _upward(member: Member) -> list[str]:
    """The keys of the entries a member counts in: itself, its ancestors and the total (an empty key)."""
    out = []
    m: Member | None = member
    while m is not None:
        out.append(m.key)
        m = m.parent
    return [*out, '']


def cells(cube: Cube) -> dict[tuple[str, str, str], list[float]]:
    """The values that match each (row, column, measure); every fact is read once and counted in its own member and the members above it."""
    assert cube.rows is not None and cube.columns is not None
    row, column = squash_text(cube.rows.title), squash_text(cube.columns.title)
    fixed = [(squash_text(d.title), m.key) for d, m in cube.slice]
    shown = [(squash_text(m.title), m.key) for m in cube.shown]
    out: dict[tuple[str, str, str], list[float]] = {}
    for fact in cube.facts:
        if not fact.used or any(key not in _upward(fact.at[name]) for name, key in fixed):
            continue
        ups, overs = _upward(fact.at[row]), _upward(fact.at[column])
        for name, key in shown:
            if name in fact.values:
                for r in ups:
                    for c in overs:
                        out.setdefault((r, c, key), []).append(fact.values[name])
    return out


def caption(cube: Cube) -> str:
    return ', '.join((p.plural(len(cube.dimensions), 'dimension'), p.plural(len(cube.measures), 'measure'), p.plural(len(cube.facts), 'fact')))


def _panel(cube: Cube) -> dict[str, Any] | None:
    lines: list[tuple[str, int, float, dict[str, Any], float]] = []     # text, size, indent, style and the gap before it
    for i, d in enumerate(cube.dimensions.values()):
        lines.append((d.title, 13, 0.0, {'font-weight': 700}, 8.0 if i else 0.0))
        lines += [(m.title, 12, INDENT * (m.depth + 1) - 4, {'font-weight': 400}, 0.0) for m in d.tree]
    if cube.measures:
        lines.append(('Measures', 13, 0.0, {'font-weight': 700}, 8.0 if lines else 0.0))
        for measure in cube.measures.values():
            lines.append((measure.heading, 12, 8.0, {'font-weight': 700}, 0.0))
            lines.append((measure.aggregation if measure.readable else 'aggregation not read', 11, 8.0, {'font-weight': 400, 'opacity': 0.8}, 0.0))
    if not lines:
        return None
    width = max(PANEL_MIN, 12 + max(indent + p.widest([text], size) for text, size, indent, _, _ in lines))
    y = TOP + PANEL_PAD
    prims: list[dict[str, Any]] = []
    for text, size, indent, style, before in lines:
        rows = wrap_text(text, width - 12 - indent, size)
        prims += p.texts(rows, LEFT + PANEL_PAD + indent, y + before + size, size, STEPS[size], **style)
        y += before + STEPS[size] * len(rows)
    height = y + PANEL_PAD - TOP
    return s.item('view', (LEFT, TOP, width, height), [s.rounded(LEFT, TOP, width, height, p.PALE, p.GREY, 4, 1), *prims])


def _slice_text(cube: Cube) -> str:
    text = 'Slice: ' + (', '.join('%s = %s' % (d.title, m.title) for d, m in cube.slice) or 'none')
    used = {id(d) for d in (cube.rows, cube.columns, *(d for d, _ in cube.slice))}
    free = [d.title for d in cube.dimensions.values() if id(d) not in used]
    return text + ('. Not in the rows, the columns or the slice, so all members count: ' + ', '.join(free) if free else '')


@dataclass
class Entry:
    """A row or a column of the pivot: a member or the total."""
    key: str
    name: str
    depth: int
    heavy: bool


def _entries(dimension: Dimension, totals: bool) -> list[Entry]:
    return [Entry(m.key, m.title, m.depth, bool(m.children)) for m in dimension.tree] + ([Entry('', 'Total', 0, True)] if totals else [])


def _pivot(cube: Cube, px: float, dark: bool) -> tuple[float, list[dict[str, Any]]]:
    """The slice line, the heading rows and the rows; the width of the grid and the items."""
    assert cube.rows is not None and cube.columns is not None
    rows, columns, shown = _entries(cube.rows, cube.totals), _entries(cube.columns, cube.totals), cube.shown
    values = cells(cube)
    texts = {(r.key, c.key, m.key): aggregate(m.aggregation, values.get((r.key, c.key, m.key), ())) for r in rows for c in columns for m in shown}
    row_w = max(ROW_HEAD_MIN, 12 + max([p.widest(['Rows'], 11), *(INDENT * r.depth + p.widest([r.name], 13) for r in rows)]))
    cw = max([CELL_MIN, 12 + max(max((p.whole(t, 12) for t in set(texts.values())), default=0), p.widest([m.heading for m in shown], 11)),
              *(math.ceil((12 + INDENT * c.depth + p.widest([c.name], 12)) / len(shown)) for c in columns)])
    span = cw * len(shown)
    grid = row_w + span * len(columns)
    heavy_fill, both_fill = (p.DEEP, BOTH_DARK) if dark else (p.HEAVY, BOTH_LIGHT)

    def cell(x: float, y: float, w: float, h: float, heavy: bool, both: bool = False) -> dict[str, Any]:
        return s.rounded(x, y, w, h, both_fill if both else heavy_fill if heavy else p.WHITE,
                         p.OUTLINE if heavy or both else p.GREY, 4, 1.5 if heavy or both else 1)

    line = wrap_text(_slice_text(cube), max(grid, LINE_MIN) - 12, 12)
    items = [s.item('view', (px, TOP, max(grid, LINE_MIN), 15.0 * len(line) + 6), p.texts(line, px, TOP + 12, 12, 15))]
    y = p.bottom(items[0]) + 4
    names = [wrap_text(c.name, span - 12 - INDENT * c.depth, 12) for c in columns]
    heads = [wrap_text(m.heading, cw - 12, 11) for m in shown]
    h1, h2 = max(28.0, 12 + 15.0 * max(map(len, names), default=1)), max(24.0, 12 + 14.0 * max(map(len, heads)))
    corner = wrap_text('%s (rows) by %s (columns)' % (cube.rows.title, cube.columns.title), row_w - 12, 11)
    prims = [s.rounded(px, y, row_w, h1 + h2, p.PALE, p.GREY, 4, 1), *p.texts(corner, px + 6, y + 17, 11, 14, **{'font-weight': 700})]
    for i, c in enumerate(columns):
        x = px + row_w + span * i
        prims += [cell(x, y, span, h1, c.heavy), *p.texts(names[i], x + 6 + INDENT * c.depth, y + 18, 12, 15, **{'font-weight': 700 if c.heavy else 600})]
        for j, head in enumerate(heads):
            prims += [s.rounded(x + cw * j, y + h1, cw, h2, p.PALE, p.GREY, 4, 1),
                      *p.texts(head, x + cw * (j + 0.5), y + h1 + 17, 11, 14, **{'text-anchor': 'middle'})]
    items.append(s.item('view', (px, y, grid, h1 + h2), prims))
    y += h1 + h2
    for r in rows:
        name = wrap_text(r.name, row_w - 12 - INDENT * r.depth, 13)
        height = max(28.0, 12 + 17.0 * len(name))
        prims = [cell(px, y, row_w, height, r.heavy), *p.texts(name, px + 6 + INDENT * r.depth, y + 19, 13, 17, **{'font-weight': 700 if r.heavy else 600})]
        for i, c in enumerate(columns):
            for j, m in enumerate(shown):
                x = px + row_w + span * i + cw * j
                heavy = r.heavy or c.heavy
                prims.append(cell(x, y, cw, height, heavy, r.heavy and c.heavy))
                if texts[(r.key, c.key, m.key)]:                      # a blank cell has no text at all
                    prims.append(s.label(texts[(r.key, c.key, m.key)], x + cw / 2, y + height / 2 + 4, 12,
                                         **{'text-anchor': 'middle', 'font-weight': 700 if heavy else 400}))
        items.append(s.item('view', (px, y, grid, height), prims))
        y += height
    return grid, items


def notes_of(cube: Cube) -> list[str]:
    out: list[str] = []
    for d in cube.dimensions.values():
        out += ['%s: %s' % (d.title, d.note)] if d.note else []
        out += ['%s, %s: %s' % (d.title, m.title, m.note) for m in d.tree if m.note]
    out += ['%s: %s' % (m.title, m.note) for m in cube.measures.values() if m.note]
    return out + ['%s: %s' % (f.label, f.note) if f.note else f.label for f in cube.facts if f.title or f.note]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    cube = analyse(elements, s.options(view), view.id)
    diagnostics.extend(cube.issues)
    if not elements:
        return None
    text = caption(cube)
    items = [p.caption_strip(text)]
    panel = _panel(cube)
    px = LEFT
    if panel is not None:
        items.append(panel)
        px = LEFT + panel['bounds']['width'] + PANEL_GAP
    if cube.pivot:
        grid, drawn = _pivot(cube, px, p.is_dark(view))
        items += drawn
    else:
        grid = LINE_MIN
        items.append(s.item('view', (px, TOP, grid, 21.0), [s.label(NO_PIVOT, px, TOP + 12, 12)]))
    wide = max(px - LEFT + grid, p.whole(text, 13) + 16.0, LINE_MIN)
    items += p.lists_and_notes(view, elements, (('Notes', notes_of(cube)), ('Not drawn', cube.lines)), max(map(p.bottom, items)), wide)
    return items, None
