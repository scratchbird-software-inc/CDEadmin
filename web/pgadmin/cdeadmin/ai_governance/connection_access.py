##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""Which connections the AI may use (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md, owner rules of 4 December 2026).

*The user chooses which Data Manager connections a tool can use.* A tool cannot connect to a connection it was not given
and cannot create one. For the AI the list is kept as an AI item of the user's encrypted configuration store, per user,
until the Data Manager provides a per-tool list of its own; every reader goes through ``allowed`` so that list can
replace this one without touching an adapter.

Nothing here lends a credential or a session: it answers only "may the AI use this connection?". The answer is yes only
while the store is unlocked (a locked store gives no list, so the answer fails closed), and the adapter asks again each
time it opens a session, so removing a connection from the list stops the AI at once.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from .common import GovernanceError

KIND = 'connection_access'
_REFERENCE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,159}$')


class ConnectionAccessError(GovernanceError):
    """The AI was not given this connection, or the list cannot be read."""


def _reference(value: Any) -> str:
    text = str(value or '')
    if not _REFERENCE.match(text):
        raise ConnectionAccessError('A connection reference is 1 to 160 letters, digits and . _ : / @ -.')
    return text


class ConnectionAccess:
    def __init__(self, database):
        self._db = database

    def grant(self, user_id: int, connection_ref: str) -> dict[str, Any]:
        ref = _reference(connection_ref)
        record = {'connection': ref, 'grantedAt': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ')}
        self._db.ai_item_put(int(user_id), KIND, ref, record)
        return record

    def revoke(self, user_id: int, connection_ref: str) -> bool:
        return self._db.ai_item_delete(int(user_id), KIND, _reference(connection_ref))

    def allowed(self, user_id: int, connection_ref: Any) -> bool:
        """Whether this user gave the AI this connection. A locked or unreadable list answers no."""
        try:
            ref = _reference(connection_ref)
            if not self._db.is_unlocked():
                return False
            return self._db.ai_item_get(int(user_id), KIND, ref) is not None
        except Exception:  # noqa: BLE001 - an unreadable list is a no
            return False

    def require(self, user_id: int, connection_ref: Any) -> str:
        ref = _reference(connection_ref)
        if not self.allowed(user_id, ref):
            raise ConnectionAccessError('The AI was not given the connection %s (or the session is locked).' % ref)
        return ref

    def listing(self, user_id: int) -> list[dict[str, Any]]:
        return [self._db.ai_item_get(int(user_id), KIND, key) for key in self._db.ai_item_keys(int(user_id), KIND)]
