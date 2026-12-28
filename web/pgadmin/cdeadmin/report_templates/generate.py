##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Generating a report from a template (docs/REPORTING.md RP-RPT, RP-D9, RP-D10, RP-D17, RP-D20, RP-D30).

``build_parts`` runs a template with the person's parameters and a data provider and returns the report as an ordered list of **parts**: a
heading, a paragraph, a table, a prompted field, a gap, a chart, a picture, a page break, a table of contents, a sign-off block. A part is the unit
a person can edit and the unit regeneration keeps apart (RP-D9): it holds what was **generated** and, if the person changed it, what they **edited**;
a part the person added holds only what they **wrote**. Every filled part carries a **source note** (principle 2) and the time its data was read.

``parts_to_document`` turns parts (and the sign-off record) into the resolved ``Document`` the writers render. ``merge`` does a regeneration
(RP-D10): new generated parts replace the old ones, a person's edit is kept when the generated text under it has not changed, and a part whose
generated text changed under an edit is a **conflict** the person resolves (keep mine, take new, show both); nothing is overwritten silently.

The data provider says where rows come from (``provider(source)``); the chart provider draws a chart block (``charts(block, columns, rows)``) or raises
``SourceUnavailable``. Neither writes anything.
"""

from __future__ import annotations

import base64
import copy
import datetime
from typing import Any, Callable, Mapping

from ..report_engine import (ChartUnavailable, Document, Gap, Heading, Image, Meta, PageBreak, Paragraph, Prompt, Run, SignOff, SignOffEntry, Table,
                             TableOfContents)
from .model import TemplateError, normalize
from .preview import NoAccess, SourceUnavailable, _Context, _compare, _format, _holds, _number, clean_parameters

KINDS = ('heading', 'paragraph', 'table', 'prompt', 'gap', 'chart', 'chart_unavailable', 'image', 'page_break', 'toc', 'sign_off')
EDITABLE = ('heading', 'paragraph', 'prompt')
Provider = Callable[[Mapping], tuple[list[str], list[list[Any]]]]
ChartProvider = Callable[[Mapping, list[str], list[list[Any]]], bytes]


def _stamp(moment: datetime.datetime) -> str:
    return moment.strftime('%Y-%m-%dT%H:%M:%SZ')


def _label(src: Mapping) -> str:
    if src['kind'] == 'sample':
        return 'sample data "%s"' % src['name']
    if src['kind'] == 'assets':
        return 'Project Manager assets: %s' % src['asset_type']
    if src['kind'] == 'display':
        return 'Analytics display %s' % src.get('display', '')
    if src['kind'] == 'journal':
        return 'your activity journal, last %d day%s%s' % (src['days'], '' if src['days'] == 1 else 's', ', %s' % src['category'] if src.get('category') else '')
    if src['kind'] == 'health':
        return 'Health Reporter %s, last %d day%s' % (src['report'], src['days'], '' if src['days'] == 1 else 's')
    if src['kind'] == 'incidents':
        return ('the timeline of the chosen incident' if src['report'] == 'timeline' else 'your incidents (%s), last %d days' % (src['report'], src['days']))
    if src['kind'] == 'backup':
        return 'the backup record (%s)%s' % (src['report'], ', last %d days' % src['days'] if src['report'] == 'records' else '')
    if src['kind'] == 'imported':
        return 'imported spreadsheet "%s"' % src['name']
    if src['kind'] == 'connections':
        return 'your registered connections'
    if src['kind'] == 'principals':
        return 'the principals of server %d' % src['sid']
    return '%s: %s' % (src['kind'], src.get('name') or src.get('dataset') or '')


def _part(key, block_id, kind, generated, *, sensitive=False, source=None, as_of=None) -> dict:
    return {'key': key, 'block_id': block_id, 'kind': kind, 'origin': 'generated', 'sensitive': bool(sensitive), 'generated': generated, 'edited': None,
            'source': source, 'as_of': as_of, 'conflict': None}


def build_parts(template: Mapping, parameters: Mapping | None, provider: Provider, *, now: datetime.datetime, author: str | None = None,
                version: int | None = None, charts: ChartProvider | None = None) -> tuple[list[dict], dict]:
    """``(parts, found)``: the generated parts, and ``{'gaps', 'prompts', 'sensitive', 'notes'}``. Every part carries the time it was read (``as_of``)."""
    template = normalize(template)
    params = clean_parameters(template, parameters)
    stamp = _stamp(now)
    human = now.strftime('%Y-%m-%d %H:%M UTC')
    meta_values = {'title': template['name'], 'template': template['name'], 'version': version, 'generated_at': human, 'as_of': human, 'author': author,
                   'classification': template['classification']}
    ctx = _Context(template, params, provider, meta_values, False)
    parts: list[dict] = []

    def run(blocks, trail, group=None, group_rows=None):
        for block in blocks:
            key = '#'.join(trail + [block['id']])
            kind = block['type']
            sens = block['sensitive']
            ctx.sensitive += 1 if sens else 0
            if kind == 'heading':
                text = ctx.resolve(block['text'], group).strip() or '(untitled)'
                parts.append(_part(key, block['id'], 'heading', {'level': block['level'], 'text': text}, sensitive=sens, as_of=stamp))
            elif kind == 'text':
                runs = [{'text': r.text, 'bold': r.bold, 'italic': r.italic} for r in ctx.runs(block['content'], group)]
                parts.append(_part(key, block['id'], 'paragraph', {'runs': runs}, sensitive=sens, as_of=stamp))
            elif kind == 'table':
                try:
                    columns, rows = ctx.rows(block['source'])
                    if group_rows is not None and block['source'] == group_rows[0]:
                        rows = [r for r in rows if columns and str(r[columns.index(group_rows[1])]) == str(group)]
                    table = _table_part(block, ctx, columns, rows)
                    note = '%s, %d row%s' % (_label(block['source']), len(rows), '' if len(rows) == 1 else 's')
                    parts.append(_part(key, block['id'], 'table', table, sensitive=sens, source=note, as_of=stamp))
                except NoAccess as error:
                    ctx.gaps += 1
                    ctx.notes.append(str(error))
                    parts.append(_part(key, block['id'], 'gap', {'text': 'No access to this data'}, sensitive=sens, source=_label(block['source']), as_of=stamp))
                except SourceUnavailable as error:
                    ctx.gaps += 1
                    parts.append(_part(key, block['id'], 'gap', {'text': 'This data is not available: %s' % error}, sensitive=sens,
                                       source=_label(block['source']), as_of=stamp))
            elif kind == 'chart':
                parts.append(_chart_part(block, key, ctx, charts, stamp))
            elif kind == 'image':
                parts.append(_part(key, block['id'], 'image', {'data': block['data'], 'media_type': block['media_type'], 'alt': block['alt'],
                                                                'caption': block['caption']}, sensitive=sens, as_of=stamp))
            elif kind == 'page_break':
                parts.append(_part(key, block['id'], 'page_break', {}, as_of=stamp))
            elif kind == 'toc':
                parts.append(_part(key, block['id'], 'toc', {'max_level': block['max_level']}, as_of=stamp))
            elif kind == 'sign_off':
                parts.append(_part(key, block['id'], 'sign_off', {'approvers': copy.deepcopy(block['approvers']), 'self_approval': block.get('self_approval', False)}, as_of=stamp))
            elif kind == 'prompt':
                ctx.prompts += 1
                parts.append(_part(key, block['id'], 'prompt', {'label': block['label'], 'guidance': block['guidance'] or block['label'],
                                                                'needed_to_send': block['needed_to_send']}, sensitive=sens, as_of=stamp))
            elif kind == 'conditional':
                if _holds(block['condition'], ctx):
                    run(block['blocks'], trail, group, group_rows)
            elif kind == 'repeat':
                try:
                    columns, rows = ctx.rows(block['source'])
                except SourceUnavailable as error:
                    ctx.gaps += 1
                    parts.append(_part(key, block['id'], 'gap', {'text': 'This repeated section has no data: %s' % error}, source=_label(block['source']), as_of=stamp))
                    continue
                if block['group_by'] not in columns:
                    ctx.gaps += 1
                    parts.append(_part(key, block['id'], 'gap', {'text': 'The source has no column %s to repeat by' % block['group_by']}, as_of=stamp))
                    continue
                at = columns.index(block['group_by'])
                seen = []
                for row in rows:
                    value = str(row[at])
                    if value not in seen:
                        seen.append(value)
                for value in sorted(seen, key=str.casefold)[:100]:
                    run(block['blocks'], trail + ['%s=%s' % (block['id'], value)], value, (block['source'], block['group_by']))
    run(template['blocks'], [])
    seen_keys: dict[str, int] = {}
    for part in parts:                                    # a key is unique even if a block is run twice (the same block inside two repeats of equal value)
        n = seen_keys.get(part['key'], 0)
        seen_keys[part['key']] = n + 1
        if n:
            part['key'] = '%s~%d' % (part['key'], n)
    return parts, {'gaps': ctx.gaps, 'prompts': ctx.prompts, 'sensitive': ctx.sensitive, 'notes': ctx.notes[:20]}


def _table_part(block, ctx, columns, rows) -> dict:
    from .preview import _table
    table = _table(block, ctx, columns, rows)
    return {'columns': list(table.columns), 'rows': [list(r) for r in table.rows], 'caption': table.caption, 'right_align': list(table.right_align)}


def _chart_part(block, key, ctx, charts, stamp) -> dict:
    ref = block['display']
    note = 'Analytics display %s' % ref['display']
    if charts is None:
        return _part(key, block['id'], 'chart_unavailable', {'reason': 'Analytics displays are not drawn in this report', 'alt': block['alt'], 'caption': block['caption']},
                     sensitive=block['sensitive'], source=note, as_of=stamp)
    try:
        columns, rows = ctx.provider({'kind': 'display', 'job_id': ref['job_id'], 'display': ref['display']})
        png = charts(block, columns, rows)
    except NoAccess:
        ctx.gaps += 1
        return _part(key, block['id'], 'gap', {'text': 'No access to this data'}, sensitive=block['sensitive'], source=note, as_of=stamp)
    except SourceUnavailable as error:
        return _part(key, block['id'], 'chart_unavailable', {'reason': str(error), 'alt': block['alt'], 'caption': block['caption']}, sensitive=block['sensitive'],
                     source=note, as_of=stamp)
    return _part(key, block['id'], 'chart', {'png': base64.b64encode(png).decode(), 'alt': block['alt'], 'caption': block['caption'], 'width': block['width']},
                 sensitive=block['sensitive'], source=note, as_of=stamp)


# -- the parts as a document -----------------------------------------------------------------------------------------------------------------------------------------------------
def effective(part: Mapping) -> Mapping:
    """What the report shows for a part: the person's edit if there is one, else what was generated or written."""
    return part['edited'] if part.get('edited') is not None else part['generated']


