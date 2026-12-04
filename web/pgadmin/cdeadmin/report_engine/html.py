##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""HTML writer: a resolved document to one self-contained HTML page.

Every piece of text from the document is escaped; the only markup in the page
is the writer's own. Pictures are embedded as data addresses so the page is one
file for an e-mail body or a web page. No script is ever written.
"""

import base64
from html import escape as _esc

from . import _common as c
from .document import (
    ChartUnavailable, Document, Gap, Heading, Image, PageBreak, Paragraph,
    Prompt, SignOff, Table, TableOfContents,
)

_CSS = (
    'body{font:15px/1.5 system-ui,Arial,sans-serif;max-width:48em;'
    'margin:2em auto;padding:0 1em;color:#111}'
    'h1,h2,h3,h4,h5{line-height:1.25}'
    'table{border-collapse:collapse;width:100%;margin:.5em 0}'
    'th,td{border:1px solid #888;padding:.25em .5em;text-align:left;'
    'vertical-align:top}th{background:#eee}td.num,th.num{text-align:right}'
    'figure{margin:1em 0}figure img{max-width:100%}'
    '.note{border:1px dashed #888;padding:.4em .7em;margin:.6em 0;'
    'color:#444}.meta{color:#444;font-size:.9em}'
    '.class{font-weight:700;border:1px solid #444;display:inline-block;'
    'padding:0 .5em;margin:.2em 0}'
    '.page-break{break-after:page;border:0;border-top:1px dotted #aaa}'
    '@media print{.page-break{border:0}}'
)


def _e(text):
    return _esc(text, quote=True)


def _run(run):
    if run.text == '':
        return ''
    text = _e(run.text).replace('\n', '<br>')
    if run.code:
        text = '<code>%s</code>' % text
    if run.bold:
        text = '<strong>%s</strong>' % text
    if run.italic:
        text = '<em>%s</em>' % text
    target = c.safe_link(run.link) if run.link else None
    if target:
        text = '<a href="%s" rel="noopener noreferrer">%s</a>' % (
            _e(target), text)
    return text


def _table(block):
    num = set(block.right_align)
    cls = lambda i: ' class="num"' if i in num else ''  # noqa: E731
    head = ''.join('<th%s>%s</th>' % (cls(i), _e(x))
                   for i, x in enumerate(block.columns))
    body = ''.join(
        '<tr>%s</tr>' % ''.join(
            '<td%s>%s</td>' % (cls(i), _e(x).replace('\n', '<br>'))
            for i, x in enumerate(row))
        for row in block.rows)
    caption = ('<caption>%s</caption>' % _e(block.caption)
               if block.caption else '')
    return '<table>%s<thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (
        caption, head, body)


def _sign_off(block):
    table = Table(
        ('Order', 'Approver', 'Role', 'Decision', 'When', 'Version', 'Note'),
        [(str(i), e.name, e.role, c.SIGN_OFF_WORDS[e.state], e.at or '',
          '' if e.version is None else str(e.version), e.note or '')
         for i, e in enumerate(block.entries, 1)])
    return _table(table)


def write_html(document, include_sensitive=False):
    """Write the document as one HTML page (a string).

    ``include_sensitive`` is False unless the sender chose to include blocks
    flagged sensitive; they are replaced by a one-line note otherwise.
    """
    if not isinstance(document, Document):
        raise TypeError('write_html takes a Document')
    meta = document.meta
    anchors = c.Anchors(prefix='h-')
    out = []
    parts = ' · '.join(_e('%s: %s' % kv) for kv in c.meta_parts(meta))
    head = []
    if meta.classification:
        head.append('<p class="class">%s</p>' % _e(meta.classification))
    head.append('<h1>%s</h1>' % _e(meta.title))
    if parts:
        head.append('<p class="meta">%s</p>' % parts)
    out.append('<header>%s</header>' % ''.join(head))
    out.append('<main>')

    for block in document.blocks:
        if c.omitted(block, include_sensitive):
            if isinstance(block, Heading):
                anchors.for_text(block.text)
            out.append('<p class="note">%s</p>' % c.SENSITIVE_NOTE)
            continue
        if isinstance(block, Heading):
            level = block.level + 1
            out.append('<h%d id="%s">%s</h%d>' % (
                level, anchors.for_text(block.text), _e(block.text), level))
        elif isinstance(block, Paragraph):
            out.append('<p>%s</p>' % ''.join(_run(r) for r in block.runs))
        elif isinstance(block, Gap):
            out.append('<p class="note"><em>%s</em></p>' % _e(block.text))
        elif isinstance(block, Prompt):
            if block.filled:
                out.append('<p>%s</p>' % _e(block.text).replace('\n', '<br>'))
            else:
                out.append('<p class="note"><strong>%s:</strong> %s</p>' % (
                    c.UNFILLED_LABEL, _e(block.guidance)))
        elif isinstance(block, Table):
            out.append(_table(block))
        elif isinstance(block, Image):
            src = 'data:%s;base64,%s' % (
                block.media_type, base64.b64encode(block.data).decode('ascii'))
            caption = ('<figcaption>%s</figcaption>' % _e(block.caption)
                       if block.caption else '')
            out.append('<figure><img src="%s" alt="%s">%s</figure>' % (
                src, _e(block.alt), caption))
        elif isinstance(block, ChartUnavailable):
            out.append('<p class="note" role="img" aria-label="%s">'
                       '<strong>%s:</strong> %s</p>' % (
                           _e(block.alt), c.CHART_LABEL, _e(block.reason)))
        elif isinstance(block, PageBreak):
            out.append('<hr class="page-break">')
        elif isinstance(block, TableOfContents):
            items = c.outline(document.blocks, block.max_level,
                              include_sensitive)
            if items:
                base = min(b.level for b, _ in items)
                lis = ''.join(
                    '<li style="margin-left:%dem"><a href="#h-%s">%s</a></li>'
                    % (b.level - base, a, _e(b.text))
                    for b, a in items)
                out.append('<nav><ul style="list-style:none;padding:0">%s'
                           '</ul></nav>' % lis)
        elif isinstance(block, SignOff):
            out.append(_sign_off(block))
    out.append('</main>')

    foot = []
    if parts:
        foot.append('<p class="meta">%s</p>' % parts)
    if meta.classification:
        foot.append('<p class="class">%s</p>' % _e(meta.classification))
    if foot:
        out.append('<footer>%s</footer>' % ''.join(foot))

    return ('<!doctype html>\n<html lang="%s"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,'
            'initial-scale=1"><title>%s</title><style>%s</style></head>'
            '<body>\n%s\n</body></html>\n' % (
                _e(meta.language), _e(meta.title), _CSS, '\n'.join(out)))
