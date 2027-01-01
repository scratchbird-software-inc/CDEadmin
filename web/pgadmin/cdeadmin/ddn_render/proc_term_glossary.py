##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Linked glossary, ``term.glossary@1`` (``rendering-terminology.md``, the rules in ``TERM-RULES.md``).

The terms an author lists, each with its label, aliases, definition, scope, status and links to other terms as written: a band that names the glossary, the
table of the terms, the outline of broader and narrower terms and a caption that counts. Nothing decides what a word means, judges a definition, merges two
terms or translates one."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CELL, DASH, GREY, LEFT, PALE, RULE, SEMI, TOP, WHITE, rows, whole, widest
from .proc_support import clean_text, wrap_text

COLUMNS = (('No.', 44.0), ('Term', 150.0), ('Aliases', 110.0), ('Definition', 260.0), ('Scope', 110.0), ('Status', 104.0), ('Links', 230.0))
STATUSES = {'draft': '#d97706', 'approved': '#16a34a', 'deprecated': '#dc2626'}
FIELDS = ('id', 'definition', 'scope', 'source', 'note', 'status', 'replaced_by')
STEP = {13: 17, 12: 15, 11: 14}                    # the distance of two lines of the table, by the size of the text
SOFT = {'opacity': 0.75}
UNMATCHED = 'not in this glossary'
# not a rule of the notation: terms with several parents can multiply without end, and the host must not follow them for ever
MAX_LINES = 5000


def same(text: str) -> str:
    """Two texts are the same when they are equal ignoring capital letters and the spaces at both ends; the spaces inside count."""
    return text.strip().lower()


def word_list(value: Any) -> list[str]:
    return [w.strip() for w in s.text_of(value).split(';') if w.strip()]


def read(elements: Sequence[parse.Record], issues: c.Issues) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """The terms with their links matched, and the elements (identifier, text) that are no term."""
    terms: list[dict[str, Any]] = []
    others: list[tuple[str, str]] = []
    for e in elements:
        if e.role != 'object':
            continue
        x = s.metadata(e, 'x_term')
        kind, title = clean_text(x.get('kind')), c.own_title(e)
        if kind != 'term':
            if kind:
                issues.error('KIND', 'The kind "%s" is not term: the element is not counted' % kind, e.id)
            else:
                issues.missing('KIND', 'No kind is written (term): the element is not counted', e.id)
            others.append((e.id, c.joined([title, '(kind written: %s)' % kind if kind else '(no kind written)'], ' ')))
            continue
        term = {'key': e.id, 'number': 'T%d' % (len(terms) + 1), 'label': title.strip(), **{f: clean_text(x.get(f)) for f in FIELDS},
                'aliases': word_list(x.get('aliases'))}
        term['written'] = [(group, text) for group in ('broader', 'narrower', 'related') for text in word_list(x.get(group))]
        if term['replaced_by']:
            term['written'].append(('replaced by', term['replaced_by']))
        terms.append(term)
    names: dict[str, int] = {}
    for i, term in enumerate(terms):
        for name in (term['label'], term['id']):
            if name:
                names.setdefault(same(name), i)                                            # the first term in the order written wins
    for term in terms:
        term['links'] = [(group, text, names.get(same(text))) for group, text in term['written']]
        _check(term, terms, issues)
    _names(terms, issues)
    if not terms:
        issues.warning('EMPTY', 'No term is written')
    return terms, others


def _check(term: Mapping[str, Any], terms: Sequence[Mapping[str, Any]], issues: c.Issues) -> None:
    key, name, status = term['key'], term['label'] or term['number'], term['status']
    if status and status not in STATUSES:
        issues.error('STATUS', 'The status "%s" of "%s" is not draft, approved or deprecated' % (status, name), key)
    if not term['definition']:
        issues.warning('DEFINITION', 'The term "%s" has no definition' % name, key)
    if status == 'deprecated' and not term['replaced_by']:
        issues.warning('DEPRECATED', 'The deprecated term "%s" names no term that replaces it' % name, key)
    elif status != 'deprecated' and term['replaced_by']:
        issues.warning('DEPRECATED', 'The term "%s" is not deprecated and names a term that replaces it' % name, key)
    for group, text, to in term['links']:
        if to is None:
            issues.warning('LINK', 'The link "%s: %s" of "%s" matches no term' % (group, text, name), key)
        elif terms[to] is term:
            issues.warning('SELF', 'The link "%s: %s" goes from "%s" to itself' % (group, text, name), key)
    seen: set[str] = set()
    for alias in term['aliases']:
        if same(alias) in seen:
            issues.warning('ALIAS', 'The alias "%s" of "%s" is written again' % (alias, name), key)
        seen.add(same(alias))


