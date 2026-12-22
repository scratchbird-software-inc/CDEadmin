##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The incident timeline (``incident.timeline@1``), drawn as ``rendering-incident.md`` and ``incidentTimeline`` in graph-profiles.ts say.

A header (severity, status, lead, impact), a summary strip (the counts and the two spans), then one row for each entry in time order beside a rail. Every size is a fixed
number or the label estimate of ``rendering-labels.md`` section 2; times are read as the chapter says (no offset is UTC, the machine's zone is never used).
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from . import parse
from . import proc_shared_lii as s
from .proc_support import make_issue

KINDS = {'detected': ('#fef2f2', '#b91c1c'), 'update': ('#f1f5f9', '#475569'), 'hypothesis': ('#f5f3ff', '#6d28d9'), 'action': ('#eff6ff', '#1d4ed8'),
         'mitigated': ('#fef3c7', '#b45309'), 'resolved': ('#dcfce7', '#15803d')}
STATES = {'hypothesis': ('open', 'confirmed', 'rejected'), 'action': ('open', 'done')}
STATUS = {'open': ('#fef2f2', '#b91c1c'), 'mitigated': ('#fef3c7', '#b45309'), 'resolved': ('#dcfce7', '#15803d')}
SLATE = '#475569'
TIME = re.compile(r'^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2})(\.\d+)?)?(Z|[+-]\d{2}:\d{2})?$')


def read_time(text: str) -> float | None:
    """The instant a time names, in seconds from 1970-01-01 UTC, or None when it cannot be read (section 3)."""
    match = TIME.match(text.strip()) if isinstance(text, str) else None
    if not match:
        return None
    year, month, day, hour, minute = (int(match.group(i)) for i in range(1, 6))
    second = int(match.group(6) or 0)
    if hour > 23 or minute > 59 or second > 59:
        return None
    try:
        base = datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc)
    except ValueError:
        return None
    offset = 0
    zone = match.group(8)
    if zone and zone != 'Z':
        oh, om = int(zone[1:3]), int(zone[4:6])
        if oh > 23 or om > 59:
            return None
        offset = (1 if zone[0] == '+' else -1) * (oh * 3600 + om * 60)
    return (base - timedelta(seconds=offset)).timestamp() + (float(match.group(7)) if match.group(7) else 0.0)


def _span(first: float | None, later: float | None) -> str:
    if first is None or later is None or later < first:
        return 'n/a'
    return str(int(math.floor((later - first) / 60 + 1e-9)))


def _written(value: Any) -> str:
    return value.strip() if isinstance(value, str) else str(value).lower() if isinstance(value, bool) else str(value) if isinstance(value, (int, float)) else ''


