##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################


"""The session broker over the Data Manager's connection services
(docs/AI_HOST_MODEL_AND_CONNECTORS_DESIGN.md section 3.3; owner rules of 4 December 2026).

It is the Data Manager side of the database adapter: it finds a connection the user registered, opens **a session of the
AI's own** on it through the same ``StudioService`` every tool uses, runs one statement and returns rows. It passes the
adapter a session, never a credential: the connection's own credential path resolves what it needs.

Live use, no copy: ``EndpointService.workspace`` resolves the connection's saved credential for the signed-in user, which works
only while the store is unlocked. A connection that does not save its password cannot be opened with nobody there and is
refused (the prompt kinds). The runs follow Business Intelligence's executor: open, execute, poll to the end, ask the
provider's renderer, admit the typed result, page it, release it.

**The account is not the tool's business.** Each engine has its own way to say which user is logged in, and the tool does not
need to know: if the connection can do a task, the tool can do it, and the Data Manager and the user know which connections a
tool was given. The database enforces what the connection's login may do.
"""

from __future__ import annotations

import copy
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

from .common import GovernanceError


@dataclass(frozen=True)
class Runtime:
    """What the Data Manager gives for one connection: the provider, the endpoint context and payload, the login."""

    provider: Any
    context: Any
    endpoint: Any


class BrokerError(GovernanceError):
    """The connection could not be used; the message names no credential and no data."""


class StudioBrokerSession:
    """One session the AI owns. ``shared_with_user`` is always false: the session is opened for the AI alone."""

    shared_with_user = False

    def __init__(self, broker: 'StudioSessionBroker', runtime: Runtime, session_id: str):
        self._broker, self._runtime, self.session_id = broker, runtime, session_id
        self._occurrence: str | None = None
        self._lock = threading.Lock()
        self._closed = False

    def execute(self, source: str, parameters: Any, *, max_rows: int, timeout_seconds: float) -> dict[str, Any]:
        studio, results, runtime = self._broker.studio, self._broker.results, self._runtime
        submitted = studio.execute(runtime.context, self.session_id, source, parameters=None, output_policy={})
        occurrence_id = submitted['occurrence_id']
        with self._lock:
            self._occurrence = occurrence_id
        try:
            deadline = time.monotonic() + timeout_seconds
            for _ in range(self._broker.max_polls):
                polled = studio.poll(runtime.context, occurrence_id)
                if polled['operation']['terminal']:
                    break
                if time.monotonic() > deadline:
                    self._request_cancel(occurrence_id)
                    raise TimeoutError('The statement ran past its time limit and cancellation was requested.')
                self._broker.sleeper(self._broker.poll_interval)
            else:
                self._request_cancel(occurrence_id)
                raise TimeoutError('The statement did not finish and cancellation was requested.')
            result = polled.get('result')
            if result is None:
                raise BrokerError('The provider finished without a result.')
            renderer = runtime.provider.select_renderer(copy.deepcopy(result))
            descriptor = studio.admit_result(runtime.context, occurrence_id, renderer.get('capability_ids', ()))
            result_id = descriptor['result_id']
            try:
                limit = int((descriptor.get('limits') or {}).get('max_page_size') or max_rows)
                page = results.render(result_id, page_size=max(1, min(max_rows, limit)),
                                      endpoint_id=runtime.context.endpoint_id)
            finally:
                results.release(result_id, endpoint_id=runtime.context.endpoint_id)
        finally:
            with self._lock:
                self._occurrence = None
        model = page['view_model'] if isinstance(page['view_model'], dict) else {}
        columns = model.get('columns', [])
        names = [str(c.get('name') if isinstance(c, dict) else c) for c in columns]
        # A row is keyed by the column's ``key`` (which can differ from its name, for example for duplicate names).
        keys = [str(c.get('key') if isinstance(c, dict) and c.get('key') is not None else name) for c, name in zip(columns, names)]
        rows = [[row.get(key) for key in keys] if isinstance(row, dict) else list(row) for row in model.get('rows', [])]
        meta = page.get('page', {})
        return {'columns': [{'name': name, 'type': ''} for name in names], 'rows': rows,
                'truncated': bool(meta.get('next_cursor') or meta.get('provider_continuation')),
                'rowcount': meta.get('source_count')}

    def _request_cancel(self, occurrence_id: str) -> None:
        try:
            self._broker.studio.request_cancel(self._runtime.context, occurrence_id)
        except Exception:  # noqa: BLE001 - the timeout is reported either way
            pass

    def cancel(self) -> None:
        with self._lock:
            occurrence = self._occurrence
        if occurrence is not None:
            self._request_cancel(occurrence)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._broker.studio.close_session(self._runtime.context, self.session_id)
        except Exception:  # noqa: BLE001 - a session that will not close must not mask the statement's outcome
            pass


class StudioSessionBroker:
    def __init__(self, runtime_for: Callable[[Any, str], Runtime], studio, results, *, poll_interval: float = 0.05,
                 max_polls: int = 100000, sleeper: Callable[[float], None] = time.sleep):
        self.runtime_for, self.studio, self.results = runtime_for, studio, results
        self.poll_interval, self.max_polls, self.sleeper = poll_interval, max_polls, sleeper

    def open(self, *, user_id, connection_ref, language_profile) -> StudioBrokerSession:
        runtime = self.runtime_for(user_id, connection_ref)
        if not language_profile:      # a trial open (to see whether the connection starts): use the language the connection offers first
            offered = self.studio.languages(runtime.context)
            if not offered:
                raise BrokerError('The connection offers no query language.')
            language_profile = offered[0]['language_profile']
        opened = self.studio.open_session(runtime.context, runtime.endpoint, language_profile)
        return StudioBrokerSession(self, runtime, opened['provider_session']['session_id'])


def endpoint_runtime_resolver(endpoint_service) -> Callable[[Any, str], Runtime]:
    """Find a connection the user registered (by the Data Manager's connection id) and build its runtime.

    Only the user's own connections are found, and one that does not save its password is refused: nothing here prompts, and a
    prompt connection cannot be opened with nobody there."""
    def runtime_for(user_id, connection_ref: str) -> Runtime:
        from pgadmin.model import EndpointProfile
        endpoint = EndpointProfile.query.filter_by(id=str(connection_ref or ''), user_id=user_id).first()
        if endpoint is None:
            raise BrokerError('The connection is not one of this user\'s.')
        from pgadmin.cdeadmin.connection_state.tool_connections import can_start_without_user
        server = getattr(endpoint, 'legacy_server', None) or getattr(endpoint, 'legacy_shared_server', None)
        if server is None or not can_start_without_user(endpoint):
            raise BrokerError('The connection does not save its credentials, so it cannot be opened without the user present.')
        context, payload, _root = endpoint_service.workspace(server)
        provider = endpoint_service.provider_registry.resolve(context).instance
        return Runtime(provider=provider, context=context, endpoint=payload)
    return runtime_for


def install_data_manager_broker(app, workspace_service) -> StudioSessionBroker:
    """Install the broker for the running application (the workspace service holds the three services it needs)."""
    from .routes import BROKER_KEY
    broker = StudioSessionBroker(endpoint_runtime_resolver(workspace_service.endpoint_service), workspace_service.studio_service,
                                 workspace_service.result_service)
    app.extensions[BROKER_KEY] = broker
    return broker