def _names(terms: Sequence[Mapping[str, Any]], issues: c.Issues) -> None:
    """Labels written twice, and labels that are an alias of another term."""
    labels: set[str] = set()
    aliases: dict[str, set[str]] = defaultdict(set)
    for term in terms:
        for alias in term['aliases']:
            aliases[same(alias)].add(term['key'])
    for term in terms:
        label = same(term['label'])
        if not label:
            continue
        if label in labels:
            issues.warning('DUPLICATE', 'An earlier term has the label "%s"' % term['label'], term['key'])
        labels.add(label)
        if aliases.get(label, set()) - {term['key']}:
            issues.warning('DUPLICATE', 'The label "%s" is also an alias of another term' % term['label'], term['key'])


def family(terms: Sequence[Mapping[str, Any]]) -> tuple[list[set[int]], list[list[int]]]:
    """The parents and the children of every term, from the broader and the narrower links of both sides."""
    parents: list[set[int]] = [set() for _ in terms]
    for i, term in enumerate(terms):
        for group, _text, to in term['links']:
            if to is None or to == i:
                continue
            if group == 'broader':
                parents[i].add(to)
            elif group == 'narrower':
                parents[to].add(i)
    children: list[list[int]] = [[] for _ in terms]
    for i, above in enumerate(parents):
        for p in above:
            children[p].append(i)
    return parents, children


def outline(parents: Sequence[set[int]], children: Sequence[Sequence[int]], most: int = MAX_LINES) -> tuple[list[tuple[int, int, bool]], bool]:
    """The lines (term, depth, repeats), and whether the outline was stopped at ``most`` lines."""
    lines: list[tuple[int, int, bool]] = []
    reached: set[int] = set()

    def visit(root: int) -> bool:
        path: list[int] = []
        on_path: set[int] = set()
        waiting = [(root, 0)]
        while waiting:
            term, depth = waiting.pop()
            if len(lines) >= most:
                return False
            while len(path) > depth:
                on_path.discard(path.pop())
            repeats = term in on_path
            lines.append((term, depth, repeats))
            if not repeats:
                reached.add(term)
                path.append(term)
                on_path.add(term)
                waiting += [(child, depth + 1) for child in reversed(children[term])]
        return True

    roots: Iterable[int] = [i for i, above in enumerate(parents) if not above]
    whole_outline = all(visit(i) for i in roots)
    for i in range(len(parents)):
        if whole_outline and i not in reached:
            whole_outline = visit(i)
    return lines, not whole_outline


def _cycle(parents: Sequence[set[int]], children: Sequence[Sequence[int]]) -> bool:
    """Whether some terms are above themselves: what is left when every term with no parent is taken away, again and again."""
    left = [len(above) for above in parents]
    free = [i for i, n in enumerate(left) if not n]
    taken = 0
    while free:
        taken += 1
        for child in children[free.pop()]:
            left[child] -= 1
            if not left[child]:
                free.append(child)
    return taken < len(left)


def _hierarchy(terms: Sequence[Mapping[str, Any]], parents: Sequence[set[int]], children: Sequence[Sequence[int]], issues: c.Issues) -> None:
    if _cycle(parents, children):
        issues.warning('BROADER', 'The broader and narrower links form a cycle')
    for i, above in enumerate(parents):
        for p in sorted(above):
            if p > i and i in parents[p]:
                a, b = (terms[k]['label'] or terms[k]['number'] for k in (i, p))
                issues.warning('BROADER', '"%s" is both broader and narrower than "%s"' % (a, b), terms[i]['key'])


def caption(terms: Sequence[Mapping[str, Any]]) -> str:
    counts = [(status, sum(t['status'] == status for t in terms)) for status in STATUSES]
    said = ', '.join('%s %d' % pair for pair in counts if pair[1])
    links = [to for t in terms for _group, _text, to in t['links']]
    return '%s; %s, %d unmatched' % (c.joined([c.plural(len(terms), 'term'), said]), c.plural(len(links), 'link'), links.count(None))


