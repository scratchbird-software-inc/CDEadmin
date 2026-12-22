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
from .proc_agile_common import option
from .proc_sheets_common import _meta, _selected, text as _text
from .proc_support import make_issue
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


def _checked_links(view: parse.Record, document: Mapping[str, Any], kinds: Mapping[str, str], allowed: Sequence[tuple[str, str]], code: str, message: str,
                   out: list[dict[str, Any]]) -> set[tuple[str, str]]:
    """Each different link between two entries is checked once; a pair of kinds the profile does not allow is an error on its first end. Returns the allowed pairs seen."""
    seen: set[tuple[str, str]] = set()
    good: set[tuple[str, str]] = set()
    for rel in _selected(view, document)[1]:
        if len(rel.endpoints) < 2 or rel.endpoints[0] not in kinds or rel.endpoints[1] not in kinds or (rel.endpoints[0], rel.endpoints[1]) in seen:
            continue
        pair = (rel.endpoints[0], rel.endpoints[1])
        seen.add(pair)
        if (kinds[pair[0]], kinds[pair[1]]) in allowed:
            good.add(pair)
        else:
            out.append(make_issue(code, message, pair[0], error=True))
    return good


def _issues(view: parse.Record, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``computeReview`` with the severities of ``completeProfileDiagnostics``: a missing sprint goal or kind is ``incomplete`` (warning in a draft, error in a review);
    an unknown kind and a link joining another pair are errors; the rest are warnings."""
    out: list[dict[str, Any]] = []
    if not option(view, 'sprint_goal'):
        out.append(make_issue('DDN-REVIEW-GOAL', 'A review sheet needs a sprint goal: set the view option sprint_goal', None, incomplete=True))
    kinds: dict[str, str] = {}
    for n in (n for n in _selected(view, document)[0] if n.role == 'object'):
        m = _meta(n, 'x_review')
        written, status = _text(m.get('kind')), _text(m.get('status'))
        kind = written if written in ('evidence', 'outcome', 'feedback', 'change') else ''
        kinds[n.id] = kind
        if not written:
            out.append(make_issue('DDN-REVIEW-KIND', 'This entry has no kind: set x_review.kind to evidence, outcome, feedback or change', n.id, incomplete=True))
        elif not kind:
            out.append(make_issue('DDN-REVIEW-KIND', 'kind is evidence, outcome, feedback or change, and "%s" is none of them' % written, n.id, error=True))
        if status:
            if kind and kind != 'change':
                out.append(make_issue('DDN-REVIEW-STATUS', 'A status is read on a proposed backlog change only', n.id))
            elif status not in STATUSES:
                out.append(make_issue('DDN-REVIEW-STATUS', 'status is proposed, accepted or declined; any other word is not drawn', n.id))
    good = _checked_links(view, document, kinds, SHEET.links, 'DDN-REVIEW-LINK', 'A link goes from evidence to an outcome or from feedback to a change, and this one joins another pair', out)
    supported = {z for _a, z in good if kinds[z] == 'outcome'}
    for key, kind in kinds.items():
        if kind == 'outcome' and key not in supported:
            out.append(make_issue('DDN-REVIEW-EVIDENCE', 'Outcome claimed without linked evidence: link evidence to this outcome', key))
    return out

def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    built = build_sheet(SHEET, view, document, [])
    diagnostics.extend(_issues(view, document))
    return built
