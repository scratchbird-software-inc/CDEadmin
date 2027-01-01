##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Tutorials, ``doc.tutorial@1`` (``rendering-tutorial.md``, the rules in ``TUTORIAL-RULES.md``).

One tutorial as a page of authored text: a header, a caption, a card for each step in the order of the order numbers, the steps at a glance, a check of the
order numbers and two lists. Examples are shown and never run, and a diagram reference is text in a chip that is never opened or checked."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CENTRE, DASH, LEFT, RULE, SLATE, TOP, WHITE, rows, whole, widest
from .proc_support import clean_text, widest_word, wrap_text

MAX_STEPS, MAX_ORDER, MAX_TEXT, MAX_DIAGRAM = 40, 999, 600, 120
COLUMN, ARROW_H = 56.0, 14.0
SKY, SKY_LINE = '#e0f2fe', '#0284c7'
TEXTS = ('action', 'state', 'outcome', 'note')
PARTS = ('order', 'action', 'state', 'diagram', 'outcome', 'note')
COMPUTED = ('Counts of what is written: the steps are the objects inside the tutorial; a step has a diagram when its diagram text is one line of at most 120 '
            'characters, and no outcome '
            'when its outcome text is not written.',
            'The cards stand in the order of their order numbers; a step with no readable number follows them, in the order written. Examples are shown, '
            'never run: nothing here is run, '
            'graded or tracked, and a diagram is only text, never opened.')


def _step(e: parse.Record) -> dict[str, Any]:
    x = s.metadata(e, 'x_tutorial')
    diagram = clean_text(x.get('diagram'))
    return {'key': e.id, 'title': c.own_title(e), 'kind': clean_text(x.get('kind')), **{f: clean_text(x.get(f)) for f in TEXTS}, 'diagram': diagram,
            'diagram_read': 0 < len(diagram) <= MAX_DIAGRAM and all(ch.isprintable() for ch in diagram), 'order': c.written(x.get('order')),
            'number': c.whole_number(x.get('order'), MAX_ORDER)}


def _long(item: Mapping[str, Any], fields: Sequence[str], issues: c.Issues) -> None:
    for field in fields:
        if len(item[field]) > MAX_TEXT:
            issues.error('LIMIT', 'The %s text has more than %d characters' % (field, MAX_TEXT), item['key'])


def read(elements: Sequence[parse.Record], issues: c.Issues) -> dict[str, Any]:
    """The tutorial, its steps in the order of the cards, and the lines of what is not counted."""
    held, nested = c.parents(elements, 'container'), c.parents(elements, 'object')
    containers = [e for e in elements if e.role == 'container']
    chosen = next((e for e in containers if e.id not in held), containers[0] if containers else None)
    lost: list[str] = []
    tutorial: dict[str, Any] | None = None
    for e in containers:
        x = s.metadata(e, 'x_tutorial')
        item = {'key': e.id, 'title': c.own_title(e), 'audience': clean_text(x.get('audience')), 'note': clean_text(x.get('note'))}
        kind = clean_text(x.get('kind'))
        if kind not in ('', 'tutorial'):
            issues.error('KIND', 'The kind "%s" of a container is not tutorial' % kind, e.id)
        if e is not chosen:
            issues.error('OUTSIDE', 'A tutorial is written inside another tutorial: it is not drawn' if e.id in held
                         else 'A second tutorial is written: one tutorial is drawn in a view', e.id)
            lost.append('%s: a second tutorial, not drawn' % ', '.join([item['title'] or 'Untitled tutorial',
                                                                        *('%s %s' % (f, item[f]) for f in ('audience', 'note') if item[f])]))
            continue
        tutorial = item
        if not item['title']:
            issues.missing('TUTORIAL', 'The tutorial has no title', e.id)
        if not item['audience']:
            issues.missing('TUTORIAL', 'The tutorial has no audience line', e.id)
        _long(item, ('audience', 'note'), issues)
    steps: list[dict[str, Any]] = []
    titles: set[str] = set()
    for e in elements:
        if e.role != 'object':
            continue
        item = _step(e)
        holder = held.get(e.id)
        name = item['title'] or 'Untitled step'
        if e.id in nested:
            issues.error('OUTSIDE', 'This object is written inside a step', e.id)
        if holder is None or chosen is None or holder.id != chosen.id:
            if e.id not in nested:
                issues.error('OUTSIDE', 'This step is not written inside the tutorial that is drawn: it is not counted', e.id)
            kind = ['kind ' + item['kind']] if item['kind'] not in ('', 'step') else []
            said = ', '.join([name, *kind, *('%s %s' % (f, item[f]) for f in PARTS if item[f])])
            lost.append('%s: %s, not counted' % (said, 'not inside a tutorial' if holder is None else 'in a tutorial that is not drawn'))
            continue
        if item['kind'] not in ('', 'step'):
            issues.error('KIND', 'The kind "%s" is not step: the element is not counted' % item['kind'], e.id)
            lost.append('%s, kind %s: not a step, not counted' % (name, item['kind']))      # the chapter's line, which leaves out the other parts
            continue
        steps.append(item)
        same = c.fold(item['title'])
        if same and same in titles:
            issues.warning('DUPLICATE', 'Two steps have the title "%s"' % item['title'], e.id)
        titles.add(same)
        item['name'] = item['title'] or 'Step %d' % len(steps)
        _check(item, issues)
    if tutorial is None:
        issues.warning('EMPTY', 'No tutorial is written')
    elif not steps:
        issues.warning('EMPTY', 'The tutorial has no step', tutorial['key'])
    if len(steps) > MAX_STEPS:
        issues.error('LIMIT', 'The tutorial has more than %d steps' % MAX_STEPS, tutorial['key'] if tutorial else None)
    steps.sort(key=lambda i: (i['number'] is None, i['number'] or 0))                       # a stable sort: equal numbers stay in the order written
    return {'tutorial': tutorial, 'steps': steps, 'lost': lost, 'check': _orders(steps, tutorial, issues)}


