##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Transfer tables and their rows between two connected databases (docs/DATA_DEVELOPER.md DD-IO-03, DD-IO-04, DD-IO-05; DD-D18).

Each chosen table is either **created** in the target (its columns and NOT NULL, with every type chosen from a conversion table) or, if it exists and the person allows it,
**appended to** (its columns matched by name). The plan is shown before anything is written, with **every lossy conversion listed with its reason** and every type the person
can change.

What is not carried, and is said on the screen every time: primary and foreign keys, unique and check constraints, indexes, defaults, identity and generated columns, triggers,
views and routines. The target table is a copy of the data's shape, not of the source's design: use Source control and Deploy for structure.

* **Types** map by family (``move_import.family``) through ``map_type``; a type with no mapping must be chosen by the person (``needs_type``) and a plan with one is not run.
  A chosen type is checked against a conservative pattern and is never taken as SQL text from the browser beyond that pattern.
* **Atomic where the engine allows.** PostgreSQL, SQLite and DuckDB create the tables and write the rows in one transaction. MySQL, MariaDB and Firebird commit a table's definition
  before they can write to it, so a failed run **drops the tables it created** and says so; a drop that fails is reported with the table's name. An append is always rolled back.
* **Chunked** (default 1,000 rows, never more rows than the limit; counts are checked after each table). It is **not resumable**: a stopped run starts again from nothing.
* **An unknown outcome** (a commit that gets no answer) is reported as unknown and never retried, and nothing is dropped, because the tables may have been committed.
* The source is read on a read-only connection; nothing is written to it. Data values never appear in a message: a failure is reported by class and database code.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Mapping, Sequence

from .copier import CopyEndpoint, _count, _failure
from .move_import import family

ENGINES = ('postgresql', 'sqlite', 'duckdb', 'mysql', 'mariadb', 'firebird')
TRANSACTIONAL_DDL = ('postgresql', 'sqlite', 'duckdb')
DEFAULT_BATCH = 1000
NOT_CARRIED = ('primary and foreign keys', 'unique and check constraints', 'indexes', 'default values', 'identity and generated columns', 'triggers, views and routines')
_TYPE = re.compile(r'^[A-Za-z][A-Za-z ]{0,40}(\(\s*\d{1,5}\s*(,\s*\d{1,3}\s*)?\))?$')
_PARAMS = re.compile(r'\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\)')


class TransferRefused(ValueError):
    """The transfer was not started; the message says why and is written to be shown."""


def _size(kind: str) -> str:
    low = kind.lower()
    if re.search(r'tiny|small|int2|^bit', low):
        return 'small'
    if re.search(r'big|int8|int128', low):
        return 'big'
    return 'int'


