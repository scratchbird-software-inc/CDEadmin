##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The copy executor of a masked copy (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05).

It reads tables from a source connection in batches, passes each batch through a ``MaskingPlan`` and writes it to a target connection.
It works on two DB-API connections the caller opened and owns, so it knows no engine: the caller says how identifiers are quoted and
which parameter style the driver uses (``CopyEndpoint``). It never opens, closes, or chooses a connection.

What it guarantees, and what it does not:

* **The target transaction is the unit.** By default (``atomic``) every table is written in one transaction on the target, committed
  only when every table copied and every target row count equals the rows read; any failure, a cancellation, or a count that differs
  rolls the whole copy back and says so (``committed`` is false). ``per_table`` commits each table on its own and reports exactly which
  tables were committed if a later one fails. A commit that raises is reported ``unknown``: the executor does not assume it failed.
* **A target that already has rows is refused** unless the caller says to append. A target column the source does not have, or a source
  column the target lacks, is refused before a row is read (the column sets must agree; the executor never guesses a mapping).
* **A copy onto itself is refused:** the same connection and the same table name for source and target.
* **The source is read, never written.** Reading happens in whatever transaction the caller set up on the source connection (a
  repeatable-read or snapshot transaction gives a consistent copy across tables; the executor does not change the isolation).
* **Nothing about a value leaves in a message.** Errors are reported by their class and database code, because a driver's message can
  quote the value that failed.
* The report is the masking plan's (DD-TD-05): per column what ran, the columns left unmasked, and the source and target row counts. It
  does not call the copy anonymous.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

from .masking import MaskingError, MaskingPlan

PARAMSTYLES = {'qmark': '?', 'format': '%s'}
QUOTES = ('"', '`')
DEFAULT_BATCH = 1000
MAX_BATCH = 50000
_CONTROL = re.compile(r'[\x00-\x1f\x7f]')


class CopyError(ValueError):
    """The copy was refused before it started or could not be completed; the message never holds a data value."""


@dataclass
class CopyEndpoint:
    """One side of a copy: an open DB-API connection and how to talk to it."""

    connection: Any
    paramstyle: str = 'qmark'                 # qmark (?): SQLite, DuckDB, MariaDB connector; format (%s): PostgreSQL, MySQL
    quote: str = '"'                          # identifier quote: " (PostgreSQL, SQLite, DuckDB, Firebird) or ` (MySQL, MariaDB)
    schema: str | None = None                 # qualifies every table of this side when the engine has schemas
    begin: str | None = None                  # a statement that opens a transaction, for a connection that commits each statement
                                              # unless told to begin (DuckDB's Python connection: 'BEGIN'); None when the driver
                                              # opens the transaction itself (PostgreSQL, MySQL, MariaDB, SQLite)

    def __post_init__(self):
        if self.paramstyle not in PARAMSTYLES:
            raise CopyError('The parameter style is qmark or format.')
        if self.quote not in QUOTES:
            raise CopyError('The identifier quote is " or `.')

    commit_sql: str | None = None             # statements that end the transaction, for a connection the caller put in a transaction with
    rollback_sql: str | None = None           # a plain statement (autocommit drivers); None means connection.commit() / .rollback()
    direct: bool = False                      # use the connection itself as the cursor (DuckDB: cursor() is a separate connection with its
                                              # own transaction, so a write through it would not belong to this one)

    def cursor(self):
        return self.connection if self.direct else self.connection.cursor()

    def end(self, action: str) -> None:
        sql = self.commit_sql if action == 'commit' else self.rollback_sql
        if sql:
            cursor = self.cursor()
            try:
                cursor.execute(sql)
            finally:
                self.release(cursor)
        else:
            getattr(self.connection, action)()

    def release(self, cursor) -> None:
        if cursor is not self.connection:
            cursor.close()

    def name(self, identifier: str) -> str:
        if not isinstance(identifier, str) or not identifier or len(identifier) > 255 or _CONTROL.search(identifier):
            raise CopyError('A table or column name is one line of text up to 255 characters.')
        return self.quote + identifier.replace(self.quote, self.quote * 2) + self.quote

    def table(self, identifier: str) -> str:
        return (self.name(self.schema) + '.' if self.schema else '') + self.name(identifier)

    def placeholders(self, count: int) -> str:
        return ', '.join([PARAMSTYLES[self.paramstyle]] * count)


