##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################
"""The alpha gates (alpha_gates.json) as lists of tasks: what each gate holds, how far it is, and what is left. Nothing is counted here that the module pages do not count."""

from __future__ import annotations

import json
from functools import lru_cache

import status_report as sr


@lru_cache(maxsize=1)
def gates() -> list[dict]:
    return json.loads((sr.HERE / 'alpha_gates.json').read_text(encoding='utf-8'))['gates']


def gate_of(module: str, area: str) -> dict | None:
    """The gate an area belongs to. None: a later alpha gate."""
    return next((g for g in gates() if area in g['areas'].get(module, [])), None)


def problems(listed: list[dict] | None = None) -> list[str]:
    """An area that does not exist, or that two gates claim."""
    out, seen = [], {}
    known = {m['id']: {a['id'] for a in sr.load_areas(m['id'])} for m in sr.settings()['modules']}
    for gate in gates() if listed is None else listed:
        for module, areas in gate['areas'].items():
            for area in areas:
                if area not in known.get(module, ()):
                    out.append('alpha gate %d names "%s/%s", which has no record' % (gate['number'], module, area))
                if (module, area) in seen:
                    out.append('alpha gates %d and %d both name "%s/%s"' % (seen[module, area], gate['number'], module, area))
                seen[module, area] = gate['number']
    return out


def items(area: dict) -> list[dict]:
    """The accepted controls of a judged area with the parts of its dialogs, shared ones too, each named by where it is."""
    dialogs = area.get('dialogs', []) + [u['shared'] for u in area.get('uses', [])]
    return [i for i in area['controls'] + [{**p, 'dialog': d['title']} for d in dialogs for p in d['parts']] if i['state'] != 'proposed']


def assess(gate: dict, modules: list[dict]) -> dict:
    """A gate, judged: its areas with what is left in each, and the weighted average of them."""
    rows = [{'module': m, 'area': a} for m in modules for a in m['areas'] if a['id'] in gate['areas'].get(m['meta']['id'], [])]
    once: dict[str, dict] = {}
    for row in rows:
        every = items(row['area'])
        # A shared dialog is listed with the first area that opens it.
        row['items'] = [i for i in every if i['id'] not in once]
        once.update((i['id'], i) for i in every)
        row['left'] = [i for i in row['items'] if i['state'] != 'working']
        row['button'] = [i for i in row['items'] if i['state'] == 'working' and not all(i.get('elements', {}).values())]
    score = sr.average((r['area']['score'], r['area']['weight']) for r in rows)
    faults = [f for f in sr.load_findings() if f['state'] == 'open' and set(f['controls']) & set(once)]
    return {**gate, 'rows': rows, 'percent': sr.percent(score), 'accepted': len(once), 'working': sum(i['state'] == 'working' for i in once.values()),
            'left': sum(len(r['left']) for r in rows), 'faults': faults}
