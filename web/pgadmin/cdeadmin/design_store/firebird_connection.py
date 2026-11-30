##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Firebird connection layer for the local design store (``designs.fdb``).

Owner direction, 2026-11-29: all local application files are Firebird
databases; the design store is no longer SQLite.  This module is the only
place that touches ``firebird.driver`` for the design store, and it reuses the
runtime discovery and lock-directory handling of the configuration database
(``user_config_db``) so several processes can open the same embedded files.

The wrapper keeps the small surface the store code was written against
(``execute`` returning a cursor, rows addressable by column name, explicit
``commit``/``rollback``) so statements stay plain SQL, and it turns the
driver's errors into a small portable hierarchy.  Row names are lower-cased
because Firebird folds unquoted identifiers to upper case.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

#: Firebird SQLCODE values that mean a constraint was violated.
_UNIQUE_SQLCODE = -803
_FOREIGN_KEY_CODES = {-530, -297}
_CHECK_SQLCODE = -297
#: GDS codes: unique/primary key violation, foreign key, check constraint.
#: 335544517 is a user EXCEPTION, here the immutable-version rule.
_INTEGRITY_GDS = {335544665, 335544466, 335544558, 335544347, 335544517}

_CREATE_LOCK = threading.Lock()


class StoreError(Exception):
    """Base class for design-store database errors."""


class IntegrityError(StoreError):
    """A unique, foreign-key or check constraint was violated."""


class OperationalError(StoreError):
    """The database could not be opened or the statement failed."""


class Row:
    """One result row: ``row['name']``, ``row[0]``, ``dict(row)``, ``row.keys()``."""

    __slots__ = ('_names', '_values')

    def __init__(self, names: Sequence[str], values: Sequence[Any]):
        self._names = names
        self._values = tuple(values)

    def __getitem__(self, key: int | str | slice) -> Any:
        if isinstance(key, str):
            try:
                return self._values[self._names.index(key.lower())]
            except ValueError:
                raise KeyError(key) from None
        return self._values[key]

    def __len__(self) -> int:
        return len(self._values)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._values)

    def keys(self) -> list[str]:
        return list(self._names)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key.lower() in self._names

    def get(self, key: str, default: Any = None) -> Any:
        return self[key] if key in self else default

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Row):
            return self._values == other._values
        if isinstance(other, (tuple, list)):
            return self._values == tuple(other)
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._values)

    def __repr__(self) -> str:
        return f'Row({dict(zip(self._names, self._values))!r})'


def _materialize(value: Any) -> Any:
    """Large BLOBs come back as streams; read them into str or bytes."""
    reader = getattr(value, 'read', None)
    if reader is None or isinstance(value, (str, bytes)):
        return value
    try:
        return reader()
    finally:
        close = getattr(value, 'close', None)
        if close is not None:
            close()


class Cursor:
    """Result cursor returning :class:`Row` objects."""

    def __init__(self, cursor):
        self._cursor = cursor
        description = cursor.description or ()
        self._names = [str(item[0]).lower() for item in description]
        try:
            self.rowcount = cursor.rowcount
        except Exception:  # DDL statements report no affected-row count
            self.rowcount = -1

    def _wrap(self, values) -> Row | None:
        return None if values is None else Row(
            self._names, [_materialize(item) for item in values]
        )

    def fetchone(self) -> Row | None:
        return self._wrap(self._cursor.fetchone())

    def fetchall(self) -> list[Row]:
        return [
            Row(self._names, [_materialize(item) for item in values])
            for values in self._cursor.fetchall()
        ]

    def __iter__(self) -> Iterator[Row]:
        for values in self._cursor:
            yield Row(self._names, [_materialize(item) for item in values])

    def close(self) -> None:
        self._cursor.close()


def _classify(error: Exception) -> StoreError:
    """Map a driver error to the portable hierarchy."""
    gds = set(getattr(error, 'gds_codes', ()) or ())
    sqlcode = getattr(error, 'sqlcode', None)
    if (
        sqlcode == _UNIQUE_SQLCODE
        or sqlcode in _FOREIGN_KEY_CODES
        or gds & _INTEGRITY_GDS
    ):
        return IntegrityError(str(error))
    return OperationalError(str(error))


