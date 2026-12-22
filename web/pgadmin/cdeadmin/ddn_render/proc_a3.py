##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A3 problem-solving sheets, ``a3.sheet@1`` (``rendering-a3.md``, ``a3Sheet`` in ``graph-profiles.ts``): a bordered sheet with an optional header strip and seven numbered
sections in two columns, each section as high as its own content, its entries stacked below its header."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from . import proc_kit_quality as kit
from .proc_flow import parse_day
from .proc_support import make_issue

SECTIONS = ('background', 'current', 'target', 'analysis', 'countermeasures', 'plan', 'followup')
NAMES = {'background': 'Background', 'current': 'Current condition', 'target': 'Target', 'analysis': 'Analysis', 'countermeasures': 'Countermeasures', 'plan': 'Plan', 'followup': 'Follow-up'}
DESCRIPTIONS = {'background': 'Why this matters', 'current': 'What is happening now', 'target': 'What we want to reach', 'analysis': 'Why it is happening',
                'countermeasures': 'What we will change', 'plan': 'Who does what, and by when', 'followup': 'How we will check it worked'}
COLOURS = {'background': ('#eff6ff', '#3b82f6'), 'current': ('#fef2f2', '#dc2626'), 'target': ('#f0fdfa', '#0d9488'), 'analysis': ('#f5f3ff', '#7c3aed'),
           'countermeasures': ('#fffbeb', '#d97706'), 'plan': ('#ecfeff', '#0891b2'), 'followup': ('#f7fee7', '#65a30d')}
KIND_COLOURS = {'fact': ('#f1f5f9', '#475569'), 'measure': ('#fffbeb', '#b45309'), 'action': ('#f0fdfa', '#0f766e'), 'evidence': ('#fef9c3', '#a16207')}
COUNTING = ('countermeasures', 'plan')
KINDS = ('fact', 'measure', 'action', 'evidence')


def issues(containers: list[parse.Record], objects: list[parse.Record]) -> list[dict[str, Any]]:
    """``computeA3`` issues. A missing section name or an entry in no section is marked ``incomplete`` (warning in a draft, error in a review); an unknown or doubled section,
    an entry in two sections, a due date that is not a day and a measure figure that is not a number are errors; empty, target, analysis and owner checks are warnings."""
    out: list[dict[str, Any]] = []
    by_id = {o.id: o for o in objects}
    placed: set[str] = set()
    in_container: set[str] = set()
    claimed: dict[str, parse.Record] = {}
    held: dict[str, list[parse.Record]] = {s: [] for s in SECTIONS}
    checked: set[str] = set()

    def kind_of(record: parse.Record) -> str:
        written = kit.text_of(kit.section(record.props, 'x_a3').get('kind'))
        return written if written in KINDS else ''

    def entry(record: parse.Record) -> None:
        if record.id in checked:
            return
        checked.add(record.id)
        x = kit.section(record.props, 'x_a3')
        title = kit.title_of(record)
        kind = kind_of(record)
        if kind == 'action':
            due = kit.text_of(x.get('due'))
            if due and parse_day(due) is None:
                out.append(make_issue('DDN-A3-DATE', '%s: the due date "%s" is not a date (use YYYY-MM-DD)' % (title, due), record.id, error=True))
        elif kind == 'measure':
            for name in ('baseline', 'target'):
                raw = x.get(name)
                if raw is not None and not (isinstance(raw, str) and raw.strip() == '') and kit.number_text(raw) is None:
                    out.append(make_issue('DDN-A3-NUMBER', '%s: the %s must be a number' % (title, name), record.id, error=True))

    for container in containers:
        written = kit.text_of(kit.section(container.props, 'x_a3').get('section'))
        section = None
        if not written:
            out.append(make_issue('DDN-A3-SECTION', 'A section needs x_a3.section: background, current, target, analysis, countermeasures, plan or followup', container.id, incomplete=True))
        elif written not in SECTIONS:
            out.append(make_issue('DDN-A3-SECTION', '"%s" is not an A3 section: use background, current, target, analysis, countermeasures, plan or followup' % written, container.id, error=True))
        elif written in claimed:
            out.append(make_issue('DDN-A3-SECTION', 'Two containers are the %s section; their entries are drawn together in it' % written, container.id, error=True))
            section = written
        else:
            claimed[written] = container
            section = written
        for member in kit.member_ids(container):
            if member not in by_id:
                continue
            if member in in_container:
                out.append(make_issue('DDN-A3-SECTION', 'An entry can be in only one section', container.id, error=True))
                continue
            in_container.add(member)
            entry(by_id[member])
            if section:
                held[section].append(by_id[member])
                placed.add(member)
    unplaced = [o for o in objects if o.id not in placed]
    for record in unplaced:
        entry(record)
        if record.id not in in_container:
            out.append(make_issue('DDN-A3-SECTION', 'This entry is in no section; it is listed under the sheet', record.id, incomplete=True))
    for section in SECTIONS:
        if not held[section]:
            out.append(make_issue('DDN-A3-EMPTY', 'The %s section has no entries' % NAMES[section], claimed[section].id if section in claimed else None))
    if 'target' in claimed and not any(kind_of(r) == 'measure' and kit.number_text(kit.section(r.props, 'x_a3').get('target')) is not None for r in held['target']):
        out.append(make_issue('DDN-A3-TARGET', 'The Target section has no measure entry with a numeric target', claimed['target'].id))
    if held['countermeasures'] and not held['analysis']:
        out.append(make_issue('DDN-A3-ANALYSIS', 'Countermeasures are written but the Analysis section has no entries: countermeasures need some analysis behind them', claimed['countermeasures'].id))
    for record in [r for s in SECTIONS for r in held[s]] + unplaced:
        if kind_of(record) == 'action' and not kit.text_of(kit.section(record.props, 'x_a3').get('owner')):
            out.append(make_issue('DDN-A3-OWNER', 'The action "%s" has no owner' % kit.title_of(record), record.id))
    return out
