##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Import a monitoring dashboard into a job as static metric panels (docs/ANALYTICS_MODULE.md AN-DASH-11, AN-DASH-13).

A database, server or fleet dashboard is DDN with an ``observations`` data block (id, panel, measure, value, unit, rate).  The import reads that
block on the host and makes a dashboard of static snapshots: a heading per panel and one metric card per measure, labelled with when it was
observed.  It never claims live values and never carries a collector binding, a credential or a connection detail (owner decision 2026-11-10);
a measure with no value is left out rather than shown as zero.
"""

from __future__ import annotations

import re
from typing import Any

from .errors import BIJobError

MAX_MEASURES = 90                    # a dashboard holds 100 cards: heading cards and one metric per measure
_QUOTED = re.compile(r'^\s*item\s+"((?:[^"\\]|\\.)*)"\s*$')


def _unquote(text: str) -> str:
    return text.replace('\\"', '"').replace('\\\\', '\\')


def read_observations(ddn_text: str) -> list[dict[str, str]]:
    """The rows of the ``observations`` data block as dictionaries keyed by column id."""
    lines = str(ddn_text or '').splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r'^\s*data\s+"observations"', l)), None)
    if start is None:
        raise BIJobError('the dashboard has no observations block to import', path='ddn_text')
    columns: list[str] = []
    rows: list[list[str]] = []
    section = ''
    current: list[str] | None = None
    for line in lines[start + 1:]:
        if re.match(r'^\S', line) and line.strip():         # the next top-level block
            break
        stripped = line.strip()
        if stripped in ('columns', 'rows'):
            section = stripped
            continue
        if section == 'columns':
            m = re.match(r'^id\s+"([^"]+)"', stripped)
            if m:
                columns.append(m.group(1))
        elif section == 'rows':
            if stripped == 'item':
                current = []
                rows.append(current)
            else:
                m = _QUOTED.match(line)
                if m and current is not None:
                    current.append(_unquote(m.group(1)))
    return [dict(zip(columns, r)) for r in rows if len(r) == len(columns)]


def monitoring_dashboard(ddn_text: str, title: str) -> dict:
    """``{name, title, cards, report}``: the dashboard of static metric cards, and what was left out."""
    rows = read_observations(ddn_text)
    observed = next((r['value'] for r in rows if r.get('measure') == 'Observed at' and r.get('value')), '')
    cards: list[dict] = []
    report: list[str] = []
    panels: dict[str, list[dict]] = {}
    for r in rows:
        panels.setdefault(r.get('panel') or 'panel', []).append(r)
    kept = 0
    for panel, items in panels.items():
        usable = [r for r in items if str(r.get('value', '')).strip() not in ('', 'None', 'null', 'undefined')]
        if len(items) != len(usable):
            report.append(f'{len(items) - len(usable)} measure(s) of {panel} had no value and were left out')
        if not usable:
            continue
        cards.append({'kind': 'text', 'text': f'### {panel}'.replace('<', '&lt;'), 'w': 24, 'h': 1})
        for r in usable:
            if kept >= MAX_MEASURES:
                report.append('measures beyond the first 90 were left out')
                break
            kept += 1
            cards.append({'kind': 'metric', 'title': str(r.get('measure'))[:80], 'value': str(r['value'])[:40], 'unit': str(r.get('unit') or '')[:20],
                          'source': 'monitoring snapshot', 'as_of': observed[:40], 'w': 6, 'h': 3})
    if not any(c['kind'] == 'metric' for c in cards):
        raise BIJobError('the dashboard has no measure with a value to import', path='ddn_text')
    name = re.sub(r'[^A-Za-z0-9_ .-]+', ' ', title or 'Monitoring snapshot').strip()[:100] or 'Monitoring snapshot'
    return {'name': name, 'title': title or name, 'cards': cards, 'report': report, 'observed_at': observed}