def _check(item: Mapping[str, Any], issues: c.Issues) -> None:
    key = item['key']
    if not item['title']:
        issues.missing('STEP', 'The step has no title', key)
    if not item['action']:
        issues.missing('STEP', 'The step has no action text', key)
    if not item['order']:
        issues.missing('ORDER', 'The step has no order', key)
    elif item['number'] is None:
        issues.error('ORDER', 'The order "%s" is not a whole number from 1 to %d' % (item['order'], MAX_ORDER), key)
    if not item['outcome']:
        issues.missing('OUTCOME', 'The step has no outcome text', key)
    if item['diagram'] and not item['diagram_read']:
        issues.error('DIAGRAM', 'The diagram reference is not one line of 1 to %d characters' % MAX_DIAGRAM, key)
    _long(item, TEXTS, issues)


def _orders(steps: Sequence[Mapping[str, Any]], tutorial: Mapping[str, Any] | None, issues: c.Issues) -> list[str]:
    """The order check: the numbers written, each repeat and each gap."""
    if tutorial is None:
        return []
    by_number = c.groups([i for i in steps if i['number'] is not None], lambda i: i['number'])
    out = ['Orders written: ' + (', '.join(str(i['number']) for i in steps if i['number'] is not None) or 'none')]
    for number, same in by_number.items():
        if len(same) > 1:
            out.append('order %d %s' % (number, 'twice' if len(same) == 2 else '%d times' % len(same)))
            for item in same:
                issues.error('ORDER', 'The order %d is written by %d steps' % (number, len(same)), item['key'])
    numbers = list(by_number)
    for a, b in zip(numbers, numbers[1:]):
        if b > a + 1:
            out.append('gap after %d' % a)
            issues.warning('ORDER', 'There is a gap in the order numbers after %d' % a, tutorial['key'])
    return out if len(out) > 1 or not numbers else [*out, 'No order repeated, no gap']


def _unread(item: Mapping[str, Any]) -> str:
    return 'order not read: ' + item['order'] if item['order'] and item['number'] is None else ''


def _header(page: c.Page, tutorial: Mapping[str, Any], width: float) -> float:
    title, audience, note = (wrap_text(t, width, size) for t, size in _head_texts(tutorial))
    y = TOP + 24 * len(title) + 4
    prims = [*rows(title, LEFT, TOP + 18, 24, 18, **BOLD), *rows(audience, LEFT, y + 12, 15, 12)]
    y += 15 * len(audience)
    if note:
        prims += rows(note, LEFT, y + 15, 14, 11)
        y += 4 + 14 * len(note)
    page.add(LEFT, TOP, width, y - TOP, prims)
    return y