class _Words:
    """A part of a cell that is wrapped text."""

    def __init__(self, text: str, size: int, **style: Any) -> None:
        self.text, self.size, self.style = text, size, style
        self.need: float = c.widest([text], size)

    def draw(self, x: float, y: float, room: float) -> tuple[list[c.Prim], float]:
        lines = wrap_text(self.text, room, self.size)
        return rows(lines, x, y + self.size, STEP[self.size], self.size, **self.style), STEP[self.size] * len(lines)


class _Chip:
    """The status: a white chip with a dot and the word."""

    def __init__(self, word: str) -> None:
        self.word, self.need = word, whole(word, 11) + 26.0

    def draw(self, x: float, y: float, room: float) -> tuple[list[c.Prim], float]:
        colour = STATUSES.get(self.word, GREY)
        dot = {'kind': 'ellipse', 'bounds': {'x': x + 6, 'y': y + 6, 'width': 8, 'height': 8}, 'paint': {'fill': colour, 'stroke': colour, 'stroke-width': 1}}
        return [s.rounded(x, y, self.need, 20, WHITE, colour, 10, 1.5), dot, s.label(self.word, x + 18, y + 14, 11, **BOLD)], 20.0


class _Loose:
    """A link that matches no term: a dashed box with the words that say so."""

    def __init__(self, text: str) -> None:
        self.text, self.need = text, widest([text], 12) + 8

    def draw(self, x: float, y: float, room: float) -> tuple[list[c.Prim], float]:
        lines = wrap_text(self.text, room - 8, 12)
        height = 22.0 + 15 * len(lines)
        return [s.rounded(x, y, room, height, WHITE, '#7b8aa0', 4, 1.5, DASH), *rows(lines, x + 4, y + 16, 15, 12),
                s.label(UNMATCHED, x + 4, y + 15 + 15 * len(lines), 11, **SOFT)], height + 2


def _cells(term: Mapping[str, Any], terms: Sequence[Mapping[str, Any]]) -> list[list[Any]]:
    links: list[Any] = []
    for group, text, to in term['links']:
        links.append(_Loose('%s: %s' % (group, text)) if to is None
                     else _Words(c.joined(['%s: %s' % (group, terms[to]['number']), terms[to]['label']], ' '), 12))
    small = [(head + term[field]) for head, field in (('Source: ', 'source'), ('Note: ', 'note')) if term[field]]
    return [[_Words(term['number'], 13, **BOLD)],
            [*([_Words(term['label'], 13, **BOLD)] if term['label'] else []), *([_Words(term['id'], 11, **SOFT)] if term['id'] else [])],
            [_Words(a, 12) for a in term['aliases']],
            [*([_Words(term['definition'], 12)] if term['definition'] else []), *(_Words(t, 11, **SOFT) for t in small)],
            [_Words(term['scope'], 12)] if term['scope'] else [],
            [_Chip(term['status'])] if term['status'] else [],
            links]


def _table(page: c.Page, terms: Sequence[Mapping[str, Any]], cells: Sequence[Sequence[Sequence[Any]]], widths: Sequence[float], wide: float, y: float) -> float:
    starts = [LEFT + sum(widths[:k]) for k in range(len(widths))]
    heads = [wrap_text(name, w - 12, 11) for (name, _), w in zip(COLUMNS, widths)]
    height = max(28.0, 12 + 14 * max(len(h) for h in heads))
    page.add(LEFT, y, wide, height, [p for x, w, lines in zip(starts, widths, heads)
                                     for p in (s.rounded(x, y, w, height, CELL, RULE, 4, 1), *rows(lines, x + 6, y + 17, 14, 11, **BOLD))])
    y += height
    for term, row in zip(terms, cells):
        drawn = []
        for x, w, parts in zip(starts, widths, row):
            prims: list[c.Prim] = []
            at = y + 6
            for part in parts:
                more, tall = part.draw(x + 6, at, w - 12)
                prims += more
                at += tall
            drawn.append((prims, at - y + 6))
        height = max(28.0, *(tall for _, tall in drawn))
        boxes = [s.rounded(x, y, w, height, CELL if k < 2 else WHITE, RULE, 4, 1) for k, (x, w) in enumerate(zip(starts, widths))]
        page.items.append(s.item(term['key'], (LEFT, y, wide, height), [*boxes, *(p for prims, _ in drawn for p in prims)]))
        y += height
    return y


