##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The database connector adapter (docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.3 and the owner rules of 4
December 2026).

* **The connection owns its credentials.** This adapter never receives, resolves or holds one. It asks a *session broker*
  (the Data Manager's connection service, in production) for the AI's **own** session on a connection the user gave
  the AI, and gets back a session, never a secret.
* **Live use, no copy** (owner decision Y): the broker resolves the connection's saved credential as it does for any tool,
  which works only while the user's store is unlocked. A locked store means no new session (fail closed); a prompt-type
  connection cannot be opened with nobody there.
* **The connection's account is the only access boundary, and the tool does not need to know which account it is.** If the
  connection can do a task, the tool can do it; the Data Manager and the user know which connections a tool was given. The
  adapter adds no read-only mode and no limit of its own, and does not look up or compare the login. The statement
  classification decides only how much human approval a statement needs: a plain read runs on the AI's authority, any
  other statement needs a person's approval first.
* The access list is asked again every time a session opens, so taking a connection away stops the AI at once.
* A session is opened for one execution and closed after it; none is kept between operations.
"""

from __future__ import annotations

import datetime as _dt
import decimal
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from .classification import CLASSIFIABLE, classify
from .common import GovernanceError, plain_object
from .connection_access import ConnectionAccess, ConnectionAccessError
from .connectors import ConnectorError

DEFAULT_MAX_ROWS = 1000
DEFAULT_TIMEOUT = 60.0
PREPARED_SECONDS = 300
MAX_CELL_CHARS = 4096


class BrokerSession(Protocol):
    """One session the AI owns on one connection."""

    session_id: str
    shared_with_user: bool               # True only for a session the user also uses (never acceptable)

    def execute(self, source: str, parameters: Any, *, max_rows: int, timeout_seconds: float) -> dict[str, Any]: ...
    def cancel(self) -> None: ...
    def close(self) -> None: ...


class SessionBroker(Protocol):
    def open(self, *, user_id: Any, connection_ref: str, language_profile: str) -> BrokerSession: ...


class DatabaseAdapterError(ConnectorError):
    """The adapter refused or could not complete; the message never carries a statement's data or a credential."""


def language_for(dialect_id: str | None) -> str:
    """A connector's dialect as an engine language profile (``firebird`` is ``firebird-sql``)."""
    text = str(dialect_id or '')
    if text in CLASSIFIABLE or text.endswith('-sql'):
        return text
    return text + '-sql' if (text + '-sql') in CLASSIFIABLE else text


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return value[:MAX_CELL_CHARS]
    if isinstance(value, (bytes, bytearray, memoryview)):
        return '<%d bytes>' % len(value)
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (_dt.datetime, _dt.date, _dt.time)):
        return value.isoformat()
    return str(value)[:MAX_CELL_CHARS]


