##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Credentials and the log key, kept in the user's encrypted configuration store, and what a run is allowed to hold
(docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md sections 3.2 and 4a).

*Owner decisions, 4 December 2026:* credentials live in the user's private local configuration store, encrypted; the
AI is its own limited principal and works only while the application is running; locking may be set not to stop it;
the event log is encrypted.

How that is met:

* A credential is stored as an AI item of the store, encrypted with the store's data key. The AI host never sees the
  database key, the password or the data key.
* The key that seals the AI event log (``log key``) is a random key created on first use and stored the same way.
* While the store is **unlocked**, both can be read from it. When it is **locked** the data key is gone, so a run that
  is to *continue while locked* is given a **grant** when it starts: a copy of the log key and of the credentials that
  run needs, held in memory only, zeroed when the run ends, when its time limit passes, or when the application closes.
  A run that was not given a grant stops at the lock and can read nothing. Nothing granted is ever written to disk.
* A credential is returned as a short-lived lease, never as a value to keep, and a revoked credential (the emergency
  record) is refused whatever holds it.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Any, Callable

from pgadmin.cdeadmin.security.secrets import SecretLease

from .common import GovernanceError, platform_value

SCHEME = 'ai'
REFERENCE = re.compile(r'^cde-secret://ai/([A-Za-z0-9][A-Za-z0-9._-]{0,79})$')
SECRET_KIND = 'secret'
LOG_KEY_KIND = 'log_key'
INSTALLATION = 0                       # the log key belongs to the installation, not to one user
PURPOSES = ('ai_model', 'ai_connector')
DEFAULT_GRANT_SECONDS = 4 * 3600
MAX_SECRET_BYTES = 8192


class CredentialError(GovernanceError):
    """A credential cannot be stored or resolved; the message says why and never contains a value."""


def parse_reference(reference: Any) -> str:
    """The name inside a ``cde-secret://ai/<name>`` reference."""
    match = REFERENCE.match(str(reference or ''))
    if not match:
        raise CredentialError('Only cde-secret://ai/<name> references are resolved by the AI host.')
    return match.group(1)


def _zero(buffer: bytearray) -> None:
    for index in range(len(buffer)):
        buffer[index] = 0


