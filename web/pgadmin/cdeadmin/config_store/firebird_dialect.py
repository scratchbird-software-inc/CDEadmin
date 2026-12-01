# SPDX-License-Identifier: PostgreSQL
"""SQLAlchemy dialect for the configuration store: ``firebird+scratchrobin``.

A thin layer over the MIT-licensed ``sqlalchemy-firebird`` dialect (see
``NOTICE``).  It adds what the configuration models need and the base dialect
lacks: the ``JSON`` type, stored as ``BLOB SUB_TYPE TEXT`` (Firebird's
``VARCHAR`` stops at 32 KB), with the serialisation SQLAlchemy already does.

The URL for an embedded file is ``firebird+scratchrobin://sysdba:<password>@/<path>``
(see ``config_store_url``); the Firebird runtime and lock directory are found the
same way as for the design store.
"""

from __future__ import annotations

import re

from sqlalchemy import Boolean
from sqlalchemy.dialects import registry
from sqlalchemy_firebird.base import FBDDLCompiler, FBTypeCompiler
from sqlalchemy_firebird.firebird import FBDialect_firebird

DIALECT_NAME = 'firebird.scratchrobin'


class ScratchRobinTypeCompiler(FBTypeCompiler):
    def visit_JSON(self, type_, **kw):  # noqa: N802 (SQLAlchemy visitor name)
        return self.visit_TEXT(type_, **kw)


_ZERO_ONE = re.compile(r'^\s*(\w+)\s*>=\s*0\s+AND\s+\1\s*<=\s*1\s*$', re.I)


class ScratchRobinDDLCompiler(FBDDLCompiler):
    def visit_check_constraint(self, constraint, **kw):
        # ``flag >= 0 AND flag <= 1`` guards a 0/1 column on SQLite; a native
        # Firebird BOOLEAN already holds only true/false and cannot be
        # compared with integers, so the check is left out for such columns.
        match = _ZERO_ONE.match(str(constraint.sqltext))
        table = getattr(constraint, 'table', None)
        if match and table is not None and match.group(1) in table.c \
                and isinstance(table.c[match.group(1)].type, Boolean):
            return None
        return super().visit_check_constraint(constraint, **kw)


class ScratchRobinExecutionContext(FBDialect_firebird.execution_ctx_cls):
    """Read a statement's row count without failing for DDL.

    SQLAlchemy 2.1 asks the cursor for ``rowcount`` right after any statement
    that returns no rows.  The Firebird driver answers from the statement's
    record counts, which a DDL statement does not have ("Result code does not
    match request code"), so ``CREATE TABLE`` through SQLAlchemy failed.  The
    count is taken here, where a failure means "no count": -1, DB-API's value
    for that.
    """

    def post_exec(self):
        super().post_exec()
        if getattr(self, '_rowcount', None) is None and self.cursor.description is None:
            try:
                self._rowcount = self.cursor.rowcount
            except Exception:
                self._rowcount = -1


class ScratchRobinFirebirdDialect(FBDialect_firebird):
    execution_ctx_cls = ScratchRobinExecutionContext
    ddl_compiler = ScratchRobinDDLCompiler
    name = DIALECT_NAME
    supports_statement_cache = True
    type_compiler_cls = ScratchRobinTypeCompiler
    type_compiler = ScratchRobinTypeCompiler  # the base class sets both
    # SQLAlchemy's JSON type reads these; None means the standard json module.
    _json_serializer = None
    _json_deserializer = None


def register() -> None:
    """Make ``firebird+scratchrobin://`` URLs resolve (safe to call twice)."""
    registry.register(DIALECT_NAME, __name__, 'ScratchRobinFirebirdDialect')


register()


def _firebird(path):
    from pgadmin.cdeadmin.design_store.firebird_connection import _driver, default_lock_dir
    return _driver(default_lock_dir(path))


def create_store_file(path) -> None:
    """Create an empty store file with asynchronous writes, for the initial build.

    Building 66 tables with forced writes costs about 5 s on a real disk.  The
    build ends with ``make_synchronous`` (bootstrap and importer both call it).
    """
    from pathlib import Path
    import os

    target = Path(path)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fbd = _firebird(target)
    options = fbd.driver_config.db_defaults
    saved = options.page_size.value, options.forced_writes.value
    options.page_size.value, options.forced_writes.value = 16384, False
    saved_umask = os.umask(0o077)
    try:
        fbd.create_database(str(target), user='SYSDBA', charset='UTF8').close()
    finally:
        os.umask(saved_umask)
        options.page_size.value, options.forced_writes.value = saved
    if os.name != 'nt':
        os.chmod(target, 0o600)


def make_synchronous(path) -> None:
    """Return a store file to forced (durable) writes."""
    from firebird.driver import DbWriteMode

    fbd = _firebird(path)
    with fbd.connect_server('', user='SYSDBA') as services:
        services.database.set_write_mode(database=str(path), mode=DbWriteMode.SYNC)


def config_store_url(path, *, user: str = 'sysdba', password: str = 'masterkey') -> str:
    """URL of an embedded configuration store file, creating the file if needed.

    The file is created with the 16 KiB page the models' keys need and with
    asynchronous writes until ``make_synchronous`` is called after the first
    build.  The embedded engine does not check the password; ``user`` only
    names the owner.
    """
    from pathlib import Path

    target = Path(path)
    if not target.exists():
        create_store_file(target)
    register()
    return f'firebird+scratchrobin://{user}:{password}@/{target}?charset=UTF8'