def _head_texts(tutorial: Mapping[str, Any]) -> tuple[tuple[str, int], ...]:
    return ((tutorial['title'] or 'Untitled tutorial', 18), ('For: ' + (tutorial['audience'] or 'not written'), 12),
            ('Note: ' + tutorial['note'] if tutorial['note'] else '', 11))


def _card(item: Mapping[str, Any], y: float, width: float) -> tuple[float, list[c.Prim]]:
    """A step: the badge and, in the text column, the title and the blocks under it."""
    x, room = LEFT + COLUMN, width - COLUMN - 12
    title = wrap_text(item['name'], room, 14)
    at = y + 10
    prims = [s.rounded(LEFT + 12, at, 32, 32, SKY, SKY_LINE, 16, 1.5),
             s.label(str(item['number']) if item['number'] else '?', LEFT + 28, at + 21, 14, **BOLD, **CENTRE),
             *rows(title, x, at + 14, 18, 14, **BOLD)]
    at += 18 * len(title) + 4
    for name, text in (('Do', item['action'] or 'not written'), ('Example state', item['state']), ('Order', _unread(item)), ('Diagram', item['diagram']),
                       ('You should see', item['outcome'] or 'no outcome'), ('Note', item['note'])):
        if not text:
            continue
        prims.append(s.label(name, x, at + 11, 11, **BOLD))
        at += 14
        if name == 'Diagram':
            lines = wrap_text(text, room - 16, 11)
            high = 10 + 14 * len(lines)
            prims += [s.rounded(x, at, max(whole(ln, 11) for ln in lines) + 16, high, SKY, SKY_LINE, 10, 1, None if item['diagram_read'] else DASH),
                      *rows(lines, x + 8, at + 16, 14, 11)]
        elif name == 'You should see':
            lines = wrap_text(text, room - 12, 12)
            high = 12 + 15 * len(lines)
            look = ('#f0fdf4', '#86efac', 4, 1) if item['outcome'] else (WHITE, '#b45309', 4, 1, DASH)
            prims += [s.rounded(x, at, room, high, *look), *rows(lines, x + 6, at + 18, 15, 12)]
        else:
            lines = wrap_text(text, room, 12)
            high = 15 * len(lines)
            prims += rows(lines, x, at + 12, 15, 12)
        at += high + 6
    height = max(52.0, at - y)
    return height, [s.rounded(LEFT, y, width, height, WHITE, RULE, 8, 1), *prims]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    if not elements:
        return None
    found = read(elements, c.Issues('TUTORIAL', diagnostics, view))
    tutorial, steps = found['tutorial'], found['steps']
    words = [max(widest_word(i['name'], 14), widest([*(i[f] for f in TEXTS), _unread(i)], 12), widest_word(i['diagram'], 11)) for i in steps]
    heads = [widest_word(text, size) + 16 for text, size in _head_texts(tutorial)] if tutorial else []
    width = max([560.0, *(84 + w for w in words), *heads])
    page = c.Page(view)
    y = _header(page, tutorial, width) + 12 if tutorial else TOP
    caption = '%s, %d with a diagram, %d with no outcome' % (c.plural(len(steps), 'step'), sum(i['diagram_read'] for i in steps),
                                                             sum(not i['outcome'] for i in steps))
    caption_w = page.caption(caption, y)
    end = y + 28
    for k, item in enumerate(steps):
        y = end + (ARROW_H if k else c.GAP)
        if k:
            page.add(LEFT + 27, end, 2, ARROW_H, [s.line((LEFT + 28, end), (LEFT + 28, y), SLATE, 2)])
        height, prims = _card(item, y, width)
        page.add(LEFT, y, width, height, prims)
        end = y + height
    table = c.Table('Steps at a glance', ('Order', 'Step', 'Diagram', 'Outcome'),
                    [(str(i['number'] or '?'), i['name'], ('' if i['diagram_read'] else 'not read: ') + i['diagram'] if i['diagram'] else 'none',
                      'written' if i['outcome'] else 'no outcome')
                     for i in steps])
    end = page.table(table, end)
    wide = max(width, table.width, caption_w, 360.0)
    page.lists((('Order check', found['check']), ('How this was computed', COMPUTED if tutorial else ()), ('Not counted', found['lost'])), end, wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
