##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The role table of the DDN rendering specification (``rendering-roles.md``): the type code, colours, outline width and icon artwork of each element role.

Both files are in ``resources``, put there from their own sources by ``tools/free_resources.py``: ``standard/roles.json`` is the notation standard's role table (PostgreSQL
License) and ``tabler/role-icon-paths.json`` holds the icon outlines (Tabler Icons, MIT licence) as SVG path data on a 24 unit grid.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from .card import CardSpec

RESOURCES = Path(__file__).resolve().parent / 'resources'
REFERENCE_ROOT = RESOURCES / 'standard'
ICON_PATHS = RESOURCES / 'tabler' / 'role-icon-paths.json'
_lock = threading.Lock()
_cache: dict[str, Any] = {}


def _load(root: Path) -> tuple[dict[str, Any], dict[str, list[str]]]:
    with _lock:
        key = str(root)
        if key not in _cache:
            _cache[key] = (json.loads((root / 'roles.json').read_text(encoding='utf-8'))['elements'],
                           json.loads((ICON_PATHS if root == REFERENCE_ROOT else root / 'role-icon-paths.json').read_text(encoding='utf-8')))
        return _cache[key]


def element_role(role: str, root: Path | None = None) -> dict[str, Any] | None:
    """The table row of an element role (name, code, shape, fill, colour, width, icon name) or ``None`` for a role the table does not hold."""
    return _load(root or REFERENCE_ROOT)[0].get(role)


def card_spec(role: str, title: str, root: Path | None = None, **inputs: Any) -> CardSpec:
    """A card of the role: its code, colours, outline width and icon from the table, the rest from ``inputs`` (the card chapter's section 1)."""
    table, icons = _load(root or REFERENCE_ROOT)
    row = table.get(role)
    if row is None:
        code = role.rsplit('.', 1)[-1].upper().replace('_', ' ')                 # the card chapter's rule for a role with no entry
        return CardSpec(title=title, code=code, **inputs)
    return CardSpec(title=title, code=row['code'], fill=row['fill'], symbol=row['colour'], outline_width=row['width'], icon=tuple(icons.get(row['icon'], ())),
                    shape=row['shape'], **inputs)
