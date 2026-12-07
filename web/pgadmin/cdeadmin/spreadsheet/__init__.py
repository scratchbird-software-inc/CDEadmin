##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Reading and writing spreadsheets without a third-party library (decision of 6 December 2026: our own small zipped-XML code, as for DOCX and ODT).

``read_workbook`` reads XLSX and ODS **values only**: a formula is never evaluated, only the value the file last stored is read (and counted, so a person is told). A file is
untrusted: the zip is bounded (entries, expanded size, compression ratio), only the named parts are opened, an XML part with a DOCTYPE or an entity is refused, and rows,
columns and cell size are capped. ``write_ods`` writes tables as an OpenDocument spreadsheet (the XLSX writer is ``results.renderers.export_xlsx``).
"""

from .ods import write_ods
from .reader import MAX_COLUMNS, MAX_ROWS, SpreadsheetError, read_workbook, sheet_to_csv

__all__ = ('MAX_COLUMNS', 'MAX_ROWS', 'SpreadsheetError', 'read_workbook', 'sheet_to_csv', 'write_ods')
