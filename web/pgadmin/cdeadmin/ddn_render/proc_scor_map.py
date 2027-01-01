##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""SCOR supply-chain maps, ``scor.map@1`` (``SCOR-MAP-RULES.md``, ``rendering-scor-map.md``).

The seven fixed process categories in a fixed arrangement, the sub-processes the author wrote in each as chips and the measures as the rows of one table. A
value stands beside its target and is never compared with it; a link text is drawn and never followed. No practice, metric, formula or benchmark of SCOR is
in here."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping, Sequence

from . import parse, vision
from . import proc_loop_common as c
from . import proc_shared_lii as s
from .proc_kit_quality import member_ids
from .proc_support import make_issue

CATEGORIES = ('orchestrate', 'plan', 'order', 'source', 'transform', 'fulfill', 'return')
CHAIN = CATEGORIES[2:6]
NUMBER = re.compile(r'-?\d+(?:\.\d+)?', re.ASCII)
KINDS = {'process': 'sub-process', 'measure': 'measure'}
ELSEWHERE = {'process': ('value', 'unit', 'target'), 'measure': ('owner', 'link')}
PARTS = ('owner', 'link', 'value', 'unit', 'target', 'note')
LEFT, TOP, FIRST, GAP, ARROW_GAP, AFTER_CHAIN, LIST_MIN = 32.0, 64.0, 108.0, 16.0, 36.0, 32.0, 360.0
TITLE, TEXT, TEXT_LINE, SMALL, SMALL_LINE, PAD, CHIP_GAP = 13.0, 12.0, 15.0, 11.0, 14.0, 12.0, 8.0
CHIP_MIN, COLUMN_MIN = 140.0, 96.0
SENTENCE = 'Value and target are written side by side as the author wrote them. Nothing is compared.'


# ---- what the author wrote ---------------------------------------------------------------------------------------------------------------------------------

def number_text(text: str) -> str | None:
    """A number rounded to two decimals, a half rounded up, without trailing zeros; None when the text is not a number."""
    value = float(text) if NUMBER.fullmatch(text) else math.inf
    if not math.isfinite(value * 100):
        return None
    return ('%.2f' % (math.floor(value * 100 + 0.5 + 1e-9) / 100)).rstrip('0').rstrip('.')


