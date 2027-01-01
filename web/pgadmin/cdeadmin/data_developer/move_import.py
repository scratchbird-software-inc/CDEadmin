##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Import a file into a table (docs/DATA_DEVELOPER.md DD-IO-01, DD-IO-05; DD-D18).

The steps are the wizard's: read the file (CSV, TSV, JSON, XLSX, ODS), map its columns to the table's, convert each value to the column's type and **show the
result before anything is written**, then write the converted rows in one transaction.

* Values are converted by the column's *type family* (whole number, decimal, boolean, date, time, timestamp, text). A value that does not convert is **rejected with
  the row, the column and the reason**; the person chooses to stop (nothing is written when any row is rejected) or to skip the rejected rows (the rest are written and
  the rejected ones are listed). An empty cell is a null for every type but text, where it stays empty unless the person asks for a null.
* The preview and the run use the same conversion, so a run writes what the preview showed. The rows are held by the browser between the two (the file is sent again), not by Studio.
* A table that cannot roll back (MySQL or MariaDB outside InnoDB) is refused, so a failed import cannot leave half the rows.
* A run writes in one transaction and commits once. A commit that gets no answer is an **unknown outcome**: it is reported as unknown and never retried.
* Rejected values are shown to the person who sent the file and are not kept in the activity journal. Existing rows are never changed: the import only adds rows.
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import io
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

MAX_FILE = 16 * 1024 * 1024
MAX_ROWS = 100_000
SHOWN = 50
CHUNK = 500
FORMATS = ('csv', 'tsv', 'json', 'xlsx', 'ods')


class ImportRefused(ValueError):
    """The import was not started; the message says why and is written to be shown."""


