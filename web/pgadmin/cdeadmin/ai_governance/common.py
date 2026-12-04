##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Value rules shared by the AI governance checks (the host's copy of the page's service utilities)."""

from __future__ import annotations

import re
from typing import Any

SECRET_KEY = re.compile(r'(?:password|passwd|secret|token|private.?key|credential)', re.IGNORECASE)
_TOKEN_COUNT = re.compile(r'tokens$', re.IGNORECASE)
_ALLOWED_REFERENCE_KEYS = ('credentialRef', 'credential_ref')


class GovernanceError(ValueError):
    """A value or request is not accepted; the message says why."""


def plain_object(value: Any, label: str) -> dict:
    if not isinstance(value, dict):
        raise GovernanceError('%s must be an object.' % label)
    return value


def no_raw_secrets(value: Any, path: str = 'value') -> None:
    """No key names a raw credential (a reference to one is allowed, and so is a token count)."""
    if isinstance(value, list):
        for index, child in enumerate(value):
            no_raw_secrets(child, '%s.%d' % (path, index))
        return
    if not isinstance(value, dict):
        return
    for key, child in value.items():
        key = str(key)
        # A token *count* is not a credential, and neither is an unknown one (``None``): the page's rule counts
        # only numbers, which refuses a plan whose token estimate is honestly unknown.
        numeric_measure = (bool(_TOKEN_COUNT.search(key)) and not isinstance(child, bool)
                           and (child is None or isinstance(child, (int, float))))
        if SECRET_KEY.search(key) and key not in _ALLOWED_REFERENCE_KEYS and not numeric_measure:
            raise GovernanceError('Raw credential field is forbidden at %s.%s.' % (path, key))
        no_raw_secrets(child, '%s.%s' % (path, key))


def platform_value(value: Any, label: str, maximum: int = 1024) -> str:
    """Trimmed, non-empty, bounded text without control characters."""
    result = ('' if value is None else str(value)).strip()
    if not result or len(result) > maximum or any(ord(ch) < 32 for ch in result):
        raise GovernanceError('%s is invalid.' % label)
    return result


def exact(value: dict, fields, label: str) -> None:
    plain_object(value, label)
    unknown = [key for key in value if key not in fields]
    if unknown:
        raise GovernanceError('%s contains unsupported field %s.' % (label, unknown[0]))


def stable_json(value: Any) -> str:
    """Canonical JSON text, so equal arguments compare equal whatever the key order."""
    import json
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
