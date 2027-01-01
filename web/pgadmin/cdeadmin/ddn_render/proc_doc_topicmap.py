##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Topic maps, ``doc.topicmap@1`` (``rendering-topicmap.md``, the rules in ``TOPICMAP-RULES.md``).

The composed outline of one root map: topics written once, maps that include topics and other maps in an order the author gave, and the cross-references of a
topic as chips; then the cycles, the order in each map, the reuse of the topics and the lists. Nothing is published or converted, and a cross-reference is text
that is never followed."""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CELL, DASH, GREY, LEFT, PALE, RULE, TOP, WHITE, rows, whole
from .proc_support import clean_text, widest_word, wrap_text

MAX_MAPS, MAX_TOPICS, MAX_LEVELS, MAX_ORDER = 30, 120, 6, 9999
INDENT, ROW_GAP = 24.0, 4.0
ID_WORD = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,39}')
NO_LINK = 'link text not written'
COMPUTED = ('How this was computed: the outline follows the includes of the root map in the order of their order numbers, equal numbers in the order written. '
            'A topic is shown in full where '
            'it is first reached and later as a reuse line. "Also in n maps" counts the other maps that include it. Every number is a count.')


def read(elements: Sequence[parse.Record], relations: Sequence[parse.Record], issues: c.Issues) -> dict[str, Any]:
    """The maps, the topics, the includes and the cross-references that count, and the lines of what does not."""
    found: dict[str, list[dict[str, Any]]] = {'map': [], 'topic': []}
    items: dict[str, dict[str, Any]] = {}
    beyond: set[str] = set()
    other: list[str] = []
    ids: dict[str, str] = {}
    titles: dict[str, set[str]] = {'map': set(), 'topic': set()}
    numbers = {'map': 0, 'topic': 0}
    for key in c.parents(elements):
        issues.error('OUTSIDE', 'This element is written inside another element', key)
    for e in elements:
        if e.role not in ('container', 'object'):
            continue
        x = s.metadata(e, 'x_topicmap')
        what, limit = ('map', MAX_MAPS) if e.role == 'container' else ('topic', MAX_TOPICS)
        kind, title, ident = clean_text(x.get('kind')), c.own_title(e), c.written(x.get('id'))
        item = {'key': e.id, 'what': what, 'title': title, 'body': clean_text(x.get('body')), 'note': clean_text(x.get('note')), 'id_text': ident,
                'id': ident if ID_WORD.fullmatch(ident) else '', 'includes': [], 'xrefs': [], 'used': [], 'row': None}
        said = ['%s %s' % (name, item[f]) for name, f in (('id', 'id_text'), ('body', 'body'), ('note', 'note')) if item[f]]
        if kind not in ('', what):
            issues.error('KIND', 'The kind "%s" is not %s%s' % (kind, what, '' if what == 'map' else ': the element is not counted'), e.id)
            if what == 'topic':
                other.append('%s: not a topic, not counted' % ', '.join([title or 'Untitled', *said, 'kind ' + kind]))
                continue
        numbers[what] += 1
        item['name'] = title or '%s %d' % (what.capitalize(), numbers[what])
        if numbers[what] > limit:
            beyond.add(e.id)
            items[e.id] = item
            other.append('%s: beyond the limit of %d %ss, not read' % (', '.join([item['name'], *said]), limit, what))
            continue
        items[e.id] = item
        found[what].append(item)
        _check(item, ids, titles[what], issues)
    for what, limit in (('map', MAX_MAPS), ('topic', MAX_TOPICS)):
        if numbers[what] > limit:
            issues.warning('LIMIT', 'More than %d %ss are written: the first %d are read' % (limit, what, limit))
        if not found[what]:
            issues.warning('EMPTY', 'No %s is written' % what)
    out = {'maps': found['map'], 'topics': found['topic'], 'ids': ids, 'items': items, **_connectors(relations, items, beyond, issues)}
    out['lost'] = other + out['lost']
    for m in found['map']:
        if not m['includes']:
            issues.warning('EMPTY', 'The map "%s" includes nothing' % m['name'], m['key'])
        m['includes'].sort(key=lambda i: (i['order'] is None, i['order'] or 0))             # a stable sort: equal numbers stay in the order written
        for include in m['includes']:
            include['to']['used'].append(m)
        for a, b in zip(m['includes'], m['includes'][1:]):
            if a['order'] is not None and a['order'] == b['order']:
                issues.warning('ORDER', 'Two includes of the map "%s" have the order %d: the order written decides' % (m['name'], a['order']), b['key'])
    for t in found['topic']:
        if not t['used']:
            issues.warning('UNUSED', 'No map includes the topic "%s"' % t['name'], t['key'])
    return out


def _check(item: Mapping[str, Any], ids: dict[str, str], titles: set[str], issues: c.Issues) -> None:
    key, what = item['key'], item['what']
    if not item['title']:
        issues.missing('TITLE', 'The %s has no title' % what, key)
    elif c.fold(item['title']) in titles:
        issues.warning('DUPLICATE', 'Two %ss have the title "%s"' % (what, item['title']), key)
    titles.add(c.fold(item['title']))
    if not item['id_text']:
        issues.missing('ID', 'The %s has no id' % what, key)
    elif not item['id']:
        issues.error('ID', 'The id "%s" is not one word of at most 40 letters, digits, points, hyphens and underscores' % item['id_text'], key)
    elif ids.setdefault(item['id'].lower(), key) != key:
        issues.error('ID', 'Two elements have the id "%s"' % item['id'], key)
    if what == 'topic' and not item['body']:
        issues.missing('BODY', 'The topic has no body', key)


def _connectors(relations: Sequence[parse.Record], items: Mapping[str, dict[str, Any]], beyond: set[str], issues: c.Issues) -> dict[str, Any]:
    includes: list[dict[str, Any]] = []
    xrefs: list[dict[str, Any]] = []
    lost: list[str] = []
    unread: list[str] = []
    pairs: set[tuple[str, str]] = set()
    same_xref: set[tuple[str, str, str]] = set()
    for r in relations:
        if r.role != 'assoc' or len(r.endpoints) < 2:
            continue
        x = s.metadata(r, 'x_topicmap')
        kind, order, link, note = clean_text(x.get('kind')), c.written(x.get('order')), clean_text(x.get('link')), clean_text(x.get('note'))
        a, z = items.get(r.endpoints[0]), items.get(r.endpoints[1])
        edge = {'key': r.id, 'from': a, 'to': z, 'order': c.whole_number(x.get('order'), MAX_ORDER, zeros=True), 'order_text': order, 'link': link,
                'note': note}
        names = tuple(i['name'] if i else 'an element that is not a map or a topic' for i in (a, z))
        why = ''
        if not kind:
            why = 'no kind, not counted'
            issues.missing('KIND', 'The connector from %s to %s has no kind (include or xref): it is not counted' % names, r.id)
        elif kind not in ('include', 'xref'):
            why = 'not an include or a cross-reference, not counted'
            issues.error('KIND', 'The kind "%s" of a connector is not include or xref: it is not counted' % kind, r.id)
        elif beyond.intersection(r.endpoints[:2]):
            why = 'an end is beyond the limit, not read'                                    # the limit itself is the diagnostic
        elif kind == 'include':
            if a is None or z is None or a['what'] != 'map':
                why = 'not from a map to a topic or a map, not counted'
                issues.error('INCLUDE', 'The include from %s to %s does not go from a map to a topic or a map: it is not counted' % names, r.id)
            elif (a['key'], z['key']) in pairs:
                why = 'written twice, the first is used'
                issues.warning('DUPLICATE', 'The map %s includes %s twice: the first is used' % names, r.id)
            else:
                pairs.add((a['key'], z['key']))
                includes.append(edge)
                a['includes'].append(edge)
                _include(edge, unread, issues)
        elif a is None or z is None or a['what'] != 'topic' or z['what'] != 'topic':
            why = 'not from a topic to a topic, not counted'
            issues.error('XREF', 'The cross-reference from %s to %s does not go from a topic to another topic: it is not counted' % names, r.id)
        elif a is z:
            why = 'from a topic to itself, not counted'
            issues.error('XREF', 'The cross-reference from %s to %s goes from a topic to itself: it is not counted' % names, r.id)
        else:
            xrefs.append(edge)
            a['xrefs'].append(edge)
            if (a['key'], z['key'], link) in same_xref:
                issues.warning('DUPLICATE', 'The cross-reference from %s to %s is written twice' % names, r.id)
            same_xref.add((a['key'], z['key'], link))
            if not link:
                issues.missing('XREF', 'The cross-reference from %s to %s has no link text' % names, r.id)
            if order:
                issues.warning('XREF', 'An order is written on a cross-reference: it is not read', r.id)
                unread.append('Cross-reference from %s to %s: order %s, read only on an include' % (*names, order))
        if why:
            said = ['%s %s' % (name, value) for name, value in (('kind', kind), ('order', order), ('link text', link), ('note', note)) if value]
            lost.append('%s: %s' % (', '.join(['Connector from %s to %s' % names, *said]), why))
    return {'includes': includes, 'xrefs': xrefs, 'lost': lost + unread}


def _include(edge: Mapping[str, Any], unread: list[str], issues: c.Issues) -> None:
    what = 'The include of "%s" in "%s"' % (edge['to']['name'], edge['from']['name'])
    if not edge['order_text']:
        issues.missing('ORDER', what + ' has no order', edge['key'])
    elif edge['order'] is None:
        issues.error('ORDER', '%s has the order "%s", which is not a whole number from 1 to %d' % (what, edge['order_text'], MAX_ORDER), edge['key'])
    if edge['link']:
        issues.warning('INCLUDE', what + ' has a link text: it is not read', edge['key'])
        unread.append('Include of %s in %s: link text %s, read only on a cross-reference' % (edge['to']['name'], edge['from']['name'], edge['link']))


def choose_root(found: Mapping[str, Any], wanted: Any, issues: c.Issues) -> dict[str, Any] | None:
    """The map the option names, else the first map that no other map includes, else the first map."""
    maps = found['maps']
    word = c.written(wanted)
    if word:
        named = found['items'].get(found['ids'].get(word.lower(), ''))
        if named is not None and named['what'] == 'map':
            return named
        issues.error('ROOT', 'The root "%s" is the id of no map: the default root is used' % word)
    elif wanted is not None and wanted != '':
        issues.error('ROOT', 'The option root is not the id word of a map: the default root is used')
    return next((m for m in maps if all(u is m for u in m['used'])), maps[0] if maps else None)


def outline(root: dict[str, Any], issues: c.Issues) -> list[dict[str, Any]]:
    """The rows, depth first: an item in full where it is first reached, then a line for a reuse, a cycle or the limit of the levels."""
    out: list[dict[str, Any]] = [{'kind': 'full', 'item': root, 'number': '', 'level': 0}]
    root['row'] = ''

    def follow(parent: dict[str, Any], number: str, level: int, path: tuple[str, ...]) -> None:
        if level == MAX_LEVELS:
            if parent['includes']:
                issues.warning('LIMIT', 'The map "%s" is not expanded: the outline has at most %d levels' % (parent['name'], MAX_LEVELS), parent['key'])
                out.append({'kind': 'limit', 'level': level + 1,
                            'text': '%s is not expanded: the outline has at most %d levels' % (parent['name'], MAX_LEVELS)})
            return
        for k, include in enumerate(parent['includes'], 1):
            item, own = include['to'], '%s.%d' % (number, k) if number else str(k)
            if item['key'] in path:
                out.append({'kind': 'cycle', 'level': level + 1,
                            'text': '%s %s: a cycle, this map is already above on this path and is not followed' % (own, item['name'])})
            elif item['row'] is not None:
                out.append({'kind': 'reuse', 'level': level + 1, 'text': '%s %s: reused, shown at %s' % (own, item['name'], item['row'])})
            else:
                item['row'] = own
                out.append({'kind': 'full', 'item': item, 'number': own, 'level': level + 1})
                if item['what'] == 'map':
                    follow(item, own, level + 1, (*path, item['key']))

    follow(root, '', 0, (root['key'],))
    return out


def cycles(root: dict[str, Any], maps: Sequence[dict[str, Any]], issues: c.Issues) -> list[str]:
    """Every include that closes a cycle, found with no limit of the levels: the root first, then every map, each map once."""
    out: list[str] = []
    done: set[str] = set()

    def visit(item: dict[str, Any], path: list[dict[str, Any]]) -> None:
        done.add(item['key'])
        path.append(item)
        for include in item['includes']:
            target = include['to']
            if target['what'] != 'map':
                continue
            at = next((i for i, p in enumerate(path) if p is target), None)
            if at is not None:
                out.append(' includes '.join(p['name'] for p in [*path[at:], target]))
                issues.error('CYCLE', 'A map includes itself through other maps: ' + out[-1], include['key'])
            elif target['key'] not in done:
                visit(target, path)
        path.pop()

    for m in [root, *maps]:
        if m['key'] not in done:
            visit(m, [])
    return out


def _chip(xref: Mapping[str, Any]) -> str:
    at = xref['to']['row']
    return '%s: %s (%s)' % (xref['link'] or NO_LINK, xref['to']['name'], 'at ' + at if at else 'not in this map')


def _title(row: Mapping[str, Any]) -> str:
    return c.joined([row['number'], row['item']['name']], ' ')


def _need(row: Mapping[str, Any]) -> float:
    """The width a row asks for."""
    indent = INDENT * row['level']
    if row['kind'] != 'full':
        return indent + 16 + widest_word(row['text'], 12)
    item = row['item']
    need = [16 + widest_word(_title(row), 13) + (whole(item['id'], 11) + 8 if item['id'] else 0),
            16 + widest_word(item['body'], 12) if item['what'] == 'topic' else 0]
    return indent + max([*need, *(44 + widest_word(_chip(x), 11) for x in item['xrefs'])])


def _row(page: c.Page, row: Mapping[str, Any], y: float, wide: float) -> float:
    """One row of the outline; gives its height."""
    x, width = LEFT + INDENT * row['level'], wide - INDENT * row['level']
    if row['kind'] != 'full':
        lines = wrap_text(row['text'], width - 16, 12)
        height = 12.0 + 15 * len(lines)
        look = (page.shade('#fee2e2', '#4a1d1d'), '#dc2626', 6, 1) if row['kind'] == 'cycle' else (PALE, GREY, 6, 1, DASH)
        page.add(x, y, width, height, [s.rounded(x, y, width, height, *look), *rows(lines, x + 8, y + 18, 15, 12)])
        return height
    item = row['item']
    title = wrap_text(_title(row), width - 16 - (whole(item['id'], 11) + 8 if item['id'] else 0), 13)
    prims = rows(title, x + 8, y + 21, 16, 13, **BOLD)
    if item['id']:
        prims.append(s.label(item['id'], x + width - 8, y + 21, 11, **{'text-anchor': 'end'}))
    at = y + 8 + 16 * len(title)
    if item['what'] == 'topic' and item['body']:
        lines = wrap_text(item['body'], width - 16, 12)
        prims += rows(lines, x + 8, at + 14, 15, 12)
        at += 2 + 15 * len(lines)
    others = len(item['used']) - 1
    if others > 0:
        prims.append(s.label('also in ' + c.plural(others, 'map'), x + 8, at + 13, 11))
        at += 16
    for xref in item['xrefs']:
        text, room = _chip(xref), width - 32
        lines = wrap_text(text, room - 12, 11)
        high = 8 + 14 * len(lines)
        prims += [s.rounded(x + 24, at + 4, room if len(lines) > 1 else whole(text, 11) + 12, high, page.shade('#dbeafe', '#1e3a5f'), '#3b82f6', 9, 1),
                  *rows(lines, x + 30, at + 19, 14, 11)]
        at += 4 + high
    height = at + 8 - y
    page.add(x, y, width, height, [s.rounded(x, y, width, height, CELL if item['what'] == 'map' else WHITE, RULE, 6, 1), *prims])
    return height


def _tables(found: Mapping[str, Any]) -> tuple[c.Table, c.Table]:
    order: list[tuple[str, ...]] = []
    for m in found['maps']:
        for k, i in enumerate(m['includes']):
            number = str(i['order']) if i['order'] is not None else 'not read: ' + i['order_text'] if i['order_text'] else 'not written'
            order.append(('' if k else m['name'], number, i['to']['name'], i['to']['what']))
        if not m['includes']:
            order.append((m['name'], '', '', ''))
    reuse = [(t['name'], t['id'] or ('not read: ' + t['id_text'] if t['id_text'] else 'not written'), str(len(t['used'])),
              ', '.join(m['name'] for m in t['used'])) for t in found['topics']]
    return c.Table('Order in each map', ('Map', 'Order', 'Included', 'Kind'), order), c.Table('Reuse of topics', ('Topic', 'Id', 'Maps', 'Used in'), reuse)


def _outside(found: Mapping[str, Any]) -> list[str]:
    """Every map and topic the outline does not show, with everything it says."""
    def head(what: str, item: Mapping[str, Any]) -> str:
        return '%s %s%s:' % (what, item['name'], ' (%s)' % item['id'] if item['id'] else '')

    out = [head('Map', m) + ' not reached from the root.' for m in found['maps'] if m['row'] is None]
    for t in found['topics']:
        if t['row'] is None:
            links = '; '.join('%s to %s' % (x['link'] or NO_LINK, x['to']['name']) for x in t['xrefs'])
            out.append(c.joined([head('Topic', t), t['body'], 'Cross-references: %s.' % links if links else '',
                                 'Not reached from the root.' if t['used'] else 'Not included by any map.'], ' '))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    if not elements:
        return None
    issues = c.Issues('TOPICMAP', diagnostics, view)
    found = read(elements, relations, issues)
    maps, topics = found['maps'], found['topics']
    root = choose_root(found, s.options(view).get('root'), issues)
    lines = outline(root, issues) if root else []
    for topic in topics:
        for xref in topic['xrefs']:
            if topic['row'] is not None and xref['to']['row'] is None:
                issues.warning('TARGET', 'The target "%s" of a cross-reference of "%s" is not in this map' % (xref['to']['name'], topic['name']), xref['key'])
    notes = ['%s: %s' % (i['name'], i['note']) for i in (*maps, *topics) if i['note']]
    notes += ['Include of %s in %s: %s' % (i['to']['name'], i['from']['name'], i['note']) for i in found['includes'] if i['note']]
    notes += ['Cross-reference from %s to %s: %s' % (x['from']['name'], x['to']['name'], x['note']) for x in found['xrefs'] if x['note']]
    before = [('Cycles', cycles(root, maps, issues) if root else [])]
    after = [('Not in this outline', _outside(found)), ('Notes', notes), ('Not counted', found['lost'])]
    tables = _tables(found)
    page = c.Page(view)
    caption_w = page.caption(', '.join((c.plural(len(topics), 'topic'), c.plural(len(maps), 'map'), c.plural(len(found['includes']), 'include'),
                                        c.plural(len(found['xrefs']), 'cross-reference'))))
    heading = 'Outline of ' + root['name'] if root else ''
    lists = [n for name, entries in (*before, *after) if entries for n in (whole(name, 15), *(24 + widest_word(e, 11) for e in entries))]
    wide = max([720.0, caption_w, whole(heading, 15) if root else 0.0, *(t.width for t in tables), *(_need(r) for r in lines), *lists])
    end = TOP + 28
    if root:
        y = end + c.GAP
        page.add(LEFT, y, whole(heading, 15), 19.0, [s.label(heading, LEFT, y + 15, 15, **BOLD)])
        y += 21
        said = wrap_text(COMPUTED, wide, 11)
        page.add(LEFT, y, wide, 14.0 * len(said), rows(said, LEFT, y + 11, 14, 11))
        y += 14 * len(said) + 8
        for row in lines:
            end = y + _row(page, row, y, wide)
            y = end + ROW_GAP
    end = page.lists(before, end, wide)
    for table in tables:
        end = page.table(table, end)
    page.lists(after, end, wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
