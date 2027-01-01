##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Export tables to a file (docs/DATA_DEVELOPER.md DD-IO-02; DD-D18).

CSV, TSV, JSON and XLSX hold one table (XLSX through the shared, formula-safe writer ``results.renderers.export_xlsx``); ODS holds one sheet per table; SQL holds the
INSERT statements of any number of tables and, if asked, each table's definition first. Only tables are read here: the results of a query are exported by the SQL editor,
and a structure on its own is written by Source control.

* The read is one consistent view on a read-only connection; a row limit (default and top 100,000) is applied and **the file says when it stopped there**.
* Values are written as the database holds them: whole numbers and decimals keep their digits (decimals are text in JSON so no digit is lost), dates and times are ISO text,
  binary values are ``\\x`` hex text in the tabular formats and a hex literal in SQL where the engine has one.
* **CSV, TSV and ODS are not changed to protect a spreadsheet from a cell that starts with = + - or @**: the file holds the data as it is, and opening it in a spreadsheet is the
  person's risk (the XLSX writer stores such cells as text). The screen says so.
* SQL statements quote text by the engine's rules (MySQL and MariaDB also escape the backslash) and refuse a value they cannot write exactly (NaN, infinity, binary on DuckDB or Firebird).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
from decimal import Decimal
from typing import Any, Mapping, Sequence

MAX_ROWS = 100_000
FORMATS = {'csv': ('text/csv', 'csv'), 'tsv': ('text/tab-separated-values', 'tsv'), 'json': ('application/json', 'json'),
           'xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'xlsx'),
           'ods': ('application/vnd.oasis.opendocument.spreadsheet', 'ods'), 'sql': ('application/sql', 'sql')}
ONE_TABLE = ('csv', 'tsv', 'json', 'xlsx')


class ExportRefused(ValueError):
    """The export was not started; the message says why and is written to be shown."""


def plain(value: Any) -> Any:
    """A value as the tabular formats hold it."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if value == value and value not in (float('inf'), float('-inf')) else str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat(sep=' ') if isinstance(value, dt.datetime) else value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return '\\x' + bytes(value).hex()
    return str(value)


def literal(value: Any, engine: str) -> str:
    """A SQL literal for the engine, or ``ExportRefused`` for a value it cannot hold exactly."""
    if value is None:
        return 'NULL'
    if isinstance(value, bool):
        return ('TRUE' if value else 'FALSE') if engine in ('postgresql', 'duckdb', 'mysql', 'mariadb', 'firebird') else ('1' if value else '0')
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (float, Decimal)):
        if value != value or value in (float('inf'), float('-inf')):
            raise ExportRefused('A value (not a number or infinity) cannot be written as a SQL number. Export another format.')
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value).hex()
        if engine == 'postgresql':
            return "'\\x%s'" % raw
        if engine in ('mysql', 'mariadb', 'sqlite'):
            return "X'%s'" % raw
        raise ExportRefused('Binary values are not written to SQL for this engine. Export another format.')
    text = plain(value)
    text = str(text).replace("'", "''")
    if engine in ('mysql', 'mariadb'):
        text = text.replace('\\', '\\\\')
    return "'%s'" % text


def read_rows(endpoint, table: str, columns: Sequence[str] | None, limit: int) -> dict[str, Any]:
    """``{'columns': [name], 'rows': [[value]], 'truncated': bool}``. Reads at most ``limit`` rows, one more to know whether it stopped early."""
    cursor = endpoint.cursor()
    try:
        names = ', '.join(endpoint.name(c) for c in columns) if columns else '*'
        cursor.execute('SELECT %s FROM %s' % (names, endpoint.table(table)))
        header = [str(d[0]) for d in cursor.description or ()]
        rows = [list(r) for r in cursor.fetchmany(limit + 1)]
        while True:                                            # an unbuffered driver refuses the next statement while a result is unread
            more = cursor.fetchmany(1000)
            if not more:
                break
    finally:
        endpoint.release(cursor)
    return {'columns': header, 'rows': rows[:limit], 'truncated': len(rows) > limit}


def _check(fmt: str, parts: Sequence[Mapping[str, Any]]) -> None:
    if fmt not in FORMATS:
        raise ExportRefused('The format is one of: %s.' % ', '.join(FORMATS))
    if not parts:
        raise ExportRefused('Choose at least one table.')
    if fmt in ONE_TABLE and len(parts) > 1:
        raise ExportRefused('%s holds one table. Choose one table, or use ODS or SQL for several.' % fmt.upper())


def build(fmt: str, engine: str, parts: Sequence[Mapping[str, Any]], endpoint=None) -> dict[str, Any]:
    """``parts`` are ``{'table', 'columns', 'rows', 'truncated', 'definition'}``. Returns ``{'content': bytes, 'mime', 'extension', 'truncated': [table], 'rows': n}``."""
    _check(fmt, parts)
    mime, extension = FORMATS[fmt]
    cut = [p['table'] for p in parts if p.get('truncated')]
    total = sum(len(p['rows']) for p in parts)
    first = parts[0]
    cells = [[plain(v) for v in row] for row in first['rows']] if fmt != 'sql' else None
    if fmt in ('csv', 'tsv'):
        out = io.StringIO(newline='')
        writer = csv.writer(out, delimiter=',' if fmt == 'csv' else '\t')
        writer.writerow(first['columns'])
        writer.writerows(['' if v is None else v for v in row] for row in cells)
        content = out.getvalue().encode('utf-8')
    elif fmt == 'json':
        content = json.dumps([dict(zip(first['columns'], row)) for row in cells], ensure_ascii=False, indent=1).encode('utf-8')
    elif fmt == 'xlsx':
        from ..results.renderers import export_xlsx
        content = export_xlsx({'schema': {'columns': [{'name': c} for c in first['columns']]}}, cells)
    elif fmt == 'ods':
        from ..spreadsheet.ods import write_ods
        content = write_ods([(p['table'], p['columns'], [[plain(v) for v in row] for row in p['rows']]) for p in parts])
    else:
        lines = ['-- Exported by ScratchBird Studio. %d row(s) from %d table(s).' % (total, len(parts))]
        quote = '`' if engine in ('mysql', 'mariadb') else '"'
        name = lambda text: quote + str(text).replace(quote, quote * 2) + quote  # noqa: E731
        for part in parts:
            if part.get('definition'):
                lines += ['', part['definition'].rstrip().rstrip(';') + ';']
            if part.get('truncated'):
                lines.append('-- The rows of %s stop at the row limit; the table has more.' % part['table'])
            head = 'INSERT INTO %s (%s) VALUES' % (name(part['table']), ', '.join(name(c) for c in part['columns']))
            for row in part['rows']:
                lines.append('%s (%s);' % (head, ', '.join(literal(v, engine) for v in row)))
        content = ('\n'.join(lines) + '\n').encode('utf-8')
    return {'content': content, 'mime': mime, 'extension': extension, 'truncated': cut, 'rows': total}