def parts_to_document(parts: list[Mapping], meta: Meta, *, signoff: list[Mapping] | None = None) -> Document:
    """The document the writers render. ``signoff`` is the recorded approvals (name, role, state, at, version, note) shown in the sign-off block."""
    blocks: list = []
    for part in parts:
        kind, data, sens = part['kind'], effective(part), part.get('sensitive', False)
        if kind == 'heading':
            blocks.append(Heading(data['level'], data['text'].strip() or '(untitled)', sensitive=sens))
        elif kind == 'paragraph':
            blocks.append(Paragraph([Run(r['text'], bold=r.get('bold', False), italic=r.get('italic', False)) for r in data['runs']] or [Run('')], sensitive=sens))
        elif kind == 'table':
            blocks.append(Table(data['columns'], [tuple(r) for r in data['rows']], caption=data.get('caption'), right_align=tuple(data.get('right_align') or ()),
                                sensitive=sens))
        elif kind == 'prompt':
            blocks.append(Paragraph([Run(part['generated']['label'], bold=True)], sensitive=sens))
            answer = (part['edited'] or {}).get('text') if part.get('edited') is not None else None
            blocks.append(Prompt(part['generated']['guidance'], answer, sensitive=sens))
        elif kind == 'gap':
            blocks.append(Gap(data['text']))
        elif kind == 'chart':
            blocks.append(Image(base64.b64decode(data['png']), 'image/png', data['alt'], caption=data.get('caption') or None, sensitive=sens))
        elif kind == 'chart_unavailable':
            blocks.append(ChartUnavailable(data['reason'], data['alt']))
        elif kind == 'image':
            blocks.append(Image(base64.b64decode(data['data']), data['media_type'], data['alt'], caption=data.get('caption') or None, sensitive=sens))
        elif kind == 'page_break':
            blocks.append(PageBreak())
        elif kind == 'toc':
            blocks.append(TableOfContents(data['max_level']))
        elif kind == 'sign_off':
            entries = signoff or [{'name': a['name'], 'role': a['role'], 'state': 'pending'} for a in data['approvers']]
            blocks.append(SignOff([SignOffEntry(e['name'], e.get('role', ''), e['state'], e.get('at'), e.get('version'), e.get('note')) for e in entries]))
    return Document(meta, tuple(blocks))


