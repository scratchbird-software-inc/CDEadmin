##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The OpenDocument text (ODT) writer (docs/REPORTING.md RP-D2, decision 1: our own small writer of zipped XML, no new dependency).

It writes an ODF 1.2 package: ``mimetype`` first and stored (the format's rule), the manifest, ``content.xml`` (headings, paragraphs, real tables with a repeating
header row, pictures with alternative text), ``styles.xml`` (the template's fonts, sizes, heading sizes, a master page with a header and a footer whose page numbers
are the format's own page-number and page-count fields) and ``meta.xml``. Text is escaped and stripped of characters XML cannot hold; a link is shown as its
address only if it is a plain web or mail address; a sensitive block is a one-line note unless the sender included it.

It has been checked by reading every part back as XML and the text back out (the tests); it has not been opened in LibreOffice in this environment.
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
NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
      'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
      'xmlns:meta="urn:oasis:names:tc:opendocument:xmlns:meta:1.0" xmlns:dc="http://purl.org/dc/elements/1.1/" office:version="1.2"')
MAX_WIDTH_CM = 16.0


def _t(text) -> str:
    return escape(_BAD_XML.sub('', str(text)))


def _span(text, *, bold=False, italic=False, code=False) -> str:
    name = 'Tcode' if code else 'Tbold' if bold and not italic else 'Titalic' if italic and not bold else 'Tbolditalic' if bold and italic else None
    body = _t(text).replace('\n', '<text:line-break/>')
    return '<text:span text:style-name="%s">%s</text:span>' % (name, body) if name else body


def _p(inner, style='Body') -> str:
    return '<text:p text:style-name="%s">%s</text:p>' % (style, inner)


# Table, column and cell styles are automatic styles: ODF keeps them in content.xml, and LibreOffice ignores them in the common styles of styles.xml
_TABLE_STYLES = ('<style:style style:name="ReportTable" style:family="table"><style:table-properties style:width="17cm" table:align="left"/></style:style><style:style style:name="ReportCol" style:family="table-column"/><style:style style:name="HeadCell" style:family="table-cell"><style:table-cell-properties fo:background-color="#334e68" fo:border="0.5pt solid #9fb3c8" fo:padding="0.08cm"/></style:style><style:style style:name="Cell" style:family="table-cell"><style:table-cell-properties fo:border="0.5pt solid #9fb3c8" fo:padding="0.08cm"/></style:style>')


def _table(columns, rows, name, *, right=()) -> str:
    n = len(columns)
    out = ['<table:table table:name="%s" table:style-name="ReportTable"><table:table-column table:style-name="ReportCol" table:number-columns-repeated="%d"/>' % (name, n)]
    out.append('<table:table-header-rows><table:table-row>%s</table:table-row></table:table-header-rows>'
               % ''.join('<table:table-cell table:style-name="HeadCell" office:value-type="string">%s</table:table-cell>' % _p(_t(h), 'HeadText') for h in columns))
    for row in rows:
        out.append('<table:table-row>%s</table:table-row>' % ''.join(
            '<table:table-cell table:style-name="Cell" office:value-type="string">%s</table:table-cell>' % _p(_t(v), 'CellRight' if i in right else 'CellText')
            for i, v in enumerate(row)))
    out.append('</table:table>')
    return ''.join(out)


def _band(tag, side_map, meta) -> str:
    inner = ''
    for i, side in enumerate(SIDES):
        if i:
            inner += '<text:tab/>'
        for kind, value in pieces(side_map[side], meta):
            inner += _t(value) if kind == 'text' else ('<text:page-number text:select-page="current">1</text:page-number>' if kind == 'page'
                                                       else '<text:page-count>1</text:page-count>')
    return '<style:%s><text:p text:style-name="BandText">%s</text:p></style:%s>' % (tag, inner, tag)


