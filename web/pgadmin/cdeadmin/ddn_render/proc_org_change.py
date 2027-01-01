##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Organisation change analysis, ``org.change@1`` (``ORG-CHANGE-RULES.md`` and ``rendering-org-change.md``).

One change (the title of the view) as tables: the affected groups with their impacts, the concerns with the interventions that address them, the interventions,
the outcomes with the difference of their two numbers, and the counts. Every value is the author's: nothing is scored, ranked or judged."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse
from . import proc_register_common as r
from . import proc_shared_lii as s
from .proc_support import clean_text, is_number, make_issue

KINDS = {'group': (), 'impact': ('group',), 'concern': ('raised_by',), 'intervention': ('owner', 'due', 'status'),
         'outcome': ('measure', 'unit', 'before', 'after')}
FIELDS = tuple(name for names in KINDS.values() for name in names)
WORDS = {'raised_by': 'name of who raised it', 'due': 'due text', 'before': 'number before', 'after': 'number after'}       # what is missing, in a message
STATUSES = ('planned', 'in-progress', 'done', 'dropped')
COLOURS = {'planned': ('#e2e8f0', '#94a3b8'), 'in-progress': ('#dbeafe', '#3b82f6'), 'done': ('#dcfce7', '#16a34a'), 'dropped': ('#ede9fe', '#7c3aed')}
DEEP = {'planned': '#16233a', 'in-progress': '#1e3a5f', 'done': '#1a3d2b', 'dropped': '#2e1f5b'}
DEEP_HEAVY = '#16233a'
MISSING = 'not written'
AUTHOR = "All values are the author's. The counts and the differences are worked out from them; nothing is scored."
DIFFERENCE = 'The difference is after minus before, in the unit written. It is a plain difference of the two numbers the author wrote, not a verdict.'
FACT = ('This is a fact about what was written, not a verdict. A concern may have none linked because it is not acted on, or because nothing is written yet.')
GROUPS = ('Affected groups and impacts', (('Group', 180), ('Impacts', 520), ('Count', 60)), {2})
CONCERNS = ('Concerns and the interventions that address them', (('Concern', 240), ('Raised by', 120), ('Interventions linked', 340), ('Count', 60)), {3})
INTERVENTIONS = ('Interventions', (('Intervention', 250), ('Owner', 130), ('Due', 110), ('Status', 110), ('Concerns addressed', 160)), {3, 4})
OUTCOMES = ('Outcomes', (('Outcome', 190), ('Measure', 190), ('Unit', 80), ('Before', 90), ('After', 90), ('After minus before', 120)), {3, 4, 5})
COUNTS = ('Counts', (('', 160), *((word, 120) for word in STATUSES), ('Total', 120)), {1, 2, 3, 4, 5})


def number_of(value: Any) -> float | None:
    """A number as the rules write it: an optional minus sign, digits and an optional decimal part."""
    if is_number(value) or isinstance(value, str) and re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', value.strip()):
        try:
            number = float(value)
        except OverflowError:
            return None
        return number if abs(number) < 1e300 else None                     # not for infinity or a value that is not a number either
    return None


def number_text(value: float) -> str:
    """Rounded to two decimals, a half rounded up, without trailing zeros and never ``-0``."""
    rounded = math.floor(value * 100 + 0.5 + 0.000000001)
    whole, rest = divmod(abs(rounded), 100)
    return ('-' if rounded < 0 else '') + str(whole) + ('.%02d' % rest).rstrip('0').rstrip('.')


def difference_text(x: Mapping[str, Any]) -> str:
    if x['numbers']['before'] is None or x['numbers']['after'] is None:
        return 'no difference'
    text = number_text(x['numbers']['after'] - x['numbers']['before'])
    return text if text == '0' or text.startswith('-') else '+' + text


def caption(result: Mapping[str, Any]) -> str:
    return ', '.join(r.plural(len(result[kind]), kind) for kind in KINDS)


def _article(kind: str) -> str:
    return 'an' if kind[0] in 'aeiou' else 'a'


def _written(x: Mapping[str, Any]) -> list[str]:
    """Every field written on an element, with its name."""
    return ['%s %s' % (name.replace('_', ' '), x[name]) for name in (*FIELDS, 'note') if x[name]]