def unfilled_prompts(parts: list[Mapping]) -> list[str]:
    """The keys of prompted fields marked needed-to-send that are still empty (RP-D24): a report with any is not sent."""
    out = []
    for part in parts:
        if part['kind'] == 'prompt' and part['generated'].get('needed_to_send'):
            text = (part.get('edited') or {}).get('text') if part.get('edited') is not None else None
            if not (text and text.strip()):
                out.append(part['key'])
    return out


def sensitive_parts(parts: list[Mapping]) -> list[dict]:
    return [{'key': p['key'], 'kind': p['kind']} for p in parts if p.get('sensitive')]


# -- editing ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
class EditError(ValueError):
    pass


def _find(parts, key):
    for i, part in enumerate(parts):
        if part['key'] == key:
            return i
    raise EditError('That part of the report does not exist.')


def edit_part(parts: list[dict], key: str, content: Mapping) -> list[dict]:
    """The person's change to one part: a heading's text, a paragraph's runs, or a prompted field's answer. The generated text is kept beside it."""
    parts = copy.deepcopy(parts)
    i = _find(parts, key)
    part = parts[i]
    if part['kind'] not in EDITABLE:
        raise EditError('A %s is generated and is not edited by hand.' % part['kind'].replace('_', ' '))
    if part['kind'] == 'heading':
        text = content.get('text')
        if not isinstance(text, str) or not text.strip() or len(text) > 300 or '\n' in text:
            raise EditError('A heading is one line of text.')
        edited = {'level': part['generated']['level'] if part['generated'] else content.get('level', 2), 'text': text}
    elif part['kind'] == 'paragraph':
        runs = content.get('runs')
        if not isinstance(runs, list) or not runs or len(runs) > 60 or any(not isinstance(r, Mapping) or not isinstance(r.get('text'), str) or len(r['text']) > 4000 for r in runs):
            raise EditError('A paragraph is a list of text pieces.')
        edited = {'runs': [{'text': r['text'], 'bold': bool(r.get('bold')), 'italic': bool(r.get('italic'))} for r in runs]}
    else:
        text = content.get('text')
        if not isinstance(text, str) or len(text) > 8000:
            raise EditError('An answer is text of at most 8000 characters.')
        edited = {'text': text}
    if part['origin'] == 'generated' and part['generated'] == edited:
        part['edited'] = None                                              # put back exactly as generated: no edit
    else:
        part['edited'] = edited
    if part['origin'] == 'generated' and part['kind'] != 'prompt' and part['edited'] is not None:
        part['edited_from'] = copy.deepcopy(part['generated'])               # what the text was when the person changed it: the basis of a conflict later
    elif part['kind'] == 'prompt' or part['edited'] is None:
        part.pop('edited_from', None)
    part['conflict'] = None
    return parts


