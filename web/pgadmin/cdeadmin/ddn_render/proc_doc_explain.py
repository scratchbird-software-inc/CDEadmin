##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Explanations, ``doc.explain@1`` (``rendering-doc-explain.md``, the rules in ``DOC-EXPLAIN-RULES.md``).

A question, its concepts, rationales and alternatives as titled blocks in the order written, the evidence linked to each claim as chips beside it, an evidence
map and plain checks of what is linked. It states what is linked, never whether it is true: nothing is weighed, and a diagram named by an evidence item is text
that is never opened."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from . import proc_doc_common as c
from . import proc_shared_lii as s
from .proc_doc_common import BOLD, CENTRE, DASH, GREY, LEFT, PALE, RULE, SEMI, TOP, WHITE, rows, whole, widest
from .proc_support import clean_text, widest_word, wrap_text

SECTIONS = ('concept', 'rationale', 'alternative')
CLAIMS = ('rationale', 'alternative')
FIELDS = ('text', 'id', 'source', 'diagram', 'note')
UNUSED = {'evidence': ('text',), 'question': ('id', 'source', 'diagram')}             # the fields a kind does not use; a section is as the question
COLOURS = {'concept': ('#dbeafe', '#1e3a5f', '#3b82f6'), 'rationale': ('#dcfce7', '#1a3d2b', '#16a34a'), 'alternative': ('#fef3c7', '#4a3410', '#d97706')}
MAX_SECTIONS, MAX_EVIDENCE = 30, 20
NO_LINK, HEADER = 'No evidence linked', 'Explanation: why, not how'
COMPUTED = ('A link is an assoc written from an evidence item to the rationale or alternative it supports. The counts are counts of the sections, the '
            'evidence items and those links '
            'that are written. Nothing is run, proved, graded or published; a diagram named in an evidence item is text only and is not opened.')


def _article(kind: str) -> str:
    return 'an evidence item' if kind == 'evidence' else 'an alternative' if kind == 'alternative' else 'a ' + kind


def _full(item: Mapping[str, Any]) -> str:
    """Everything an element that is not read says: its text and note, then the other fields in brackets."""
    rest = '; '.join('%s: %s' % (k, item[k]) for k in ('id', 'source', 'diagram') if item[k])
    return c.joined([c.joined([item['text'], item['note']], ' '), '[%s]' % rest if rest else ''], ' ')


