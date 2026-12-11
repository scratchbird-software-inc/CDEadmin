##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Vendor support end dates (DM-D19): a table kept in the product and refreshed with each release.

Only dates the engine's own project states are entered. A series without one is ``unknown``, never "supported". PostgreSQL's dates come from
``providers/postgresql/support_policy.py``. Read on ``READ_ON`` from:

* MariaDB: https://mariadb.org/about/#maintenance-policy (community end of life of the long-term series)
* MySQL: https://www.mysql.com/support/eol-notice.html (8.0 only, stated to the month)
* DuckDB: https://duckdb.org/release_calendar.html
* Firebird (https://firebirdsql.org/en/roadmap/) and SQLite (https://sqlite.org/lts.html) state no end date for a release series.
"""

from __future__ import annotations

import re
from datetime import date

from pgadmin.cdeadmin.providers.postgresql.support_policy import SUPPORTED_MAJORS, runtime_major_minor

READ_ON = date(2026, 12, 11)
#: How long before the end a series is shown as ending.
ENDING_DAYS = 180

END_DATES: dict[str, dict[str, date]] = {
    'postgresql': {str(major): final for major, (_first, final) in SUPPORTED_MAJORS.items()},
    'mariadb': {'10.6': date(2026, 7, 6), '10.11': date(2028, 2, 16), '11.4': date(2029, 5, 29), '11.8': date(2028, 6, 4),
                '12.3': date(2029, 6, 12)},
    'mysql': {'8.0': date(2026, 4, 30)},
    'duckdb': {'1.4': date(2026, 11, 17), '1.5': date(2027, 3, 1), '2.0': date(2027, 10, 22)},
}
#: Series whose project states only the month; the day above is that month's last, for comparison, and is never shown.
MONTH_ONLY = {('mysql', '8.0')}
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
    shown = end.isoformat() if end else None
    if shown and (engine, series) in MONTH_ONLY:
        shown = shown[:7]
    return {'series': series, 'state': state, 'end_date': shown}