def revert_part(parts: list[dict], key: str) -> list[dict]:
    parts = copy.deepcopy(parts)
    part = parts[_find(parts, key)]
    if part['origin'] != 'generated':
        raise EditError('A part you wrote has nothing generated to go back to.')
    part['edited'] = None
    part['conflict'] = None
    part.pop('edited_from', None)
    return parts


def add_written(parts: list[dict], after: str | None, kind: str, content: Mapping, new_key: str) -> list[dict]:
    """A paragraph or heading the person writes (RP-D9: marked as theirs), placed after a part or at the start."""
    if kind not in ('paragraph', 'heading'):
        raise EditError('You can add a paragraph or a heading.')
    parts = copy.deepcopy(parts)
    part = {'key': new_key, 'block_id': None, 'kind': kind, 'origin': 'written', 'sensitive': False, 'generated': None, 'edited': None, 'source': None,
            'as_of': None, 'conflict': None}
    at = 0 if after is None else _find(parts, after) + 1
    parts.insert(at, part)
    return edit_part_written(parts, new_key, content)


def edit_part_written(parts, key, content):
    parts = copy.deepcopy(parts)
    part = parts[_find(parts, key)]
    if part['origin'] != 'written':
        raise EditError('This part was generated.')
    if part['kind'] == 'heading':
        text = content.get('text')
        if not isinstance(text, str) or not text.strip() or len(text) > 300 or '\n' in text:
            raise EditError('A heading is one line of text.')
        part['edited'] = {'level': int(content.get('level') or 2) if 1 <= int(content.get('level') or 2) <= 4 else 2, 'text': text}
    else:
        runs = content.get('runs')
        if not isinstance(runs, list) or not runs or any(not isinstance(r, Mapping) or not isinstance(r.get('text'), str) or len(r['text']) > 4000 for r in runs):
            raise EditError('A paragraph is a list of text pieces.')
        part['edited'] = {'runs': [{'text': r['text'], 'bold': bool(r.get('bold')), 'italic': bool(r.get('italic'))} for r in runs]}
    return parts


