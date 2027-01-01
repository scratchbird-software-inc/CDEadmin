##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""How-to guidance, ``doc.howto@1`` (``rendering-doc-howto.md``, the rules in ``DOC-HOWTO-RULES.md``).

A goal banner, a checklist of prerequisites (the boxes are drawings, nothing can be ticked), the numbered steps of the procedure and the alternatives of a step
as side branches, then counts of what was written. Nothing is run, ticked or graded, and a runbook reference is text in a chip that is never resolved."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CENTRE, DASH, GREY, LEFT, PALE, RULE, SEMI, SLATE, TOP, WHITE, rows, whole, widest
from .proc_support import clean_text, widest_word, wrap_text

MAX_ORDER, MAX_ALT_STEPS = 99, 5
CIRCLE, CARD_IN, BRANCH_W, ROW_GAP, ARROW, HALF = 28.0, 40.0, 48.0, 24.0, 10.0, 4.0
NO_GOAL, NO_STEPS = 'no goal written', 'no steps written'
COUNTED = ('How this was counted: each number counts what is written here; a step has an alternative when an alternative names its number. Nothing is run, '
           'ticked or graded.')


def _item(e: parse.Record) -> dict[str, Any]:
    x = s.metadata(e, 'x_howto')
    return {'key': e.id, 'role': e.role, 'title': c.own_title(e), **{f: clean_text(x.get(f)) for f in ('kind', 'check', 'runbook', 'use_when', 'note')},
            'order_text': c.written(x.get('order')), 'order': c.whole_number(x.get('order'), MAX_ORDER), 'step_text': c.written(x.get('step')),
            'step': c.whole_number(x.get('step'), MAX_ORDER)}


def _said(step: Mapping[str, Any]) -> str:
    """Everything a step says, for the list of what is not drawn."""
    return c.joined([step['title'] or 'no action written', *('%s: %s' % (f, step[f]) for f in ('check', 'runbook', 'note') if step[f])], '; ')


def _ordered(steps: Sequence[dict[str, Any]], issues: c.Issues, lost: list[str], of: str = '') -> list[dict[str, Any]]:
    """One list of steps in ascending order; a step that cannot be numbered is left out."""
    used: dict[int, dict[str, Any]] = {}
    for step in steps:
        if step['order'] is None:
            why = 'order not read: ' + step['order_text'] if step['order_text'] else 'no order written'
            if step['order_text']:
                issues.error('STEP', 'The order "%s" is not a whole number from 1 to %d: the step is left out' % (step['order_text'], MAX_ORDER), step['key'])
            else:
                issues.missing('STEP', 'The step has no order: it is left out', step['key'])
        elif step['order'] in used:
            why = 'same order as an earlier step: %d' % step['order']
            issues.error('STEP', 'The order %d is already used in this list: the step is left out' % step['order'], step['key'])
        else:
            used[step['order']] = step
            if not step['title']:
                issues.missing('STEP', 'The step has no action', step['key'])
            continue
        lost.append('Step left out (%s)%s: %s' % (why, of, _said(step)))
    return [used[n] for n in sorted(used)]