def read(elements: Sequence[parse.Record], relations: Sequence[parse.Record], issues: c.Issues) -> dict[str, Any]:
    """The question, the sections, the evidence and the links that are read, and the lines of what is not."""
    inside = c.parents(elements)
    question: dict[str, Any] | None = None
    sections: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    lost: list[str] = []
    items: dict[str, dict[str, Any]] = {}
    ids: dict[str, str] = {}
    met = {'section': 0, 'evidence': 0}
    for e in elements:
        if e.role == 'note':
            continue
        x = s.metadata(e, 'x_explain')
        item = {'key': e.id, 'title': c.own_title(e), 'kind': clean_text(x.get('kind')), 'read': False, 'limit': False, 'links': [],
                **{f: clean_text(x.get(f)) for f in FIELDS}}
        items[e.id] = item
        kind, title = item['kind'], item['title'] or 'no title'
        if e.id in inside:
            issues.error('OUTSIDE', 'This element is written inside another element: it is not read', e.id)
            lost.append(c.joined(['Inside another element, not read', title, _full(item)]))
        elif not kind:
            issues.missing('KIND', 'No kind is written (question, concept, rationale, alternative or evidence): the element is not read', e.id)
            lost.append(c.joined(['No kind written', title, _full(item)]))
        elif kind != 'question' and kind != 'evidence' and kind not in SECTIONS:
            issues.error('KIND', 'The kind "%s" is not question, concept, rationale, alternative or evidence: the element is not read' % kind, e.id)
            lost.append(c.joined(['%s (kind written: %s)' % (title, kind), _full(item)]))
        elif kind == 'question':
            if not item['title']:
                issues.missing('QUESTION', 'The question has no title: it is not read', e.id)
                lost.append(c.joined(['A question with no title', _full(item)]))
            elif question is not None:
                issues.error('QUESTION', 'A second question is written: only the first is read', e.id)
                lost.append(c.joined(['Second question, not read', title, _full(item)]))
            else:
                question, item['read'] = item, True
        elif kind == 'evidence':
            met['evidence'] += 1
            if met['evidence'] > MAX_EVIDENCE:
                item['limit'] = True
                head = c.joined([item['id'], item['title'], '(source: %s)' % item['source'] if item['source'] else '',
                                 '(diagram: %s)' % item['diagram'] if item['diagram'] else ''], ' ')
                lost.append(c.joined(['Past the limit of %d evidence items, not read' % MAX_EVIDENCE, head, c.joined([item['text'], item['note']], ' ')]))
                continue
            for field, what in (('id', 'no id'), ('title', 'no statement (title)'), ('source', 'no source')):
                if not item[field]:
                    issues.missing('EVIDENCE', 'The evidence item has %s' % what, e.id)
            same = item['id'].lower()
            if same and same in ids:
                issues.error('EVIDENCE', 'Two evidence items have the id "%s"' % item['id'], e.id)
            ids.setdefault(same, e.id)
            item['read'] = True
            evidence.append(item)
        else:
            met['section'] += 1
            if met['section'] > MAX_SECTIONS:
                item['limit'] = True
                lost.append(c.joined(['Past the limit of %d sections, not read' % MAX_SECTIONS, title, _full(item)]))
                continue
            if not item['title']:
                issues.missing('SECTION', 'The %s has no title (its heading): it is not read' % kind, e.id)
                lost.append(c.joined([_article(kind).capitalize() + ' with no title', _full(item)]))
                continue
            if not item['text']:
                issues.missing('SECTION', 'The %s has no text' % kind, e.id)
            item['read'] = True
            sections.append(item)
        if item['read']:
            unused = '; '.join('%s: %s' % (f, item[f]) for f in UNUSED.get(kind, UNUSED['question']) if item[f])
            if unused:
                lost.append('Not used by %s, %s: %s' % (_article(kind), name_of(item), unused))
    for kind, limit, what in (('section', MAX_SECTIONS, 'sections'), ('evidence', MAX_EVIDENCE, 'evidence items')):
        if met[kind] > limit:
            issues.error('LIMIT', 'More than %d %s are written: the first %d are read' % (limit, what, limit))
    if question is None and items and not any(i['kind'] == 'question' and not i['title'] for i in items.values()):
        issues.missing('QUESTION', 'No question is written')
    if not sections:
        issues.warning('EMPTY', 'No concept, rationale or alternative is written')
    return {'question': question, 'sections': sections, 'evidence': evidence, 'items': items, 'lost': lost, **_links(relations, items, issues, lost)}


def name_of(item: Mapping[str, Any]) -> str:
    """How the lists name an element: an evidence item that is read by its id, every other element by its title."""
    if item['kind'] == 'evidence' and item['read']:
        return item['id'] or 'no id'
    return item['title'] or 'no title'


def _why(kind: str, a: Mapping[str, Any] | None, z: Mapping[str, Any] | None) -> str:
    """Why a link is not read, '' when it is."""
    if kind not in ('', 'supports'):
        return 'kind ' + kind
    ends = (a, z)
    if any(e is not None and e['limit'] for e in ends):
        return 'an end past the limit'
    if a is None or z is None or not a['read'] or not z['read']:
        return 'an end that is not read'
    if a['kind'] in CLAIMS and z['kind'] == 'evidence':
        return 'written from the claim to the evidence'
    if a['kind'] != 'evidence':
        return 'it does not start at an evidence item'
    if z['kind'] == 'concept':
        return 'a concept'
    return '' if z['kind'] in CLAIMS else 'it does not end at a rationale or an alternative'


