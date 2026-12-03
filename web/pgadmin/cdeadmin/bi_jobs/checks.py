##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Review checks run before a job enters PENDING (docs/ANALYTICS_JOB_MODEL.md section 8; DDN change request section 14)."""

from __future__ import annotations

from typing import Mapping

from .datasource import FORBIDDEN_KEYS
from .statuses import Check


def _walk_for_credentials(value, path=''):
    if isinstance(value, Mapping):
        for k, v in value.items():
            if str(k).lower() in FORBIDDEN_KEYS:
                yield f'{path}.{k}'.lstrip('.')
            yield from _walk_for_credentials(v, f'{path}.{k}')
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from _walk_for_credentials(v, f'{path}[{i}]')


def review_checks(job: Mapping) -> list[Check]:
    """The checks for a job (a dict with ``datasources``, ``displays``, ``connections``, ``project_ref``)."""
    datasources = job.get('datasources') or []
    displays = job.get('displays') or []
    names = {d['name'] for d in datasources}
    connections = {c['connection_ref'] for c in job.get('connections') or []}
    out: list[Check] = []

    unresolved = [f'{d.get("name", "?")}: {ref}' for d in displays for ref in d.get('datasources') or [] if ref not in names]
    out.append(Check('Every display resolves to a datasource', not unresolved, 'error', '; '.join(unresolved)))

    lonely = [d['name'] for d in datasources if d['mode'] == 'cached' and
              d['cache']['refresh']['triggers'] == [{'kind': 'manual'}]]
    out.append(Check('Cached datasources have a refresh rule', not lonely, 'warning',
                     'refresh is manual only for: ' + ', '.join(lonely) if lonely else ''))

    unknown = [d['name'] for d in datasources if d.get('connection_ref') and d['connection_ref'] not in connections]
    out.append(Check('Every datasource uses a connection of the job', not unknown, 'error', ', '.join(unknown)))

    found = list(_walk_for_credentials({'datasources': datasources, 'displays': displays}))
    out.append(Check('No credentials in the job file', not found, 'error', ', '.join(found)))

    as_user = [d['name'] for d in datasources if d.get('identity') == 'as_user']
    if as_user and not job.get('project_ref'):
        out.append(Check('"As user" needs an attached project', False, 'error', ', '.join(as_user)))
    else:
        out.append(Check('"As user" needs an attached project', True))

    joins = [d for d in datasources if (d.get('derived') or {}).get('kind') == 'join']
    live_inputs = [f'{j["name"]}: {i}' for j in joins for i in j['derived']['inputs']
                   if next((x for x in datasources if x['name'] == i), {}).get('mode') == 'live']
    out.append(Check('Join inputs are cached', not live_inputs, 'error', '; '.join(live_inputs)))
    return out