def map_type(source_type: str, target_engine: str) -> dict[str, Any]:
    """``{'type': target type or None, 'lossy': reason or None}``. ``type`` is None when the person must choose one."""
    kind = (source_type or '').strip().lower()
    group, length = family(kind)
    found = _PARAMS.search(kind)
    p, s = (int(found.group(1)), int(found.group(2) or 0)) if found else (None, None)
    t = target_engine
    out: tuple[str | None, str | None] = (None, None)
    if group == 'integer':
        size = _size(kind)
        out = (('integer' if t == 'sqlite' else {'small': 'smallint', 'int': 'integer', 'big': 'bigint'}[size]), None)
        if 'unsigned' in kind and size == 'big' and t != 'mysql' and t != 'mariadb':
            out = ('numeric(20,0)' if t != 'sqlite' else 'integer', 'An unsigned 64-bit value may not fit a signed bigint.' if t == 'sqlite' else None)
    elif group == 'decimal':
        if re.search(r'real|float4|^float$', kind) or kind.startswith('float') and not found:
            out = ({'postgresql': 'real', 'sqlite': 'real', 'duckdb': 'real', 'mysql': 'float', 'mariadb': 'float', 'firebird': 'float'}[t], None)
        elif re.search(r'double|float8|float\d*\(\d+\)|money', kind) or p is None:
            out = ({'postgresql': 'double precision', 'sqlite': 'real', 'duckdb': 'double', 'mysql': 'double', 'mariadb': 'double', 'firebird': 'double precision'}[t],
                   'Money and floating point types are written as floating point.' if 'money' in kind else None)
        else:
            cap = {'postgresql': 1000, 'duckdb': 38, 'mysql': 65, 'mariadb': 65, 'firebird': 38, 'sqlite': 10 ** 6}[t]
            if p > cap:
                out = (None, None)
            elif t == 'sqlite':
                out = ('numeric', 'SQLite stores a decimal as a floating point number when it cannot hold it as a whole number, so digits can be lost.')
            else:
                out = ('%s(%d,%d)' % ('numeric' if t in ('postgresql', 'duckdb', 'firebird') else 'decimal', p, s), None)
    elif group == 'boolean':
        out = ({'postgresql': 'boolean', 'duckdb': 'boolean', 'firebird': 'boolean', 'mysql': 'tinyint(1)', 'mariadb': 'tinyint(1)', 'sqlite': 'integer'}[t],
               'Stored as 0 and 1.' if t in ('mysql', 'mariadb', 'sqlite') else None)
    elif group == 'date':
        out = ('text' if t == 'sqlite' else 'date', 'SQLite has no date type: the value is stored as ISO text.' if t == 'sqlite' else None)
    elif group == 'time':
        out = ('text' if t == 'sqlite' else 'time', 'SQLite has no time type: the value is stored as ISO text.' if t == 'sqlite' else None)
    elif group == 'timestamp':
        zone = 'with time zone' in kind or kind.endswith('tz') or 'timestamptz' in kind
        if t == 'sqlite':
            out = ('text', 'SQLite has no timestamp type: the value is stored as ISO text.')
        elif t == 'firebird':
            out = ('timestamp with time zone' if zone else 'timestamp', None if zone else None)
        else:
            base = {'postgresql': 'timestamp', 'duckdb': 'timestamp', 'mysql': 'datetime(6)', 'mariadb': 'datetime(6)'}[t]
            out = ((base + 'tz' if t == 'duckdb' else base + ' with time zone') if zone and t in ('postgresql', 'duckdb') else base,
                   'The time zone is dropped.' if zone and t in ('mysql', 'mariadb') else None)
    elif group == 'text':
        if length:
            cap = {'firebird': 8191, 'mysql': 16383, 'mariadb': 16383}.get(t)
            out = (('varchar(%d)' % length, None) if not cap or length <= cap else ('text' if t != 'firebird' else 'blob sub_type text', 'The length limit is lost.'))
        else:
            out = ({'postgresql': 'text', 'sqlite': 'text', 'duckdb': 'varchar', 'mysql': 'longtext', 'mariadb': 'longtext', 'firebird': 'blob sub_type text'}[t],
                   None if 'uuid' not in kind and 'json' not in kind else 'The value is stored as plain text.' if t not in ('postgresql', 'duckdb') or 'json' in kind else None)
            if 'uuid' in kind and t in ('postgresql', 'duckdb'):
                out = ('uuid', None)
            elif 'uuid' in kind:
                out = ('char(36)' if t != 'sqlite' else 'text', 'The value is stored as text.')
    elif re.search(r'binary|blob|bytea', kind):
        out = ({'postgresql': 'bytea', 'sqlite': 'blob', 'duckdb': 'blob', 'mysql': 'longblob', 'mariadb': 'longblob', 'firebird': 'blob sub_type binary'}[t], None)
    return {'type': out[0], 'lossy': out[1]}


def check_type(text: Any) -> str:
    value = str(text or '').strip()
    if not _TYPE.fullmatch(value):
        raise TransferRefused('A column type is words with an optional length, for example varchar(40) or numeric(10,2).')
    return value


def plan_table(name: str, source_columns: Sequence[Mapping[str, Any]], target_engine: str, target_columns: Sequence[Mapping[str, Any]] | None,
               overrides: Mapping[str, str], append: bool) -> dict[str, Any]:
    """The plan for one table: ``mode`` create or append, each column with its target type, what is lossy and what the person must choose."""
    exists = target_columns is not None
    if exists and not append:
        raise TransferRefused('%s: the target already has this table. Choose to append to it, or another name.' % name)
    columns, lossy, needs = [], [], []
    existing = {c['name'].lower(): c for c in (target_columns or [])}
    for column in source_columns:
        key = '%s.%s' % (name, column['name'])
        if exists:
            match = existing.get(column['name'].lower())
            if match is None:
                raise TransferRefused('%s: the target table has no column %s.' % (name, column['name']))
            columns.append({'name': column['name'], 'target': match['name'], 'source_type': column['type'], 'type': match['type'], 'lossy': None, 'from': 'target', 'nullable': match.get('nullable', True)})
            continue
        mapped = map_type(column['type'], target_engine)
        chosen = check_type(overrides[key]) if key in overrides else mapped['type']
        item = {'name': column['name'], 'target': column['name'], 'source_type': column['type'], 'type': chosen, 'lossy': None if key in overrides else mapped['lossy'],
                'from': 'chosen' if key in overrides else 'table' if chosen else None, 'nullable': column.get('nullable', True)}
        columns.append(item)
        if chosen is None:
            needs.append(key)
        if item['lossy']:
            lossy.append({'column': key, 'source_type': column['type'], 'type': chosen, 'reason': item['lossy']})
    return {'table': name, 'mode': 'append' if exists else 'create', 'columns': columns, 'lossy': lossy, 'needs_type': needs}