def _links(relations: Sequence[parse.Record], items: Mapping[str, dict[str, Any]], issues: c.Issues, lost: list[str]) -> dict[str, Any]:
    links: list[dict[str, Any]] = []
    pairs: set[tuple[str, str]] = set()
    for r in relations:
        if r.role != 'assoc' or len(r.endpoints) < 2:
            continue
        x = s.metadata(r, 'x_explain')
        a, z = items.get(r.endpoints[0]), items.get(r.endpoints[1])
        text = c.joined([c.own_title(r), clean_text(x.get('note'))])
        names = '%s to %s' % tuple(name_of(i) if i else 'no title' for i in (a, z))
        why = _why(clean_text(x.get('kind')), a, z)
        if why:
            issues.error('LINK', 'The link %s is not read: %s' % (names, 'it ends at a concept' if why == 'a concept' else why), r.id)
        elif (a['key'], z['key']) in pairs:
            why = 'written twice'
            issues.warning('LINK', 'The link %s is written twice: it is read once' % names, r.id)
        if why:
            lost.append(c.joined(['Link left out (%s)' % why, names, text]))
            continue
        pairs.add((a['key'], z['key']))
        z['links'].append(a)
        a['links'].append(z)
        links.append({'names': names, 'text': text})
    return {'links': links, 'pairs': pairs}


class _Chips:
    """The chips of the evidence items: one width for all, the height of each."""

    def __init__(self, evidence: Sequence[Mapping[str, Any]], page: c.Page) -> None:
        self.page = page
        need = [max(widest([e['id'] or 'no id', e['title'] or 'no statement'], 12), widest_word(self._source(e), 11),
                    12 + widest_word(self._diagram(e), 11) if e['diagram'] else 0)
                for e in evidence]
        self.width = max([260.0, *(24 + n for n in need)])
        self.lines = {e['key']: self._cut(e) for e in evidence}

    @staticmethod
    def _source(e: Mapping[str, Any]) -> str:
        return 'Source: ' + e['source'] if e['source'] else 'source not written'

    @staticmethod
    def _diagram(e: Mapping[str, Any]) -> str:
        return 'Diagram: ' + e['diagram'] if e['diagram'] else ''

    def _cut(self, e: Mapping[str, Any]) -> tuple[list[str], list[str], list[str], list[str]]:
        room = self.width - 24
        return (wrap_text(e['id'] or 'no id', room, 12), wrap_text(e['title'] or 'no statement', room, 12), wrap_text(self._source(e), room, 11),
                wrap_text(self._diagram(e), self.width - 36, 11))

    def height(self, e: Mapping[str, Any]) -> float:
        ident, statement, source, diagram = self.lines[e['key']]
        return 6 + 15 * (len(ident) + len(statement)) + 2 + 14 * len(source) + (12 + 14 * len(diagram) if diagram else 0) + 6.0

    def stack(self, items: Sequence[Mapping[str, Any]]) -> float:
        return sum(self.height(e) for e in items) + 8 * (len(items) - 1) if items else 0.0

    def draw(self, items: Sequence[Mapping[str, Any]], x: float, y: float) -> None:
        for e in items:
            ident, statement, source, diagram = self.lines[e['key']]
            height = self.height(e)
            at = y + 6
            prims = [s.rounded(x, y, self.width, height, c.CELL, GREY, 6, 1.5), *rows(ident, x + 12, at + 12, 15, 12, **BOLD)]
            at += 15 * len(ident)
            prims += rows(statement, x + 12, at + 12, 15, 12)
            at += 15 * len(statement) + 2
            prims += rows(source, x + 12, at + 11, 14, 11)
            at += 14 * len(source) + 4
            if diagram:
                prims += [s.rounded(x + 12, at, self.width - 24, 8 + 14 * len(diagram), WHITE, RULE, 4, 1, DASH), *rows(diagram, x + 18, at + 15, 14, 11)]
            self.page.add(x, y, self.width, height, prims)
            y += height + 8


