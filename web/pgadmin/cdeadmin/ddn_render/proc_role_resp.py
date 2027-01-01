##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Roles and responsibilities, ``role.resp@1`` (the rules in ``ROLE-RESP-RULES.md``, the drawing in ``rendering-role-resp.md``).

The roles as columns of cards, the table of the responsibilities by role with the letters R, A, C and I, the counts of the letters each role holds and the
lists of every text that has no place in them. It records what the author wrote and counts it: it judges no person, scores no role and treats no two
assignments as one."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_shared_lii as s
from .proc_process_common import (GAP, GREY, LEFT, OUTLINE, PALE, TOP, WHITE, Cell, bottom, caption_strip, head_row, heading, lists_and_notes, member_ids,
                                  plural, table_row, texts, whole, widest, written)
from .proc_support import make_issue, squash_text, wrap_text

LETTERS = 'RACI'
DECISIONS = ('decides', 'approves', 'recommends', 'informed')
MAX_ROLES, MAX_RESPONSIBILITIES = 12, 40
PAD, COLUMN_GAP, COLUMN_MIN, CARD_GAP = 8.0, 16.0, 160.0, 8.0


@dataclass
class Role:
    key: str
    title: str
    purpose: str
    note: str


@dataclass
class Responsibility:
    key: str
    title: str
    decision: str
    process: str
    asset: str
    note: str


@dataclass
class Record:
    """What is read: the roles and the responsibilities drawn, the letters by (role, responsibility), the lists and the diagnostics."""
    roles: list[Role] = field(default_factory=list)
    responsibilities: list[Responsibility] = field(default_factory=list)
    held: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    issues: list[dict[str, Any]] = field(default_factory=list)

    def letters(self, role: Role, responsibility: Responsibility) -> str:
        own = self.held.get((role.key, responsibility.key), ())
        return ' '.join(c for c in LETTERS if c in own)

    def checks(self, responsibility: Responsibility) -> list[str]:
        """The plain checks: no role holds A, more than one holds A, no role holds R."""
        count = {c: sum(c in self.held.get((r.key, responsibility.key), ()) for r in self.roles) for c in 'AR'}
        return (['no A'] if count['A'] == 0 else ['%d A' % count['A']] if count['A'] > 1 else []) + (['no R'] if count['R'] == 0 else [])

    @property
    def assignments(self) -> int:
        return sum(map(len, self.held.values()))


def _title(record: parse.Record) -> str:
    return written(record.props.get('title')) or written(record.props.get('name'))


def _duplicates(out: Record, entries: Sequence[tuple[str, str]], what: str) -> None:
    seen: set[str] = set()
    for key, title in entries:
        same = squash_text(title)
        if same and same in seen:
            out.issues.append(make_issue('SBN-ROLE-DUPLICATE', 'Two %s have the same title: %s' % (what, title), key))
        seen.add(same)


