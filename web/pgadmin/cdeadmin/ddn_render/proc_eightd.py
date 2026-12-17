##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Eight disciplines reports (``rendering-eight-disciplines.md``): a summary strip over eight panels (D1 to D8) in two rows of four, with the entries the team wrote.

There is no search. Every size is a fixed number or the label estimate (section 2 of the chapter); the picture starts at the view's top (64) and left (20). The frame
of the view is taken from the extent of the items, as the reference scenes show."""

from __future__ import annotations

from typing import Any, Mapping

from . import parse
from .proc_phases import (GREEN, LINE_GREY, RED, SLATE, box, caption_item, estimate, gather, item, label, line, note_items, oval, path, rounded, setting, text_of, title_of, wrap)

DISCIPLINES = ('d1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8')
COLOURS = {'d1': ('#eff6ff', '#3b82f6'), 'd2': ('#fef2f2', '#dc2626'), 'd3': ('#fffbeb', '#d97706'), 'd4': ('#f5f3ff', '#7c3aed'), 'd5': ('#f0fdfa', '#0d9488'),
           'd6': ('#ecfeff', '#0891b2'), 'd7': ('#f7fee7', '#65a30d'), 'd8': ('#fdf2f8', '#db2777')}
KINDS = {'member': ('#eff6ff', '#1d4ed8'), 'fact': ('#f1f5f9', '#475569'), 'containment': ('#fffbeb', '#b45309'), 'cause': ('#fef2f2', '#b91c1c'),
         'action': ('#f0fdfa', '#0f766e'), 'validation': ('#ecfeff', '#0e7490'), 'prevention': ('#f7fee7', '#4d7c0f')}
NAMES = {'d1': 'Team', 'd2': 'Problem', 'd3': 'Containment', 'd4': 'Causes', 'd5': 'Corrective actions', 'd6': 'Fix and validate', 'd7': 'Prevention', 'd8': 'Closure'}
DESCRIPTIONS = {'d1': 'Who is on the team', 'd2': 'What went wrong', 'd3': 'How customers stay protected', 'd4': 'Why it happened', 'd5': 'What will fix the causes',
                'd6': 'Proof that the fix works', 'd7': 'How it will not come back', 'd8': 'Review and close'}
W, GX, GY, PAD, HEAD, COUNT_H, NUM_W, NUM_H, MARK_R, STRIP_H, STRIP_GAP, MIN_PANEL = 270.0, 16.0, 16.0, 10.0, 60.0, 22.0, 36.0, 24.0, 9.0, 32.0, 12.0, 120.0
ENTRY_GAP, EPAD, LINE, SMALL, MIN_ENTRY, BADGE_H, CAUSE_R = 8.0, 10.0, 17.0, 14.0, 36.0, 16.0, 6.0
ENTRY_W = W - 2 * PAD
LIMIT = ENTRY_W - 2 * EPAD
STEP = W + GX
LEFT, TOP = 20.0, 64.0
ROW_TOP = TOP + STRIP_H + STRIP_GAP


class _Entry:
    def __init__(self, record: parse.Record) -> None:
        self.record = record
        x = setting(record, 'x_eightd')
        kind = x.get('kind')
        self.kind = kind if isinstance(kind, str) and kind in KINDS else ''
        self.title = title_of(record)
        note, owner = x.get('note'), x.get('owner')
        self.note = note if isinstance(note, str) else ''
        self.owner = owner if isinstance(owner, str) else ''
        self.verified = self.kind == 'cause' and (x.get('verified') == 'yes' or x.get('verified') is True)
        self.badge = estimate(self.kind, 10) + 10 if self.kind else 0.0
        self.title_lines = wrap(self.title, LIMIT, 13)
        self.note_lines = wrap(self.note, LIMIT, 11) if self.note else []
        self.owner_lines = wrap('Owner: ' + self.owner, LIMIT, 11) if self.owner else []
        c = EPAD + (BADGE_H + 4 if self.kind else 0) + LINE * len(self.title_lines)
        if self.note_lines:
            c += 4 + SMALL * len(self.note_lines)
        if self.owner_lines:
            c += 4 + SMALL * len(self.owner_lines)
        self.height = max(MIN_ENTRY, c + EPAD)

    def draw(self, x: float, y: float) -> dict[str, Any]:
        x0 = x + PAD + EPAD
        prims = [box(x + PAD, y, ENTRY_W, self.height, '#ffffff', LINE_GREY, 1)]
        c = y + EPAD
        if self.kind:
            fill, stroke = KINDS[self.kind]
            prims += [rounded(x0, c, self.badge, BADGE_H, fill, stroke, 8, 1), label(self.kind, x0 + self.badge / 2, c + 12, 10, **{'text-anchor': 'middle', 'font-weight': 700})]
            if self.kind == 'cause':
                mx, my = x0 + LIMIT - CAUSE_R, c + 8
                prims.append(oval(mx - CAUSE_R, my - CAUSE_R, 2 * CAUSE_R, 2 * CAUSE_R, GREEN if self.verified else '#ffffff', GREEN if self.verified else SLATE, 1.5))
                if self.verified:
                    prims += [line((mx - 3, my), (mx - 1, my + 2.5), '#ffffff', 1.8), line((mx - 1, my + 2.5), (mx + 3, my - 2.5), '#ffffff', 1.8)]
                prims.append(label('verified' if self.verified else 'not verified', mx - CAUSE_R - 4, c + 12, 10, **{'text-anchor': 'end', 'font-weight': 600, 'opacity': 0.8}))
            c += BADGE_H + 4
        for k, text in enumerate(self.title_lines):
            if text:
                prims.append(label(text, x0, c + 13 + LINE * k, 13))
        c += LINE * len(self.title_lines)
        if self.note_lines:
            prims += [label(text, x0, c + 4 + 11 + SMALL * k, 11, opacity=0.7) for k, text in enumerate(self.note_lines)]
            c += 4 + SMALL * len(self.note_lines)
        if self.owner_lines:
            prims += [label(text, x0, c + 4 + 11 + SMALL * k, 11, **{'font-weight': 600, 'opacity': 0.85}) for k, text in enumerate(self.owner_lines)]
        return item(self.record.id, x + PAD, y, ENTRY_W, self.height, prims)


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    found = gather(view, document, 'x_eightd', 'discipline', DISCIPLINES)
    entries = {d: [_Entry(r) for r in found.entries[d]] for d in DISCIPLINES}
    status = {}
    for d in DISCIPLINES:
        container = found.claimed.get(d)
        written = text_of(setting(container, 'x_eightd').get('status')) if container else ''
        status[d] = written if written in ('active', 'done') else 'open'
    causes = [e for e in entries['d4'] if e.kind == 'cause']
    verified = sum(1 for e in causes if e.verified)
    done = sum(1 for d in DISCIPLINES if status[d] == 'done')

    def head_of(d: str) -> float:
        return HEAD + (COUNT_H if d == 'd4' and causes else 0)

    def natural(d: str) -> float:
        rows = entries[d]
        return head_of(d) + (sum(e.height for e in rows) + ENTRY_GAP * (len(rows) - 1) if rows else MIN_ENTRY) + PAD
    row_h = [max(MIN_PANEL, *(natural(d) for d in DISCIPLINES[r * 4:r * 4 + 4])) for r in (0, 1)]
    out: list[dict[str, Any]] = []
    text = '%d of 8 disciplines done' % done
    strip_w = 4 * W + 3 * GX
    out.append(item('view', LEFT, TOP, strip_w, STRIP_H, [rounded(LEFT, TOP, strip_w, STRIP_H, '#f8fafc', LINE_GREY, 6, 1), label(text, LEFT + 12, TOP + 21, 14, **{'font-weight': 600})]))
    bottom = ROW_TOP + row_h[0] + GY + row_h[1]
    for i, d in enumerate(DISCIPLINES):
        row = i // 4
        x = LEFT + (i % 4) * STEP
        y = ROW_TOP + (0 if row == 0 else row_h[0] + GY)
        h = row_h[row]
        pale, strong = COLOURS[d]
        head = head_of(d)
        cx, cy = x + W - PAD - MARK_R, y + PAD + 12
        prims = [rounded(x, y, W, h, pale, strong, 8, 1.5), rounded(x + PAD, y + PAD, NUM_W, NUM_H, '#ffffff', strong, 6, 1.5),
                 label('D%d' % (i + 1), x + PAD + NUM_W / 2, y + PAD + 17, 14, **{'text-anchor': 'middle', 'font-weight': 700}),
                 label(NAMES[d], x + PAD + NUM_W + 8, y + PAD + 17, 15, **{'font-weight': 600}),
                 oval(cx - MARK_R, cy - MARK_R, 2 * MARK_R, 2 * MARK_R, GREEN if status[d] == 'done' else '#ffffff', GREEN if status[d] == 'done' else SLATE, 2)]
        if status[d] == 'active':
            prims.append(path('M%s,%sA%s,%s 0 0,0 %s,%sZ' % (_n(cx), _n(cy - MARK_R), _n(MARK_R), _n(MARK_R), _n(cx), _n(cy + MARK_R)), SLATE, SLATE, 1))
        if status[d] == 'done':
            prims += [line((cx - 5, cy), (cx - 1.5, cy + 4), '#ffffff', 2.5), line((cx - 1.5, cy + 4), (cx + 5, cy - 4), '#ffffff', 2.5)]
        prims.append(label(DESCRIPTIONS[d], x + PAD, y + PAD + 40, 11, opacity=0.7))
        if d == 'd4' and causes:
            prims.append(label('%d of %d %s verified' % (verified, len(causes), 'cause' if len(causes) == 1 else 'causes'), x + PAD, y + HEAD + 14, 12, **{'font-weight': 600, 'opacity': 0.9}))
        container = found.claimed.get(d)
        out.append(item(container.id if container else 'view', x, y, W, h, prims))
        ey = y + head
        if not entries[d]:
            out.append(item('view', x + PAD, ey, ENTRY_W, MIN_ENTRY, [rounded(x + PAD, ey, ENTRY_W, MIN_ENTRY, 'none', LINE_GREY, 4, 1, '4 3'),
                                                                     label('None written', x + W / 2, ey + 23, 12, **{'text-anchor': 'middle', 'opacity': 0.7})]))
        for entry in entries[d]:
            out.append(entry.draw(x, ey))
            ey += entry.height + ENTRY_GAP
    for k, record in enumerate(found.unplaced):
        out.append(caption_item(record.id, title_of(record) + ' (no discipline)', LEFT, bottom + 28 + k * 22, LINE_GREY))
    for k, (container, written) in enumerate(found.rejected):
        label_text = title_of(container) + (' (no discipline set)' if not written else ' (a second %s)' % written if written in DISCIPLINES else ' (not a discipline)')
        out.append(caption_item(container.id, label_text, LEFT, bottom + 28 + (len(found.unplaced) + k) * 22, RED))
    out += note_items(view, document, found, LEFT + 4 * W + 3 * GX + 24, TOP, diagnostics)
    return out, None


def _n(value: float) -> str:
    text = ('%.3f' % value).rstrip('0').rstrip('.')
    return text or '0'