def analyse(inputs: list[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """``computeIncident`` with its severities as ``completeProfileDiagnostics`` sets them: a time that is missing is incomplete (a warning in a draft, an error in a review) and a
    time that cannot be read is an error; a kind that is missing or unknown is incomplete; a missing or wrong state, an entry earlier than the first detected entry and a
    timeline with no detected entry are warnings."""
    issues: list[dict[str, Any]] = []
    staged = []
    for index, node in enumerate(inputs):
        key, name = node['key'], node['title'] or node['key']
        kind_text, time_text, state_text = _written(node.get('kind')), _written(node.get('time')), _written(node.get('state'))
        kind = kind_text if kind_text in KINDS else None
        instant = read_time(node['time']) if isinstance(node.get('time'), str) else None
        allowed = STATES.get(kind) if kind else None
        if not time_text:
            issues.append(make_issue('DDN-INCIDENT-TIME', '"%s" has no time: set x_incident.time to a date and time such as 2026-03-01T14:05' % name, key, incomplete=True))
        elif instant is None:
            issues.append(make_issue('DDN-INCIDENT-TIME', 'The time "%s" of "%s" cannot be read: write YYYY-MM-DDTHH:MM, with an offset such as Z or +01:00 if you wish' % (time_text, name), key, error=True))
        if not kind_text:
            issues.append(make_issue('DDN-INCIDENT-KIND', '"%s" has no kind: set x_incident.kind to %s' % (name, ', '.join(KINDS)), key, incomplete=True))
        elif not kind:
            issues.append(make_issue('DDN-INCIDENT-KIND', 'The kind "%s" of "%s" is not one of %s' % (kind_text, name, ', '.join(KINDS)), key, incomplete=True))
        if allowed:
            if not state_text:
                issues.append(make_issue('DDN-INCIDENT-STATE', 'The %s "%s" does not say its state: set x_incident.state to %s' % (kind, name, ', '.join(allowed)), key))
            elif state_text not in allowed:
                issues.append(make_issue('DDN-INCIDENT-STATE', 'The state "%s" of the %s "%s" must be %s' % (state_text, kind, name, ', '.join(allowed)), key))
        staged.append({'key': key, 'title': name, 'time': time_text, 'instant': instant, 'kind': kind, 'index': index})
    entries = sorted([e for e in staged if e['instant'] is not None], key=lambda e: (e['instant'], e['index'])) + [e for e in staged if e['instant'] is None]
    detected = next((e for e in entries if e['kind'] == 'detected' and e['instant'] is not None), None)
    if entries and not any(e['kind'] == 'detected' for e in entries):
        issues.append(make_issue('DDN-INCIDENT-NOBEGIN', 'No entry has the kind detected: say when the incident was detected', None))
    if detected:
        for e in entries:
            if e['kind'] in ('mitigated', 'resolved') and e['instant'] is not None and e['instant'] < detected['instant']:
                issues.append(make_issue('DDN-INCIDENT-ORDER', '"%s" (%s, %s) is earlier than the first detected entry (%s)' % (e['title'], e['kind'], e['time'], detected['time']), e['key']))
    return issues


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]):
    elements, relations = s.selection(view, document)
    opts = s.options(view)
    notes = [e for e in elements if e.role == 'note']
    entries = []
    for element in elements:
        if element.role != 'object':
            continue
        meta = s.metadata(element, 'x_incident')
        time = meta.get('time') if isinstance(meta.get('time'), str) else ''
        entries.append({'record': element, 'time': time, 'instant': read_time(time) if time else None,
                        'kind': s.text_of(meta.get('kind')), 'who': s.text_of(meta.get('who')), 'state': s.text_of(meta.get('state')), 'runbook': s.text_of(meta.get('runbook'))})
    if not entries and not notes:
        return None                                                                  # a view with no element draws nothing
    for issue in analyse([{'key': e['record'].id, 'title': s.title_of(e['record']), **{n: s.metadata(e['record'], 'x_incident').get(n) for n in ('time', 'kind', 'state')}} for e in entries]):
        diagnostics.append({**issue, 'target': issue['target'] if issue['target'] is not None else view.id})
    ordered = sorted([e for e in entries if e['instant'] is not None], key=lambda e: e['instant']) + [e for e in entries if e['instant'] is None]
    left, top = 20.0, 64.0
    time_w = max([116.0] + [s.estimate(e['time'] or 'no time', 12) for e in entries])
    rail_x = left + time_w + 14
    badge_x = rail_x + 16
    title_x = badge_x + 88 + 12
    right = title_x + 300
    total_w = right - left
    out: list[dict[str, Any]] = []
    owner = entries[0]['record'] if entries else notes[0]
    ink = s.ink_of(owner, view)
    # the summary
    def first(kind: str) -> float | None:
        return next((e['instant'] for e in ordered if e['kind'] == kind and e['instant'] is not None), None)

    detected = first('detected')
    open_actions = sum(1 for e in entries if e['kind'] == 'action' and e['state'] == 'open')
    open_hypotheses = sum(1 for e in entries if e['kind'] == 'hypothesis' and e['state'] == 'open')
    # the header
    sev, stat, lead, impact = (s.text_of(opts.get(k)) for k in ('severity', 'status', 'lead', 'impact'))
    y = top
    if sev or stat or lead or impact:
        prims: list[dict[str, Any]] = []
        height = 0.0
        x = left
        if sev or stat or lead:
            height = 30.0
        pills = []
        if sev:
            pills.append(('Severity: ' + sev, '#f1f5f9', SLATE))
        if stat:
            fill, stroke = STATUS.get(stat, ('#f1f5f9', SLATE))
            pills.append(('Status: ' + stat, fill, stroke))
        for word, fill, stroke in pills:
            pw = s.estimate(word, 12) + 8
            prims.append(s.rounded(x, y, pw, 22, fill, stroke, 11, 1))
            prims.append(s.label(word, x + pw / 2, y + 15, 12, ink, **{'text-anchor': 'middle', 'font-weight': 600}))
            x += pw + 8
        if lead:
            prims.append(s.label('Lead: ' + lead, x + 4, y + 15, 12, ink))
        if impact:
            lines = s.wrap('Impact: ' + impact, total_w, 12)
            for i, text in enumerate(lines):
                prims.append(s.label(text, left, top + height + 14 + 16 * i, 12, ink))
            height += 16 * len(lines) + 4
        out.append(s.item('view', (left, top, total_w, height), prims))
        y = top + height + 12
    # the summary strip
    parts = ['%d %s' % (len(entries), 'entry' if len(entries) == 1 else 'entries'), 'detected to mitigated: %s' % _span(detected, first('mitigated')) + (' min' if _span(detected, first('mitigated')) != 'n/a' else ''),
             'detected to resolved: %s' % _span(detected, first('resolved')) + (' min' if _span(detected, first('resolved')) != 'n/a' else ''),
             '%d open %s' % (open_actions, 'action' if open_actions == 1 else 'actions'), '%d open %s' % (open_hypotheses, 'hypothesis' if open_hypotheses == 1 else 'hypotheses')]
    lines: list[str] = []
    for part in parts:
        if lines and s.estimate(lines[-1] + ' · ' + part, 12) <= total_w - 20:
            lines[-1] += ' · ' + part
        else:
            lines.append(part)
    out.append(s.item('view', (left, y, total_w, 12 + 16 * len(lines)), [s.box(left, y, total_w, 12 + 16 * len(lines), '#f1f5f9', '#cbd5e1', 1)]
                      + [s.label(t, left + 10, y + 20 + 16 * i, 12, ink) for i, t in enumerate(lines)]))
    y += 12 + 16 * len(lines) + 16
    # the rows
    rows = []
    row_y = y
    for e in ordered:
        title_lines = s.wrap(s.title_of(e['record']), 300, 13)
        run_lines = s.wrap('runbook: ' + e['runbook'], 300, 10) if e['runbook'] else []
        valid_state = e['state'] if e['state'] in STATES.get(e['kind'], ()) else ''
        detail = bool(valid_state or e['who'])
        height = max(34.0, 8 + 17 * len(title_lines) + (18 if detail else 0) + 13 * len(run_lines) + 8)
        rows.append((e, row_y, height, title_lines, run_lines, valid_state, detail))
        row_y += height
    if len(rows) >= 2:
        a, b = rows[0][1] + 16, rows[-1][1] + 16
        out.append(s.item('view', (rail_x - 1, a, 2, b - a), [s.line((rail_x, a), (rail_x, b), '#cbd5e1', 2)]))
    for e, ry, height, title_lines, run_lines, state, detail in rows:
        colour = s.ink_of(e['record'], view)
        prims = [s.label(e['time'] or 'no time', left, ry + 20, 12, colour)]
        if e['instant'] is not None:
            prims.append(s.oval(rail_x - 4, ry + 12, 8, 8, SLATE, SLATE, 1))
        else:
            prims.append(s.oval(rail_x - 4, ry + 12, 8, 8, 'none', '#b91c1c', 1.5))
        if e['kind'] in KINDS:
            fill, stroke = KINDS[e['kind']]
            word, dash = e['kind'], None
        else:
            fill, stroke, word, dash = 'none', '#94a3b8', 'no kind' if not e['kind'] else 'unknown', '3 2'
        prims.append(s.rounded(badge_x, ry + 7, 88, 18, fill, stroke, 9, 1, dash))
        prims.append(s.label(word, badge_x + 44, ry + 20, 11, colour, **{'text-anchor': 'middle', 'font-weight': 600}))
        rejected = e['kind'] == 'hypothesis' and e['state'] == 'rejected'
        for i, text in enumerate(title_lines):
            base = ry + 21 + 17 * i
            prims.append(s.label(text, title_x, base, 13, colour, **{'font-weight': 600}))
            if rejected:
                prims.append(s.line((title_x, base - 4.5), (title_x + s.estimate(text, 13) - 8, base - 4.5), '#b91c1c', 1.5))
        if detail:
            d = ry + 8 + 17 * len(title_lines) + 13
            who_x = title_x
            if state:
                cx, cy = title_x + 6, d - 4
                if state == 'open':
                    prims.append(s.oval(title_x, d - 10, 12, 12, 'none', SLATE, 1.5))
                elif state in ('done', 'confirmed'):
                    prims.append(s.oval(title_x, d - 10, 12, 12, '#15803d', '#15803d', 1.5))
                else:
                    prims.append(s.oval(title_x, d - 10, 12, 12, 'none', '#b91c1c', 1.5))
                    prims.append(s.line((cx - 3.5, cy - 3.5), (cx + 3.5, cy + 3.5), '#b91c1c', 1.5))
                    prims.append(s.line((cx - 3.5, cy + 3.5), (cx + 3.5, cy - 3.5), '#b91c1c', 1.5))
                prims.append(s.label(state, title_x + 18, d, 11, colour, **{'font-weight': 600}))
                who_x = title_x + 18 + s.estimate(state, 11) + 12
            if e['who']:
                prims.append(s.label(e['who'], who_x, d, 11, colour, opacity=0.7))
        for j, text in enumerate(run_lines):
            prims.append(s.label(text, title_x, ry + 8 + 17 * len(title_lines) + (18 if detail else 0) + 11 + 13 * j, 10, colour, opacity=0.7))
        prims.append(s.line((left, ry + height), (right, ry + height), '#e2e8f0', 1))
        out.append(s.item(e['record'].id, (left, ry, total_w, height), prims))
    if not rows:
        out.append(s.item('view', (left, y, total_w, 24), [s.label('No entries yet: add elements with a time and a kind (x_incident.time, x_incident.kind).', left, y + 16, 14, ink)]))
    note_y = top
    cards = s.note_cards(view, elements, relations)
    for note in notes:
        prims, height = cards[note.id]
        height = height or 80.0
        out.append(s.item(note.id, (right + 24, note_y, 220.0, height), prims))
        note_y += height + 20
    return out, None
