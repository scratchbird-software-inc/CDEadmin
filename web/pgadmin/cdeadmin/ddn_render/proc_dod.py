##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Definition of Done sheets, ``dod.sheet@1`` (``rendering-dod.md``; ``dodSheet`` in ``graph-profiles.ts``): a header band with the version and the increment label, then three
columns of cards, Scope, Criteria and Evidence, the author's own tick on a criterion, plain lines from evidence and scope to criteria, and a caption."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from . import parse
from .proc_agile_common import option
from .proc_review import _checked_links
from .proc_sheets_common import _meta, _selected, text as _text
from .proc_sheets_common import (BLUE, LINE, PAD, PALE_BLUE, PALE_VIOLET, VIOLET, Entry, Sheet, build as build_sheet, cut, label, rounded, CARD_W)
from .proc_support import make_issue
from .sequence import _fmt, _path

PROFILE = 'dod.sheet@1'
MARK = 14.0
INK_MARK = '#1e293b'


def _fields(kind: str, raw: Mapping[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    if kind == 'criterion' and raw.get('checked') in ('yes', 'no'):
        out['checked'] = raw['checked']
    if kind == 'evidence' and raw.get('source'):
        out['source'] = raw['source']
    return out


def _small(entry: Entry) -> list[str]:
    return ['Source: ' + entry.fields['source']] if 'source' in entry.fields else []


def _colours(entry: Entry) -> tuple[str, str]:
    return {'scope': (PALE_VIOLET, VIOLET), 'evidence': (PALE_BLUE, BLUE)}.get(entry.kind, ('#ffffff', LINE))


def _mark(entry: Entry, x: float, y: float) -> list[dict[str, Any]]:
    """The author's box, and the tick over it for ``yes`` (section 5)."""
    checked = entry.fields.get('checked')
    if not checked:
        return []
    mx, my = x + CARD_W - PAD - MARK, y + PAD
    prims = [{'kind': 'rect', 'bounds': {'x': mx, 'y': my, 'width': MARK, 'height': MARK}, 'paint': {'fill': '#ffffff', 'stroke': INK_MARK, 'stroke-width': 1.5}}]
    if checked == 'yes':
        prims.append(_path('M%s,%sL%s,%sL%s,%s' % (_fmt(mx + 3), _fmt(my + 7), _fmt(mx + 6), _fmt(my + 10), _fmt(mx + 11), _fmt(my + 4)), INK_MARK, 2))
    return prims


def _header(left: float, top: float, width: float, options: Mapping[str, str]) -> tuple[float, list[dict[str, Any]]]:
    words = 'Definition of Done' + (': ' + options['version'] if options['version'] else '')
    prims = [rounded(left, top, width, 40.0, PALE_BLUE, BLUE, 8, 1.5), label(cut(words, 380, 15), left + PAD, top + 25, 15, font_weight=700)]
    if options['increment']:
        prims.append(label(cut(options['increment'], 260, 13), left + width - PAD, top + 25, 13, text_anchor='end', font_weight=700))
    return 40.0, prims


def _caption(entries: Sequence[Entry]) -> str:
    scope = sum(1 for e in entries if e.kind == 'scope')
    criteria = [e for e in entries if e.kind == 'criterion']
    evidence = sum(1 for e in entries if e.kind == 'evidence')
    ticked = sum(1 for e in criteria if e.fields.get('checked') == 'yes')
    return '%s, %s (%d checked), %d evidence' % ('1 scope item' if scope == 1 else '%d scope items' % scope, '1 criterion' if len(criteria) == 1 else '%d criteria' % len(criteria), ticked, evidence)


SHEET = Sheet(metadata='x_dod', kinds=(('scope', 'Scope'), ('criterion', 'Criteria'), ('evidence', 'Evidence')), count_columns=3, fields=_fields, small=_small, colours=_colours,
              header=_header, caption=_caption, links=(('evidence', 'criterion'), ('scope', 'criterion')), options=('version', 'increment'), mark=_mark, mark_room=MARK + 8)


def _issues(view: parse.Record, document: Mapping[str, Any]) -> list[dict[str, Any]]:
    """``computeDod`` with the severities of ``completeProfileDiagnostics``: a missing version or kind is ``incomplete`` (warning in a draft, error in a review); an unknown
    kind and a link joining another pair are errors; the rest are warnings."""
    out: list[dict[str, Any]] = []
    if not option(view, 'version'):
        out.append(make_issue('DDN-DOD-VERSION', 'This sheet has no version: set the view option version to the version of the Definition of Done', None, incomplete=True))
    entries: dict[str, dict[str, str]] = {}
    for n in (n for n in _selected(view, document)[0] if n.role == 'object'):
        m = _meta(n, 'x_dod')
        written, checked = _text(m.get('kind')), _text(m.get('checked'))
        kind = written if written in ('scope', 'criterion', 'evidence') else ''
        entries[n.id] = {'kind': kind, 'checked': checked if kind == 'criterion' and checked in ('yes', 'no') else ''}
        if not written:
            out.append(make_issue('DDN-DOD-KIND', 'This entry has no kind: set x_dod.kind to scope, criterion or evidence', n.id, incomplete=True))
        elif not kind:
            out.append(make_issue('DDN-DOD-KIND', 'kind is scope, criterion or evidence, and "%s" is none of them' % written, n.id, error=True))
        if checked:
            if kind and kind != 'criterion':
                out.append(make_issue('DDN-DOD-CHECKED', 'checked is read on a criterion only', n.id))
            elif checked not in ('yes', 'no'):
                out.append(make_issue('DDN-DOD-CHECKED', 'checked is yes or no; any other word is not drawn', n.id))
    kinds = {k: v['kind'] for k, v in entries.items()}
    good = _checked_links(view, document, kinds, SHEET.links, 'DDN-DOD-LINK',
                          'A link goes from an evidence item to a criterion or from a scope item to a criterion, and this one joins another pair', out)
    supported = {z for a, z in good if kinds[a] == 'evidence'}
    for key, e in entries.items():
        if e['kind'] == 'criterion' and e['checked'] == 'yes' and key not in supported:
            out.append(make_issue('DDN-DOD-EVIDENCE', 'Criterion checked without recorded evidence: link an evidence item to it', key))
    if not any(e['kind'] == 'criterion' for e in entries.values()):
        out.append(make_issue('DDN-DOD-CRITERIA', 'This sheet has no criteria: add entries with x_dod.kind criterion', None))
    return out


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    built = build_sheet(SHEET, view, document, [])
    diagnostics.extend(_issues(view, document))
    return built
