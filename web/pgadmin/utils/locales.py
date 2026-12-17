##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""The interface languages, from the one list (``static/js/cdeadmin_ui/i18n/languages.json``).

Every language is named by its BCP 47 code (``pt-BR``, ``zh-Hans``). The older underscore spellings (``pt_BR``, ``zh_Hans_CN``) and plain regional codes
(``zh_TW``, ``pt``) are read and mapped to the one code; nothing writes them. The gettext folder under ``translations`` keeps Babel's underscore name, which is
an internal file name and never leaves this module."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

SOURCE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'js', 'cdeadmin_ui', 'i18n', 'languages.json')


@lru_cache(maxsize=1)
def _table() -> dict[str, Any]:
    with open(SOURCE, encoding='utf-8') as handle:
        return json.load(handle)


def default() -> str:
    return str(_table().get('default') or 'en')


def languages() -> list[dict[str, Any]]:
    """Every language, in the order of the list."""
    return [dict(row) for row in _table()['languages']]


def codes() -> list[str]:
    return [row['code'] for row in _table()['languages']]


def names() -> dict[str, str]:
    """BCP 47 code -> English name (the shape of ``config.LANGUAGES``)."""
    return {row['code']: row['name'] for row in _table()['languages']}


@lru_cache(maxsize=1)
def _index() -> dict[str, str]:
    out: dict[str, str] = {}
    for row in _table()['languages']:
        for spelling in (row['code'], row['gettext'], *row.get('aliases', ())):
            out[_fold(spelling)] = row['code']
    return out


def _fold(value: str) -> str:
    return str(value).strip().replace('_', '-').lower()


def normalize(value: Any, fallback: str | None = None) -> str | None:
    """The BCP 47 code of a language written in any accepted spelling, else ``fallback``.

    A region or script that is not listed falls back to its language (``fr-CA`` -> ``fr``), as the DDN pack does; Chinese is matched by script."""
    if not isinstance(value, str) or not value.strip():
        return fallback
    folded = _fold(value)
    index = _index()
    if folded in index:
        return index[folded]
    base = folded.split('-')[0]
    if base == 'zh':
        return 'zh-Hant' if any(part in folded.split('-') for part in ('hant', 'tw', 'hk', 'mo')) else 'zh-Hans'
    return index.get(base, fallback)


def gettext_name(code: Any) -> str:
    """The folder name Babel loads for a language (``pt-BR`` -> ``pt_BR``)."""
    canonical = normalize(code, default())
    return next(row['gettext'] for row in _table()['languages'] if row['code'] == canonical)


def direction(code: Any) -> str:
    canonical = normalize(code, default())
    return next(row.get('dir', 'ltr') for row in _table()['languages'] if row['code'] == canonical)