COL, GX, GY, SP, STRIP_H, STRIP_GAP, PAD, HEAD, COUNT_H, NUM_W, NUM_H = 390.0, 16.0, 16.0, 12.0, 32.0, 12.0, 10.0, 60.0, 22.0, 28.0, 24.0
ENTRY_GAP, EPAD, LINE, SMALL, MIN_ENTRY, BADGE_H, ROW_GAP = 8.0, 10.0, 17.0, 14.0, 36.0, 16.0, 6.0
ENTRY_W = COL - 2 * PAD
LIMIT = ENTRY_W - 2 * EPAD
SHEET_W = 2 * SP + 2 * COL + GX
SLATE, LINE_COLOUR = '#64748b', '#94a3b8'


class _Entry:
    def __init__(self, record: parse.Record) -> None:
        setting = kit.section(record.props, 'x_a3')
        kind = setting.get('kind')
        self.record = record
        self.kind = kind if kind in KIND_COLOURS else ''
        self.title = kit.title_of(record)
        self.note = kit.text_of(setting.get('note'))
        self.owner = kit.text_of(setting.get('owner'))
        self.due = kit.text_of(setting.get('due')) if self.kind == 'action' else ''
        self.baseline = kit.number_text(setting.get('baseline')) if self.kind == 'measure' else None
        self.target = kit.number_text(setting.get('target')) if self.kind == 'measure' else None
        self.unit = kit.text_of(setting.get('unit')) if self.kind == 'measure' else ''
        self.badge = 0.0
        self.height = 0.0
        self.lines: dict[str, list[str]] = {}

    def figures(self) -> str:
        if self.baseline is None and self.target is None:
            return ''
        text = '%s -> %s' % (self.baseline, self.target) if self.baseline is not None and self.target is not None else 'Baseline %s' % self.baseline if self.baseline is not None else 'Target %s' % self.target
        return text + (' ' + self.unit if self.unit else '')


