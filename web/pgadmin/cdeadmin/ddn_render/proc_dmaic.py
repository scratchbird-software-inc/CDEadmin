##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""DMAIC projects (``rendering-dmaic.md``): five chevrons (Define, Measure, Analyze, Improve, Control) over five equally high columns of entries, a review gate in the
gap after each of the first four.

There is no search. Every size is a fixed number or the label estimate (section 2 of the chapter); the picture starts at the view's top (64) and left (20). The frame
of the view is taken from the extent of the items, as the reference scenes show."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from .proc_phases import (GREEN, LINE_GREY, RED, SLATE, box, caption_item, chosen_elements, estimate, figure, gather, is_number, item, label, line, note_items, oval, path, polygon, rounded,
                          setting, text_of, title_of, wrap, _member_ids)

PHASES = ('define', 'measure', 'analyze', 'improve', 'control')
COLOURS = {'define': ('#eff6ff', '#3b82f6'), 'measure': ('#fffbeb', '#d97706'), 'analyze': ('#f5f3ff', '#7c3aed'), 'improve': ('#f0fdfa', '#0d9488'), 'control': ('#fdf2f8', '#db2777')}
KINDS = {'artifact': ('#f1f5f9', '#475569'), 'measure': ('#fffbeb', '#b45309'), 'analysis': ('#f5f3ff', '#6d28d9'), 'action': ('#f0fdfa', '#0f766e'), 'evidence': ('#fef9c3', '#a16207')}
COL, GAP, CHEV_H, TIP, COL_GAP, PAD, ENTRY_GAP, ENTRY_PAD, LINE, SMALL = 220.0, 96.0, 56.0, 20.0, 10.0, 8.0, 8.0, 10.0, 17.0, 14.0
MIN_ENTRY, MIN_COL, BADGE_H, ROW_GAP, GATE_R = 36.0, 120.0, 16.0, 6.0, 11.0
ENTRY_W = COL - 2 * PAD
LIMIT = ENTRY_W - 2 * ENTRY_PAD
GATE_LIMIT = GAP - 8
LEFT, TOP = 20.0, 64.0
COL_TOP = TOP + CHEV_H + COL_GAP


def measure_text(baseline: Any, target: Any, unit: str) -> str:
    """The numbers as written: ``b -> t``, ``Baseline b`` or ``Target t``, then the unit; a unit with no number draws nothing."""
    if is_number(baseline) and is_number(target):
        text = '%s -> %s' % (figure(baseline), figure(target))
    elif is_number(baseline):
        text = 'Baseline ' + figure(baseline)
    elif is_number(target):
        text = 'Target ' + figure(target)
    else:
        return ''
    return text + (' ' + unit if unit else '')


class _Entry:
    def __init__(self, record: parse.Record) -> None:
        self.record = record
        x = setting(record, 'x_dmaic')
        kind = x.get('kind')
        self.kind = kind if isinstance(kind, str) and kind in KINDS else ''
        self.title = title_of(record)
        note = x.get('note')
        self.note = note if isinstance(note, str) else ''
        self.figures = measure_text(x.get('baseline'), x.get('target'), text_of(x.get('unit'))) if self.kind == 'measure' else ''
        self.badge = estimate(self.kind, 10) + 10 if self.kind else 0.0
        self.title_lines = wrap(self.title, LIMIT, 13)
        self.note_lines = wrap(self.note, LIMIT, 11) if self.note else []
        self.figure_lines = wrap(self.figures, LIMIT, 12) if self.figures else []
        c = ENTRY_PAD + (BADGE_H + 4 if self.kind else 0) + LINE * len(self.title_lines)
        if self.note_lines:
            c += 4 + SMALL * len(self.note_lines)
        if self.figure_lines:
            c += ROW_GAP + SMALL * len(self.figure_lines) + 4
        self.height = max(MIN_ENTRY, c + ENTRY_PAD)

    def draw(self, x: float, y: float) -> dict[str, Any]:
        x0 = x + PAD + ENTRY_PAD
        prims = [box(x + PAD, y, ENTRY_W, self.height, '#ffffff', LINE_GREY, 1)]
        c = y + ENTRY_PAD
        if self.kind:
            fill, stroke = KINDS[self.kind]
            prims += [rounded(x0, c, self.badge, BADGE_H, fill, stroke, 8, 1), label(self.kind, x0 + self.badge / 2, c + 12, 10, **{'text-anchor': 'middle', 'font-weight': 700})]
            if self.kind == 'evidence':
                ex = x0 + self.badge + 6
                prims += [oval(ex, c + 1, 10, 10, fill, stroke, 1.5), line((ex + 8.5, c + 9.5), (ex + 13, c + 14), stroke, 1.5)]
            c += BADGE_H + 4
        for k, text in enumerate(self.title_lines):
            if text:
                prims.append(label(text, x0, c + 13 + LINE * k, 13))
        c += LINE * len(self.title_lines)
        if self.note_lines:
            prims += [label(text, x0, c + 4 + 11 + SMALL * k, 11, opacity=0.7) for k, text in enumerate(self.note_lines)]
            c += 4 + SMALL * len(self.note_lines)
        if self.figure_lines:
            fy = c + ROW_GAP
            prims += [label(text, x0, fy + 13 + SMALL * k, 12, **{'font-weight': 600, 'opacity': 0.9}) for k, text in enumerate(self.figure_lines)]
        return item(self.record.id, x + PAD, y, ENTRY_W, self.height, prims)


