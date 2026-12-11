##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Test restore of a DuckDB export (DM-D20): import it into a throwaway database and compare it with the active one."""

from __future__ import annotations

import os
import tempfile

from pgadmin.cdeadmin.sdk import RelationalClientError
from ..restore_compare import compare

_CATALOG = (('table', 'duckdb_tables()', 'table_name', 'NOT internal AND NOT temporary'),
            ('view', 'duckdb_views()', 'view_name', 'NOT internal AND NOT temporary'),
            ('index', 'duckdb_indexes()', 'index_name', 'true'),
            ('sequence', 'duckdb_sequences()', 'sequence_name', 'NOT temporary'))


def _quote(name):
    return '"' + name.replace('"', '""') + '"'


def _literal(text):
    return "'" + text.replace("'", "''") + "'"


def _contents(connection):
    database = connection.execute('SELECT current_database()').fetchone()[0]
    objects, rows = [], {}
    for kind, source, column, filter_ in _CATALOG:
        for schema, name in connection.execute(
                f'SELECT schema_name, {column} FROM {source} WHERE database_name = ? AND {filter_}', [database]).fetchall():
            objects.append((kind, f'{schema}.{name}'))
            if kind == 'table':
                rows[f'{schema}.{name}'] = connection.execute(
                    f'SELECT count(*) FROM {_quote(database)}.{_quote(schema)}.{_quote(name)}').fetchone()[0]
    return objects, rows


def test_restore(connection, directory):
    """The export's files are SQL: the scratch database may reach the export and its own folder and nothing else."""
    import duckdb
    try:
        with tempfile.TemporaryDirectory(prefix='cdeadmin-restore-test-') as scratch:
            restored = duckdb.connect(os.path.join(scratch, 'restored.duckdb'))
            try:
                allowed = ', '.join(_literal(os.path.join(item, '')) for item in (directory, scratch))
                restored.execute(f'SET allowed_directories = [{allowed}]')
                restored.execute('SET autoinstall_known_extensions = false')
                restored.execute('SET enable_external_access = false')
                restored.execute('SET lock_configuration = true')
                restored.execute(f'IMPORT DATABASE {_literal(directory)}')
                objects_copy, rows_copy = _contents(restored)
            finally:
                restored.close()
        objects_now, rows_now = _contents(connection)
    except duckdb.Error as exc:
        raise RelationalClientError(f'DuckDB test restore failed ({type(exc).__name__})') from None
    return {'operation': 'duckdb-test-restore', 'directory': directory, 'driver_returned': True,
            **compare(objects_now, objects_copy, rows_now, rows_copy)}
