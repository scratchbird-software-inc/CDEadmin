##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Neutral catalog model (see catalog_model.py) for SQLite and DuckDB.

Reads only what the engines' own catalog capture already holds: per-table
``native['columns']`` and ``native['constraints']`` (via ``native_metadata``)
plus the captured ``index`` resources.  Nothing here runs SQL.

SQLite paths are ``[schema, name]``; DuckDB paths are ``[catalog, schema, name]``.
"""

import re

from .firebird_catalog_export import native_metadata

_SQLITE_RELATIONS = {'table': 'table', 'view': 'view',
                     'virtual-table': 'table', 'fts-table': 'table'}
_DUCKDB_RELATIONS = {'table': 'table', 'view': 'view'}
_IDENT = re.compile(r'"?([A-Za-z_][A-Za-z0-9_$]*)"?')


def _split(engine, row):
    """(catalog or '', schema, name) of a resource's display path."""
    path = list(row.get('display_path') or [])
    name = path[-1] if path else row.get('display_name', '')
    if engine == 'duckdb':
        return (path[-3] if len(path) >= 3 else ''), (path[-2] if len(path) >= 2 else ''), name
    return '', (path[-2] if len(path) >= 2 else ''), name


def _index_columns(engine, native):
    """Named key columns of an index row, or None when it is not plain columns."""
    meta = native.get('catalog_metadata', {})
    if engine == 'sqlite':
        keys = [key for key in meta.get('keys', []) if key.get('is_key')]
        names = [key.get('name') for key in keys]
        return names if names and all(names) else None
    text = meta.get('expressions')
    match = re.fullmatch(r'\[(.*)\]', text or '', re.S)
    if not match or not match.group(1).strip():
        return None
    names = [part.strip() for part in match.group(1).split(',')]
    return names if all(_IDENT.fullmatch(name) for name in names) else None


def build_tables(engine, items, provenance):
    """Return ``(tables, warnings)`` for the captured SQLite/DuckDB ``items``."""
    if engine not in ('sqlite', 'duckdb'):
        raise ValueError('Not an embedded engine: ' + str(engine))
    kinds = _SQLITE_RELATIONS if engine == 'sqlite' else _DUCKDB_RELATIONS
    rows = sorted((row for row in items if row.get('resource_kind') in kinds),
                  key=lambda row: (list(row.get('display_path') or []), row['resource_id']))
    catalogs = {_split(engine, row)[0] for row in rows}
    multi_catalog = len(catalogs) > 1

    def schema_of(row):
        catalog, schema, _ = _split(engine, row)
        schema = schema or 'main'
        return catalog + '.' + schema if multi_catalog and catalog else schema

    by_key = {}
    for row in rows:
        by_key[(_split(engine, row)[0], _split(engine, row)[1], _split(engine, row)[2])] = row
    index_rows = {}
    for row in items:
        if row.get('resource_kind') != 'index':
            continue
        native = native_metadata(row, engine)
        if native.get('system_object') is not False:
            continue
        parent = native.get('navigator_parent_resource_id')
        if parent:
            index_rows.setdefault(parent, []).append((row, native))

    tables, warnings = [], []
    for row in rows:
        native = native_metadata(row, engine)
        catalog, own_schema, name = _split(engine, row)
        schema = schema_of(row)
        kind = kinds[row['resource_kind']]
        columns = sorted(native.get('columns', []), key=lambda c: c.get('ordinal_position', 0))
        constraints = native.get('constraints', [])
        pk, unique = set(), set()
        for constraint in constraints:
            names = constraint.get('columns') if engine == 'sqlite' else constraint.get('column_names')
            ctype = constraint.get('constraint_type')
            if ctype == 'PRIMARY KEY':
                pk.update(names or [])
            elif ctype == 'UNIQUE' and names and len(names) == 1:
                unique.add(names[0])
        indexes = []
        for index_row, index_native in index_rows.get(row['resource_id'], []):
            names = _index_columns(engine, index_native)
            meta = index_native.get('catalog_metadata', {})
            if meta.get('primary') or meta.get('origin') == 'pk':
                continue
            if names is None:
                warnings.append('Index "' + index_row['display_name'] + '" on ' + name +
                                ' is not a plain column index and was omitted')
                continue
            is_unique = bool(meta.get('unique'))
            indexes.append({'name': index_row['display_name'], 'columns': names, 'unique': is_unique})
            if is_unique and len(names) == 1 and not meta.get('partial'):
                unique.add(names[0])
        indexes.sort(key=lambda item: item['name'])

        foreign_keys, single = [], {}
        for constraint in sorted((c for c in constraints if c.get('constraint_type') == 'FOREIGN KEY'),
                                 key=lambda c: c['name']):
            if engine == 'sqlite':
                cols, ref_cols = constraint.get('columns', []), constraint.get('referenced_columns', [])
                target = by_key.get((catalog, own_schema, constraint.get('referenced_table')))
            else:
                cols, ref_cols = constraint.get('column_names', []), constraint.get('referenced_column_names', [])
                target = by_key.get((catalog, own_schema, constraint.get('referenced_table')))
            if target is None:
                warnings.append('Foreign key "' + constraint['name'] + '" on ' + name +
                                ' references ' + str(constraint.get('referenced_table')) +
                                ', which is outside the capture')
                continue
            ref = target['display_name'] if schema_of(target) == schema else schema_of(target) + '.' + target['display_name']
            foreign_keys.append({'name': constraint['name'], 'columns': list(cols), 'ref_table': ref,
                                 'ref_columns': list(ref_cols),
                                 'on_delete': constraint.get('on_delete') or 'NO ACTION',
                                 'on_update': constraint.get('on_update') or 'NO ACTION'})
            if len(cols) == 1 and ref_cols:
                single.setdefault(cols[0], target['display_name'] + '.' + ref_cols[0])

        fields = [{'name': column['name'], 'datatype': column.get('data_type') or '',
                   'nullable': bool(column.get('nullable')), 'pk': column['name'] in pk,
                   'unique': column['name'] in unique,
                   'default': column.get('default') if isinstance(column.get('default'), str) else '',
                   'references': single.get(column['name'], '')} for column in columns]
        if kind == 'table' and not columns:
            warnings.append('No column metadata was captured for ' + name)
        tables.append({'name': name, 'schema': schema, 'kind': kind, 'resource_id': row['resource_id'],
                       'fields': fields, 'foreign_keys': foreign_keys, 'indexes': indexes})
    tables.sort(key=lambda item: (item['schema'], item['name'], item['resource_id']))
    return tables, warnings