def _given(value: Any) -> bool:
    return value is not None and not (isinstance(value, str) and value.strip() == '')


def _diagnostic(code: str, message: str, key: str | None, *, error: bool = False, incomplete: bool = False) -> dict[str, Any]:
    """The severity of a DMAIC issue, as ``completeProfileDiagnostics`` gives it: a missing phase name or an entry in no phase is only incomplete (a warning in a draft, an
    error in a review, ``scene.apply_review``), every other phase issue and a measure that is not a number are errors, the rest warnings."""
    return {'code': code, 'severity': 'error' if error else 'warning', 'message': message, 'target': key or 'view', **({'incomplete': True} if incomplete else {})}


def issues(view: parse.Record, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``computeDmaic``'s issues: five phases, each named once; entries in a phase; baseline and target are numbers; a passed gate does not follow an open one."""
    chosen = chosen_elements(view, document)
    elements = [r for r in document['records'] if r.kind == 'element']
    entries = [r for r in chosen if r.role == 'object']
    by_id = {e.id: e for e in entries}
    out: list[dict[str, Any]] = []
    built: set[str] = set()

    def build_entry(entry: parse.Record) -> None:
        x = setting(entry, 'x_dmaic')
        if text_of(x.get('kind')) != 'measure':
            return
        for name in ('baseline', 'target'):
            if _given(x.get(name)) and not is_number(x.get(name)):
                out.append(_diagnostic('DDN-DMAIC-NUMBER', '%s: the %s must be a number' % (title_of(entry), name), entry.id, error=True))
    placed: dict[str, str] = {}
    in_container: set[str] = set()
    claimed: dict[str, parse.Record] = {}
    held: dict[str, list[parse.Record]] = {p: [] for p in PHASES}
    for container in (r for r in chosen if r.role == 'container'):
        written = text_of(setting(container, 'x_dmaic').get('phase'))
        phase: str | None = None
        if not written:
            out.append(_diagnostic('DDN-DMAIC-PHASE', 'A phase needs x_dmaic.phase: define, measure, analyze, improve or control', container.id, incomplete=True))
        elif written not in PHASES:
            out.append(_diagnostic('DDN-DMAIC-PHASE', '"%s" is not a DMAIC phase: use define, measure, analyze, improve or control' % written, container.id, error=True))
        elif written in claimed:
            out.append(_diagnostic('DDN-DMAIC-PHASE', 'Two containers are the %s phase; their entries are drawn together in it' % written, container.id, error=True))
            phase = written
        else:
            claimed[written] = container
            phase = written
        for member in _member_ids(container, elements):
            if member not in by_id:
                continue
            if member in in_container:
                out.append(_diagnostic('DDN-DMAIC-PHASE', 'An entry can be in only one phase', container.id, error=True))
                continue
            in_container.add(member)
            build_entry(by_id[member])
            built.add(member)
            if phase:
                held[phase].append(by_id[member])
                placed[member] = phase
    for entry in entries:
        if entry.id in placed:
            continue
        if entry.id not in built:
            build_entry(entry)
        if entry.id not in in_container:
            out.append(_diagnostic('DDN-DMAIC-PHASE', 'This entry is in no phase; it is listed under the picture', entry.id, incomplete=True))
    for phase in PHASES:
        if not held[phase]:
            out.append(_diagnostic('DDN-DMAIC-EMPTY', 'The %s phase has no entries' % phase, claimed[phase].id if phase in claimed else None))
    open_gates: list[str] = []
    for phase in PHASES:
        owner = claimed.get(phase)
        passed = phase != 'control' and owner is not None and text_of(setting(owner, 'x_dmaic').get('gate')) == 'passed'
        if passed and owner is not None:
            if open_gates:
                out.append(_diagnostic('DDN-DMAIC-ORDER', 'The %s gate is passed but the %s gate is still open' % (phase, open_gates[0]), owner.id))
            if not any(text_of(setting(e, 'x_dmaic').get('kind')) in ('evidence', 'artifact') for e in held[phase]):
                out.append(_diagnostic('DDN-DMAIC-EVIDENCE', 'The %s gate is passed but the phase has no entry of kind evidence or artifact to review' % phase, owner.id))
        else:
            open_gates.append(phase)
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    diagnostics.extend(issues(view, document))
    found = gather(view, document, 'x_dmaic', 'phase', PHASES)
    entries = {phase: [_Entry(r) for r in found.entries[phase]] for phase in PHASES}

    def natural(phase: str) -> float:
        rows = entries[phase]
        return PAD + (sum(e.height for e in rows) + ENTRY_GAP * (len(rows) - 1) if rows else MIN_ENTRY) + PAD
    col_h = max(MIN_COL, *(natural(p) for p in PHASES))
    out: list[dict[str, Any]] = []
    bottom = COL_TOP + col_h
    for i, phase in enumerate(PHASES):
        x = LEFT + i * (COL + GAP)
        pale, strong = COLOURS[phase]
        title = phase.capitalize()
        container = found.claimed.get(phase)
        prims = [polygon([(x, TOP), (x + COL - TIP, TOP), (x + COL, TOP + CHEV_H / 2), (x + COL - TIP, TOP + CHEV_H), (x, TOP + CHEV_H)], pale, strong, 1.5),
                 label(title, x + (COL - TIP) / 2, TOP + CHEV_H / 2 + 6, 16, **{'text-anchor': 'middle', 'font-weight': 600}), rounded(x, COL_TOP, COL, col_h, pale, strong, 8, 1.5)]
        out.append(item(container.id if container else 'view', x, TOP, COL, COL_TOP + col_h - TOP, prims))
        y = COL_TOP + PAD
        if not entries[phase]:
            out.append(item('view', x + PAD, y, ENTRY_W, MIN_ENTRY, [rounded(x + PAD, y, ENTRY_W, MIN_ENTRY, 'none', LINE_GREY, 4, 1, '4 3'),
                                                                   label('None written', x + COL / 2, y + 23, 12, **{'text-anchor': 'middle', 'opacity': 0.7})]))
        for entry in entries[phase]:
            out.append(entry.draw(x, y))
            y += entry.height + ENTRY_GAP
        if i < len(PHASES) - 1:                                             # the gate at the end of the phase, in the gap before the next (Control has none)
            setup = setting(container, 'x_dmaic') if container else {}
            cx, my = x + COL + GAP / 2, TOP + CHEV_H / 2
            passed = text_of(setup.get('gate')) == 'passed'
            gate_note = setup.get('gate_note')
            lines = wrap(gate_note, GATE_LIMIT, 11) if isinstance(gate_note, str) and gate_note.strip() else []
            gate = [oval(cx - GATE_R, my - GATE_R, 2 * GATE_R, 2 * GATE_R, GREEN if passed else '#ffffff', GREEN if passed else SLATE, 2)]
            if passed:
                gate += [line((cx - 5, my), (cx - 1.5, my + 4), '#ffffff', 2.5), line((cx - 1.5, my + 4), (cx + 5, my - 4), '#ffffff', 2.5)]
            gate.append(label('passed' if passed else 'open', cx, my + 26, 11, **{'text-anchor': 'middle', 'font-weight': 700}))
            gate += [label(text, cx, my + 41 + SMALL * k, 11, **{'text-anchor': 'middle', 'opacity': 0.8}) for k, text in enumerate(lines)]
            gate_bottom = my + 41 + SMALL * (len(lines) - 1) + 4 if lines else my + 30
            bottom = max(bottom, gate_bottom)
            out.append(item('view', x + COL, TOP, GAP, gate_bottom - TOP, gate))
    for k, record in enumerate(found.unplaced):
        out.append(caption_item(record.id, title_of(record) + ' (no phase)', LEFT, bottom + 28 + k * 22, LINE_GREY))
    for k, (container, written) in enumerate(found.rejected):
        text = title_of(container) + (' (no phase set)' if not written else ' (a second %s phase)' % written if written in PHASES else ' (not a DMAIC phase)')
        out.append(caption_item(container.id, text, LEFT, bottom + 28 + (len(found.unplaced) + k) * 22, RED))
    out += note_items(view, document, found, LEFT + (len(PHASES) - 1) * (COL + GAP) + COL + 24, TOP, diagnostics)
    return out, None
