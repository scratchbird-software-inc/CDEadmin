##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The host side of a masked copy (docs/DATA_DEVELOPER.md DD-TD-03 to DD-TD-05): what the screen asks for.

``MaskedCopyService`` lists a connected database's tables, proposes masking rules, checks a copy and runs it. It does not know how
a registered server becomes a connection: a *resolver* the caller gives turns ``{sid, database_target_id, schema}`` into
``(provider, route, engine, schema)`` after the permission checks, and the connection itself is opened the way the reviewed native
data import opens one (``native_data_import.connection``), one attachment per side, so the same file or session rules apply.

Engines: PostgreSQL provider endpoints, SQLite, DuckDB, MySQL, MariaDB and Firebird. A PostgreSQL registration that is still served by
the inherited tree is refused with that reason. MySQL and MariaDB tables must be InnoDB: a copy into a table that cannot roll back would
break the all-or-nothing rule, so it is refused (``allow_nontransactional`` is not offered).

Rules the service keeps beyond the copier's:

* A copy runs **all or nothing** on the target (one transaction); the per-table commit mode of the copier is not offered.
* **The same table of the same database is refused** as source and target, whichever two connections reach it.
* The masking key is made for the run and kept in memory; only its fingerprint is returned. A *key phrase* may be given to repeat a
  copy with the same key (it is stretched with PBKDF2 and never stored, logged or returned).
* The run is synchronous and limited to ``max_rows`` (default 100 000, at most 5 000 000); a larger copy is refused, not truncated.
* What is returned never holds a data value: the report, the plan with row counts, and errors by class and code.
"""

from __future__ import annotations

import hashlib
from contextlib import ExitStack, contextmanager
from typing import Any, Callable, Mapping

from .copier import CopyEndpoint, CopyError, copy_tables
from .masking import MaskingError, MaskingPlan
from .suggestions import accepted_plan_rules, fit_to_type, suggest_rules

ENGINES = ('postgresql', 'sqlite', 'duckdb', 'mysql', 'mariadb', 'firebird')
DEFAULT_MAX_ROWS = 100_000
MAX_ROWS = 5_000_000
SAMPLE_ROWS = 200
KEY_PHRASE_MIN = 12
_KDF_SALT = b'cdeadmin.masked-copy.key.v1'
_KDF_ROUNDS = 200_000


class MaskedCopyRefused(ValueError):
    """The request was refused; the message says why and never quotes a value."""


def key_from_phrase(phrase: Any) -> bytes:
    if not isinstance(phrase, str) or len(phrase) < KEY_PHRASE_MIN:
        raise MaskedCopyRefused('A key phrase is at least %d characters.' % KEY_PHRASE_MIN)
    return hashlib.pbkdf2_hmac('sha256', phrase.encode('utf-8'), _KDF_SALT, _KDF_ROUNDS, 32)


def _endpoint(native: Any, engine: str, schema: str | None, *, writing: bool) -> CopyEndpoint:
    """How to talk to the connection ``native_data_import.connection`` opened: it has already begun its transaction, and it is ended
    with statements because the PostgreSQL and DuckDB attachments are not in the driver's own transaction mode."""
    if engine == 'postgresql':
        return CopyEndpoint(native, paramstyle='format', quote='"', schema=schema, commit_sql='COMMIT', rollback_sql='ROLLBACK')
    if engine in ('mysql', 'mariadb'):
        # The driver's own transaction: autocommit off, ended by commit() and rollback(). The MySQL driver binds with %s, MariaDB's with ?.
        return CopyEndpoint(native, paramstyle='format' if engine == 'mysql' else 'qmark', quote='`')
    if engine == 'firebird':
        return CopyEndpoint(native, paramstyle='qmark', quote='"')
    return CopyEndpoint(native, paramstyle='qmark', quote='"', schema=None if schema in (None, '', 'main') else schema,
                        commit_sql='COMMIT', rollback_sql='ROLLBACK', direct=engine == 'duckdb')