def _band(page: c.Page, blocks: Sequence[tuple[str, int, int]], wide: float) -> float:
    """The band that names the glossary; gives its end."""
    prims: list[c.Prim] = []
    y = TOP + 8
    for text, size, step in blocks:
        lines = wrap_text(text, wide - 24, size)
        prims += rows(lines, LEFT + 12, y + size, step, size, **(BOLD if size == 16 else {}))
        y += step * len(lines) + 4
    end = y + 4
    page.add(LEFT, TOP, wide, end - TOP, [s.rounded(LEFT, TOP, wide, end - TOP, '#eff6ff', '#1d4ed8', 8, 1.5), *prims])
    return end


def _heading(page: c.Page, text: str, end: float, wide: float, none: bool = False) -> float:
    y = end + c.GAP
    height = 46.0 if none else 24.0
    page.add(LEFT, y, wide, height, [s.label(text, LEFT, y + 15, 15, **BOLD), *([s.label('none written', LEFT + 12, y + 38, 12, **SOFT)] if none else [])])
    return y + height


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    if not elements:
        return None
    issues = c.Issues('TERM', diagnostics, view)
    given = s.options(view)
    record, scope, note = (clean_text(given.get(name)) for name in ('term_record', 'term_scope', 'term_note'))
    if not record:
        issues.missing('RECORD', 'The glossary has no name (term_record)')
    terms, others = read(elements, issues)
    parents, children = family(terms)
    _hierarchy(terms, parents, children, issues)
    lines, stopped = outline(parents, children)
    if stopped:
        issues.warning('LIMIT', 'The outline of broader and narrower terms has more than %d lines: the first %d are drawn' % (MAX_LINES, MAX_LINES))

    cells = [_cells(t, terms) for t in terms]
    last = whole('T%d' % len(terms), 13)
    widths = [max([least, widest([name], 11) + 12, *(part.need + 12 for row in cells for part in row[k])]) for k, (name, least) in enumerate(COLUMNS)]
    widths[0] = max(widths[0], last + 12)
    number_w = last + 6
    texts = [terms[t]['label'] + (' (repeats)' if repeats else '') for t, _, repeats in lines]
    outline_w = max((20 * depth + number_w + widest([text], 12) for (_, depth, _), text in zip(lines, texts)), default=0.0)
    blocks = [(text, size, step) for text, size, step in ((record, 16, 20), ('Scope: ' + scope if scope else '', 13, 17), (note, 13, 17)) if text]
    wide = max([sum(widths), 360.0, outline_w + 24, *(widest([text], size) + 24 for text, size, _ in blocks)])

    page = c.Page(view)
    end = _band(page, blocks, wide) if blocks else TOP
    end = _heading(page, 'Terms', end, wide, not terms)
    if terms:
        end = _table(page, terms, cells, widths, wide, end)
    end = _heading(page, 'Broader and narrower', end, wide, not terms)
    for (term, depth, _), text in zip(lines, texts):
        x = LEFT + 20 * depth
        label = wrap_text(text, wide - 20 * depth - number_w, 12)
        height = 4.0 + 15 * max(1, len(label))
        page.add(LEFT, end, wide, height, [s.label(terms[term]['number'], x, end + 15, 13, **BOLD), *rows(label, x + number_w, end + 14, 15, 12)])
        end += height
    if others:
        end = _heading(page, 'Kind missing or unknown', end, wide)
        for key, text in others:
            label = wrap_text(text, wide - 24, 12)
            height = 4.0 + 15 * len(label)
            page.items.append(s.item(key, (LEFT, end, wide, height), rows(label, LEFT + 12, end + 14, 15, 12)))
            end += height
    said = caption(terms)
    width = s.estimate(said, 13) + 16
    page.add(LEFT, end + 24, width, 28.0, [s.rounded(LEFT, end + 24, width, 28, PALE, GREY, 6, 1), s.label(said, LEFT + 8, end + 43, 13, **SEMI)])
    return page.finish([e for e in elements if e.role == 'note'], wide)
