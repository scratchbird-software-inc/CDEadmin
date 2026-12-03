##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Catalog queries for the datasource dialog: which tables, views and selectable procedures a connection offers, and the
columns of one of them (docs/ANALYTICS_JOB_MODEL.md section 5).  Read-only SELECTs against each engine's own catalog."""

from __future__ import annotations

from .errors import BIJobError

_SYSTEM_PG = "('pg_catalog', 'information_schema')"
_SYSTEM_MY = "('mysql', 'information_schema', 'performance_schema', 'sys')"

#: kinds: table, view, procedure.  Rows are (schema, name, kind).
OBJECTS_SQL = {
    'postgresql': (
        "SELECT table_schema AS schema_name, table_name AS object_name, CASE table_type WHEN 'VIEW' THEN 'view' ELSE 'table' END AS object_kind "
        f"FROM information_schema.tables WHERE table_schema NOT IN {_SYSTEM_PG} AND table_schema NOT LIKE 'pg_toast%' "
        "UNION ALL SELECT routine_schema, routine_name, 'procedure' FROM information_schema.routines "
        f"WHERE routine_type = 'FUNCTION' AND data_type IN ('record', 'USER-DEFINED', 'TABLE') AND routine_schema NOT IN {_SYSTEM_PG} "
        "ORDER BY 1, 2"),
    'mysql': ("SELECT table_schema AS schema_name, table_name AS object_name, CASE table_type WHEN 'VIEW' THEN 'view' ELSE 'table' END AS object_kind FROM information_schema.tables "
              f"WHERE table_schema NOT IN {_SYSTEM_MY} ORDER BY 1, 2"),
    'firebird': (
        "SELECT '' AS S, TRIM(RDB$RELATION_NAME) AS N, CASE WHEN RDB$VIEW_BLR IS NULL THEN 'table' ELSE 'view' END AS K FROM RDB$RELATIONS "
        "WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 "
        "UNION ALL SELECT '', TRIM(RDB$PROCEDURE_NAME), 'procedure' FROM RDB$PROCEDURES "
        "WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND COALESCE(RDB$PROCEDURE_OUTPUTS, 0) > 0 ORDER BY 1, 2"),
    'sqlite': ("SELECT 'main' AS schema_name, name AS object_name, type AS object_kind FROM sqlite_master "
               "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY 2"),
    'duckdb': ("SELECT table_schema AS schema_name, table_name AS object_name, CASE table_type WHEN 'VIEW' THEN 'view' ELSE 'table' END AS object_kind FROM information_schema.tables "
               "WHERE table_schema NOT IN ('information_schema', 'pg_catalog') ORDER BY 1, 2"),
}
OBJECTS_SQL['mariadb'] = OBJECTS_SQL['mysql']

_FB_TYPES = {7: 'SMALLINT', 8: 'INTEGER', 10: 'FLOAT', 12: 'DATE', 13: 'TIME', 14: 'CHAR', 16: 'BIGINT', 23: 'BOOLEAN', 24: 'DECFLOAT(16)',
             25: 'DECFLOAT(34)', 26: 'INT128', 27: 'DOUBLE PRECISION', 28: 'TIME WITH TIME ZONE', 29: 'TIMESTAMP WITH TIME ZONE',
             35: 'TIMESTAMP', 37: 'VARCHAR', 261: 'BLOB'}


def objects_sql(dialect: str) -> tuple[str, list]:
    try:
        return OBJECTS_SQL[dialect], []
    except KeyError:
        raise BIJobError(f'unsupported engine {dialect!r}') from None


