##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Wardley maps, ``wardley.map@1`` (``WARDLEY-MAP-RULES.md``, ``rendering-wardley-map.md``).

User needs in a strip at the top and components as circles, each across at the evolution the author wrote and up and down at the visibility the author wrote
or, without one, at a height worked out from the longest chain of dependencies. The bands stand at quarters and are only marks: no stage is worked out and
nothing is recommended."""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import make_issue

NUMBER = re.compile(r'([01])(?:\.(\d{1,3}))?', re.ASCII)
LIMITS = {'need': 12, 'component': 60}
BANDS = ('Genesis', 'Custom', 'Product', 'Commodity')
NO_TITLE = '(no title)'
LEFT, TOP, GAP, WIDE = 32.0, 64.0, 16.0, 912.0
PLOT_X, PLOT_W, BAND_W, AREA_H, BAND_TOP, PLOT_TOP = 104.0, 840.0, 210.0, 440.0, 108.0, 132.0
NEED_W, NEED_WRAP, LABEL_WRAP, RADIUS, LABEL_GAP = 128.0, 116.0, 130.0, 6.0, 10.0
TITLE, CELL, CELL_LINE, SMALL, SMALL_LINE = 13.0, 12.0, 15.0, 11.0, 14.0
COLUMNS = (('Element', 336.0), ('Kind', 96.0), ('Evolution', 100.0), ('Height', 220.0), ('Moves to', 160.0))
STROKE, INK = '#475569', '#1e293b'
RULE_LINES = ("Bands are drawn at quarters; the position is the author's.",
              'Height is the visibility the author wrote. Without one it is worked out from the dependencies: needs are at the top, and a component at '
              'level k of L levels (its longest chain of dependencies from a need) is at height 1 - k / (L + 1).')


# ---- what the author wrote ---------------------------------------------------------------------------------------------------------------------------------

def thousandths(text: str) -> int | None:
    """A number from 0 to 1 as whole thousandths, or None when it does not read."""
    found = NUMBER.fullmatch(text)
    value = int(found.group(1)) * 1000 + int((found.group(2) or '').ljust(3, '0')) if found else 1001
    return value if value <= 1000 else None


def number_text(value: int) -> str:
    return ('%d.%03d' % divmod(value, 1000)).rstrip('0').rstrip('.')


def height_at(level: int, levels: int) -> int:
    """The height of a level, 1 - k / (L + 1), in thousandths with a half rounded up."""
    return (2000 * (levels + 1 - level) + levels + 1) // (2 * (levels + 1))


def find_levels(needs: Sequence[str], components: Sequence[str], dependencies: Sequence[tuple[str, str]]) -> tuple[dict[str, int], set[int]]:
    """The level of every component and the places (in the order written) of the dependencies that close a loop, which are not used for the levels."""
    after: dict[str, list[str]] = {key: [] for key in (*needs, *components)}
    loops: set[int] = set()
    for n, (start, end) in enumerate(dependencies):
        seen, stack = {end}, [end]
        while stack and start not in seen:
            for key in after[stack.pop()]:
                if key not in seen:
                    seen.add(key)
                    stack.append(key)
        if start in seen:
            loops.add(n)
        else:
            after[start].append(end)
    waiting = dict.fromkeys(after, 0)
    for ends in after.values():
        for key in ends:
            waiting[key] += 1
    level = {**dict.fromkeys(needs, 0), **dict.fromkeys(components, 1)}
    ready = [key for key, count in waiting.items() if not count]
    while ready:
        key = ready.pop()
        for other in after[key]:
            level[other] = max(level[other], level[key] + 1)
            waiting[other] -= 1
            if not waiting[other]:
                ready.append(other)
    return {key: level[key] for key in components}, loops


def analyse(objects_in: Sequence[Mapping[str, Any]], links_in: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The needs, the components, the dependencies, the movements, what is not drawn and the checks. An object has ``key``, ``title``, ``kind``,
    ``evolution``, ``visibility``, ``note`` and ``members``; a link ``key``, ``from``, ``to``, ``kind``, ``target`` and ``note``."""
    issues: list[dict[str, Any]] = []
    left_out: list[str] = []
    notes: dict[str, list[str]] = {'need': [], 'component': [], 'link': []}

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-WARDLEY-' + code, message, key, **flags))
    names = {o['key']: c.clean_text(o.get('title')) or NO_TITLE for o in objects_in}
    for member in dict.fromkeys(m for o in objects_in for m in o.get('members') or () if m in names):
        add('OUTSIDE', 'An object cannot be written inside another object; it is read as one of its own', member, error=True)
    read: dict[str, dict[str, Any]] = {}
    count = dict.fromkeys(LIMITS, 0)
    titles: set[str] = set()
    for o in objects_in:
        key, name = o['key'], names[o['key']]
        written, note = c.clean_text(o.get('kind')), c.clean_text(o.get('note'))
        kind = c.squash_text(written)
        within = kind in LIMITS and count[kind] < LIMITS[kind]
        if not within:
            if not kind:
                add('KIND', 'No kind is written (need or component); the element is not read', key, incomplete=True)
                left_out.append('%s: no kind written, so it is not read' % name)
            elif kind not in LIMITS:
                add('KIND', 'The kind must be need or component, not "%s"; the element is not read' % written, key, error=True)
                left_out.append('%s: kind %s is not read' % (name, written))
            else:
                if count[kind] == LIMITS[kind]:
                    add('LIMIT', 'At most %d %ss are read; this one and the ones after it are not' % (LIMITS[kind], kind), key)
                    count[kind] += 1
                left_out.append('%s: over the limit of %d %ss, so it is not read' % (name, LIMITS[kind], kind))
            continue
        count[kind] += 1
        if note:
            notes[kind].append('%s %s: %s' % (kind.capitalize(), name, note))
        if name == NO_TITLE:
            add('TITLE', 'This %s has no title' % kind, key, incomplete=True)
        elif c.squash_text(name) in titles:
            add('TITLE', 'Two elements have the same title: %s' % name, key)
        titles.add(c.squash_text(name))
        text, seen = c.clean_text(o.get('evolution')), c.clean_text(o.get('visibility'))
        evolution, visibility = thousandths(text), thousandths(seen) if kind == 'component' else None
        if not text:
            add('VALUE', 'No evolution is written; the element has no place on the map', key, incomplete=True)
            left_out.append('%s: no evolution written, so it has no place on the map' % name)
        elif evolution is None:
            add('VALUE', 'The evolution "%s" is not a number from 0 to 1 with at most three decimals' % text, key, error=True)
            left_out.append('%s: evolution %s is not read, so it has no place on the map' % (name, text))
        if seen and kind == 'need':
            add('VALUE', 'A need always stands at the top; its visibility is not used', key)
        elif seen and visibility is None:
            add('VALUE', 'The visibility "%s" is not a number from 0 to 1 with at most three decimals; the height is worked out' % seen, key, error=True)
            left_out.append('%s: visibility %s is not read, so its height comes from the dependencies' % (name, seen))
        read[key] = {'key': key, 'kind': kind, 'name': name, 'evolution': evolution, 'visibility': visibility, 'move': None,
                     'evolution_text': 'not written' if not text else 'not read: ' + text if evolution is None else number_text(evolution)}
    needs, components = ([e for e in read.values() if e['kind'] == kind] for kind in LIMITS)
    dependencies: list[dict[str, Any]] = []
    movements: list[dict[str, Any]] = []
    joined: set[tuple[str, str]] = set()
    for link in links_in:
        key, written, note, target = link['key'], *(c.clean_text(link.get(n)) for n in ('kind', 'note', 'target'))
        kind, ends = c.squash_text(written), (link.get('from'), link.get('to'))
        a, z = (read.get(end) for end in ends)
        both = '%s to %s' % tuple(names.get(end, '(not read)') for end in ends)
        label = 'Movement of ' + a['name'] if kind == 'movement' and a and a is z else {'dependency': 'Dependency ', 'movement': 'Movement '}.get(kind,
                'Link ') + both
        taken = False
        if kind == 'dependency':
            if target:
                add('VALUE', 'A target belongs to a movement; on a dependency it is not used', key)
            problem = ('an end is not a need or a component' if a is None or z is None else 'a component cannot depend on itself' if a is z
                       and a['kind'] == 'component'
                       else 'it ends at a need' if z['kind'] == 'need' else '')
            if problem:
                add('LINK', '%s: %s, so it is not drawn' % (label, problem), key, error=True)
                left_out.append('%s: %s, so it is not drawn' % (label, problem))
            elif ends in joined:
                add('LINK', '%s is written twice; the first is drawn' % label, key)
                left_out.append('%s: written twice, the first is drawn' % label)
            else:
                joined.add(ends)
                taken = True
                dependencies.append({'key': key, 'from': a, 'to': z})
                if a['evolution'] is None or z['evolution'] is None:
                    left_out.append('%s: an end has no place on the map, so it is not drawn' % label)
        elif kind == 'movement':
            value = thousandths(target)
            if a is None or a is not z or a['kind'] != 'component':
                add('LINK', 'A movement is written from a component to the same component; this one is not drawn', key, error=True)
                left_out.append('%s: it is not from a component to itself, so it is not drawn' % label)
            elif not target:
                add('VALUE', 'No target is written for this movement', key, incomplete=True)
                left_out.append('%s: no target written, so it is not drawn' % label)
            elif value is None:
                add('VALUE', 'The target "%s" is not a number from 0 to 1 with at most three decimals' % target, key, error=True)
                left_out.append('%s: target %s is not read, so it is not drawn' % (label, target))
            elif a['move'] is not None:
                add('MOVEMENT', '%s has a second movement; the first is drawn' % a['name'], key)
                left_out.append('%s to %s: written twice, the first is drawn' % (label, number_text(value)))
            else:
                a['move'] = value
                taken = True
                movements.append({'key': key, 'of': a, 'target': value})
                if a['evolution'] is None:
                    left_out.append('%s: the component has no place on the map, so it is not drawn' % label)
                elif a['evolution'] == value:
                    add('MOVEMENT', 'The target is the evolution %s already has; no arrow is drawn' % a['name'], key)
        elif kind:
            add('KIND', 'The kind must be dependency or movement, not "%s"; the connector is not read' % written, key, error=True)
            left_out.append('%s: kind %s is not read' % (label, written))
        else:
            add('KIND', 'No kind is written (dependency or movement); the connector is not read', key, incomplete=True)
            left_out.append('%s: no kind written, so it is not read' % label)
        if taken and note:
            notes['link'].append('%s: %s' % (label, note))
    levels, loops = find_levels([e['key'] for e in needs], [e['key'] for e in components], [(d['from']['key'], d['to']['key']) for d in dependencies])
    deepest = max(levels.values(), default=0)
    for e in components:
        level, visibility = levels[e['key']], e['visibility']
        e['height'] = height_at(level, deepest) if visibility is None else visibility
        e['height_text'] = '%s (%s)' % (number_text(e['height']), 'level %d of %d' % (level, deepest) if visibility is None else 'written')
    for n, d in enumerate(dependencies):
        d['loop'] = n in loops
        if d['loop']:
            add('CYCLE', '%s to %s closes a loop of dependencies; it is not used for the heights' % (d['from']['name'], d['to']['name']), d['key'], error=True)
    touched = {d[end]['key'] for d in dependencies for end in ('from', 'to')}
    places: set[tuple[Any, ...]] = set()
    for e in (*needs, *components):
        if e['key'] not in touched:
            add('ALONE', 'No dependency joins %s' % e['name'], e['key'])
        place = (e['kind'], e['evolution'], e.get('height'))
        if e['evolution'] is not None and place in places:
            add('SAME-PLACE', '%s stands at the same place as another %s' % (e['name'], e['kind']), e['key'])
        places.add(place)
    if not read:
        add('EMPTY', 'The map has no need and no component', None)
    return {'needs': needs, 'components': components, 'dependencies': dependencies, 'movements': movements, 'levels': levels,
            'notes': [line for lines in notes.values() for line in lines], 'left_out': left_out, 'issues': issues}


