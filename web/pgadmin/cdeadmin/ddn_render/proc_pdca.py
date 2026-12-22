##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""PDCA and PDSA cycles (``rendering-pdca.md``): four stage boxes in a loop (Plan, Do, Check or Study, Act), the entries the team wrote in each, four arrows.

There is no search. Every size is a fixed number or the label estimate (section 2 of the chapter); the picture starts at the view's top (64) and left (20). The frame
of the view is taken from the extent of the items, as the reference scenes show."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from .proc_phases import (GREEN, LINE_GREY, RED, SLATE, box, caption_item, estimate, figure, gather, is_number, item, label, line, note_items, oval, polygon, rounded,
                          setting, text_of, title_of, wrap)
from .proc_phases import _member_ids, chosen_elements
from .proc_support import make_issue

STAGES = ('plan', 'do', 'check', 'act')
COLOURS = {'plan': ('#eff6ff', '#3b82f6'), 'do': ('#fffbeb', '#d97706'), 'check': ('#f5f3ff', '#7c3aed'), 'act': ('#f0fdfa', '#0d9488')}
DECISIONS = ('adopt', 'adapt', 'abandon')
W, GAP_X, GAP_Y, PAD, HEAD, ENTRY_GAP, ENTRY_PAD, LINE, SMALL = 320.0, 80.0, 70.0, 12.0, 44.0, 8.0, 10.0, 17.0, 14.0
MIN_ENTRY, MIN_ROW, CHIP_H, ROW_GAP, HEAD_LEN, HEAD_HALF = 36.0, 120.0, 18.0, 6.0, 10.0, 5.0
ENTRY_W = W - 2 * PAD
LIMIT = ENTRY_W - 2 * ENTRY_PAD
LEFT, TOP = 20.0, 64.0


