##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Reference documentation, ``doc.reference@1`` (``rendering-doc-reference.md``, the rules in ``DOC-REFERENCE-RULES.md``).

Sections of entries that the author wrote or pasted: a contents table that counts them, then a sheet for each section with the name, type, definition, default,
constraint and since of each entry. The options ``include`` and ``order`` choose the entries and their order. Nothing is read from a schema, a program or a
database."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CELL, CENTRE, GREY, LEFT, RULE, SEMI, TOP, WHITE, rows, whole, widest
from .proc_support import clean_text, widest_word, wrap_text

MAX_ENTRIES = 120
COLUMNS = (('name', 'Name', 110.0), ('type', 'Type', 72.0), ('definition', 'Definition', 260.0), ('default', 'Default', 72.0),
           ('constraint', 'Constraint', 140.0), ('since', 'Since', 64.0))
ABSENT = {'name': 'no name', 'type': 'no type', 'definition': 'no definition'}
COUNTS = ('Entries', 'No definition', 'Duplicate names')
MARK = 'duplicate name'
COMPUTED = ('How this was computed: entries are counted as written; a name is a duplicate when an earlier entry of the same section has the same name '
            'ignoring capital letters and extra '
            'spaces. Nothing is read from a schema or a program, and nothing here says that an entry is right or complete.')
SELECTED = ' Selected entries are those whose name is in the include option, ignoring capital letters and extra spaces; the others are not drawn.'
SORTED = ' Alphabetical order compares the names ignoring capital letters, character by character; entries with the same name stay in the order written.'


def options(view: parse.Record, issues: c.Issues) -> tuple[dict[str, str], str]:
    """The names to draw (folded, with the name as written; empty for every entry) and the order word."""
    given = s.options(view)
    include, order = given.get('include'), given.get('order')
    names: dict[str, str] = {}
    if isinstance(include, str):
        names = {c.fold(n): ' '.join(n.split()) for n in reversed(include.split(';')) if n.strip()}
        names = dict(reversed(names.items()))
    elif include is not None:
        issues.error('OPTION', 'The option include is not a text of names separated by semicolons: it is not used')
    word = c.fold(order) if isinstance(order, str) else ''
    if order is not None and word not in ('', 'authored', 'alphabetical'):
        issues.error('OPTION', 'The order "%s" is not authored or alphabetical: the order written is used' % order)
    elif order is not None and not isinstance(order, str):
        issues.error('OPTION', 'The option order is not one of the words authored and alphabetical: the order written is used')
    return names, word if word == 'alphabetical' else 'authored'


def read(elements: Sequence[parse.Record], names: Mapping[str, str], order: str, issues: c.Issues) -> dict[str, Any]:
    """The sections with the entries that are read and those that are drawn, and the lines of what is not."""
    held, nested = c.parents(elements, 'container'), c.parents(elements, 'object')
    sections: dict[str, dict[str, Any]] = {}
    waiting: dict[str, list[dict[str, Any]]] = {}
    lost: list[str] = []
    for e in elements:
        x = s.metadata(e, 'x_refdoc')
        kind, title = clean_text(x.get('kind')), c.own_title(e)
        if e.role == 'container':
            sections[e.id] = {'key': e.id, 'name': title, 'note': clean_text(x.get('note')), 'read': [], 'drawn': []}
            if kind not in ('', 'section'):
                issues.error('SECTION', 'The kind "%s" of a container is not section' % kind, e.id)
            if not title:
                issues.missing('SECTION', 'The section has no title', e.id)
            if e.id in held:
                issues.error('OUTSIDE', 'This section is written inside another section', e.id)
        elif e.role == 'object':
            name = title or ABSENT['name']
            if kind not in ('', 'entry'):
                issues.error('KIND', 'The kind "%s" is not entry: the element is not read' % kind, e.id)
                lost.append('%s (kind written: %s)' % (name, kind))
                continue
            if not kind:
                issues.missing('KIND', 'No kind is written (entry)', e.id)
            if e.id in nested:
                issues.error('OUTSIDE', 'This entry is written inside another entry', e.id)
            if e.id in held:
                waiting.setdefault(held[e.id].id, []).append({'key': e.id, 'name': title, **{f: clean_text(x.get(f)) for f in ('type', 'definition', 'default',
                                                                                                                               'constraint', 'since', 'note')}})
                continue
            if kind and e.id not in nested:
                issues.error('OUTSIDE', 'This entry is written outside every section: it is not read', e.id)
            lost.append(('Outside every section, not read as an entry: ' if kind else 'No kind written and outside every section: ') + name)
    count = 0
    found: set[str] = set()
    for key, section in sections.items():
        seen: set[str] = set()
        for entry in waiting.get(key, ()):
            count += 1
            if count > MAX_ENTRIES:
                lost.append('Over the limit of %d entries, not drawn: %s, %s' % (MAX_ENTRIES, section['name'] or 'no title', entry['name'] or ABSENT['name']))
                continue
            entry['same'] = same = c.fold(entry['name'])
            entry['repeat'] = bool(same) and same in seen
            seen.add(same)
            found.add(same)
            _check(entry, issues)
            section['read'].append(entry)
        section['drawn'] = [e for e in section['read'] if not names or e['same'] in names]
        if order == 'alphabetical':
            section['drawn'].sort(key=lambda e: e['same'].encode('utf-16-be'))            # by code unit, as the chapter says; a stable sort
        if not waiting.get(key):
            issues.warning('EMPTY', 'The section has no entry', key)
    if count > MAX_ENTRIES:
        issues.error('LIMIT', 'More than %d entries are written: the first %d are read' % (MAX_ENTRIES, MAX_ENTRIES))
    if not sections:
        issues.warning('EMPTY', 'No section is written')
    for same, name in names.items():
        if same not in found:
            issues.error('OPTION', 'The option include names "%s", which is no entry' % name)
            lost.append('include names no entry: ' + name)
    return {'sections': list(sections.values()), 'lost': lost}


