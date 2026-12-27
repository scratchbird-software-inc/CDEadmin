"""The paginated writers (PDF, DOCX, ODT; docs/REPORTING.md RP-D2, RP-FMT): what they write, read back out of the files. PDF text is read with ``pdftotext``
(skipped when it is absent); DOCX and ODT are unzipped, every part parsed as XML and the text read back. They have not been opened in Word or LibreOffice here."""
import base64
import io
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / 'web') not in sys.path:
    sys.path.insert(0, str(ROOT / 'web'))

from pgadmin.cdeadmin.report_engine import (ChartUnavailable, Document, Gap, Heading, Image, Meta, PageBreak, Paragraph, Prompt, Run, SignOff, SignOffEntry,  # noqa: E402
                                            Table, TableOfContents, write_docx, write_odt, write_pdf)

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
T = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'


def png(width=40, height=20, colour=(200, 30, 30)):
    from PIL import Image as Pil
    buffer = io.BytesIO()
    Pil.new('RGB', (width, height), colour).save(buffer, 'PNG')
    return buffer.getvalue()


META = Meta('Estate <summary> & "notes"', 'Estate summary', 3, '2026-12-06 09:00 UTC', '2026-12-06 08:30 UTC', 'Dalton', 'Confidential')


def document(rows=3, sensitive=False):
    return Document(META, (
        Heading(1, 'Overview'), Paragraph([Run('Plain '), Run('bold', bold=True), Run(' and '), Run('italic', italic=True), Run(' with '),
                                          Run('a link', link='https://example.test/x'), Run(' and '), Run('unsafe', link='javascript:alert(1)')]),
        Paragraph('Control char \x07 removed and <b>escaped</b> & more'),
        Table(['Host', 'Uptime', 'Incidents'], [('db-%d' % i, '99.%d%%' % (i % 10), str(i)) for i in range(rows)], caption='Hosts', right_align=(1, 2)),
        Prompt('Who was affected?'), Prompt('Who?', 'Forty minutes.\nSecond line'), Gap('No access to this data'),
        Image(png(), 'image/png', 'A red bar', caption='Figure one'), ChartUnavailable('The display could not be read', 'Uptime by host'),
        TableOfContents(2), PageBreak(), Heading(2, 'Closing'), Paragraph('Secret text', sensitive=sensitive),
        SignOff([SignOffEntry('Ann', 'Head', 'approved', '2026-12-06T10:00:00Z', 3), SignOffEntry('Bo', 'Lead', 'pending')])))


TEMPLATE = {'style': {'sans': 'Arial, Helvetica', 'serif': 'Georgia', 'body_size': 11, 'heading_scale': 1.25, 'colour': '#1f2937', 'spacing': 'normal'},
            'header': {'left': [], 'centre': [{'field': 'meta:classification'}], 'right': []},
            'footer': {'left': [{'field': 'meta:title'}], 'centre': [], 'right': [{'text': 'Page '}, {'field': 'page'}, {'text': ' of '}, {'field': 'pages'}]}}


def pdf_text(data, layout=True):
    if not shutil.which('pdftotext'):
        pytest.skip('pdftotext is not installed')
    with tempfile.NamedTemporaryFile(suffix='.pdf') as f:
        f.write(data)
        f.flush()
        return subprocess.run(['pdftotext'] + (['-layout'] if layout else []) + [f.name, '-'], capture_output=True, text=True, check=True).stdout


def parts_of(data):
    package = zipfile.ZipFile(io.BytesIO(data))
    assert package.testzip() is None
    return package, {name: package.read(name) for name in package.namelist()}


def docx_text(data):
    package, files = parts_of(data)
    root = ET.fromstring(files['word/document.xml'])
    return '\n'.join(''.join(t.text or '' for t in p.iter(W + 't')) for p in root.iter(W + 'p'))


def odt_text(data):
    package, files = parts_of(data)
    root = ET.fromstring(files['content.xml'])
    return '\n'.join(''.join(p.itertext()) for p in root.iter() if p.tag in (T + 'p', T + 'h'))


# -- PDF ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_pdf_has_the_text_the_tables_the_notes_and_page_n_of_m_with_the_template_bands():
    data = write_pdf(document(rows=3), template=TEMPLATE)
    assert data.startswith(b'%PDF-') and b'/Outlines' in data
    text = pdf_text(data)
    for needle in ('Estate <summary> & "notes"', 'Overview', 'Plain bold and italic with a link', 'Hosts', 'db-2', '99.2%', 'To be written', 'Who was affected?',
                   'Forty minutes.', 'No access to this data', 'Figure one', 'Chart unavailable', 'The display could not be read', 'Closing', 'Approved', 'Waiting', 'Confidential',
                   'Page 1 of 2'):
        assert needle in text, needle
    assert 'Page 2 of 2' in text and 'javascript' not in text and '\x07' not in text           # a page break gives two pages; an unsafe link is only text, not a link


