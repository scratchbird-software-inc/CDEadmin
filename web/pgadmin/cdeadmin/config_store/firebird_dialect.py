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

from sqlalchemy.dialects import registry
from sqlalchemy_firebird.base import FBTypeCompiler
from sqlalchemy_firebird.firebird import FBDialect_firebird

DIALECT_NAME = 'firebird.scratchrobin'


class ScratchRobinTypeCompiler(FBTypeCompiler):
    def visit_JSON(self, type_, **kw):  # noqa: N802 (SQLAlchemy visitor name)
        return self.visit_TEXT(type_, **kw)


class ScratchRobinFirebirdDialect(FBDialect_firebird):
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


def config_store_url(path, *, user: str = 'sysdba', password: str = 'masterkey') -> str:
    """URL of an embedded configuration store file, creating the file if needed.

    The file is created with the 16 KiB page the models' keys need.  The
    embedded engine does not check the password; ``user`` only names the owner.
    """
    from pathlib import Path

    from pgadmin.cdeadmin.design_store.firebird_connection import open_database

    target = Path(path)
    if not target.exists():
        connection, _created = open_database(target)
        connection.close()
    register()
    return f'firebird+scratchrobin://{user}:{password}@/{target}?charset=UTF8'
