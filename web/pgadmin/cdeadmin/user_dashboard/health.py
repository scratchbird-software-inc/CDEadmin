##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The health read model over the monitoring collectors (DM-MON-07).

One row per collection the user has switched on (a server and one of its databases are two collections): a status and, as the headline
measure, the number of findings of the observation, with its time. It reads what the
collectors already hold and never starts, stops or probes anything. What cannot be known is ``unknown``, never "healthy" and never zero.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

#: Worst first, so a list of rows can be ordered by how much it matters.
STATUSES = ('failed', 'permission_limited', 'stale', 'unknown', 'ok')


def status_of(snapshot: Mapping[str, Any]) -> str:
    """The state of one collection from its newest sample."""
    if snapshot.get('state') == 'authorization-denied':
        return 'permission_limited'
    samples = snapshot.get('samples') or []
    if not samples:
        return 'unknown'
    sample, age = samples[-1], snapshot.get('sample_age_seconds')
    if snapshot.get('state') != 'collecting' or age is None or age > snapshot.get('stale_after_seconds', 15):
        return 'stale'
    if sample.get('error_type') == 'PermissionError':
        return 'permission_limited'
    if sample.get('status') == 'unavailable':
        return 'failed'
    # As the fleet view does, reachability needs the collector's own probe to have completed; a sample being there is not enough.
    probed = any(sample.get(key, {}).get('status') == 'completed' for key in ('service_probe', 'transaction_refresh'))
    return 'ok' if probed and sample.get('status') in ('available', 'partial') else 'unknown'


def row_of(observed: Mapping[str, Any]) -> dict[str, Any]:
    snapshot = observed.get('snapshot') or {}
    status = status_of(snapshot)
    sample = (snapshot.get('samples') or [{}])[-1]
    # Findings from an old or refused observation describe the past, so they are not counted as current.
    findings = len(sample.get('findings') or []) if status == 'ok' else None
    return {'server_id': observed.get('server_id'), 'name': observed.get('name'), 'database': observed.get('database'),
            'engine': observed.get('engine'), 'status': status, 'findings': findings,
            'age_seconds': snapshot.get('sample_age_seconds'), 'observed_at': sample.get('ended_at')}


def database_health(hosts: Iterable[Any], user_id) -> dict[str, Any]:
    """Every collection of this user across the engines' monitoring hosts."""
    rows = [row_of(observed) for host in hosts for observed in host.observed(user_id)]
    rows.sort(key=lambda row: (STATUSES.index(row['status']), -(row['findings'] or 0),
                               (row['name'] or '').casefold(), (row['database'] or '').casefold()))
    return {'monitored': len(rows), 'counts': {status: sum(row['status'] == status for row in rows) for status in STATUSES},
            'rows': rows}
