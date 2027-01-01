# SPDX-License-Identifier: PostgreSQL
"""Direct access to a local Firebird configuration store, for tools and gates.

The application reaches the store through SQLAlchemy.  Qualification gates and
seed scripts work on a store file directly: they open an existing store, read
and update rows in a transaction, and take private snapshots of a store another
process may have open.  Nothing here creates a store; the application does that
on first start (or imports a SQLite ``cdeadmin.db``).
"""

from __future__ import annotations

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from ..design_store.firebird_connection import Connection, open_database

#: First user's id (the store has no LIMIT; ``user`` is a reserved word).
FIRST_USER_SQL = 'SELECT FIRST 1 id FROM "user" ORDER BY id'


def config_path(path) -> Path:
    """The store file for ``path``; an old ``cdeadmin.db`` name maps to ``.fdb``."""
    path = Path(path).expanduser()
    return path.with_suffix('.fdb') if path.suffix == '.db' else path


def open_existing(path) -> Connection:
    """Open an existing store; raise ``FileNotFoundError`` rather than create one."""
    target = config_path(path)
    if not target.is_file():
        raise FileNotFoundError(
            f'No configuration store at {target}. Start ScratchBird Studio once so it '
            'creates (or imports) the Firebird store.')
    connection, _created = open_database(target)
    return connection


@contextmanager
def config_transaction(path):
    """Open the store, commit on success, roll back on error, always close."""
    connection = open_existing(path)
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def snapshot(source, destination) -> Path:
    """Copy the committed state of ``source`` to a new private file.

    Uses the Firebird service backup and restore, so the copy is consistent
    while another process has the source open and never writes to it.  Refuses
    a missing source and an existing destination; removes a partial result.
    """
    from .firebird_dialect import _firebird

    source, destination = config_path(source), Path(destination)
    if not source.is_file():
        raise FileNotFoundError(f'No configuration store at {source}')
    descriptor = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(descriptor)       # exclusive create: never overwrite an existing file
    destination.unlink()       # the restore creates the file itself
    try:
        fbd = _firebird(source)
        with tempfile.TemporaryFile() as stream:
            with fbd.connect_server('', user='SYSDBA') as services:
                services.database.local_backup(database=str(source), backup_stream=stream)
                stream.seek(0)
                services.database.local_restore(
                    backup_stream=stream, database=str(destination))
        if os.name != 'nt':
            os.chmod(destination, 0o600)
        return destination
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
