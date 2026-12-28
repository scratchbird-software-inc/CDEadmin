##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Excel export of an asset type (docs/PROJECT_MANAGER.md PM-AST-05), written with openpyxl (MIT; owner decision 2026-12-28).

One sheet per asset type with typed cells: dates are dates, numbers are numbers, text stays text and is never a formula (a value that starts like one is written as
text with a leading apostrophe, as the CSV export does, so re-importing it changes nothing). The header is bold and frozen with a filter; a choice field offers its
choices as a drop-down; the status column is coloured for expired and due-soon assets. A workbook is read back by ``pgadmin.cdeadmin.spreadsheet`` (the same reader the
import uses), so exporting and re-importing the same file changes nothing.
"""

from __future__ import annotations

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .asset_csv import ID_COLUMN, NAME_COLUMN, STATUS_COLUMN, _safe

MAX_SHEET_NAME = 31
_BAD_SHEET_CHARS = '[]:*?/\\'
_STATUS_FILL = {'expired': 'F8D7DA', 'due_soon': 'FFF3CD'}
PAGE = 1000


def _sheet_name(name: str) -> str:
    cleaned = ''.join('_' if c in _BAD_SHEET_CHARS else c for c in str(name or 'Assets')).strip("' ") or 'Assets'
    return cleaned[:MAX_SHEET_NAME]


def export_xlsx(registry, type_id: str, *, include_deleted: bool = False) -> bytes:
    atype = registry.get_type(type_id)
    fields = atype['fields']
    book = Workbook()
    sheet = book.active
    sheet.title = _sheet_name(atype['name'])
    header = [ID_COLUMN, NAME_COLUMN, *[field['label'] for field in fields], STATUS_COLUMN]
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill('solid', fgColor='E8EEF4')
    status_column = len(header)
    offset, row_number = 0, 1
    while True:
        page = registry.list_assets(type_id, limit=PAGE, offset=offset, include_deleted=include_deleted)
        for asset in page['assets']:
            row_number += 1
            cells = [asset['id'], _safe(asset['name'])]
            for field in fields:
                value = asset['values'].get(field['key'])
                if value is None or value == '':
                    cells.append(None)
                elif field['type'] == 'date':
                    try:
                        cells.append(date.fromisoformat(str(value)[:10]))
                    except ValueError:
                        cells.append(_safe(str(value)))
                elif field['type'] == 'number' and isinstance(value, (int, float)) and not isinstance(value, bool):
                    cells.append(value)
                else:
                    cells.append(_safe(str(value)))
            cells.append(asset['status']['label'])
            sheet.append(cells)
            for index, field in enumerate(fields, 3):
                cell = sheet.cell(row=row_number, column=index)
                if field['type'] == 'date' and isinstance(cell.value, date):
                    cell.number_format = 'yyyy-mm-dd'
                elif isinstance(cell.value, str):
                    cell.data_type = 's'                                 # text, never a formula
            for cell in (sheet.cell(row=row_number, column=1), sheet.cell(row=row_number, column=2)):
                if isinstance(cell.value, str):
                    cell.data_type = 's'
            fill = _STATUS_FILL.get(asset['status']['state'])
            if fill:
                sheet.cell(row=row_number, column=status_column).fill = PatternFill('solid', fgColor=fill)
        offset += PAGE
        if offset >= page['total']:
            break
    sheet.freeze_panes = 'C2'
    sheet.auto_filter.ref = 'A1:%s%d' % (get_column_letter(status_column), max(row_number, 1))
    last = max(row_number, 2)
    for index, field in enumerate(fields, 3):
        if field['type'] == 'choice' and field.get('choices'):
            formula = '"%s"' % ','.join(str(c).replace('"', '') for c in field['choices'])
            if len(formula) <= 255:                                      # Excel's limit for an inline list
                check = DataValidation(type='list', formula1=formula, allow_blank=True)
                sheet.add_data_validation(check)
                check.add('%s2:%s%d' % (get_column_letter(index), get_column_letter(index), last))
    for index, title in enumerate(header, 1):
        widest = max([len(str(title))] + [len(str(c.value)) for c in sheet[get_column_letter(index)][1:200] if c.value is not None])
        sheet.column_dimensions[get_column_letter(index)].width = min(max(widest + 2, 10), 60)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()