def read(elements: Sequence[parse.Record], issues: c.Issues) -> dict[str, Any]:
    """The goal, the prerequisites, the steps and the alternatives that are drawn, and the lines of what is not."""
    held, nested = c.parents(elements, 'container'), c.parents(elements, 'object')
    by_key = {e.id: _item(e) for e in elements}
    holds = c.groups([by_key[k] for k in by_key if k in held], lambda i: held[i['key']].id)
    alternative = {k for k, i in by_key.items() if i['role'] == 'container' and i['kind'] == 'alternative'}
    goal: dict[str, Any] | None = None
    empty_goal = False
    prerequisites: list[dict[str, Any]] = []
    steps: list[dict[str, Any]] = []
    alternatives: list[dict[str, Any]] = []
    lost: list[str] = []
    for key, item in by_key.items():
        kind, title = item['kind'], item['title']
        if item['role'] == 'note':
            continue
        if item['role'] == 'container':
            if key in held:
                issues.error('OUTSIDE', 'This container is written inside another container', key)
            if key in alternative:
                alternatives.append({**item, 'held': [h for h in holds.get(key, []) if h['role'] == 'object'], 'steps': []})
                continue
            if kind:
                issues.error('KIND', 'The container kind "%s" is not alternative: the container is not read' % kind, key)
            else:
                issues.missing('KIND', 'The container has no kind (alternative): it is not read', key)
            lost.append(c.joined(['Container not read (%s)' % ('kind written: ' + kind if kind else 'no kind written'), title, item['note']]))
            lost += ['In the container not read: ' + _said(h) for h in holds.get(key, []) if h['role'] == 'object']
            continue
        if key in nested:
            issues.error('OUTSIDE', 'This object is written inside another object', key)
        inside = held[key].id in alternative if key in held else False
        if key in held and not inside:
            continue                                                                # listed with its container
        if not kind:
            issues.missing('KIND', 'No kind is written (%s): the element is not read' % ('step' if inside else 'goal, prerequisite or step'), key)
            lost.append(c.joined(['No kind written', title, item['note']]))
        elif inside and kind in ('goal', 'prerequisite'):
            issues.error('OUTSIDE', 'A %s is written inside an alternative: it is not read' % kind, key)
            lost.append(c.joined(['Inside an alternative, not read as a ' + kind, title, item['note']]))
        elif kind not in (('step',) if inside else ('goal', 'prerequisite', 'step')):
            issues.error('KIND', 'The kind "%s" is not %s: the element is not read' % (kind, 'step' if inside else 'goal, prerequisite or step'), key)
            lost.append(c.joined([c.joined([title, '(kind written: %s)' % kind], ' '), item['note']]))
        elif inside:
            continue                                                                # a step of an alternative, read with it below
        elif kind == 'goal':
            if not title:
                empty_goal = True
                issues.missing('GOAL', 'The goal has no text: it is left out', key)
                lost.append(c.joined(['Goal with no text', item['note']]))
            elif goal is not None:
                issues.error('GOAL', 'A second goal is written: only the first is read', key)
                lost.append(c.joined(['Goal left out (a goal is already written)', title, item['note']]))
            else:
                goal = item
        elif kind == 'prerequisite':
            if title:
                prerequisites.append(item)
            else:
                issues.missing('PREREQ', 'The prerequisite has no text: it is left out', key)
                lost.append(c.joined(['Prerequisite with no text', item['note']]))
        else:
            steps.append(item)
    if goal is None and not empty_goal and any(i['role'] != 'note' for i in by_key.values()):
        issues.missing('GOAL', 'No goal is written')
    steps = _ordered(steps, issues, lost)
    if not steps:
        issues.warning('EMPTY', 'No step of the procedure is read')
    orders = {st['order'] for st in steps}
    return {'goal': goal, 'prerequisites': prerequisites, 'steps': steps, 'alternatives': [a for a in alternatives if _attach(a, orders, issues, lost)],
            'lost': lost}


def _attach(alt: dict[str, Any], orders: set[int], issues: c.Issues, lost: list[str]) -> bool:
    """Whether an alternative is drawn, its steps put in order; one that names no step of the procedure is listed with everything it says."""
    held = [h for h in alt['held'] if h['kind'] == 'step']
    if alt['step'] in orders:
        for field, what in (('title', 'no name'), ('use_when', 'no use_when text')):
            if not alt[field]:
                issues.missing('ALT', 'The alternative has %s' % what, alt['key'])
        name = alt['title'] or 'with no name'
        found = _ordered(held, issues, lost, ' of the alternative ' + name)
        alt['steps'] = found[:MAX_ALT_STEPS]
        if len(found) > MAX_ALT_STEPS:
            issues.error('ALT', 'The alternative has more than %d steps: the first %d are read' % (MAX_ALT_STEPS, MAX_ALT_STEPS), alt['key'])
            lost += ['Step left out (more than %d in the alternative %s): %s' % (MAX_ALT_STEPS, name, _said(h)) for h in found[MAX_ALT_STEPS:]]
        if not alt['steps']:
            issues.warning('ALT', 'The alternative has no steps', alt['key'])
        return True
    if not alt['step_text']:
        why = 'no step written'
        issues.missing('ALT', 'The alternative does not say which step it is used instead of: it is left out', alt['key'])
    elif alt['step'] is None:
        why = 'step not read: ' + alt['step_text']
        issues.error('ALT', 'The step "%s" is not a whole number from 1 to %d: the alternative is left out' % (alt['step_text'], MAX_ORDER), alt['key'])
    else:
        why = 'points at no step: %d' % alt['step']
        issues.error('ALT', 'The alternative names step %d, which is no step of the procedure: it is left out' % alt['step'], alt['key'])
    lost.append(c.joined(['Alternative left out (%s)' % why,
                          c.joined([alt['title'], '(use instead when: %s)' % alt['use_when'] if alt['use_when'] else ''], ' '), alt['note']]))
    lost += ['In the alternative left out: ' + _said(h) for h in held]
    return False


def _check(step: Mapping[str, Any]) -> str:
    return 'Check: ' + step['check'] if step['check'] else ''


def _chip_w(step: Mapping[str, Any]) -> float:
    return whole('Runbook: ' + step['runbook'], 11) + 12.0 if step['runbook'] else 0.0


def _chip(step: Mapping[str, Any], x: float, y: float) -> list[c.Prim]:
    return [s.rounded(x, y, _chip_w(step), 20, c.CELL, RULE, 10, 1), s.label('Runbook: ' + step['runbook'], x + 6, y + 14, 11)]


