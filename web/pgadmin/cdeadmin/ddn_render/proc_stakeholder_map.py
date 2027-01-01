##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Stakeholder relationship maps, ``stakeholder.map@1`` (``STAKEHOLDER-MAP-RULES.md``, ``rendering-stakeholder-map.md``).

A grid of two dimensions the view names with each stakeholder at the two numbers the author wrote, the relationships on a circle beside it, a table of each
and the lists of concerns and notes. The numbers are the author's assessment and the picture says so; no attitude is inferred, no quadrant is named and
nothing is scored."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import jsmath, parse, vision
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import make_issue

VALUE, WHOLE = re.compile(r'(-?)(\d{1,6})(?:\.(\d{1,2}))?', re.ASCII), re.compile(r'-?\d{1,4}', re.ASCII)
PARTS = ('role', 'concerns', 'x', 'y', 'note')
SCALE, MAX_SPAN, MAX_LINES = (1, 5), 10, 3
LEFT, TOP, PANELS, GAP, LIST_MIN = 32.0, 64.0, 108.0, 16.0, 360.0
TITLE, SMALL, SMALL_LINE, HEADING = 13.0, 11.0, 14.0, 15.0
PLOT, FREE, PLOT_IN, GRID_W, TEXT_W, CORNER_W, PANEL_GAP = 320.0, 16.0, 56.0, 400.0, 376.0, 148.0, 32.0
DISC, SIDE, LINE_SHIFT, BADGE_SHIFT, BADGE_W, BADGE_H = 11.0, 26.0, 8.0, 34.0, 30.0, 16.0


# ---- what the author wrote ---------------------------------------------------------------------------------------------------------------------------------

def hundredths(text: str) -> int | None:
    """A value as whole hundredths, or None when the text is not a number of the allowed form."""
    found = VALUE.fullmatch(text)
    if not found:
        return None
    value = int(found.group(2)) * 100 + int((found.group(3) or '').ljust(2, '0'))
    return -value if found.group(1) else value


def value_text(value: int) -> str:
    whole, rest = divmod(abs(value), 100)
    return ('-' if value < 0 else '') + ('%d.%s' % (whole, ('%02d' % rest).rstrip('0')) if rest else str(whole))