def test_pdf_repeats_the_table_header_on_each_page_and_numbers_every_page():
    text = pdf_text(write_pdf(document(rows=140), template=TEMPLATE))
    pages = text.split('\f')
    assert len([p for p in pages if p.strip()]) >= 3 and 'Page 3 of' in text
    assert all('Host' in p and 'Uptime' in p for p in pages if 'db-' in p)                      # the header row is on every page that has rows


def test_pdf_hides_sensitive_blocks_unless_included_and_is_the_same_bytes_every_time():
    hidden = pdf_text(write_pdf(document(sensitive=True), template=TEMPLATE))
    shown = pdf_text(write_pdf(document(sensitive=True), include_sensitive=True, template=TEMPLATE))
    assert 'Secret text' not in hidden and 'Sensitive content omitted' in hidden and 'Secret text' in shown
    assert write_pdf(document(), template=TEMPLATE) == write_pdf(document(), template=TEMPLATE)
    default = pdf_text(write_pdf(document()))                                                      # no template: the defaults of RP-D21
    assert 'Estate summary · data as of 2026-12-06 08:30 UTC' in default and 'Page 1 of 2' in default
    with pytest.raises(TypeError):
        write_pdf('not a document')


# -- DOCX ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_docx_is_a_well_formed_package_with_styles_fields_tables_and_pictures():
    data = write_docx(document(rows=3), template=TEMPLATE)
    package, files = parts_of(data)
    for name, raw in files.items():
        if name.endswith('.xml') or name.endswith('.rels'):
            ET.fromstring(raw)                                                                  # every part is well-formed XML
    assert {'[Content_Types].xml', '_rels/.rels', 'word/document.xml', 'word/styles.xml', 'word/_rels/document.xml.rels', 'word/header1.xml', 'word/footer1.xml',
            'docProps/core.xml', 'word/media/image1.png'} <= set(files)
    rels = ET.fromstring(files['word/_rels/document.xml.rels'])
    for rel in rels:
        assert 'word/' + rel.get('Target') in files                                             # every relationship points at a part that exists
    types = files['[Content_Types].xml'].decode()
    assert 'header+xml' in types and 'footer+xml' in types and 'document.main+xml' in types
    document_xml = files['word/document.xml'].decode()
    assert 'w:tblHeader' in document_xml and 'w:pStyle w:val="Heading1"' in document_xml and 'descr="A red bar"' in document_xml and 'w:br w:type="page"' in document_xml
    footer = files['word/footer1.xml'].decode()
    assert 'PAGE' in footer and 'NUMPAGES' in footer and 'Estate &lt;summary&gt; &amp; "notes"' in footer
    assert 'Confidential' in files['word/header1.xml'].decode()
    assert 'w:sz w:val="22"' in files['word/styles.xml'].decode() and 'w:fill="334E68"' in document_xml
    core = files['docProps/core.xml'].decode()
    assert 'Estate &lt;summary&gt;' in core and 'Dalton' in core


def test_docx_text_reads_back_and_escapes_markup_drops_control_characters_and_never_makes_an_unsafe_link():
    text = docx_text(write_docx(document(), template=TEMPLATE))
    for needle in ('Overview', 'Plain bold and italic with a link (https://example.test/x) and unsafe', 'Control char  removed and <b>escaped</b> & more', 'Host', 'db-1', 'To be written: Who was affected?',
                   'Forty minutes.', 'Second line', 'No access to this data', 'Figure one', 'Chart unavailable: The display could not be read', 'Closing', 'Approved', 'Waiting'):
        assert needle in text, needle
    assert 'javascript' not in text and '\x07' not in text


def test_docx_hides_sensitive_blocks_and_is_deterministic_and_has_no_header_part_when_there_is_none():
    assert 'Secret text' not in docx_text(write_docx(document(sensitive=True), template=TEMPLATE))
    assert 'Secret text' in docx_text(write_docx(document(sensitive=True), include_sensitive=True, template=TEMPLATE))
    assert write_docx(document(), template=TEMPLATE) == write_docx(document(), template=TEMPLATE)
    bare = Document(Meta('Plain'), (Paragraph('x'),))
    names = zipfile.ZipFile(io.BytesIO(write_docx(bare))).namelist()
    assert 'word/header1.xml' not in names and 'word/footer1.xml' in names                       # the default footer (page numbers) is written, no header without a classification
    with pytest.raises(TypeError):
        write_docx(None)