def issues(view: parse.Record, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``computePdca`` issues. A missing stage name or an entry in no stage is marked ``incomplete`` (warning in a draft, error in a review); an unknown or doubled stage, an entry
    in two stages and a Check figure that is not a number are errors; an empty stage, a target without an observed value (or the reverse) and an unknown decision are warnings."""
    out: list[dict[str, Any]] = []
    chosen = chosen_elements(view, document)
    elements = [r for r in document['records'] if r.kind == 'element']
    objects = {r.id: r for r in chosen if r.role == 'object'}
    placed: set[str] = set()
    in_container: set[str] = set()
    claimed: dict[str, str] = {}
    held = {s: 0 for s in STAGES}
    checked: set[str] = set()

    def entry(record: parse.Record, stage: str | None) -> None:
        if record.id in checked:
            return
        checked.add(record.id)
        x = setting(record, 'x_pdca')
        title = title_of(record)
        if stage == 'check':
            for name in ('target', 'observed'):
                raw = x.get(name)
                if raw is not None and not (isinstance(raw, str) and raw.strip() == '') and not is_number(raw):
                    out.append(make_issue('DDN-PDCA-NUMBER', '%s: the %s must be a number' % (title, name), record.id, error=True))

            def given(raw: Any) -> bool:
                return raw is not None and not (isinstance(raw, str) and raw.strip() == '')
            if given(x.get('target')) != given(x.get('observed')):
                out.append(make_issue('DDN-PDCA-MEASURE', '%s: a target and an observed value go together; the mark met or not met needs both' % title, record.id))
        elif stage == 'act':
            decision = text_of(x.get('decision'))
            if decision and decision not in DECISIONS:
                out.append(make_issue('DDN-PDCA-DECISION', '%s: the decision "%s" is not adopt, adapt or abandon' % (title, decision), record.id))

    for container in (r for r in chosen if r.role == 'container'):
        written = text_of(setting(container, 'x_pdca').get('stage'))
        stage = None
        if not written:
            out.append(make_issue('DDN-PDCA-STAGE', 'A stage needs x_pdca.stage: plan, do, check or act', container.id, incomplete=True))
        elif written not in STAGES:
            out.append(make_issue('DDN-PDCA-STAGE', '"%s" is not a PDCA stage: use plan, do, check or act' % written, container.id, error=True))
        elif written in claimed:
            out.append(make_issue('DDN-PDCA-STAGE', 'Two containers are the %s stage; their entries are drawn together in it' % written, container.id, error=True))
            stage = written
        else:
            claimed[written] = container.id
            stage = written
        for member in _member_ids(container, elements):
            if member not in objects:
                continue
            if member in in_container:
                out.append(make_issue('DDN-PDCA-STAGE', 'An entry can be in only one stage', container.id, error=True))
                continue
            in_container.add(member)
            entry(objects[member], stage)
            if stage:
                held[stage] += 1
                placed.add(member)
    for ident, record in objects.items():
        if ident in placed:
            continue
        entry(record, None)
        if ident not in in_container:
            out.append(make_issue('DDN-PDCA-STAGE', 'This entry is in no stage; it is listed under the picture', ident, incomplete=True))
    for stage in STAGES:
        if not held[stage]:
            out.append(make_issue('DDN-PDCA-EMPTY', 'The %s stage has no entries' % stage, claimed.get(stage)))
    return out


def stage_title(stage: str, variant: str) -> str:
    return 'Study' if stage == 'check' and variant == 'pdsa' else stage.capitalize()


def _chip(word: str) -> float:
    return estimate(word, 11) + 12


class _Entry:
    """An entry with its lines and its height (section 4)."""

    def __init__(self, record: parse.Record, stage: str) -> None:
        self.record = record
        x = setting(record, 'x_pdca')
        self.title = title_of(record)
        note = x.get('note')
        self.note = note if isinstance(note, str) else ''
        self.measure = text_of(x.get('measure')) if stage == 'check' else ''
        target = x.get('target') if stage == 'check' and is_number(x.get('target')) else None
        observed = x.get('observed') if stage == 'check' and is_number(x.get('observed')) else None
        lower = x.get('direction') == 'lower'
        self.chip = ''
        if target is not None and observed is not None:
            self.chip = 'met' if (observed <= target if lower else observed >= target) else 'not met'
        parts = ([] if target is None else ['Target ' + figure(target)]) + ([] if observed is None else [('observed ' if target is not None else 'Observed ') + figure(observed)])
        text = ', '.join(parts) + (' (lower is better)' if parts and lower else '')
        decision = x.get('decision') if stage == 'act' else None
        self.pill = decision if isinstance(decision, str) and decision else ''
        self.title_lines = wrap(self.title, LIMIT, 13)
        self.note_lines = wrap(self.note, LIMIT, 11) if self.note else []
        self.measure_lines = wrap(self.measure, LIMIT, 11) if self.measure else []
        self.figure_lines = wrap(text, LIMIT - (_chip(self.chip) + 8 if self.chip else 0), 11) if text else []
        c = ENTRY_PAD + LINE * len(self.title_lines)
        if self.note_lines:
            c += 4 + SMALL * len(self.note_lines)
        if self.measure_lines:
            c += 4 + SMALL * len(self.measure_lines)
        if self.figure_lines:
            c += ROW_GAP + max(CHIP_H, SMALL * len(self.figure_lines) + 4)
        if self.pill:
            c += ROW_GAP + CHIP_H
        self.height = max(MIN_ENTRY, c + ENTRY_PAD)

    def draw(self, x: float, y: float) -> dict[str, Any]:
        x0 = x + PAD + ENTRY_PAD
        prims = [box(x + PAD, y, ENTRY_W, self.height, '#ffffff', LINE_GREY, 1)]
        c = y + ENTRY_PAD
        for k, text in enumerate(self.title_lines):
            if text:
                prims.append(label(text, x0, c + 13 + LINE * k, 13))
        c += LINE * len(self.title_lines)
        if self.note_lines:
            prims += [label(text, x0, c + 4 + 11 + SMALL * k, 11, opacity=0.7) for k, text in enumerate(self.note_lines)]
            c += 4 + SMALL * len(self.note_lines)
        if self.measure_lines:
            prims += [label(text, x0, c + 4 + 11 + SMALL * k, 11, **{'font-weight': 600, 'opacity': 0.85}) for k, text in enumerate(self.measure_lines)]
            c += 4 + SMALL * len(self.measure_lines)
        if self.figure_lines:
            fy = c + ROW_GAP
            cw = _chip(self.chip) if self.chip else 0.0
            if self.chip:
                met = self.chip == 'met'
                prims += [rounded(x0, fy, cw, CHIP_H, '#dcfce7' if met else '#fef2f2', GREEN if met else '#b91c1c', 9, 1),
                          label(self.chip, x0 + cw / 2, fy + 13, 11, **{'text-anchor': 'middle', 'font-weight': 700})]
            prims += [label(text, x0 + (cw + 8 if self.chip else 0), fy + 13 + SMALL * k, 11, opacity=0.85) for k, text in enumerate(self.figure_lines)]
            c = fy + max(CHIP_H, SMALL * len(self.figure_lines) + 4)
        if self.pill:
            fy = c + ROW_GAP
            cw = _chip(self.pill)
            good = self.pill in DECISIONS
            prims += [rounded(x0, fy, cw, CHIP_H, '#f1f5f9', '#475569' if good else '#b45309', 9, 1, None if good else '4 3'),
                      label(self.pill, x0 + cw / 2, fy + 13, 11, **{'text-anchor': 'middle', 'font-weight': 700})]
        return item(self.record.id, x + PAD, y, ENTRY_W, self.height, prims)


def _arrow(a: tuple[float, float], z: tuple[float, float], dash: str | None = None, caption: str = '') -> dict[str, Any]:
    dx = (z[0] > a[0]) - (z[0] < a[0])
    dy = (z[1] > a[1]) - (z[1] < a[1])
    base = (z[0] - dx * HEAD_LEN, z[1] - dy * HEAD_LEN)
    wings = [(base[0], z[1] - HEAD_HALF), (base[0], z[1] + HEAD_HALF)] if dx else [(z[0] - HEAD_HALF, base[1]), (z[0] + HEAD_HALF, base[1])]
    prims = [line(a, base, SLATE, 2, dash), polygon([z, wings[0], wings[1]], SLATE, SLATE, 1)]
    if dx:
        x, y, w, h = min(a[0], z[0]), z[1] - HEAD_HALF, abs(z[0] - a[0]), 2 * HEAD_HALF
    else:
        x, y, w, h = z[0] - HEAD_HALF, min(a[1], z[1]), 2 * HEAD_HALF, abs(z[1] - a[1])
    if caption:
        prims.append(label(caption, a[0] + 10, (a[1] + z[1]) / 2 + 4, 12, opacity=0.8))
        w += 5 + estimate(caption, 12)
    return item('view', x, y, w, h, prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    options = (view.props.get('projection') or {}).get('options') if isinstance(view.props.get('projection'), Mapping) else None
    variant = 'pdsa' if isinstance(options, Mapping) and isinstance(options.get('variant'), str) and options['variant'].strip() == 'pdsa' else 'pdca'
    diagnostics.extend(issues(view, document))
    found = gather(view, document, 'x_pdca', 'stage', STAGES)
    entries = {stage: [_Entry(r, stage) for r in found.entries[stage]] for stage in STAGES}

    def natural(stage: str) -> float:
        rows = entries[stage]
        return HEAD + (sum(e.height for e in rows) + ENTRY_GAP * (len(rows) - 1) if rows else MIN_ENTRY) + PAD
    row1 = max(MIN_ROW, natural('plan'), natural('do'))
    row2 = max(MIN_ROW, natural('check'), natural('act'))
    xl, xr, y_top = LEFT, LEFT + W + GAP_X, TOP
    y_bottom = y_top + row1 + GAP_Y
    spot = {'plan': (xl, y_top, row1, 1), 'do': (xr, y_top, row1, 2), 'check': (xr, y_bottom, row2, 3), 'act': (xl, y_bottom, row2, 4)}
    out: list[dict[str, Any]] = []
    for stage in STAGES:
        x, y, height, number = spot[stage]
        pale, strong = COLOURS[stage]
        title = stage_title(stage, variant)
        prims = [rounded(x, y, W, height, pale, strong, 8, 1.5), oval(x + 12, y + 10, 24, 24, '#ffffff', strong, 1.5),
                 label(str(number), x + 24, y + 27, 13, **{'text-anchor': 'middle', 'font-weight': 700}), label(title, x + 46, y + 28, 16, **{'font-weight': 600})]
        container = found.claimed.get(stage)
        out.append(item(container.id if container else 'view', x, y, W, height, prims))
        ey = y + HEAD
        if not entries[stage]:
            out.append(item('view', x + PAD, ey, ENTRY_W, MIN_ENTRY, [rounded(x + PAD, ey, ENTRY_W, MIN_ENTRY, 'none', LINE_GREY, 4, 1, '4 3'),
                                                                     label('None written', x + W / 2, ey + 23, 12, **{'text-anchor': 'middle', 'opacity': 0.7})]))
        for entry in entries[stage]:
            out.append(entry.draw(x, ey))
            ey += entry.height + ENTRY_GAP
    out.append(_arrow((xl + W, y_top + row1 / 2), (xr, y_top + row1 / 2)))
    out.append(_arrow((xr + W / 2, y_top + row1), (xr + W / 2, y_bottom)))
    out.append(_arrow((xr, y_bottom + row2 / 2), (xl + W, y_bottom + row2 / 2)))
    out.append(_arrow((xl + W / 2, y_bottom), (xl + W / 2, y_top + row1), '6 4', 'next cycle'))
    bottom = y_bottom + row2
    for k, record in enumerate(found.unplaced):
        out.append(caption_item(record.id, title_of(record) + ' (no stage)', LEFT, bottom + 28 + k * 22, LINE_GREY))
    for k, (container, written) in enumerate(found.rejected):
        text = title_of(container) + (' (no stage set)' if not written else ' (a second %s stage)' % written if written in STAGES else ' (not a PDCA stage)')
        out.append(caption_item(container.id, text, LEFT, bottom + 28 + (len(found.unplaced) + k) * 22, RED))
    out += note_items(view, document, found, LEFT + 2 * W + GAP_X + 24, TOP, diagnostics)
    return out, None
