##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Markdown writer: a resolved document to Markdown text (RP-FMT).

The output is plain CommonMark with pipe tables, so it reads in Git, a ticket,
a wiki or an e-mail body. Pictures cannot live inside Markdown text, so they
are returned beside it as named files that the text refers to.
"""

import re
from dataclasses import dataclass, field
from urllib.parse import quote

from . import _common as c
from .document import (
    ChartUnavailable, Document, Gap, Heading, IMAGE_TYPES, Image, PageBreak,
    Paragraph, Prompt, SignOff, Table, TableOfContents,
)


@dataclass(frozen=True)
class RenderResult:
    text: str
    assets: dict = field(default_factory=dict)   # file name -> bytes


_SPECIAL = re.compile(r'([\\`*_\[\]<>|~])')
_LINE_START = re.compile(r'^(\s*)(#{1,6}(?=\s)|[+\-](?=\s)|\d+[.)](?=\s)|>)')


def escape(text):
    """Text that Markdown shows as written."""
    lines = []
    for line in _SPECIAL.sub(r'\\\1', text).split('\n'):
        lines.append(_LINE_START.sub(
            lambda m: m.group(1) + '\\' + m.group(2), line))
    return '  \n'.join(lines)


def _cell(text):
    return _SPECIAL.sub(r'\\\1', text).replace('\r', '').replace(
        '\n', '<br>')


def _code(text):
    longest = max((len(m) for m in re.findall(r'`+', text)), default=0)
    fence = '`' * (longest + 1)
    pad = ' ' if text.startswith('`') or text.endswith('`') else ''
    return '%s%s%s%s%s' % (fence, pad, text, pad, fence)


def _link_target(url):
    safe = c.safe_link(url)
    if safe is None:
        return None
    return quote(safe, safe="/:?#&=+%@;,~!$*'-._").replace(
        '(', '%28').replace(')', '%29')


def _run(run):
    if run.text == '':
        return ''
    body = _code(run.text) if run.code else escape(run.text)
    lead = body[:len(body) - len(body.lstrip())]
    trail = body[len(body.rstrip()):]
    core = body.strip()
    if core and not run.code:
        if run.bold and run.italic:
            core = '***%s***' % core
        elif run.bold:
            core = '**%s**' % core
        elif run.italic:
            core = '*%s*' % core
    elif core and run.code and (run.bold or run.italic):
        core = '**%s**' % core if run.bold else '*%s*' % core
    target = _link_target(run.link) if run.link else None
    if target and core:
        core = '[%s](%s)' % (core, target)
    return lead + core + trail


def _meta_line(meta):
    parts = ['%s: %s' % (k, v) for k, v in c.meta_parts(meta)]
    return ' · '.join(escape(p) for p in parts)


def _table(block):
    header = '| ' + ' | '.join(_cell(x) for x in block.columns) + ' |'
    rule = '| ' + ' | '.join(
        '---:' if i in block.right_align else '---'
        for i in range(len(block.columns))) + ' |'
    body = ['| ' + ' | '.join(_cell(x) for x in row) + ' |'
            for row in block.rows]
    out = []
    if block.caption:
        out.append('*%s*' % escape(block.caption))
    out.append('\n'.join([header, rule] + body))
    return '\n\n'.join(out)


def _sign_off(block):
    table = Table(
        ('Order', 'Approver', 'Role', 'Decision', 'When', 'Version', 'Note'),
        [(str(i), e.name, e.role, c.SIGN_OFF_WORDS[e.state], e.at or '',
          '' if e.version is None else str(e.version), e.note or '')
         for i, e in enumerate(block.entries, 1)])
    return _table(table)


def write_markdown(document, include_sensitive=False):
    """Write the document as Markdown; returns a :class:`RenderResult`.

    ``include_sensitive`` is False unless the sender chose to include blocks
    flagged sensitive; they are replaced by a one-line note otherwise.
    """
    if not isinstance(document, Document):
        raise TypeError('write_markdown takes a Document')
    meta = document.meta
    assets = {}
    out = []
    if meta.classification:
        out.append('> **Classification: %s**' % escape(meta.classification))
    out.append('# %s' % escape(meta.title))
    line = _meta_line(meta)
    if line:
        out.append('*%s*' % line)

    for block in document.blocks:
        if c.omitted(block, include_sensitive):
            out.append('> *%s*' % c.SENSITIVE_NOTE)
            continue
        if isinstance(block, Heading):
            out.append('%s %s' % ('#' * (block.level + 1),
                                  escape(block.text)))
        elif isinstance(block, Paragraph):
            out.append(''.join(_run(r) for r in block.runs))
        elif isinstance(block, Gap):
            out.append('> *%s*' % escape(block.text))
        elif isinstance(block, Prompt):
            if block.filled:
                out.append(escape(block.text))
            else:
                out.append('> **%s:** %s' % (
                    c.UNFILLED_LABEL, escape(block.guidance)))
        elif isinstance(block, Table):
            out.append(_table(block))
        elif isinstance(block, Image):
            name = 'image-%d.%s' % (len(assets) + 1,
                                    IMAGE_TYPES[block.media_type])
            assets[name] = bytes(block.data)
            text = '![%s](%s)' % (escape(block.alt), name)
            if block.caption:
                text += '\n\n*%s*' % escape(block.caption)
            out.append(text)
        elif isinstance(block, ChartUnavailable):
            out.append('> **%s:** %s  \n> *%s*' % (
                c.CHART_LABEL, escape(block.reason), escape(block.alt)))
        elif isinstance(block, PageBreak):
            out.append('<!-- page break -->')
        elif isinstance(block, TableOfContents):
            items = c.outline(document.blocks, block.max_level,
                              include_sensitive)
            if items:
                base = min(b.level for b, _ in items)
                out.append('\n'.join(
                    '%s- [%s](#%s)' % ('  ' * (b.level - base),
                                       escape(b.text), a)
                    for b, a in items))
        elif isinstance(block, SignOff):
            out.append(_sign_off(block))

    footer = []
    if line:
        footer.append('*%s*' % line)
    if meta.classification:
        footer.append('**Classification: %s**' % escape(meta.classification))
    if footer:
        out.append('---')
        out.append('  \n'.join(footer))
    return RenderResult('\n\n'.join(out) + '\n', assets)
