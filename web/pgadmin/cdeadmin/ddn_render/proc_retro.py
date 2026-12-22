##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Retrospective boards, ``retro.board@1`` (``rendering-retro.md``; ``retroBoard`` in ``graph-profiles.ts``): a header band with the sprint label, then four columns of cards,
Prompts, Contributions, Themes and Actions, with plain lines from contributions to prompts and themes and from themes to actions, and a caption."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from .proc_review import _checked_links
from .proc_sheets_common import _meta, _selected, text as _text
from .proc_sheets_common import (AMBER, BLUE, GREEN, LINE, PALE, PALE_AMBER, PALE_BLUE, PALE_GREEN, PALE_VIOLET, PAD, SLATE, VIOLET, Entry, Sheet, build as build_sheet, cut, label,
                                 rounded)
from .proc_support import make_issue

PROFILE = 'retro.board@1'
STATUSES = ('open', 'done', 'dropped')


def _fields(kind: str, raw: Mapping[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    if kind == 'contribution' and raw.get('author'):
        out['author'] = raw['author']
    if kind == 'action':
        if raw.get('status') in STATUSES:
            out['status'] = raw['status']
        for name in ('owner', 'due', 'followup'):
            if raw.get(name):
                out[name] = raw[name]
    return out


def _small(entry: Entry) -> list[str]:
    f = entry.fields
    return [*(['Author: ' + f['author']] if 'author' in f else []), *(['Status: ' + f['status']] if 'status' in f else []), *(['Owner: ' + f['owner']] if 'owner' in f else []),
            *(['Due: ' + f['due']] if 'due' in f else []), *(['Follow-up: ' + f['followup']] if 'followup' in f else [])]


def _colours(entry: Entry) -> tuple[str, str]:
    status = entry.fields.get('status')
    if entry.kind == 'prompt':
        return PALE_BLUE, BLUE
    if entry.kind == 'theme':
        return PALE_VIOLET, VIOLET
    if entry.kind == 'action':
        return {'done': (PALE_GREEN, GREEN), 'dropped': (PALE, SLATE), 'open': (PALE_AMBER, AMBER)}.get(status or '', ('#ffffff', LINE))
    return '#ffffff', LINE


def _header(left: float, top: float, width: float, options: Mapping[str, str]) -> tuple[float, list[dict[str, Any]]]:
    prims = [rounded(left, top, width, 40.0, PALE_BLUE, BLUE, 8, 1.5), label('Retrospective', left + PAD, top + 25, 15, font_weight=700)]
    if options['sprint']:
        prims.append(label(cut(options['sprint'], 300, 13), left + width - PAD, top + 25, 13, text_anchor='end', font_weight=700))
    return 40.0, prims


def _caption(entries: Sequence[Entry]) -> str:
    n = {k: sum(1 for e in entries if e.kind == k) for k in ('prompt', 'contribution', 'theme', 'action')}
    done = sum(1 for e in entries if e.kind == 'action' and e.fields.get('status') == 'done')
    word = lambda k, one, many: '1 %s' % one if n[k] == 1 else '%d %s' % (n[k], many)
    return '%s, %s, %s, %s (%d done)' % (word('prompt', 'prompt', 'prompts'), word('contribution', 'contribution', 'contributions'), word('theme', 'theme', 'themes'),
                                         word('action', 'action', 'actions'), done)


SHEET = Sheet(metadata='x_retro', kinds=(('prompt', 'Prompts'), ('contribution', 'Contributions'), ('theme', 'Themes'), ('action', 'Actions')), count_columns=4,
              fields=_fields, small=_small, colours=_colours, header=_header, caption=_caption,
              links=(('contribution', 'prompt'), ('contribution', 'theme'), ('theme', 'action')), options=('sprint',))


def _issues(view: parse.Record, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``computeRetro`` with the severities of ``completeProfileDiagnostics``: a missing kind is ``incomplete`` (warning in a draft, error in a review); an unknown kind and
    a link joining another pair are errors; the rest are warnings."""
    out: list[dict[str, Any]] = []
    entries: dict[str, dict[str, str]] = {}
    for n in (n for n in _selected(view, document)[0] if n.role == 'object'):
        m = _meta(n, 'x_retro')
        written, status = _text(m.get('kind')), _text(m.get('status'))
        kind = written if written in ('prompt', 'contribution', 'theme', 'action') else ''
        entries[n.id] = {'kind': kind, 'status': status if kind == 'action' and status in STATUSES else '', 'owner': _text(m.get('owner')) if kind == 'action' else '',
                         'followup': _text(m.get('followup')) if kind == 'action' else ''}
        if not written:
            out.append(make_issue('DDN-RETRO-KIND', 'This entry has no kind: set x_retro.kind to prompt, contribution, theme or action', n.id, incomplete=True))
        elif not kind:
            out.append(make_issue('DDN-RETRO-KIND', 'kind is prompt, contribution, theme or action, and "%s" is none of them' % written, n.id, error=True))
        if status:
            if kind and kind != 'action':
                out.append(make_issue('DDN-RETRO-STATUS', 'A status is read on an action only', n.id))
            elif status not in STATUSES:
                out.append(make_issue('DDN-RETRO-STATUS', 'status is open, done or dropped; any other word is not drawn', n.id))
    good = _checked_links(view, document, {k: v['kind'] for k, v in entries.items()}, SHEET.links, 'DDN-RETRO-LINK',
                          'A link goes from a contribution to a prompt, from a contribution to a theme or from a theme to an action, and this one joins another pair', out)
    grouped = {z for _a, z in good if entries[z]['kind'] == 'theme'}
    for key, e in entries.items():
        if e['kind'] == 'theme' and key not in grouped:
            out.append(make_issue('DDN-RETRO-THEME', 'Theme with no contributions: link contributions to this theme', key))
        if e['kind'] == 'action' and e['status'] == 'open' and not e['owner']:
            out.append(make_issue('DDN-RETRO-OWNER', 'Open action with no owner: set x_retro.owner', key))
        if e['kind'] == 'action' and e['status'] == 'done' and not e['followup']:
            out.append(make_issue('DDN-RETRO-FOLLOWUP', 'Action claimed done without a recorded follow-up: set x_retro.followup', key))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    built = build_sheet(SHEET, view, document, [])
    diagnostics.extend(_issues(view, document))
    return built