def remove_written(parts: list[dict], key: str) -> list[dict]:
    parts = copy.deepcopy(parts)
    i = _find(parts, key)
    if parts[i]['origin'] != 'written':
        raise EditError('A generated part cannot be removed; edit it or regenerate.')
    del parts[i]
    return parts


def move_written(parts: list[dict], key: str, delta: int) -> list[dict]:
    parts = copy.deepcopy(parts)
    i = _find(parts, key)
    if parts[i]['origin'] != 'written':
        raise EditError('Only a part you wrote can be moved.')
    j = i + delta
    if not 0 <= j < len(parts):
        return parts
    parts[i], parts[j] = parts[j], parts[i]
    return parts


# -- regenerating -------------------------------------------------------------------------------------------------------------------------------------------------------------------
def merge(old: list[dict], fresh: list[dict]) -> tuple[list[dict], dict]:
    """The report after a regeneration (RP-D10). ``fresh`` is the newly generated list. Returns ``(parts, summary)``.

    * A part present in both: the new generated content replaces the old. If the person had edited it and the generated text under the edit is
      **unchanged**, the edit is kept. If it **changed**, the edit is kept as is and the part is marked a **conflict** holding the new text.
    * A prompted field keeps its answer whatever happens (an answer does not depend on generated text).
    * A part that is new appears; a part that no longer generates is dropped unless the person edited it (then it stays as theirs, marked ``orphan``).
    * Parts the person wrote stay, after the same part they followed.
    """
    old_by_key = {p['key']: p for p in old}
    out: list[dict] = []
    conflicts = kept = new = dropped = 0
    fresh_keys = {p['key'] for p in fresh}
    # parts written by the person, with the generated part each one followed
    after: dict[str | None, list[dict]] = {}
    last_generated = None
    for part in old:
        if part['origin'] == 'written':
            after.setdefault(last_generated, []).append(part)
        else:
            last_generated = part['key']
    out.extend(after.pop(None, []))
    for part in fresh:
        previous = old_by_key.get(part['key'])
        merged = copy.deepcopy(part)
        if previous is None:
            new += 1
        else:
            if previous.get('edited') is not None:
                merged['edited'] = copy.deepcopy(previous['edited'])
                if part['kind'] == 'prompt':
                    kept += 1
                else:
                    base = previous.get('edited_from') or previous['generated']
                    merged['edited_from'] = copy.deepcopy(base)
                    if base == part['generated']:
                        kept += 1
                    else:
                        conflicts += 1
                        merged['conflict'] = {'mine': copy.deepcopy(previous['edited']), 'new': copy.deepcopy(part['generated'])}
            elif previous.get('conflict'):
                merged['conflict'] = previous['conflict']
        out.append(merged)
        out.extend(after.pop(part['key'], []))
    for part in old:
        if part['origin'] == 'generated' and part['key'] not in fresh_keys:
            if part.get('edited') is not None:
                orphan = copy.deepcopy(part)
                orphan['orphan'] = True
                out.append(orphan)
                kept += 1
            else:
                dropped += 1
    for leftover in after.values():                      # written parts that followed a part that is gone go to the end
        out.extend(leftover)
    return out, {'conflicts': conflicts, 'kept_edits': kept, 'new_parts': new, 'dropped_parts': dropped}


