"""Reading and writing spreadsheets (XLSX and ODS) with our own code: values only, bounded, formula-safe."""
import io
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.spreadsheet import SpreadsheetError, read_workbook, sheet_to_csv, write_ods  # noqa: E402


def zipped(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, text in files.items():
            z.writestr(name, text)
    return out.getvalue()


NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'


def xlsx(sheet_xml, strings=(), styles='', workbook_extra='', sheet_name='Data'):
    sst = '<sst %s>%s</sst>' % (NS, ''.join('<si><t>%s</t></si>' % s for s in strings))
    return zipped({
        'xl/workbook.xml': '<workbook %s><workbookPr%s/><sheets><sheet name="%s" sheetId="1" r:id="rId1"/></sheets></workbook>' % (NS, workbook_extra, sheet_name),
        'xl/_rels/workbook.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>',
        'xl/worksheets/sheet1.xml': '<worksheet %s><sheetData>%s</sheetData></worksheet>' % (NS, sheet_xml), 'xl/sharedStrings.xml': sst,
        **({'xl/styles.xml': styles} if styles else {})})


STYLES = ('<styleSheet %s><numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm"/></numFmts>'
          '<cellXfs count="4"><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/><xf numFmtId="2"/></cellXfs></styleSheet>') % NS


def test_an_xlsx_is_read_as_text_with_shared_and_inline_strings_numbers_booleans_dates_and_formula_values_only():
    sheet = ('<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c><c r="D1" t="s"><v>3</v></c><c r="E1" t="s"><v>4</v></c></row>'
             '<row r="2"><c r="A2" t="inlineStr"><is><t>Ann</t></is></c><c r="B2"><v>42</v></c><c r="C2" s="1"><v>46000</v></c><c r="D2" t="b"><v>1</v></c><c r="E2"><f>B2*2</f><v>84</v></c></row>'
             '<row r="4"><c r="A4"><v>3.5</v></c><c r="C4" s="2"><v>46000.5</v></c><c r="D4" s="3"><v>0.25</v></c></row>')
    book = read_workbook(xlsx(sheet, ['Name', 'Qty', 'When', 'Ok', 'Total'], STYLES))
    assert book['format'] == 'xlsx' and book['formulas'] == 1 and len(book['sheets']) == 1
    rows = book['sheets'][0]['rows']
    assert rows[0] == ['Name', 'Qty', 'When', 'Ok', 'Total']
    assert rows[1] == ['Ann', '42', '2025-12-09', 'TRUE', '84']
    assert rows[2] == ['', '', '', '', ''] and rows[3] == ['3.5', '', '2025-12-09 12:00:00', '0.25', '']


def test_the_1904_date_system_and_a_time_of_day_are_honoured():
    sheet = '<row r="1"><c r="A1" s="1"><v>1</v></c><c r="B1" s="2"><v>0.5</v></c></row>'
    styles = ('<styleSheet %s><cellXfs count="3"><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="20"/></cellXfs></styleSheet>') % NS
    book = read_workbook(xlsx(sheet, styles=styles, workbook_extra=' date1904="1"'))
    assert book['sheets'][0]['rows'] == [['1904-01-02', '12:00:00']]


def odf(rows_xml, name='Sheet1'):
    content = ('<office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
               'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet><table:table table:name="%s">%s</table:table>'
               '</office:spreadsheet></office:body></office:document-content>') % (name, rows_xml)
    return zipped({'mimetype': 'application/vnd.oasis.opendocument.spreadsheet', 'content.xml': content})


def test_an_ods_is_read_with_repeats_types_dates_and_the_stored_value_of_a_formula():
    rows = ('<table:table-row><table:table-cell office:value-type="string"><text:p>Name</text:p></table:table-cell><table:table-cell office:value-type="string"><text:p>Qty</text:p></table:table-cell>'
            '<table:table-cell office:value-type="string"><text:p>When</text:p></table:table-cell></table:table-row>'
            '<table:table-row table:number-rows-repeated="2"><table:table-cell office:value-type="string"><text:p>Bo</text:p><text:p>Line two</text:p></table:table-cell>'
            '<table:table-cell office:value-type="float" office:value="7" table:formula="of:=3+4"/><table:table-cell office:value-type="date" office:date-value="2026-03-04"/></table:table-row>'
            '<table:table-row table:number-rows-repeated="1048000"><table:table-cell table:number-columns-repeated="16000"/></table:table-row>')
    book = read_workbook(odf(rows))
    assert book['format'] == 'ods' and book['formulas'] == 1
    assert book['sheets'][0]['rows'] == [['Name', 'Qty', 'When'], ['Bo\nLine two', '7', '2026-03-04'], ['Bo\nLine two', '7', '2026-03-04']]       # the padding of empty rows is not data


def test_what_we_write_we_can_read_back_and_the_xlsx_writer_is_read_too():
    data = write_ods([('Hosts: core/data', ['Host', 'Note', 'N'], [['db-1', '=SUM(A1)', 5], ['db-2', 'plain', '4.5'], ['db-3', None, 'x']]), ('Hosts: core/data', ['A'], [['1']])])
    assert zipfile.ZipFile(io.BytesIO(data)).namelist()[0] == 'mimetype' and write_ods([('A', ['x'], [['1']])]) == write_ods([('A', ['x'], [['1']])])
    book = read_workbook(data)
    assert [s['name'] for s in book['sheets']] == ['Hosts_ core_data', 'Hosts_ core_data 2']
    assert book['sheets'][0]['rows'] == [['Host', 'Note', 'N'], ['db-1', "'=SUM(A1)", '5'], ['db-2', 'plain', '4.5'], ['db-3', '', 'x']]
    assert read_workbook(write_ods([]))['sheets'][0]['rows'] == [['Note'], ['No data.']]


def test_a_sheet_becomes_csv_with_formula_text_made_safe_and_negative_numbers_left_alone():
    text = sheet_to_csv([['a', 'b'], ['=1+1', '-5'], ['@x', 'say "hi", ok']])
    assert text.splitlines()[0] == 'a,b' and text.splitlines()[1] == "'=1+1,-5" and text.splitlines()[2].startswith("'@x,")


@pytest.mark.parametrize('data,message', [
    (b'', 'empty'), (b'not a zip', 'not a zip'), (zipped({'a.txt': 'x'}), 'not an XLSX or ODS'),
    (zipped({'xl/workbook.xml': '<workbook/>'}), 'missing a required part'),
    (zipped({'content.xml': '<!DOCTYPE x [<!ENTITY a "b">]><office/>', 'mimetype': 'application/vnd.oasis.opendocument.spreadsheet'}), 'document type'),
    (zipped({'content.xml': '<broken', 'mimetype': 'application/vnd.oasis.opendocument.spreadsheet'}), 'not well-formed'),
    (zipped({'content.xml': '<x/>', 'mimetype': 'application/vnd.oasis.opendocument.text'}), 'not a spreadsheet'),
])
def test_a_file_that_is_not_a_safe_spreadsheet_is_refused_with_a_plain_message(data, message):
    with pytest.raises(SpreadsheetError, match=message):
        read_workbook(data)


def test_limits_stop_a_huge_file_a_zip_bomb_and_a_sheet_that_points_outside_the_workbook():
    with pytest.raises(SpreadsheetError, match='larger than'):
        read_workbook(b'PK' + b'0' * (33 * 1024 * 1024))
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('xl/workbook.xml', '0' * (20 * 1024 * 1024))
    with pytest.raises(SpreadsheetError, match='unreasonable'):
        read_workbook(bomb.getvalue())
    wide = ''.join('<c r="%s1"><v>1</v></c>' % c for c in ['A', 'B']) + '<c r="XFD1"><v>1</v></c>'
    with pytest.raises(SpreadsheetError, match='more than 500 columns'):
        read_workbook(xlsx('<row r="1">%s</row>' % wide))
    with pytest.raises(SpreadsheetError, match='more than 100000 rows'):
        read_workbook(xlsx('<row r="100001"><c r="A100001"><v>1</v></c></row>'))
    escaped = zipped({'xl/workbook.xml': '<workbook %s><sheets><sheet name="x" sheetId="1" r:id="rId1"/></sheets></workbook>' % NS,
                      'xl/_rels/workbook.xml.rels': '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="../../etc/passwd" Type="x"/></Relationships>'})
    with pytest.raises(SpreadsheetError, match='outside the workbook'):
        read_workbook(escaped)


def test_the_workbooks_our_own_xlsx_writer_makes_are_read_back():
    sys.path.insert(0, str(ROOT / 'tools/tests'))
    from test_report_writers_paginated import META
    from pgadmin.cdeadmin.report_engine import write_xlsx
    from pgadmin.cdeadmin.report_engine.document import Document, Table
    book = read_workbook(write_xlsx(Document(META, (Table(['Host', 'N'], [('db-1', '5'), ('db-2', '-3'), ('=bad', '4.5')], caption='Hosts'),))))
    assert book['sheets'][0]['name'] == 'Hosts' and book['sheets'][0]['rows'] == [['Host', 'N'], ['db-1', '5'], ['db-2', '-3'], ["'=bad", '4.5']]