def create_sql(endpoint: CopyEndpoint, table: Mapping[str, Any]) -> str:
    cols = ', '.join('%s %s%s' % (endpoint.name(c['target']), c['type'], '' if c['nullable'] else ' NOT NULL') for c in table['columns'])
    return 'CREATE TABLE %s (%s)' % (endpoint.table(table['table']), cols)


def bind(value: Any, target_engine: str, group: str) -> Any:
    """A source value as a target driver parameter."""
    import datetime as dt
    from decimal import Decimal
    if value is None:
        return None
    if isinstance(value, memoryview):
        return bytes(value)
    if isinstance(value, bool):
        return value if target_engine in ('postgresql', 'duckdb', 'firebird') else int(value)
    if group == 'boolean' and isinstance(value, (int, str)) and not isinstance(value, bool):
        return bool(int(value)) if target_engine in ('postgresql', 'duckdb', 'firebird') and str(value).strip() in ('0', '1') else value
    if target_engine == 'sqlite':
        if isinstance(value, Decimal):
            return str(value)
        if isinstance(value, dt.datetime):
            return value.isoformat(sep=' ')
        if isinstance(value, (dt.date, dt.time)):
            return value.isoformat()
    if group == 'text' and not isinstance(value, str) and not isinstance(value, (bytes, bytearray)):
        return str(value)
    return value


def execute(source: CopyEndpoint, target: CopyEndpoint, target_engine: str, plans: Sequence[Mapping[str, Any]], batch: int = DEFAULT_BATCH,
            progress: Callable[[str, int], None] | None = None) -> dict[str, Any]:
    """Create and fill the tables. ``{'outcome': ok|failed|unknown, 'tables': [{table, mode, rows}], 'created': [...], 'dropped': [...], 'error'}``."""
    created: list[str] = []
    done: list[dict[str, Any]] = []
    transactional = target_engine in TRANSACTIONAL_DDL
    outcome, failure = 'ok', None

    def run(sql):
        cursor = target.cursor()
        try:
            cursor.execute(sql)
        finally:
            target.release(cursor)
    try:
        for plan in plans:                                                      # definitions first
            if plan['mode'] == 'create':
                run(create_sql(target, plan))
                created.append(plan['table'])
        if created and not transactional:
            target.end('commit')                                                 # the definitions must be committed before rows can be written
        for plan in plans:
            names = [c['name'] for c in plan['columns']]
            groups = [family(c['type'])[0] for c in plan['columns']]
            read, write = source.cursor(), target.cursor()
            try:
                read.execute('SELECT %s FROM %s' % (', '.join(source.name(c) for c in names), source.table(plan['table'])))
                insert = 'INSERT INTO %s (%s) VALUES (%s)' % (target.table(plan['table']), ', '.join(target.name(c['target']) for c in plan['columns']), target.placeholders(len(names)))
                before, total = _count(target, plan['table']), 0
                while True:
                    rows = read.fetchmany(batch)
                    if not rows:
                        break
                    write.executemany(insert, [tuple(bind(v, target_engine, g) for v, g in zip(row, groups)) for row in rows])
                    total += len(rows)
                    if progress:
                        progress(plan['table'], total)
                written = _count(target, plan['table']) - before
                if written != total:
                    raise TransferRefused('%s: the target has %d new rows but %d were read.' % (plan['table'], written, total))
            finally:
                source.release(read)
                target.release(write)
            done.append({'table': plan['table'], 'mode': plan['mode'], 'rows': total})
    except TransferRefused as error:
        outcome, failure = 'failed', {'error_type': 'TransferError', 'message': str(error)}
    except Exception as error:  # noqa: BLE001 - reported by class and code only: a driver's message can quote a value
        outcome, failure = 'failed', _failure(error)
    dropped: list[str] = []
    undropped: list[str] = []
    if outcome == 'ok':
        try:
            target.end('commit')
        except Exception as error:  # noqa: BLE001 - a commit that did not answer may have happened
            outcome, failure = 'unknown', {**_failure(error), 'stage': 'commit'}
    if outcome == 'failed':
        try:
            target.end('rollback')
        except Exception:  # noqa: BLE001
            outcome, failure = 'unknown', {**(failure or {}), 'stage': 'rollback'}
        if outcome == 'failed' and not transactional:
            for name in created:                                                 # the definitions were committed, so they are removed by hand
                try:
                    run('DROP TABLE %s' % target.table(name))
                    target.end('commit')
                    dropped.append(name)
                except Exception:  # noqa: BLE001
                    undropped.append(name)
                    try:
                        target.end('rollback')
                    except Exception:  # noqa: BLE001
                        pass
    result = {'outcome': outcome, 'tables': done if outcome == 'ok' else [], 'created': created if outcome in ('ok', 'unknown') else [], 'dropped': dropped, 'not_dropped': undropped}
    if failure:
        result['error'] = failure
    return result
