##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""A sheet of an XLSX or ODS workbook as an imported data set of a template (docs/REPORTING.md RP-TPL-05).

The first non-empty row names the columns; every other row is data, as the text the sheet shows (a formula's stored value is read, never evaluated; see
``spreadsheet/reader.py``). The data is **frozen at the time of the import**: the file is not kept and is never read again, and the template says when and from which
file and sheet it came. A sheet that is too large is refused, never cut short, so a report never presents part of a table as the whole.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from pgadmin.cdeadmin.spreadsheet import SpreadsheetError, read_workbook

from .model import MAX_IMPORT_COLUMNS, MAX_IMPORT_ROWS

MAX_BYTES = 8 * 1024 * 1024
_SPACE = re.compile(r'\s+')


class WorkbookRefused(ValueError):
    """The workbook cannot be imported; the message says why and is safe to show."""


def _cell(value: Any) -> str:
    text = _SPACE.sub(' ', '' if value is None else str(value)).strip()
    return text if len(text) <= 400 else text[:399] + '…'


def _key(sheet_name: str, taken) -> str:
    base = re.sub(r'[^a-z0-9]+', '_', sheet_name.lower()).strip('_') or 'sheet'
    base = ('s_' + base if not base[0].isalpha() else base)[:36]
    name, n = base, 2
    while name in taken:
        name, n = '%s_%d' % (base, n), n + 1
    return name


def import_sheet(data: bytes, filename: str, sheet: str | None = None, taken=(), now: datetime | None = None) -> dict[str, Any]:
    """``{sheets: [{name, rows, hidden}], name, imported: {columns, rows, file, sheet, imported_at}}`` for the chosen sheet (the first visible one that has rows by default)."""
    if len(data) > MAX_BYTES:
        raise WorkbookRefused('The file is over %d MiB.' % (MAX_BYTES // 1048576))
    try:
        book = read_workbook(data)
    except SpreadsheetError as error:
        raise WorkbookRefused(str(error)) from None
    sheets = book['sheets']
    chosen = (next((s for s in sheets if s['name'] == sheet), None) if sheet
              else next((s for s in sheets if not s['hidden'] and any(any(c for c in r) for r in s['rows'])), None))
    if chosen is None:
        raise WorkbookRefused('The workbook has no sheet of that name.' if sheet else 'The workbook has no sheet with data.')
    rows = [[_cell(c) for c in row] for row in chosen['rows']]
    while rows and not any(rows[-1]):
        rows.pop()
    start = next((i for i, r in enumerate(rows) if any(r)), None)
    if start is None:
        raise WorkbookRefused('That sheet is empty.')
    header, body = rows[start], rows[start + 1:]
    width = len(header)
    while width and not header[width - 1]:
        width -= 1
    if not width:
        raise WorkbookRefused('The first row of the sheet names no column.')
    if width > MAX_IMPORT_COLUMNS:
        raise WorkbookRefused('The sheet has %d columns; a table holds at most %d.' % (width, MAX_IMPORT_COLUMNS))
    if len(body) > MAX_IMPORT_ROWS:
        raise WorkbookRefused('The sheet has %d rows; a table holds at most %d. Import a smaller range or read the data from an Analytics display.' % (len(body), MAX_IMPORT_ROWS))
    columns, seen = [], set()
    for i, name in enumerate(header[:width]):
        name = (name or 'Column %d' % (i + 1))[:80]
        unique, n = name, 2
        while unique.casefold() in seen:
            unique, n = '%s (%d)' % (name[:74], n), n + 1
        seen.add(unique.casefold())
        columns.append(unique)
    return {'sheets': [{'name': s['name'], 'rows': len(s['rows']), 'hidden': bool(s['hidden'])} for s in sheets], 'name': _key(chosen['name'], set(taken)),
            'formulas': book.get('formulas'),
            'imported': {'columns': columns, 'rows': [(r + [''] * width)[:width] for r in body], 'file': re.sub(r'[\\/]+', '/', str(filename or ''))[-120:].split('/')[-1],
                         'sheet': chosen['name'][:80], 'imported_at': (now or datetime.now(timezone.utc)).strftime('%Y-%m-%dT%H:%M:%SZ')}}