def analyse(elements: Sequence[parse.Record], relations: Sequence[parse.Record]) -> Record:
    """Read the roles, the responsibilities and the assignments, and check them."""
    out = Record()
    issue = lambda *args, **flags: out.issues.append(make_issue(*args, **flags))
    shown: dict[str, str] = {}                                              # the name each role and responsibility goes by in the lists
    roles: list[Role] = []
    duties: list[Responsibility] = []
    titles: dict[str, list[tuple[str, str]]] = {'roles': [], 'responsibilities': []}
    others: list[str] = []
    for e in elements:
        meta = s.metadata(e, 'x_role')
        get = lambda name: written(meta.get(name))
        title, kind = _title(e), get('kind')
        if e.role == 'container':
            if kind not in ('', 'role'):
                issue('SBN-ROLE-KIND', 'The kind of a role must be role, not %s' % kind, e.id, error=True)
            if not title:
                issue('SBN-ROLE-ROLE', 'This role has no title', e.id, incomplete=True)
            roles.append(Role(e.id, title or 'Role %d' % (len(roles) + 1), get('purpose'), get('note')))
            shown[e.id] = roles[-1].title
            titles['roles'].append((e.id, title))
            for inner in member_ids(e):
                issue('SBN-ROLE-OUTSIDE', 'Nothing may be written inside a role: write it beside the role and join them by an assignment', inner, error=True)
        elif e.role == 'object':
            for inner in member_ids(e):
                issue('SBN-ROLE-OUTSIDE', 'Nothing may be written inside a responsibility: write it beside the responsibility', inner, error=True)
            if kind not in ('', 'responsibility'):
                issue('SBN-ROLE-KIND', 'The kind of a responsibility must be responsibility, not %s: it is not counted' % kind, e.id, error=True)
                shown[e.id] = title or 'Untitled'
                extra = ['%s %s' % (name, get(name)) for name in ('decision', 'process', 'asset', 'note') if get(name)]
                others.append('%s: not a responsibility, not counted' % ', '.join([shown[e.id], 'kind ' + kind, *extra]))
                continue
            if not title:
                issue('SBN-ROLE-RESPONSIBILITY', 'This responsibility has no title', e.id, incomplete=True)
            word = get('decision')
            if word and squash_text(word) not in DECISIONS:
                issue('SBN-ROLE-DECISION', 'The decision word "%s" is not one of %s' % (word, ', '.join(DECISIONS)), e.id, error=True)
                word = 'not read: ' + word
            else:
                word = squash_text(word)
            duties.append(Responsibility(e.id, title or 'Responsibility %d' % (len(duties) + 1), word, get('process'), get('asset'), get('note')))
            shown[e.id] = duties[-1].title
            titles['responsibilities'].append((e.id, title))
    for what, entries in titles.items():
        _duplicates(out, entries, what)
    out.left_out = others
    for all_, most, what, many in ((roles, MAX_ROLES, 'role', 'roles'), (duties, MAX_RESPONSIBILITIES, 'responsibility', 'responsibilities')):
        if len(all_) > most:
            issue('SBN-ROLE-LIMIT', 'At most %d %s are drawn; %d are written' % (most, many, len(all_)), all_[most].key, error=True)
        for k, x in enumerate(all_[most:], most + 1):
            extra = [('purpose', getattr(x, 'purpose', '')), ('decision', getattr(x, 'decision', '')), ('process', getattr(x, 'process', '')),
                     ('asset', getattr(x, 'asset', '')),
                     ('note', x.note)]
            out.left_out.append('%s: beyond the %d %s drawn, not drawn' % (', '.join([x.title, '%s number %d' % (what, k),
                                                                                      *('%s %s' % p for p in extra if p[1])]), most, many))
    out.roles, out.responsibilities = roles[:MAX_ROLES], duties[:MAX_RESPONSIBILITIES]
    link_notes = _assignments(out, relations, shown, {r.key for r in roles}, {d.key for d in duties})
    out.notes = ['%s: %s' % (x.title, x.note) for x in [*out.roles, *out.responsibilities] if x.note] + link_notes
    for d in out.responsibilities:
        for words in out.checks(d):
            issue('SBN-ROLE-RACI', words, d.key)
    holding = {r for r, _d in out.held}
    for r in out.roles:
        if r.key not in holding:
            issue('SBN-ROLE-EMPTY', 'This role holds nothing', r.key)
    if not roles:
        issue('SBN-ROLE-EMPTY', 'No role is written', None)
    if not duties:
        issue('SBN-ROLE-EMPTY', 'No responsibility is written', None)
    return out


def _assignments(out: Record, relations: Sequence[parse.Record], shown: Mapping[str, str], roles: set[str], duties: set[str]) -> list[str]:
    """Count the assignments; the notes of the counted ones are returned in the order of the roles and then of the responsibilities."""
    place = {x.key: i for group in (out.roles, out.responsibilities) for i, x in enumerate(group)}
    notes: list[tuple[int, int, str]] = []
    for link in relations:
        if link.role != 'assoc' or len(link.endpoints) < 2:
            continue
        meta = s.metadata(link, 'x_role')
        kind, raw, note = written(meta.get('kind')), written(meta.get('raci')), written(meta.get('note'))
        a, b = link.endpoints[0], link.endpoints[1]
        letter = raw.upper()
        why = ''
        if kind not in ('', 'assign'):
            why = 'kind %s, not an assignment, not counted' % kind
            out.issues.append(make_issue('SBN-ROLE-KIND', 'The kind of an assignment must be assign, not %s: it is not counted' % kind, link.id, error=True))
        elif a not in roles or b not in duties:
            why = 'not from a role to a responsibility, not counted'
            out.issues.append(make_issue('SBN-ROLE-LINK', 'An assignment goes from a role to a responsibility: this one is not counted', link.id, error=True))
        elif not raw:
            why = 'no letter written, not counted'
            out.issues.append(make_issue('SBN-ROLE-LINK', 'This assignment has no letter (raci): it is not counted', link.id, incomplete=True))
        elif len(letter) != 1 or letter not in LETTERS:
            why = 'letter not read, not counted'
            out.issues.append(make_issue('SBN-ROLE-LINK', 'The letter "%s" is not one of R, A, C, I: this assignment is not counted' % raw, link.id,
                                         error=True))
        elif a not in place or b not in place:
            why = 'its role or its responsibility is not drawn, not counted'
        if why:
            parts = ['%s to %s' % (shown.get(a) or 'Untitled', shown.get(b) or 'Untitled'), *(['letter ' + raw] if raw else []),
                     *(['note ' + note] if note else [])]
            out.left_out.append('%s: %s' % (', '.join(parts), why))
            continue
        own = out.held.setdefault((a, b), set())
        if letter in own:
            out.issues.append(make_issue('SBN-ROLE-DUPLICATE', 'The letter %s is written twice from %s to %s; it is counted once'
                                         % (letter, shown[a], shown[b]), link.id))
        own.add(letter)
        if note:
            notes.append((place[a], place[b], '%s, %s (%s): %s' % (shown[a], shown[b], letter, note)))
    return [text for _a, _b, text in sorted(notes, key=lambda n: n[:2])]