def analyse(objects_in: Sequence[Mapping[str, Any]], links_in: Sequence[Mapping[str, Any]], options: Mapping[str, Any]) -> dict[str, Any]:
    """The stakeholders, the relationships, what is not counted and the checks. An object has ``key``, ``title``, ``kind``, ``members`` and the parts
    ``role``, ``concerns``, ``x``, ``y`` and ``note``; a link ``key``, ``from``, ``to``, ``kind``, ``type``, ``direction`` and ``note``."""
    issues: list[dict[str, Any]] = []

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-STAKEHOLDER-' + code, message, key, **flags))
    axes = (c.clean_text(options.get('x_axis')) or 'interest', c.clean_text(options.get('y_axis')) or 'influence')
    if c.squash_text(axes[0]) == c.squash_text(axes[1]):
        add('AXIS', 'Both dimensions have the name %s' % axes[0], None)
    scale, good = list(SCALE), True
    for i, name in enumerate(('scale_min', 'scale_max')):
        written = c.clean_text(options.get(name))
        if written and not WHOLE.fullmatch(written):
            add('SCALE', '%s must be a whole number of at most 4 digits, not "%s"; the scale 1 to 5 is used' % (name, written), None, error=True)
            good = False
        elif written:
            scale[i] = int(written)
    if good and scale[0] >= scale[1]:
        add('SCALE', 'scale_min %d is not below scale_max %d; the scale 1 to 5 is used' % tuple(scale), None, error=True)
        good = False
    elif good and scale[1] - scale[0] > MAX_SPAN:
        add('SCALE', 'The scale %d to %d has more than %d steps; the scale 1 to 5 is used' % (*scale, MAX_SPAN), None, error=True)
        good = False
    low, high = scale if good else SCALE
    left_out: list[str] = []
    people: list[dict[str, Any]] = []
    names: set[str] = set()
    keys = {o['key'] for o in objects_in}
    for member in dict.fromkeys(m for o in objects_in for m in o.get('members') or () if m in keys):
        add('OUTSIDE', 'A stakeholder cannot be inside a stakeholder; it is drawn as one of its own', member, error=True)
    for o in objects_in:
        title, kind = c.clean_text(o.get('title')), c.clean_text(o.get('kind'))
        written = {name: c.clean_text(o.get(name)) for name in PARTS}
        if kind and c.squash_text(kind) != 'stakeholder':
            add('KIND', 'The kind of a stakeholder must be stakeholder, not "%s"; it is not counted' % kind, o['key'], error=True)
            left_out.append(', '.join([title or 'An object with no title', 'kind ' + kind] + ['%s %s' % (n, written[n]) for n in ('role', 'concerns', 'note')
                                                                                              if written[n]]) + ': not a stakeholder, not counted')
            continue
        if not title:
            add('NAME', 'This stakeholder has no title', o['key'], incomplete=True)
        elif c.squash_text(title) in names:
            add('DUPLICATE', 'Two stakeholders have the same title: %s' % title, o['key'])
        names.add(c.squash_text(title))
        person = {'key': o['key'], 'number': len(people) + 1, 'title': title or 'Stakeholder %d' % (len(people) + 1), 'links': 0, **written}
        for name, axis in zip(('x', 'y'), axes):
            value = hundredths(written[name])
            inside = value is not None and low * 100 <= value <= high * 100
            if not written[name]:
                add('VALUE', 'No %s is written (%s)' % (name, axis), o['key'], incomplete=True)
                text = 'not written'
            elif value is None:
                add('VALUE', 'The %s value "%s" is not a number with at most 6 digits before and 2 after the point' % (name, written[name]), o['key'],
                    error=True)
                text = 'not read: ' + written[name]
            else:
                text = value_text(value)
                if not inside:
                    add('VALUE', 'The %s value %s is outside the scale %d to %d' % (name, text, low, high), o['key'], error=True)
                    text += ' (outside the scale)'
            person[name], person[name + '_text'] = value if inside else None, text
        people.append(person)
    by_key = {p['key']: p for p in people}
    links: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    pairs: dict[tuple[int, int], int] = {}
    for link in links_in:
        kind, written_type, note = (c.clean_text(link.get(n)) for n in ('kind', 'type', 'note'))
        a, z = by_key.get(link.get('from')), by_key.get(link.get('to'))
        rest = ''.join(', %s %s' % (n, t) for n, t in (('type', written_type), ('note', note)) if t)
        if kind and c.squash_text(kind) != 'relation':
            add('KIND', 'The kind of a relationship must be relation, not "%s"; it is not counted' % kind, link['key'], error=True)
            left_out.append('Relationship of kind %s%s: not a relationship, not counted' % (kind, rest))
            continue
        if a is None or z is None:
            add('RELATION', 'Each end of a relationship must be a stakeholder; this one is not drawn', link['key'], error=True)
            left_out.append('Relationship not drawn, an end is not a stakeholder' + rest)
            continue
        if a is z:
            add('RELATION', 'Both ends of this relationship are %s; it is not drawn' % a['title'], link['key'], error=True)
            left_out.append('Relationship not drawn, both ends are %s%s' % (a['title'], rest))
            continue
        if not written_type:
            add('TYPE', 'This relationship has no type', link['key'], incomplete=True)
        direction = c.squash_text(c.clean_text(link.get('direction')))
        if direction not in ('', 'directed', 'undirected'):
            add('DIRECTION', 'The direction must be directed or undirected, not "%s"; it is drawn as undirected' % c.clean_text(link.get('direction')),
                link['key'], error=True)
        directed = direction == 'directed'
        ends = (a['key'], z['key']) if directed else tuple(sorted((a['key'], z['key'])))
        ident = (*ends, str(directed), c.squash_text(written_type))
        if ident in seen:
            add('DUPLICATE', 'This relationship is written twice: %s and %s' % (a['title'], z['title']), link['key'])
        seen.add(ident)
        pair = (min(a['number'], z['number']), max(a['number'], z['number']))
        place = pairs.get(pair, 0)
        pairs[pair] = place + 1
        if place == MAX_LINES:
            add('LIMIT', 'More than %d relationships join %s and %s; the first %d are drawn as lines' % (MAX_LINES, a['title'], z['title'], MAX_LINES),
                link['key'])
        for person in (a, z):
            person['links'] += 1
        links.append({'key': link['key'], 'number': len(links) + 1, 'from': a, 'to': z, 'type': written_type, 'directed': directed, 'note': note, 'pair': pair,
                      'place': place})
    if not people:
        add('EMPTY', 'The map has no stakeholder', None)
    return {'axes': axes, 'scale': (low, high), 'people': people, 'links': links, 'pairs': pairs, 'left_out': left_out, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    return '%s, %s' % (c.plural(len(result['people']), 'stakeholder'), c.plural(len(result['links']), 'relationship'))


def lists(result: Mapping[str, Any]) -> list[tuple[str, list[str]]]:
    name = lambda p: '%d. %s' % (p['number'], p['title'])
    notes = ['%s: %s' % (name(p), p['note']) for p in result['people'] if p['note']] + ['R%d: %s' % (r['number'], r['note']) for r in result['links']
                                                                                        if r['note']]
    every = (('Concerns', ['%s: %s' % (name(p), p['concerns']) for p in result['people'] if p['concerns']]), ('Notes', notes),
             ('Not drawn', result['left_out']))
    return [(title, entries) for title, entries in every if entries]


# ---- the drawing -------------------------------------------------------------------------------------------------------------------------------------------

def _disc(number: int, x: float, y: float, fill: str) -> dict[str, Any]:
    return s.item('view', (x - DISC, y - DISC, 2 * DISC, 2 * DISC), [s.oval(x - DISC, y - DISC, 2 * DISC, 2 * DISC, fill, '#3b82f6', 1.5),
                                                                   s.label(str(number), x, y + 4, SMALL, **{'text-anchor': 'middle', 'font-weight': 700})])


def _words(text: str, top: float, **extra: Any) -> dict[str, Any]:
    rows = s.wrap(text, TEXT_W, SMALL)
    return s.item('view', (LEFT, top, TEXT_W, SMALL_LINE * len(rows)), [s.label(row, LEFT, top + SMALL + SMALL_LINE * j, SMALL, **extra)
                                                                        for j, row in enumerate(rows)])


def _heading(text: str, x: float) -> dict[str, Any]:
    return s.item('view', (x, PANELS, c.whole(text, HEADING), 19.0), [s.label(text, x, PANELS + 15, HEADING, **{'font-weight': 700})])


def _grid(result: Mapping[str, Any], disc_fill: str, line_colour: str) -> tuple[list[dict[str, Any]], float]:
    """Section 4: the grid and the words around it; returns the items and the bottom of the panel."""
    (across, up), (low, high) = result['axes'], result['scale']
    out = [_heading('%s by %s' % (up, across), LEFT), _words('%s: %d at the bottom, %d at the top' % (up, low, high), PANELS + 25)]
    px, py = LEFT + PLOT_IN, out[-1]['bounds']['y'] + out[-1]['bounds']['height'] + 6
    usable, span = PLOT - 2 * FREE, (high - low) * 100
    at = lambda x, y: (c.half_up(px + FREE + (x - low * 100) * usable / span), c.half_up(py + PLOT - FREE - (y - low * 100) * usable / span))
    prims = [s.box(px, py, PLOT, PLOT, '#ffffff', c.LINE_GREY, 1)]
    ticks = [(t, *at(t * 100, t * 100)) for t in range(low, high + 1)]
    for _t, tx, ty in ticks:
        prims += [s.line((tx, py), (tx, py + PLOT), c.RULE, 1), s.line((px, ty), (px + PLOT, ty), c.RULE, 1)]
    middle = PLOT / 2
    prims += [s.line((px + middle, py), (px + middle, py + PLOT), line_colour, 1, '6 4'), s.line((px, py + middle), (px + PLOT, py + middle), line_colour, 1,
                                                                                                 '6 4')]
    prims += [s.label(str(t), tx, py + PLOT + 14, SMALL, **{'text-anchor': 'middle'}) for t, tx, _ty in ticks]
    prims += [s.label(str(t), px - 6, ty + 4, SMALL, **{'text-anchor': 'end'}) for t, _tx, ty in ticks]
    for side_y in ('high', 'low'):
        for side_x, x, anchor in (('low', px + 6, 'start'), ('high', px + PLOT - 6, 'end')):
            rows = s.wrap('%s %s, %s %s' % (side_x, across, side_y, up), CORNER_W, SMALL)
            first = py + 14 if side_y == 'high' else py + PLOT - 6 - SMALL_LINE * (len(rows) - 1)
            prims += [s.label(row, x, first + SMALL_LINE * j, SMALL, **{'text-anchor': anchor, 'opacity': 0.75}) for j, row in enumerate(rows)]
    out.append(s.item('view', (LEFT, py - 8, GRID_W, 8 + PLOT + 20), prims))
    places: dict[tuple[int, int], list[int]] = {}
    placed = [p for p in result['people'] if p['x'] is not None and p['y'] is not None]
    for p in placed:
        places.setdefault((p['x'], p['y']), []).append(p['number'])
    order = {number: (k, len(group)) for group in places.values() for k, number in enumerate(group)}
    for p in placed:
        k, group = order[p['number']]
        x, y = at(p['x'], p['y'])
        out.append(_disc(p['number'], x + (k - (group - 1) / 2) * SIDE, y, disc_fill))
    out.append(_words('%s: %d at the left, %d at the right' % (across, low, high), py + PLOT + 22))
    out.append(_words("Author's assessment; not a measurement.", out[-1]['bounds']['y'] + out[-1]['bounds']['height'] + 4, opacity=0.85))
    return out, out[-1]['bounds']['y'] + out[-1]['bounds']['height']


def _line(link: Mapping[str, Any], count: int, at: Mapping[int, c.Point], colour: str) -> dict[str, Any]:
    """A relationship: the line between the edges of the two discs, the arrowhead of a directed one and the badge."""
    a, b = at[link['pair'][0]], at[link['pair'][1]]
    u = c.unit(a, b)
    lines = min(count, MAX_LINES)
    turn = link['place'] - (lines - 1) / 2
    o = turn * LINE_SHIFT
    t = math.sqrt(DISC * DISC - o * o)
    side = (-u[1] * o, u[0] * o)
    p0 = (c.half_up(a[0] + side[0] + u[0] * t), c.half_up(a[1] + side[1] + u[1] * t))
    p1 = (c.half_up(b[0] + side[0] - u[0] * t), c.half_up(b[1] + side[1] - u[1] * t))
    prims = [s.line(p0, p1, colour, 1.5)]
    if link['directed']:
        forward = link['to']['number'] == link['pair'][1]
        prims.append(c.arrow_head(p1 if forward else p0, u if forward else (-u[0], -u[1]), 10.0, 4.0, colour))
    x, y = c.half_up((p0[0] + p1[0]) / 2 + turn * BADGE_SHIFT * u[0]), c.half_up((p0[1] + p1[1]) / 2 + turn * BADGE_SHIFT * u[1])
    prims += [s.rounded(x - BADGE_W / 2, y - BADGE_H / 2, BADGE_W, BADGE_H, '#ffffff', c.RULE, 4, 1),
              s.label('R%d' % link['number'], x, y + 4, SMALL, **{'text-anchor': 'middle', 'font-weight': 700})]
    around = [(p[0] + k, p[1] + k) for p in (p0, p1) for k in (-5, 5)] + [(x + k * BADGE_W / 2, y + k * BADGE_H / 2) for k in (-1, 1)]
    return s.item(link['key'], c.extent(around), prims, 'relations')


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    setting = lambda record, names: {n: s.metadata(record, 'x_stakeholder').get(n) for n in names}
    links_in = []
    for r in relations:
        if r.role == 'assoc':
            a, z = c.ends_of(r)
            links_in.append({'key': r.id, 'from': a, 'to': z, **setting(r, ('kind', 'type', 'direction', 'note'))})
    result = analyse([{'key': e.id, 'title': c.written_title(e), 'members': member_ids(e), **setting(e, ('kind', *PARTS))} for e in elements
                      if e.role == 'object'],
                     links_in, s.options(view))
    c.report(result['issues'], view, diagnostics)
    if not elements:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    dark = theme is not None and theme.dark
    disc_fill, line_colour = ('#1e3a5f', '#93a8c1') if dark else ('#dbeafe', c.SLATE)
    people = result['people']
    text = caption(result)
    strip = c.whole(text, TITLE) + 16
    content = [c.caption_strip(text, LEFT, TOP)]
    grid, y = _grid(result, disc_fill, line_colour)
    content += grid
    wide = max(GRID_W, strip, LIST_MIN)
    if people:
        n, x = len(people), LEFT + GRID_W + PANEL_GAP
        radius = max(110.0, 10.0 * n)
        mx, my = x + DISC + radius, PANELS + 25 + DISC + radius
        at: dict[int, c.Point] = {}
        for k, p in enumerate(people):
            angle = -math.pi / 2 + 2 * math.pi * k / n
            at[p['number']] = (c.half_up(mx + radius * jsmath.cos(angle)), c.half_up(my + radius * jsmath.sin(angle)))
        content.append(_heading('Relationships', x))
        content += [_line(link, result['pairs'][link['pair']], at, line_colour) for link in result['links'] if link['place'] < MAX_LINES]
        content += [_disc(number, *place, disc_fill) for number, place in at.items()]
        wide, y = max(wide, GRID_W + PANEL_GAP + 2 * radius + 2 * DISC), max(y, PANELS + 25 + 2 * DISC + 2 * radius)
    name = lambda p: '%d %s' % (p['number'], p['title'])
    for title, heads, rows in (
            ('Stakeholders', ('No.', 'Stakeholder', 'Role', *result['axes'], 'Links'), [[str(p['number']), p['title'], p['role'], p['x_text'], p['y_text'],
                                                                                         str(p['links'])] for p in people]),
            ('Relationships', ('No.', 'From', 'To', 'Type', 'Direction'), [['R%d' % r['number'], name(r['from']), name(r['to']), r['type'] or 'not written',
                                                                          'directed, from to' if r['directed'] else 'undirected'] for r in result['links']])):
        if rows:
            items, width, y = c.sheet_table(title, heads, rows, LEFT, y + GAP)
            content += items
            wide = max(wide, width)
    for title, entries in lists(result):
        content.append(c.sheet_list(title, entries, LEFT, y + GAP, wide))
        y = content[-1]['bounds']['y'] + content[-1]['bounds']['height']
    return content + c.moved_notes(view, elements, LEFT + wide + 24, TOP), None