def _styles(look: Style, bands: Bands, meta) -> str:
    sans, serif = look.first_family('sans'), look.first_family('serif')
    space = {'compact': 0.1, 'normal': 0.18, 'relaxed': 0.3}[look.spacing]
    colour = look.colour
    heads = ''.join(
        '<style:style style:name="Heading_20_%d" style:display-name="Heading %d" style:family="paragraph" style:default-outline-level="%d" style:class="text">'
        '<style:paragraph-properties fo:margin-top="%.2fcm" fo:margin-bottom="%.2fcm" fo:keep-with-next="always"/>'
        '<style:text-properties fo:font-size="%spt" fo:font-weight="bold" style:font-name="Sans"/></style:style>' % (n, n, n, space * 2, space, look.heading_size(n))
        for n in (1, 2, 3, 4))
    return ('<?xml version="1.0" encoding="UTF-8"?><office:document-styles %s><office:font-face-decls>'
            '<style:font-face style:name="Sans" svg:font-family="%s"/><style:font-face style:name="Serif" svg:font-family="%s"/><style:font-face style:name="Mono" svg:font-family="Courier New"/></office:font-face-decls>'
            '<office:styles><style:default-style style:family="paragraph"><style:text-properties fo:font-size="%dpt" fo:color="%s" style:font-name="Sans"/></style:default-style>'
            '<style:style style:name="Standard" style:family="paragraph" style:class="text"/>'
            '<style:style style:name="Body" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties fo:margin-bottom="%.2fcm"/></style:style>'
            '<style:style style:name="Title" style:family="paragraph" style:parent-style-name="Standard" style:class="chapter"><style:paragraph-properties fo:margin-bottom="%.2fcm"/>'
            '<style:text-properties fo:font-size="%spt" fo:font-weight="bold"/></style:style>%s'
            '<style:style style:name="Meta" style:family="paragraph" style:parent-style-name="Standard"><style:text-properties fo:font-size="9pt" fo:color="#52606d"/></style:style>'
            '<style:style style:name="Note" style:family="paragraph" style:parent-style-name="Body"><style:paragraph-properties fo:background-color="#f3f4f6" fo:padding="0.1cm"/></style:style>'
            '<style:style style:name="Unfilled" style:family="paragraph" style:parent-style-name="Body"><style:paragraph-properties fo:background-color="#fff7e6" fo:padding="0.1cm"/></style:style>'
            '<style:style style:name="Caption" style:family="paragraph" style:parent-style-name="Body"><style:paragraph-properties fo:keep-with-next="always"/>'
            '<style:text-properties fo:font-size="9pt" fo:font-style="italic"/></style:style>'
            '<style:style style:name="HeadText" style:family="paragraph" style:parent-style-name="Standard"><style:text-properties fo:font-size="9pt" fo:font-weight="bold" fo:color="#ffffff"/></style:style>'
            '<style:style style:name="CellText" style:family="paragraph" style:parent-style-name="Standard"><style:text-properties fo:font-size="9pt"/></style:style>'
            '<style:style style:name="CellRight" style:family="paragraph" style:parent-style-name="CellText"><style:paragraph-properties fo:text-align="end"/></style:style>'
            '<style:style style:name="BandText" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties><style:tab-stops>'
            '<style:tab-stop style:position="8.5cm" style:type="center"/><style:tab-stop style:position="17cm" style:type="right"/></style:tab-stops></style:paragraph-properties>'
            '<style:text-properties fo:font-size="8pt" fo:color="#52606d"/></style:style>'
            '<style:style style:name="Tbold" style:family="text"><style:text-properties fo:font-weight="bold"/></style:style>'
            '<style:style style:name="Titalic" style:family="text"><style:text-properties fo:font-style="italic"/></style:style>'
            '<style:style style:name="Tbolditalic" style:family="text"><style:text-properties fo:font-weight="bold" fo:font-style="italic"/></style:style>'
            '<style:style style:name="Tcode" style:family="text"><style:text-properties style:font-name="Mono"/></style:style>'
            '<style:style style:name="PageBreak" style:family="paragraph" style:parent-style-name="Standard"><style:paragraph-properties fo:break-before="page"/></style:style>'
            '</office:styles><office:automatic-styles><style:page-layout style:name="Page"><style:page-layout-properties fo:page-width="21cm" fo:page-height="29.7cm" '
            'fo:margin-top="1.8cm" fo:margin-bottom="1.8cm" fo:margin-left="2cm" fo:margin-right="2cm"/><style:header-style/><style:footer-style/></style:page-layout>'
            '</office:automatic-styles><office:master-styles><style:master-page style:name="Standard" style:page-layout-name="Page">%s%s</style:master-page></office:master-styles>'
            '</office:document-styles>') % (NS.replace('office:version="1.2"', 'office:version="1.2"'), _t(sans), _t(serif), look.body_size, colour, space, space,
                                            look.heading_size(1) + 4, heads, '' if bands.empty('header') else _band('header', bands.header, meta),
                                            '' if bands.empty('footer') else _band('footer', bands.footer, meta))