def _check(entry: Mapping[str, Any], issues: c.Issues) -> None:
    for field, code, what in (('name', 'ENTRY', 'name (the title)'), ('type', 'ENTRY', 'type'), ('definition', 'DEFINITION', 'definition')):
        if not entry[field]:
            issues.missing(code, 'The entry has no ' + what, entry['key'])
    if entry['repeat']:
        issues.error('DUPLICATE', 'An earlier entry of this section has the name "%s"' % entry['name'], entry['key'])


def _text(entry: Mapping[str, Any], field: str) -> str:
    return entry[field] or ABSENT.get(field, '')


def _numbers(sections: Sequence[Mapping[str, Any]], selecting: bool) -> list[str]:
    """The three counts of one section, or of all of them together."""
    drawn = [e for x in sections for e in x['drawn']]
    total = sum(len(x['read']) for x in sections)
    return ['%d of %d' % (len(drawn), total) if selecting else str(len(drawn)), str(sum(not e['definition'] for e in drawn)),
            str(sum(e['repeat'] for e in drawn))]


def _contents(page: c.Page, sections: Sequence[Mapping[str, Any]], selecting: bool, end: float) -> tuple[float, float]:
    """The contents table; gives its end and its width."""
    table = [(x['name'] or 'no title', _numbers([x], selecting)) for x in sections] + [('All sections', _numbers(sections, selecting))]
    name_w = max(120.0, 12 + max(widest([n for n, _ in table], 12), widest_word('Section', 11)))
    cell_w = max(72.0, 12 + max(widest(COUNTS, 11), max(whole(n, 12) for _, numbers in table for n in numbers)))
    width = name_w + cell_w * len(COUNTS)
    y = end + c.GAP
    page.add(LEFT, y, whole('Contents', 13), 15.0, [s.label('Contents', LEFT, y + 13, 13, **BOLD)])
    y += 21
    height = max(24.0, 12 + 14 * c.most_lines(COUNTS, cell_w - 12, 11))
    prims = [s.rounded(LEFT, y, name_w, height, CELL, RULE, 4, 1), s.label('Section', LEFT + 6, y + 17, 11, **BOLD)]
    for k, head in enumerate(COUNTS):
        x = LEFT + name_w + cell_w * k
        prims += [s.rounded(x, y, cell_w, height, CELL, RULE, 4, 1), *rows(wrap_text(head, cell_w - 12, 11), x + cell_w / 2, y + 17, 14, 11, **CENTRE, **BOLD)]
    page.add(LEFT, y, width, height, prims)
    y += height
    for i, (name, numbers) in enumerate(table):
        last = i == len(sections)
        look = (page.shade('#e2e8f0', '#16233a'), GREY, 4, 1.5) if last else (WHITE, RULE, 4, 1)
        lines = wrap_text(name, name_w - 12, 12)
        height = max(28.0, 12 + 15 * len(lines))
        prims = [s.rounded(LEFT, y, name_w, height, *look), *rows(lines, LEFT + 6, y + 18, 15, 12, **(BOLD if last else SEMI))]
        for k, number in enumerate(numbers):
            x = LEFT + name_w + cell_w * k
            prims += [s.rounded(x, y, cell_w, height, *look), s.label(number, x + cell_w / 2, y + height / 2 + 4, 12, **CENTRE, **(BOLD if last else {}))]
        page.add(LEFT, y, width, height, prims)
        y += height
    return y, width


