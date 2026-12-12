##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Vendor support end dates (DM-D19), shown in the Versions and Backups list.

PostgreSQL's dates come from ``providers/postgresql/support_policy.py``; MySQL, MariaDB, Firebird and DuckDB come from
``providers/version_policy.py``, the same table that decides which versions ScratchRobin admits, so the list and the admission cannot
disagree. A series the project states no support window for (SQLite) is ``unknown``, never "supported". A series the project lists as
maintained without an end date (Firebird, MySQL LTS) is ``supported`` with no date shown.
"""

from __future__ import annotations

import re
from datetime import date

from pgadmin.cdeadmin.providers import version_policy
from pgadmin.cdeadmin.providers.postgresql.support_policy import SUPPORTED_MAJORS, runtime_major_minor

READ_ON = version_policy.READ_ON
#: How long before the end a series is shown as ending.
ENDING_DAYS = 180

END_DATES: dict[str, dict[str, date]] = {'postgresql': {str(major): final for major, (_first, final) in SUPPORTED_MAJORS.items()}}
_VERSION = re.compile(r'(\d+)\.(\d+)')


def series_of(engine: str, version: str | None) -> str | None:
    """The release series a version belongs to: the major number for PostgreSQL, major.minor otherwise."""
    if engine == 'postgresql':
        # libpq's server_version_num (180003) as well as the text form.
        text = str(version or '').strip()
        parsed = runtime_major_minor(int(text) if text.isdigit() and len(text) >= 6 else text)
        if parsed:
            return str(parsed[0])
    found = _VERSION.search(str(version or ''))
    if not found:
        return None
    return found.group(1) if engine == 'postgresql' else f'{found.group(1)}.{found.group(2)}'


def support_of(engine: str, version: str | None, today: date) -> dict:
    series = series_of(engine, version)
    if version_policy.covers(engine):
        entry = version_policy.POLICY[engine].get(series) if series else None
        state = version_policy.state(engine, version, today, ENDING_DAYS)
        state = 'unknown' if state in {'unlisted', 'unreadable'} else state
        shown = entry.end.isoformat() if entry and entry.end else None
        if shown and entry.month_only:
            shown = shown[:7]
        return {'series': series, 'state': state, 'end_date': shown}
    end = END_DATES.get(engine, {}).get(series)
    if end is None:
        # Majors older than the PostgreSQL project's table have ended; their dates are not carried.
        older = engine == 'postgresql' and series and int(series) < min(SUPPORTED_MAJORS)
        state = 'ended' if older else 'unknown'
    elif end < today:
        state = 'ended'
    elif (end - today).days <= ENDING_DAYS:
        state = 'ending'
    else:
        state = 'supported'
    return {'series': series, 'state': state, 'end_date': end.isoformat() if end else None}