def decode(content_b64: Any) -> bytes:
    try:
        data = base64.b64decode(str(content_b64 or ''), validate=True)
    except (ValueError, TypeError):
        raise ImportRefused('The file could not be read: it did not arrive intact.') from None
    if not data:
        raise ImportRefused('The file is empty.')
    if len(data) > MAX_FILE:
        raise ImportRefused('The file is larger than %d MiB.' % (MAX_FILE // (1024 * 1024)))
    return data


def _text(data: bytes) -> str:
    for coding in ('utf-8-sig', 'utf-16'):
        try:
            return data.decode(coding)
        except UnicodeError:
            continue
    raise ImportRefused('The file is not UTF-8 or UTF-16 text.')


def read_file(data: bytes, fmt: str, sheet: str | None = None) -> dict[str, Any]:
    """``{'columns': [name], 'rows': [[value]], 'sheets': [name] | None}``. The first row is the header. A JSON file is a list of objects."""
    if fmt not in FORMATS:
        raise ImportRefused('The format is one of: %s.' % ', '.join(FORMATS))
    sheets = None
    if fmt in ('csv', 'tsv'):
        rows = [list(r) for r in csv.reader(io.StringIO(_text(data), newline=''), delimiter=',' if fmt == 'csv' else '\t')]
    elif fmt == 'json':
        try:
            loaded = json.loads(_text(data))
        except ValueError:
            raise ImportRefused('The file is not valid JSON.') from None
        if not isinstance(loaded, list) or not all(isinstance(item, dict) for item in loaded):
            raise ImportRefused('A JSON file must be a list of objects, one per row.')
        names: list[str] = []
        for item in loaded:
            names.extend(key for key in item if key not in names)
        rows = [names] + [[item.get(name) for name in names] for item in loaded]
    else:
        from ..spreadsheet.reader import SpreadsheetError, read_workbook
        try:
            book = read_workbook(data)
        except SpreadsheetError as error:
            raise ImportRefused(str(error)) from None
        sheets = [s['name'] for s in book['sheets']]
        chosen = next((s for s in book['sheets'] if s['name'] == sheet), None) if sheet else next((s for s in book['sheets'] if not s.get('hidden')), None)
        if chosen is None:
            raise ImportRefused('Choose a sheet of the workbook.')
        rows = chosen['rows']
    if not rows or not any(str(c).strip() for c in rows[0] if c is not None):
        raise ImportRefused('The first row must name the columns.')
    columns = [str(c).strip() for c in rows[0]]
    if len(set(c.lower() for c in columns)) != len(columns) or any(not c for c in columns):
        raise ImportRefused('The column names in the first row must be filled and different from each other.')
    body = [r + [None] * (len(columns) - len(r)) if len(r) < len(columns) else r[:len(columns)] for r in rows[1:]]
    if len(body) > MAX_ROWS:
        raise ImportRefused('The file has more than %d rows. Split it.' % MAX_ROWS)
    return {'columns': columns, 'rows': body, 'sheets': sheets}


def _squash(name: str) -> str:
    return re.sub(r'[^a-z0-9]', '', name.lower())


def suggest_mapping(file_columns: list, table_columns: list) -> dict[str, str | None]:
    """``{table column: file column or None}``: the same name, then the same name ignoring case, spaces and punctuation. A proposal the person edits."""
    exact = {c: c for c in file_columns}
    loose = {}
    for c in file_columns:
        loose.setdefault(_squash(c), c)
    out = {}
    for column in table_columns:
        name = column['name']
        out[name] = exact.get(name) or next((c for c in file_columns if c.lower() == name.lower()), None) or loose.get(_squash(name))
    return out


_FAMILIES = (('boolean', r'bool(ean)?|bit\(1\)|tinyint\(1\)'), ('integer', r'(tiny|small|medium|big)?int(eger)?\d*(\(\d+\))?(\s+unsigned)?|serial\d*|int128|int\d'),
             ('decimal', r'(numeric|decimal|dec|number)(\(.*\))?|float\d*|double( precision)?|real|money|smallmoney'),
             ('timestamp', r'timestamp.*|datetime.*|smalldatetime'), ('date', r'date'), ('time', r'time.*'))
_LENGTH = re.compile(r'(?:var)?char(?:acter)?(?: varying)?\s*\((\d+)\)', re.I)


def family(native: str) -> tuple[str, int | None]:
    """The conversion a column's type takes: ``(family, length)``. Types that are not text or one of the above (binary, JSON, arrays, spatial) are ``other``."""
    kind = (native or '').strip().lower()
    for name, pattern in _FAMILIES:
        if re.fullmatch(pattern, kind):
            return name, None
    if re.search(r'char|text|string|clob|name|uuid|enum|set\b|json', kind) and not re.search(r'binary|blob|bytea', kind):
        found = _LENGTH.search(kind)
        return ('text', int(found.group(1)) if found else None)
    return 'other', None


_TRUE, _FALSE = {'true', 't', 'yes', 'y', '1', 'on'}, {'false', 'f', 'no', 'n', '0', 'off'}
_DATE_FORMATS = ('%Y-%m-%d', '%Y/%m/%d', '%d.%m.%Y', '%m/%d/%Y')


def convert(value: Any, native: str, nullable: bool, empty_text_null: bool = False) -> tuple[Any, str | None]:
    """``(converted value, None)`` or ``(None, reason)``. The reason names the problem and not the value."""
    kind, length = family(native)
    if kind == 'other':
        return None, 'This column holds binary or structured data that a file import does not write.'
    text = value if isinstance(value, str) else value
    empty = value is None or (isinstance(value, str) and value.strip() == '' and (kind != 'text' or empty_text_null))
    if empty:
        return (None, None) if nullable else (None, 'The column does not accept an empty value.')
    if kind == 'text':
        out = value if isinstance(value, str) else json.dumps(value) if isinstance(value, (dict, list)) else str(value)
        if length is not None and len(out) > length:
            return None, 'The text is longer than the column holds (%d characters).' % length
        return out, None
    if isinstance(value, (dict, list)):
        return None, 'A structured value cannot go in this column.'
    raw = str(value).strip()
    if kind == 'boolean':
        low = raw.lower()
        return (True, None) if low in _TRUE else (False, None) if low in _FALSE else (None, 'Not a yes or no value.')
    if kind == 'integer':
        try:
            number = Decimal(raw)
        except InvalidOperation:
            return None, 'Not a whole number.'
        if number != number.to_integral_value() or not number.is_finite():
            return None, 'Not a whole number.'
        return int(number), None
    if kind == 'decimal':
        try:
            number = Decimal(raw)
        except InvalidOperation:
            return None, 'Not a number.'
        return (number, None) if number.is_finite() else (None, 'Not a number.')
    if kind in ('date', 'timestamp'):
        for pattern in _DATE_FORMATS if kind == 'date' else ():
            try:
                return dt.datetime.strptime(raw, pattern).date().isoformat(), None
            except ValueError:
                continue
        try:
            stamp = dt.datetime.fromisoformat(raw.replace('Z', '+00:00'))
        except ValueError:
            return None, 'Not a date%s in the form 2026-12-31%s.' % ('' if kind == 'date' else ' and time', '' if kind == 'date' else ' 23:59:59')
        return (stamp.date().isoformat() if kind == 'date' else stamp.isoformat(sep=' ')), None
    try:
        return dt.time.fromisoformat(raw).isoformat(), None
    except ValueError:
        return None, 'Not a time in the form 23:59:59.'


def prepare(parsed: Mapping[str, Any], table_columns: list, mapping: Mapping[str, Any], empty_text_null: bool = False) -> dict[str, Any]:
    """Convert every row. ``{'columns': [target column], 'rows': [[value]], 'numbers': [file row number], 'rejected': [...], 'rejected_count', 'unmapped'}``."""
    names = {c['name']: c for c in table_columns}
    chosen = [(t, f) for t, f in mapping.items() if f]
    for target, source in chosen:
        if target not in names:
            raise ImportRefused('The table has no column %s.' % target)
        if source not in parsed['columns']:
            raise ImportRefused('The file has no column %s.' % source)
    if len({t for t, _ in chosen}) != len(chosen):
        raise ImportRefused('A table column was chosen twice.')
    if not chosen:
        raise ImportRefused('Map at least one column of the file to a column of the table.')
    index = {c: i for i, c in enumerate(parsed['columns'])}
    rows, numbers, rejected = [], [], []
    rejected_count = 0
    for position, raw in enumerate(parsed['rows'], start=2):                     # row 1 is the header, so the first data row is row 2 in the file
        out, bad = [], []
        for target, source in chosen:
            value, why = convert(raw[index[source]], names[target]['type'], names[target].get('nullable', True), empty_text_null)
            if why:
                bad.append({'row': position, 'column': target, 'source': source, 'reason': why})
            out.append(value)
        if bad:
            rejected_count += 1
            if len(rejected) < SHOWN:
                rejected.extend(bad[:3])
        else:
            rows.append(out)
            numbers.append(position)
    unmapped = [c['name'] for c in table_columns if c['name'] not in {t for t, _ in chosen} and not c.get('nullable', True)]
    return {'columns': [t for t, _ in chosen], 'rows': rows, 'numbers': numbers, 'rejected': rejected, 'rejected_count': rejected_count, 'unmapped': unmapped}


def insert(endpoint, table: str, columns: list, rows: list) -> int:
    """Insert the rows with bound values in chunks, on the open transaction. Returns the count written."""
    sql = 'INSERT INTO %s (%s) VALUES (%s)' % (endpoint.table(table), ', '.join(endpoint.name(c) for c in columns), endpoint.placeholders(len(columns)))
    cursor = endpoint.cursor()
    plain = type(endpoint.connection).__module__.startswith('sqlite3')                                   # sqlite3 binds no Decimal: its text is stored by the column's affinity
    try:
        for start in range(0, len(rows), CHUNK):
            chunk = rows[start:start + CHUNK]
            if plain:
                chunk = [[str(v) if isinstance(v, Decimal) else v for v in r] for r in chunk]
            cursor.executemany(sql, chunk)
    finally:
        endpoint.release(cursor)
    return len(rows)