def _measure(entry: _Entry) -> None:
    lines = entry.lines
    lines['title'] = kit.wrap(entry.title, LIMIT, 13)
    lines['note'] = kit.wrap(entry.note, LIMIT, 11) if entry.note else []
    figures = entry.figures()
    lines['figures'] = kit.wrap(figures, LIMIT, 12) if figures else []
    lines['owner'] = kit.wrap('Owner: ' + entry.owner, LIMIT, 11) if entry.owner else []
    lines['due'] = kit.wrap('Due: ' + entry.due, LIMIT, 11) if entry.due else []
    entry.badge = kit.estimate(entry.kind, 10) + 10 if entry.kind else 0.0
    c = EPAD
    if entry.kind:
        c += BADGE_H + 4
    c += LINE * len(lines['title'])
    if lines['note']:
        c += 4 + SMALL * len(lines['note'])
    if lines['figures']:
        c += ROW_GAP + SMALL * len(lines['figures']) + 4
    if lines['owner']:
        c += 4 + SMALL * len(lines['owner'])
    if lines['due']:
        c += 4 + SMALL * len(lines['due'])
    entry.height = max(MIN_ENTRY, c + EPAD)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    elements, _relations = kit.selected_records(view, document)
    objects = [r for r in elements if r.role == 'object']
    containers = [r for r in elements if r.role == 'container']
    entries = {r.id: _Entry(r) for r in objects}
    diagnostics.extend(issues(containers, objects))
    owner_text, date_text = kit.text_of(kit.option(view, 'owner')), kit.text_of(kit.option(view, 'date'))
    stripped = bool(owner_text or date_text)
    left, top = 20.0, 64.0
    col_top = top + SP + (STRIP_H + STRIP_GAP if stripped else 0.0)
    # the sections: the first container naming a section is that section; the entries of a second one are drawn with it; an entry belongs to the first container that lists it
    claimed: dict[str, parse.Record] = {}
    named: dict[str, str] = {}
    for c in containers:
        name = kit.text_of(kit.section(c.props, 'x_a3').get('section'))
        named[c.id] = name
        if name in SECTIONS and name not in claimed:
            claimed[name] = c
    owner_of: dict[str, parse.Record] = {}
    for c in containers:
        for ident in kit.member_ids(c):
            if ident in entries and ident not in owner_of:
                owner_of[ident] = c
    placed: dict[str, list[_Entry]] = {s: [] for s in SECTIONS}
    for c in containers:
        if named[c.id] in SECTIONS:
            for ident in kit.member_ids(c):
                if owner_of.get(ident) is c and entries[ident] not in placed[named[c.id]]:
                    placed[named[c.id]].append(entries[ident])
    placed_ids = {e.record.id for lst in placed.values() for e in lst}
    unplaced = [e for e in entries.values() if e.record.id not in placed_ids]
    for e in entries.values():
        _measure(e)
    counts = {s: (sum(1 for e in placed[s] if e.kind == 'action'), sum(1 for e in placed[s] if e.kind == 'action' and e.owner)) for s in SECTIONS}

    def head_of(s: str) -> float:
        return HEAD + (COUNT_H if s in COUNTING and counts[s][0] > 0 else 0.0)

    def height_of(s: str) -> float:
        lst = placed[s]
        return head_of(s) + (sum(e.height for e in lst) + ENTRY_GAP * (len(lst) - 1) if lst else MIN_ENTRY) + PAD

    place: dict[str, tuple[float, float, float]] = {}
    column_bottom = []
    for col in (0, 1):
        y = col_top
        for i, s in enumerate(SECTIONS):
            if (0 if i < 4 else 1) != col:
                continue
            h = height_of(s)
            place[s] = (left + SP + col * (COL + GX), y, h)
            y += h + GY
        column_bottom.append(y - GY)
    sheet_bottom = max(column_bottom) + SP
    sheet_h = sheet_bottom - top
    items: list[dict[str, Any]] = []
    anchor = objects[0] if objects else containers[0] if containers else None
    if anchor is not None:
        items.append(kit.item('view', kit.bounds(left, top, SHEET_W, sheet_h), [kit.rounded(left, top, SHEET_W, sheet_h, '#ffffff', SLATE, 10, 2)]))
    if anchor is not None and stripped:
        bx, by, bw = left + SP, top + SP, SHEET_W - 2 * SP
        prims = [kit.rounded(bx, by, bw, STRIP_H, '#f8fafc', LINE_COLOUR, 6, 1)]
        if owner_text:
            prims.append(kit.label('Owner: ' + owner_text, bx + 12, by + 21, 14, {'font-weight': 600}))
        if date_text:
            prims.append(kit.label('Date: ' + date_text, bx + bw - 12, by + 21, 14, {'text-anchor': 'end', 'font-weight': 600}))
        items.append(kit.item('view', kit.bounds(bx, by, bw, STRIP_H), prims))
    for i, s in enumerate(SECTIONS):
        x, y, h = place[s]
        pale, strong = COLOURS[s]
        lst = placed[s]
        head = head_of(s)
        prims = [kit.rounded(x, y, COL, h, pale, strong, 8, 1.5),
                 kit.rounded(x + PAD, y + PAD, NUM_W, NUM_H, '#ffffff', strong, 6, 1.5),
                 kit.label(str(i + 1), x + PAD + NUM_W / 2, y + PAD + 17, 14, {'text-anchor': 'middle', 'font-weight': 700}),
                 kit.label(NAMES[s], x + PAD + NUM_W + 8, y + PAD + 17, 15, {'font-weight': 600}),
                 kit.label(DESCRIPTIONS[s], x + PAD, y + PAD + 40, 11, {'opacity': 0.7})]
        if head > HEAD:
            actions, owned = counts[s]
            prims.append(kit.label('%d of %d %s %s an owner' % (owned, actions, 'action' if actions == 1 else 'actions', 'has' if actions == 1 else 'have'), x + PAD, y + HEAD + 14, 12,
                                   {'font-weight': 600, 'opacity': 0.9}))
        box = kit.bounds(x, y, COL, h)
        if s in claimed:
            items.append(kit.item(claimed[s].id, box, prims))
        elif anchor is not None:
            items.append(kit.item('view', box, prims))
        ey = y + head
        if not lst and anchor is not None:
            items.append(kit.item('view', kit.bounds(x + PAD, ey, ENTRY_W, MIN_ENTRY),
                                  [kit.rounded(x + PAD, ey, ENTRY_W, MIN_ENTRY, 'none', LINE_COLOUR, 4, 1, '4 3'),
                                   kit.label('None written', x + COL / 2, ey + 23, 12, {'text-anchor': 'middle', 'opacity': 0.7})]))
        for e in lst:
            x0 = x + PAD + EPAD
            ps = [kit.box(x + PAD, ey, ENTRY_W, e.height, '#ffffff', LINE_COLOUR, 1)]
            c = ey + EPAD
            if e.kind:
                fill, stroke = KIND_COLOURS[e.kind]
                ps += [kit.rounded(x0, c, e.badge, BADGE_H, fill, stroke, 8, 1), kit.label(e.kind, x0 + e.badge / 2, c + 12, 10, {'text-anchor': 'middle', 'font-weight': 700})]
                c += BADGE_H + 4
            ps += [kit.label(t, x0, c + 13 + LINE * k, 13) for k, t in enumerate(e.lines['title']) if t]
            c += LINE * len(e.lines['title'])
            if e.lines['note']:
                ps += [kit.label(t, x0, c + 4 + 11 + SMALL * k, 11, {'opacity': 0.7}) for k, t in enumerate(e.lines['note'])]
                c += 4 + SMALL * len(e.lines['note'])
            if e.lines['figures']:
                fy = c + ROW_GAP
                ps += [kit.label(t, x0, fy + 13 + SMALL * k, 12, {'font-weight': 600, 'opacity': 0.9}) for k, t in enumerate(e.lines['figures'])]
                c = fy + SMALL * len(e.lines['figures']) + 4
            for key in ('owner', 'due'):
                if e.lines[key]:
                    ps += [kit.label(t, x0, c + 4 + 11 + SMALL * k, 11, {'font-weight': 600, 'opacity': 0.85}) for k, t in enumerate(e.lines[key])]
                    c += 4 + SMALL * len(e.lines[key])
            items.append(kit.item(e.record.id, kit.bounds(x + PAD, ey, ENTRY_W, e.height), ps))
            ey += e.height + ENTRY_GAP
    for i, e in enumerate(unplaced):
        y = sheet_bottom + 28 + i * 22
        text = e.title + ' (no section)'
        items.append(kit.item(e.record.id, kit.bounds(left, y - 14, kit.estimate(text, 13) + 22, 18), [kit.box(left, y - 10, 10, 10, 'none', LINE_COLOUR, 1.2), kit.label(text, left + 16, y, 13)]))
    claimed_ids = {c.id for c in claimed.values()}
    for i, c in enumerate(c for c in containers if c.id not in claimed_ids):
        name = named[c.id]
        y = sheet_bottom + 28 + (len(unplaced) + i) * 22
        text = kit.title_of(c) + (' (no section set)' if not name else ' (a second %s)' % name if name in SECTIONS else ' (not a section)')
        items.append(kit.item(c.id, kit.bounds(left, y - 14, kit.estimate(text, 13) + 22, 18), [kit.box(left, y - 10, 10, 10, 'none', '#dc2626', 1.2), kit.label(text, left + 16, y, 13)]))
    items += kit.note_items(view, document, left + SHEET_W + 24, top)
    return items, None
