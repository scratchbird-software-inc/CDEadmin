##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""AI provider records and where the host may connect (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.1).

The record shape, the built-in providers and the host policy are the ones BI drafting already uses
(``bi_jobs/ai``): a record holds no key, the transport refuses redirects and private addresses unless the
administrator listed the host. What is separate is **the switch and the list**: AI uses ``CDEADMIN_AI_ENABLED`` and
``CDEADMIN_AI_HOSTS``, so allowing BI drafting never allows this and the reverse. Records the administrator adds are kept
in the encrypted configuration store at installation scope.
"""

from __future__ import annotations

import threading
from typing import Any, Mapping

from pgadmin.cdeadmin.bi_jobs.ai.registry import BUILTIN, HostPolicy, builtin, endpoint_of, validate_provider
from pgadmin.cdeadmin.bi_jobs.errors import BIJobError

from .common import GovernanceError
from .vault import INSTALLATION

PROVIDER_KIND = 'provider'
PROVIDER_PREFIX = 'provider:'
__all__ = ['AIProviders', 'ai_policy', 'provider_id_of', 'endpoint_of']


def ai_policy(config: Mapping) -> HostPolicy:
    """The host policy for AI, from the application configuration. Off unless the administrator turns it on."""
    return HostPolicy(bool(config.get('CDEADMIN_AI_ENABLED', False)), config.get('CDEADMIN_AI_HOSTS', {}) or {})


def provider_id_of(endpoint_ref: Any) -> str:
    """A model profile's ``endpointRef`` is ``provider:<id>``."""
    text = str(endpoint_ref or '')
    if not text.startswith(PROVIDER_PREFIX) or len(text) == len(PROVIDER_PREFIX):
        raise GovernanceError('A model profile names its provider as provider:<id>.')
    return text[len(PROVIDER_PREFIX):]


class AIProviders:
    def __init__(self, database):
        self._db = database
        self._pinned: dict[str, dict[str, dict[str, Any]]] = {}      # holder -> the records it was given, in memory only
        self._lock = threading.Lock()

    def pin(self, holder: str) -> int:
        """Copy the stored records for a run that will continue while the store is locked (made while unlocked)."""
        records = {pid: self._checked(self._db.ai_item_get(INSTALLATION, PROVIDER_KIND, pid))
                   for pid in self._db.ai_item_keys(INSTALLATION, PROVIDER_KIND)}
        with self._lock:
            self._pinned[str(holder)] = records
        return len(records)

    def unpin(self, holder: str) -> bool:
        with self._lock:
            return self._pinned.pop(str(holder), None) is not None

    def unpin_all(self) -> int:
        with self._lock:
            count = len(self._pinned)
            self._pinned.clear()
            return count

    @staticmethod
    def _checked(raw) -> dict[str, Any]:
        try:
            return validate_provider(raw)
        except BIJobError as error:
            raise GovernanceError(str(error)) from None

    def save(self, raw) -> dict[str, Any]:
        """Add or replace an administrator-defined provider. A key anywhere in the record is refused."""
        record = self._checked(raw)
        self._db.ai_item_put(INSTALLATION, PROVIDER_KIND, record['id'], record)
        return record

    def remove(self, provider_id: str) -> bool:
        return self._db.ai_item_delete(INSTALLATION, PROVIDER_KIND, str(provider_id))

    def get(self, provider_id: str, holder: str | None = None) -> dict[str, Any] | None:
        """A stored record while unlocked, else the holder's pinned copy, else a built-in."""
        stored = self._db.ai_item_get(INSTALLATION, PROVIDER_KIND, str(provider_id)) if self._db.is_unlocked() else None
        if stored is None and holder is not None:
            with self._lock:
                stored = (self._pinned.get(str(holder)) or {}).get(str(provider_id))
        return self._checked(stored) if stored is not None else builtin(str(provider_id))

    def listing(self, policy: HostPolicy) -> list[dict[str, Any]]:
        """Every provider the host knows, with whether the policy lets the server call it and why not."""
        ids = {record['id'] for record in BUILTIN}
        if self._db.is_unlocked():
            ids.update(self._db.ai_item_keys(INSTALLATION, PROVIDER_KIND))
        rows = []
        for provider_id in sorted(ids):
            record = self.get(provider_id)
            if record is None:
                continue
            allowed, reason, allow_private = policy.check(record)
            rows.append({**{k: record[k] for k in ('id', 'label', 'family', 'base_url', 'models', 'default_model')},
                         'available': allowed, 'reason': reason, 'private': allow_private,
                         'built_in': builtin(provider_id) is not None and provider_id not in
                         (self._db.ai_item_keys(INSTALLATION, PROVIDER_KIND) if self._db.is_unlocked() else [])})
        return rows
