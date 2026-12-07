##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Write tables as an OpenDocument spreadsheet (ODS), our own zipped XML: one sheet per table, a header row, numbers as numbers, everything else as text.

Text a spreadsheet would run as a formula is written with a leading apostrophe (the same rule as the XLSX and CSV writers); control characters XML cannot hold are removed.
The file is deterministic (fixed timestamps) so the same table gives the same bytes.
"""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape, quoteattr

_NUMBER = re.compile(r'^-?\d{1,15}(\.\d{1,12})?$')
_BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')
_FORMULA = ('=', '+', '-', '@')
_SHEET_BAD = re.compile(r'[\\/*?:\[\]\']')
_STAMP = (2026, 1, 1, 0, 0, 0)


def _text(value) -> str:
    text = _BAD.sub('', str(value))
    return "'" + text if text.startswith(_FORMULA) and not _NUMBER.match(text) else text


def _cell(value, header=False) -> str:
    if value is None:
        return '<table:table-cell/>'
    if not header and isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) < 1e15 and value == value:
        return '<table:table-cell office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (value, value)
    text = str(value)
    if not header and _NUMBER.match(text):
        return '<table:table-cell office:value-type="float" office:value="%s"><text:p>%s</text:p></table:table-cell>' % (text, text)
    return '<table:table-cell office:value-type="string"><text:p>%s</text:p></table:table-cell>' % escape(_text(value)[:32000])


def write_ods(tables) -> bytes:
    """``tables`` is ``[(name, columns, rows)]``; at least one is written."""
    tables = list(tables) or [('Sheet1', ['Note'], [['No data.']])]
    used, sheets = set(), []
    for i, (name, columns, rows) in enumerate(tables, 1):
        base = _SHEET_BAD.sub('_', str(name))[:28].strip() or 'Sheet%d' % i
        candidate, n = base, 1
        while candidate.casefold() in used:
            n += 1
            candidate = '%s %d' % (base[:25], n)
        used.add(candidate.casefold())
        body = ['<table:table-row>%s</table:table-row>' % ''.join(_cell(c, header=True) for c in columns)]
        for row in rows:
            body.append('<table:table-row>%s</table:table-row>' % ''.join(_cell(v) for v in row))
        sheets.append('<table:table table:name=%s>%s</table:table>' % (quoteattr(candidate), ''.join(body)))
    content = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
               'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" office:version="1.2">'
               '<office:body><office:spreadsheet>%s</office:spreadsheet></office:body></office:document-content>' % ''.join(sheets))
    manifest = ('<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                '<manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.spreadsheet"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as package:
        package.writestr(zipfile.ZipInfo('mimetype', _STAMP), 'application/vnd.oasis.opendocument.spreadsheet', zipfile.ZIP_STORED)          # first, stored, as the standard requires
        package.writestr(zipfile.ZipInfo('META-INF/manifest.xml', _STAMP), manifest, zipfile.ZIP_DEFLATED)
        package.writestr(zipfile.ZipInfo('content.xml', _STAMP), content, zipfile.ZIP_DEFLATED)
    return output.getvalue()
