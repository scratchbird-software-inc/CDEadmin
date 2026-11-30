# SPDX-License-Identifier: PostgreSQL
"""Alembic support for the Firebird configuration store.

``sqlalchemy-firebird`` ships no Alembic implementation.  This one covers what
migrations of the configuration store need: Firebird DDL is committed before
it can be used (so migrations are not wrapped in one transaction), and its
``ALTER TABLE`` takes ``ADD`` / ``DROP`` without the ``COLUMN`` keyword, and
renames a column with ``ALTER COLUMN old TO new``.  Nullability, type and
default changes use Alembic's own ``ALTER COLUMN`` statements, which Firebird 3
and later accept.  Firebird cannot rename a table; a migration that needs that
creates the new table, copies the rows and drops the old one, so asking for a
rename fails with that explanation instead of a syntax error.
"""

from __future__ import annotations

from alembic.ddl.base import (
    AddColumn, ColumnName, DropColumn, RenameTable, alter_table, format_column_name,
)
from alembic.ddl.impl import DefaultImpl
from sqlalchemy.ext.compiler import compiles

from .firebird_dialect import DIALECT_NAME


class ScratchRobinFirebirdImpl(DefaultImpl):
    __dialect__ = DIALECT_NAME
    transactional_ddl = False

    def start_migrations(self) -> None:
        """Create the version table and commit it before anything uses it.

        Firebird cannot use a table in the transaction that created it, and
        Alembic creates the version table and inserts the first revision in one.
        """
        from alembic.runtime.migration import MigrationContext

        table = self.context_opts.get('version_table', 'alembic_version')
        MigrationContext.configure(
            connection=self.connection, opts={'version_table': table}
        )._ensure_version_table()
        self.connection.commit()


@compiles(AddColumn, DIALECT_NAME)
def _add_column(element, compiler, **kw):
    return '%s ADD %s' % (
        alter_table(compiler, element.table_name, element.schema),
        compiler.get_column_specification(element.column, **kw),
    )


@compiles(DropColumn, DIALECT_NAME)
def _drop_column(element, compiler, **kw):
    return '%s DROP %s' % (
        alter_table(compiler, element.table_name, element.schema),
        format_column_name(compiler, element.column.name),
    )


@compiles(ColumnName, DIALECT_NAME)
def _rename_column(element, compiler, **kw):
    return '%s ALTER COLUMN %s TO %s' % (
        alter_table(compiler, element.table_name, element.schema),
        format_column_name(compiler, element.column_name),
        format_column_name(compiler, element.newname),
    )


@compiles(RenameTable, DIALECT_NAME)
def _rename_table(element, compiler, **kw):
    raise NotImplementedError(
        'Firebird cannot rename a table (%s): create the new table, copy the '
        'rows and drop the old one' % element.table_name)