def caption(result: Mapping[str, Any]) -> str:
    return ', '.join(c.plural(len(result[part]), one, part) for one, part in (('need', 'needs'), ('component', 'components'), ('dependency', 'dependencies'),
                                                                              ('movement', 'movements')))


def lists(result: Mapping[str, Any]) -> list[tuple[str, list[str]]]:
    needed = ['%s needs %s%s' % (d['from']['name'], d['to']['name'], ' (closes a loop: not used for the heights)' if d['loop'] else '')
              for d in result['dependencies']]
    return [(title, entries) for title, entries in (('Dependencies', needed), ('Notes', result['notes']), ('Not drawn', result['left_out'])) if entries]


# ---- the drawing -------------------------------------------------------------------------------------------------------------------------------------------

def _across(evolution: int) -> float:
    return PLOT_X + (evolution * int(PLOT_W) + 500) // 1000


def _scales(area: float, bottom: float) -> list[dict[str, Any]]:
    """Section 6: the band headings, the plot with its bands and the words of both axes."""
    lefts = [PLOT_X + BAND_W * k for k in range(len(BANDS))]
    out = [s.item('view', (x, BAND_TOP, BAND_W, 24.0), [s.rounded(x, BAND_TOP, BAND_W, 24.0, c.PALE, c.RULE, 4, 1),
                                                        s.label(name, x + BAND_W / 2, BAND_TOP + 16, CELL, **{'font-weight': 700, 'text-anchor': 'middle'})])
                                                        for x, name in zip(lefts, BANDS)]
    out.append(s.item('view', (PLOT_X, PLOT_TOP, PLOT_W, bottom - PLOT_TOP),
                      [s.box(x, PLOT_TOP, BAND_W, bottom - PLOT_TOP, c.PALE if k % 2 else c.STRIP, c.RULE, 1) for k, x in enumerate(lefts)]))
    words = [s.label(t, PLOT_X + BAND_W * k, bottom + 16, SMALL, **{'text-anchor': 'middle'}) for k, t in enumerate(('0', '0.25', '0.5', '0.75', '1'))]
    words.append(s.label("Evolution (the author's number from 0 to 1)", PLOT_X + PLOT_W / 2, bottom + 32, SMALL, **{'text-anchor': 'middle'}))
    out.append(s.item('view', (PLOT_X - 20, bottom + 4, PLOT_W + 40, 34.0), words))
    side = [s.label('Height', LEFT, BAND_TOP + 16, SMALL, **{'font-weight': 700})]
    side += [s.label(t, PLOT_X - 8, area + 4 + AREA_H / 2 * k, SMALL, **{'text-anchor': 'end'}) for k, t in enumerate(('1', '0.5', '0'))]
    out.append(s.item('view', (LEFT, BAND_TOP, PLOT_X - 4 - LEFT, area + AREA_H + 8 - BAND_TOP), side))
    return out