class _Reader:
    def __init__(self) -> None:
        self.issues: list[dict[str, Any]] = []
        self.left_out: list[str] = []

    def issue(self, code: str, message: str, key: str | None, **flags: bool) -> None:
        self.issues.append(make_issue('SBN-ORGCHANGE-' + code, message, key, **flags))

    def sort(self, objects: Sequence[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        """The elements by kind; one with no kind or another kind is listed, and so is a field the kind does not use."""
        by_kind: dict[str, list[dict[str, Any]]] = {kind: [] for kind in KINDS}
        for o in objects:
            x = {'key': o['key'], 'title': clean_text(o.get('title')), 'kind': clean_text(o.get('kind')),
                 **{n: clean_text(o.get(n)) for n in (*FIELDS, 'note')},
                 'numbers': {n: number_of(o.get(n)) for n in ('before', 'after')}}
            kind, title = x['kind'], x['title'] or 'no text'
            if o.get('inner'):
                self.issue('OUTSIDE', 'An element stands inside an element', x['key'], error=True)
            if not kind:
                self.issue('KIND', 'This element has no kind (%s) and is not drawn' % ', '.join(KINDS), x['key'], incomplete=True)
                fields = _written(x)
                self.left_out.append('No kind written: %s%s' % (title, ' (%s)' % ', '.join(fields) if fields else ''))
            elif kind not in KINDS:
                self.issue('KIND', 'The kind "%s" is not one of %s; the element is not drawn' % (kind, ', '.join(KINDS)), x['key'], error=True)
                self.left_out.append('%s (%s)' % (title, ', '.join(['kind written: ' + kind, *_written(x)])))
            else:
                by_kind[kind].append(x)
                for name in FIELDS:
                    if x[name] and name not in KINDS[kind]:
                        label = name.replace('_', ' ')
                        self.issue('KIND', 'The field %s is not used by %s %s' % (label, _article(kind), kind), x['key'])
                        self.left_out.append('%s: %s %s (not used by %s %s)' % (title, label, x[name], _article(kind), kind))
        return by_kind

    def missing_text(self, x: Mapping[str, Any]) -> bool:
        kind = x['kind']
        if x['title']:
            return False
        what = 'title' if kind == 'group' else 'text'
        self.issue(kind.upper(), 'This %s has no %s and is left out' % (kind, what), x['key'], incomplete=True)
        where = ' (group %s)' % x['group'] if kind == 'impact' and x['group'] else ''
        self.left_out.append('%s %s with no %s%s%s' % (_article(kind).capitalize(), kind, what, where, ': ' + x['note'] if x['note'] else ''))
        return True

    def missing(self, x: Mapping[str, Any], names: Sequence[str]) -> None:
        for name in names:
            if not x[name]:
                self.issue(x['kind'].upper(), 'This %s has no %s' % (x['kind'], WORDS.get(name, name)), x['key'], incomplete=True)

    def groups(self, groups: Sequence[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        read: dict[str, dict[str, Any]] = {}
        for x in groups:
            if self.missing_text(x):
                continue
            name = r.squeeze(x['title'])
            if name in read:
                self.issue('GROUP', 'Two groups have the title "%s": the second is left out' % x['title'], x['key'])
                self.left_out.append('Group left out (same title as another): %s%s' % (x['title'], ': ' + x['note'] if x['note'] else ''))
                continue
            x['impacts'] = []
            read[name] = x
        return read

    def impacts(self, impacts: Sequence[dict[str, Any]], groups: Mapping[str, dict[str, Any]]) -> list[dict[str, Any]]:
        read = []
        for x in impacts:
            group = groups.get(r.squeeze(x['group']))
            if not x['group']:
                self.issue('IMPACT', 'This impact names no group and is left out', x['key'], incomplete=True)
            elif group is None:
                self.issue('IMPACT', '"%s" is not the title of a group; the impact is left out' % x['group'], x['key'], error=True)
            if self.missing_text(x):
                continue
            if group is None:
                why = 'not a group: ' + x['group'] if x['group'] else 'group not written'
                self.left_out.append('Impact under no group (%s): %s%s' % (why, x['title'], ': ' + x['note'] if x['note'] else ''))
                continue
            group['impacts'].append(x)
            read.append(x)
        return read

    def interventions(self, interventions: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        read = []
        for x in interventions:
            if self.missing_text(x):
                continue
            self.missing(x, KINDS['intervention'])
            if x['status'] not in STATUSES:
                if x['status']:
                    self.issue('INTERVENTION', 'The status "%s" is not one of %s' % (x['status'], ', '.join(STATUSES)), x['key'], error=True)
                self.left_out.append('Not counted (%s): %s' % ('status not read: ' + x['status'] if x['status'] else 'status not written', x['title']))
            read.append(x)
        return read

    def outcomes(self, outcomes: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        read = []
        for x in outcomes:
            if self.missing_text(x):
                continue
            self.missing(x, KINDS['outcome'])
            for name in ('before', 'after'):
                if x[name] and x['numbers'][name] is None:
                    self.issue('OUTCOME', 'The %s value "%s" is not a number' % (name, x[name]), x['key'], error=True)
            read.append(x)
        return read

    def links(self, links: Sequence[Mapping[str, Any]], interventions: Sequence[dict[str, Any]], concerns: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        starts, ends = {x['key']: x for x in interventions}, {x['key']: x for x in concerns}
        known = {**starts, **ends}
        seen: set[tuple[str, str]] = set()
        read = []
        for raw in links:
            start, end, pair = starts.get(raw['from']), ends.get(raw['to']), (raw['from'], raw['to'])
            kind, note, why = clean_text(raw.get('kind')), clean_text(raw.get('note')), ''
            if kind not in ('', 'addresses'):
                why = 'The kind of this link must be addresses, not %s' % kind
            elif start is None or end is None:
                why = 'A link must go from an intervention to a concern'
            elif pair in seen:
                why = 'This link is written twice'
            if why:
                self.issue('LINK', why + ': it is left out', raw['key'], error=True)
                a, z = known.get(raw['from']), known.get(raw['to'])
                self.left_out.append('Link not drawn: %s to %s%s' % (a['title'] if a else 'something that is not an element read', z['title']
                                                                     if z else 'an element that is not read',
                                                                     ': ' + note if note else ''))
                continue
            seen.add(pair)
            read.append({'from': start, 'to': end, 'note': note})
        return read


def analyse(change: Any, objects: Sequence[Mapping[str, Any]], links: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The elements that are drawn by kind, the links, the notes, the lines of what is not drawn and the checks. An object has ``key``, ``title``, its fields as
    written and ``inner`` (an element lists it); a link has ``key``, ``from`` (the intervention), ``to`` (the concern), ``kind`` and ``note``. ``change`` is the
    title of the view."""
    reader = _Reader()
    if not clean_text(change):
        reader.issue('CHANGE', 'The view has no title: the change is not named', None, incomplete=True)
    written = reader.sort(objects)
    groups = reader.groups(written['group'])
    impacts = reader.impacts(written['impact'], groups)
    concerns = []
    for x in written['concern']:
        if not reader.missing_text(x):
            reader.missing(x, KINDS['concern'])
            concerns.append(x)
    result: dict[str, Any] = {'group': list(groups.values()), 'impact': impacts, 'concern': concerns,
                              'intervention': reader.interventions(written['intervention']),
                              'outcome': reader.outcomes(written['outcome'])}
    kept = reader.links(links, result['intervention'], concerns)
    for x in (*concerns, *result['intervention']):
        x['linked'] = []
    for link in kept:
        link['to']['linked'].append(link['from'])
        link['from']['linked'].append(link['to'])
    if not any(written.values()):
        reader.issue('EMPTY', 'No group, impact, concern, intervention or outcome is written', None)
    notes = ['%s: %s' % (x['title'], x['note']) for kind in KINDS for x in result[kind] if x['note']]
    notes += ['Link from %s to %s: %s' % (link['from']['title'], link['to']['title'], link['note']) for link in kept if link['note']]
    return {**result, 'links': kept, 'notes': notes, 'left_out': reader.left_out, 'issues': reader.issues}


def _number_cell(x: Mapping[str, Any], name: str) -> str:
    number = x['numbers'][name]
    return number_text(number) if number is not None else x[name] + ' (not read)' if x[name] else MISSING


def _tables(result: Mapping[str, Any], deep: bool) -> list[tuple[Any, list[list[r.Cell]]]]:
    """Each table that has a row: its description and the cells of its rows."""
    heavy = {'style': r.BOLD, 'fill': DEEP_HEAVY if deep else r.HEAVY, 'stroke': r.LINE_COLOUR, 'line': 1.5}

    def title(x: Mapping[str, Any]) -> r.Cell:
        return r.cell(x['title'], style=r.SEMI)

    def count(n: int, **extra: Any) -> r.Cell:
        return r.cell(str(n), centred=True, **extra)

    def status(x: Mapping[str, Any]) -> r.Cell:
        word = x['status']
        if word in COLOURS:
            return r.cell(word, centred=True, fill=DEEP[word] if deep else COLOURS[word][0], stroke=COLOURS[word][1], line=1.5)
        return r.cell(word + ' (not read)' if word else MISSING, centred=True, stroke=r.LINE_COLOUR, dash='4 3')

    def name_and_status(x: Mapping[str, Any]) -> str:
        return '%s (%s)' % (x['title'], x['status'] if x['status'] in STATUSES else 'status not read')

    def linked(x: Mapping[str, Any]) -> r.Cell:
        return r.Cell([name_and_status(v) for v in x['linked']] or ['none linked'])

    groups = [[title(x), r.Cell(['- ' + i['title'] for i in x['impacts']] or ['no impact written']), count(len(x['impacts']))] for x in result['group']]
    if groups:
        groups.append([r.cell('All groups', **heavy), r.cell('', **heavy), count(len(result['impact']), **heavy)])
    tally = [sum(x['status'] == word for x in result['intervention']) for word in STATUSES]
    counts = [[r.cell('Interventions', **heavy), *(count(n, **heavy) for n in (*tally, sum(tally)))]] if result['concern'] or result['intervention'] else []
    tables = [(GROUPS, groups),
              (CONCERNS, [[title(x), r.cell(x['raised_by'] or MISSING), linked(x), count(len(x['linked']))] for x in result['concern']]),
              (INTERVENTIONS, [[title(x), r.cell(x['owner'] or MISSING), r.cell(x['due'] or MISSING), status(x), count(len(x['linked']))]
                               for x in result['intervention']]),
              (OUTCOMES, [[title(x), r.cell(x['measure'] or MISSING), r.cell(x['unit'] or MISSING), r.cell(_number_cell(x, 'before'), centred=True),
                           r.cell(_number_cell(x, 'after'), centred=True), r.cell(difference_text(x), centred=True, style=r.BOLD)] for x in result['outcome']]),
              (COUNTS, counts)]
    return [(table, rows) for table, rows in tables if rows]


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, relations = s.selection(view, document)
    _, inside = r.holders(elements)
    change = clean_text(view.props.get('title'))
    result = analyse(change, [{**s.metadata(o, 'x_orgchange'), 'key': o.id, 'title': r.title_written(o), 'inner': o.id in inside} for o in elements
                              if o.role == 'object'],
                     [{**s.metadata(k, 'x_orgchange'), 'key': k.id, 'from': k.endpoints[0], 'to': k.endpoints[1]} for k in relations if k.role == 'assoc'
                      and len(k.endpoints) >= 2])
    r.report(diagnostics, result['issues'], view)
    if not elements:
        return [], None
    cap = caption(result)
    tables = []
    for (title, columns, centred), rows in _tables(result, r.is_dark(view)):
        widths = [float(max(least, 12 + r.widest(head, 11), *(12 + r.widest(t, 12) for row in rows for t in row[c].texts))) for c,
                  (head, least) in enumerate(columns)]
        tables.append((title, [head for head, _ in columns], centred, widths, rows))
    wide = max(760.0, r.whole(cap, 13) + 16.0, *(sum(t[3]) for t in tables))
    out = [r.text_item('Change: ' + (change or MISSING), r.LEFT, r.TOP, wide, 16, 21, **r.BOLD)]
    out.append(r.strip(cap, r.bottom(out[-1]) + 8))
    out.append(r.text_item(AUTHOR, r.LEFT, r.bottom(out[-1]) + 6, wide, 11))
    for title, heads, centred, widths, rows in tables:
        out.append(r.title_item(title, r.bottom(out[-1]) + 16))
        out.append(r.head_item(r.LEFT, r.bottom(out[-1]) + 6, widths, heads, centred.__contains__))
        for row in rows:
            out.append(r.row_item(r.LEFT, r.bottom(out[-1]), widths, row, 12, 28.0))
        if title == OUTCOMES[0]:
            out.append(r.text_item(DIFFERENCE, r.LEFT, r.bottom(out[-1]) + 8, wide, 11))
        elif title == COUNTS[0]:
            bare = [x['title'] for x in result['concern'] if not x['linked']]
            fact = 'Concerns with no linked intervention: %d of %d%s' % (len(bare), len(result['concern']), ' (%s)' % '; '.join(bare) if bare else '')
            out.append(r.text_item(fact, r.LEFT, r.bottom(out[-1]) + 8, wide, 12, **r.BOLD))
            out.append(r.text_item(FACT, r.LEFT, r.bottom(out[-1]) + 4, wide, 11))
    for heading, entries in (('Notes', result['notes']), ('Not drawn', result['left_out'])):
        if entries:
            out.append(r.list_item(heading, entries, r.bottom(out[-1]) + 16, wide))
    return [*out, *r.note_items(view, elements, wide)], None
