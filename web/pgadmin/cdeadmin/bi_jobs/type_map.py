##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Remote column types to FirebirdSQL types for the local BI database (docs/ANALYTICS_JOB_MODEL.md section 7).

A type with no faithful Firebird equivalent is *lossy*: the datasource must carry an explicit choice for that column
(``text``: keep it as text, or ``skip``: leave the column out).  Nothing is converted silently.
"""

from __future__ import annotations

import re

#: (pattern on the lower-cased base type, Firebird type or a callable of the parameters)
_EXACT = {
    'integer': 'INTEGER', 'int': 'INTEGER', 'int4': 'INTEGER', 'mediumint': 'INTEGER', 'serial': 'INTEGER',
    'smallint': 'SMALLINT', 'int2': 'SMALLINT', 'tinyint': 'SMALLINT', 'smallserial': 'SMALLINT',
    'bigint': 'BIGINT', 'int8': 'BIGINT', 'bigserial': 'BIGINT', 'long': 'BIGINT',
    'real': 'FLOAT', 'float4': 'FLOAT', 'float': 'DOUBLE PRECISION', 'double': 'DOUBLE PRECISION',
    'double precision': 'DOUBLE PRECISION', 'float8': 'DOUBLE PRECISION',
    'boolean': 'BOOLEAN', 'bool': 'BOOLEAN',
    'date': 'DATE', 'time': 'TIME', 'timestamp': 'TIMESTAMP', 'datetime': 'TIMESTAMP', 'datetime2': 'TIMESTAMP',
    'timestamptz': 'TIMESTAMP WITH TIME ZONE', 'timestamp with time zone': 'TIMESTAMP WITH TIME ZONE',
    'timetz': 'TIME WITH TIME ZONE', 'time with time zone': 'TIME WITH TIME ZONE',
    'timestamp without time zone': 'TIMESTAMP', 'time without time zone': 'TIME',
    'text': 'BLOB SUB_TYPE TEXT', 'clob': 'BLOB SUB_TYPE TEXT', 'longtext': 'BLOB SUB_TYPE TEXT',
    'mediumtext': 'BLOB SUB_TYPE TEXT', 'tinytext': 'VARCHAR(255)', 'string': 'BLOB SUB_TYPE TEXT',
    'bytea': 'BLOB SUB_TYPE BINARY', 'blob': 'BLOB SUB_TYPE BINARY', 'longblob': 'BLOB SUB_TYPE BINARY',
    'mediumblob': 'BLOB SUB_TYPE BINARY', 'varbinary': 'BLOB SUB_TYPE BINARY', 'binary': 'BLOB SUB_TYPE BINARY',
    'uuid': 'CHAR(36)', 'int128': 'INT128',
}
#: Kept as text, but not faithfully: the user must choose.
_LOSSY = {'json', 'jsonb', 'xml', 'interval', 'array', 'hstore', 'geometry', 'geography', 'point', 'polygon', 'cidr', 'inet',
          'macaddr', 'money', 'bit', 'set', 'enum', 'tsvector', 'tsquery', 'variant', 'object', 'map', 'struct', 'list'}
_PARAM = re.compile(r'^\s*([a-z][a-z0-9 _]*?)\s*(?:\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\))?\s*(\[\])?\s*$')
MAX_VARCHAR = 8191            # Firebird VARCHAR limit in UTF8 (bytes / 4)


class TypeChoiceNeeded(ValueError):
    """One or more columns have a lossy type and no explicit choice."""

    def __init__(self, columns):
        self.columns = columns
        super().__init__('Choose how to keep these columns (text or skip): ' + ', '.join(f'{n} ({t})' for n, t in columns))


def map_type(remote_type: str) -> tuple[str | None, bool, str]:
    """(Firebird type, lossy, note).  A lossy type returns the text type it would be kept as."""
    raw = (remote_type or '').strip().lower()
    if not raw:
        return 'BLOB SUB_TYPE TEXT', True, 'the remote type is unknown'
    m = _PARAM.match(raw)
    if not m:
        return 'BLOB SUB_TYPE TEXT', True, f'unrecognised type {remote_type}'
    base, p1, p2, array = m.group(1).strip(), m.group(2), m.group(3), m.group(4)
    if array or base.endswith(' array') or base in _LOSSY:
        return 'BLOB SUB_TYPE TEXT', True, f'{base} has no Firebird equivalent; it would be kept as text'
    if base in ('numeric', 'decimal', 'dec', 'number', 'fixed'):
        precision, scale = int(p1 or 18), int(p2 or 0)
        if precision > 38:
            return 'BLOB SUB_TYPE TEXT', True, f'precision {precision} exceeds 38 digits'
        return f'NUMERIC({max(precision, 1)},{min(scale, precision)})', False, ''
    if base in ('varchar', 'character varying', 'nvarchar', 'varchar2', 'nvarchar2', 'char varying'):
        length = int(p1 or 255)
        return (f'VARCHAR({length})', False, '') if length <= MAX_VARCHAR else ('BLOB SUB_TYPE TEXT', False, '')
    if base in ('char', 'character', 'nchar', 'bpchar'):
        length = int(p1 or 1)
        return (f'CHAR({length})', False, '') if length <= MAX_VARCHAR else ('BLOB SUB_TYPE TEXT', False, '')
    if base in ('timestamp', 'time') and ('with time zone' in raw):
        return _EXACT[f'{base} with time zone'], False, ''
    if base in _EXACT:
        return _EXACT[base], False, ''
    return 'BLOB SUB_TYPE TEXT', True, f'{base} has no known Firebird equivalent; it would be kept as text'


def plan_columns(columns, choices) -> tuple[list[dict], list[tuple[str, str]]]:
    """Resolve each remote column to a local column, honouring the user's choices.

    Returns (local columns, [(column, type)] still needing a choice).  Skipped columns are left out.
    """
    out, need = [], []
    for col in columns:
        fb, lossy, note = map_type(col.get('type', ''))
        choice = (choices or {}).get(col['name'])
        if lossy and choice is None:
            need.append((col['name'], col.get('type', '')))
            continue
        if lossy and choice == 'skip':
            continue
        out.append({'name': col['name'], 'type': fb, 'remote_type': col.get('type', ''), 'lossy': lossy, 'note': note,
                    'nullable': col.get('nullable', True), 'primary_key': bool(col.get('primary_key'))})
    return out, need