def _columns(endpoint: CopyEndpoint, table: str) -> list[str]:
    cursor = endpoint.cursor()
    try:
        cursor.execute('SELECT * FROM %s WHERE 1 = 0' % endpoint.table(table))
        names = [str(item[0]) for item in cursor.description or ()]
        cursor.fetchall()                                       # an unbuffered driver (MySQL) refuses the next statement while a result is unread
        return names
    finally:
        endpoint.release(cursor)


def _count(endpoint: CopyEndpoint, table: str) -> int:
    cursor = endpoint.cursor()
    try:
        cursor.execute('SELECT COUNT(*) FROM %s' % endpoint.table(table))
        return int(cursor.fetchall()[0][0])
    finally:
        endpoint.release(cursor)


def _abandon(endpoint: CopyEndpoint) -> None:
    """A probe that failed can leave the driver's transaction aborted (PostgreSQL); end it so the caller's connection is usable."""
    try:
        endpoint.end('rollback')
    except Exception:  # noqa: BLE001
        pass


def _failure(error: BaseException) -> dict[str, Any]:
    """What went wrong without what the data said: the class and the database's own code."""
    code = next((str(getattr(error, name)) for name in ('sqlstate', 'pgcode', 'errno', 'sqlite_errorcode', 'code')
                 if getattr(error, name, None) not in (None, '')), None)
    return {'error_type': type(error).__name__, **({'code': code} if code else {})}