def analyse(containers_in: Sequence[Mapping[str, Any]], objects_in: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The categories with their sub-processes and measures, what is not drawn and the checks. A container has ``key``, ``title``, ``category``, ``kind``,
    ``note`` and ``members``; an object ``key``, ``title``, ``kind``, ``members`` and the parts ``owner``, ``link``, ``value``, ``unit``, ``target`` and
    ``note``."""
    issues: list[dict[str, Any]] = []
    left_out: list[str] = []

    def add(code: str, message: str, key: str | None, **flags: bool) -> None:
        issues.append(make_issue('SBN-SCOR-' + code, message, key, **flags))
    objects = {o['key']: o for o in objects_in}
    boxes = {b['key']: b for b in containers_in}
    name = lambda record: c.clean_text(record.get('title')) or 'Untitled'
    in_object = {m for o in objects_in for m in o.get('members') or () if m != o['key']}
    in_box = {m for b in containers_in for m in b.get('members') or () if m != b['key']}
    for b in containers_in:
        if b['key'] in in_box or b['key'] in in_object:
            add('OUTSIDE', 'A category cannot be inside another element; it is left out with all it holds', b['key'], error=True)
            left_out.append('Inside another category, not read with all it holds: ' + name(b))
    for o in objects_in:
        if o['key'] in in_object:
            add('OUTSIDE', 'An object cannot be inside an object; this one is not read', o['key'], error=True)
            left_out.append('Inside another element, not read: ' + name(o))
    for o in objects_in:
        if o['key'] not in in_object and o['key'] not in in_box:
            add('OUTSIDE', 'A sub-process or a measure must be inside a category; this one is not read', o['key'], error=True)
            left_out.append('Outside every category, not read: ' + name(o))
    read: dict[str, dict[str, Any]] = {}
    held: set[str] = set()
    for b in containers_in:
        if b['key'] in in_box or b['key'] in in_object:
            continue
        members = [m for m in dict.fromkeys(b.get('members') or ()) if m in objects and m not in held]
        held.update(members)
        written, kind = c.clean_text(b.get('category')), c.clean_text(b.get('kind'))
        word = c.squash_text(written)
        if kind and c.squash_text(kind) != 'category':
            add('KIND', 'The kind of a category must be category, not "%s"; it is left out with all it holds' % kind, b['key'], error=True)
            reason = 'kind written: ' + kind
        elif not word:
            add('CATEGORY', 'No category is written (%s); it is left out with all it holds' % ', '.join(CATEGORIES), b['key'], incomplete=True)
            reason = 'no category written'
        elif word not in CATEGORIES:
            add('CATEGORY', '"%s" is not one of %s; the category is left out with all it holds' % (written, ', '.join(CATEGORIES)), b['key'], error=True)
            reason = 'category not read: ' + written
        elif word in read:
            add('CATEGORY', '%s is written twice; the second is left out with all it holds' % word.capitalize(), b['key'], error=True)
            reason = '%s is already written above' % word.capitalize()
        else:
            read[word] = {'key': b['key'], 'title': c.clean_text(b.get('title')), 'note': c.clean_text(b.get('note')), 'members': members, 'process': [],
                          'measure': []}
            continue
        left_out.append('Category left out with all it holds: %s (%s)' % (name(b), reason))
    for word, category in read.items():
        label, names = word.capitalize(), set()
        if c.squash_text(category['title']) == word:
            category['title'] = ''
        for key in category['members']:
            o = objects[key]
            if key in in_object:
                continue
            written, title = c.clean_text(o.get('kind')), c.clean_text(o.get('title'))
            kind = c.squash_text(written) or 'process'
            if kind not in KINDS:
                add('KIND', 'The kind must be process or measure, not "%s"; the element is not read' % written, key, error=True)
                left_out.append('Kind not read: %s (%s in %s)' % (written, name(o), label))
                continue
            code = kind.upper()
            if not title:
                add(code, 'This %s has no name; it is not drawn' % KINDS[kind], key, incomplete=True)
                left_out.append('A %s of %s with no name' % (KINDS[kind], label))
                continue
            if (kind, c.squash_text(title)) in names:
                add('DUPLICATE', 'Two %s of %s have the same name: %s' % ('sub-processes' if kind == 'process' else 'measures', label, title), key)
            names.add((kind, c.squash_text(title)))
            entry = {'key': key, 'title': title, **{part: c.clean_text(o.get(part)) for part in PARTS}}
            unused = [part for part in ELSEWHERE[kind] if entry[part]]
            if unused:
                add(code, 'Not read on a %s: %s' % (KINDS[kind], ', '.join(unused)), key)
                left_out.append('Not read on a %s, so not drawn: %s (%s in %s)' % (KINDS[kind], ', '.join(unused), title, label))
            if kind == 'measure':
                for part in ('value', 'target'):
                    number = number_text(entry[part])
                    if not entry[part]:
                        if part == 'value':
                            add(code, 'No value is written for this measure', key, incomplete=True)
                        entry[part + '_text'] = 'no value written' if part == 'value' else ''
                    elif number is None:
                        add(code, 'The %s "%s" is not a number' % (part, entry[part]), key, error=True)
                        entry[part + '_text'] = 'not read: ' + entry[part]
                    else:
                        entry[part + '_text'] = ('%s %s' % (number, entry['unit'])).strip()
            category[kind].append(entry)
        if not category['process'] and not category['measure']:
            add('EMPTY', '%s has no sub-process and no measure' % label, category['key'])
    if not boxes:
        add('EMPTY', 'The map has no category', None)
    return {'categories': {word: read[word] for word in CATEGORIES if word in read}, 'left_out': left_out, 'issues': issues}


def counts(category: Mapping[str, Any] | None) -> str:
    return 'not written' if category is None else '%s, %s' % (c.plural(len(category['process']), 'sub-process', 'sub-processes'),
                                                              c.plural(len(category['measure']), 'measure'))


def caption(result: Mapping[str, Any]) -> str:
    categories = result['categories'].values()
    used = c.plural(sum(1 for g in categories if g['process'] or g['measure']), 'category', 'categories')
    total = {kind: [e for g in categories for e in g[kind]] for kind in KINDS}
    return '%s used, %s' % (used, counts(total))


def lists(result: Mapping[str, Any]) -> list[tuple[str, list[str]]]:
    notes = []
    for word, category in result['categories'].items():
        label = word.capitalize()
        notes += ['%s: %s' % (label, category['note'])] if category['note'] else []
        notes += ['%s, %s: %s' % (label, e['title'], e['note']) for kind in KINDS for e in category[kind] if e['note']]
    return [(title, entries) for title, entries in (('Notes', notes), ('Not drawn', result['left_out'])) if entries]


# ---- the drawing -------------------------------------------------------------------------------------------------------------------------------------------

def _chip_lines(entry: Mapping[str, Any]) -> list[tuple[str, float]]:
    return [(entry['title'], TEXT)] + [('%s: %s' % (part.capitalize(), entry[part]), SMALL) for part in ('owner', 'link') if entry[part]]


class _Chip:
    """A sub-process with its lines wrapped at the one width of every chip."""

    def __init__(self, entry: Mapping[str, Any], width: float) -> None:
        (title, _size), *rest = _chip_lines(entry)
        self.names = s.wrap(title, width - 12, TEXT)
        self.rows = [row for text, size in rest for row in s.wrap(text, width - 12, size)]
        self.width, self.height = width, max(32.0, 12 + TEXT_LINE * len(self.names) + SMALL_LINE * len(self.rows))

    def item(self, x: float, y: float, fill: str) -> dict[str, Any]:
        prims = [s.rounded(x, y, self.width, self.height, fill, c.RULE, 6, 1)]
        prims += [s.label(row, x + 6, y + 6 + TEXT + TEXT_LINE * j, TEXT, **{'font-weight': 600}) for j, row in enumerate(self.names)]
        under = y + 6 + TEXT_LINE * len(self.names) + SMALL
        prims += [s.label(row, x + 6, under + SMALL_LINE * j, SMALL) for j, row in enumerate(self.rows)]
        return s.item('view', (x, y, self.width, self.height), prims)


class _Box:
    """One category: its header lines and its chips in rows."""

    def __init__(self, word: str, category: Mapping[str, Any] | None, width: float, chip_width: float, per_row: int) -> None:
        self.label, self.width, self.written = word.capitalize(), width, category is not None
        self.titles = s.wrap(category['title'], width - 2 * PAD, TEXT) if category and category['title'] else []
        self.counts = s.wrap(counts(category), width - 2 * PAD, SMALL)
        chips = [_Chip(entry, chip_width) for entry in category['process']] if category else []
        self.rows = [chips[i:i + per_row] for i in range(0, len(chips), per_row)]
        self.header = PAD + 17 + TEXT_LINE * len(self.titles) + SMALL_LINE * len(self.counts)
        inside = sum(CHIP_GAP + max(chip.height for chip in row) for row in self.rows)
        self.height = self.header + inside + PAD

    def item(self, x: float, y: float, height: float) -> dict[str, Any]:
        look = (c.PALE, c.LINE_GREY, 6, 1.5) if self.written else ('#ffffff', c.RULE, 6, 1)
        prims = [s.rounded(x, y, self.width, height, *look), s.label(self.label, x + PAD, y + PAD + TITLE, TITLE, **{'font-weight': 700})]
        prims += [s.label(row, x + PAD, y + 41 + TEXT_LINE * j, TEXT) for j, row in enumerate(self.titles)]
        under = y + PAD + 17 + TEXT_LINE * len(self.titles) + SMALL
        prims += [s.label(row, x + PAD, under + SMALL_LINE * j, SMALL, opacity=0.8) for j, row in enumerate(self.counts)]
        return s.item('view', (x, y, self.width, height), prims)

    def chips(self, x: float, y: float, fill: str) -> list[dict[str, Any]]:
        out, top = [], y + self.header + CHIP_GAP
        for row in self.rows:
            out += [chip.item(x + PAD + (chip.width + CHIP_GAP) * k, top, fill) for k, chip in enumerate(row)]
            top += max(chip.height for chip in row) + CHIP_GAP
        return out


def _arrow(start: float, end: float, y: float, colour: str) -> dict[str, Any]:
    d = 1 if end > start else -1
    return s.item('view', (min(start, end), y - 5, abs(end - start), 10.0),
                  [s.line((start, y), (end - 10 * d, y), colour, 1.5), c.arrow_head((end, y), (float(d), 0.0), 10.0, -5.0 * d, colour)])


def _measures(result: Mapping[str, Any], top: float, wide: float) -> tuple[list[dict[str, Any]], float, float]:
    """Section 6: the heading, the sentence and the table; returns the items, the width of the table and the bottom."""
    sentence = s.wrap(SENTENCE, wide - 24, SMALL)
    height = 21 + SMALL_LINE * len(sentence)
    out = [s.item('view', (LEFT, top, wide, height), [s.label('Measures', LEFT, top + 15, 15, **{'font-weight': 700}),
                                                     *(s.label(row, LEFT, top + 21 + SMALL + SMALL_LINE * j, SMALL, opacity=0.8)
                                                       for j, row in enumerate(sentence))])]
    heads = ('Category', 'Measure', 'Value', 'Target')
    rows = [(word.capitalize(), e['title'], e['value_text'], e['target_text']) for word, category in result['categories'].items() for e in category['measure']]
    widths = [max(COLUMN_MIN, 12 + math.ceil(max([c.widest_word(head, SMALL), *(c.widest_word(row[i], TEXT) for row in rows)])))
              for i, head in enumerate(heads)]
    y = top + height + 6
    for n, row in enumerate([heads, *rows]):
        cells = [s.wrap(text, width - 12, TEXT) if n else [text] for text, width in zip(row, widths)]
        height = max(28.0, 12 + TEXT_LINE * max(len(lines) for lines in cells)) if n else 28.0
        prims: list[dict[str, Any]] = []
        x = LEFT
        for k, (lines, width) in enumerate(zip(cells, widths)):
            prims.append(s.rounded(x, y, width, height, '#ffffff' if n else c.PALE, c.RULE, 4, 1))
            weight = 700 if not n else 600 if k == 1 else 400
            prims += [s.label(line, x + 6, y + 18 + TEXT_LINE * j, TEXT if n else SMALL, **{'font-weight': weight}) for j, line in enumerate(lines) if line]
            x += width
        out.append(s.item('view', (LEFT, y, sum(widths), height), prims))
        y += height
    return out, sum(widths), y


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = s.selection(view, document)
    written = {role: [{'key': e.id, 'title': c.written_title(e), 'members': member_ids(e), **{n: s.metadata(e, 'x_scor').get(n) for n in ('kind', 'category',
            *PARTS)}}
                      for e in elements if e.role == role] for role in ('container', 'object')}
    result = analyse(written['container'], written['object'])
    c.report(result['issues'], view, diagnostics)
    if not elements:
        return None
    theme = vision.theme_info(s.deep(view.props, 'style', 'theme'))
    chip_fill, arrow = ('#0a243c', '#cbd5e1') if theme is not None and theme.dark else ('#c8e0f2', '#475569')
    categories = result['categories']
    chip = max([CHIP_MIN, *(12 + math.ceil(c.widest_word(text, size)) for g in categories.values() for e in g['process'] for text, size in _chip_lines(e))])
    block = chip + 2 * PAD
    chain = len(CHAIN) * block + (len(CHAIN) - 1) * ARROW_GAP
    per = max(1, int((chain - 2 * PAD + CHIP_GAP) // (chip + CHIP_GAP)))
    boxes = {word: _Box(word, categories.get(word), *((block, chip, 1) if word in CHAIN else (chain, chip, per))) for word in CATEGORIES}
    text = caption(result)
    strip = c.whole(text, TITLE) + 16
    content = [c.caption_strip(text, LEFT, TOP)]
    chips: list[dict[str, Any]] = []
    y = FIRST
    for word in CATEGORIES[:2]:
        content.append(boxes[word].item(LEFT, y, boxes[word].height))
        chips += boxes[word].chips(LEFT, y, chip_fill)
        y += boxes[word].height + GAP
    tall = max(boxes[word].height for word in CHAIN)
    lefts = [LEFT + (block + ARROW_GAP) * i for i in range(len(CHAIN))]
    for x, word in zip(lefts, CHAIN):
        content.append(boxes[word].item(x, y, tall))
        chips += boxes[word].chips(x, y, chip_fill)
    content += [_arrow(x + block + 6, x + block + ARROW_GAP - 6, y + tall / 2, arrow) for x in lefts[:-1]]
    content.append(_arrow(LEFT + chain - 6, LEFT + 6, y + tall + GAP, arrow))
    y += tall + AFTER_CHAIN
    content.append(boxes['return'].item(LEFT, y, boxes['return'].height))
    chips += boxes['return'].chips(LEFT, y, chip_fill)
    y += boxes['return'].height
    wide = max(chain, strip, LIST_MIN)
    if any(category['measure'] for category in categories.values()):
        items, width, y = _measures(result, y + GAP, wide)
        content += items
        wide = max(wide, width)
    for title, entries in lists(result):
        content.append(c.sheet_list(title, entries, LEFT, y + GAP, wide))
        y = content[-1]['bounds']['y'] + content[-1]['bounds']['height']
    return content + c.moved_notes(view, elements, LEFT + wide + 24, TOP) + chips, None
