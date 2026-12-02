##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Where a part of a job is used, and what changed between two revisions (docs/ANALYTICS_MODULE.md AN-DASH-16, AN-VER-05, AN-VER-06).

Both are pure functions over the job as the caller may read it (``BIJobService.get``), so a viewer's comparison shows the same redacted SQL
they are allowed to see and nothing more.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .errors import BIJobError

KINDS = ('datasource', 'display', 'dashboard')


def where_used(job: Mapping, kind: str, name: str) -> dict:
    """Who depends on a datasource, a display or a dashboard of the job: ``{kind, name, used_by: [{kind, name, how}]}``."""
    if kind not in KINDS:
        raise BIJobError(f'kind must be one of {", ".join(KINDS)}', path='kind')
    names = {'datasource': [d['name'] for d in job.get('datasources', [])], 'display': [d['name'] for d in job.get('displays', [])],
             'dashboard': [d['name'] for d in job.get('dashboards', [])]}[kind]
    if name not in names:
        raise BIJobError(f'no {kind} named {name}', path='name')
    used: list[dict] = []
    if kind == 'datasource':
        for ds in job.get('datasources', []):
            if ds['name'] == name:
                continue
            if name in (ds.get('inputs') or []):
                used.append({'kind': 'datasource', 'name': ds['name'], 'how': 'query reads it'})
            elif name in ((ds.get('derived') or {}).get('inputs') or []):
                used.append({'kind': 'datasource', 'name': ds['name'], 'how': 'join of it'})
        for d in job.get('displays', []):
            if name in (d.get('datasources') or []):
                used.append({'kind': 'display', 'name': d['name'], 'how': 'draws it'})
    if kind in ('datasource', 'display'):
        shown = [d['name'] for d in job.get('displays', []) if kind == 'display' and d['name'] == name] or [
            d['name'] for d in job.get('displays', []) if name in (d.get('datasources') or [])] if kind == 'datasource' else [name]
        for board in job.get('dashboards', []):
            hits = [c for c in board.get('cards', []) if c.get('kind', 'display') == 'display' and c.get('display') in shown]
            if hits:
                used.append({'kind': 'dashboard', 'name': board['name'], 'how': f'{len(hits)} card(s)' if kind == 'display' else 'through a display'})
            elif not board.get('cards') and set(shown) & set(board.get('displays', [])):
                used.append({'kind': 'dashboard', 'name': board['name'], 'how': 'shows it'})
            elif any(name in (f.get('targets') or []) for f in board.get('filters', [])) and kind == 'display':
                used.append({'kind': 'dashboard', 'name': board['name'], 'how': 'a filter targets it'})
    return {'kind': kind, 'name': name, 'used_by': used}


def _changed_keys(a: Mapping, b: Mapping) -> list[str]:
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def compare_jobs(old: Mapping, new: Mapping) -> dict:
    """The difference between two revisions of a job, by part and name: added, removed, and changed with the keys that differ.

    Time stamps, versions and ids are left out: a comparison is about content.
    """
    skip = {'id', 'version', 'updated_at', 'created_at'}
    out: dict[str, Any] = {}
    for part in ('datasources', 'displays', 'dashboards'):
        before = {x['name']: x for x in old.get(part, [])}
        after = {x['name']: x for x in new.get(part, [])}
        changed = []
        for name in sorted(set(before) & set(after)):
            keys = [k for k in _changed_keys(before[name], after[name]) if k not in skip]
            if keys:
                changed.append({'name': name, 'keys': keys})
        out[part] = {'added': sorted(set(after) - set(before)), 'removed': sorted(set(before) - set(after)), 'changed': changed}
    out['job'] = [k for k in ('name', 'description', 'type', 'language') if old.get(k) != new.get(k)]
    out['parameters_changed'] = old.get('parameters', []) != new.get('parameters', [])
    out['identical'] = (not out['job'] and not out['parameters_changed']
                        and all(not out[p]['added'] and not out[p]['removed'] and not out[p]['changed'] for p in ('datasources', 'displays', 'dashboards')))
    return out
