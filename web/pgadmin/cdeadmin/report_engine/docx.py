##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The Word (DOCX) writer (docs/REPORTING.md RP-D2, decision 1: our own small writer of zipped XML, no new dependency).

It writes the Office Open XML parts a word processor needs: the document, its styles (Normal, Title, Heading 1 to 4, a table style), a header and a
footer whose page numbers are the format's own PAGE and NUMPAGES fields, pictures as inline drawings with their alternative text, real tables with a
repeating header row, the document's core properties, and the package relationships. Text is escaped and stripped of characters XML cannot hold; a link
is written only if it is a plain web or mail address; a sensitive block is a one-line note unless the sender included it. The contents of the table of
contents are a static list of the headings (a Word field that needs updating is not written).

It has been checked by reading every part back as XML and its text back out (the tests); it has not been opened in Word or LibreOffice in this environment.
"""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape, quoteattr

from . import _common as c
from ._layout import Bands, SIDES, Style, pieces
from .document import (ChartUnavailable, Document, Gap, Heading, Image, PageBreak, Paragraph, Prompt, SignOff, Table, TableOfContents)

_BAD_XML = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]')
NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
EMU = 9525                     # one pixel at 96 dpi
MAX_WIDTH_EMU = 6 * 914400 * 1  # six inches
TABLE_W = 9000                 # twips of usable width on A4 with 2 cm margins


def _t(text) -> str:
    return escape(_BAD_XML.sub('', str(text)))


def _run(text, *, bold=False, italic=False, code=False, colour=None, size=None) -> str:
    props = ''
    if code:
        props += '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'
    if bold:
        props += '<w:b/>'
    if italic:
        props += '<w:i/>'
    if colour:
        props += '<w:color w:val="%s"/>' % colour.lstrip('#')
    if size:
        props += '<w:sz w:val="%d"/>' % int(size * 2)
    parts = str(text).split('\n')
    body = '<w:br/>'.join('<w:t xml:space="preserve">%s</w:t>' % _t(p) for p in parts)
    return '<w:r>%s%s</w:r>' % ('<w:rPr>%s</w:rPr>' % props if props else '', body)


def _para(inner, style=None, *, keep_next=False, shade=None, align=None, page_break_before=False) -> str:
    props = ''
    if style:
        props += '<w:pStyle w:val="%s"/>' % style
    if keep_next:
        props += '<w:keepNext/>'
    if page_break_before:
        props += '<w:pageBreakBefore/>'
    if shade:
        props += '<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % shade
    if align:
        props += '<w:jc w:val="%s"/>' % align
    return '<w:p>%s%s</w:p>' % ('<w:pPr>%s</w:pPr>' % props if props else '', inner)


def _cell(text, width, *, header=False, align=None) -> str:
    props = '<w:tcW w:w="%d" w:type="dxa"/>' % width
    if header:
        props += '<w:shd w:val="clear" w:color="auto" w:fill="334E68"/>'
    run = _run(text, bold=header, colour='FFFFFF' if header else None, size=9)
    return '<w:tc><w:tcPr>%s</w:tcPr>%s</w:tc>' % (props, _para(run, align=align))


def _table(columns, rows, *, right=(), widths=None) -> str:
    n = len(columns)
    widths = widths or [TABLE_W // n] * n
    out = ['<w:tbl><w:tblPr><w:tblStyle w:val="ReportTable"/><w:tblW w:w="0" w:type="auto"/></w:tblPr><w:tblGrid>%s</w:tblGrid>'
           % ''.join('<w:gridCol w:w="%d"/>' % w for w in widths)]
    out.append('<w:tr><w:trPr><w:tblHeader/></w:trPr>%s</w:tr>' % ''.join(_cell(h, widths[i], header=True) for i, h in enumerate(columns)))
    for row in rows:
        out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>%s</w:tr>' % ''.join(
            _cell(v, widths[i], align='right' if i in right else None) for i, v in enumerate(row)))
    out.append('</w:tbl>')
    return ''.join(out)


def _field(kind: str) -> str:
    return ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> %s </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>') % kind


def _band_xml(tag, side_map, meta) -> str:
    """A header or footer part: left, centre and right as tab-separated text, page numbers as fields."""
    inner = ''
    for i, side in enumerate(SIDES):
        if i:
            inner += '<w:r><w:tab/></w:r>'
        for kind, value in pieces(side_map[side], meta):
            inner += _run(value, size=8, colour='52606D') if kind == 'text' else _field('PAGE' if kind == 'page' else 'NUMPAGES')
    tabs = '<w:tabs><w:tab w:val="center" w:pos="4535"/><w:tab w:val="right" w:pos="9070"/></w:tabs>'
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:%s %s><w:p><w:pPr><w:pStyle w:val="%s"/>%s</w:pPr>%s</w:p></w:%s>'
            % (tag, NS, 'Header' if tag == 'hdr' else 'Footer', tabs, inner, tag))


def _styles(look: Style) -> str:
    sans, serif = look.first_family('sans'), look.first_family('serif')
    colour = look.colour.lstrip('#')
    body = look.body_size * 2
    space = {'compact': 60, 'normal': 120, 'relaxed': 200}[look.spacing]

    def heading(n):
        return ('<w:style w:type="paragraph" w:styleId="Heading%d"><w:name w:val="heading %d"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
                '<w:pPr><w:keepNext/><w:spacing w:before="%d" w:after="%d"/><w:outlineLvl w:val="%d"/></w:pPr><w:rPr><w:b/><w:sz w:val="%d"/></w:rPr></w:style>'
                % (n, n, space * 2, space, n - 1, int(look.heading_size(n) * 2)))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles %s>'
            '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/><w:color w:val="%s"/><w:sz w:val="%d"/></w:rPr></w:rPrDefault>'
            '<w:pPrDefault><w:pPr><w:spacing w:after="%d" w:line="276" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
            '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/>'
            '<w:rPr><w:rFonts w:ascii="%s" w:hAnsi="%s"/><w:b/><w:sz w:val="%d"/></w:rPr></w:style>%s'
            '<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/></w:style>'
            '<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/></w:style>'
            '<w:style w:type="table" w:styleId="ReportTable"><w:name w:val="Report table"/><w:basedOn w:val="TableNormal"/><w:tblPr><w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:color="9FB3C8"/><w:left w:val="single" w:sz="4" w:color="9FB3C8"/><w:bottom w:val="single" w:sz="4" w:color="9FB3C8"/>'
            '<w:right w:val="single" w:sz="4" w:color="9FB3C8"/><w:insideH w:val="single" w:sz="4" w:color="9FB3C8"/><w:insideV w:val="single" w:sz="4" w:color="9FB3C8"/>'
            '</w:tblBorders></w:tblPr></w:style>'
            '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblCellMar><w:left w:w="80" w:type="dxa"/>'
            '<w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
            '</w:styles>') % (NS, _t(sans), _t(sans), _t(sans), colour, body, space, _t(sans), _t(sans), int((look.heading_size(1) + 4) * 2),
                              ''.join(heading(n) for n in (1, 2, 3, 4)))


def write_docx(document, include_sensitive=False, style=None, template=None) -> bytes:
    """The document as DOCX bytes."""
    if not isinstance(document, Document):
        raise TypeError('write_docx takes a Document')
    meta = document.meta
    look = Style.from_template(style if style is not None else (template or {}).get('style'))
    bands = Bands.from_template(template, meta)
    body: list[str] = []
    media: list[tuple[str, bytes]] = []
    rels = ['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>']
    if not bands.empty('header'):
        rels.append('<Relationship Id="rIdHeader" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>')
    if not bands.empty('footer'):
        rels.append('<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>')
    note_fill = 'F3F4F6'
    body.append(_para(_run(meta.title), 'Title'))
    facts = ' · '.join('%s: %s' % kv for kv in c.meta_parts(meta))
    if facts:
        body.append(_para(_run(facts, size=9, colour='52606D')))
    for block in document.blocks:
        if c.omitted(block, include_sensitive):
            body.append(_para(_run(c.SENSITIVE_NOTE, italic=True), shade=note_fill))
            continue
        if isinstance(block, Heading):
            body.append(_para(_run(block.text), 'Heading%d' % block.level))
        elif isinstance(block, Paragraph):
            runs = ''
            for r in block.runs:
                link = c.safe_link(r.link)
                text = r.text + (' (%s)' % link if link else '')                 # a link is shown as its address: no external relationship to a document part
                runs += _run(text, bold=r.bold, italic=r.italic, code=r.code)
            body.append(_para(runs))
        elif isinstance(block, Gap):
            body.append(_para(_run(block.text, italic=True), shade=note_fill))
        elif isinstance(block, Prompt):
            if block.filled:
                body.append(_para(_run(block.text)))
            else:
                body.append(_para(_run('%s: ' % c.UNFILLED_LABEL, bold=True) + _run(block.guidance), shade='FFF7E6'))
        elif isinstance(block, Table):
            if block.caption:
                body.append(_para(_run(block.caption, italic=True, size=9), keep_next=True))
            body.append(_table(block.columns, block.rows, right=set(block.right_align)))
            body.append(_para(''))
        elif isinstance(block, Image):
            body.append(_picture(block, media, rels))
            if block.caption:
                body.append(_para(_run(block.caption, italic=True, size=9)))
        elif isinstance(block, ChartUnavailable):
            body.append(_para(_run('%s: ' % c.CHART_LABEL, bold=True) + _run(block.reason) + '<w:r><w:br/></w:r>' + _run(block.alt, italic=True), shade=note_fill))
        elif isinstance(block, PageBreak):
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif isinstance(block, TableOfContents):
            items = c.outline(document.blocks, block.max_level, include_sensitive)
            base = min((b.level for b, _ in items), default=1)
            for b, _anchor in items:
                body.append('<w:p><w:pPr><w:ind w:left="%d"/></w:pPr>%s</w:p>' % ((b.level - base) * 360, _run(b.text)))
        elif isinstance(block, SignOff):
            rows = [(i, e.name, e.role, c.SIGN_OFF_WORDS[e.state], e.at or '', '' if e.version is None else e.version, e.note or '') for i, e in enumerate(block.entries, 1)]
            body.append(_table(('Order', 'Approver', 'Role', 'Decision', 'When', 'Version', 'Note'), rows, widths=[700, 1600, 1600, 1400, 1500, 800, 1400]))
            body.append(_para(''))
    section = ('<w:sectPr>%s%s<w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134" w:header="567" w:footer="567" w:gutter="0"/></w:sectPr>'
               % ('<w:headerReference w:type="default" r:id="rIdHeader"/>' if not bands.empty('header') else '',
                  '<w:footerReference w:type="default" r:id="rIdFooter"/>' if not bands.empty('footer') else ''))
    document_xml = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document %s><w:body>%s%s</w:body></w:document>' % (NS, ''.join(body), section)
    content_types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                     '<Default Extension="png" ContentType="image/png"/><Default Extension="jpg" ContentType="image/jpeg"/><Default Extension="gif" ContentType="image/gif"/>'
                     '<Default Extension="webp" ContentType="image/webp"/>'
                     '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                     '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                     '%s%s'
                     '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
                     '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>') % (
        '' if bands.empty('header') else '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>',
        '' if bands.empty('footer') else '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
                 '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
                 '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>')
    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>%s</dc:title><dc:creator>%s</dc:creator><dc:subject>%s</dc:subject></cp:coreProperties>') % (_t(meta.title), _t(meta.author or 'ScratchBird Studio'), _t(meta.template_name or 'Report'))
    app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
           '<Application>ScratchBird Studio</Application></Properties>')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, text in (('[Content_Types].xml', content_types), ('_rels/.rels', root_rels), ('word/document.xml', document_xml), ('word/styles.xml', _styles(look)),
                           ('word/_rels/document.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">%s</Relationships>' % ''.join(rels)),
                           ('docProps/core.xml', core), ('docProps/app.xml', app)):
            package.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), text.encode('utf-8'), zipfile.ZIP_DEFLATED)
        if not bands.empty('header'):
            package.writestr(zipfile.ZipInfo('word/header1.xml', (2026, 1, 1, 0, 0, 0)), _band_xml('hdr', bands.header, meta).encode('utf-8'), zipfile.ZIP_DEFLATED)
        if not bands.empty('footer'):
            package.writestr(zipfile.ZipInfo('word/footer1.xml', (2026, 1, 1, 0, 0, 0)), _band_xml('ftr', bands.footer, meta).encode('utf-8'), zipfile.ZIP_DEFLATED)
        for name, data in media:
            package.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, zipfile.ZIP_STORED)
    return output.getvalue()


def _picture(block, media, rels) -> str:
    from PIL import Image as PilImage
    with PilImage.open(io.BytesIO(block.data)) as picture:
        width, height = picture.size
    cx, cy = width * EMU, height * EMU
    if cx > MAX_WIDTH_EMU:
        cy = int(cy * MAX_WIDTH_EMU / cx)
        cx = MAX_WIDTH_EMU
    n = len(media) + 1
    ext = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp'}[block.media_type]
    name = 'word/media/image%d.%s' % (n, ext)
    media.append((name, block.data))
    rid = 'rIdImg%d' % n
    rels.append('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image%d.%s"/>' % (rid, n, ext))
    alt = quoteattr(block.alt)
    drawing = ('<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="%d" cy="%d"/><wp:docPr id="%d" name="Picture %d" descr=%s/>'
               '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="%d" name="image%d.%s" descr=%s/>'
               '<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>'
               '<a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing>'
               % (cx, cy, n, n, alt, n, n, ext, alt, rid, cx, cy))
    return '<w:p><w:r>%s</w:r></w:p>' % drawing