def copy_tables(source: CopyEndpoint, target: CopyEndpoint, tables: Sequence[Mapping[str, Any]], plan: MaskingPlan, *,
                batch_size: int = DEFAULT_BATCH, atomic: bool = True, allow_nonempty: bool = False,
                should_stop: Callable[[], bool] | None = None,
                progress: Callable[[str, int], None] | None = None, dry_run: bool = False,
                max_rows: int | None = None) -> dict[str, Any]:
    """Copy ``tables`` (each ``{'source': name, 'target': name}``; the target defaults to the source's name) through ``plan``.

    Returns ``{'outcome': 'ok'|'failed'|'cancelled'|'unknown', 'committed': bool, 'committed_tables': [...], 'report': {...},
    'error': {...}}``. Refusals before anything is read raise ``CopyError``. ``dry_run`` runs every refusal check and counts the rows,
    writes nothing, and returns ``{'outcome': 'planned', 'tables': [...]}``; ``max_rows`` refuses a copy of more rows than that."""
    if not isinstance(batch_size, int) or isinstance(batch_size, bool) or not 1 <= batch_size <= MAX_BATCH:
        raise CopyError('A batch is from 1 to %d rows.' % MAX_BATCH)
    if not tables:
        raise CopyError('Choose at least one table to copy.')
    specs = []
    seen = set()
    for item in tables:
        name = item.get('source') if isinstance(item, Mapping) else None
        destination = (item.get('target') or name) if isinstance(item, Mapping) else None
        source.table(name)
        target.table(destination)
        if source.connection is target.connection and source.table(name) == target.table(destination):
            raise CopyError('%s: a table cannot be copied onto itself.' % name)
        if destination in seen:
            raise CopyError('%s: two sources would be written to the same target table.' % destination)
        seen.add(destination)
        specs.append((name, destination))
    # Everything that can be refused is refused before the first row is read.
    layouts = []
    for name, destination in specs:
        try:
            source_columns = _columns(source, name)
        except Exception as error:  # noqa: BLE001
            _abandon(source)
            raise CopyError('%s: the source table cannot be read (%s).' % (name, type(error).__name__)) from None
        try:
            target_columns = _columns(target, destination)
        except Exception as error:  # noqa: BLE001
            _abandon(target)
            raise CopyError('%s: the target table cannot be read (%s).' % (destination, type(error).__name__)) from None
        if not source_columns:
            raise CopyError('%s: the source table has no columns.' % name)
        missing = [column for column in source_columns if column not in target_columns]
        extra = [column for column in target_columns if column not in source_columns]
        if missing or extra:
            raise CopyError('%s: the columns differ (the target lacks %s; the source lacks %s).'
                            % (destination, ', '.join(missing) or 'none', ', '.join(extra) or 'none'))
        if not allow_nonempty and _count(target, destination):
            raise CopyError('%s: the target table already has rows. Empty it, or choose to append.' % destination)
        layouts.append((name, destination, source_columns))
    # A rule must name a column that exists, so a typo does not leave a column silently unmasked.
    for name, _destination, columns in layouts:
        for rule_table in {name, '*'}:
            for column in plan._rules.get(rule_table, {}):                          # noqa: SLF001 - same package
                if rule_table == name and column not in columns:
                    raise CopyError('%s: a rule names the column %s, which the table does not have.' % (name, column))

    def open_target_transaction():
        if target.begin:
            cursor = target.cursor()
            try:
                cursor.execute(target.begin)
            finally:
                target.release(cursor)

    if dry_run or max_rows is not None:
        counted = []
        for name, destination, columns in layouts:
            counted.append({'source': name, 'target': destination, 'columns': columns, 'source_rows': _count(source, name),
                            'target_rows': _count(target, destination)})
        total = sum(item['source_rows'] for item in counted)
        if max_rows is not None and total > max_rows:
            raise CopyError('The tables hold %d rows; this copy is limited to %d.' % (total, max_rows))
        if dry_run:
            _abandon(source)
            _abandon(target)
            return {'outcome': 'planned', 'tables': counted, 'rows': total, 'atomic': atomic}

    source_rows: dict[str, int] = {}
    target_rows: dict[str, int] = {}
    committed: list[str] = []
    outcome, failure = 'ok', None
    try:
        open_target_transaction()
        for name, destination, columns in layouts:
            read = source.cursor()
            write = target.cursor()
            if read is write:                                    # one direct connection on both sides of one engine: keep reads apart
                raise CopyError('%s: the source and the target would share one cursor.' % name)
            try:
                read.execute('SELECT %s FROM %s' % (', '.join(source.name(c) for c in columns), source.table(name)))
                insert = 'INSERT INTO %s (%s) VALUES (%s)' % (
                    target.table(destination), ', '.join(target.name(c) for c in columns), target.placeholders(len(columns)))
                before = _count(target, destination)
                total = 0
                while True:
                    if should_stop is not None and should_stop():
                        outcome = 'cancelled'
                        break
                    rows = read.fetchmany(batch_size)
                    if not rows:
                        break
                    masked = plan.apply_batch(name, columns, rows)
                    write.executemany(insert, [tuple(row) for row in masked])
                    total += len(rows)
                    if progress is not None:
                        progress(name, total)
                if outcome == 'cancelled':
                    break
                source_rows[name] = total
                target_rows[name] = _count(target, destination) - before
                if target_rows[name] != total:
                    raise CopyError('%s: the target has %d new rows but %d were read.' % (destination, target_rows[name], total))
            finally:
                source.release(read)
                target.release(write)
            if not atomic:
                try:
                    target.end('commit')
                except Exception as error:  # noqa: BLE001
                    outcome, failure = 'unknown', {**_failure(error), 'stage': 'commit of %s' % destination}
                    break
                committed.append(destination)
                open_target_transaction()
    except MaskingError:
        outcome, failure = 'failed', {'error_type': 'MaskingError', 'stage': 'masking'}
    except CopyError as error:
        outcome, failure = 'failed', {'error_type': 'CopyError', 'message': str(error)}
    except Exception as error:  # noqa: BLE001 - reported by class and code only
        outcome, failure = 'failed', _failure(error)

    if outcome == 'ok' and atomic:
        try:
            target.end('commit')
            committed = [destination for _n, destination, _c in layouts]
        except Exception as error:  # noqa: BLE001
            outcome, failure = 'unknown', {**_failure(error), 'stage': 'commit'}
    if outcome in ('failed', 'cancelled'):
        try:
            target.end('rollback')
        except Exception:  # noqa: BLE001 - the original failure is the one to report
            pass
    result = {'outcome': outcome, 'committed': bool(committed), 'committed_tables': committed, 'atomic': atomic,
              'report': plan.report(source_rows=source_rows, target_rows=target_rows)}
    if failure:
        result['error'] = failure
    if outcome in ('failed', 'cancelled'):
        result['rolled_back'] = 'everything not already committed' if not atomic else 'everything'
    return result