class DatabaseAdapter:
    """``database_provider`` (and the ScratchBird database classes, which share this shape)."""

    def __init__(self, *, profile: dict[str, Any], connector_owner: str, user_id: Any, broker: SessionBroker,
                 access: ConnectionAccess, result_classification: str = 'CONFIDENTIAL', max_rows: int = DEFAULT_MAX_ROWS,
                 timeout_seconds: float = DEFAULT_TIMEOUT, clock=lambda: datetime.now(timezone.utc), status=None):
        self._profile, self._owner, self._user = profile, connector_owner, user_id
        self._broker, self._access = broker, access
        self._classification, self._max_rows, self._timeout, self._clock = result_classification, max_rows, timeout_seconds, clock
        self._status = status                # the Data Manager's view of the connection: ``status(user_id, connection_ref) -> state``
        self._language = language_for(profile.get('dialectId'))
        self._lock = threading.Lock()
        self._running: dict[str, BrokerSession] = {}
        self._pool_ready = False
        self._closed = False

    # -- a session of the AI's own ----------------------------------------------------------------------------------------------
    def _open(self) -> BrokerSession:
        """The AI's own session. The access list is asked first, every time."""
        reference = self._access.require(self._user, self._profile['connectionProfileRef'])
        try:
            session = self._broker.open(user_id=self._user, connection_ref=reference, language_profile=self._language)
        except GovernanceError:
            self._pool_ready = False
            raise
        except Exception as error:  # noqa: BLE001 - whatever the broker raised, no detail of the connection leaks out
            self._pool_ready = False
            raise DatabaseAdapterError('A session could not be opened on the connection (%s).' % type(error).__name__) from None
        if getattr(session, 'shared_with_user', False) is True:
            try:
                session.close()
            finally:
                self._pool_ready = False
            raise DatabaseAdapterError('The AI must have its own session, never the user\'s.')
        self._pool_ready = True
        return session

    # -- the adapter contract -----------------------------------------------------------------------------------------------------
    def describe(self):
        return {'connectorClass': self._profile['connectorClass'], 'implementation': 'ScratchBird Studio Data Manager connection',
                'version': '1.0.0'}

    def validate_configuration(self, profile):
        errors = []
        if not self._access.allowed(self._user, profile.get('connectionProfileRef')):
            errors.append('The AI was not given the connection %s (or the session is locked).' % profile.get('connectionProfileRef'))
        if profile.get('credentialRef'):
            errors.append('A database connector uses its connection\'s credentials and holds none of its own.')
        if not profile.get('dialectId'):
            errors.append('A database connector names its dialect.')
        return {'valid': not errors, 'errors': errors}

    def authenticate_or_resolve_identity(self, *, profile, credential, connector_owner):
        if credential is not None:
            raise DatabaseAdapterError('A database connector takes no credential: the connection owns it.')
        session = self._open()
        try:
            # The tool does not need to know which login the connection uses (each engine has its own way to say, and the
            # Data Manager and the user know which connections a tool was given). What it checks is that it holds a session
            # of its own. The binding names this use of the connection.
            return {'principalId': profile['principalBinding'],
                    'sessionId': '%s:%s' % (connector_owner, session.session_id), 'borrowedInteractiveSession': False}
        finally:
            session.close()

    def discover_capabilities(self):
        return {'snapshotRef': 'database:%s:%s' % (self._profile['connectionProfileRef'], self._language),
                'language': self._language, 'classifiable': self._language in CLASSIFIABLE, 'accessBoundary': 'account',
                'maxRows': self._max_rows}

    def test(self, destructive=False):
        try:
            self._open().close()
        except ConnectionAccessError as error:
            return {'success': False, 'category': 'authorization', 'message': str(error)}
        except GovernanceError as error:
            return {'success': False, 'category': 'transport', 'message': str(error)}
        return {'success': True, 'category': 'ok', 'message': 'A session opened on the connection.'}

    def connection_state(self):
        """The Data Manager's state for the connection (connected, not_connected, dropped, failed, needs_verification), or None."""
        try:
            return self._status(self._user, self._profile['connectionProfileRef']) if self._status else None
        except Exception:  # noqa: BLE001 - an unanswered question is None, not a failure
            return None

    def health(self):
        ready = 'ready' if self._pool_ready and not self._closed else 'unavailable'
        transport = 'unavailable' if self.connection_state() in ('dropped', 'failed', 'needs_verification') else ready
        return {'dimensions': {'transport': transport, 'authentication': ready, 'authorization': ready,
                               'capability_discovery': 'ready', 'version_compatibility': 'ready', 'task_execution': 'ready',
                               'database_session_pool': ready}}

    def prepare(self, operation):
        """Classify the statement (the host assigns the risk) and hold nothing: no session is opened to prepare."""
        plain_object(operation, 'AI query operation')
        if operation.get('operationKind') != 'query':
            raise DatabaseAdapterError('A database connector prepares queries.')
        source = operation.get('source')
        if not isinstance(source, str) or not source.strip():
            raise DatabaseAdapterError('A query has source text.')
        result = classify(source, self._language)
        limit = operation.get('maxRows')               # the tighter of the policies' row limits, from the host
        cap = self._max_rows if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1 else min(self._max_rows, limit)
        expires = (self._clock() + timedelta(seconds=PREPARED_SECONDS)).isoformat()
        read = result['classification'] == 'read_only'
        return {
            'preparedId': 'q-%s' % _digest_id(source, self._profile['connectorId'], operation.get('connectorRevision')),
            'sideEffects': False, 'operationKind': 'query_read' if read else 'query_mutation',
            'queryClassification': result['classification'],
            'riskClass': result['risk'], 'canonicalResourceRefs': list(operation.get('requestedResourceRefs') or []),
            'accessSurfaceRefs': list(operation.get('accessSurfaceRefs') or []),
            'normalizedArguments': {'dialectId': self._profile['dialectId'], 'source': source},
            'nativeCompiledArtifact': None, 'estimatedEffects': [{
                'effectClass': 'READ_RESULT' if read else 'DATABASE_MUTATION', 'description': result['reason'],
                'resourceRefs': list(operation.get('requestedResourceRefs') or [])}],
            'budgets': {'databaseQueriesPerTurn': 1, 'databaseRowsPerQuery': cap},
            'validation': [{'passed': True, 'checkId': 'host-classification', 'reason': result['reason']}],
            'expiresAt': expires, 'explain': None, 'classificationReason': result['reason'],
            'connectorSnapshot': {'connectorId': self._profile['connectorId'],
                                  'revision': operation.get('connectorRevision'),
                                  'capabilitySnapshotRef': self._profile.get('capabilitySnapshotRef')},
        }

    def execute(self, prepared, approval=None):
        """Run one prepared query in a session opened for it. Anything but a plain read needs an approval to be present."""
        source = prepared['normalizedArguments']['source']
        again = classify(source, self._language)
        if again['classification'] != prepared['queryClassification'] or again['risk'] != prepared['riskClass']:
            raise DatabaseAdapterError('The statement no longer classifies as it was prepared.')
        if again['classification'] != 'read_only' and not (isinstance(approval, dict) and approval.get('approvalId')):
            raise DatabaseAdapterError('A statement that is not a plain read needs an approval.')
        cap = min(self._max_rows, int(prepared['budgets']['databaseRowsPerQuery']))
        session = self._open()
        with self._lock:
            self._running[prepared['preparedId']] = session
        try:
            raw = session.execute(source, (), max_rows=cap, timeout_seconds=self._timeout)
        except GovernanceError:
            raise
        except Exception as error:  # noqa: BLE001
            raise DatabaseAdapterError('The statement did not complete (%s).' % type(error).__name__) from None
        finally:
            with self._lock:
                self._running.pop(prepared['preparedId'], None)
            session.close()
        columns = [{'name': str(c.get('name')), 'type': str(c.get('type') or '')} for c in raw.get('columns', [])]
        rows = [[_json_safe(cell) for cell in row] for row in raw.get('rows', [])][:cap]
        if again['classification'] == 'read_only' or columns:
            value = {'columns': columns, 'rows': rows, 'truncated': bool(raw.get('truncated'))}
            summary = {'columns': columns, 'rowCount': len(rows)}
            kind = 'tabular'
        else:
            value = {'rowcount': raw.get('rowcount')}
            summary = {'rowcount': raw.get('rowcount')}
            kind = 'scalar'
        return {'kind': 'result', 'resultType': kind, 'value': value, 'schemaSummary': summary,
                'classification': self._classification, 'permittedOperations': ['slice', 'statistics', 'summary']}

    def cancel(self, reference):
        with self._lock:
            session = self._running.get(str(reference))
        if session is None:
            return {'cancelled': False}
        session.cancel()
        return {'cancelled': True}

    def close(self):
        self._closed = True
        with self._lock:
            sessions, self._running = list(self._running.values()), {}
        for session in sessions:
            try:
                session.cancel()
            finally:
                session.close()


def _digest_id(*parts: Any) -> str:
    import hashlib
    return hashlib.sha256('\x00'.join(str(part) for part in parts).encode('utf-8')).hexdigest()[:16]
