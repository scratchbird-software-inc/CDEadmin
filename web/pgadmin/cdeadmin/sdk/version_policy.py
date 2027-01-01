##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Which server versions ScratchBird Studio admits: the ones the engine's own project still supports.

Owner direction, 11 December 2026 (extends the 8 November 2026 PostgreSQL decision to MySQL, MariaDB, Firebird and DuckDB): a
version the originating project still supports is supported here; a version it has stopped supporting is not. PostgreSQL keeps its
own table in ``postgresql/support_policy.py``; SQLite keeps the declared floor in its capabilities file, because its project states
no support window (owner direction 29 October 2026).

Admission only widens which servers may connect. The dialect, metrics and template contracts stay pinned to each profile's tested
version, and a feature that does not exist on an older series is decided per feature by its own version gate. An admitted version that
has no qualification of its own is reported as ``untested_in_range`` by ``PilotProfile.version_support``.

The tables are read, not fetched: nothing here makes a network request. ``READ_ON`` records when each project's page was read, so a
stale table is visible; a series newer than the table is refused as ``unlisted`` until the table is updated, as for PostgreSQL.
Sources, read on ``READ_ON``:

* Firebird: https://firebirdsql.org/en/roadmap/ (stable series 3.0, 4.0, 5.0; "Last updated: October 2026"), the release policy and the
  discontinued-versions page (2.5 and older). The project states no end date for a series. Firebird 6.0 is in development (alpha),
  not a stable series, so it is not admitted.
* MySQL: https://dev.mysql.com/doc/refman/9.7/en/mysql-releases.html (an LTS series has 5 years of premier and 3 of extended support;
  an Innovation release is supported until the next Innovation release) and https://www.mysql.com/support/eol-notice.html (8.0 is
  under Oracle Sustaining Support since April 2026, so it is not supported). The pages give lengths, not calendar end dates, so none is
  entered.
* MariaDB: https://mariadb.org/about/#maintenance-policy (community end of life of the long-term series). 12.0 to 12.2 were rolling
  releases the table no longer lists; the owner admits them until 28 May 2027, one year after 12.3 reached GA, as a recorded
  exception (``EXCEPTION_SERIES``).
* DuckDB: https://duckdb.org/release_calendar (an LTS release has one year of community support; 1.4 was extended to 17 November 2026
  and 1.5 to March 2027).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

READ_ON = date(2026, 12, 11)


@dataclass(frozen=True)
class Series:
    """One release series. ``end`` is the last day the project supports it; ``None`` when the project states no date."""

    end: date | None = None
    month_only: bool = False
    #: Admitted by owner exception rather than by the project's own table.
    exception: bool = False
    note: str = ''


POLICY: dict[str, dict[str, Series]] = {
    'firebird': {
        '3.0': Series(note='stable series on the roadmap; no end date stated'),
        '4.0': Series(note='stable series on the roadmap; no end date stated'),
        '5.0': Series(note='stable series on the roadmap; no end date stated'),
        '2.5': Series(end=date(2019, 6, 24), note='discontinued 24 June 2019'),
    },
    'mysql': {
        '8.0': Series(end=date(2026, 4, 30), month_only=True, note='Sustaining Support only since April 2026'),
        '8.4': Series(note='LTS: 5 years premier and 3 extended; no calendar date on the project pages'),
        '9.7': Series(note='LTS: 5 years premier and 3 extended; no calendar date on the project pages'),
    },
    'mariadb': {
        '10.6': Series(end=date(2026, 7, 6)),
        '10.11': Series(end=date(2028, 2, 16)),
        '11.4': Series(end=date(2029, 5, 29)),
        '11.8': Series(end=date(2028, 6, 4)),
        '12.0': Series(end=date(2027, 5, 28), exception=True, note='rolling; owner exception to one year after 12.3 GA'),
        '12.1': Series(end=date(2027, 5, 28), exception=True, note='rolling; owner exception to one year after 12.3 GA'),
        '12.2': Series(end=date(2027, 5, 28), exception=True, note='rolling; owner exception to one year after 12.3 GA'),
        '12.3': Series(end=date(2029, 6, 12)),
        '13.0': Series(end=date(2026, 12, 31), month_only=True, note='rolling; the project lists its end as Q4 2026'),
        '13.1': Series(note='rolling; the project lists it as stable, no end date read'),
    },
    'duckdb': {
        '1.3': Series(end=date(2025, 9, 16)),
        '1.4': Series(end=date(2026, 11, 17), note='LTS, support extended by the project'),
        '1.5': Series(end=date(2027, 3, 1), note='not LTS; support extended by the project to March 2027'),
        '2.0': Series(end=date(2027, 10, 22), note='LTS'),
    },
}

#: Series admitted only by owner exception, for the report that records them.
EXCEPTION_SERIES = {(engine, series) for engine, table in POLICY.items() for series, entry in table.items() if entry.exception}

_VERSION = re.compile(r'(\d+)\.(\d+)')


def covers(engine: str) -> bool:
    return engine in POLICY


def series_of(engine: str, version) -> str | None:
    """``major.minor`` of a version text, or ``None`` when it cannot be read."""
    found = _VERSION.search(str(version or ''))
    return f'{found.group(1)}.{found.group(2)}' if found else None


def entry_of(engine: str, version) -> tuple[str | None, Series | None]:
    series = series_of(engine, version)
    return series, POLICY.get(engine, {}).get(series) if series else None


def state(engine: str, version, today: date | None = None, ending_days: int = 180) -> str:
    """``supported``, ``ending`` (within ``ending_days`` of its end), ``ended``, ``unlisted`` (not in the table) or ``unreadable``."""
    today = today or date.today()
    series, entry = entry_of(engine, version)
    if series is None:
        return 'unreadable'
    if entry is None:
        return 'unlisted'
    if entry.end is None:
        return 'supported'
    if entry.end < today:
        return 'ended'
    return 'ending' if (entry.end - today).days <= ending_days else 'supported'


def admitted(engine: str, version, today: date | None = None) -> bool:
    return state(engine, version, today) in {'supported', 'ending'}


def admission_error(engine: str, name: str, version, today: date | None = None) -> str | None:
    """The refusal text for a version that is not admitted, or ``None`` when it is."""
    found = state(engine, version, today)
    if found in {'supported', 'ending'}:
        return None
    if found == 'ended':
        _series, entry = entry_of(engine, version)
        return (f'{name} {version} is no longer supported by the {name} project (support ended {entry.end.isoformat()}); '
                'ScratchBird Studio supports the versions the project supports')
    if found == 'unlisted':
        return (f'{name} {version} is outside the support table ScratchBird Studio carries (read {READ_ON.isoformat()}); '
                'update version_policy.py from the project\'s support page')
    return f'{name} runtime version {version!r} could not be read'


def admitted_series(engine: str, today: date | None = None) -> list[str]:
    return sorted((series for series in POLICY.get(engine, {}) if admitted(engine, f'{series}.0', today)),
                  key=lambda text: tuple(int(part) for part in text.split('.')))
