##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""BIM information requirements, ``bim.requirements@1`` (``BIM-REQUIREMENTS-RULES.md`` and ``rendering-bim-requirements.md``).

Each specification is a block with its applicability and requirement facets as cards; the results somebody else supplied stand in a table. No model is checked
and no file is read: the only derived number is passed = checked - failed of each result."""

from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, make_issue, wrap_text

VERSIONS = ('IFC2X3', 'IFC4', 'IFC4X3')
SIDES = (('applicability', 'Applicability'), ('requirement', 'Requirements'))
CARDINALITY = {'required': '#16a34a', 'optional': '#94a3b8', 'prohibited': '#dc2626'}
APPLICABILITY, UNREAD = '#3b82f6', '#94a3b8'
# the word of each facet type and its parameters in the order drawn; True marks one that must be written
TYPES: dict[str, tuple[str, tuple[tuple[str, bool], ...]]] = {
    'entity': ('Entity', (('name', True), ('predefined_type', False))),
    'attribute': ('Attribute', (('name', True), ('value', False))),
    'classification': ('Classification', (('value', True), ('system', False))),
    'property': ('Property', (('property_set', True), ('name', True), ('value', False), ('data_type', False))),
    'material': ('Material', (('value', False),)),
    'partof': ('Part of', (('entity', True), ('relation', False)))}
PARAMETERS = tuple(dict.fromkeys(name for _, used in TYPES.values() for name, _ in used))
DESCRIBED = ('kind', 'side', 'facet_type', *PARAMETERS, 'cardinality', 'spec', 'checker', 'checked', 'failed', 'note')
MAX_SPECS, MAX_FACETS, MAX_RESULTS = 20, 12, 60
MISSING = 'not written'
HEADS = ('Specification', 'Result', 'Checker', 'Checked', 'Failed', 'Passed')
STATEMENT = 'Result supplied; not checked here. Passed is checked minus failed.'
NO_RESULT = 'No result written for this specification'


def _label(name: str) -> str:
    return name.replace('_', ' ')


def describe(x: Mapping[str, Any]) -> str:
    """Everything that is written on an element: its title, then each field with its label."""
    return ', '.join([*([x['title']] if x['title'] else []), *('%s %s' % (_label(n), x[n]) for n in DESCRIBED if x[n])]) or 'Untitled'


def _noted(text: str, note: str) -> str:
    return '%s: %s' % (text, note) if note else text


def caption(result: Mapping[str, Any]) -> str:
    specs = result['specs']
    facets = sum(len(sp['sides'][side]) for sp in specs for side, _ in SIDES)
    return ', '.join((r.plural(len(specs), 'specification'), r.plural(facets, 'facet'), r.plural(len(result['results']), 'result')))


class _Reader:
    """The checks: what is read, what is left out (``left_out``) and the issues."""

    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.left_out: list[str] = []

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-IDS-' + code, message, key, **flags))

    def objects(self, objects: Sequence[Mapping[str, Any]], specs: Mapping[str, Any]) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
        """The facets of each specification and the results; any other object is listed."""
        facets: dict[str, list[dict[str, Any]]] = {}
        results: list[dict[str, Any]] = []
        for o in objects:
            x = {'key': o['key'], 'title': clean_text(o.get('title')), **{n: clean_text(o.get(n)) for n in DESCRIBED}}
            home, kind = o.get('holder') if o.get('holder') in specs else None, x['kind']
            wanted = 'facet' if home else 'result'
            if o.get('inner'):
                self.issue('OUTSIDE', 'An object stands inside an object and is not read', x['key'], error=True)
                self.left_out.append('Inside an object, not read: ' + describe(x))
            elif not kind:
                self.issue('KIND', 'This element has no kind (%s is needed here) and is not read' % wanted, x['key'], incomplete=True)
                self.left_out.append('No kind written: ' + describe(x))
            elif kind == 'result' and home:
                self.issue('OUTSIDE', 'A result stands inside a specification and is not read', x['key'], error=True)
                self.left_out.append('Inside a specification, not read as a result: ' + describe(x))
            elif kind == 'facet' and not home:
                self.issue('OUTSIDE', 'A facet stands outside every specification and is not read', x['key'], error=True)
                self.left_out.append('Outside every specification, not read as a facet: ' + describe(x))
            elif kind != wanted:
                self.issue('KIND', 'The kind "%s" is not read here: it must be %s' % (kind, wanted), x['key'], error=True)
                self.left_out.append('Kind not read: ' + describe(x))
            elif home:
                facets.setdefault(home, []).append(x)
            else:
                results.append(x)
        return facets, results

    def specs(self, specs: Sequence[Mapping[str, Any]], facets: Mapping[str, list[dict[str, Any]]], nested: set[str]) -> list[dict[str, Any]]:
        read: list[dict[str, Any]] = []
        titles: set[str] = set()
        identifiers: set[str] = set()
        beyond = False
        for raw in specs:
            sp = {'key': raw['key'], 'title': clean_text(raw.get('title')),
                  **{n: clean_text(raw.get(n)) for n in ('kind', 'ifc_version', 'identifier', 'description', 'note')}}
            key, name = sp['key'], r.squeeze(sp['title'])
            if sp['kind'] not in ('', 'spec'):
                self.issue('KIND', 'The kind of a specification must be spec, not %s' % sp['kind'], key, error=True)
            if key in nested:
                self.issue('OUTSIDE', 'A specification stands inside a specification: it is read as one of its own', key, error=True)
            out = ''
            if not name:
                self.issue('SPEC', 'A specification has no title and is left out', key, incomplete=True)
                out = 'A specification with no title'
            elif name in titles:
                self.issue('SPEC', 'Two specifications have the title "%s": the second is left out' % sp['title'], key)
                out = 'Specification left out (same title as another): ' + sp['title']
            elif len(read) == MAX_SPECS:
                if not beyond:
                    self.issue('LIMIT', 'More than %d specifications: the others are listed under the picture' % MAX_SPECS, key, error=True)
                beyond = True
                out = 'Specification beyond the %d drawn, left out: %s' % (MAX_SPECS, sp['title'])
            if out:
                self.left_out.append(_noted(out, sp['note']) + ('. Description: ' + sp['description'] if sp['description'] else ''))
                self.left_out += ['In the specification left out: ' + describe(x) for x in facets.get(key, ())]
                continue
            titles.add(name)
            if not sp['ifc_version']:
                self.issue('SPEC', 'This specification has no IFC version', key, incomplete=True)
            elif sp['ifc_version'] not in VERSIONS:
                self.issue('SPEC', 'The IFC version "%s" is not one of %s' % (sp['ifc_version'], ', '.join(VERSIONS)), key, error=True)
            identifier = r.same(sp['identifier'])
            if identifier and identifier in identifiers:
                self.issue('SPEC', 'The identifier "%s" is used by another specification' % sp['identifier'], key, error=True)
            identifiers.add(identifier)
            sp['sides'] = self.facets(sp, facets.get(key, ()))
            if not sp['sides']['applicability']:
                self.issue('SPEC', 'This specification has no applicability facet', key, incomplete=True)
            if not sp['sides']['requirement']:
                self.issue('SPEC', 'This specification has no requirement facet', key)
            read.append(sp)
        return read

    def facets(self, spec: Mapping[str, Any], facets: Sequence[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        sides: dict[str, list[dict[str, Any]]] = {side: [] for side, _ in SIDES}
        full: set[str] = set()
        for x in facets:
            key, side = x['key'], x['side']
            for name, words in (('side', tuple(sides)), ('facet_type', tuple(TYPES))):
                if not x[name]:
                    self.issue('FACET', 'This facet has no %s and is left out' % _label(name), key, incomplete=True)
                elif x[name] not in words:
                    self.issue('FACET', 'The %s "%s" is not one of %s; the facet is left out' % (_label(name), x[name], ', '.join(words)), key, error=True)
            if side not in sides or x['facet_type'] not in TYPES:
                self.left_out.append('Facet not placed (side or type not read): ' + describe(x))
                continue
            if len(sides[side]) == MAX_FACETS:
                if side not in full:
                    self.issue('LIMIT', 'More than %d facets on the %s side: the others are listed under the picture' % (MAX_FACETS, side), spec['key'],
                               error=True)
                full.add(side)
                self.left_out.append('Facet beyond the %d drawn on the %s side of %s, not drawn: %s' % (MAX_FACETS, side, spec['title'], describe(x)))
                continue
            word, used = TYPES[x['facet_type']]
            x['params'] = [(name, x[name] or MISSING) for name, needed in used if x[name] or needed]
            for name, needed in used:
                if needed and not x[name]:
                    self.issue('FACET', 'This facet has no %s' % _label(name), key, incomplete=True)
            known = {name for name, _ in used}
            for name in PARAMETERS:
                if x[name] and name not in known:
                    self.issue('FACET', 'The parameter %s is not used by a facet of the type %s' % (_label(name), x['facet_type']), key, error=True)
                    self.left_out.append('Parameter not used by a %s facet, not drawn: %s %s (%s)' % (word, _label(name), x[name], spec['title']))
            if side == 'applicability':
                if x['cardinality']:
                    self.issue('CARDINALITY', 'An applicability facet has no cardinality', key, error=True)
                    self.left_out.append('Cardinality not drawn on an applicability facet: %s (%s, %s)' % (x['cardinality'], spec['title'], word))
            elif not x['cardinality']:
                self.issue('CARDINALITY', 'This requirement facet has no cardinality', key, incomplete=True)
            elif x['cardinality'] not in CARDINALITY:
                self.issue('CARDINALITY', 'The cardinality "%s" is not one of %s' % (x['cardinality'], ', '.join(CARDINALITY)), key, error=True)
            sides[side].append(x)
        return sides

    def results(self, results: Sequence[dict[str, Any]], specs: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        by_title = {r.squeeze(sp['title']): sp for sp in specs}
        read: list[dict[str, Any]] = []
        beyond = False
        for x in results:
            key, spec = x['key'], by_title.get(r.squeeze(x['spec']))
            good = spec is not None
            if not x['spec']:
                self.issue('RESULT', 'This result names no specification and is left out', key, incomplete=True)
            elif spec is None:
                self.issue('RESULT', '"%s" is not a specification that is drawn; the result is left out' % x['spec'], key, error=True)
            numbers = {}
            for name in ('checked', 'failed'):
                if not x[name]:
                    self.issue('RESULT', 'This result has no %s number and is left out' % name, key, incomplete=True)
                elif re.fullmatch('[0-9]{1,400}', x[name]) is None:
                    self.issue('RESULT', 'The %s number "%s" is not a whole number that is not negative; the result is left out' % (name, x[name]), key,
                               error=True)
                else:
                    numbers[name] = int(x[name])
            if len(numbers) == 2 and numbers['failed'] > numbers['checked']:
                self.issue('RESULT', 'More failed (%s) than checked (%s); the result is left out' % (x['failed'], x['checked']), key, error=True)
                good = False
            line = _noted('%s, %s, checked %s, failed %s' % (x['spec'] or 'no specification', x['title'] or 'no label', x['checked'] or MISSING, x['failed']
                                                             or MISSING), x['note'])
            if not good or len(numbers) < 2:
                self.left_out.append('Result left out: ' + line)
                continue
            if not x['checker']:
                self.issue('RESULT', 'This result does not say who or what supplied it (checker)', key, incomplete=True)
            if len(read) == MAX_RESULTS:
                if not beyond:
                    self.issue('LIMIT', 'More than %d results: the others are listed under the picture' % MAX_RESULTS, key, error=True)
                beyond = True
                self.left_out.append('Result beyond the %d drawn, left out: %s' % (MAX_RESULTS, _noted('%s, %s, checked %s, failed %s' % (
                    spec['title'], x['title'] or 'no label', x['checked'], x['failed']), x['note'])))
                continue
            read.append({**x, 'of': spec, **numbers, 'passed': numbers['checked'] - numbers['failed']})
        return read


def analyse(specs: Sequence[Mapping[str, Any]], objects: Sequence[Mapping[str, Any]], nested: Sequence[str] = ()) -> dict[str, Any]:
    """The specifications with the facets of their two sides, the results, the notes, the lines of what is not drawn and the checks. Each specification and
    object has ``key``, ``title`` and its fields as written; an object also has ``holder`` (the specification that lists it, or None) and ``inner`` (an object
    lists it). ``nested`` holds the keys of the specifications inside a specification."""
    reader = _Reader()
    facets, results = reader.objects(objects, {sp['key']: sp for sp in specs})
    read = reader.specs(specs, facets, set(nested))
    rows = reader.results(results, read)
    if not specs:
        reader.issue('EMPTY', 'No specification is written', None)
    notes: list[str] = []
    for sp in read:
        notes += [_noted(sp['title'], sp['note'])] if sp['note'] else []
        mine = {x['key'] for side in sp['sides'].values() for x in side}
        for x in facets.get(sp['key'], ()):
            if x['note'] and x['key'] in mine:
                first = next((x[name] for name, _ in x['params'] if x[name]), '')
                notes.append('%s, %s: %s' % (sp['title'], ' '.join(t for t in (TYPES[x['facet_type']][0], first) if t), x['note']))
    notes += ['%s, %s: %s' % (x['of']['title'], ' '.join(t for t in ('result', x['title']) if t), x['note']) for x in rows if x['note']]
    return {'specs': read, 'results': rows, 'notes': notes, 'left_out': reader.left_out, 'issues': reader.issues}


def _head_of(x: Mapping[str, Any]) -> str:
    word, given = TYPES[x['facet_type']][0], x['cardinality']
    if x['side'] == 'applicability':
        return word
    return '%s (%s)' % (word, given if given in CARDINALITY else 'cardinality not read: ' + given if given else 'cardinality not written')


def _params_of(x: Mapping[str, Any]) -> list[str]:
    return ['%s: %s' % (_label(name), text) for name, text in x['params']]


def _meta_of(sp: Mapping[str, Any]) -> str:
    version = sp['ifc_version']
    return 'IFC version %s%s' % (version if version in VERSIONS else version + ' (not read)' if version else MISSING, ', identifier ' + sp['identifier']
                                 if sp['identifier'] else '')


def _card(x: Mapping[str, Any], at: float, y: float, width: float) -> dict[str, Any]:
    head, title = wrap_text(_head_of(x), width - 18, 12), wrap_text(x['title'], width - 18, 12)
    params = [ln for text in _params_of(x) for ln in wrap_text(text, width - 18, 11)]
    top = len(head) + len(title)
    height = 12.0 + 15 * top + (4 + 14 * len(params) if params else 0)
    colour = APPLICABILITY if x['side'] == 'applicability' else CARDINALITY.get(x['cardinality'], UNREAD)
    dash = None if x['side'] == 'applicability' or x['cardinality'] in CARDINALITY else '4 3'
    return s.item('view', (at, y, width, height), [
        s.rounded(at, y, width, height, r.WHITE, r.PALE, 4, 1.5, dash), s.box(at, y + 1, 6, height - 2, colour, colour, 1),
        *r.lines_at(head, at + 12, y + 18, 12, **r.BOLD),
        *r.lines_at(title, at + 12, y + 18 + 15 * len(head), 12), *r.lines_at(params, at + 12, y + 6 + 15 * top + 4 + 11, 11)])


def _block(sp: Mapping[str, Any], y: float, col_w: float, block_w: float, has_result: bool) -> list[dict[str, Any]]:
    """A specification: the block itself first, then the two columns and the line that it has no result."""
    title, meta, text = wrap_text(sp['title'], block_w - 24, 13), wrap_text(_meta_of(sp), block_w - 24, 11), wrap_text(sp['description'], block_w - 24, 11)
    head_h = 12.0 + 17 * len(title) + 4 + 14 * len(meta) + (2 + 14 * len(text) if text else 0)
    columns_y = y + head_h + 12
    cards_y = columns_y + 30
    inside: list[dict[str, Any]] = []
    end = cards_y
    for i, (side, heading) in enumerate(SIDES):
        x, at = r.LEFT + 12 + i * (col_w + 12), cards_y
        inside.append(s.item('view', (x, columns_y, col_w, 22.0), [s.rounded(x, columns_y, col_w, 22, r.HEAD_FILL, r.PALE, 4, 1),
                                                                   s.label(heading, x + 6, columns_y + 15, 12, **r.BOLD)]))
        for facet in sp['sides'][side]:
            inside.append(_card(facet, x, at, col_w))
            at = r.bottom(inside[-1]) + 8
        if sp['sides'][side]:
            end = max(end, at - 8)
        else:
            inside.append(s.item('view', (x, cards_y, col_w, 14.0), [s.label('No facet written', x + 6, cards_y + 11, 11)]))
            end = max(end, cards_y + 14)
    if not has_result:
        inside.append(r.text_item(NO_RESULT, r.LEFT + 12, end + 8, block_w - 24, 11, **r.BOLD))
        end += 22
    height, meta_y = end + 12 - y, y + 6 + 17 * len(title) + 4 + 11
    block = s.item('view', (r.LEFT, y, block_w, height), [
        s.rounded(r.LEFT, y, block_w, height, r.STRIP, r.LINE_COLOUR, 8, 1.5), s.rounded(r.LEFT, y, block_w, head_h, r.HEAD_FILL, r.LINE_COLOUR, 8, 1.5),
        *r.lines_at(title, r.LEFT + 12, y + 19, 13, **r.BOLD), *r.lines_at(meta, r.LEFT + 12, meta_y, 11),
        *r.lines_at(text, r.LEFT + 12, meta_y + 14 * len(meta) + 2, 11)])
    return [block, *inside]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _ = s.selection(view, document)
    holder, inside = r.holders(elements)
    specs = [e for e in elements if e.role == 'container']

    def read(e: parse.Record) -> dict[str, Any]:
        return {**s.metadata(e, 'x_ids'), 'key': e.id, 'title': r.title_written(e)}

    result = analyse([read(e) for e in specs], [{**read(o), 'holder': holder.get(o.id), 'inner': o.id in inside and o.id not in holder} for o in elements
                                                if o.role == 'object'],
                     [e.id for e in specs if e.id in holder])
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    cap = caption(result)
    out = [r.strip(cap, r.TOP)]
    wide, end = max(r.whole(cap, 13) + 16.0, 360.0), r.TOP + 28
    facets = [x for sp in result['specs'] for side, _ in SIDES for x in sp['sides'][side]]
    if result['specs']:
        need = [12 + r.widest(heading, 12) for _, heading in SIDES]
        need += [18 + w for x in facets for w in (r.widest(_head_of(x), 12), r.widest(x['title'], 12), *(r.widest(t, 11) for t in _params_of(x)))]
        col_w = float(max(260, *need))
        block_w = float(max(36 + 2 * col_w, *(24 + w for sp in result['specs']
                                              for w in (r.widest(sp['title'], 13), r.widest(_meta_of(sp), 11), r.widest(sp['description'], 11)))))
        wide = max(wide, block_w)
        with_result = {x['of']['key'] for x in result['results']}
        for sp in result['specs']:
            block = _block(sp, end + 16, col_w, block_w, sp['key'] in with_result)
            end = r.bottom(block[0])
            out += block
        y = end + 16
        out.append(s.item('view', (r.LEFT, y, float(r.whole('Results', 15)), 19.0), [s.label('Results', r.LEFT, y + 15, 15, **r.BOLD)]))
        out.append(r.text_item(STATEMENT, r.LEFT, y + 21, float(r.whole(STATEMENT, 11)), 11))
        end = r.bottom(out[-1])
        rows = [(x['of']['title'], x['title'], x['checker'] or MISSING, str(x['checked']), str(x['failed']), str(x['passed'])) for x in result['results']]
        if rows:
            items, end = r.table(HEADS, rows, y + 41, r.column_widths(HEADS, rows, 64, 240))
            out += items
            wide = max(wide, items[0]['bounds']['width'])
    for heading, entries in (('Notes', result['notes']), ('Not drawn', result['left_out'])):
        if entries:
            out.append(r.list_item(heading, entries, end + 16, wide))
            end = r.bottom(out[-1])
    return [*out, *r.note_items(view, elements, wide)], None