def _use(alt: Mapping[str, Any]) -> str:
    return 'Use instead when: ' + (alt['use_when'] or 'not written')


def _line(step: Mapping[str, Any]) -> str:
    return '%d. %s' % (step['order'], step['title'] or 'no action written')


class _Alternative:
    """The text of one alternative, cut to the shared width."""

    def __init__(self, alt: Mapping[str, Any], width: float) -> None:
        room = width - 24
        self.item, self.width = alt, width
        self.name, self.use = wrap_text(alt['title'] or 'no name written', room, 12), wrap_text(_use(alt), room, 11)
        self.steps = [(st, wrap_text(_line(st), room, 11), wrap_text(_check(st), room, 11)) for st in alt['steps']]
        body = sum(self._high(*st) for st in self.steps) + 4 * (len(self.steps) - 1) if self.steps else 14
        self.height = 12 + 15 * len(self.name) + 2 + 14 * len(self.use) + 4 + body + 0.0

    @staticmethod
    def need(alt: Mapping[str, Any]) -> float:
        parts = [widest_word(alt['title'] or 'no name written', 12), widest([_use(alt), NO_STEPS], 11)]
        parts += [max(widest([_line(st), _check(st)], 11), _chip_w(st)) for st in alt['steps']]
        return 24 + max(parts)

    @staticmethod
    def _high(step: Mapping[str, Any], action: Sequence[str], check: Sequence[str]) -> float:
        return 14 * (len(action) + len(check)) + (24 if step['runbook'] else 0)

    def prims(self, x: float, y: float) -> list[c.Prim]:
        at = y + 6
        out = [s.rounded(x, y, self.width, self.height, PALE, GREY, 6, 1.5), *rows(self.name, x + 12, at + 12, 15, 12, **BOLD)]
        at += 15 * len(self.name) + 2
        out += rows(self.use, x + 12, at + 11, 14, 11)
        at += 14 * len(self.use) + 4
        if not self.steps:
            out.append(s.label(NO_STEPS, x + 12, at + 11, 11))
        for step, action, check in self.steps:
            out += rows([*action, *check], x + 12, at + 11, 14, 11)
            if step['runbook']:
                out += _chip(step, x + 12, at + 14 * (len(action) + len(check)) + 4)
            at += self._high(step, action, check) + 4
        return out


def _card(step: Mapping[str, Any], x: float, y: float, width: float) -> tuple[float, list[c.Prim]]:
    action, check = wrap_text(step['title'] or 'no action written', width - 24, 12), wrap_text(_check(step), width - 24, 11)
    text = 15 * len(action) + (4 + 14 * len(check) if check else 0)
    height = max(28.0, 12.0 + text + (26 if step['runbook'] else 0))
    prims = [s.rounded(x, y, width, height, WHITE, RULE, 6, 1.5), *rows(action, x + 12, y + 18, 15, 12, **SEMI),
             *rows(check, x + 12, y + 6 + 15 * len(action) + 15, 14, 11)]
    return height, prims + (_chip(step, x + 12, y + 6 + text + 6) if step['runbook'] else [])


def _top(page: c.Page, goal: Mapping[str, Any] | None, prerequisites: Sequence[Mapping[str, Any]], steps: Sequence[Mapping[str, Any]], col_w: float,
         end: float) -> float:
    """The goal banner and the checklist."""
    if goal or steps or prerequisites:
        y = end + c.GAP
        lines = wrap_text(goal['title'] if goal else NO_GOAL, col_w - 24, 13)
        height = 30.0 + 17 * len(lines)
        page.add(LEFT, y, col_w, height, [s.rounded(LEFT, y, col_w, height, page.shade('#e2e8f0', '#16233a'), GREY, 8, 1.5, None if goal else DASH),
                                          s.label('Goal', LEFT + 12, y + 17, 11, **BOLD), *rows(lines, LEFT + 12, y + 37, 17, 13, **BOLD)])
        end = y + height
    if prerequisites:
        end = _heading(page, 'Prerequisites', end)
        for item in prerequisites:
            lines = wrap_text(item['title'], col_w - 44, 12)
            height = 6.0 + 15 * len(lines)
            page.add(LEFT, end, col_w, height,
                     [s.box(LEFT + 12, end + 3, 12, 12, WHITE, page.shade(SLATE, '#93a8c1'), 1.5), *rows(lines, LEFT + 32, end + 15, 15, 12)])
            end += height
    return end


def _heading(page: c.Page, text: str, end: float) -> float:
    y = end + c.GAP
    page.add(LEFT, y, whole(text, 13), 15.0, [s.label(text, LEFT, y + 13, 13, **BOLD)])
    return y + 21


