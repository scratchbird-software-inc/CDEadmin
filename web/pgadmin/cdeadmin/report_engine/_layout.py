##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""What the paginated writers (PDF, DOCX, ODT) share: the style, the header and footer bands, and the order of what is written (docs/REPORTING.md RP-TPL-02,
RP-TPL-03, RP-D21, RP-D22).

``Style`` is the template's style set; ``Bands`` is its header and footer. A band is three places (left, centre, right), each a list of pieces: text or a
field. A field is a fact about the report (``meta:title``, ``meta:classification``, ...) or a page number (``page``, ``pages``); a writer that can number
pages writes the page fields as the format's own fields, so they stay right when the document is edited.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from ._common import SENSITIVE_NOTE, omitted  # noqa: F401

SIDES = ('left', 'centre', 'right')
SPACING = {'compact': 0.7, 'normal': 1.0, 'relaxed': 1.4}


@dataclass(frozen=True)
class Style:
    sans: str = 'Arial, Helvetica, sans-serif'
    serif: str = 'Georgia, Times New Roman, serif'
    body_size: int = 11
    heading_scale: float = 1.25
    colour: str = '#1f2937'
    spacing: str = 'normal'

    @classmethod
    def from_template(cls, style: Mapping | None) -> 'Style':
        style = dict(style or {})
        return cls(**{k: style[k] for k in ('sans', 'serif', 'body_size', 'heading_scale', 'colour', 'spacing') if k in style})

    def heading_size(self, level: int) -> float:
        """Level 1 is the largest: each level down is one step of the scale smaller, never below the body size."""
        level = min(max(level, 1), 4)
        return round(max(self.body_size, self.body_size * self.heading_scale ** (4 - level)), 1)

    def first_family(self, which: str = 'sans') -> str:
        families = getattr(self, which).split(',')
        return families[0].strip() or 'Arial'


@dataclass(frozen=True)
class Bands:
    header: Mapping[str, list] = field(default_factory=lambda: {s: [] for s in SIDES})
    footer: Mapping[str, list] = field(default_factory=lambda: {s: [] for s in SIDES})

    @classmethod
    def from_template(cls, template: Mapping | None, meta) -> 'Bands':
        """The template's bands; a template that sets none gets the sensible defaults of RP-D21: the classification above, and below the template and data
        time on the left, the classification in the middle and the page number on the right."""
        template = template or {}
        header = {s: list((template.get('header') or {}).get(s) or []) for s in SIDES}
        footer = {s: list((template.get('footer') or {}).get(s) or []) for s in SIDES}
        if not any(header.values()) and meta.classification:
            header['centre'] = [{'field': 'meta:classification'}]
        if not any(footer.values()):
            footer['left'] = [{'field': 'meta:template'}, {'text': ' · data as of '}, {'field': 'meta:as_of'}]
            if meta.classification:
                footer['centre'] = [{'field': 'meta:classification'}]
            footer['right'] = [{'text': 'Page '}, {'field': 'page'}, {'text': ' of '}, {'field': 'pages'}]
        return cls(header, footer)

    def empty(self, which: str) -> bool:
        return not any(getattr(self, which).values())


def meta_value(meta, name: str) -> str:
    table = {'title': meta.title, 'template': meta.template_name, 'version': None if meta.template_version is None else 'v%d' % meta.template_version,
             'generated_at': meta.generated_at, 'as_of': meta.as_of, 'author': meta.author, 'classification': meta.classification}
    return str(table.get(name) or '')


def pieces(band_side: list, meta) -> list[tuple[str, str]]:
    """``[('text', ...), ('page', ''), ('pages', '')]``: text with the meta fields filled and the page fields left for the writer."""
    out: list[tuple[str, str]] = []
    for item in band_side or []:
        if 'text' in item:
            out.append(('text', item['text']))
            continue
        ref = item.get('field', '')
        if ref in ('page', 'pages'):
            out.append((ref, ''))
        elif ref.startswith('meta:'):
            out.append(('text', meta_value(meta, ref[5:])))
    merged: list[tuple[str, str]] = []
    for kind, value in out:
        if kind == 'text' and merged and merged[-1][0] == 'text':
            merged[-1] = ('text', merged[-1][1] + value)
        else:
            merged.append((kind, value))
    return merged


def plain_band(band_side: list, meta, page: int | None = None, pages: int | None = None) -> str:
    return ''.join(v if k == 'text' else str(page if k == 'page' else pages) if (page if k == 'page' else pages) is not None else '' for k, v in pieces(band_side, meta))


def hex_rgb(colour: str) -> tuple[int, int, int]:
    colour = colour.lstrip('#')
    return tuple(int(colour[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