def caption(record: Record) -> str:
    return '%s, %s, %s' % (plural(len(record.roles), 'role'), plural(len(record.responsibilities), 'responsibility', 'responsibilities'),
                           plural(record.assignments, 'assignment'))


def _columns(record: Record, top: float) -> tuple[list[dict[str, Any]], float, float]:
    """The columns of cards: their items, their bottom and their width together."""
    cards = {r.key: [(record.letters(r, d), d) for d in record.responsibilities if (r.key, d.key) in record.held] for r in record.roles}
    need = max(widest([r.title for r in record.roles], 13), widest([r.purpose for r in record.roles], 11),
               widest([t for own in cards.values() for letters, d in own for t in (letters, d.title)], 12),
               widest([d.decision for own in cards.values() for _l, d in own], 11))
    width = max(COLUMN_MIN, 2 * PAD + need)
    limit = width - 2 * PAD
    lines = {r.key: (wrap_text(r.title, limit, 13), wrap_text(r.purpose, limit, 11)) for r in record.roles}
    head = max([40.0, *(2 * PAD + 17 * len(t) + (4 + 14 * len(p) if p else 0) for t, p in lines.values())])
    out: list[dict[str, Any]] = []
    low = top + head
    for k, role in enumerate(record.roles):
        x = LEFT + k * (width + COLUMN_GAP)
        title, purpose = lines[role.key]
        out.append(s.item('view', (x, top, width, head), [
            s.rounded(x, top, width, head, PALE, OUTLINE, 8, 1.5), *texts(title, x + PAD, top + PAD + 13, 13, 17, **{'font-weight': 700}),
            *texts(purpose, x + PAD, top + PAD + 17 * len(title) + 4 + 11, 11, 14)]))
        y = top + head + CARD_GAP
        for letters, d in cards[role.key]:
            own = wrap_text(d.title, limit, 12)
            words = wrap_text(d.decision, limit, 11)
            height = PAD + 15 + 15 * len(own) + 14 * len(words) + PAD
            out.append(s.item('view', (x, y, width, height), [
                s.rounded(x, y, width, height, WHITE, GREY, 6, 1), s.label(letters, x + PAD, y + PAD + 12, 12, **{'font-weight': 700}),
                *texts(own, x + PAD, y + PAD + 15 + 12, 12, 15), *texts(words, x + PAD, y + PAD + 15 + 15 * len(own) + 11, 11, 14)]))
            low = max(low, y + height)
            y += height + CARD_GAP
    return out, low, len(record.roles) * (width + COLUMN_GAP) - COLUMN_GAP


def _table(title: str, head: Sequence[str], rows: Sequence[Sequence[str]], y: float) -> list[dict[str, Any]]:
    """A table with every text left aligned; a column is as wide as its widest text up to 240, never narrower than its widest word or 64."""
    widths = []
    for c, name in enumerate(head):
        cells = [r[c] for r in rows if r[c]]
        full = max([whole(name, 11), *(whole(t, 12) for t in cells)])
        widths.append(max(64.0, 12 + max(widest([name], 11), widest(cells, 12)), min(240.0, 12 + full)))
    out = [heading(title, y, 15, 19), head_row(y + 21, widths, head)]
    for row in rows:
        out.append(table_row(bottom(out[-1]), widths, [Cell(t) for t in row]))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    record = analyse(elements, relations)
    diagnostics.extend({**i, 'target': i['target'] or view.id} for i in record.issues)
    if not elements:
        return [], None
    roles, duties = record.roles, record.responsibilities
    items = [caption_strip(caption(record))]
    y, wide = bottom(items[0]), max(items[0]['bounds']['width'], 360.0)
    if roles:
        columns, y, width = _columns(record, TOP + 28 + GAP)
        items += columns
        wide = max(wide, width)
    by_role = [[d.title, d.decision, *(record.letters(r, d) for r in roles), ', '.join(record.checks(d))] for d in duties]
    counts = []
    for r in roles:
        own = [record.held.get((r.key, d.key), ()) for d in duties]
        counts.append([r.title, *(str(sum(c in h for h in own)) for c in LETTERS), str(sum(1 for h in own if h))])
    for title, head, rows in (('Responsibilities by role', ['Responsibility', 'Decision', *(r.title for r in roles), 'Checks'], by_role),
                              ('Counts by role', ['Role', *LETTERS, 'Responsibilities'], counts)):
        if rows:
            drawn = _table(title, head, rows, y + GAP)
            items += drawn
            y, wide = bottom(drawn[-1]), max(wide, drawn[-1]['bounds']['width'])
    links = ['%s: %s' % (d.title, '. '.join('%s: %s' % p for p in (('Process', d.process), ('Asset', d.asset)) if p[1])) for d in duties if d.process
             or d.asset]
    return items + lists_and_notes(view, elements, (('Processes and assets', links), ('Notes', record.notes), ('Not drawn', record.left_out)), y, wide), None
