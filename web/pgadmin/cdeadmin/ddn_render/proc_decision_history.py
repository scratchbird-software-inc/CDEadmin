##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Decision histories, ``decision.history@1`` (``DECISION-HISTORY-RULES.md`` and ``rendering-decision-history.md``).

The decisions as cards in the order written, each with its status, question, alternatives, rationale, evidence, changes and approvals; brackets at the right
from a decision to the older one it supersedes; a table of the counts and the plain checks of the structure. It records what was written: nothing is resolved,
signed, dated or judged."""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, wrap_text

STATUSES = ('proposed', 'accepted', 'rejected', 'superseded')
COLOURS = {'proposed': ('#fef3c7', '#d97706'), 'accepted': ('#dcfce7', '#16a34a'), 'rejected': ('#fee2e2', '#dc2626'), 'superseded': ('#e2e8f0', '#94a3b8')}
DEEP = {'proposed': '#4a3410', 'accepted': '#1a3d2b', 'rejected': '#5b1f1f', 'superseded': '#16233a'}
DEEP_HEAVY, DEEP_ARROW = '#16233a', '#93a8c1'
LIMITS = {'alternative': 6, 'approval': 6, 'evidence': 8, 'change': 8}
MAX_DECISIONS, MAX_LINKS = 20, 24
DECISION_FIELDS = ('kind', 'date', 'status', 'question', 'rationale', 'note')
HELD_FIELDS = ('kind', 'reason', 'chosen', 'role', 'date', 'note')
SHARES = (0.40, 0.35, 0.25)
CARD_X, TEXT_X, GUTTER, CYCLE = 72.0, 84.0, 22.0, '#dc2626'
RECORD = 'A file you can edit is a record, not legal proof.'
ARROWS = 'An arrow runs from a decision to the older decision it supersedes.'
COMPUTED = ('How this was computed: the caption and the table count what is written and drawn here, the status counts use the status words that are read, '
            'and the checks use only the '
            'structure of the decisions and the supersession arrows. Nothing is compared with a date, a clock, a signature or another file.')
HEADS = (('No.', 44), ('Decision', 140), ('Status', 80), ('Alternatives', 56), ('Chosen', 100), ('Approvals', 56), ('Evidence', 56), ('Changes', 56),
         ('Supersedes', 80),
         ('Superseded by', 80))
COUNTED = {3: 'alternative', 5: 'approval', 6: 'evidence', 7: 'change'}                 # the columns of the table that hold counts


def caption(result: Mapping[str, Any]) -> str:
    decisions = result['decisions']
    return ', '.join((r.plural(len(decisions), 'decision'), r.plural(sum(len(d['alternative']) for d in decisions), 'alternative'),
                      r.plural(sum(len(d['approval']) for d in decisions), 'approval'), r.plural(len(result['links']), 'supersession')))


def _values(x: Mapping[str, Any]) -> str:
    """The other written values of an element that is listed."""
    return ''.join('. %s: %s' % (n.capitalize(), x[n]) for n in ('reason', 'role', 'date', 'chosen', 'note') if x[n])


def _named(d: Mapping[str, Any]) -> str:
    return d['title'] or 'a decision'


class _Reader:
    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.left_out: list[str] = []

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-DECISION-' + code, message, key, **flags))

    def objects(self, objects: Sequence[Mapping[str, Any]], known: set[str]) -> dict[str, list[dict[str, Any]]]:
        """What each decision holds, in the order written; an object that is not read is listed."""
        held: dict[str, list[dict[str, Any]]] = {}
        for o in objects:
            x = {'key': o['key'], 'title': clean_text(o.get('title')), **{n: clean_text(o.get(n)) for n in HELD_FIELDS}}
            kind, text, home = x['kind'], x['title'] or 'no text', o.get('holder')
            if home not in known:
                self.issue('OUTSIDE', 'This element stands %s and is not read' % ('inside an object' if o.get('inner') else 'outside every decision'), x['key'],
                           error=True)
                self.left_out.append('Outside every decision, not read%s: %s' % (' as ' + kind if kind else '', text))
            elif not kind:
                self.issue('KIND', 'This element has no kind (alternative, approval, evidence or change) and is not read', x['key'], incomplete=True)
                self.left_out.append('No kind written: %s' % text)
            elif kind not in LIMITS:
                self.issue('KIND', 'The kind "%s" is not alternative, approval, evidence or change; the element is not read' % kind, x['key'], error=True)
                self.left_out.append('%s (kind written: %s)' % (text, kind))
            else:
                held.setdefault(home, []).append(x)
        return held

    def decisions(self, decisions: Sequence[Mapping[str, Any]], held: Mapping[str, list[dict[str, Any]]], nested: set[str]) -> list[dict[str, Any]]:
        read: list[dict[str, Any]] = []
        titles: set[str] = set()
        for i, raw in enumerate(decisions):
            d = {'key': raw['key'], 'title': clean_text(raw.get('title')), 'number': i + 1, **{n: clean_text(raw.get(n)) for n in DECISION_FIELDS}}
            key = d['key']
            if key in nested:
                self.issue('OUTSIDE', 'A decision stands inside a decision: it is read as one of its own', key, error=True)
            if i >= MAX_DECISIONS:
                if i == MAX_DECISIONS:
                    self.issue('LIMIT', 'More than %d decisions: the others are listed under the picture' % MAX_DECISIONS, key, error=True)
                self.left_out.append('Decision beyond the limit of %d: %s' % (MAX_DECISIONS, d['title'] or 'no title'))
                start = 'In the decision left out (%s), ' % (d['title'] or 'no title')
                self.left_out += ['%s%s: %s' % (start, n, d[n]) for n in DECISION_FIELDS[1:] if d[n]]
                self.left_out += ['%s%s: %s%s' % (start, x['kind'], x['title'] or 'no text', _values(x)) for x in held.get(key, ())]
                continue
            if d['kind'] not in ('', 'decision'):
                self.issue('DECISION', 'The kind of a decision must be decision, not %s' % d['kind'], key, error=True)
            for name in ('title', 'date', 'status', 'question'):
                if not d[name]:
                    self.issue('DECISION', 'This decision has no %s' % name, key, incomplete=True)
            if d['status'] and d['status'] not in STATUSES:
                self.issue('DECISION', 'The status "%s" is not one of %s' % (d['status'], ', '.join(STATUSES)), key, error=True)
            name = r.squeeze(d['title'])
            if name and name in titles:
                self.issue('DECISION', 'Two decisions have the title "%s"' % d['title'], key)
            titles.add(name)
            self.held(d, held.get(key, ()))
            read.append(d)
        return read

    def held(self, d: dict[str, Any], elements: Sequence[dict[str, Any]]) -> None:
        name = _named(d)
        d['notes'] = []
        for kind, limit in LIMITS.items():
            mine = [x for x in elements if x['kind'] == kind]
            d[kind] = [x for x in mine[:limit] if x['title'] or kind in ('alternative', 'approval')]
            for x in mine[:limit]:
                self.element(x, name)
            if len(mine) > limit:
                self.issue('LIMIT', 'More than %d elements of the kind %s in one decision: the others are listed under the picture' % (limit, kind), d['key'],
                           error=True)
                self.left_out += ['Beyond the limit of %d (%s of %s): %s%s' % (limit, kind, name, x['title'] or 'no text', _values(x)) for x in mine[limit:]]
        d['chosen'] = [x for x in d['alternative'] if x['chosen'] == 'yes']
        if len(d['chosen']) > 1:
            self.issue('ALTERNATIVE', 'More than one alternative of this decision has chosen yes', d['key'], error=True)
        drawn = {x['key'] for kind in LIMITS for x in d[kind]}
        d['notes'] = [x for x in elements if x['note'] and x['key'] in drawn]

    def element(self, x: Mapping[str, Any], decision: str) -> None:
        key, kind = x['key'], x['kind']
        if kind == 'alternative':
            for name, what in (('title', 'text'), ('reason', 'reason')):
                if not x[name]:
                    self.issue('ALTERNATIVE', 'This alternative has no %s' % what, key, incomplete=True)
            if x['chosen'] not in ('', 'yes', 'no'):
                self.issue('ALTERNATIVE', 'The word for chosen, "%s", is not yes or no' % x['chosen'], key, error=True)
                self.left_out.append('Not marked chosen (chosen not read: %s): %s in %s' % (x['chosen'], x['title'] or 'no text', decision))
        elif kind == 'approval':
            for name, what in (('title', 'name'), ('role', 'role'), ('date', 'date')):
                if not x[name]:
                    self.issue('APPROVAL', 'This approval has no %s' % what, key, incomplete=True)
        elif not x['title']:
            self.issue('TEXT', 'This %s has no text and is not drawn' % kind, key, incomplete=True)
            self.left_out.append('%s with no text, in %s%s' % (kind.capitalize(), decision, _values(x)))

    def links(self, links: Sequence[Mapping[str, Any]], decisions: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        by_key = {d['key']: d for d in decisions}
        seen: set[tuple[str, str]] = set()
        read: list[dict[str, Any]] = []
        for raw in links:
            newer, older, kind, note = by_key.get(raw['from']), by_key.get(raw['to']), clean_text(raw.get('kind')), clean_text(raw.get('note'))
            key, pair, why, code = raw['key'], (raw['from'], raw['to']), '', 'SUPERSEDES'
            if kind not in ('', 'supersedes'):
                why = 'The kind of this link must be supersedes, not %s' % kind
            elif newer is None or older is None:
                why = 'A supersession must join two decisions that are drawn'
            elif newer is older:
                why = 'A decision cannot supersede itself'
            elif pair in seen:
                why = 'This supersession is written twice'
            elif len(read) == MAX_LINKS:
                why, code = 'More than %d supersessions' % MAX_LINKS, 'LIMIT'
            if why:
                self.issue(code, why + ': it is not drawn and is listed', key, error=True)
                self.left_out.append('Supersession left out: %s supersedes %s%s' % (_named(newer) if newer else '?', _named(older) if older else '?',
                                                                                    ': ' + note if note else ''))
                continue
            seen.add(pair)
            read.append({'key': key, 'newer': newer, 'older': older, 'note': note})
        return read


def _on_cycle(links: Sequence[dict[str, Any]]) -> None:
    """A supersession is on a cycle when its older decision reaches its newer one again from newer to older."""
    after: dict[str, list[str]] = {}
    for link in links:
        after.setdefault(link['newer']['key'], []).append(link['older']['key'])
    reached: dict[str, set[str]] = {}
    for start in {link['older']['key'] for link in links}:
        found, todo = {start}, [start]
        while todo:
            new = [k for k in after.get(todo.pop(), ()) if k not in found]
            found.update(new)
            todo += new
        reached[start] = found
    for link in links:
        link['cycle'] = link['newer']['key'] in reached[link['older']['key']]


def _checks(reader: _Reader, decisions: Sequence[dict[str, Any]], links: Sequence[dict[str, Any]]) -> list[str]:
    """The plain checks of the structure, in the words of the rules."""
    lines: list[str] = []
    for d in decisions:
        found = []
        if d['status'] == 'accepted':
            found += [('GAP', 'no choice')] if not d['chosen'] else []
            found += [('GAP', 'no approval')] if not d['approval'] else []
            found += [('STATUS', 'status words disagree (accepted, but superseded by %s)' % ', '.join(d['superseded_by']))] if d['superseded_by'] else []
        elif d['status'] == 'superseded' and not d['superseded_by']:
            found.append(('GAP', 'no successor'))
        for code, words in found:
            reader.issue(code, 'D%d: %s' % (d['number'], words), d['key'], error=code == 'STATUS')
            lines.append('D%d %s: %s' % (d['number'], d['title'] or 'no title', words))
    around = [link for link in links if link['cycle']]
    if around:
        numbers = sorted({end['number'] for link in around for end in (link['newer'], link['older'])})
        lines.append('Supersession cycle: ' + ', '.join('D%d' % n for n in numbers))
        reader.issue('SUPERSEDES', lines[-1], around[0]['key'], error=True)
    return lines


def analyse(decisions: Sequence[Mapping[str, Any]], objects: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]],
            nested: Sequence[str] = ()) -> dict[str, Any]:
    """The decisions with what they hold, the supersessions, the plain checks, the notes, the lines of what is not drawn and the issues. A decision and an
    object have ``key``, ``title`` and their fields as written, an object also ``holder`` (the decision that lists it, or None) and ``inner`` (an object lists
    it); a link has ``key``, ``from`` (the newer decision), ``to``, ``kind`` and ``note``. ``nested`` holds the keys of the decisions inside a decision."""
    reader = _Reader()
    held = reader.objects(objects, {d['key'] for d in decisions})
    read = reader.decisions(decisions, held, set(nested))
    for d in read:
        if d['status'] not in STATUSES:
            reader.left_out.append('Not counted by status (%s): %s' % ('status not read: ' + d['status'] if d['status'] else 'status not written', _named(d)))
    kept = reader.links(links, read)
    _on_cycle(kept)
    for d in read:
        d['supersedes'], d['superseded_by'] = [], []
    for link in kept:
        link['newer']['supersedes'].append('D%d' % link['older']['number'])
        link['older']['superseded_by'].append('D%d' % link['newer']['number'])
    checks = _checks(reader, read, kept)
    if not decisions:
        reader.issue('EMPTY', 'No decision is written', None)
    notes = ['%s: %s' % (_named(d), d['note']) for d in read if d['note']]
    for d in read:
        for x in d['notes']:
            word = '' if x['kind'] == 'alternative' else x['kind'] + ' '
            notes.append('%s, %s%s: %s' % (_named(d), word, x['title'] or 'no text', x['note']))
    notes += ['Supersession %s over %s: %s' % (_named(link['newer']), _named(link['older']), link['note']) for link in kept if link['note']]
    return {'decisions': read, 'links': kept, 'checks': checks, 'notes': notes, 'left_out': reader.left_out, 'issues': reader.issues}


def _stamp(d: Mapping[str, Any]) -> str:
    status = d['status']
    return status if status in STATUSES else status + ' (not read)' if status else 'status not written'


def _texts(d: Mapping[str, Any]) -> tuple[str, str]:
    return 'dated ' + d['date'] if d['date'] else 'no date', 'Question: ' + d['question'] if d['question'] else 'Question not written'


def _reason(x: Mapping[str, Any]) -> str:
    return 'Reason: ' + x['reason'] if x['reason'] else 'reason not written'


def _approval_cells(x: Mapping[str, Any]) -> list[str]:
    return [x['title'] or 'not written', x['role'] or 'not written', x['date'] or 'not written']


def _card_width(decisions: Sequence[Mapping[str, Any]]) -> float:
    need: list[float] = [440.0]
    for d in decisions:
        dated, question = _texts(d)
        need += [24 + r.widest(d['title'] or 'no title', 13), 24 + r.whole(_stamp(d), 11) + 16 + 8 + r.widest(dated, 11), 24 + r.widest(question, 11),
                 24 + r.widest(d['rationale'], 11)]
        need += [84 + max(r.widest(x['title'] or 'no text', 12), r.widest(_reason(x), 11)) for x in d['alternative']]
        need += [40 + r.widest(x['title'], 11) for x in d['evidence']]
        need += [42 + r.widest(x['title'], 11) for x in d['change']]
        need += [24 + math.ceil((r.widest(text, 11) + 12) / share) for x in d['approval'] for text, share in zip(_approval_cells(x), SHARES)]
    return float(max(need))


class _Card:
    """A decision drawn from the top of its card down: ``cur`` is the distance from the top."""

    def __init__(self, d: Mapping[str, Any], top: float, width: float, deep: bool) -> None:
        self.d, self.top, self.inner, self.cur = d, top, width - 24, 8.0
        self.fills = {k: DEEP[k] if deep else fill for k, (fill, _) in COLOURS.items()}
        self.prims: list[dict[str, Any]] = []
        self.header()
        for heading, draw, wanted in (('Alternatives', self.alternatives, d['alternative']), ('Rationale', self.rationale, d['rationale']),
                                      ('Evidence', self.evidence, d['evidence']),
                                      ('Changes made', self.changes, d['change']), ('Approvals', self.approvals, d['approval'])):
            if wanted:
                self.prims.append(s.label(heading, TEXT_X, top + self.cur + 11, 11, **r.BOLD))
                self.cur += 16
                draw()
                self.cur += 6

    def text(self, lines: Sequence[str], x: float, at: float, size: float, **style: Any) -> None:
        self.prims += r.lines_at(lines, x, self.top + at + size, size, **style)

    def header(self) -> None:
        d = self.d
        title = wrap_text(d['title'] or 'no title', self.inner, 13)
        self.text(title, TEXT_X, self.cur, 13, **r.BOLD)
        self.cur += 17 * len(title)
        stamp, known = _stamp(d), d['status'] in STATUSES
        width = r.whole(stamp, 11) + 16.0
        y = self.top + self.cur + 2
        self.prims += [s.rounded(TEXT_X, y, width, 18, self.fills[d['status']] if known else r.WHITE, COLOURS[d['status']][1] if known else r.LINE_COLOUR, 9, 1,
                                 None if known else '4 3'),
                       s.label(stamp, TEXT_X + 8, y + 13, 11, **r.BOLD)]
        dated, question = _texts(d)
        lines = wrap_text(dated, self.inner - width - 8, 11)
        self.prims += r.lines_at(lines, TEXT_X + width + 8, y + 13, 11)
        self.cur += max(22, 4 + 14 * len(lines)) + 4
        lines = wrap_text(question, self.inner, 11)
        self.text(lines, TEXT_X, self.cur, 11)
        self.cur += 14 * len(lines) + 6

    def alternatives(self) -> None:
        for i, x in enumerate(self.d['alternative']):
            self.cur += 6 if i else 0
            chosen = x['chosen'] == 'yes'
            title, reason = wrap_text(x['title'] or 'no text', self.inner - 60, 12), wrap_text(_reason(x), self.inner - 60, 11)
            if chosen:
                y = self.top + self.cur
                self.prims += [s.rounded(TEXT_X, y, 52, 16, self.fills['accepted'], COLOURS['accepted'][1], 8, 1),
                               s.label('chosen', TEXT_X + 26, y + 12, 11, **r.BOLD, **{'text-anchor': 'middle'})]
            self.text(title, TEXT_X + 60, self.cur, 12, **(r.BOLD if chosen else {}))
            self.text(reason, TEXT_X + 60, self.cur + 15 * len(title), 11)
            self.cur += max(16, 15 * len(title) + 14 * len(reason))

    def rationale(self) -> None:
        lines = wrap_text(self.d['rationale'], self.inner, 11)
        self.text(lines, TEXT_X, self.cur, 11)
        self.cur += 14 * len(lines)

    def evidence(self) -> None:
        across, tallest = 0.0, 0.0
        for x in self.d['evidence']:
            width = r.whole(x['title'], 11) + 16.0
            lines = [' '.join(x['title'].split())]
            if width > self.inner:
                width, lines = self.inner, wrap_text(x['title'], self.inner - 16, 11)
            if across and across + width > self.inner:
                self.cur += tallest + 6
                across = tallest = 0.0
            height = 8.0 + 14 * len(lines)
            self.prims.append(s.rounded(TEXT_X + across, self.top + self.cur, width, height, r.HEAD_FILL, r.PALE, 11, 1))
            self.text(lines, TEXT_X + across + 8, self.cur + 4, 11)
            across, tallest = across + width + 6, max(tallest, height)
        self.cur += tallest

    def changes(self) -> None:
        for i, x in enumerate(self.d['change']):
            self.cur += 2 if i else 0
            lines = wrap_text(x['title'], self.inner - 18, 11)
            self.text(['%d.' % (i + 1)], TEXT_X, self.cur, 11)
            self.text(lines, TEXT_X + 18, self.cur, 11)
            self.cur += 14 * len(lines)

    def approvals(self) -> None:
        first, second = math.ceil(SHARES[0] * self.inner), math.ceil(SHARES[1] * self.inner)
        widths = (float(first), float(second), self.inner - first - second)
        x, y = TEXT_X, self.top + self.cur
        for heading, width in zip(('Approver', 'Role', 'Date'), widths):
            self.prims += [s.rounded(x, y, width, 22, r.HEAD_FILL, r.PALE, 4, 1), s.label(heading, x + 6, y + 15, 11, **r.BOLD)]
            x += width
        self.cur += 22
        for approval in self.d['approval']:
            row = r.row_item(TEXT_X, self.top + self.cur, widths, [r.cell(t) for t in _approval_cells(approval)], 11, 24.0)
            self.prims += row['primitives']
            self.cur += row['bounds']['height']


def _brackets(links: Sequence[Mapping[str, Any]]) -> tuple[list[tuple[Mapping[str, Any], int, int]], dict[str, int]]:
    """The supersessions by span, the shortest first, each with the number of its end on the newer and on the older card; and how many ends each card has."""
    ends: dict[str, int] = {}
    out = []
    for link in sorted(links, key=lambda k: abs(k['newer']['number'] - k['older']['number'])):
        places = []
        for d in (link['newer'], link['older']):
            places.append(ends.get(d['key'], 0))
            ends[d['key']] = places[-1] + 1
        out.append((link, places[0], places[1]))
    return out, ends


def _spine(tops: Sequence[float]) -> dict[str, Any]:
    prims = [s.line((46.0, tops[0] + 26), (46.0, tops[-1] + 6), r.PALE, 2)] if len(tops) > 1 else []
    for i, top in enumerate(tops):
        prims += [s.rounded(r.LEFT, top + 6, 28, 20, r.HEAD_FILL, r.LINE_COLOUR, 6, 1),
                  s.label('D%d' % (i + 1), 46.0, top + 20, 11, **r.BOLD, **{'text-anchor': 'middle'})]
    return s.item('view', (r.LEFT, tops[0] + 6, 28.0, tops[-1] + 20 - tops[0]), prims)


def _table(decisions: Sequence[Mapping[str, Any]], y: float, deep: bool) -> tuple[list[dict[str, Any]], float]:
    """The decisions at a glance with the sums and the status counts; the items and the width of the table."""
    rows = [['D%d' % d['number'], d['title'] or 'no title', _stamp(d), str(len(d['alternative'])), ', '.join(x['title'] or 'no text' for x in d['chosen'])
             or 'none',
             str(len(d['approval'])), str(len(d['evidence'])), str(len(d['change'])), ', '.join(d['supersedes']) or 'none', ', '.join(d['superseded_by'])
             or 'none'] for d in decisions]
    sums = [str(sum(len(d[COUNTED[c]]) for d in decisions)) if c in COUNTED else 'All decisions' if c == 1 else '' for c in range(len(HEADS))]
    widths = [float(max(least, 12 + r.widest(head, 11), *(12 + r.widest(row[c], 12) for row in (*rows, sums)))) for c, (head, least) in enumerate(HEADS)]
    out = [r.title_item('Decisions at a glance', y), r.head_item(r.LEFT, y + 21, widths, [h for h, _ in HEADS])]
    for row in rows:
        out.append(r.row_item(r.LEFT, r.bottom(out[-1]), widths, [r.cell(t, centred=True)
                                                                  if c in COUNTED else r.cell(t, style={'font-weight': 400} if c else r.BOLD)
                                                                 for c, t in enumerate(row)], 12, 28.0))
    heavy = {'style': r.BOLD, 'fill': DEEP_HEAVY if deep else r.HEAVY, 'stroke': r.LINE_COLOUR, 'line': 1.5}
    out.append(r.row_item(r.LEFT, r.bottom(out[-1]), widths, [r.cell(t, centred=c in COUNTED, **heavy) for c, t in enumerate(sums)], 12, 28.0))
    counts = 'Status: ' + ', '.join('%d %s' % (sum(d['status'] == word for d in decisions), word) for word in STATUSES)
    wide = max(sum(widths), 360.0)
    status = r.text_item(counts, r.LEFT, r.bottom(out[-1]) + 8, wide - 12, 12, **r.BOLD)
    status['bounds']['width'] = wide
    return [*out, status], sum(widths)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    holder, inside = r.holders(elements)
    decisions = [e for e in elements if e.role == 'container']

    def read(e: parse.Record) -> dict[str, Any]:
        return {**s.metadata(e, 'x_decision'), 'key': e.id, 'title': r.title_written(e)}

    result = analyse([read(d) for d in decisions], [{**read(o), 'holder': holder.get(o.id), 'inner': o.id in inside and o.id not in holder} for o in elements
                                                    if o.role == 'object'],
                     [{**s.metadata(k, 'x_decision'), 'key': k.id, 'from': k.endpoints[0], 'to': k.endpoints[1]} for k in relations if k.role == 'assoc'
                      and len(k.endpoints) >= 2],
                     [d.id for d in decisions if d.id in holder])
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    deep, cap = r.is_dark(view), caption(result)
    drawn, links = result['decisions'], result['links']
    out = [r.strip(cap, r.TOP), r.text_item(RECORD, r.LEFT, 104.0, float(r.whole(RECORD, 12)), 12, **r.BOLD)]
    wide, end = max(360.0, r.whole(cap, 13) + 16.0, float(r.whole(RECORD, 12))), 131.0
    if links:
        out.append(r.text_item(ARROWS, r.LEFT, end, float(r.whole(ARROWS, 11)), 11))
        wide = max(wide, float(r.whole(ARROWS, 11)))
        end += 26
    if drawn:
        width = _card_width(drawn)
        brackets, ends = _brackets(links)
        cards, tops = [], {}
        for d in drawn:
            card = _Card(d, end, width, deep)
            height = max(card.cur + 2, 20.0 + 8 * ends.get(d['key'], 0))
            edge = COLOURS[d['status']][1] if d['status'] in STATUSES else r.LINE_COLOUR
            cards.append(s.item('view', (CARD_X, end, width, height), [s.rounded(CARD_X, end, width, height, r.STRIP, r.LINE_COLOUR, 8, 1.5),
                                                                       s.box(CARD_X, end + 1, 6, height - 2, edge, edge, 1), *card.prims]))
            tops[d['key']] = end
            end += height + 16
        out += [_spine(list(tops.values())), *cards]
        right = CARD_X + width
        for k, (link, a, b) in enumerate(brackets):
            lane, start, tip = right + 16 + GUTTER * k, tops[link['newer']['key']] + 14 + 8 * a, tops[link['older']['key']] + 14 + 8 * b
            colour = CYCLE if link['cycle'] else DEEP_ARROW if deep else r.GREY
            out.append(s.item('view', (right, min(start, tip) - 5, lane + 2 - right, abs(start - tip) + 10), [
                s.path('M%s,%sH%sV%sH%s' % tuple(s.num(v) for v in (right, start, lane, tip, right + 10)), 'none', colour, 1.5, '4 3'
                       if link['cycle'] else None),
                s.polygon([(right, tip), (right + 10, tip - 4), (right + 10, tip + 4)], colour, colour, 1)]))
        items, table_w = _table(drawn, end - 16 + 24, deep)
        out += items
        end = r.bottom(out[-1])
        wide = max(wide, 40 + width + (GUTTER * len(brackets) + 2 if brackets else 0), table_w)
    for heading, entries in (('', [COMPUTED]), ('Checks', result['checks']), ('Notes', result['notes']), ('Not drawn', result['left_out'])):
        if entries:
            out.append(r.list_item(heading, entries, end + 16, wide))
            end = r.bottom(out[-1])
    return [*out, *r.note_items(view, elements, wide)], None