def _component(e: Mapping[str, Any], x: float, y: float, outline: str) -> dict[str, Any]:
    """A circle with its title above its level, on the right or, where that would pass the plot, on the left."""
    lines = s.wrap(e['name'], LABEL_WRAP, CELL)
    width = max(c.whole(line, CELL) for line in lines)
    right = x + LABEL_GAP + width <= PLOT_X + PLOT_W
    top = y - RADIUS - CELL_LINE * len(lines)
    prims = [s.oval(x - RADIUS, y - RADIUS, 2 * RADIUS, 2 * RADIUS, '#ffffff', outline, 1.5)]
    prims += [s.label(line, x + LABEL_GAP if right else x - LABEL_GAP, top + CELL - 2 + CELL_LINE * j, CELL, **{'text-anchor': 'start' if right else 'end'})
              for j, line in enumerate(lines)]
    left = x - RADIUS if right else x - LABEL_GAP - width
    return s.item(e['key'], (left, top, RADIUS + LABEL_GAP + width, y + RADIUS - top), prims)


def _movement(m: Mapping[str, Any], at: c.Point, colour: str) -> dict[str, Any]:
    (x, y), tx = at, _across(m['target'])
    d = 1 if tx > x else -1
    prims = [s.line((x + RADIUS * d, y), (tx - 2 * d, y), colour, 1.5, '4 3')] if abs(tx - x) > RADIUS else []
    prims.append(c.arrow_head((tx, y), (float(d), 0.0), 8.0, -4.0 * d, colour))
    return s.item(m['key'], (min(x, tx) - 1, y - 5, abs(tx - x) + 2, 10.0), prims, 'relations')


