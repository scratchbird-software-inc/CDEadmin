##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Markdown documents of a project (docs/DESIGN_PLANNING.md DP-DOC-04, 05, 07, DP-D3, DP-D23).

A document is a project asset (``workspace/markdown_documents.py``). This module is the host side of working with one: it **reads** the text into blocks (a small,
safe Markdown: headings, paragraphs, lists, quotes, code, tables, bold, italic, code, web links) so the screen draws them as elements and never as markup, resolves the
``[[kind:name]]`` links written in the text against the project (a link that does not resolve is **broken** and says why, never hidden), publishes a document or a
model's data dictionary through the Reporting writers (PDF, Word, ODT, HTML, Markdown), and searches documents and dictionary descriptions.

Nothing here fetches, executes or stores anything: raw HTML in the text is shown as text, a link is kept only for http, https and mailto, and an image is shown as
its address.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Mapping

from pgadmin.cdeadmin.report_engine import document as rd

from .service import DesignStoreError

MAX_BLOCKS = 5000
MAX_DEPTH = 3
SAFE_SCHEMES = ('http://', 'https://', 'mailto:')

# What a ``[[kind:name]]`` link can name, and what the other kinds say.
DESIGN_KINDS = {'model': 'erd', 'cube': 'cube', 'screen': 'screen', 'question': 'question', 'dashboard': 'dashboard'}
NOT_BUILT = {'diagram': 'Diagrams are not linkable yet', 'landscape': 'Landscapes are not built yet', 'whiteboard': 'Whiteboards are not built yet',
             'mindmap': 'Mind maps are not built yet'}
PUBLISH_FORMATS = {'pdf': ('application/pdf', 'pdf'), 'docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'docx'),
                   'odt': ('application/vnd.oasis.opendocument.text', 'odt'), 'html': ('text/html; charset=utf-8', 'html'), 'markdown': ('text/markdown; charset=utf-8', 'md')}


class DocumentRefused(DesignStoreError):
    """A refusal written to be shown."""


# -- reading the text -----------------------------------------------------------------------------------------------------------------------------------------
_HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
_RULE = re.compile(r'^\s{0,3}([-*_])(\s*\1){2,}\s*$')
_FENCE = re.compile(r'^\s{0,3}(```|~~~)\s*([\w+-]*)\s*$')
_ITEM = re.compile(r'^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$')
_QUOTE = re.compile(r'^\s{0,3}>\s?(.*)$')
_SEPARATOR = re.compile(r'^\s*\|?\s*:?-{1,}:?\s*(\|\s*:?-{1,}:?\s*)*\|?\s*$')
_REF = re.compile(r'\[\[([a-z]{2,20}):([^\]\n]{1,200})\]\]')
_LINK = re.compile(r'\[([^\]\n]{1,300})\]\(([^)\s]{1,2000})\)')
_CODE = re.compile(r'`([^`\n]+)`')
_BOLD = re.compile(r'\*\*(?=\S)(.+?)(?<=\S)\*\*|__(?=\S)(.+?)(?<=\S)__')
_ITALIC = re.compile(r'(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])|(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])')
_INLINE = [('code', _CODE), ('ref', _REF), ('link', _LINK), ('bold', _BOLD), ('italic', _ITALIC)]


def inline(text: str, depth: int = 0) -> list[dict[str, Any]]:
    """The inline pieces of one line of text: ``text``, ``code``, ``bold``, ``italic``, ``link`` (with its text and an address kept only if safe) and ``ref``."""
    out: list[dict[str, Any]] = []
    pos = 0
    while pos < len(text):
        best = None
        for kind, pattern in _INLINE:
            found = pattern.search(text, pos)
            if found and (best is None or found.start() < best[1].start()):
                best = (kind, found)
        if best is None:
            break
        kind, found = best
        if found.start() > pos:
            out.append({'t': 'text', 'text': text[pos:found.start()]})
        if kind == 'code':
            out.append({'t': 'code', 'text': found.group(1)})
        elif kind == 'ref':
            out.append({'t': 'ref', 'kind': found.group(1), 'name': found.group(2).strip()})
        elif kind == 'link':
            url = found.group(2)
            inner = inline(found.group(1), depth + 1) if depth < MAX_DEPTH else [{'t': 'text', 'text': found.group(1)}]
            if url.lower().startswith(SAFE_SCHEMES):
                out.append({'t': 'link', 'children': inner, 'url': url})
            else:
                out.append({'t': 'text', 'text': '%s (%s)' % (found.group(1), url)})            # an address of another kind is shown, never followed
        else:
            body = found.group(1) or found.group(2)
            out.append({'t': kind, 'children': inline(body, depth + 1) if depth < MAX_DEPTH else [{'t': 'text', 'text': body}]})
        pos = found.end()
    if pos < len(text):
        out.append({'t': 'text', 'text': text[pos:]})
    return out


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith('|'):
        line = line[1:]
    if line.endswith('|') and not line.endswith('\\|'):
        line = line[:-1]
    return [c.replace('\\|', '|').strip() for c in re.split(r'(?<!\\)\|', line)]


