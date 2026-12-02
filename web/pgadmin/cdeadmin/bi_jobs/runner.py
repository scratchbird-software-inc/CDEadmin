##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2026, The ScratchBird Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The table of a display, produced the same way for the viewer and for delivery (docs/ANALYTICS_MODULE.md AN-DLV-01, AN-DLV-02).

One pipeline: read the datasource, drop the columns the result policy hides (before anything else, so a filter on a hidden column is
ignored), apply the filters, group dates, aggregate.  A recipient therefore never gets a column that viewing would hide.
"""

from __future__ import annotations

import json
from typing import Callable, Mapping

from .display import MAX_ROWS, aggregate_rows, apply_date_grain, apply_filters, apply_result_policy
from .errors import BIJobError
from .service import JobNotFound

ReadRows = Callable[[Mapping, Mapping, int], Mapping]


def scoped_job(job: Mapping, user_id: int) -> dict:
    """The job as ``user_id`` reads it, with its caches scoped to that user.

    A cache holds rows pulled with someone's credentials.  The owner's are the owner's alone (AN-SHR-09, owner decision 2026-12-02): anyone
    else reads and refreshes a private copy of their own, keyed by user, and never a shared one."""
    if job.get('is_owner', True):
        return dict(job)
    scoped = dict(job, job_id=f"{job['job_id']}~u{user_id}")
    scoped['datasources'] = [dict(d, cache=dict(d['cache'], share='private')) if isinstance(d.get('cache'), dict) else d
                             for d in job['datasources']]
    return scoped


def find(items, name: str, what: str) -> Mapping:
    for item in items:
        if item['name'] == name:
            return item
    raise JobNotFound(f'{what} not found', path=name)


def display_table(read_rows: ReadRows, job: Mapping, display: Mapping, filters: Mapping | None = None) -> dict:
    """``{columns, rows, row_count, truncated, redacted, stale, state, warnings}`` of one display, under the result policy and filters."""
    ds = find(job['datasources'], display['datasources'][0], 'datasource')
    limit = display.get('row_limit', MAX_ROWS)
    data = read_rows(job, ds, limit)
    policy = display.get('result_policy')
    columns, rows = apply_result_policy(policy, data['columns'], data['rows'])
    redacted = [c for c in data['columns'] if c not in columns]
    chosen = filters if isinstance(filters, Mapping) else {}
    filtered = apply_date_grain(display, columns, apply_filters(chosen, columns, rows))
    columns, rows = aggregate_rows(display.get('aggregate'), columns, filtered)
    return {'columns': list(columns), 'rows': rows, 'row_count': len(rows), 'redacted': redacted,
            'truncated': len(data['rows']) >= limit, 'stale': bool(data.get('stale')), 'state': data.get('state'),
            'warnings': list(data.get('warnings') or [])}


def owner_reader(app, user_id: int, engine) -> ReadRows:
    """A ``read_rows`` for a run with no request: as ``user_id``, through that user's open connections (the application must be open, like the cache
    refresh).  ``engine`` is the local BI database's cache engine."""
    from pgadmin.model import Server

    def remote(job, ds, action, extra=None):
        from pgadmin.cdeadmin.workspace.service import service_for_app
        conn = next((c for c in job['connections'] if c['connection_ref'] == ds.get('connection_ref')), None)
        if conn is None or conn.get('server_id') is None:
            raise BIJobError('the datasource has no open connection', path=ds['name'])
        with app.test_request_context():
            server = Server.query.filter_by(id=int(conn['server_id']), user_id=user_id).first()
            if server is None:
                raise JobNotFound('connection not found', path=str(conn['server_id']))
            return service_for_app(app).bi_action(server, action, dict(extra or {}, datasource=ds, job_id=job['job_id']))

    def read_rows(job, ds, limit):
        sources = {d['name']: d for d in job['datasources']}
        if ds.get('run') == 'local':
            return engine.read_query(job['job_id'], ds, sources, limit=min(limit, 5000))
        if ds['mode'] == 'live':
            return remote(job, ds, 'bi_job_preview', {'limit': min(limit, 200)})
        if ds['mode'] == 'joined':
            return engine.read_joined(job['job_id'], ds, sources, limit=limit)
        return engine.read(job['job_id'], ds, limit=limit)
    return read_rows


def parse_filters(text: str | None) -> dict:
    try:
        value = json.loads(text or '{}')
    except ValueError:
        raise BIJobError('filters must be JSON', path='filters')
    return value if isinstance(value, dict) else {}


__all__ = ['display_table', 'owner_reader', 'scoped_job', 'find', 'parse_filters']