def _header(page: c.Page, question: Mapping[str, Any] | None, caption: str, width: float) -> float:
    title = wrap_text(question['title'] if question else 'No question written', width - 24, 16)
    text = wrap_text(question['text'], width - 24, 12) if question else []
    height = 8 + 15 + 4 + 21 * len(title) + (2 + 15 * len(text) if text else 0) + 4 + 14 + 8.0
    y = TOP + 27
    prims = [s.rounded(LEFT, TOP, width, height, PALE, GREY, 6, 1), s.label(HEADER, LEFT + 12, TOP + 20, 12, **BOLD),
             *rows(title, LEFT + 12, y + 16, 21, 16, **(BOLD if question else {'font-weight': 400}))]
    y += 21 * len(title)
    if text:
        prims += rows(text, LEFT + 12, y + 14, 15, 12)
        y += 2 + 15 * len(text)
    prims.append(s.label(caption, LEFT + 12, y + 15, 11))
    page.add(LEFT, TOP, width, height, prims)
    return TOP + height


def _blocks(page: c.Page, sections: Sequence[Mapping[str, Any]], chips: _Chips, width: float, end: float) -> float:
    for item in sections:
        y = end + c.GAP
        light, deep, line = COLOURS[item['kind']]
        word = item['kind'].capitalize()
        heading, text = wrap_text(item['title'], width - 30, 13), wrap_text(item['text'] or 'text not written', width - 30, 12)
        bare = item['kind'] in CLAIMS and not item['links']
        need = 26 + 17 * len(heading) + 4 + 15 * len(text) + (18 if bare else 0) + 8.0
        height = max(need, chips.stack(item['links']))
        x, at = LEFT + 18, y + 26
        prims = [s.rounded(LEFT, y, width, height, WHITE, RULE, 6, 1.5), s.box(LEFT, y + 1, 6, height - 2, line, line, 1),
                 s.rounded(x, y + 6, whole(word, 11) + 12, 16, page.shade(light, deep), line, 8, 1), s.label(word, x + 6, y + 18, 11, **BOLD),
                 *rows(heading, x, at + 13, 17, 13, **BOLD)]
        at += 17 * len(heading) + 4
        prims += rows(text, x, at + 12, 15, 12)
        if bare:
            prims.append(s.label(NO_LINK, x, at + 15 * len(text) + 15, 11, **BOLD))
        page.add(LEFT, y, width, height, prims)
        chips.draw(item['links'], LEFT + width + 24, y)
        end = y + height
    return end


def _map(page: c.Page, claims: Sequence[Mapping[str, Any]], evidence: Sequence[Mapping[str, Any]], pairs: set[tuple[str, str]],
         end: float) -> tuple[float, float]:
    """The evidence map; gives its end and its width."""
    names = ['%s: %s' % (i['kind'].capitalize(), i['title']) for i in claims]
    heads = [*(e['id'] or 'no id' for e in evidence), 'Linked']
    totals = [*(len(e['links']) for e in evidence), len(pairs)]
    name_w = max(200.0, 12 + max(widest([*names, 'Claims'], 12), widest_word('Claim', 11)))
    numbers = [*totals, *(len(i['links']) for i in claims)]
    cell_w = max(56.0, 12 + max(widest(heads, 11), whole('linked', 11), max(whole(str(n), 12) for n in numbers)))
    width = name_w + cell_w * len(heads)
    title = 'Evidence map: claims by evidence'
    y = end + 24
    page.add(LEFT, y, whole(title, 13), 15.0, [s.label(title, LEFT, y + 13, 13, **BOLD)])
    y += 21
    height = max(24.0, 12 + 14 * c.most_lines(heads, cell_w - 12, 11))
    prims = [s.rounded(LEFT, y, name_w, height, c.CELL, RULE, 4, 1), s.label('Claim', LEFT + 6, y + 17, 11, **BOLD)]
    for k, head in enumerate(heads):
        x = LEFT + name_w + cell_w * k
        prims += [s.rounded(x, y, cell_w, height, c.CELL, RULE, 4, 1),
                  *rows(wrap_text(head, cell_w - 12, 11), x + cell_w / 2, y + 17, 14, 11, **CENTRE, **BOLD)]
    page.add(LEFT, y, width, height, prims)
    y += height
    heavy = page.shade('#e2e8f0', '#16233a')
    for item, name in [*zip(claims, names), (None, 'Claims')]:
        lines = wrap_text(name, name_w - 12, 12)
        height = max(28.0, 12 + 15 * len(lines))
        look = (WHITE, RULE, 4, 1) if item else (heavy, GREY, 4, 1.5)
        prims = [s.rounded(LEFT, y, name_w, height, *look), *rows(lines, LEFT + 6, y + 18, 15, 12, **(SEMI if item else BOLD))]
        for k in range(len(heads)):
            x = LEFT + name_w + cell_w * k
            linked = item is not None and k < len(evidence) and (evidence[k]['key'], item['key']) in pairs
            prims.append(s.rounded(x, y, cell_w, height, page.shade('#dbeafe', '#1e3a5f'), '#3b82f6', 4, 1) if linked
                         else s.rounded(x, y, cell_w, height, *look))
            text = 'linked' if linked else str(totals[k]) if item is None else str(len(item['links'])) if k == len(evidence) else ''
            if text:
                prims.append(s.label(text, x + cell_w / 2, y + height / 2 + 4, 11 if linked else 12, **CENTRE, **BOLD))
        page.add(LEFT, y, width, height, prims)
        y += height
    return y, width


