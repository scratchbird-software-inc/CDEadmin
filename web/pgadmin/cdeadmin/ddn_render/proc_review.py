##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Sprint review sheets, ``review.sheet@1`` (``rendering-review.md``; ``reviewSheet`` in ``graph-profiles.ts``): the sprint goal and label in a header band over four columns
of cards, Evidence, Outcomes, Feedback and Proposed backlog changes, with plain lines from evidence to outcomes and from feedback to changes, and a caption."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from .proc_sheets_common import (BLUE, DASH, GREEN, AMBER, LINE, PAD, PALE, PALE_AMBER, PALE_BLUE, PALE_GREEN, PALE_VIOLET, SLATE, VIOLET, Entry, Sheet, build as build_sheet, cut,
                                 label, rounded, wrap)
from .relations import label_width

PROFILE = 'review.sheet@1'
STATUSES = ('proposed', 'accepted', 'declined')


def _fields(kind: str, raw: Mapping[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    if kind in ('evidence', 'feedback') and raw.get('source'):
        out['source'] = raw['source']
    if kind == 'change' and raw.get('status') in STATUSES:
        out['status'] = raw['status']
    return out


def _small(entry: Entry) -> list[str]:
    return [*(['Source: ' + entry.fields['source']] if 'source' in entry.fields else []), *(['Status: ' + entry.fields['status']] if 'status' in entry.fields else [])]


def _colours(entry: Entry) -> tuple[str, str]:
    status = entry.fields.get('status')
    if entry.kind == 'outcome':
        return PALE_BLUE, BLUE
    if entry.kind == 'feedback':
        return PALE_AMBER, AMBER
    if entry.kind == 'change':
        return (PALE_GREEN, GREEN) if status == 'accepted' else (PALE, SLATE) if status == 'declined' else (PALE_VIOLET, VIOLET)
    return '#ffffff', LINE


def _header(left: float, top: float, width: float, options: Mapping[str, str]) -> tuple[float, list[dict[str, Any]]]:
    goal, sprint = options['sprint_goal'], options['sprint']
    lines = wrap(goal or 'No sprint goal written', width - 2 * PAD, 15)
    height = PAD + 15 + 19 * len(lines) + PAD
    prims = [rounded(left, top, width, height, PALE_BLUE, BLUE, 8, 1.5, None if goal else DASH), label('Sprint goal', left + PAD, top + PAD + 11, 11, font_weight=600, opacity=0.7)]
    if sprint:
        prims.append(label(cut(sprint, 300, 13), left + width - PAD, top + PAD + 12, 13, text_anchor='end', font_weight=700))
    for i, line in enumerate(lines):
        prims.append(label(line, left + PAD, top + PAD + 15 + 15 + 19 * i, 15, font_weight=700) if goal else label(line, left + PAD, top + PAD + 15 + 15 + 19 * i, 15, font_weight=400, opacity=0.7))
    return height, prims


def _caption(entries: Sequence[Entry]) -> str:
    n = {k: sum(1 for e in entries if e.kind == k) for k in ('evidence', 'outcome', 'feedback', 'change')}
    return '%d evidence, %s, %d feedback, %s' % (n['evidence'], '1 outcome' if n['outcome'] == 1 else '%d outcomes' % n['outcome'], n['feedback'],
                                                 '1 proposed change' if n['change'] == 1 else '%d proposed changes' % n['change'])


SHEET = Sheet(metadata='x_review', kinds=(('evidence', 'Evidence'), ('outcome', 'Outcomes'), ('feedback', 'Feedback'), ('change', 'Proposed backlog changes')), count_columns=4,
              fields=_fields, small=_small, colours=_colours, header=_header, caption=_caption, links=(('evidence', 'outcome'), ('feedback', 'change')),
              options=('sprint_goal', 'sprint'))


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    return build_sheet(SHEET, view, document, diagnostics)