# -- ODT ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_odt_is_a_well_formed_package_with_the_mimetype_first_and_stored_and_every_file_in_the_manifest():
    data = write_odt(document(rows=3), template=TEMPLATE)
    package, files = parts_of(data)
    first = package.infolist()[0]
    assert first.filename == 'mimetype' and first.compress_type == zipfile.ZIP_STORED and files['mimetype'] == b'application/vnd.oasis.opendocument.text'
    for name, raw in files.items():
        if name.endswith('.xml'):
            ET.fromstring(raw)
    manifest = ET.fromstring(files['META-INF/manifest.xml'])
    listed = {e.get('{urn:oasis:names:tc:opendocument:xmlns:manifest:1.0}full-path') for e in manifest}
    assert {'content.xml', 'styles.xml', 'meta.xml', 'Pictures/image1.png'} <= listed and all(n in files for n in listed if n != '/')
    content = files['content.xml'].decode()
    assert 'table:table-header-rows' in content and '<svg:desc>A red bar</svg:desc>' in content and 'draw:image' in content and 'PageBreak' in content
    styles = files['styles.xml'].decode()
    assert '<text:page-number' in styles and '<text:page-count' in styles and 'style:header' in styles and 'Confidential' in styles
    assert 'fo:font-size="11pt"' in styles and 'Heading_20_1' in styles


def test_odt_text_reads_back_escapes_markup_and_hides_sensitive_blocks_and_is_deterministic():
    text = odt_text(write_odt(document(sensitive=True), template=TEMPLATE))
    for needle in ('Overview', 'with a link (https://example.test/x) and unsafe', 'Control char  removed and <b>escaped</b> & more', 'db-1', 'To be written: Who was affected?', 'Forty minutes.',
                   'Chart unavailable: The display could not be read', 'Closing', 'Approved', 'Waiting', 'Sensitive content omitted'):
        assert needle in text, needle
    assert 'Secret text' not in text and 'javascript' not in text
    assert 'Secret text' in odt_text(write_odt(document(sensitive=True), include_sensitive=True, template=TEMPLATE))
    assert write_odt(document(), template=TEMPLATE) == write_odt(document(), template=TEMPLATE)
    with pytest.raises(TypeError):
        write_odt(1)


def test_a_wide_picture_is_scaled_to_the_page_in_every_format():
    wide = Document(META, (Image(png(2000, 400), 'image/png', 'Wide chart'),))
    docx = zipfile.ZipFile(io.BytesIO(write_docx(wide))).read('word/document.xml').decode()
    cx = int(docx.split('<wp:extent cx="')[1].split('"')[0])
    assert cx <= 6 * 914400
    odt = zipfile.ZipFile(io.BytesIO(write_odt(wide))).read('content.xml').decode()
    assert float(odt.split('svg:width="')[1].split('cm')[0]) <= 16.0
    assert pdf_text(write_pdf(wide)) is not None


# -- the numbers of the tables ---------------------------------------------------------------------------------------------------------------------------------------------------------------
def test_tables_become_csv_files_and_sheets_with_formula_text_made_safe_numbers_kept_and_sensitive_tables_left_out():
    from pgadmin.cdeadmin.report_engine import extract_tables, write_csv_zip, write_xlsx
    doc = Document(META, (Heading(1, 'Hosts: core/data'), Table(['Host', 'Note', 'Incidents'], [('db-1', '=SUM(A1)', '5'), ('db-2', '-ok', '-3'), ('db-3', 'plain', '4.5')]),
                          Table(['Secret'], [('x',)], caption='Hosts: core/data', sensitive=True), Table(['A'], [('1',)], caption='Hosts: core/data')))
    names = [t[0] for t in extract_tables(doc)]
    assert names == ['Hosts_ core_data', 'Hosts_ core_data 2'] and len(extract_tables(doc, include_sensitive=True)) == 3
    package, files = parts_of(write_csv_zip(doc))
    first = files[sorted(files)[0]].decode('utf-8')
    assert first.startswith('﻿Host,Note,Incidents') and "'=SUM(A1)" in first and "'-ok" in first and ',-3' in first and 'Secret' not in ''.join(v.decode() for v in files.values())
    book, parts = parts_of(write_xlsx(doc))
    for name, raw in parts.items():
        ET.fromstring(raw)
    sheet = parts['xl/worksheets/sheet1.xml'].decode()
    assert '<c r="C2" t="n"><v>5</v></c>' in sheet and '<c r="C3" t="n"><v>-3</v></c>' in sheet and "'=SUM(A1)" in sheet and 'Secret' not in ''.join(p.decode() for p in parts.values())
    assert parts['xl/workbook.xml'].decode().count('<sheet ') == 2
    empty = parts_of(write_xlsx(Document(META, (Paragraph('no tables'),))))[1]
    assert 'This report has no tables.' in empty['xl/worksheets/sheet1.xml'].decode()
    with pytest.raises(TypeError):
        extract_tables(None)


def test_odt_table_styles_are_automatic_styles_in_content_xml():
    """LibreOffice ignores table, column and cell styles that sit in the common styles of styles.xml (opened in LibreOffice 26.8, 2026-12-27: no borders,
    no header fill, no repeating header). They belong in content.xml's automatic styles."""
    package, files = parts_of(write_odt(document(rows=3), template=TEMPLATE))
    content, styles = files['content.xml'].decode(), files['styles.xml'].decode()
    for name in ('ReportTable', 'ReportCol', 'HeadCell', 'Cell'):
        assert 'style:name="%s"' % name in content
        assert 'style:name="%s"' % name not in styles
