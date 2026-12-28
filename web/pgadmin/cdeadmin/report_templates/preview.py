##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The preview of a template (docs/REPORTING.md RP-TPL-12, RP-D17, RP-D20, RP-D29, RP-D30).

``build_document`` turns a template, the parameters the person gave and a data provider into the resolved ``Document`` the Markdown and HTML
writers already render. The provider says where rows come from: the template's own **sample** data (marked as sample), or real data from a
source the person may read. Rules the preview keeps:

* **A gap is a gap** (RP-D20): a source the person may not read, or one that is not available, becomes a visible ``Gap`` with its reason; nothing is
  hidden or guessed.
* **A chart that cannot be drawn is a framed note** with its reason and its alternative text (RP-D30). Analytics displays are not drawn by reports yet.
* **A prompted field is empty and marked** with its guidance.
* A block flagged **sensitive** is kept in the document flagged, so the writers hide it unless the sender chose to include it.
* **Nothing is written, sent or logged** here. This is a preview, not a generated report: there is no editor, sign-off or send.
"""

from __future__ import annotations

import datetime
from typing import Any, Callable, Mapping

from ..report_engine import (ChartUnavailable, Document, Gap, Heading, Image, Meta, PageBreak, Paragraph, Prompt, Run, SignOff, SignOffEntry,
                             Table, TableOfContents)
from .model import TemplateError, normalize


class SourceUnavailable(Exception):
    """A source cannot be read now; the message is the reason shown in the gap."""


class NoAccess(SourceUnavailable):
    """The person may not see the source (RP-D20)."""


Provider = Callable[[Mapping], tuple[list[str], list[list[Any]]]]


def clean_parameters(template: Mapping, given: Mapping | None) -> dict[str, str]:
    """The parameter values the preview uses: given or default, each checked against its definition. Raises ``TemplateError`` naming the parameter."""
    given = dict(given or {})
    out: dict[str, str] = {}
    for param in template['parameters']:
        value = given.get(param['key'], param.get('default'))
        if value in (None, ''):
            if param['required']:
                raise TemplateError('%s is required.' % param['label'], 'parameters.%s' % param['key'])
            continue
        value = str(value)
        if len(value) > 200 or '\n' in value or '\r' in value:
            raise TemplateError('%s is one line of at most 200 characters.' % param['label'], 'parameters.%s' % param['key'])
        if param['type'] == 'number':
            try:
                float(value)
            except ValueError:
                raise TemplateError('%s must be a number.' % param['label'], 'parameters.%s' % param['key']) from None
        elif param['type'] == 'date':
            try:
                datetime.date.fromisoformat(value)
            except ValueError:
                raise TemplateError('%s must be a date written YYYY-MM-DD.' % param['label'], 'parameters.%s' % param['key']) from None
        elif param['type'] == 'choice' and value not in param['choices']:
            raise TemplateError('%s must be one of its choices.' % param['label'], 'parameters.%s' % param['key'])
        out[param['key']] = value
    unknown = sorted(set(given) - {p['key'] for p in template['parameters']})
    if unknown:
        raise TemplateError('The template has no parameter %s.' % unknown[0], 'parameters.%s' % unknown[0])
    return out


class _Context:
    def __init__(self, template, params, provider, meta_values, sample_mode):
        self.template, self.params, self.provider, self.meta, self.sample_mode = template, params, provider, meta_values, sample_mode
        self.notes: list[str] = []
        self.gaps = 0
        self.sensitive = 0
        self.prompts = 0

    def resolve(self, parts, group=None) -> str:
        out = []
        for part in parts:
            if 'text' in part:
                out.append(part['text'])
                continue
            kind, _, name = part['field'].partition(':')
            if kind == 'param':
                out.append(self.params.get(name, ''))
            elif kind == 'meta':
                out.append(str(self.meta.get(name) or ''))
            elif kind == 'group':
                out.append('' if group is None else str(group))
        return ''.join(out)

    def runs(self, parts, group=None):
        runs = []
        for part in parts:
            text = self.resolve([part], group)
            if text:
                runs.append(Run(text, bold=bool(part.get('bold')), italic=bool(part.get('italic'))))
        return runs or [Run('')]

    def rows(self, src):
        """``(columns, rows)`` of a source, or raises ``SourceUnavailable``."""
        if src['kind'] == 'sample':
            sample = self.template['samples'][src['name']]
            return list(sample['columns']), [list(r) for r in sample['rows']]
        if src['kind'] == 'imported':
            imported = self.template.get('imports', {}).get(src['name'])
            if imported is None:
                raise SourceUnavailable('the imported spreadsheet is not in this template')
            return list(imported['columns']), [list(r) for r in imported['rows']]
        if self.sample_mode:
            raise SourceUnavailable('real data is not used in a sample preview')
        if src['kind'] == 'incidents' and src.get('report') == 'timeline':
            chosen = str(self.params.get(src['param']) or '').strip()
            if not chosen:
                raise SourceUnavailable('no incident was chosen (the %s parameter is empty)' % src['param'])
            src = dict(src, incident=chosen)
        return self.provider(src)


def _number(text):
    try:
        return float(str(text).replace(',', ''))
    except ValueError:
        return None


def _compare(cell, op, constant):
    if op == 'contains':
        return constant.casefold() in str(cell).casefold()
    a, b = _number(cell), _number(constant)
    if op in ('less', 'greater') and a is not None and b is not None:
        return a < b if op == 'less' else a > b
    if op in ('less', 'greater'):
        return (str(cell) < constant) if op == 'less' else (str(cell) > constant)
    same = (a == b) if a is not None and b is not None else str(cell).strip().casefold() == constant.strip().casefold()
    return same if op == 'equals' else not same


def _holds(cond, ctx) -> bool:
    kind = cond['kind']
    if kind == 'parameter_equals':
        result = ctx.params.get(cond['param']) == cond['value']
    else:
        try:
            columns, rows = ctx.rows(cond['source'])
        except SourceUnavailable:
            return False                                    # a condition over a source that cannot be read is not met; the table says why
        if kind == 'rows_exist':
            result = bool(rows)
        else:
            if cond['field'] not in columns:
                return False
            index = columns.index(cond['field'])
            result = any(_compare(row[index], cond['op'], cond['value']) for row in rows)
    return (not result) if cond.get('negate') else result


def _format(cell, fmt):
    if cell is None or cell == '':
        return ''
    if fmt == 'number':
        value = _number(cell)
        return cell if value is None else ('{:,.0f}'.format(value) if value == int(value) else '{:,.2f}'.format(value))
    if fmt == 'percent':
        value = _number(cell)
        return cell if value is None else '{:.1f}%'.format(value)
    return str(cell)


def _table(block, ctx, columns, rows):
    index = {name: i for i, name in enumerate(columns)}
    wanted = [c for c in block['columns'] if c['field'] in index]
    missing = [c['field'] for c in block['columns'] if c['field'] not in index]
    if missing:
        ctx.notes.append('The source has no column %s.' % missing[0])
    if not wanted:
        raise SourceUnavailable('none of the table\'s columns is in the source')
    rows = list(rows)
    for key in reversed(block['sort']):
        if key['field'] in index:
            numeric = all(_number(r[index[key['field']]]) is not None for r in rows if r[index[key['field']]] not in (None, ''))
            rows.sort(key=lambda r: (_number(r[index[key['field']]]) or 0) if numeric else str(r[index[key['field']]]).casefold(),
                      reverse=key['descending'])
    if block.get('group_by') in index:
        g = index[block['group_by']]
        rows.sort(key=lambda r: str(r[g]).casefold())
    truncated = len(rows) > block['max_rows']
    rows = rows[:block['max_rows']]
    body = [tuple(_format(r[index[c['field']]], c['format']) for c in wanted) for r in rows]
    right = tuple(i for i, c in enumerate(wanted) if c['align'] == 'right' or c['format'] in ('number', 'percent'))
    totals = set(block['totals'])
    if totals and rows:
        total_row = []
        for c in wanted:
            if c['field'] in totals:
                values = [_number(r[index[c['field']]]) for r in rows]
                values = [v for v in values if v is not None]
                total_row.append(_format(sum(values), c['format'] if c['format'] != 'text' else 'number') if values else '')
            else:
                total_row.append('')
        total_row[0] = total_row[0] or 'Total'
        body.append(tuple(total_row))
    caption = block['caption'] or None
    if truncated:
        caption = ((caption + ' ') if caption else '') + '(first %d rows)' % block['max_rows']
    return Table([c['label'] for c in wanted], body, caption=caption, right_align=right, sensitive=block['sensitive'])


def _emit(blocks, ctx, out, group=None, group_rows=None):
    for block in blocks:
        kind = block['type']
        sens = block['sensitive']
        ctx.sensitive += 1 if sens else 0
        if kind == 'heading':
            text = ctx.resolve(block['text'], group).strip()
            out.append(Heading(block['level'], text or '(untitled)', sensitive=sens))
        elif kind == 'text':
            out.append(Paragraph(ctx.runs(block['content'], group), sensitive=sens))
        elif kind == 'table':
            try:
                columns, rows = ctx.rows(block['source'])
                if group_rows is not None and block['source'] == group_rows[0]:
                    rows = [r for r in rows if columns and str(r[columns.index(group_rows[1])]) == str(group)]
                out.append(_table(block, ctx, columns, rows))
            except NoAccess as error:
                ctx.gaps += 1
                out.append(Gap('No access to this data'))
                ctx.notes.append(str(error))
            except SourceUnavailable as error:
                ctx.gaps += 1
                out.append(Gap('This data is not available: %s' % error))
        elif kind == 'chart':
            out.append(ChartUnavailable('Analytics displays are not drawn in reports yet', block['alt']))
        elif kind == 'image':
            import base64
            out.append(Image(base64.b64decode(block['data']), block['media_type'], block['alt'], caption=block['caption'] or None, sensitive=sens))
        elif kind == 'page_break':
            out.append(PageBreak())
        elif kind == 'toc':
            out.append(TableOfContents(block['max_level']))
        elif kind == 'sign_off':
            out.append(SignOff([SignOffEntry(a['name'], a['role'], 'pending') for a in block['approvers']]))
        elif kind == 'prompt':
            ctx.prompts += 1
            out.append(Paragraph([Run(block['label'], bold=True)], sensitive=sens))
            out.append(Prompt(block['guidance'] or block['label'], None, sensitive=sens))
        elif kind == 'conditional':
            if _holds(block['condition'], ctx):
                _emit(block['blocks'], ctx, out, group, group_rows)
        elif kind == 'repeat':
            try:
                columns, rows = ctx.rows(block['source'])
            except SourceUnavailable as error:
                ctx.gaps += 1
                out.append(Gap('This repeated section has no data: %s' % error))
                continue
            if block['group_by'] not in columns:
                ctx.gaps += 1
                out.append(Gap('The source has no column %s to repeat by' % block['group_by']))
                continue
            at = columns.index(block['group_by'])
            seen = []
            for row in rows:
                value = str(row[at])
                if value not in seen:
                    seen.append(value)
            for value in sorted(seen, key=str.casefold)[:100]:
                _emit(block['blocks'], ctx, out, value, (block['source'], block['group_by']))


def build_document(template: Mapping, parameters: Mapping | None, provider: Provider | None, *, mode: str = 'sample', author: str | None = None,
                   version: int | None = None, now: datetime.datetime | None = None) -> tuple[Document, dict]:
    """The preview document and what the preview found: ``{'gaps', 'prompts', 'sensitive', 'notes', 'mode'}``.

    ``mode`` is ``sample`` (only the template's own sample data) or ``data`` (the provider's rows for sources of kind ``assets``; a sample source
    still reads the sample)."""
    if mode not in ('sample', 'data'):
        raise TemplateError('The preview mode is sample or data.', 'mode')
    template = normalize(template)
    params = clean_parameters(template, parameters)
    now = now or datetime.datetime.now(datetime.timezone.utc)
    stamp = now.strftime('%Y-%m-%d %H:%M UTC')
    title = template['name'] + (' (sample data)' if mode == 'sample' else '')
    meta_values = {'title': title, 'template': template['name'], 'version': version, 'generated_at': stamp, 'as_of': stamp, 'author': author,
                   'classification': template['classification']}
    ctx = _Context(template, params, provider or (lambda s: (_ for _ in ()).throw(SourceUnavailable('no data provider'))), meta_values,
                   mode == 'sample')
    blocks: list = []
    _emit(template['blocks'], ctx, blocks)
    document = Document(Meta(title=title, template_name=template['name'], template_version=version, generated_at=stamp, as_of=stamp, author=author,
                             classification=template['classification']), tuple(blocks))
    return document, {'mode': mode, 'gaps': ctx.gaps, 'prompts': ctx.prompts, 'sensitive': ctx.sensitive, 'notes': ctx.notes[:20]}