def parse(text: str) -> list[dict[str, Any]]:
    """Blocks of a document: ``heading`` (level 1 to 6), ``paragraph``, ``list`` (ordered or not, items with a depth), ``quote``, ``code``, ``table``, ``rule``."""
    lines = str(text).replace('\r\n', '\n').replace('\r', '\n').split('\n')
    blocks: list[dict[str, Any]] = []
    i = 0
    while i < len(lines) and len(blocks) < MAX_BLOCKS:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        fence = _FENCE.match(line)
        if fence:
            body = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(fence.group(1)):
                body.append(lines[i])
                i += 1
            i += 1
            blocks.append({'t': 'code', 'language': fence.group(2), 'text': '\n'.join(body)})
            continue
        head = _HEADING.match(line)
        if head:
            blocks.append({'t': 'heading', 'level': len(head.group(1)), 'children': inline(head.group(2))})
            i += 1
            continue
        if _RULE.match(line):
            blocks.append({'t': 'rule'})
            i += 1
            continue
        if '|' in line and i + 1 < len(lines) and _SEPARATOR.match(lines[i + 1]) and '|' in lines[i + 1] + '|' and '-' in lines[i + 1]:
            columns = _cells(line)
            rows = []
            i += 2
            while i < len(lines) and lines[i].strip() and '|' in lines[i]:
                cells = _cells(lines[i])
                rows.append((cells + [''] * len(columns))[:len(columns)])
                i += 1
            blocks.append({'t': 'table', 'columns': [inline(c) for c in columns], 'rows': [[inline(c) for c in r] for r in rows], 'plain': {'columns': columns, 'rows': rows}})
            continue
        if _QUOTE.match(line):
            body = []
            while i < len(lines) and _QUOTE.match(lines[i]):
                body.append(_QUOTE.match(lines[i]).group(1))
                i += 1
            blocks.append({'t': 'quote', 'children': inline(' '.join(b.strip() for b in body if b.strip()))})
            continue
        item = _ITEM.match(line)
        if item:
            ordered = item.group(2)[0].isdigit()
            items = []
            while i < len(lines):
                m = _ITEM.match(lines[i])
                if not m or m.group(2)[0].isdigit() != ordered:
                    break
                items.append({'depth': min(MAX_DEPTH, len(m.group(1).replace('\t', '    ')) // 2), 'children': inline(m.group(3))})
                i += 1
            blocks.append({'t': 'list', 'ordered': ordered, 'items': items})
            continue
        body = []
        while i < len(lines) and lines[i].strip() and not (_HEADING.match(lines[i]) or _FENCE.match(lines[i]) or _QUOTE.match(lines[i]) or _ITEM.match(lines[i]) or _RULE.match(lines[i])):
            body.append(lines[i].strip())
            i += 1
        blocks.append({'t': 'paragraph', 'children': inline(' '.join(body))})
    return blocks


def _walk(nodes: Iterable[Mapping[str, Any]]) -> Iterable[Mapping[str, Any]]:
    for node in nodes:
        yield node
        for child in node.get('children') or ():
            yield from _walk([child])


def _block_inlines(block: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    if block['t'] in ('heading', 'paragraph', 'quote'):
        yield from _walk(block['children'])
    elif block['t'] == 'list':
        for item in block['items']:
            yield from _walk(item['children'])
    elif block['t'] == 'table':
        for cell in list(block['columns']) + [c for r in block['rows'] for c in r]:
            yield from _walk(cell)


def refs_of(blocks: Iterable[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """The ``(kind, name)`` of every ``[[kind:name]]`` link in the blocks, once each, in order."""
    seen: dict[tuple[str, str], None] = {}
    for block in blocks:
        for node in _block_inlines(block):
            if node['t'] == 'ref':
                seen.setdefault((node['kind'], node['name']), None)
    return list(seen)


def plain(nodes: Iterable[Mapping[str, Any]]) -> str:
    return ''.join(n['text'] if 'text' in n else (n['name'] if n['t'] == 'ref' else plain(n.get('children') or ())) for n in nodes)


def outline(blocks: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [{'level': b['level'], 'text': plain(b['children'])} for b in blocks if b['t'] == 'heading']


# -- the links written in the text ----------------------------------------------------------------------------------------------------------------------------
class Targets:
    """What a link can reach, from the project: its designs, its documents, and a way to read a model's dictionary. Supplied by the route; a test hands it plain data."""

    def __init__(self, designs: Iterable[Mapping[str, Any]] = (), documents: Iterable[Mapping[str, Any]] = (),
                 dictionary: Callable[[str], list[Mapping[str, Any]]] | None = None, project_id: str = ''):
        self.designs, self.documents, self.dictionary, self.project_id = list(designs), list(documents), dictionary, project_id


def _same(a: Any, b: str) -> bool:
    return str(a or '').strip().casefold() == b.strip().casefold()


def resolve(refs: Iterable[tuple[str, str]], targets: Targets) -> dict[str, dict[str, Any]]:
    """Each link resolved or broken, keyed ``kind:name``. A name that matches more than one thing is broken, with that as the reason, never a guess."""
    out: dict[str, dict[str, Any]] = {}
    for kind, name in refs:
        key = '%s:%s' % (kind, name)
        broken = lambda why: {'kind': kind, 'name': name, 'state': 'broken', 'reason': why}  # noqa: E731
        if kind in DESIGN_KINDS:
            found = [d for d in targets.designs if d.get('kind') == DESIGN_KINDS[kind] and (_same(d.get('title'), name) or _same(d.get('name'), name))] \
                or [d for d in targets.designs if d.get('kind') == DESIGN_KINDS[kind] and _same(d.get('key'), name)]
            out[key] = ({'kind': kind, 'name': name, 'state': 'ok', 'target': {'type': 'design', 'design_kind': DESIGN_KINDS[kind], 'project_id': targets.project_id, 'design_id': found[0]['id']}}
                        if len(found) == 1 else broken('There is no %s with that name in this project.' % kind if not found else 'More than one %s has that name.' % kind))
        elif kind == 'document':
            found = [d for d in targets.documents if _same(d.get('name'), name) or _same(d.get('path'), name)]
            out[key] = ({'kind': kind, 'name': name, 'state': 'ok', 'target': {'type': 'document', 'project_id': targets.project_id, 'asset_id': found[0]['asset_id']}}
                        if len(found) == 1 else broken('There is no document with that name in this project.' if not found else 'More than one document has that name.'))
        elif kind == 'dictionary':
            out[key] = _resolve_dictionary(name, targets, broken)
        elif kind in NOT_BUILT:
            out[key] = broken(NOT_BUILT[kind] + '.')
        else:
            out[key] = broken('"%s" is not a kind of link. Use model, cube, screen, question, dashboard, document or dictionary.' % kind)
    return out


def _resolve_dictionary(name: str, targets: Targets, broken: Callable[[str], dict]) -> dict[str, Any]:
    model, _, rest = name.partition('/')
    found = [d for d in targets.designs if d.get('kind') == 'erd' and (_same(d.get('title'), model) or _same(d.get('name'), model) or _same(d.get('key'), model))]
    if len(found) != 1:
        return broken('There is no model called "%s" in this project.' % model.strip() if not found else 'More than one model has that name.')
    target = {'type': 'dictionary', 'project_id': targets.project_id, 'design_id': found[0]['id'], 'element_id': None}
    if rest.strip():
        table, _, column = rest.strip().partition('.')
        rows = targets.dictionary(found[0]['id']) if targets.dictionary else []
        hit = [r for r in rows if r['level'] == 'physical' and _same(r['table'], table) and ((not column and r['kind'] == 'table') or (column and r['kind'] == 'column' and _same(r['name'], column)))]
        if not hit:
            return broken('The model has no %s in its dictionary.' % ('column %s.%s' % (table, column) if column else 'table %s' % table))
        target['element_id'] = hit[0]['element_id']
    return {'kind': 'dictionary', 'name': name, 'state': 'ok', 'target': target}


def preview(text: str, targets: Targets) -> dict[str, Any]:
    """What the screen draws: the blocks, the outline, and every link resolved or broken."""
    blocks = parse(text)
    links = resolve(refs_of(blocks), targets)
    return {'blocks': blocks, 'outline': outline(blocks), 'links': links, 'broken': sorted(k for k, v in links.items() if v['state'] == 'broken'), 'words': len(re.findall(r'\w+', text))}


# -- publishing through the Reporting writers -----------------------------------------------------------------------------------------------------------------
def _runs(nodes: Iterable[Mapping[str, Any]], links: Mapping[str, Mapping[str, Any]], bold=False, italic=False) -> list[rd.Run]:
    runs: list[rd.Run] = []
    for node in nodes:
        t = node['t']
        if t == 'text':
            runs.append(rd.Run(node['text'], bold=bold, italic=italic))
        elif t == 'code':
            runs.append(rd.Run(node['text'], code=True, bold=bold, italic=italic))
        elif t == 'bold':
            runs.extend(_runs(node['children'], links, True, italic))
        elif t == 'italic':
            runs.extend(_runs(node['children'], links, bold, True))
        elif t == 'link':
            runs.extend(rd.Run(r.text, bold=r.bold, italic=r.italic, code=r.code, link=node['url']) for r in _runs(node['children'], links, bold, italic))
        elif t == 'ref':
            found = links.get('%s:%s' % (node['kind'], node['name']), {})
            runs.append(rd.Run(node['name'] if found.get('state') == 'ok' else '%s (broken link)' % node['name'], bold=bold, italic=True))
    return runs or [rd.Run('')]


def to_report_document(title: str, blocks: list[Mapping[str, Any]], links: Mapping[str, Mapping[str, Any]], *, author: str | None = None, now: datetime | None = None) -> rd.Document:
    """The document as a Reporting document. Lists become paragraphs with their marks, a quote an italic paragraph and a code block one code paragraph per line; a rule is
    a page break only when it is the last thing before a heading, otherwise it is dropped (the writers have no line)."""
    out: list[Any] = []
    for block in blocks:
        t = block['t']
        if t == 'heading':
            out.append(rd.Heading(min(block['level'], rd.MAX_HEADING_LEVEL), plain(block['children']) or ' '))
        elif t == 'paragraph':
            out.append(rd.Paragraph(_runs(block['children'], links)))
        elif t == 'quote':
            out.append(rd.Paragraph([rd.Run('“'), *[rd.Run(r.text, bold=r.bold, italic=True, code=r.code, link=r.link) for r in _runs(block['children'], links)], rd.Run('”')]))
        elif t == 'list':
            for number, item in enumerate(block['items'], 1):
                mark = '%d. ' % number if block['ordered'] else '• '
                out.append(rd.Paragraph([rd.Run('    ' * item['depth'] + mark), *_runs(item['children'], links)]))
        elif t == 'code':
            for line in (block['text'] or ' ').split('\n'):
                out.append(rd.Paragraph([rd.Run(line or ' ', code=True)]))
        elif t == 'table':
            data = block['plain']
            out.append(rd.Table(data['columns'], data['rows']))
        elif t == 'rule':
            continue
    meta = rd.Meta(title=title or 'Document', generated_at=(now or datetime.now(timezone.utc)).strftime('%Y-%m-%d %H:%M UTC'), author=author)
    return rd.Document(meta, tuple(out))


def dictionary_document(read: Mapping[str, Any], *, author: str | None = None, now: datetime | None = None) -> rd.Document:
    """A model's data dictionary as a Reporting document: one section per table with its description, owner and sensitivity, and a table of its columns."""
    blocks: list[Any] = [rd.Heading(1, 'Data dictionary: %s' % read['title']),
                         rd.Paragraph('Saved version %s of the model. %d tables, %d columns, %d described.' % (
                             read['version'], read['counts']['tables'], read['counts']['columns'], read['counts']['described']))]
    for level, word in (('physical', 'Physical level'), ('logical', 'Logical level')):
        tables = [r for r in read['rows'] if r['level'] == level and r['kind'] == 'table']
        if not tables:
            continue
        blocks.append(rd.Heading(2, word))
        for table in tables:
            blocks.append(rd.Heading(3, table['table']))
            facts = [table['description'] or 'Not described.'] + (['Owner: %s.' % table['owner']] if table['owner'] else []) + (['Sensitivity: %s.' % table['sensitivity']] if table['sensitivity'] else [])
            blocks.append(rd.Paragraph(' '.join(facts)))
            columns = [r for r in read['rows'] if r['level'] == level and r['kind'] == 'column' and r['table_id'] == table['table_id']]
            if columns:
                blocks.append(rd.Table(['Column', 'Type', 'Key', 'Description', 'Owner', 'Sensitivity'], [[
                    c['name'], c['datatype'] + ('' if c['nullable'] is not False else ' not null'),
                    ', '.join(x for x in (('primary' if c['pk'] else ''), ('unique' if c['unique'] else ''), ('refers to ' + c['references'] if c['references'] else '')) if x),
                    c['description'], c['owner'], c['sensitivity']] for c in columns]))
    return rd.Document(rd.Meta(title='Data dictionary: %s' % read['title'], generated_at=(now or datetime.now(timezone.utc)).strftime('%Y-%m-%d %H:%M UTC'), author=author), tuple(blocks))


def publish(document: rd.Document, fmt: str, *, filename: str) -> dict[str, Any]:
    """The document written in one format by the Reporting writers: ``{filename, content_type, data}``."""
    if fmt not in PUBLISH_FORMATS:
        raise DocumentRefused('Publish as one of: %s.' % ', '.join(sorted(PUBLISH_FORMATS)))
    from pgadmin.cdeadmin.report_engine import docx, html, markdown, odt, pdf
    writer = {'pdf': pdf.write_pdf, 'docx': docx.write_docx, 'odt': odt.write_odt, 'html': html.write_html, 'markdown': markdown.write_markdown}[fmt]
    data = writer(document)
    data = getattr(data, 'text', data)                                                          # the Markdown writer returns its text and the images it names
    if isinstance(data, str):
        data = data.encode('utf-8')
    stem = re.sub(r'[^A-Za-z0-9._-]+', '-', filename).strip('-.')[:80] or 'document'
    content_type, extension = PUBLISH_FORMATS[fmt]
    return {'filename': '%s.%s' % (stem, extension), 'content_type': content_type, 'data': data}


# -- search ---------------------------------------------------------------------------------------------------------------------------------------------------
def _excerpt(text: str, at: int, size: int = 80) -> str:
    start = max(0, at - size // 2)
    return ('…' if start else '') + re.sub(r'\s+', ' ', text[start:start + size + 40]).strip() + ('…' if start + size + 40 < len(text) else '')


def search(query: str, documents: Iterable[Mapping[str, Any]], dictionaries: Iterable[Mapping[str, Any]] = (), *, limit: int = 100) -> list[dict[str, Any]]:
    """Documents (``{asset_id, name, text}``) and dictionary descriptions, owners and names (``{design_id, title, rows}``) that contain the words, case ignored."""
    needle = str(query or '').strip().casefold()
    if len(needle) < 2 or len(needle) > 100:
        raise DocumentRefused('Search for two to one hundred characters.')
    found: list[dict[str, Any]] = []
    for doc in documents:
        text = str(doc.get('text') or '')
        at = text.casefold().find(needle)
        if at >= 0 or needle in str(doc.get('name') or '').casefold():
            found.append({'kind': 'document', 'title': doc.get('name'), 'where': 'text' if at >= 0 else 'title', 'excerpt': _excerpt(text, max(at, 0)), 'asset_id': doc.get('asset_id'),
                          'hits': text.casefold().count(needle)})
    for model in dictionaries:
        for row in model.get('rows') or ():
            where = next((w for w in ('description', 'owner', 'name') if needle in str(row.get(w) or '').casefold()), None)
            if where:
                label = row['table'] + ('.%s' % row['name'] if row['kind'] == 'column' else '')
                found.append({'kind': 'dictionary', 'title': '%s: %s' % (model.get('title'), label), 'where': where, 'excerpt': _excerpt(str(row.get(where) or ''), 0),
                              'design_id': model.get('design_id'), 'element_id': row['element_id']})
    return found[:limit]