class KeyGrants:
    """What running work has been handed, in memory only. Shared state, so every access holds the lock."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._grants: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def add(self, holder: str, user_id, log_key: bytes, secrets: dict[str, bytes], seconds: int) -> None:
        holder = platform_value(holder, 'AI grant holder')
        with self._lock:
            if holder in self._grants:
                raise CredentialError('A grant is already held for %s.' % holder)
            self._grants[holder] = {'user': str(user_id), 'log_key': bytearray(log_key),
                                    'secrets': {name: bytearray(value) for name, value in secrets.items()},
                                    'expires': self._clock() + seconds}

    def _live(self) -> list[dict[str, Any]]:
        now = self._clock()
        for holder in [h for h, g in self._grants.items() if g['expires'] < now]:
            self._discard(holder)
        return list(self._grants.values())

    def _discard(self, holder: str) -> None:
        grant = self._grants.pop(holder, None)
        if grant is not None:
            _zero(grant['log_key'])
            for value in grant['secrets'].values():
                _zero(value)

    def release(self, holder: str) -> bool:
        with self._lock:
            present = holder in self._grants
            self._discard(holder)
            return present

    def release_all(self) -> int:
        with self._lock:
            count = len(self._grants)
            for holder in list(self._grants):
                self._discard(holder)
            return count

    def log_key(self) -> bytes | None:
        with self._lock:
            live = self._live()
            return bytes(live[0]['log_key']) if live else None

    def secret(self, holder: str, user_id, name: str) -> bytes | None:
        with self._lock:
            self._live()
            grant = self._grants.get(holder)
            if grant is None or grant['user'] != str(user_id):
                return None
            value = grant['secrets'].get(name)
            return None if value is None else bytes(value)

    def holders(self) -> list[str]:
        with self._lock:
            self._live()
            return sorted(self._grants)


class AIVault:
    """Credentials and the log key over the configuration store, and the grants that outlive a lock."""

    def __init__(self, database, *, grants: KeyGrants | None = None,
                 is_revoked: Callable[[str], bool] | None = None, audit: Callable[..., Any] | None = None):
        self._db = database
        self.grants = grants or KeyGrants()
        self._is_revoked = is_revoked or (lambda reference: False)
        self._audit = audit
        self._cache: bytearray | None = None           # the log key while the store is unlocked
        self._lock = threading.Lock()

    # -- the store's lock ----------------------------------------------------------------------------------------------
    def on_lock(self) -> None:
        """The store was locked: forget the cached log key. Grants are not touched; a run chose to continue."""
        with self._lock:
            if self._cache is not None:
                _zero(self._cache)
                self._cache = None

    # -- the log key ------------------------------------------------------------------------------------------------------
    def _stored_log_key(self) -> bytes:
        import base64
        stored = self._db.ai_item_get(INSTALLATION, LOG_KEY_KIND, 'default')
        if stored is None:
            fresh = os.urandom(32)
            self._db.ai_item_put(INSTALLATION, LOG_KEY_KIND, 'default', base64.b64encode(fresh).decode('ascii'))
            return fresh
        return base64.b64decode(stored)

    def log_key(self) -> bytes | None:
        """The key that seals the event log, or ``None`` when neither the store nor a grant can supply it."""
        with self._lock:
            if self._cache is not None:
                return bytes(self._cache)
        held = self.grants.log_key()
        if held is not None:
            return held
        if not self._db.is_unlocked():
            return None
        key = self._stored_log_key()
        with self._lock:
            self._cache = bytearray(key)
        return key

    # -- credentials ------------------------------------------------------------------------------------------------------
    @staticmethod
    def _value(value: Any) -> bytes:
        data = value.encode('utf-8') if isinstance(value, str) else bytes(value) if isinstance(value, (bytes, bytearray)) else None
        if not data or len(data) > MAX_SECRET_BYTES:
            raise CredentialError('A credential is 1 to %d bytes.' % MAX_SECRET_BYTES)
        return data

    def put_secret(self, user_id: int, name: str, value: Any) -> None:
        """Store (or replace) a credential. The value is encrypted by the store and is not returned or logged."""
        name = parse_reference('cde-secret://ai/%s' % name)
        import base64
        self._db.ai_item_put(int(user_id), SECRET_KIND, name, base64.b64encode(self._value(value)).decode('ascii'))

    def delete_secret(self, user_id: int, name: str) -> bool:
        return self._db.ai_item_delete(int(user_id), SECRET_KIND, parse_reference('cde-secret://ai/%s' % name))

    def secret_names(self, user_id: int) -> list[str]:
        """The names of the stored credentials. Never a value."""
        return self._db.ai_item_keys(int(user_id), SECRET_KIND)

    def _read_secret(self, user_id: int, name: str) -> bytes | None:
        import base64
        stored = self._db.ai_item_get(int(user_id), SECRET_KIND, name)
        return None if stored is None else base64.b64decode(stored)

    def resolve(self, reference: str, *, user_id: int, purpose: str, holder: str | None = None) -> SecretLease:
        """A lease on the credential, or a refusal that says why. The caller closes the lease after use.

        The unlocked store is asked first; failing that, the grant of ``holder`` (a run that continues while locked)."""
        if purpose not in PURPOSES:
            raise CredentialError('A credential is resolved for ai_model or ai_connector.')
        name = parse_reference(reference)
        outcome = 'refused'
        try:
            if self._is_revoked(reference):
                raise CredentialError('The credential is revoked.')
            value = None
            if self._db.is_unlocked():
                value = self._read_secret(user_id, name)
            if value is None and holder is not None:
                value = self.grants.secret(holder, user_id, name)
            if value is None:
                raise CredentialError('The credential is not available: it is not stored, or the session is locked and '
                                      'this work was not given it.')
            outcome = 'resolved'
            return SecretLease(value)
        finally:
            if self._audit is not None:
                self._audit(user_id, name, purpose, outcome, holder)

    # -- grants ---------------------------------------------------------------------------------------------------------------
    def grant(self, holder: str, *, user_id: int, references=(), seconds: int = DEFAULT_GRANT_SECONDS) -> dict[str, Any]:
        """Hand a run the log key and the named credentials so it can continue while the store is locked.

        Needs the store unlocked (this is the moment the user decides to let it continue). All or nothing: if any
        credential is missing nothing is granted."""
        if not isinstance(seconds, int) or isinstance(seconds, bool) or not 60 <= seconds <= 86400:
            raise CredentialError('A grant lasts from 60 seconds to 24 hours.')
        if not self._db.is_unlocked():
            raise CredentialError('A grant is made while the session is unlocked.')
        names = sorted({parse_reference(reference) for reference in references})
        secrets: dict[str, bytes] = {}
        for name in names:
            if self._is_revoked('cde-secret://ai/%s' % name):
                raise CredentialError('The credential %s is revoked.' % name)
            value = self._read_secret(user_id, name)
            if value is None:
                raise CredentialError('The credential %s is not stored.' % name)
            secrets[name] = value
        self.grants.add(holder, user_id, self._stored_log_key(), secrets, seconds)
        return {'holder': holder, 'credentials': names, 'seconds': seconds}

    def release(self, holder: str) -> bool:
        return self.grants.release(holder)
