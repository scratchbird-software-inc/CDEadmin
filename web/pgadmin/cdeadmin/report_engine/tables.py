##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The numbers of a report's tables as spreadsheet data (docs/REPORTING.md RP-D2: XLSX and CSV): every table of the document, in order, as a sheet of a workbook or
a CSV file in a zip. A sensitive table is left out unless the sender included it. Text that a spreadsheet would run as a formula (starting with = + - @) is written
with a leading apostrophe, as the result export does; a cell that is a plain number is written as a number. Sheet and file names are made safe and unique.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from xml.sax.saxutils import escape

from . import _common as c
from .document import Document, Heading, Table

_BAD_XML = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')
_NUMBER = re.compile(r'^-?\d{1,15}(\.\d{1,12})?$')
_FORMULA = ('=', '+', '-', '@')
_SHEET_BAD = re.compile(r'[\\/*?:\[\]]')


def extract_tables(document, include_sensitive=False) -> list[tuple[str, tuple, list]]:
    """``[(name, columns, rows)]``: each table named by its caption, else by the heading before it, else ``Table n``; names are unique."""
    if not isinstance(document, Document):
        raise TypeError('extract_tables takes a Document')
    out, used, heading = [], set(), ''
    for block in document.blocks:
        if isinstance(block, Heading) and not c.omitted(block, include_sensitive):
            heading = block.text
        elif isinstance(block, Table) and not c.omitted(block, include_sensitive):
            base = (block.caption or heading or 'Table %d' % (len(out) + 1)).strip()
            name = _SHEET_BAD.sub('_', base)[:28].strip("' ") or 'Table'
            candidate, n = name, 1
            while candidate.casefold() in used:
                n += 1
                candidate = '%s %d' % (name[:25], n)
            used.add(candidate.casefold())
            out.append((candidate, tuple(block.columns), [tuple(r) for r in block.rows]))
    return out


def _safe(text) -> str:
    text = str(text)
    return "'" + text if text.startswith(_FORMULA) and not _NUMBER.match(text) else text


def write_csv_zip(document, include_sensitive=False) -> bytes:
    """One CSV file per table in a zip (UTF-8 with a byte order mark so a spreadsheet reads it as UTF-8)."""
    tables = extract_tables(document, include_sensitive)
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as package:
        for i, (name, columns, rows) in enumerate(tables, 1):
            buffer = io.StringIO()
            writer = csv.writer(buffer, lineterminator='\r\n')
            writer.writerow([_safe(h) for h in columns])
            for row in rows:
                writer.writerow([_safe(v) for v in row])
            package.writestr(zipfile.ZipInfo('%02d-%s.csv' % (i, name.replace(' ', '_')), (2026, 1, 1, 0, 0, 0)), ('﻿' + buffer.getvalue()).encode('utf-8'),
                             zipfile.ZIP_DEFLATED)
    return output.getvalue()


def _col(index: int) -> str:
    value = ''
    while index:
        index, remainder = divmod(index - 1, 26)
        value = chr(65 + remainder) + value
    return value


def write_xlsx(document, include_sensitive=False) -> bytes:
    """A workbook with one sheet per table (at least one sheet: an empty note when the document has no table)."""
    tables = extract_tables(document, include_sensitive) or [('Report', ('Note',), [('This report has no tables.',)])]
    sheets, names = [], []
    for name, columns, rows in tables:
        body = []
        for r, row in enumerate([columns] + list(rows), 1):
            cells = []
            for k, raw in enumerate(row[:16384], 1):
                ref = '%s%d' % (_col(k), r)
                text = str(raw)
                if r > 1 and _NUMBER.match(text):
                    cells.append('<c r="%s" t="n"><v>%s</v></c>' % (ref, text))
                else:
                    cells.append('<c r="%s" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, escape(_BAD_XML.sub('', _safe(text))[:32767])))
            body.append('<row r="%d">%s</row>' % (r, ''.join(cells)))
        sheets.append('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                      '<sheetData>%s</sheetData></worksheet>' % ''.join(body))
        names.append(name)
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>%s</Types>') % ''.join(
        '<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % i
        for i in range(1, len(sheets) + 1))
    workbook = ('<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>%s</sheets></workbook>') % ''.join(
        '<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(n, {'"': '&quot;'}), i, i) for i, n in enumerate(names, 1))
    book_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>') % ''.join(
        '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i, i)
        for i in range(1, len(sheets) + 1))
    root_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as package:
        files = [('[Content_Types].xml', types), ('_rels/.rels', root_rels), ('xl/workbook.xml', workbook), ('xl/_rels/workbook.xml.rels', book_rels)]
        files += [('xl/worksheets/sheet%d.xml' % i, s) for i, s in enumerate(sheets, 1)]
        for name, text in files:
            package.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text.encode('utf-8'), zipfile.ZIP_DEFLATED)
    return output.getvalue()
