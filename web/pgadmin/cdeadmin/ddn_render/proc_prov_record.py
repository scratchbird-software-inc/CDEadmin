##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Provenance record, ``prov.record@1`` (``rendering-provenance.md``, the rules and checks in ``PROV-RULES.md``).

The agents, activities and entities of a record stand in three bands, joined by the relations the author states; every relation is also a row of a table. The
picture is the record as written: no relation is inferred or corrected, no time is read, and nothing says that the record is true or complete."""

from __future__ import annotations

import math
from bisect import bisect_left
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Sequence

from . import parse
from . import proc_record_common as r
from . import proc_register_common as g
from . import proc_shared_lii as s
from .proc_support import round2

LETTER = {'entity': 'E', 'activity': 'T', 'agent': 'A', 'relation': 'R'}
TYPES = {'used': ('activity', 'entity'), 'generated': ('entity', 'activity'), 'derived': ('entity', 'entity'), 'attributed': ('entity', 'agent'),
         'associated': ('activity', 'agent'), 'delegated': ('agent', 'agent')}          # the kinds of the two ends of each type
BANDS = (('agent', 'Agents'), ('activity', 'Activities'), ('entity', 'Entities'))       # from top to bottom
KEY = (('entity', 'entity: rounded corners'), ('activity', 'activity: square corners'), ('agent', 'agent: marked corner'))
HEADS = ('No.', 'Type', 'From', 'To', 'Role', 'Time', 'Note')
LEAST = (44.0, 100.0, 150.0, 150.0, 100.0, 100.0, 200.0)
RAIL, BOX_LEAST, ACROSS, DOWN = 96.0, 150.0, 48.0, 80.0
PLACES = (1 / 2, 1 / 4, 3 / 4, 1 / 8, 7 / 8)                            # where a line may end along an edge, in the order tried
PAIRS = sorted(((i, j) for i in range(5) for j in range(5)), key=lambda p: (sum(p), p[0]))
APART, KEEP_OFF, BADGE, CLEAR = 14.0, 4.0, 12.0, 2.0
STEP, FIRST_STRETCH, NEAR = 4.0, 64.0, 1e-9                            # the steps along a line in which a badge looks for a clear place
INK = '#1e293b'
Point = tuple[float, float]


@dataclass
class Relation:
    element: r.Element
    ends: tuple[r.Element | None, r.Element | None]

    @property
    def drawn(self) -> bool:
        return self.ends[0] is not None and self.ends[1] is not None and self.ends[0] is not self.ends[1]


@dataclass
class Box:
    element: r.Element
    band: int
    x: float
    y: float
    width: float
    height: float


def has_cycle(arcs: Iterable[tuple[str, str]]) -> bool:
    """True when the arcs from one element to another close a circle."""
    after: dict[str, list[str]] = {}
    waiting: dict[str, int] = {}
    for a, b in arcs:
        after.setdefault(a, []).append(b)
        waiting[b] = waiting.get(b, 0) + 1
        waiting.setdefault(a, 0)
    ready = [n for n, count in waiting.items() if not count]
    done = 0
    while ready:
        done += 1
        for n in after.get(ready.pop(), ()):
            waiting[n] -= 1
            if not waiting[n]:
                ready.append(n)
    return done < len(waiting)


def analyse(record: r.Record, things: Sequence[r.Element]) -> list[Relation]:
    """Match the ends of the relations and add the diagnostics of the rules; ``things`` are the entities, activities and agents in the order written."""
    if not record.options.get('prov_record'):
        record.issue('RECORD', 'No name of the record is written (prov_record)', incomplete=True)
    by_name = r.finder(things)
    out: list[Relation] = []
    named: set[str] = set()
    seen: set[tuple[str, str, str]] = set()
    for e in record.kinds['relation']:
        kind = e['type']
        relation = Relation(e, (by_name.get(g.same(e['from'])), by_name.get(g.same(e['to']))))
        out.append(relation)
        a, b = relation.ends
        named |= {end.key for end in relation.ends if end}
        if not kind:
            record.issue('TYPE', 'This relation has no type', e.key)
        elif kind not in TYPES:
            record.issue('TYPE', 'The type %s is not one of %s' % (kind, ', '.join(TYPES)), e.key, error=True)
        for side, end in zip(('from', 'to'), relation.ends):
            if end is None:
                record.issue('END', 'No element is called %s (%s)' % (e[side], side) if e[side] else 'The relation does not say its %s end' % side, e.key)
        if a and a is b:
            record.issue('SELF', 'This relation goes from an element to itself: no line is drawn', e.key)
        if a and b and kind in TYPES and (a.kind, b.kind) != TYPES[kind]:
            record.issue('KINDS', 'The type %s expects %s then %s, not %s then %s' % (kind, *TYPES[kind], a.kind, b.kind), e.key)
        same = (kind, a.key if a else g.same(e['from']), b.key if b else g.same(e['to']))
        if same in seen and any(same):
            record.issue('DUPLICATE', 'Another relation has the same type and the same ends', e.key)
        seen.add(same)
    if has_cycle((x.ends[0].key, x.ends[1].key) for x in out if x.drawn and x.element['type'] == 'derived'):
        record.issue('CYCLE', 'The derived relations form a cycle')
    titles: set[str] = set()
    for e in things:
        if e.title and g.same(e.title) in titles:
            record.issue('DUPLICATE', 'Another element has the title %s: a relation is matched to the first' % e.title, e.key)
        titles.add(g.same(e.title))
        if e.key not in named:
            record.issue('UNUSED', 'No relation names this element', e.key)
    if not things:
        record.issue('EMPTY', 'The record has no entity, activity or agent')
    return out


def caption(record: r.Record) -> str:
    counts = (g.plural(len(record.kinds['entity']), 'entity', 'entities'), g.plural(len(record.kinds['activity']), 'activity', 'activities'),
              g.plural(len(record.kinds['agent']), 'agent'), g.plural(len(record.kinds['relation']), 'relation'))
    types = r.counted(tuple(TYPES), [e['type'] for e in record.kinds['relation']])
    return ', '.join(counts) + (': ' + types if types else '')


def _name(e: r.Element) -> str:
    return '%s%d' % (LETTER[e.kind], e.number)


def _box_texts(e: r.Element) -> list[tuple[str, int, Mapping[str, Any]]]:
    times = [('%s: %s' % (k, e[k]) if e.kind == 'activity' and e[k] else '', 11, {}) for k in ('started', 'ended')]
    return [('%s %s' % (_name(e), e.kind), 11, r.BOLD), (e.title, 12, r.SEMI), (e['id'], 11, r.FAINT), *times, (e['note'], 11, r.FAINT)]


def shape(kind: str, x: float, y: float, w: float, h: float, corner: float = 14.0, mark: float = 14.0) -> list[r.Prim]:
    """The box of a kind: round corners, square corners, or square corners with a marked one."""
    if kind == 'entity':
        return [s.rounded(x, y, w, h, r.BAND_FILL, r.BLUE, corner, 1.5)]
    if kind == 'activity':
        return [s.box(x, y, w, h, r.HEAD_FILL, '#475569', 1.5)]
    return [s.box(x, y, w, h, '#fefce8', '#a16207', 1.5), s.polygon([(x + w - mark, y), (x + w, y), (x + w, y + mark)], '#a16207', '#a16207', 1)]


class Lines:
    """Places the straight lines of the relations one after the other, and then their badges."""

    def __init__(self, bands: Sequence[Sequence[Box]]) -> None:
        self.bands = bands
        self.middle = bands[1]
        self.lefts = [b.x for b in self.middle]
        self.taken: dict[tuple[str, str], set[float]] = {}              # the ends on each edge of each box; there are only five places on one
        self.level: dict[int, set[float]] = {}                          # the heights of the lines inside a band
        self.drawn: list[tuple[Point, Point]] = []
        self.around: list[tuple[float, float, float, float]] = []
        self.badges: list[Point] = []

    def add(self, a: Box, b: Box) -> tuple[Point, Point]:
        """The first free pair of places that keeps off the middle band, else the first free pair, else the two middles."""
        if a.band == b.band:
            right = a.x < b.x
            start, end = (a.x + a.width, b.x) if right else (a.x, b.x + b.width)
            used = self.level.setdefault(a.band, set())
            heights = [round2(a.y + a.height * f) for f in PLACES]
            y = next((h for h in heights if _free(h, used)), heights[0])
            used.add(y)
            line = ((start, y), (end, y))
        else:
            down = a.band < b.band
            sides = [(box, box.y + box.height if lower else box.y, self.taken.setdefault((box.element.key, 'bottom' if lower else 'top'), set()))
                     for box, lower in ((a, down), (b, not down))]
            places = [[round2(box.x + box.width * f) for f in PLACES] for box, _, _ in sides]
            free = [[_free(x, used) for x in xs] for xs, (_, _, used) in zip(places, sides)]
            lines = [((places[0][i], sides[0][1]), (places[1][j], sides[1][1])) for i, j in PAIRS if free[0][i] and free[1][j]]
            crossing = abs(a.band - b.band) == 2
            line = next((ln for ln in lines if not (crossing and self.meets(*ln))),
                        lines[0] if lines else ((places[0][0], sides[0][1]), (places[1][0], sides[1][1])))
            for (_, _, used), point in zip(sides, line):
                used.add(point[0])
        self.keep(line)
        return line

    def keep(self, line: tuple[Point, Point]) -> None:
        self.drawn.append(line)
        self.around.append(_around(*line))

    def meets(self, a: Point, z: Point) -> bool:
        """Whether a line from one outer band to the other meets a box of the middle band, grown by 4 on every side."""
        if not self.middle:
            return False
        first = self.middle[0]
        xs = sorted(a[0] + (z[0] - a[0]) * (y - a[1]) / (z[1] - a[1]) for y in (first.y - KEEP_OFF, first.y + first.height + KEEP_OFF))
        i = max(0, bisect_left(self.lefts, xs[0]) - 1)
        while i < len(self.middle) and self.lefts[i] - KEEP_OFF < xs[1]:
            if self.lefts[i] + first.width + KEEP_OFF > xs[0]:
                return True
            i += 1
        return False

    def badge(self, index: int) -> Point:
        """The place of a badge on its line: the nearest to the middle that is clear of the boxes, the other lines and the earlier badges.

        What blocks the line is looked for in a stretch around the middle that is made longer until it holds a clear place, so a long line in a
        large record is not searched whole."""
        a, z = self.drawn[index]
        length = math.dist(a, z)
        u = ((z[0] - a[0]) / length, (z[1] - a[1]) / length) if length else (0.0, 0.0)
        middle, searched, stretch = length / 2, -1, FIRST_STRETCH
        place = middle
        while searched * STEP < middle:
            last = min(int(middle // STEP), int(stretch // STEP))
            blocked = self._blocked(index, a, u, middle - last * STEP, middle + last * STEP)
            tries = (d for k in range(searched + 1, last + 1) for d in ((middle + k * STEP, middle - k * STEP) if k else (middle,)))
            found = next((d for d in tries if not _within(d, blocked)), None)
            if found is not None or last == int(middle // STEP):
                place = middle if found is None else found
                break
            searched, stretch = last, stretch * 4
        self.badges.append((round2(a[0] + u[0] * place), round2(a[1] + u[1] * place)))
        return self.badges[-1]

    def _blocked(self, index: int, a: Point, u: Point, lo: float, hi: float) -> list[tuple[float, float]]:
        """The parts of a line, as distances from its start, where a badge would be too near to something; only what is near the stretch is looked at."""
        reach = BADGE + CLEAR
        stretch = ((a[0] + u[0] * lo, a[1] + u[1] * lo), (a[0] + u[0] * hi, a[1] + u[1] * hi))
        x0, x1, y0, y1 = _around(*stretch, reach)
        out = [near_line(a, u, *self.drawn[i], reach) for i, (left, right, top, bottom) in enumerate(self.around)
               if left < x1 and right > x0 and top < y1 and bottom > y0 and i != index]
        out += [_in_disc(a, u, (x, y), reach + BADGE) for x, y in self.badges if x0 - BADGE < x < x1 + BADGE and y0 - BADGE < y < y1 + BADGE]
        for band in self.bands:
            if band and band[0].y < y1 and band[0].y + band[0].height > y0:
                pitch = band[0].width + ACROSS
                out += [near_box(a, u, box, reach) for box in band[max(0, int((x0 - band[0].x) // pitch)):max(0, int((x1 - band[0].x) // pitch) + 1)]]
        return merged([part for part in out if part])


def _free(value: float, used: Iterable[float]) -> bool:
    return all(abs(value - u) >= APART for u in used)


def _around(a: Point, b: Point, more: float = 0.0) -> tuple[float, float, float, float]:
    """The left, right, top and bottom of a line, each ``more`` further out."""
    return min(a[0], b[0]) - more, max(a[0], b[0]) + more, min(a[1], b[1]) - more, max(a[1], b[1]) + more


Part = tuple[float, float]


def _joined(parts: Sequence[Part | None]) -> Part | None:
    """The part of a line inside a shape without hollows, from its parts inside the pieces of the shape."""
    found = [part for part in parts if part]
    return (min(lo for lo, _ in found), max(hi for _, hi in found)) if found else None


def _in_disc(a: Point, u: Point, centre: Point, radius: float) -> Part | None:
    dx, dy = centre[0] - a[0], centre[1] - a[1]
    along, aside = dx * u[0] + dy * u[1], dx * u[1] - dy * u[0]
    square = (radius - NEAR) ** 2 - aside * aside
    return (along - math.sqrt(square), along + math.sqrt(square)) if square > 0 else None


def _in_strips(a: Point, u: Point, strips: Iterable[tuple[Point, float, float]]) -> Part | None:
    """The part of a line inside every strip, each given by the direction across it and its two limits."""
    lo, hi = -math.inf, math.inf
    for (nx, ny), low, high in strips:
        speed, start = u[0] * nx + u[1] * ny, a[0] * nx + a[1] * ny
        if abs(speed) < NEAR:
            if not low + NEAR < start < high - NEAR:
                return None
            continue
        ends = sorted(((low - start) / speed, (high - start) / speed))
        lo, hi = max(lo, ends[0]), min(hi, ends[1])
    return (lo, hi) if lo < hi else None


def near_line(a: Point, u: Point, p: Point, q: Point, reach: float) -> Part | None:
    """The part of the line from ``a`` in the direction ``u`` that is nearer than ``reach`` to the line from ``p`` to ``q``."""
    parts = [_in_disc(a, u, p, reach)]
    length = math.dist(p, q)
    if length:
        w = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
        along, aside = p[0] * w[0] + p[1] * w[1], p[1] * w[0] - p[0] * w[1]
        parts += [_in_disc(a, u, q, reach), _in_strips(a, u, ((w, along, along + length), ((-w[1], w[0]), aside - reach, aside + reach)))]
    return _joined(parts)


def near_box(a: Point, u: Point, box: Box, reach: float) -> Part | None:
    """The part of the line that is nearer than ``reach`` to a box."""
    left, top, right, bottom = box.x, box.y, box.x + box.width, box.y + box.height
    flat, tall = (1.0, 0.0), (0.0, 1.0)
    return _joined([*(_in_disc(a, u, (x, y), reach) for x in (left, right) for y in (top, bottom)),
                    _in_strips(a, u, ((flat, left - reach, right + reach), (tall, top, bottom))),
                    _in_strips(a, u, ((flat, left, right), (tall, top - reach, bottom + reach)))])


def merged(parts: Iterable[Part]) -> list[Part]:
    """Parts in order, those that overlap made one."""
    out: list[Part] = []
    for lo, hi in sorted(parts):
        if out and lo < out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def _within(d: float, parts: Sequence[Part]) -> bool:
    i = bisect_left(parts, (d, -math.inf)) - 1
    return i >= 0 and parts[i][0] + NEAR < d < parts[i][1] - NEAR


def _cell_texts(relation: Relation) -> list[list[tuple[str, int, Mapping[str, Any]]]]:
    """The texts of the seven cells of a relation."""
    e = relation.element
    ends = [(('%s %s' % (_name(end), end.title)).strip(), 12, {}) if end else ('no element: ' + e[side] if e[side] else 'no element written', 12, r.FAINT)
            for side, end in zip(('from', 'to'), relation.ends)]
    kind = (e['type'], 12, r.SEMI) if e['type'] else ('no type written', 12, {**r.SEMI, **r.FAINT})
    return [[(_name(e), 12, r.BOLD)], [kind], [ends[0]], [ends[1]], [(e['role'], 12, {})], [(e['time'], 12, {})],
            [(e.title, 12, {}), (e['note'], 11, r.FAINT), ('' if relation.drawn else 'line not drawn', 11, r.FAINT)]]


def _columns(relations: Sequence[Relation]) -> list[float]:
    """The widths of the table with the least width of its last column; none without a relation."""
    if not relations:
        return []
    widths = list(LEAST)
    widths[0] = max(widths[0], 2 * r.PAD + r.ceiling('R%d' % len(relations), 12))
    for relation in relations:
        for c, texts in enumerate(_cell_texts(relation)):
            widths[c] = max(widths[c], *(2 * r.PAD + g.widest(t, size) for t, size, _ in texts[:2]))
    return widths


def _table(relations: Sequence[Relation], widths: Sequence[float], y: float, wide: float) -> list[r.Item]:
    items = [r.heading('Relations', y, wide), r.head_row(HEADS, widths, y + 18, 2)]
    at = r.starts(widths)
    for relation in relations:
        top = g.bottom(items[-1])
        cells = [[r.para(t, w - 2 * r.PAD, size, style) for t, size, style in texts] for w, texts in zip(widths, _cell_texts(relation))]
        height = max(r.ROW_LEAST, 2 * r.PAD + max(map(r.height_of, cells)))
        items.append(r.row(relation.element.key, top, widths, height, 1, [q for x, paras in zip(at, cells) for q in r.stack(paras, x, top + r.PAD)]))
    return items


def _key(y: float) -> r.Item:
    """The three shapes with their words."""
    prims: list[r.Prim] = []
    x = r.LEFT
    for kind, words in KEY:
        prims += [*shape(kind, x, y, 24.0, 14.0, 6.0, 8.0), s.label(words, x + 30, y + 11, 11)]
        x += 54 + r.ceiling(words, 11)
    return s.item('view', (r.LEFT, y, x - 24 - r.LEFT, 14.0), prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    record = r.read(view, elements, 'x_prov', 'SBN-PROV', ('entity', 'activity', 'agent', 'relation'))
    found = {e.key: e for kind, _ in BANDS for e in record.kinds[kind]}
    things = [found[e.id] for e in elements if e.id in found]
    relations = analyse(record, things)
    diagnostics.extend(record.issues)
    if not elements:
        return None
    name, note = record.options.get('prov_record', ''), record.options.get('prov_note', '')
    texts = {e.key: _box_texts(e) for e in things}
    box_w = max(BOX_LEAST, 16 + max([0.0, *(r.ceiling(t, size) if i == 0 else g.widest(t, size)
                                            for rows in texts.values() for i, (t, size, _) in enumerate(rows))]))
    widths = _columns(relations)
    row_w = [len(record.kinds[kind]) * (box_w + ACROSS) - ACROSS if record.kinds[kind] else 0.0 for kind, _ in BANDS]
    key_w = _key(0.0)['bounds']['width']
    wide = max(RAIL + max(row_w), sum(widths), key_w, 360.0, g.widest(name, 16) + 24, g.widest(note, 11) + 24)
    items: list[r.Item] = []
    head = r.band([[r.para(name, wide - 24, 16, r.BOLD)], [r.para(note, wide - 24, 11, r.FAINT)]], wide)
    y = r.TOP
    if head:
        items.append(head)
        y = g.bottom(head) + r.GAP
    bands: list[list[Box]] = []
    paras: dict[str, list[r.Para]] = {}
    for b, (kind, words) in enumerate(BANDS):
        members = record.kinds[kind]
        for e in members:
            paras[e.key] = [r.para(t, box_w - 16, size, style) for t, size, style in texts[e.key]]
        height = max((16 + r.height_of(paras[e.key]) for e in members), default=28.0)
        items.append(s.item('view', (r.LEFT, y, RAIL - 12, 16.0), [s.label(words, r.LEFT, y + 13, 13, **r.BOLD)]))
        if not members:
            items.append(s.item('view', (r.LEFT + RAIL, y, wide - RAIL, 28.0), [s.label('none written', r.LEFT + RAIL, y + 17, 12, **r.FAINT)]))
        x = round2(r.LEFT + RAIL + (wide - RAIL - row_w[b]) / 2)
        bands.append([Box(e, b, x + i * (box_w + ACROSS), y, box_w, height) for i, e in enumerate(members)])
        y += height + DOWN
    end = y - DOWN
    boxes = {box.element.key: box for band in bands for box in band}
    lines, drawn = Lines(bands), [x for x in relations if x.drawn]
    for relation in drawn:
        a, z = lines.add(*(boxes[e.key] for e in relation.ends if e))
        items.append(s.item('view', (min(a[0], z[0]), min(a[1], z[1]), abs(a[0] - z[0]), abs(a[1] - z[1])), r.arrow(a, z)))
    for band in bands:
        for box in band:
            items.append(s.item(box.element.key, (box.x, box.y, box.width, box.height),
                                [*shape(box.element.kind, box.x, box.y, box.width, box.height), *r.stack(paras[box.element.key], box.x + 8, box.y + 8)]))
    for i, relation in enumerate(drawn):
        cx, cy = lines.badge(i)
        bounds = (cx - BADGE, cy - BADGE, 2 * BADGE, 2 * BADGE)
        words = s.label(_name(relation.element), cx, cy + 3, 9, **r.BOLD, **{'text-anchor': 'middle'})
        items.append(s.item('view', bounds, [s.oval(*bounds, r.WHITE, INK, 1.5), words]))
    if things:
        items.append(_key(end + 24))
        end += 38
    if relations:
        widths[-1] = wide - sum(widths[:-1])
        items += _table(relations, widths, end + r.GAP, wide)
        end = g.bottom(items[-1])
    return items + r.closing(view, elements, record, caption(record), end, wide), None