@contextmanager
def open_side(provider: Any, route: Mapping[str, Any], engine: str, schema: str | None, *, writing: bool):
    from ..workspace.native_data_import import connection
    if engine not in ENGINES:
        raise MaskedCopyRefused('A masked copy is not available for this engine yet.')
    if engine == 'postgresql' and not schema:
        raise MaskedCopyRefused('Choose the PostgreSQL schema.')
    if engine in ('mysql', 'mariadb', 'firebird'):
        native = provider.client._connect({'route': dict(route)})
        try:
            if engine in ('mysql', 'mariadb'):
                try:
                    native.autocommit = False
                except Exception:  # noqa: BLE001 - the driver's default is already off
                    pass
                if not writing:                                   # one consistent view of the source across every table
                    cursor = native.cursor()
                    try:
                        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
                    finally:
                        cursor.close()
            yield _endpoint(native, engine, schema, writing=writing)
        finally:
            provider.client._forget_and_close(native)
        return
    with connection(provider, route, engine, writing=writing) as native:
        yield _endpoint(native, engine, schema, writing=writing)


def _text(value: Any) -> str:
    return value.decode('utf-8', 'replace') if isinstance(value, (bytes, bytearray)) else str(value)


def _grouped(rows) -> list[dict[str, Any]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for table, column, kind, nullable in rows:
        out.setdefault(_text(table).strip(), []).append({'name': _text(column).strip(), 'type': _text(kind).strip(),
                                                         'nullable': _text(nullable).strip().upper() == 'YES'})
    return [{'table': name, 'columns': columns} for name, columns in out.items()]


# Firebird keeps types as codes: the name is rebuilt from the field type, its sub type, its scale and its character length.
_FIREBIRD_COLUMNS = '''
SELECT TRIM(rf.RDB$RELATION_NAME), TRIM(rf.RDB$FIELD_NAME),
       CASE f.RDB$FIELD_TYPE WHEN 7 THEN 'SMALLINT' WHEN 8 THEN 'INTEGER' WHEN 16 THEN 'BIGINT' WHEN 26 THEN 'INT128' WHEN 10 THEN 'FLOAT'
            WHEN 27 THEN 'DOUBLE PRECISION' WHEN 12 THEN 'DATE' WHEN 13 THEN 'TIME' WHEN 35 THEN 'TIMESTAMP' WHEN 14 THEN 'CHAR'
            WHEN 37 THEN 'VARCHAR' WHEN 261 THEN 'BLOB' WHEN 23 THEN 'BOOLEAN' ELSE 'OTHER' END
       || CASE WHEN f.RDB$FIELD_TYPE IN (14, 37) THEN '(' || COALESCE(f.RDB$CHARACTER_LENGTH, f.RDB$FIELD_LENGTH) || ')' ELSE '' END,
       CASE WHEN COALESCE(rf.RDB$NULL_FLAG, 0) = 1 OR COALESCE(f.RDB$NULL_FLAG, 0) = 1 THEN 'NO' ELSE 'YES' END
FROM RDB$RELATION_FIELDS rf
JOIN RDB$RELATIONS r ON r.RDB$RELATION_NAME = rf.RDB$RELATION_NAME
JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0 AND r.RDB$VIEW_BLR IS NULL
ORDER BY rf.RDB$RELATION_NAME, rf.RDB$FIELD_POSITION'''


def require_transactional(endpoint: CopyEndpoint, engine: str, tables: list[str]) -> None:
    """A MySQL or MariaDB target table that cannot roll back would make the all-or-nothing rule false: refuse it."""
    if engine not in ('mysql', 'mariadb'):
        return
    marker = '%s' if engine == 'mysql' else '?'
    cursor = endpoint.cursor()
    try:
        cursor.execute('SELECT table_name, engine FROM information_schema.tables WHERE table_schema = DATABASE() AND table_name IN (%s)'
                       % ', '.join([marker] * len(tables)), tuple(tables))
        bad = [_text(name) for name, kind in cursor.fetchall() if _text(kind).upper() != 'INNODB']
    finally:
        endpoint.release(cursor)
    if bad:
        raise MaskedCopyRefused('%s: the target table cannot roll back (its storage engine is not InnoDB), so a copy could not be all or '
                                'nothing.' % ', '.join(sorted(bad)))


def catalog(endpoint: CopyEndpoint, engine: str, schema: str | None) -> list[dict[str, Any]]:
    """Base tables and their columns: ``[{'table', 'columns': [{'name', 'type', 'nullable'}]}]``. Read only."""
    cursor = endpoint.cursor()
    try:
        if engine == 'sqlite':
            cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
            names = [row[0] for row in cursor.fetchall()]
            tables = []
            for name in names:
                cursor.execute('PRAGMA table_info(%s)' % endpoint.name(name))
                tables.append({'table': name, 'columns': [{'name': r[1], 'type': r[2] or '', 'nullable': not r[3] and not r[5]}
                                                           for r in cursor.fetchall()]})
            return tables
        if engine in ('mysql', 'mariadb'):
            cursor.execute(
                'SELECT c.table_name, c.column_name, c.column_type, c.is_nullable FROM information_schema.columns c '
                'JOIN information_schema.tables t ON t.table_schema = c.table_schema AND t.table_name = c.table_name '
                "WHERE c.table_schema = DATABASE() AND t.table_type = 'BASE TABLE' ORDER BY c.table_name, c.ordinal_position")
            return _grouped(cursor.fetchall())
        if engine == 'firebird':
            cursor.execute(_FIREBIRD_COLUMNS)
            return _grouped(cursor.fetchall())
        marker = '%s' if engine == 'postgresql' else '?'
        wanted = schema or 'main'
        cursor.execute(
            'SELECT c.table_name, c.column_name, c.data_type, c.is_nullable FROM information_schema.columns c '
            'JOIN information_schema.tables t ON t.table_schema = c.table_schema AND t.table_name = c.table_name '
            "WHERE c.table_schema = %s AND t.table_type = 'BASE TABLE' ORDER BY c.table_name, c.ordinal_position" % marker, (wanted,))
        return _grouped(cursor.fetchall())
    finally:
        endpoint.release(cursor)


def _sample(endpoint: CopyEndpoint, table: str, columns: list[str]) -> dict[str, list[Any]]:
    cursor = endpoint.cursor()
    try:
        cursor.execute('SELECT %s FROM %s' % (', '.join(endpoint.name(c) for c in columns), endpoint.table(table)))
        rows = cursor.fetchmany(SAMPLE_ROWS)
    finally:
        endpoint.release(cursor)
    return {column: [row[index] for row in rows] for index, column in enumerate(columns)}


Resolver = Callable[[Mapping[str, Any], bool], tuple[Any, Mapping[str, Any], str, str | None]]


class MaskedCopyService:
    def __init__(self, resolver: Resolver, *, journal: Callable[[str, str], None] | None = None):
        self.resolver = resolver
        self.journal = journal

    # -- what the screen reads ---------------------------------------------------------------------------------------------
    def tables(self, side: Mapping[str, Any]) -> dict[str, Any]:
        provider, route, engine, schema = self.resolver(side, False)
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            found = catalog(endpoint, engine, schema)
            endpoint.end('rollback')
        return {'engine': engine, 'schema': schema, 'tables': found}

    def suggest(self, side: Mapping[str, Any], tables: list[str]) -> dict[str, Any]:
        """Proposals for the chosen tables from column names and a sample of what the columns hold. The sample is read and weighed
        in memory; no sampled value is returned, only the proposal, the reason and what it was based on."""
        provider, route, engine, schema = self.resolver(side, False)
        with open_side(provider, route, engine, schema, writing=False) as endpoint:
            known = {item['table']: item for item in catalog(endpoint, engine, schema)}
            missing = [name for name in tables if name not in known]
            if missing or not tables:
                endpoint.end('rollback')
                raise MaskedCopyRefused('Choose tables that exist in the source database.')
            columns, samples, types = [], {}, {}
            for name in tables:
                for column in known[name]['columns']:
                    columns.append({'table': name, 'name': column['name']})
                    types[(name, column['name'])] = column['type']
                for column, values in _sample(endpoint, name, [c['name'] for c in known[name]['columns']]).items():
                    samples[(name, column)] = values
            endpoint.end('rollback')
        proposals = suggest_rules(columns, samples)
        for item in proposals:
            item['rule'] = fit_to_type(item['rule'], types.get((item['table'], item['column'])))
        return {'suggestions': proposals}

    # -- checking and running a copy -----------------------------------------------------------------------------------------------
    @staticmethod
    def _same_place(source: Mapping[str, Any], target: Mapping[str, Any]) -> bool:
        keys = ('sid', 'database_target_id', 'schema')
        return all(str(source.get(key) or '') == str(target.get(key) or '') for key in keys)

    def _plan(self, rules: Any, key_phrase: Any) -> MaskingPlan:
        if not isinstance(rules, Mapping) or not rules:
            raise MaskedCopyRefused('Accept at least one rule: a copy with no rules would copy everything as it is.')
        try:
            return MaskingPlan(rules, key=key_from_phrase(key_phrase) if key_phrase not in (None, '') else None)
        except MaskingError as error:
            raise MaskedCopyRefused(str(error)) from None

    @staticmethod
    def _tables(request: Mapping[str, Any]) -> list[dict[str, str]]:
        tables = request.get('tables')
        if not isinstance(tables, list) or not tables or any(not isinstance(item, Mapping) or not isinstance(item.get('source'), str)
                                                              for item in tables):
            raise MaskedCopyRefused('Choose the tables to copy.')
        return [{'source': item['source'], 'target': item.get('target') or item['source']} for item in tables]

    def check(self, request: Mapping[str, Any]) -> dict[str, Any]:
        """Everything a run would refuse, and the row counts, with nothing written."""
        return self._copy(request, dry_run=True)

    def run(self, request: Mapping[str, Any]) -> dict[str, Any]:
        result = self._copy(request, dry_run=False)
        if self.journal is not None:
            try:
                self.journal('masked_copy', {'ok': 'ok', 'cancelled': 'cancelled'}.get(result['outcome'], 'failed'))
            except Exception:  # noqa: BLE001 - the journal never breaks a copy
                pass
        return result

    def _copy(self, request: Mapping[str, Any], *, dry_run: bool) -> dict[str, Any]:
        if not isinstance(request, Mapping):
            raise MaskedCopyRefused('The request is not valid.')
        source_spec, target_spec = request.get('source'), request.get('target')
        if not isinstance(source_spec, Mapping) or not isinstance(target_spec, Mapping):
            raise MaskedCopyRefused('Choose the source and the target database.')
        tables = self._tables(request)
        if self._same_place(source_spec, target_spec) and any(item['source'] == item['target'] for item in tables):
            raise MaskedCopyRefused('A table cannot be copied onto itself: choose another target database or schema, or another table name.')
        plan = self._plan(request.get('rules'), request.get('key_phrase'))
        limit = request.get('max_rows', DEFAULT_MAX_ROWS)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_ROWS:
            raise MaskedCopyRefused('The row limit is from 1 to %d.' % MAX_ROWS)
        s_provider, s_route, s_engine, s_schema = self.resolver(source_spec, False)
        t_provider, t_route, t_engine, t_schema = self.resolver(target_spec, True)
        place = ('host', 'port', 'database', 'filesystem_root')
        if (s_engine == t_engine and (s_schema or '') == (t_schema or '')
                and all(s_route.get(key) == t_route.get(key) for key in place)
                and any(item['source'] == item['target'] for item in tables)):
            raise MaskedCopyRefused('A table cannot be copied onto itself: the two connections reach the same database.')
        with ExitStack() as stack:
            try:
                source = stack.enter_context(open_side(s_provider, s_route, s_engine, s_schema, writing=False))
                target = stack.enter_context(open_side(t_provider, t_route, t_engine, t_schema, writing=True))
                require_transactional(target, t_engine, [item['target'] for item in tables])
                result = copy_tables(source, target, tables, plan, atomic=True, allow_nonempty=bool(request.get('append')),
                                     dry_run=dry_run, max_rows=limit)
            except CopyError as error:
                raise MaskedCopyRefused(str(error)) from None
        result.setdefault('source_engine', s_engine)
        result.setdefault('target_engine', t_engine)
        if not dry_run:
            result['key_fingerprint'] = plan.key_fingerprint
        return result