class Connection:
    """A design-store connection with explicit transactions."""

    def __init__(self, native):
        self._native = native
        self._closed = False

    # -- statements -------------------------------------------------------

    def execute(self, sql: str, params: Iterable[Any] = ()) -> Cursor:
        cursor = self._native.cursor()
        try:
            cursor.execute(sql, tuple(params))
        except Exception as error:  # driver errors share a base class
            try:
                cursor.close()
            except Exception:
                pass
            raise _classify(error) from error
        return Cursor(cursor)

    def upsert(
        self,
        table: str,
        keys: dict[str, Any],
        updates: dict[str, Any],
        insert_only: dict[str, Any] | None = None,
    ) -> None:
        """Update the row identified by ``keys``; insert it when absent.

        ``updates`` are written on both paths; ``insert_only`` columns are
        written only when the row is created (so an update leaves them).
        """
        where = ' AND '.join(f'{name} = ?' for name in keys)
        if updates:
            assignments = ', '.join(f'{name} = ?' for name in updates)
            cursor = self.execute(
                f'UPDATE {table} SET {assignments} WHERE {where}',
                [*updates.values(), *keys.values()],
            )
            if cursor.rowcount:
                return
        else:
            if self.execute(
                f'SELECT 1 FROM {table} WHERE {where}', list(keys.values())
            ).fetchone():
                return
        row = {**keys, **updates, **(insert_only or {})}
        names = ', '.join(row)
        marks = ', '.join('?' for _ in row)
        self.execute(
            f'INSERT INTO {table} ({names}) VALUES ({marks})',
            list(row.values()),
        )

    def insert_if_absent(
        self, table: str, keys: dict[str, Any], values: dict[str, Any]
    ) -> bool:
        """Insert a row unless one with ``keys`` exists; return whether it did."""
        if self.upsert_probe(table, keys):
            return False
        row = {**keys, **values}
        names = ', '.join(row)
        marks = ', '.join('?' for _ in row)
        self.execute(
            f'INSERT INTO {table} ({names}) VALUES ({marks})',
            list(row.values()),
        )
        return True

    def upsert_probe(self, table: str, keys: dict[str, Any]) -> bool:
        where = ' AND '.join(f'{name} = ?' for name in keys)
        return self.execute(
            f'SELECT 1 FROM {table} WHERE {where}', list(keys.values())
        ).fetchone() is not None

    # -- transactions -----------------------------------------------------

    def commit(self) -> None:
        # Nothing to commit when the last statement already ended the transaction.
        if self._native.main_transaction.is_active():
            self._native.commit()

    def rollback(self) -> None:
        if self._native.main_transaction.is_active():
            self._native.rollback()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            if not self._native.is_closed():
                try:
                    self._native.rollback()
                except Exception:
                    pass
                self._native.close()
        except Exception:
            pass

    def __enter__(self) -> 'Connection':
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _driver(lock_dir: Path | None):
    from pgadmin.cdeadmin.user_config_db.service import _load_firebird_driver
    return _load_firebird_driver(lock_dir)


def default_lock_dir(path: str | Path) -> Path:
    """The shared per-directory lock directory used for embedded files."""
    return Path(path).resolve().parent / 'firebird_lock'


def open_database(path: str | Path, *, page_size: int = 16384):
    """Open ``path`` as an embedded Firebird database, creating it if absent.

    Returns ``(Connection, created)``.  Schema creation and upgrades are the
    caller's concern (see ``schema.apply_schema``), so an existing file at an
    older schema version gains new tables on open.
    """
    target = Path(path)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fbd = _driver(default_lock_dir(target))
    # The lock directory is fixed for the process by the first database
    # opened; recreate it if its folder was removed since (temporary stores).
    lock_env = os.environ.get('FIREBIRD_LOCK')
    if lock_env:
        Path(lock_env).mkdir(mode=0o700, parents=True, exist_ok=True)
    created = False
    with _CREATE_LOCK:
        try:
            if not target.exists():
                saved = os.umask(0o077)
                option = fbd.driver_config.db_defaults.page_size
                previous = option.value
                option.value = page_size  # a process-wide default: restore it
                try:
                    native = fbd.create_database(
                        str(target), user='SYSDBA', charset='UTF8'
                    )
                finally:
                    option.value = previous
                    os.umask(saved)
                created = True
            else:
                native = fbd.connect(str(target), user='SYSDBA', charset='UTF8')
        except Exception as error:
            raise OperationalError(str(error)) from error
    if created and os.name != 'nt':
        try:
            os.chmod(target, 0o600)
        except OSError:
            pass
    return Connection(native), created


def table_names(connection: Connection) -> set[str]:
    rows = connection.execute(
        'SELECT TRIM(RDB$RELATION_NAME) AS name FROM RDB$RELATIONS '
        'WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$VIEW_BLR IS NULL'
    ).fetchall()
    return {str(row['name']).lower() for row in rows}
