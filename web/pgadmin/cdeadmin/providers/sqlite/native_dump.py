##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Native SQLite SQL dump (UT-01).

Produces what the SQLite shell's ``.dump`` produces, in process, with the
SQLite library already loaded. The statement order and the handling of
``sqlite_sequence``, ``sqlite_stat*`` and virtual tables follow the public
domain shell (3.53.0). Values are written so that a replay restores them
exactly; see docs/UT-01_SQLITE_NATIVE_DUMP.md.
"""

from __future__ import annotations

from contextlib import closing
import re
import sqlite3


class DumpError(ValueError):
    pass


class DumpBudgetExceeded(DumpError):
    pass


_STAT = re.compile(r'^sqlite_stat.$')
_QUOTED_CREATE = re.compile(r'^CREATE TABLE [\'"]')


def quote_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def _hex(raw):
    return raw.hex()


def text_literal(raw):
    """SQL expression that restores the TEXT value ``raw`` (bytes) exactly."""
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError:
        return "CAST(X'%s' AS TEXT)" % _hex(raw)
    if '\x00' in text:
        return "CAST(X'%s' AS TEXT)" % _hex(raw)
    parts, run = [], []
    for ch in text:
        code = ord(ch)
        if code < 0x20 and ch != '\t':
            if run:
                parts.append("'" + ''.join(run).replace("'", "''") + "'")
                run = []
            parts.append('char(%d)' % code)
        else:
            run.append(ch)
    if run or not parts:
        parts.append("'" + ''.join(run).replace("'", "''") + "'")
    return '||'.join(parts)


def real_literal(value):
    if value != value:
        return 'NULL'
    if value == float('inf'):
        return '9.0e+999'
    if value == float('-inf'):
        return '-9.0e+999'
    return repr(value)


def value_literal(kind, value):
    if kind == 'null' or value is None:
        return 'NULL'
    if kind == 'integer':
        return str(int(value))
    if kind == 'real':
        return real_literal(float(value))
    if kind == 'blob':
        return "X'%s'" % _hex(bytes(value))
    return text_literal(bytes(value))


def schema_line(sql):
    """The stored statement, as the shell prints it (without the final ';')."""
    z = sql
    if '/*' in z or '--' in z:
        for term in ('', '*/', '\n'):
            if sqlite3.complete_statement(z + term + ';'):
                z = z + term
                break
    if _QUOTED_CREATE.match(z):
        return 'CREATE TABLE IF NOT EXISTS ' + z[13:]
    return z


class _Output:
    def __init__(self, max_bytes):
        self.parts = []
        self.size = 0
        self.max_bytes = max_bytes

    def write(self, text):
        self.size += len(text.encode('utf-8'))
        if self.max_bytes is not None and self.size > self.max_bytes:
            raise DumpBudgetExceeded(
                f'SQLite SQL dump exceeded byte budget ({self.max_bytes} bytes)')
        self.parts.append(text)

    def value(self):
        return ''.join(self.parts)


def library_identity(connection):
    return {
        'kind': 'native',
        'library_version': sqlite3.sqlite_version,
        'source_id': str(connection.execute('select sqlite_source_id()').fetchone()[0]),
    }


def dump_database(path, *, tables=None, data_only=False, exclude_system=False,
                  max_bytes=None, _after_table=None):
    """Return ``{'script': str, 'engine': {...}}`` for the database file ``path``."""
    out = _Output(max_bytes)
    selected = None if not tables else {str(t).lower() for t in tables}
    connection = sqlite3.connect(f'file:{path}?mode=ro', uri=True, isolation_level=None)
    with closing(connection):
        connection.text_factory = bytes
        try:
            connection.execute('BEGIN')
            engine = library_identity(connection)

            def text(row_value):
                return row_value.decode('utf-8') if isinstance(row_value, bytes) else row_value

            schema = [
                (text(n), text(t), text(tn), None if s is None else text(s))
                for n, t, tn, s in connection.execute(
                    'SELECT name, type, tbl_name, sql FROM sqlite_schema ORDER BY rowid')]
            virtual = {n.lower() for n, t, tn, s in schema
                       if t == 'table' and s and s.startswith('CREATE VIRTUAL TABLE')}

            def table_selected(name):
                if selected is None:
                    return True
                low = name.lower()
                if low in selected:
                    return True
                return any(low.startswith(v + '_') for v in virtual if v in selected)

            if not data_only:
                out.write('PRAGMA foreign_keys=OFF;\nBEGIN TRANSACTION;\n')
            writable = False

            ordered = [r for r in schema if r[1] == 'table' and r[3] is not None and table_selected(r[0])]
            ordered.sort(key=lambda r: r[2] == 'sqlite_sequence')  # stable: sqlite_sequence last
            for name, _kind, _tbl, sql in ordered:
                if data_only and name.startswith('sqlite_'):
                    continue
                if name == 'sqlite_sequence' and not exclude_system:
                    count = connection.execute('SELECT count(*) FROM sqlite_sequence').fetchone()[0]
                    if count > 0:
                        if not writable:
                            out.write('PRAGMA writable_schema=ON;\n')
                            writable = True
                        out.write('CREATE TABLE IF NOT EXISTS sqlite_sequence(name,seq);\n'
                                  'DELETE FROM sqlite_sequence;\n')
                elif _STAT.match(name) and not exclude_system:
                    if not data_only:
                        out.write('ANALYZE sqlite_schema;\n')
                elif name.startswith('sqlite_'):
                    continue
                elif data_only:
                    pass
                elif sql.startswith('CREATE VIRTUAL TABLE'):
                    if not writable:
                        out.write('PRAGMA writable_schema=ON;\n')
                        writable = True
                    quoted = name.replace("'", "''")
                    out.write("INSERT INTO sqlite_schema(type,name,tbl_name,rootpage,sql)"
                              "VALUES('table','%s','%s',0,'%s');\n" % (quoted, quoted, sql.replace("'", "''")))
                    continue
                else:
                    out.write(schema_line(sql) + ';\n')
                _dump_rows(connection, name, out)
                if _after_table is not None:
                    _after_table(name)

            if not data_only:
                wanted = [r for r in schema if r[1] in ('index', 'trigger', 'view') and r[3] is not None
                          and (selected is None or r[0].lower() in selected or r[2].lower() in selected)]
                rank = {'view': 0, 'trigger': 1, 'index': 2}
                wanted = [r for _i, r in sorted(enumerate(wanted), key=lambda x: (rank[x[1][1]], x[0]))]
                for _name, _kind, _tbl, sql in wanted:
                    out.write(sql + ';\n')
            if writable:
                out.write('PRAGMA writable_schema=OFF;\n')
            if not data_only:
                out.write('COMMIT;\n')
        except sqlite3.Error as exc:
            raise DumpError(f'SQLite dump failed: {exc}') from None
        finally:
            try:
                connection.execute('ROLLBACK')
            except sqlite3.Error:
                pass
    return {'script': out.value(), 'engine': engine}


def _dump_rows(connection, table, out):
    columns = [bytes(r[1]).decode('utf-8') for r in connection.execute(
        'PRAGMA table_info(%s)' % quote_identifier(table))]
    if not columns:
        return
    select = ','.join('typeof(%s),%s' % (quote_identifier(c), quote_identifier(c)) for c in columns)
    head = 'INSERT INTO %s VALUES(' % quote_identifier(table)
    cursor = connection.execute('SELECT %s FROM %s' % (select, quote_identifier(table)))
    for row in cursor:
        literals = []
        for index in range(len(columns)):
            kind = bytes(row[2 * index]).decode('ascii')
            literals.append(value_literal(kind, row[2 * index + 1]))
        out.write(head + ','.join(literals) + ');\n')
