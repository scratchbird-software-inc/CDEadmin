##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The standard fonts and the width of a string in them (SBN rendering-foundations, section 4.1).

Layout depends on how wide text is, so the font and the measurement are fixed by the SBN rendering specification: the font key ``sans`` is Inter, ``serif`` Source
Serif 4, ``monospace`` (``mono``) JetBrains Mono and ``handwriting`` Caveat, read from the files in
``static/fonts/notation``, which ``tools/free_resources.py`` fetched from each font's own project. The width of a string is the sum of the horizontal advances of its shaped glyphs (kerning and standard ligatures on, no letter or
word spacing) times the size over the units per em, with the weight axis set from the run's weight and the optical-size axis automatic (the size in logical pixels,
held to the axis range).

Libraries (licences recorded in NOTICE): fontTools (MIT) reads the woff2 files; HarfBuzz through uharfbuzz (MIT) shapes. A character the font does not hold is drawn by
the browser with a fallback font and is outside the guarantee: ``covers`` says whether a string is wholly inside it. Such a character that Unicode calls wide or
full-width (Chinese, Japanese, Korean) is counted as one em, which is what those fonts give it; any other keeps the width of the font's own empty box.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import threading
import unicodedata
from pathlib import Path
from typing import Any

FONT_ROOT = Path(__file__).resolve().parents[2] / 'static' / 'fonts' / 'notation'
KEYS = {'sans': 'sans', 'serif': 'serif', 'mono': 'monospace', 'monospace': 'monospace', 'handwriting': 'handwriting'}
DEFAULT_KEY = 'sans'
# HarfBuzz returns whole numbers of its scale unit. At the default scale (one font unit) each varied advance is rounded, and a long string drifts from the
# browser's width by up to 0.02 pixel or more; shaping at 64 units per font unit keeps the fraction.
SUBUNITS = 64
# The reference browser lays text out at its size cut to 1/100 pixel (the browser's font-size precision) and then to 1/64 pixel (FreeType's size unit), while the
# optical-size axis takes the size as given. This shows only at fractional sizes (a word cloud's words); SBN's rule states the exact size, so the difference is
# reported as a finding.


class FontError(Exception):
    """A font file is missing or is not the one the manifest names."""


class _Face:
    """One font file, loaded once; the shaper is not thread-safe, so every measurement holds the face's lock."""

    def __init__(self, path: Path, sha256: str) -> None:
        from fontTools.ttLib import TTFont
        import uharfbuzz as hb
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha256:
            raise FontError('%s is not the font file the manifest names (SHA-256 differs)' % path.name)
        tt = TTFont(io.BytesIO(raw))
        tt.flavor = None
        data = io.BytesIO()
        tt.save(data)
        self.cmap = set(tt.getBestCmap() or ())
        self.axes = {a.axisTag: (a.minValue, a.maxValue) for a in tt['fvar'].axes} if 'fvar' in tt else {}
        self._face = hb.Face(data.getvalue())
        self._font = hb.Font(self._face)
        self.units_per_em = self._face.upem
        self._font.scale = (self.units_per_em * SUBUNITS,) * 2
        self._hb = hb
        self._lock = threading.Lock()

    def width(self, text: str, size: float, weight: float) -> float:
        wide = 0.0
        if any(ord(c) not in self.cmap and unicodedata.east_asian_width(c) in 'WF' for c in text):        # a full-width character of a fallback font is one em wide
            kept = ''.join(c for c in text if ord(c) in self.cmap or unicodedata.east_asian_width(c) not in 'WF')
            wide, text = (len(text) - len(kept)) * float(size), kept
        if not text:
            return wide
        variations: dict[str, float] = {}
        if 'wght' in self.axes:
            low, high = self.axes['wght']
            variations['wght'] = min(max(float(weight), low), high)
        if 'opsz' in self.axes:
            low, high = self.axes['opsz']
            variations['opsz'] = min(max(float(size), low), high)             # automatic optical size (owner decision 2026-12-07)
        with self._lock:
            self._font.set_variations(variations)
            buffer = self._hb.Buffer()
            buffer.add_str(text)
            buffer.guess_segment_properties()
            self._hb.shape(self._font, buffer, {})
            advance = sum(position.x_advance for position in (buffer.glyph_positions or ()))
        return wide + advance * _drawn_size(size) / (self.units_per_em * SUBUNITS)


_lock = threading.Lock()
_faces: dict[tuple[str, bool], _Face] = {}
_manifest: dict[str, Any] | None = None


def manifest(root: Path | None = None) -> dict[str, Any]:
    global _manifest
    if root is not None:
        return json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    with _lock:
        if _manifest is None:
            path = FONT_ROOT / 'manifest.json'
            if not path.is_file():
                raise FontError('the diagram fonts are missing (%s): run tools/free_resources.py' % FONT_ROOT)
            _manifest = json.loads(path.read_text(encoding='utf-8'))
        return _manifest


def face(font_key: str = DEFAULT_KEY, italic: bool = False) -> _Face:
    """The face for a font key (sans, serif, monospace, handwriting) and style; an unknown key is the default font."""
    category = KEYS.get(str(font_key or DEFAULT_KEY), KEYS[DEFAULT_KEY])
    key = (category, bool(italic))
    with _lock:
        cached = _faces.get(key)
    if cached is not None:
        return cached
    family = next((f for f in manifest()['families'] if f['category'] == category), None)
    if family is None:
        raise FontError('no font of category %s in the manifest' % category)
    wanted = 'italic' if italic else 'normal'
    entry = next((f for f in family['files'] if f.get('style') == wanted), None) or family['files'][0]      # a family with no italic file draws upright
    loaded = _Face(FONT_ROOT / entry['path'], entry['sha256'])
    with _lock:
        return _faces.setdefault(key, loaded)


def _drawn_size(size: float) -> float:
    """The size the reference browser lays a run out at."""
    return math.floor(math.floor(float(size) * 100) / 100 * 64) / 64


def text_width(text: str, font_key: str = DEFAULT_KEY, size: float = 16, weight: float = 400, italic: bool = False) -> float:
    """The width in logical pixels of one line of text. A line break (U+2028) starts a new line: the width is that of the longest line."""
    chosen = face(font_key, italic)
    return max((chosen.width(line, size, weight) for line in str(text).split(' ')), default=0.0)


def covers(text: str, font_key: str = DEFAULT_KEY, italic: bool = False) -> bool:
    """Whether every character is in the font (otherwise the browser draws it with a fallback and its width is not specified)."""
    cmap = face(font_key, italic).cmap
    return all(ord(c) in cmap for c in str(text) if c != ' ')