def refresh_selected(old: list[dict], fresh: list[dict], blocks: set) -> list[dict]:
    """A regeneration of some template blocks only (RP-D17): every other part keeps what it had, including the time it was read, so the report carries
    more than one data time and is *mixed* (see ``is_mixed``). Parts that are new are added from ``fresh``."""
    old_by_key = {p['key']: p for p in old if p['origin'] == 'generated'}
    out = []
    for part in fresh:
        before = old_by_key.get(part['key'])
        out.append(part if before is None or part['block_id'] in blocks else {**before})
    return out


def is_mixed(parts: list[Mapping]) -> bool:
    return len({p['as_of'] for p in parts if p['origin'] == 'generated' and p.get('as_of')}) > 1


def resolve_conflict(parts: list[dict], key: str, choice: str) -> list[dict]:
    """``keep_mine`` keeps the person's text; ``take_new`` drops their edit for the newly generated text; ``show_both`` keeps theirs and adds the new text after it."""
    parts = copy.deepcopy(parts)
    i = _find(parts, key)
    part = parts[i]
    if not part.get('conflict'):
        raise EditError('That part has no conflict.')
    if choice == 'keep_mine':
        pass
    elif choice == 'take_new':
        part['edited'] = None
        part.pop('edited_from', None)
    elif choice == 'show_both':
        both = {'key': '%s~new' % part['key'], 'block_id': part['block_id'], 'kind': part['kind'], 'origin': 'written', 'sensitive': part['sensitive'],
                'generated': None, 'edited': copy.deepcopy(part['conflict']['new']), 'source': part['source'], 'as_of': part['as_of'], 'conflict': None}
        parts.insert(i + 1, both)
    else:
        raise EditError('Choose keep_mine, take_new or show_both.')
    part['conflict'] = None
    if choice != 'take_new' and part.get('edited') is not None:
        part['edited_from'] = copy.deepcopy(part['generated'])
    return parts
