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
from .proc_sheets_common import (BLUE, LINE, PAD, PALE_BLUE, PALE_VIOLET, VIOLET, Entry, Sheet, build as build_sheet, cut, label, rounded, CARD_W)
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


def build(view: parse.Record, document: Mapping[str, Any], diagnostics: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], tuple[float, float] | None] | None:
    return build_sheet(SHEET, view, document, diagnostics)
