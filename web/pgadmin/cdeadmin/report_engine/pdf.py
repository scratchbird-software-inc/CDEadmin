##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The PDF writer (docs/REPORTING.md RP-D2, RP-FMT): a paginated A4 document with headings, text, tables that repeat their header row across pages, pictures,
a framed note for what is missing, a sign-off table, a header and footer with real page numbers (page n of m), embedded fonts and bookmarks for the headings.

It is the same document the Markdown and HTML writers read, with the same rules: a sensitive block is replaced by a one-line note unless the sender chose to
include it, a prompted field that is still empty shows its guidance, a link is written only if it is a plain web or mail address. The text of the document is
real text (selectable and searchable); this is a plain PDF, not an accessible tagged PDF (that is later work, RP decision 4).
"""

from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape

from . import _common as c
from ._layout import Bands, Style, SIDES, hex_rgb, pieces
from .document import (ChartUnavailable, Document, Gap, Heading, Image, PageBreak, Paragraph, Prompt, SignOff, Table, TableOfContents)

_BAD_XML = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _e(text) -> str:
    return escape(_BAD_XML.sub('', str(text)))


def _runs(runs) -> str:
    out = []
    for run in runs:
        text = _e(run.text).replace('\n', '<br/>')
        if run.code:
            text = '<font face="Courier">%s</font>' % text
        if run.bold:
            text = '<b>%s</b>' % text
        if run.italic:
            text = '<i>%s</i>' % text
        link = c.safe_link(run.link)
        if link:
            text = '<a href="%s" color="#1d4ed8">%s</a>' % (_e(link), text)
        out.append(text)
    return ''.join(out)


def write_pdf(document, include_sensitive=False, style=None, template=None) -> bytes:
    """The document as PDF bytes. ``style`` is the template's style set and ``template`` carries its header and footer bands (both optional)."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as canvas_module
    from reportlab.platypus import Image as PdfImage, KeepTogether, LongTable, PageBreak as PdfPageBreak, Paragraph as PdfParagraph, SimpleDocTemplate, Spacer, TableStyle
    from ..results.renderers import _PDF_FONT_BOLD_NAME, _PDF_FONT_NAME, _pdf_fonts
    if not isinstance(document, Document):
        raise TypeError('write_pdf takes a Document')
    _pdf_fonts()
    meta = document.meta
    look = Style.from_template(style if style is not None else (template or {}).get('style'))
    bands = Bands.from_template(template, meta)
    gap = {'compact': 3, 'normal': 5, 'relaxed': 8}[look.spacing]
    ink = colors.Color(*[v / 255 for v in hex_rgb(look.colour)])
    body = ParagraphStyle('Body', fontName=_PDF_FONT_NAME, fontSize=look.body_size, leading=look.body_size * 1.35, textColor=ink, spaceAfter=gap)
    note = ParagraphStyle('Note', parent=body, textColor=colors.HexColor('#52606d'), backColor=colors.HexColor('#f3f4f6'), borderPadding=4, spaceBefore=2)
    small = ParagraphStyle('Small', parent=body, fontSize=max(6.5, look.body_size - 3), leading=look.body_size, spaceAfter=0)
    cell = ParagraphStyle('Cell', parent=body, fontSize=max(7, look.body_size - 2), leading=(look.body_size - 2) * 1.25, spaceAfter=0)
    head_cell = ParagraphStyle('HeadCell', parent=cell, fontName=_PDF_FONT_BOLD_NAME, textColor=colors.white)
    caption = ParagraphStyle('Caption', parent=small, fontName=_PDF_FONT_NAME, textColor=colors.HexColor('#52606d'), spaceAfter=3)
    title = ParagraphStyle('Title', parent=body, fontName=_PDF_FONT_BOLD_NAME, fontSize=look.heading_size(1) + 4, leading=(look.heading_size(1) + 4) * 1.2,
                           spaceAfter=3, alignment=TA_LEFT)
    heads = {n: ParagraphStyle('H%d' % n, parent=body, fontName=_PDF_FONT_BOLD_NAME, fontSize=look.heading_size(n), leading=look.heading_size(n) * 1.25,
                               spaceBefore=gap * 2, spaceAfter=gap, keepWithNext=1) for n in (1, 2, 3, 4)}
    story = []
    story.append(PdfParagraph(_e(meta.title), title))
    facts = ' · '.join('%s: %s' % kv for kv in c.meta_parts(meta))
    if facts:
        story.append(PdfParagraph(_e(facts), small))
        story.append(Spacer(1, gap))
    heading_marks = []

    class Heading1(PdfParagraph):
        """A heading that also becomes a bookmark and an entry of the document outline."""

        def __init__(self, text, style_, level, name):
            super().__init__(_e(text), style_)
            self._level, self._name, self._plain = level, name, text

        def drawOn(self, canvas, x, y, _sW=0):  # noqa: N802 - reportlab's name
            canvas.bookmarkPage(self._name)
            canvas.addOutlineEntry(self._plain[:90], self._name, level=self._level - 1, closed=False)
            super().drawOn(canvas, x, y, _sW)

    anchors = c.Anchors(prefix='h')
    for block in document.blocks:
        if c.omitted(block, include_sensitive):
            if isinstance(block, Heading):
                anchors.for_text(block.text)
            story.append(PdfParagraph(_e(c.SENSITIVE_NOTE), note))
            continue
        if isinstance(block, Heading):
            name = anchors.for_text(block.text)
            heading_marks.append(name)
            story.append(Heading1(block.text, heads[block.level], block.level, name))
        elif isinstance(block, Paragraph):
            story.append(PdfParagraph(_runs(block.runs), body))
        elif isinstance(block, Gap):
            story.append(PdfParagraph('<i>%s</i>' % _e(block.text), note))
        elif isinstance(block, Prompt):
            if block.filled:
                story.append(PdfParagraph(_e(block.text).replace('\n', '<br/>'), body))
            else:
                story.append(PdfParagraph('<b>%s:</b> %s' % (_e(c.UNFILLED_LABEL), _e(block.guidance)), ParagraphStyle('Unfilled', parent=note, backColor=colors.HexColor('#fff7e6'))))
        elif isinstance(block, Table):
            story.extend(_table(block, cell, head_cell, caption, colors, LongTable, TableStyle, PdfParagraph, mm, A4, gap, TA_RIGHT))
        elif isinstance(block, Image):
            from PIL import Image as PilImage
            with PilImage.open(io.BytesIO(block.data)) as picture:
                width, height = picture.size
            max_w, max_h = A4[0] - 40 * mm, 110 * mm
            scale = min(max_w / width, max_h / height, 1.0) if width and height else 1.0
            parts = [PdfImage(io.BytesIO(block.data), width=width * scale, height=height * scale)]
            if block.caption:
                parts.append(PdfParagraph(_e(block.caption), caption))
            story.append(KeepTogether(parts))
        elif isinstance(block, ChartUnavailable):
            story.append(PdfParagraph('<b>%s:</b> %s<br/><i>%s</i>' % (_e(c.CHART_LABEL), _e(block.reason), _e(block.alt)), note))
        elif isinstance(block, PageBreak):
            story.append(PdfPageBreak())
        elif isinstance(block, TableOfContents):
            items = c.outline(document.blocks, block.max_level, include_sensitive)
            base = min((b.level for b, _ in items), default=1)
            for b, anchor in items:
                story.append(PdfParagraph('<a href="#%s" color="#1d4ed8">%s</a>' % (_e('h' + anchor), _e(b.text)),
                                          ParagraphStyle('Toc', parent=body, leftIndent=(b.level - base) * 10, spaceAfter=1)))
        elif isinstance(block, SignOff):
            rows = [[PdfParagraph(_e(h), head_cell) for h in ('Order', 'Approver', 'Role', 'Decision', 'When', 'Version', 'Note')]]
            for i, e in enumerate(block.entries, 1):
                rows.append([PdfParagraph(_e(v), cell) for v in (i, e.name, e.role, c.SIGN_OFF_WORDS[e.state], e.at or '', '' if e.version is None else e.version, e.note or '')])
            table = LongTable(rows, repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334e68')), ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#9fb3c8')),
                                       ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
            story.append(table)
            story.append(Spacer(1, gap))

    class NumberedCanvas(canvas_module.Canvas):
        """Draws the header and footer after the page count is known, so 'page n of m' is right."""

        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._saved = []

        def showPage(self):  # noqa: N802
            self._saved.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._saved)
            for state in self._saved:
                self.__dict__.update(state)
                self._decorate(total)
                super().showPage()
            super().save()

        def _decorate(self, total):
            self.saveState()
            self.setFont(_PDF_FONT_NAME, 7.5)
            self.setFillColor(colors.HexColor('#52606d'))
            width, height = A4
            for which, y in (('header', height - 9 * mm), ('footer', 8 * mm)):
                if bands.empty(which):
                    continue
                for side in SIDES:
                    text = ''.join(v if k == 'text' else str(self._pageNumber) if k == 'page' else str(total) for k, v in pieces(getattr(bands, which)[side], meta))
                    if not text:
                        continue
                    if side == 'left':
                        self.drawString(20 * mm, y, text)
                    elif side == 'centre':
                        self.drawCentredString(width / 2, y, text)
                    else:
                        self.drawRightString(width - 20 * mm, y, text)
            self.restoreState()

    output = io.BytesIO()
    pdf = SimpleDocTemplate(output, pagesize=A4, title=meta.title, author=meta.author or 'ScratchBird Studio', subject=meta.template_name or 'Report',
                            leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm, pageCompression=1, invariant=1)
    pdf.build(story, canvasmaker=NumberedCanvas)
    return output.getvalue()


def _table(block, cell, head_cell, caption, colors, LongTable, TableStyle, PdfParagraph, mm, A4, gap, TA_RIGHT):
    from reportlab.lib.styles import ParagraphStyle
    right = set(block.right_align)
    rows = [[PdfParagraph(_e(h), head_cell) for h in block.columns]]
    for r in block.rows:
        rows.append([PdfParagraph(_e(v), ParagraphStyle('R', parent=cell, alignment=TA_RIGHT) if i in right else cell) for i, v in enumerate(r)])
    usable = A4[0] - 40 * mm
    table = LongTable(rows, repeatRows=1, hAlign='LEFT', colWidths=[usable / len(block.columns)] * len(block.columns))
    table.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334e68')), ('GRID', (0, 0), (-1, -1), 0.3, colors.HexColor('#9fb3c8')),
                               ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f7fa')]),
                               ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2)]))
    parts = []
    if block.caption:
        parts.append(PdfParagraph('<i>%s</i>' % _e(block.caption), caption))
    parts.append(table)
    from reportlab.platypus import Spacer
    parts.append(Spacer(1, gap))
    return parts