def write_odt(document, include_sensitive=False, style=None, template=None) -> bytes:
    """The document as ODT bytes."""
    if not isinstance(document, Document):
        raise TypeError('write_odt takes a Document')
    meta = document.meta
    look = Style.from_template(style if style is not None else (template or {}).get('style'))
    bands = Bands.from_template(template, meta)
    body: list[str] = []
    media: list[tuple[str, bytes, str]] = []
    tables = 0
    body.append(_p(_t(meta.title), 'Title'))
    facts = ' · '.join('%s: %s' % kv for kv in c.meta_parts(meta))
    if facts:
        body.append(_p(_t(facts), 'Meta'))
    for block in document.blocks:
        if c.omitted(block, include_sensitive):
            body.append(_p(_span(c.SENSITIVE_NOTE, italic=True), 'Note'))
            continue
        if isinstance(block, Heading):
            body.append('<text:h text:style-name="Heading_20_%d" text:outline-level="%d">%s</text:h>' % (block.level, block.level, _t(block.text)))
        elif isinstance(block, Paragraph):
            inner = ''
            for r in block.runs:
                link = c.safe_link(r.link)
                inner += _span(r.text + (' (%s)' % link if link else ''), bold=r.bold, italic=r.italic, code=r.code)
            body.append(_p(inner))
        elif isinstance(block, Gap):
            body.append(_p(_span(block.text, italic=True), 'Note'))
        elif isinstance(block, Prompt):
            body.append(_p(_t(block.text).replace('\n', '<text:line-break/>')) if block.filled
                        else _p(_span('%s: ' % c.UNFILLED_LABEL, bold=True) + _t(block.guidance), 'Unfilled'))
        elif isinstance(block, Table):
            tables += 1
            if block.caption:
                body.append(_p(_t(block.caption), 'Caption'))
            body.append(_table(block.columns, block.rows, 'Table%d' % tables, right=set(block.right_align)))
            body.append(_p(''))
        elif isinstance(block, Image):
            body.append(_p(_picture(block, media)))
            if block.caption:
                body.append(_p(_t(block.caption), 'Caption'))
        elif isinstance(block, ChartUnavailable):
            body.append(_p(_span('%s: ' % c.CHART_LABEL, bold=True) + _t(block.reason) + '<text:line-break/>' + _span(block.alt, italic=True), 'Note'))
        elif isinstance(block, PageBreak):
            body.append('<text:p text:style-name="PageBreak"/>')
        elif isinstance(block, TableOfContents):
            items = c.outline(document.blocks, block.max_level, include_sensitive)
            base = min((b.level for b, _ in items), default=1)
            for b, _a in items:
                body.append(_p(_t(('    ' * (b.level - base)) + b.text)))
        elif isinstance(block, SignOff):
            tables += 1
            rows = [(i, e.name, e.role, c.SIGN_OFF_WORDS[e.state], e.at or '', '' if e.version is None else e.version, e.note or '') for i, e in enumerate(block.entries, 1)]
            body.append(_table(('Order', 'Approver', 'Role', 'Decision', 'When', 'Version', 'Note'), rows, 'Table%d' % tables))
            body.append(_p(''))
    content = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content %s><office:automatic-styles>%s</office:automatic-styles><office:body><office:text>%s</office:text></office:body></office:document-content>'
               % (NS, _TABLE_STYLES, ''.join(body)))
    meta_xml = ('<?xml version="1.0" encoding="UTF-8"?><office:document-meta %s><office:meta><dc:title>%s</dc:title><meta:initial-creator>%s</meta:initial-creator>'
                '<dc:subject>%s</dc:subject></office:meta></office:document-meta>') % (NS, _t(meta.title), _t(meta.author or 'ScratchBird Studio'), _t(meta.template_name or 'Report'))
    manifest = ('<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2">'
                '<manifest:file-entry manifest:full-path="/" manifest:version="1.2" manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/>'
                '<manifest:file-entry manifest:full-path="meta.xml" manifest:media-type="text/xml"/>%s</manifest:manifest>') % ''.join(
        '<manifest:file-entry manifest:full-path="%s" manifest:media-type="%s"/>' % (name, kind) for name, _d, kind in media)
    output = io.BytesIO()
    fixed = (2026, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(output, 'w') as package:
        package.writestr(zipfile.ZipInfo('mimetype', fixed), b'application/vnd.oasis.opendocument.text', zipfile.ZIP_STORED)
        for name, text in (('content.xml', content), ('styles.xml', _styles(look, bands, meta)), ('meta.xml', meta_xml), ('META-INF/manifest.xml', manifest)):
            package.writestr(zipfile.ZipInfo(name, fixed), text.encode('utf-8'), zipfile.ZIP_DEFLATED)
        for name, data, _kind in media:
            package.writestr(zipfile.ZipInfo(name, fixed), data, zipfile.ZIP_STORED)
    return output.getvalue()


def _picture(block, media) -> str:
    from PIL import Image as PilImage
    with PilImage.open(io.BytesIO(block.data)) as picture:
        width, height = picture.size
    cm_w = width / 96 * 2.54
    cm_h = height / 96 * 2.54
    if cm_w > MAX_WIDTH_CM:
        cm_h = cm_h * MAX_WIDTH_CM / cm_w
        cm_w = MAX_WIDTH_CM
    n = len(media) + 1
    ext = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp'}[block.media_type]
    name = 'Pictures/image%d.%s' % (n, ext)
    media.append((name, block.data, block.media_type))
    return ('<draw:frame draw:name="Picture %d" text:anchor-type="as-char" svg:width="%.2fcm" svg:height="%.2fcm"><draw:image xlink:href="%s" xlink:type="simple" xlink:show="embed" '
            'xlink:actuate="onLoad"/><svg:desc>%s</svg:desc></draw:frame>' % (n, cm_w, cm_h, name, _t(block.alt)))