def _table(result: Mapping[str, Any], top: float) -> tuple[list[dict[str, Any]], float]:
    out = [s.item('view', (LEFT, top, c.whole('Elements', 15) + 4, 18.0), [s.label('Elements', LEFT, top + 14, 15, **{'font-weight': 700})])]
    y = start = top + 26
    elements = [*result['needs'], *result['components']]
    if not elements:
        text = 'no needs or components'
        out.append(s.item('view', (LEFT, y, c.whole(text, TITLE) + 4, 18.0), [s.label(text, LEFT, y + 14, TITLE, opacity=0.75)]))
        return out, y + 24
    prims: list[dict[str, Any]] = []
    rows = [[name for name, _w in COLUMNS]]
    rows += [[e['name'], e['kind'].capitalize(), e['evolution_text'], e.get('height_text', 'top'), '' if e['move'] is None else 'to ' + number_text(e['move'])]
             for e in elements]
    for n, row in enumerate(rows):
        size = CELL if n else SMALL
        cells = [s.wrap(text, width - 12, size) for text, (_name, width) in zip(row, COLUMNS)]
        height = max(28.0, 12 + CELL_LINE * max(len(lines) for lines in cells)) if n else 28.0
        x = LEFT
        for k, (lines, (_name, width)) in enumerate(zip(cells, COLUMNS)):
            prims.append(s.rounded(x, y, width, height, '#ffffff' if n else c.PALE, c.RULE, 4, 1))
            extra = {'font-weight': 600 if n else 700} if k == 0 or not n else {}
            prims += [s.label(line, x + 6, y + (17 if n else 14 + SMALL / 3) + CELL_LINE * j, size, **extra) for j, line in enumerate(lines) if line]
            x += width
        y += height
    out.append(s.item('view', (LEFT, start, WIDE, y - start), prims))
    return out, y


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    setting = lambda record, names: {n: s.metadata(record, 'x_wardley').get(n) for n in names}
    links_in = []
    for r in relations:
        if r.role == 'assoc':
            a, z = c.ends_of(r)
            links_in.append({'key': r.id, 'from': a, 'to': z, **setting(r, ('kind', 'target', 'note'))})
    result = analyse([{'key': e.id, 'title': c.written_title(e), 'members': member_ids(e), **setting(e, ('kind', 'evolution', 'visibility', 'note'))}
                      for e in elements
                      if e.role == 'object'], links_in)
    c.report(result['issues'], view, diagnostics)
    if not elements:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    need_fill, line_colour, outline = ('#0a243c', '#cbd5e1', '#e2e8f0') if theme is not None and theme.dark else ('#c8e0f2', STROKE, INK)
    text = caption(result)
    content = [c.caption_strip(text, LEFT, TOP)]
    titles = {e['key']: s.wrap(e['name'], NEED_WRAP, CELL) for e in result['needs']}
    heights = {key: max(28.0, 12 + CELL_LINE * len(lines)) for key, lines in titles.items()}
    placed = [e for e in result['needs'] if e['evolution'] is not None]
    area = PLOT_TOP + 20 + max([28.0, *heights.values()])
    bottom = area + AREA_H + 24
    content += _scales(area, bottom)
    y = bottom + 48
    lines = [line for sentence in RULE_LINES for line in s.wrap(sentence, WIDE, SMALL)]
    content.append(s.item('view', (LEFT, y, WIDE, SMALL_LINE * len(lines)), [s.label(line, LEFT, y + SMALL + SMALL_LINE * j, SMALL)
                                                                             for j, line in enumerate(lines)]))
    y += SMALL_LINE * len(lines) + GAP
    need_y = PLOT_TOP + 10
    at = {e['key']: (min(max(_across(e['evolution']), PLOT_X + NEED_W / 2), PLOT_X + PLOT_W - NEED_W / 2), need_y) for e in placed}
    circles = [e for e in result['components'] if e['evolution'] is not None]
    at.update({e['key']: (_across(e['evolution']), area + ((1000 - e['height']) * int(AREA_H) + 500) // 1000) for e in circles})
    for d in result['dependencies']:
        a, z = d['from']['key'], d['to']['key']
        if a not in at or z not in at:
            continue
        start, end = (at[a][0], need_y + heights[a]) if a in heights else at[a], at[z]
        u = c.unit(start, end)
        if a not in heights:
            start = (c.half_up(start[0] + RADIUS * u[0]), c.half_up(start[1] + RADIUS * u[1]))
        end = (c.half_up(end[0] - RADIUS * u[0]), c.half_up(end[1] - RADIUS * u[1]))
        x0, y0, w, h = c.extent([start, end])
        content.append(s.item(d['key'], (x0 - 1, y0 - 1, w + 2, h + 2), [s.line(start, end, line_colour, 1.5, *(['4 3'] if d['loop'] else []))], 'relations'))
    for e in placed:
        x, height = at[e['key']][0], heights[e['key']]
        content.append(s.item(e['key'], (x - NEED_W / 2, need_y, NEED_W, height), [
            s.rounded(x - NEED_W / 2, need_y, NEED_W, height, need_fill, STROKE, 8, 1.5),
            *(s.label(line, x, need_y + 6 + CELL + CELL_LINE * j, CELL, **{'text-anchor': 'middle', 'font-weight': 600})
              for j, line in enumerate(titles[e['key']]))]))
    content += [_component(e, *at[e['key']], outline) for e in circles]
    content += [_movement(m, at[m['of']['key']], line_colour) for m in result['movements'] if m['of']['evolution'] not in (None, m['target'])]
    table, y = _table(result, y)
    content += table
    for title, entries in lists(result):
        content.append(c.sheet_list(title, entries, LEFT, y + GAP, WIDE))
        y = content[-1]['bounds']['y'] + content[-1]['bounds']['height']
    return content + c.moved_notes(view, elements, LEFT + WIDE + 24, TOP), None