def columns_sql(dialect: str, schema: str, name: str) -> tuple[str, list]:
    """(sql, params) returning one row per column, ordered; see ``normalize_columns`` for the row layout."""
    if dialect == 'postgresql':
        return ("SELECT c.column_name AS col_name, c.data_type AS col_type, c.character_maximum_length AS col_length, c.numeric_precision AS col_precision, c.numeric_scale AS col_scale, c.is_nullable AS col_nullable, "
                "EXISTS (SELECT 1 FROM information_schema.table_constraints t JOIN information_schema.key_column_usage k "
                "ON k.constraint_name = t.constraint_name AND k.table_schema = t.table_schema AND k.table_name = t.table_name "
                "WHERE t.constraint_type = 'PRIMARY KEY' AND t.table_schema = c.table_schema AND t.table_name = c.table_name "
                "AND k.column_name = c.column_name) AS col_pk FROM information_schema.columns c "
                "WHERE c.table_schema = %s AND c.table_name = %s ORDER BY c.ordinal_position"), [schema or 'public', name]
    if dialect in ('mysql', 'mariadb'):
        return ("SELECT column_name AS col_name, column_type AS col_type, NULL AS col_length, NULL AS col_precision, NULL AS col_scale, is_nullable AS col_nullable, "
                "column_key = 'PRI' AS col_pk FROM information_schema.columns "
                "WHERE table_schema = %s AND table_name = %s ORDER BY ordinal_position"), [schema, name]
    if dialect == 'firebird':
        return ("SELECT TRIM(rf.RDB$FIELD_NAME) AS col_name, f.RDB$FIELD_TYPE AS col_type, f.RDB$CHARACTER_LENGTH AS col_length, f.RDB$FIELD_PRECISION AS col_precision, f.RDB$FIELD_SCALE AS col_scale, "
                "CASE WHEN COALESCE(rf.RDB$NULL_FLAG, 0) = 1 THEN 'NO' ELSE 'YES' END AS col_nullable, "
                "(SELECT COUNT(*) FROM RDB$RELATION_CONSTRAINTS rc JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME = rc.RDB$INDEX_NAME "
                "WHERE rc.RDB$RELATION_NAME = rf.RDB$RELATION_NAME AND rc.RDB$CONSTRAINT_TYPE = 'PRIMARY KEY' "
                "AND s.RDB$FIELD_NAME = rf.RDB$FIELD_NAME) AS col_pk, f.RDB$FIELD_SUB_TYPE AS col_subtype "
                "FROM RDB$RELATION_FIELDS rf JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE "
                "WHERE rf.RDB$RELATION_NAME = ? ORDER BY rf.RDB$FIELD_POSITION"), [name]
    if dialect == 'sqlite':
        return ('SELECT name AS col_name, type AS col_type, NULL AS col_length, NULL AS col_precision, NULL AS col_scale, '
                'CASE WHEN "notnull" = 1 THEN \'NO\' ELSE \'YES\' END AS col_nullable, pk > 0 AS col_pk FROM pragma_table_info(?)'), [name]
    if dialect == 'duckdb':
        return ("SELECT column_name AS col_name, data_type AS col_type, NULL AS col_length, NULL AS col_precision, NULL AS col_scale, is_nullable AS col_nullable, "
                "FALSE AS col_pk FROM information_schema.columns "
                "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position"), [schema or 'main', name]
    raise BIJobError(f'unsupported engine {dialect!r}')


def _fb_type(code, length, precision, scale, sub_type):
    base = _FB_TYPES.get(code, 'BLOB SUB_TYPE TEXT')
    if code in (7, 8, 16) and (sub_type in (1, 2) or (scale and scale < 0)):
        return f'NUMERIC({precision or 18},{abs(scale or 0)})' if sub_type != 2 else f'DECIMAL({precision or 18},{abs(scale or 0)})'
    if code in (14, 37):
        return f'{base}({length or 1})'
    if code == 261:
        return 'BLOB SUB_TYPE TEXT' if sub_type == 1 else 'BLOB SUB_TYPE BINARY'
    return base


def _truthy(value) -> bool:
    """A flag as the typed result boundary delivers it: booleans may arrive as text."""
    if isinstance(value, str):
        return value.strip().lower() in ('1', 't', 'true', 'yes', 'y')
    return bool(value)


def normalize_columns(dialect: str, rows) -> list[dict]:
    """Rows of ``columns_sql`` to ``[{'name', 'type', 'nullable', 'primary_key'}]``."""
    out = []
    for row in rows:
        name, kind, length, precision, scale, nullable, pk = (list(row) + [None] * 7)[:7]
        if dialect == 'firebird':
            sub_type = row[7] if len(row) > 7 else None
            kind = _fb_type(int(kind), length, precision, scale, sub_type)
        elif dialect == 'postgresql':
            if kind in ('character varying', 'character') and length:
                kind = f'{kind}({length})'
            elif kind == 'numeric' and precision:
                kind = f'numeric({precision},{scale or 0})'
        out.append({'name': str(name).strip(), 'type': str(kind or '').strip(), 'nullable': str(nullable).upper() != 'NO',
                    'primary_key': _truthy(pk)})
    return out


def normalize_objects(rows) -> list[dict]:
    return [{'schema': str(r[0] or '').strip(), 'name': str(r[1]).strip(), 'kind': str(r[2]).strip(),
             'qualified': (str(r[0]).strip() + '.' if r[0] else '') + str(r[1]).strip()} for r in rows]
