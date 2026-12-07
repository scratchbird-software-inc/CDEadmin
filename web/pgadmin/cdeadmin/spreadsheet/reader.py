##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Read the values of an XLSX or ODS workbook (see the package docstring for the safety rules)."""

from __future__ import annotations

import csv
import datetime
import io
import posixpath
import re
import zipfile
from typing import Any
from xml.etree import ElementTree as ET

MAX_ROWS = 100_000
MAX_COLUMNS = 500
MAX_SHEETS = 64
MAX_CELL = 32_000
MAX_ENTRIES = 400
MAX_PART_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
MAX_RATIO = 200
MAX_FILE = 32 * 1024 * 1024


class SpreadsheetError(ValueError):
    """The file cannot be read as a spreadsheet; the message is for a person and never quotes the file's content."""


def _open(data: bytes) -> zipfile.ZipFile:
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise SpreadsheetError('The file is empty.')
    if len(data) > MAX_FILE:
        raise SpreadsheetError('The file is larger than %d MB.' % (MAX_FILE // 2 ** 20))
    try:
        package = zipfile.ZipFile(io.BytesIO(bytes(data)))
    except zipfile.BadZipFile:
        raise SpreadsheetError('The file is not an XLSX or ODS spreadsheet (it is not a zip package).') from None
    infos = package.infolist()
    if len(infos) > MAX_ENTRIES:
        raise SpreadsheetError('The spreadsheet has too many parts.')
    total = 0
    for info in infos:
        total += info.file_size
        if info.file_size > MAX_PART_BYTES or total > MAX_TOTAL_BYTES or (info.compress_size and info.file_size / info.compress_size > MAX_RATIO and info.file_size > 1_000_000):
            raise SpreadsheetError('The spreadsheet expands to an unreasonable size and was not read.')
    return package


def _part(package: zipfile.ZipFile, name: str, required: bool = True) -> ET.Element | None:
    try:
        raw = package.read(name)
    except KeyError:
        if required:
            raise SpreadsheetError('The spreadsheet is missing a required part (%s).' % name) from None
        return None
    head = raw[:4096].lower()
    if b'<!doctype' in head or b'<!entity' in head or b'<!entity' in raw.lower():
        raise SpreadsheetError('The spreadsheet contains a document type declaration and was refused.')
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        raise SpreadsheetError('A part of the spreadsheet is not well-formed (%s).' % name) from None


def _local(tag: str) -> str:
    return tag.rsplit('}', 1)[-1]


def _clip(text: str) -> str:
    return text[:MAX_CELL]


# -- XLSX ------------------------------------------------------------------------------------------------------------------------------------------------------------------
_BUILTIN_DATE = {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}
_BUILTIN_DATE_ONLY = {14, 15, 16, 17}
_EPOCH_1900 = datetime.datetime(1899, 12, 30)
_EPOCH_1904 = datetime.datetime(1904, 1, 1)
_COLUMN = re.compile(r'^([A-Z]{1,3})(\d+)$')


def _column_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _is_date_format(code: str) -> bool:
    code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', '', code.lower()).split(';')[0]
    return bool(re.search(r'[ymdhs]', code)) and not re.search(r'[#0?]', code)


def _style_dates(package) -> list[tuple[bool, bool]]:
    """For each cell format index: (is a date or time, is date only)."""
    root = _part(package, 'xl/styles.xml', required=False)
    if root is None:
        return []
    custom: dict[int, str] = {}
    for node in root.iter():
        if _local(node.tag) == 'numFmt':
            try:
                custom[int(node.get('numFmtId'))] = node.get('formatCode') or ''
            except (TypeError, ValueError):
                pass
    out = []
    for node in root.iter():
        if _local(node.tag) == 'cellXfs':
            for xf in node:
                if _local(xf.tag) != 'xf':
                    continue
                try:
                    fid = int(xf.get('numFmtId') or 0)
                except ValueError:
                    fid = 0
                if fid in _BUILTIN_DATE:
                    out.append((True, fid in _BUILTIN_DATE_ONLY or fid in (14, 15, 16, 17)))
                elif fid in custom and _is_date_format(custom[fid]):
                    code = re.sub(r'"[^"]*"|\[[^\]]*\]', '', custom[fid].lower())
                    out.append((True, not re.search(r'[hs]|am/pm|:', code)))
                else:
                    out.append((False, False))
            break
    return out


def _serial_to_text(value: float, date_only: bool, epoch) -> str:
    try:
        moment = epoch + datetime.timedelta(days=value)
    except OverflowError:
        return str(value)
    if 0 <= value < 1 and not date_only:                          # a time of day on its own
        return moment.time().replace(microsecond=0).isoformat()
    if date_only or (value == int(value) and moment.time() == datetime.time(0, 0)):
        return moment.date().isoformat()
    return moment.replace(microsecond=0).isoformat(sep=' ')


def _number_text(raw: str) -> str:
    try:
        number = float(raw)
    except ValueError:
        return raw
    if number == int(number) and abs(number) < 1e15:
        return str(int(number))
    return repr(number)


def _read_xlsx(package) -> dict[str, Any]:
    book = _part(package, 'xl/workbook.xml')
    rels = _part(package, 'xl/_rels/workbook.xml.rels')
    targets = {r.get('Id'): r.get('Target') for r in rels if _local(r.tag) == 'Relationship'}
    epoch = _EPOCH_1904 if any(_local(n.tag) == 'workbookPr' and n.get('date1904') in ('1', 'true') for n in book.iter()) else _EPOCH_1900
    strings: list[str] = []
    shared = _part(package, 'xl/sharedStrings.xml', required=False)
    if shared is not None:
        for si in shared:
            if _local(si.tag) == 'si':
                strings.append(_clip(''.join(t.text or '' for t in si.iter() if _local(t.tag) == 't')))
    styles = _style_dates(package)
    sheets, formulas = [], 0
    for node in book.iter():
        if _local(node.tag) != 'sheet':
            continue
        if len(sheets) >= MAX_SHEETS:
            raise SpreadsheetError('The workbook has more than %d sheets.' % MAX_SHEETS)
        rid = next((v for k, v in node.attrib.items() if k.endswith('}id')), None)
        target = targets.get(rid) or ''
        path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/' + target)
        if not path.startswith('xl/') or path.startswith('..'):
            raise SpreadsheetError('A sheet points outside the workbook and was refused.')
        root = _part(package, path)
        rows: list[list[str]] = []
        hidden = node.get('state') in ('hidden', 'veryHidden')
        for row in root.iter():
            if _local(row.tag) != 'row':
                continue
            try:
                r_index = int(row.get('r')) - 1
            except (TypeError, ValueError):
                r_index = len(rows)
            if r_index >= MAX_ROWS:
                raise SpreadsheetError('A sheet has more than %d rows.' % MAX_ROWS)
            while len(rows) < r_index:
                rows.append([])
            cells: list[str] = []
            col = 0
            for c in row:
                if _local(c.tag) != 'c':
                    continue
                m = _COLUMN.match(c.get('r') or '')
                if m:
                    col = _column_index(m.group(1))
                if col >= MAX_COLUMNS:
                    raise SpreadsheetError('A sheet has more than %d columns.' % MAX_COLUMNS)
                while len(cells) < col:
                    cells.append('')
                kind = c.get('t') or 'n'
                v = next((x for x in c if _local(x.tag) == 'v'), None)
                if any(_local(x.tag) == 'f' for x in c):
                    formulas += 1
                text = ''
                if kind == 'inlineStr':
                    text = _clip(''.join(t.text or '' for t in c.iter() if _local(t.tag) == 't'))
                elif v is not None and v.text is not None:
                    raw = v.text
                    if kind == 's':
                        try:
                            text = strings[int(raw)]
                        except (ValueError, IndexError):
                            text = ''
                    elif kind == 'b':
                        text = 'TRUE' if raw.strip() in ('1', 'true') else 'FALSE'
                    elif kind in ('str', 'e'):
                        text = _clip(raw)
                    elif kind == 'd':
                        text = raw[:10] if re.fullmatch(r'\d{4}-\d{2}-\d{2}.*', raw) else raw
                    else:
                        try:
                            style = int(c.get('s') or 0)
                        except ValueError:
                            style = 0
                        is_date, date_only = styles[style] if style < len(styles) else (False, False)
                        text = _serial_to_text(float(raw), date_only, epoch) if is_date and _is_float(raw) else _number_text(raw)
                cells.append(text)
                col += 1
            rows.append(cells)
        sheets.append({'name': node.get('name') or 'Sheet', 'hidden': hidden, 'rows': _trim(rows)})
    return {'format': 'xlsx', 'sheets': sheets, 'formulas': formulas}


def _is_float(raw: str) -> bool:
    try:
        float(raw)
        return True
    except ValueError:
        return False


def _trim(rows: list[list[str]]) -> list[list[str]]:
    while rows and not any(cell != '' for cell in rows[-1]):
        rows.pop()
    width = max((len(r) for r in rows), default=0)
    while width and not any(len(r) >= width and r[width - 1] != '' for r in rows):
        width -= 1
    return [r[:width] + [''] * (width - len(r[:width])) for r in rows]


# -- ODS -------------------------------------------------------------------------------------------------------------------------------------------------------------------
def _read_ods(package) -> dict[str, Any]:
    try:
        mimetype = package.read('mimetype').decode('ascii', 'ignore').strip()
    except KeyError:
        mimetype = ''
    if mimetype and mimetype != 'application/vnd.oasis.opendocument.spreadsheet':
        raise SpreadsheetError('The file is an OpenDocument file but not a spreadsheet.')
    root = _part(package, 'content.xml')
    sheets, formulas = [], 0
    for table in root.iter():
        if _local(table.tag) != 'table' or not any(k.endswith('}name') for k in table.attrib):
            continue
        if len(sheets) >= MAX_SHEETS:
            raise SpreadsheetError('The workbook has more than %d sheets.' % MAX_SHEETS)
        name = next((v for k, v in table.attrib.items() if k.endswith('}name')), 'Sheet')
        hidden = any(k.endswith('}display') and v == 'false' for k, v in table.attrib.items())
        rows: list[list[str]] = []
        for row in table:
            if _local(row.tag) not in ('table-row',):
                continue
            repeat = _int(row, 'number-rows-repeated', 1)
            cells: list[str] = []
            for c in row:
                if _local(c.tag) not in ('table-cell', 'covered-table-cell'):
                    continue
                times = _int(c, 'number-columns-repeated', 1)
                text, is_formula = _ods_cell(c)
                formulas += 1 if is_formula else 0
                if text == '' and len(cells) + times > MAX_COLUMNS:                        # trailing empty repeats are padding, not data
                    times = max(0, MAX_COLUMNS - len(cells))
                if len(cells) + times > MAX_COLUMNS:
                    raise SpreadsheetError('A sheet has more than %d columns.' % MAX_COLUMNS)
                cells.extend([text] * times)
            while cells and cells[-1] == '':
                cells.pop()
            if not cells:
                repeat = min(repeat, 1)
            if len(rows) + repeat > MAX_ROWS and cells:
                raise SpreadsheetError('A sheet has more than %d rows.' % MAX_ROWS)
            if cells:
                rows.extend([list(cells) for _ in range(repeat)])
            else:
                rows.append([])
        sheets.append({'name': name, 'hidden': hidden, 'rows': _trim(rows)})
    return {'format': 'ods', 'sheets': sheets, 'formulas': formulas}


def _int(node, local: str, default: int) -> int:
    for k, v in node.attrib.items():
        if k.endswith('}' + local):
            try:
                return max(1, int(v))
            except ValueError:
                return default
    return default


def _ods_cell(c) -> tuple[str, bool]:
    attrs = {k.rsplit('}', 1)[-1]: v for k, v in c.attrib.items()}
    is_formula = 'formula' in attrs
    kind = attrs.get('value-type')
    if kind in ('float', 'percentage', 'currency'):
        return _number_text(attrs.get('value', '')), is_formula
    if kind == 'date':
        v = attrs.get('date-value', '')
        return (v[:10] if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v[:10]) and 'T' not in v else v.replace('T', ' ')[:19]), is_formula
    if kind == 'time':
        return attrs.get('time-value', ''), is_formula
    if kind == 'boolean':
        return 'TRUE' if attrs.get('boolean-value') == 'true' else 'FALSE', is_formula
    paragraphs = []
    for p in c:
        if _local(p.tag) == 'p':
            paragraphs.append(''.join(p.itertext()))
    return _clip('\n'.join(paragraphs)), is_formula


def read_workbook(data: bytes) -> dict[str, Any]:
    """``{'format', 'sheets': [{'name', 'hidden', 'rows': [[text]]}], 'formulas'}``: every cell as text (dates as ISO, numbers without a spurious ``.0``), the stored value of a
    formula and never its evaluation. Raises ``SpreadsheetError`` for anything it will not read."""
    package = _open(data)
    names = set(package.namelist())
    if 'xl/workbook.xml' in names:
        return _read_xlsx(package)
    if 'content.xml' in names:
        return _read_ods(package)
    raise SpreadsheetError('The file is not an XLSX or ODS spreadsheet.')


_FORMULA_START = ('=', '+', '-', '@', '\t', '\r')


def sheet_to_csv(rows: list[list[str]]) -> str:
    """The sheet as CSV text for the existing CSV importers. Text a spreadsheet would run as a formula is written with a leading apostrophe, which those importers remove again;
    a number that merely starts with a minus sign is left alone."""
    out = io.StringIO(newline='')
    writer = csv.writer(out, lineterminator='\n')
    for row in rows:
        writer.writerow([("'" + c) if c.startswith(_FORMULA_START) and not re.fullmatch(r'-?\d+(\.\d+)?([eE][-+]?\d+)?', c) else c for c in row])
    return out.getvalue()