def _procedure(page: c.Page, steps: Sequence[Mapping[str, Any]], beside: Mapping[int, Sequence[_Alternative]], col_w: float, y: float) -> float:
    """The rows, then the arrows of the spine, then each alternative with its branch."""
    ink = page.shade(SLATE, '#93a8c1')
    tops: list[float] = []
    end = y
    for step in steps:
        alts = beside.get(step['order'], ())
        height, prims = _card(step, LEFT + CARD_IN, y, col_w - CARD_IN)
        page.add(LEFT, y, CIRCLE, CIRCLE, [s.oval(LEFT, y, CIRCLE, CIRCLE, page.shade('#e2e8f0', '#16233a'), GREY, 1.5),
                                           s.label(str(step['order']), LEFT + 14, y + 18, 12, **BOLD, **CENTRE)])
        page.add(LEFT + CARD_IN, y, col_w - CARD_IN, height, prims)
        tops.append(y)
        end = y + max(height, sum(a.height for a in alts) + 8 * (len(alts) - 1) if alts else 0)
        y = end + ROW_GAP
    x = LEFT + 14
    for upper, tip in zip(tops, tops[1:]):
        page.add(x - HALF, upper + CIRCLE, 2 * HALF, tip - upper - CIRCLE, [s.line((x, upper + CIRCLE), (x, tip - ARROW), ink),
                                                                          s.polygon([(x, tip), (x - HALF, tip - ARROW), (x + HALF, tip - ARROW)], ink, ink, 1)])
    start, alt_x = LEFT + col_w, LEFT + col_w + BRANCH_W
    for step, top in zip(steps, tops):
        at = top
        for alt in beside.get(step['order'], ()):
            page.add(alt_x, at, alt.width, alt.height, alt.prims(alt_x, at))
            sy, ey = top + 14, at + 14
            page.add(start, sy - 5, BRANCH_W, ey - sy + 10, [
                s.path('M%s,%sH%sV%sH%s' % tuple(s._n(v) for v in (start, sy, start + 24, ey, alt_x - ARROW)), 'none', ink, 1.5, DASH),
                s.polygon([(alt_x, ey), (alt_x - ARROW, ey + HALF), (alt_x - ARROW, ey - HALF)], ink, ink, 1)])
            at += alt.height + 8
    return end


def _notes(found: Mapping[str, Any], beside: Mapping[int, Sequence[_Alternative]]) -> list[str]:
    out = [('Goal', found['goal'])] if found['goal'] else []
    out += [(p['title'], p) for p in found['prerequisites']] + [('Step %d' % st['order'], st) for st in found['steps']]
    for step in found['steps']:
        for alt in beside.get(step['order'], ()):
            name = alt.item['title'] or 'Alternative'
            out += [(name, alt.item), *(('%s, step %d' % (name, st['order']), st) for st in alt.item['steps'])]
    return ['%s: %s' % (name, item['note']) for name, item in out if item['note']]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    if not elements:
        return None
    found = read(elements, c.Issues('HOWTO', diagnostics, view))
    goal, prerequisites, steps, alternatives = found['goal'], found['prerequisites'], found['steps'], found['alternatives']
    need = [44 + widest_word(p['title'], 12) for p in prerequisites]
    need += [64 + max(widest_word(st['title'] or 'no action written', 12), widest_word(_check(st), 11), _chip_w(st)) for st in steps]
    if goal or steps or prerequisites:
        need.append(24 + widest_word(goal['title'] if goal else NO_GOAL, 13))
    col_w = max([300.0, *need])
    alt_w = max([240.0, *(_Alternative.need(a) for a in alternatives)])
    beside = c.groups([_Alternative(a, alt_w) for a in alternatives], lambda a: a.item['step'])
    page = c.Page(view)
    caption = ', '.join((c.plural(len(prerequisites), 'prerequisite'), c.plural(len(steps), 'step'), c.plural(len(alternatives), 'alternative')))
    wide = max(page.caption(caption), 360.0, col_w + BRANCH_W + alt_w if alternatives else col_w)
    end = _top(page, goal, prerequisites, steps, col_w, TOP + 28)
    counts: list[str] = []
    if steps:
        end = _procedure(page, steps, beside, col_w, _heading(page, 'Procedure', end))
        for what, n in (('a check', sum(bool(st['check']) for st in steps)), ('a runbook reference', sum(bool(st['runbook']) for st in steps)),
                        ('an alternative', sum(st['order'] in beside for st in steps))):
            counts.append('Steps with %s: %d of %d' % (what, n, len(steps)))
        counts += ['Alternative steps: %d' % sum(len(a['steps']) for a in alternatives), COUNTED]
    page.lists((('Counts', counts), ('Notes', _notes(found, beside)), ('Not drawn', found['lost'])), end, wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