def _widths(sections: Sequence[Mapping[str, Any]]) -> list[float]:
    """One set of column widths for every sheet, so that the sheets align."""
    drawn = [e for x in sections for e in x['drawn']]
    out = []
    for field, head, least in COLUMNS:
        need = max(widest_word(head, 11), widest([_text(e, field) for e in drawn], 12))
        if field == 'name' and any(e['repeat'] for e in drawn):
            need = max(need, widest_word(MARK, 11))
        out.append(max(least, 12 + need))
    return out


def _sheet(page: c.Page, section: Mapping[str, Any], widths: Sequence[float], selecting: bool, y: float) -> float:
    width = sum(widths)
    title = wrap_text(section['name'] or 'no title', width - 24, 13)
    count = '%d of %d entries selected' % (len(section['drawn']), len(section['read'])) if selecting else c.plural(len(section['drawn']), 'entry', 'entries')
    height = 26.0 + 17 * len(title)
    page.add(LEFT, y, width, height,
             [s.rounded(LEFT, y, width, height, page.shade('#e2e8f0', '#16233a'), GREY, 4, 1.5), *rows(title, LEFT + 12, y + 19, 17, 13, **BOLD),
                                      s.label(count, LEFT + 12, y + 17 + 17 * len(title), 11)])
    y += height
    starts = [LEFT + sum(widths[:k]) for k in range(len(widths))]
    page.add(LEFT, y, width, 24.0, [p for (_, head, _), x, w in zip(COLUMNS, starts, widths)
                                    for p in (s.rounded(x, y, w, 24, CELL, RULE, 4, 1), s.label(head, x + 6, y + 17, 11, **BOLD))])
    y += 24
    if not section['drawn']:
        text = 'no entry selected' if section['read'] else 'no entry'
        page.add(LEFT, y, width, 28.0, [s.rounded(LEFT, y, width, 28, WHITE, RULE, 4, 1), s.label(text, LEFT + 6, y + 18, 12)])
        return y + 28
    for entry in section['drawn']:
        lines = [wrap_text(_text(entry, field), w - 12, 12) for (field, _, _), w in zip(COLUMNS, widths)]
        mark = wrap_text(MARK, widths[0] - 12, 11) if entry['repeat'] else []
        height = max(28.0, 12 + max(15 * len(lines[0]) + 14 * len(mark), *(15 * len(x) for x in lines[1:])))
        prims: list[c.Prim] = []
        for k, (field, _, _) in enumerate(COLUMNS):
            wrong = field in ABSENT and not entry[field] or field == 'name' and entry['repeat']
            prims += [s.rounded(starts[k], y, widths[k], height, page.shade('#fee2e2', '#5b1f1f') if wrong else WHITE, RULE, 4, 1),
                      *rows(lines[k], starts[k] + 6, y + 18, 15, 12, **(BOLD if k == 0 else {}))]
            if k == 0:
                prims += rows(mark, starts[0] + 6, y + 6 + 15 * len(lines[0]) + 11, 14, 11)
        page.add(LEFT, y, width, height, prims)
        y += height
    return y


def _notes(sections: Sequence[Mapping[str, Any]]) -> list[str]:
    out = ['%s: %s' % (x['name'] or 'a section with no title', x['note']) for x in sections if x['note']]
    return out + ['%s, %s: %s' % (x['name'] or 'a section with no title', e['name'] or ABSENT['name'], e['note']) for x in sections for e in x['drawn']
                  if e['note']]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    if not elements:
        return None
    issues = c.Issues('REFDOC', diagnostics, view)
    names, order = options(view, issues)
    found = read(elements, names, order, issues)
    sections = found['sections']
    page = c.Page(view)
    drawn, total = sum(len(x['drawn']) for x in sections), sum(len(x['read']) for x in sections)
    caption_w = page.caption(', '.join((c.plural(len(sections), 'section'),
                                        '%d of %d entries selected' % (drawn, total) if names else c.plural(total, 'entry', 'entries'), 'order ' + order)))
    wide = max(caption_w, 360.0)
    end = TOP + 56
    if sections:
        end, contents_w = _contents(page, sections, bool(names), TOP + 28)
        widths = _widths(sections)
        wide = max(wide, contents_w, sum(widths))
        for k, section in enumerate(sections):
            end = _sheet(page, section, widths, bool(names), end + (c.GAP if k else 24))
    lines = wrap_text(COMPUTED + (SELECTED if names else '') + (SORTED if order == 'alphabetical' else ''), wide - 24, 11)
    page.add(LEFT, end + c.GAP, wide, 14.0 * len(lines), rows(lines, LEFT + 12, end + c.GAP + 11, 14, 11))
    page.lists((('Notes', _notes(sections)), ('Not drawn', found['lost'])), end + c.GAP + 14 * len(lines), wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