def _count(name: str, names: Sequence[str]) -> str:
    return '%s: %d%s' % (name, len(names), ' (%s)' % '; '.join(names) if names else '')


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    if not elements:
        return None
    found = read(elements, relations, c.Issues('EXPLAIN', diagnostics, view))
    question, sections, evidence = found['question'], found['sections'], found['evidence']
    page = c.Page(view)
    chips = _Chips(evidence, page)
    claims = [i for i in sections if i['kind'] in CLAIMS]
    bare, loose = [i for i in claims if not i['links']], [e for e in evidence if not e['links']]
    block_w = max([440.0, *(30 + max(widest_word(i['title'], 13), widest_word(i['text'] or 'text not written', 12), whole(i['kind'].capitalize(), 11) + 12,
                                     widest_word(NO_LINK, 11))
                            for i in sections)])
    page_w = max(block_w + 24 + chips.width if found['links'] else block_w, 24 + widest_word(question['title'] if question else 'No question written', 16),
                 24 + widest_word(question['text'], 12) if question and question['text'] else 0.0)
    caption = ', '.join((c.plural(len(sections), 'section'), c.plural(len(evidence), 'evidence item'), c.plural(len(found['links']), 'link')))
    end = _blocks(page, sections, chips, block_w, _header(page, question, caption, page_w))
    if loose:
        y = end + c.GAP
        heading = 'Evidence linked to no claim'
        page.add(LEFT, y, whole(heading, 13), 15.0, [s.label(heading, LEFT, y + 13, 13, **BOLD)])
        chips.draw(loose, LEFT, y + 21)
        end = y + 21 + chips.stack(loose)
    map_w = 0.0
    if claims:
        end, map_w = _map(page, claims, evidence, found['pairs'], end)
    wide = max(page_w, map_w, chips.width if loose else 0.0)
    notes = [c.joined(['Question' if i['kind'] == 'question' else name_of(i), i['note']]) for i in found['items'].values() if i['read'] and i['note']]
    notes += [c.joined(['Link ' + link['names'], link['text']]) for link in found['links'] if link['text']]
    checks = [_count('Claims with no evidence linked', [i['title'] for i in bare]), _count('Evidence linked to no claim', [name_of(e) for e in loose]),
              'These checks state what is linked, not whether it is true.']
    page.lists((('Checks', checks), ('How this was computed', [COMPUTED]), ('Notes', notes), ('Not drawn', found['lost'])), end, wide)
    return page.finish([e for e in elements if e.role == 'note'], wide)
