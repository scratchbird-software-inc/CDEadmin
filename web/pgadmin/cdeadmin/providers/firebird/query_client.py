"""Firebird asynchronous queries with attachment ownership and cancellation."""

import copy
import re
import sys
import threading
import time
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from unittest.mock import Mock

from pgadmin.cdeadmin.sdk.relational import (
    RelationalClientError, RelationalDBAPIClient, _ResultToken,
)
from .error_diagnostics import (
    diagnostic_flag, execution_identity, status_codes,
)
from . import limbo
from . import stream_leases
from .query_parameters import normalize_parameters
from .query_limits import query_row_limit
from .query_dialect import DialectCursor, requested_dialect
from .error_diagnostics import describe_codes
from .service_connection import effective_service_role, service_authentication
from .transaction_sql import (
    start_native_transaction, starts_transaction, transaction_command,
)

COMMIT_FAILURE_NOTICE = (
    'Commit was not confirmed. Inspect the transaction state before retrying; '
    'earlier savepoints may no longer exist.')
QUERY_FAILURE_NOTICE = (
    'A failed result does not confirm rollback. Earlier work or procedure '
    'writes may remain pending; inspect the transaction before committing '
    'or retrying.')

CONNECTION_DROP_GDS_CODES = frozenset({
    335544324,  # isc_bad_db_handle
    335544721,  # isc_network_error
    335544722,  # isc_net_connect_err
    335544723,  # isc_net_connect_listen_err
    335544725,  # isc_net_write_err
    335544726,  # isc_net_read_err
    335544727,  # isc_lost_db_connection
    335544856,  # isc_att_shutdown (session idle timeout / admin shutdown)
})

_MUTATING_SQL_PREFIX_RE = re.compile(
    r'^\s*(?:--[^\r\n]*[\r\n]+|/\*.*?\*/\s*)*'
    r'(INSERT|UPDATE|DELETE|MERGE|EXECUTE|CREATE|ALTER|DROP|RECREATE|'
    r'DECLARE|COMMENT|GRANT|REVOKE|SAVEPOINT|RELEASE)\b',
    re.IGNORECASE | re.DOTALL,
)


@dataclass(eq=False)
class _Query:
    handle: object
    result: dict | None = None
    cancellation_attempted: bool = False
    done: bool = False
    worker: object = None
    dispatch_allowed: bool = False
    script_plan: tuple | None = None
    script_execution: object = None
    observer: object = None


@dataclass
class _AttachmentState:
    lock: object = field(default_factory=threading.RLock)
    query: _Query | None = None
    cancellation_state_unknown: bool = False
    result_cleanup_failed: bool = False
    worker_interrupted: bool = False
    visual_task_state_unknown: bool = False
    attachment_liveness_failed: bool = False
    profiler_state_unknown: bool = False
    failed_cursors: list = field(default_factory=list)
    result_stream: object = None
    blob_upload: object = None
    stream_owner: str | None = None
    stream_cancel_lock: object = field(default_factory=threading.RLock)
    stream_running: bool = False
    grid_read_running: bool = False
    stream_cancel_requested: bool = False
    stream_last_activity: float | None = None
    stream_expired: bool = False
    script_context: object = None
    script_ddl_transaction: object = None
    open_request: dict | None = None
    autocommit_enabled: bool = False
    explicit_transaction_open: bool = False
    prepare_state: str | None = None
    uncommitted_connection_lost: bool = False
    lost_status_codes: tuple = ()
    reconnected_count: int = 0


class FirebirdQueryClient(RelationalDBAPIClient):
    transaction_actions = (*RelationalDBAPIClient.transaction_actions, 'prepare')

    def _invoke_connector(self, request, connector, overrides=None, **kwargs):
        route = self._route(request)
        if route.get('attachment_mode') == 'embedded' and (
                route.get('credential_reference_id') or
                route.get('credential_references') or
                (overrides and overrides.get('password'))):
            raise RelationalClientError(
                'Firebird embedded attachment uses filesystem authorization, '
                'not saved network credentials')
        try:
            return super()._invoke_connector(
                request, connector, overrides, **kwargs)
        except RelationalClientError as exc:
            codes = getattr(exc, 'gds_codes', ())
            if route.get('attachment_mode') != 'embedded' or not codes:
                raise
            error = RelationalClientError(
                f'{exc}. For an embedded attachment, check the application-'
                'host Firebird 5 runtime (Engine13 plugin and its '
                'dependencies), database filename, filesystem access and '
                'SQL identity. No network password is used.')
            error.gds_codes = codes
            raise error from None

    def __init__(self, config, module=None, *, service_connector=None,
                 service_attached=None, database_connector=None):
        super().__init__(config, module)
        if database_connector is not None:
            self._connector = database_connector
        if service_connector is not None:
            self._server_connector = service_connector
        self._service_attached = service_attached
        self._admission = threading.RLock()
        self._attachment_states = {}
        self._server_handles = set()
        self._failed_initializations = set()
        self._queries = []
        self._eds_pool_reviews = {}
        self._closed = False
        self._opening = 0
        self._native_operations = 0
        self._recoveries = []

    @contextmanager
    def _temporary_operation(self):
        with self._admission:
            if self._closed:
                raise RelationalClientError('Firebird client is closed')
            self._native_operations += 1
        try:
            yield
        finally:
            with self._admission:
                self._native_operations -= 1

    @contextmanager
    def _connecting(self):
        with self._admission:
            if self._closed:
                raise RelationalClientError('Firebird client is closed')
            self._opening += 1
        try:
            yield
        finally:
            with self._admission:
                self._opening -= 1

    def _connect(self, request):
        from .local_services import attachment_admission
        with self._connecting(), attachment_admission(request.get('route', {})):
            return super()._connect(request)

    def open_session(self, request):
        # Retained-session initialization runs after _connect returns. Keep
        # the opening admission until both stages publish or clean up the
        # attachment; do not hold the lock during native driver work.
        with self._connecting():
            handle = super().open_session(request)
            if (
                isinstance(request, Mapping) and
                isinstance(request.get('route'), Mapping) and
                request['route'].get('database')
            ):
                state = self._state(handle)
                state.open_request = copy.deepcopy(dict(request))
                state.autocommit_enabled = bool(
                    request['route'].get('transaction_auto_commit') or
                    getattr(handle, 'autocommit', False) is True
                )
            return handle

    @staticmethod
    def _can_auto_reconnect(state):
        return (
            state.open_request is not None and
            not state.explicit_transaction_open and
            not state.uncommitted_connection_lost and
            not state.worker_interrupted and
            not state.visual_task_state_unknown
        )

    def _rebind_live_attachment(self, handle, state):
        if state.open_request is None:
            raise RelationalClientError(
                'Firebird session cannot reconnect without an open route'
            )
        with self._connecting():
            fresh = super().open_session(copy.deepcopy(state.open_request))
            with self._admission:
                self._connections[:] = [
                    item for item in self._connections if item is not fresh
                ]
        try:
            handle.close()
        except Exception:
            pass
        if isinstance(handle, Mock) or isinstance(fresh, Mock):
            handle.__dict__.clear()
            handle.__dict__.update(fresh.__dict__)
        elif hasattr(handle, '__dict__') and hasattr(fresh, '__dict__'):
            handle.__dict__.clear()
            handle.__dict__.update(fresh.__dict__)
        else:
            for slot in getattr(type(handle), '__slots__', ()):
                if hasattr(fresh, slot):
                    setattr(handle, slot, getattr(fresh, slot))
        state.cancellation_state_unknown = False
        state.result_cleanup_failed = False
        state.worker_interrupted = False
        state.visual_task_state_unknown = False
        state.attachment_liveness_failed = False
        state.profiler_state_unknown = False
        state.uncommitted_connection_lost = False
        state.lost_status_codes = ()
        state.explicit_transaction_open = False
        state.failed_cursors.clear()
        state.result_stream = None
        state.blob_upload = None
        state.stream_owner = None
        state.stream_last_activity = None
        state.stream_expired = False
        state.reconnected_count += 1
        return handle

    @staticmethod
    def _uncommitted_lost_error(codes=()):
        error = RelationalClientError(
            'Firebird attachment disconnected while an uncommitted '
            'transaction was open; confirm and reconnect this session'
        )
        error.code = 'TRANSACTION_CONNECTION_LOST'
        error.reconnect_required = True
        error.had_uncommitted_transaction = True
        error.gds_codes = tuple(codes or ())
        error.native_status_codes = tuple(codes or ())
        return error

    def reconnect_session(self, handle):
        state = self._state(handle)
        if not state.lock.acquire(blocking=False):
            raise RelationalClientError('Firebird session is busy')
        try:
            if state.query is not None:
                raise RelationalClientError(
                    'Firebird query is running; cancel or wait before '
                    'reconnecting this session'
                )
            had_uncommitted = bool(
                state.explicit_transaction_open or
                state.uncommitted_connection_lost
            )
            self._rebind_live_attachment(handle, state)
            return {
                'reconnected': True,
                'had_uncommitted_transaction': had_uncommitted,
                'reconnected_count': state.reconnected_count,
            }
        finally:
            state.lock.release()

    def _connect_server(self, request):
        route = request.get('route') or {}
        if (getattr(getattr(self.config, 'profile', None), 'protocol_id', None) == 'firebird_embedded' or
                isinstance(route, Mapping) and route.get('attachment_mode') == 'embedded'):
            from .local_services import admit_service_route
            admit_service_route(route)
        with self._connecting():
            handle = super()._connect_server(request)
            self._server_handles.add(id(handle))
            if self._service_attached is not None:
                try:
                    self._service_attached(handle)
                except Exception as exc:
                    failure = RelationalClientError(
                        'Firebird service attachment hook failed (' +
                        type(exc).__name__ + ')')
                    self._finish_server_operation(handle, None, failure)
                    raise failure from None
                except BaseException as interruption:
                    self._finish_server_operation(handle, None, interruption)
                    raise
            return handle

    def _forget_connection(self, handle):
        super()._forget_connection(handle)
        self._server_handles.discard(id(handle))
        self._failed_initializations.discard(id(handle))
        for key in list(self._eds_pool_reviews):
            if self._eds_pool_reviews[key]['connection'] is handle:self._eds_pool_reviews.pop(key)

    def _retain_failed_attachment(self, connection):
        self._connections.append(connection)
        self._discard_failed_session(connection)

    def _discard_failed_session(self, connection):
        self._failed_initializations.add(id(connection))
        try:
            self._release_failed_initialization(connection)
        except Exception:
            # Preserve the initialization failure. Quarantined attachments
            # remain owned but cannot execute queries or catalog operations.
            pass

    def discard_unverified_session(self, handle):
        with self._exclusive(handle, closing=True):
            self._discard_failed_session(handle)
            if not any(item is handle for item in self._connections):
                with self._admission:
                    self._attachment_states.pop(id(handle), None)

    def _release_failed_initialization(self, connection):
        failure = None
        try:
            self.config.failed_session_releaser(connection)
        except Exception as exc:
            failure = exc
        if connection._att is not None:
            error = RelationalClientError(
                'Firebird failed-initialization attachment release '
                'is unconfirmed')
            error.gds_codes = status_codes(failure)
            raise error from None
        self._forget_connection(connection)
        return {'connection_released': True,
                'driver_observation_only': True,
                'rollback_completion_confirmed': False,
                'local_cleanup_error_type': (
                    type(failure).__name__ if failure else None)}

    def _finish_temporary_attachment(self, connection, failure):
        try:
            self._forget_and_close(connection)
        except RelationalClientError as exc:
            if failure is None:
                raise
            # Preserve the operation outcome, including interruptions. The
            # attachment remains owned for explicit release; never replay it.
            failure.attachment_release = {
                'connection_released': False,
                'driver_observation_only': True,
                'native_status_codes': list(status_codes(exc)),
            }

    def _forget_and_close(self, handle):
        if id(handle) in self._failed_initializations:
            return self._release_failed_initialization(handle)
        if id(handle) in self._server_handles:
            return self._release_server(handle)
        if self.config.session_releaser is not None:
            # Temporary catalog/identity attachments need the same closure
            # confirmation as retained sessions. Keep ownership on failure.
            self.config.session_releaser(handle)
            self._forget_connection(handle)
            return
        return super()._forget_and_close(handle)

    def _release_server(self, handle):
        # A Services API attachment is not a database TransactionManager.
        # Driver Server has no is_closed(), and detach errors must not be
        # silently forgotten by the generic temporary-connection cleanup.
        try:
            handle.close()
            if handle._svc is not None:
                raise RelationalClientError(
                    'Firebird service handle release is unconfirmed')
        except Exception as exc:
            error = RelationalClientError(
                'Firebird service release did not complete (' +
                type(exc).__name__ + ')')
            error.gds_codes = status_codes(exc)
            raise error from None
        self._forget_connection(handle)
        return {'connection_released': True,
                'service_handle_released': True,
                'rollback_requested': False,
                'driver_observation_only': True}

    def _state(self, handle):
        with self._admission:
            if self._closed:
                raise RelationalClientError('Firebird client is closed')
            if not any(item is handle for item in self._connections):
                raise RelationalClientError('Firebird session is unavailable')
            return self._attachment_states.setdefault(
                id(handle), _AttachmentState())

    @contextmanager
    def _exclusive(
        self, handle, *, closing=False, stream_access=False,
        allow_lost_observation=False, allow_prepared=False,
    ):
        if id(handle) in self._failed_initializations and not closing:
            raise RelationalClientError(
                'Firebird initialization failed; attachment is cleanup-only')
        state = self._state(handle)
        if not state.lock.acquire(blocking=False):
            raise RelationalClientError('Firebird session is busy')
        try:
            if not any(item is handle for item in self._connections):
                raise RelationalClientError('Firebird session is unavailable')
            if state.prepare_state and not (allow_prepared or allow_lost_observation):
                raise RelationalClientError(
                    'Resolve the prepared Firebird transaction with Commit or Rollback first')
            if state.query is not None:
                raise RelationalClientError(
                    'Firebird query is running; cancel or wait before '
                    'using this session')
            if (
                not closing and not allow_lost_observation and
                state.uncommitted_connection_lost
            ):
                raise self._uncommitted_lost_error(state.lost_status_codes)
            if (
                not (closing or stream_access) and state.stream_expired and
                state.result_stream is None and state.blob_upload is None and
                self._can_auto_reconnect(state)
            ):
                if (
                    state.result_cleanup_failed or
                    state.attachment_liveness_failed or
                    state.cancellation_state_unknown
                ):
                    self._rebind_live_attachment(handle, state)
                else:
                    state.stream_expired = False
                    state.stream_owner = None
                    state.stream_last_activity = None
            if ((state.result_stream is not None or state.stream_expired) and
                    not (closing or stream_access)):
                raise RelationalClientError(
                    'Close the streaming result before using this session')
            if (
                not closing and not allow_lost_observation and
                (
                    state.cancellation_state_unknown or
                    state.result_cleanup_failed or
                    state.attachment_liveness_failed
                ) and self._can_auto_reconnect(state)
            ):
                self._rebind_live_attachment(handle, state)
            if state.cancellation_state_unknown and not closing:
                raise RelationalClientError(
                    'Firebird cancellation state is unknown; close this '
                    'session and explicitly reconnect')
            if state.result_cleanup_failed and not closing:
                raise RelationalClientError(
                    'Firebird result cleanup failed; close this session '
                    'and explicitly reconnect')
            if state.worker_interrupted and not closing:
                raise RelationalClientError(
                    'Firebird query worker was interrupted; close this '
                    'session and explicitly reconnect')
            if state.visual_task_state_unknown and not closing:
                raise RelationalClientError(
                    'Firebird visual task state is unknown; close this '
                    'session and explicitly reconnect')
            if (
                state.attachment_liveness_failed and
                not closing and not allow_lost_observation
            ):
                raise RelationalClientError(
                    'Firebird attachment liveness check failed; close this '
                    'session and explicitly reconnect')
            if state.profiler_state_unknown and not closing:
                raise RelationalClientError('Firebird profiler state is unknown; close this session and reconnect')
            yield state
        finally:
            state.lock.release()

    def submit_query(self, handle, request, *, observer=None):
        if observer is not None and not callable(observer):
            raise RelationalClientError('Native query observer must be callable')
        # Validation and a private copy precede the worker and native dispatch.
        source = request.get('source')
        if not isinstance(source, str) or not source.strip():
            raise RelationalClientError('Firebird query source is required')
        payload = copy.deepcopy(dict(request))
        self.config.query_parameter_normalizer(payload.get('parameters', ()))
        query_row_limit(payload)
        requested_dialect(payload)
        script = (payload.get('output_policy') or {}).get(
            'firebird_script', False)
        if type(script) is not bool:
            raise RelationalClientError('Firebird script mode must be Boolean')
        plan_mode = (payload.get('output_policy') or {}).get(
            'firebird_plan', False)
        if type(plan_mode) is not bool:
            raise RelationalClientError('Firebird plan mode must be Boolean')
        profile_mode = (payload.get('output_policy') or {}).get('firebird_profile', False)
        if type(profile_mode) is not bool or profile_mode and (script or plan_mode):
            raise RelationalClientError('Native profiling requires a single executed statement')
        statistics_mode = (payload.get('output_policy') or {}).get('firebird_statistics', False)
        if type(statistics_mode) is not bool or statistics_mode and (script or plan_mode):
            raise RelationalClientError('Query statistics require a single executed statement')
        if plan_mode:
            if script or payload.get('parameters'):
                raise RelationalClientError(
                    'Plan preparation cannot run scripts or bind parameters')
            from .query_plans import validate_source
            validate_source(source)
        plan = None
        if script:
            if payload.get('parameters'):
                raise RelationalClientError(
                    'Firebird scripts do not accept positional parameters')
            from .scripts import parse
            plan = parse(source)
        with self._exclusive(handle) as state:
            query = _Query(handle)
            query.observer = observer
            query.script_plan = plan
            query.worker = threading.Thread(
                target=self._run_query, args=(query, state, payload),
                name='cdeadmin-firebird-query', daemon=True)
            state.query = query
            self._queries.append(query)
            try:
                query.worker.start()
                query.dispatch_allowed = True
            except BaseException:
                # start() may have launched the worker before raising. Its
                # dispatch gate is still closed under this attachment lock.
                query.dispatch_allowed = False
                state.query = None
                self._queries.remove(query)
                raise
            return query

    def _run_query(self, query, state, request):
        with state.lock:
            if not query.dispatch_allowed or state.query is not query:
                return
        profiler = None
        statistics = None
        try:
            if (request.get('output_policy') or {}).get('firebird_plan'):
                from .query_plans import acquire
                native = acquire(self, query.handle, request, state)
            elif query.script_plan is not None:
                from .script_execution import ScriptExecution
                native = ScriptExecution(self, query, state, request).run()
            else:
                if (request.get('output_policy') or {}).get('firebird_profile'):
                    from .profiling import ProfileRun
                    profiler = ProfileRun(query.handle)
                    profiler.start()
                if (request.get('output_policy') or {}).get('firebird_statistics'):
                    from .query_statistics import QueryStatistics
                    statistics = QueryStatistics(query.handle)
                    statistics.start()
                    if statistics.cleanup_failed:
                        raise RelationalClientError('Statistics transaction cleanup failed before SQL dispatch')
                token = self._execute_sql(query.handle, request)
                native = self._describe_native_token(token)
                native['payload']['execution_state'] = 'succeeded'
        except Exception as exc:
            codes = status_codes(exc)
            execution_completed = diagnostic_flag(
                exc, 'native_execution_completed')
            cleanup_failed = diagnostic_flag(exc, 'cursor_cleanup_failed')
            reconnect_required = bool(
                getattr(exc, 'reconnect_required', False) or
                state.uncommitted_connection_lost
            )
            had_uncommitted = bool(
                getattr(exc, 'had_uncommitted_transaction', False) or
                state.uncommitted_connection_lost
            )
            error_code = getattr(exc, 'code', None) or (
                'TRANSACTION_CONNECTION_LOST' if reconnect_required else None
            )
            error_payload = {
                'message': (
                    str(exc) if reconnect_required else (
                        'Firebird query executed, but result cleanup '
                        'failed. Do not replay the statement.'
                        if execution_completed
                        else ('Firebird query failed and cursor cleanup '
                              'did not complete. Do not replay the '
                              'statement; close this session.'
                              if cleanup_failed
                              else 'Firebird query did not complete.')) +
                    (' ' + describe_codes(codes) if codes else '') +
                    ' ' + QUERY_FAILURE_NOTICE
                ),
                'error_type': type(exc).__name__,
                'native_status_codes': list(codes),
                'native_execution_completed': execution_completed,
                'cursor_cleanup_failed': cleanup_failed,
                'cleanup_status_codes': list(status_codes(
                    exc, 'cleanup_gds_codes')),
            }
            if error_code:
                error_payload['code'] = error_code
            if reconnect_required:
                error_payload['reconnect_required'] = True
                error_payload['had_uncommitted_transaction'] = had_uncommitted
            native = {
                'result_kind': self.config.profile.result_kind,
                'schema': {'columns': []}, 'complete': True,
                'stream_reference': None,
                'payload': {
                    'rows': [], 'rowcount': None,
                    'execution_state': 'cancelled' if 335544794 in codes
                    else 'failed',
                    **({'code': error_code} if error_code else {}),
                    **({
                        'reconnect_required': True,
                        'had_uncommitted_transaction': had_uncommitted,
                    } if reconnect_required else {}),
                    'error': error_payload,
                },
            }
        except BaseException as interruption:
            # This is the worker boundary, not a caller's synchronous frame.
            # Publish a terminal observation so the dead worker cannot retain
            # the session forever. No SQL outcome or rollback is inferred.
            native = {
                'result_kind': self.config.profile.result_kind,
                'schema': {'columns': []}, 'complete': True,
                'stream_reference': None,
                'payload': {
                    'rows': [], 'rowcount': None, 'execution_state': 'failed',
                    'execution_outcome_unknown': True,
                    'session_reuse_blocked': True,
                    'session_reuse_blocked_reason': 'worker_interrupted',
                    'error': {
                        'message': 'Firebird query worker was interrupted. '
                        'Do not replay the statement; close this session.',
                        'error_type': type(interruption).__name__,
                        'native_status_codes': [],
                    },
                },
            }
        self._notify_query_observer(query,native,'native_result')
        if statistics is not None:
            try:
                if not statistics.cleanup_failed:
                    statistics.finish()
            except BaseException:
                statistics.cleanup_failed = True
            native['payload']['query_statistics'] = statistics.receipt
            if statistics.cleanup_failed:
                state.result_cleanup_failed = True
                native['payload']['session_reuse_blocked'] = True
                native['payload']['session_reuse_blocked_reason'] = 'diagnostic_cleanup_failed'
        if profiler is not None:
            try:
                profiler.finish()
            except BaseException as error:
                profiler.uncertain = True
                profiler._error('finish-interrupted', error)
            native['payload']['profiling'] = profiler.receipt
            if profiler.uncertain:
                state.profiler_state_unknown = True
                native['payload']['session_reuse_blocked'] = True
                native['payload']['session_reuse_blocked_reason'] = 'profiler_state_unknown'
        with state.lock:
            if (query.script_execution is not None and
                    'script' not in native['payload']):
                query.script_execution.mark_unknown()
                native['payload']['execution_outcome_unknown'] = True
                native['payload']['script'] = (
                    query.script_execution.snapshot(results=True))
            if native['payload'].get('execution_outcome_unknown'):
                state.worker_interrupted = True
                native['payload']['session_reuse_blocked'] = True
                native['payload']['session_reuse_blocked_reason'] = (
                    'attachment_liveness_failed'
                    if state.attachment_liveness_failed else
                    'worker_interrupted')
            if state.attachment_liveness_failed:
                native['payload']['session_reuse_blocked'] = True
                native['payload']['session_reuse_blocked_reason'] = (
                    'uncommitted_transaction_connection_lost'
                    if state.uncommitted_connection_lost
                    else 'attachment_liveness_failed'
                )
            if state.result_cleanup_failed:
                native['payload']['session_reuse_blocked'] = True
                native['payload']['session_reuse_blocked_reason'] = (
                    'result_cleanup_failed')
            if query.cancellation_attempted:
                # A request can finish just before RAISE reaches the server.
                # Clear a late pending signal before another command is
                # admitted. Never substitute ABORT (attachment rollback).
                try:
                    query.handle._att.cancel_operation(
                        self.module.CancelType.DISABLE)
                    query.handle._att.cancel_operation(
                        self.module.CancelType.ENABLE)
                except BaseException as exc:
                    reconnected = False
                    if self._can_auto_reconnect(state):
                        try:
                            self._rebind_live_attachment(query.handle, state)
                            reconnected = True
                        except Exception:
                            reconnected = False
                    if not reconnected:
                        state.cancellation_state_unknown = True
                        native['payload']['session_reuse_blocked'] = True
                        native['payload']['session_reuse_blocked_reason'] = (
                            'cancellation_state_unknown')
                        native['payload']['cancel_cleanup_error_type'] = (
                            type(exc).__name__)
            query.result = native
            query.done = True
            state.query = None
            self._notify_query_observer(query,native,'session_release')

    @staticmethod
    def _notify_query_observer(query,native,phase):
        if query.observer is None:return
        try:query.observer(copy.deepcopy(native),phase)
        except BaseException as error:
            native['payload']['native_receipt_persistence_failed']=True
            native['payload']['native_receipt_error_type']=type(error).__name__

    def describe_result(self, token):
        if not isinstance(token, _Query):
            if not isinstance(token, _ResultToken) or not any(
                    item is token for item in self._tokens):
                raise RelationalClientError(
                    'relational result token is invalid')
            # Result release may need retry after a cleanup failure. Permit
            # that cleanup-only access, while excluding queries and detach.
            with self._exclusive(token.connection, closing=True):
                return self._describe_native_token(token)
        if token not in self._queries:
            raise RelationalClientError('Firebird query token is unavailable')
        state = self._state(token.handle)
        with state.lock:
            if token not in self._queries:
                raise RelationalClientError(
                    'Firebird query token is unavailable')
            if token.done:
                return copy.deepcopy(token.result)
            return {
                'result_kind': self.config.profile.result_kind,
                'schema': {'columns': []}, 'complete': False,
                'stream_reference': None,
                'payload': {'rows': [], 'execution_state': 'running',
                            'cancel_requested': token.cancellation_attempted,
                            **({'script': token.script_execution.snapshot()}
                               if token.script_execution is not None else {})},
            }

    def cancel(self, token):
        if not isinstance(token, _Query):
            if not isinstance(token, _ResultToken) or not any(
                    item is token for item in self._tokens):
                raise RelationalClientError(
                    'relational result token is invalid')
            return False  # Synchronous results have already completed.
        if token not in self._queries:
            raise RelationalClientError('Firebird query token is unavailable')
        state = self._state(token.handle)
        with state.lock:
            if token not in self._queries:
                raise RelationalClientError(
                    'Firebird query token is unavailable')
            if token.done or state.query is not token:
                return False
            token.cancellation_attempted = True
            try:
                token.handle._att.cancel_operation(
                    self.module.CancelType.RAISE)
            except Exception as exc:
                error = RelationalClientError(
                    'Firebird cancellation request outcome is unknown (' +
                    type(exc).__name__ + ')')
                error.gds_codes = status_codes(exc)
                raise error from None
            return True  # Delivery accepted, NOT an observed final outcome.

    def execute(self, handle, request):
        policy = request.get('output_policy') or {}
        if any(policy.get(key) for key in ('firebird_script', 'firebird_plan', 'firebird_profile', 'firebird_statistics')):
            raise RelationalClientError(
                'Scripts, plans, profiling and statistics require the asynchronous execution channel')
        with self._exclusive(handle):
            return self._execute_sql(handle, request)

    def _execute_sql(self, handle, request):
        limit = query_row_limit(request)
        dialect = requested_dialect(request)
        if starts_transaction(request.get('source')):
            return self._start_transaction_sql(handle, request)
        command = transaction_command(request.get('source'))
        state = self._attachment_states.get(id(handle))
        if command is None:
            try:
                token = super().execute(handle, request)
            except Exception as exc:
                codes = status_codes(exc)
                if state is not None and CONNECTION_DROP_GDS_CODES.intersection(codes):
                    if self._can_auto_reconnect(state):
                        self._rebind_live_attachment(handle, state)
                        token = super().execute(handle, request)
                    elif (
                        state.open_request is not None and
                        state.explicit_transaction_open
                    ):
                        state.uncommitted_connection_lost = True
                        state.attachment_liveness_failed = True
                        state.lost_status_codes = tuple(codes)
                        raise self._uncommitted_lost_error(codes) from None
                    else:
                        raise
                else:
                    raise
            if (
                state is not None and
                not state.autocommit_enabled and
                getattr(handle, 'autocommit', False) is not True and
                _MUTATING_SQL_PREFIX_RE.match(request.get('source') or '')
            ):
                state.explicit_transaction_open = True
            token.firebird_statement_metrics = copy.deepcopy(
                getattr(token.cursor, 'statement_metrics', None))
            if dialect is not None:
                token.firebird_statement_dialect = dialect
            if limit is not None and token.columns:
                token.firebird_fetch_observation = {
                    'max_rows': limit,
                    'rows_returned': len(token.rows),
                    'limit_reached': len(token.rows) == limit,
                    'end_of_cursor_observed': len(token.rows) < limit,
                    'total_rows': (len(token.rows)
                                   if len(token.rows) < limit else None),
                    'sql_rewritten': False,
                    'transaction_action_requested': False,
                }
            return token
        if normalize_parameters(request.get('parameters')):
            raise RelationalClientError(
                'Firebird transaction commands do not accept parameters')
        action, retaining = command
        try:
            receipt = self._finish_transaction(handle, action, retaining)
        except Exception as exc:
            codes = status_codes(exc)
            if (
                state is not None and
                state.open_request is not None and
                state.explicit_transaction_open and
                CONNECTION_DROP_GDS_CODES.intersection(codes)
            ):
                state.uncommitted_connection_lost = True
                state.attachment_liveness_failed = True
                state.lost_status_codes = tuple(codes)
                raise self._uncommitted_lost_error(codes) from None
            raise
        if state is not None and not retaining:
            state.explicit_transaction_open = False
            state.uncommitted_connection_lost = False
            state.lost_status_codes = ()
        token = _ResultToken(None, handle, (), [], None, closed=True)
        token.firebird_transaction_receipt = receipt
        if dialect is not None:
            token.firebird_statement_dialect = dialect
        self._tokens.append(token)
        return token

    def _query_cursor(self, handle, request):
        state = self._attachment_states.get(id(handle))
        if state is not None and state.script_context is not None:
            return state.script_context.cursor(request)
        return self._ordinary_query_cursor(handle, request)

    def _ordinary_query_cursor(self, handle, request):
        dialect = requested_dialect(request)
        if ((dialect is None or dialect == handle.sql_dialect) and
                not (request.get('output_policy') or {}).get('firebird_statement_metrics')):
            from .temporal_arrays import cursor
            return cursor(handle)
        return DialectCursor(handle, dialect if dialect is not None else handle.sql_dialect)

    def _fetch_query_rows(self, cursor, request):
        limit = query_row_limit(request)
        if limit is None:
            return super()._fetch_query_rows(cursor, request)
        # Do not fetch a look-ahead row: selectable PSQL may have side effects.
        # Reaching the bound does not establish whether another row exists.
        return list(cursor.fetchmany(limit))

    def _close_failed_query_cursor(self, handle, cursor, original_error):
        try:
            cursor.close()
        except Exception as cleanup_error:
            state = self._state(handle)
            with state.lock:
                state.result_cleanup_failed = True
                state.failed_cursors.append(cursor)
            error = RelationalClientError(
                'Firebird query failed and result cursor cleanup failed; '
                'do not replay the statement. Close this session and '
                'explicitly reconnect')
            error.gds_codes = status_codes(original_error)
            error.cleanup_gds_codes = status_codes(cleanup_error)
            error.cursor_cleanup_failed = True
            raise error from None

    def _start_transaction_sql(self, handle, request):
        if normalize_parameters(request.get('parameters')):
            raise RelationalClientError(
                'Firebird SET TRANSACTION does not accept parameters')
        if handle.main_transaction.is_active():
            raise RelationalClientError(
                'Complete the current Firebird transaction before '
                'SET TRANSACTION; pending work has not been changed')
        try:
            # Native SET TRANSACTION bypasses TransactionManager.begin().
            # Run its idle cleanup so a legacy API handle from the previous
            # transaction cannot be reused by array/event/native operations.
            handle.main_transaction._finish()
            dialect = requested_dialect(request)
            native = (start_native_transaction(handle, request['source'])
                      if dialect is None else start_native_transaction(
                          handle, request['source'], dialect=dialect))
        except Exception as exc:
            error = RelationalClientError(
                'Firebird SET TRANSACTION did not complete (' +
                type(exc).__name__ + ')')
            error.gds_codes = status_codes(exc)
            raise error from None
        handle.main_transaction._tra = native
        state = self._attachment_states.get(id(handle))
        if state is not None:
            state.explicit_transaction_open = True
        token = _ResultToken(None, handle, (), [], None, closed=True)
        if dialect is not None:
            token.firebird_statement_dialect = dialect
        token.firebird_transaction_receipt = {
            'action': 'begin', 'native_call_made': True,
            'observation': 'Firebird returned a native transaction interface',
        }
        self._tokens.append(token)
        return token

    @staticmethod
    def _finish_transaction(handle, action, retaining=False):
        try:
            active = handle.main_transaction.is_active()
            if active:
                getattr(handle, action)(retaining=retaining)
        except Exception as exc:
            codes = status_codes(exc)
            details = execution_identity(exc)
            if codes:
                details.append('Firebird status codes: ' +
                               ', '.join(map(str, codes)))
            suffix = '; ' + '; '.join(details) if details else ''
            error = RelationalClientError(
                'Firebird transaction command outcome is unavailable (' +
                type(exc).__name__ + suffix + ')' +
                (' ' + COMMIT_FAILURE_NOTICE if action == 'commit' else ''))
            error.gds_codes = codes
            error.native_status_codes = codes
            raise error from None
        return {
            'action': action, 'retaining_requested': retaining,
            'native_call_made': bool(active),
            'observation': ('driver method returned' if active else
                            'no active transaction; no native call made'),
        }

    def _describe_native_token(self, token):
        if (isinstance(token, _ResultToken) and
                any(item is token for item in self._tokens) and
                not token.closed and token.cursor is not token.connection):
            try:
                token.cursor.close()
            except Exception as exc:
                state = self._state(token.connection)
                with state.lock:
                    healed = False
                    if self._can_auto_reconnect(state):
                        try:
                            self._rebind_live_attachment(token.connection, state)
                            healed = True
                        except Exception:
                            healed = False
                    if not healed:
                        state.result_cleanup_failed = True
                        error = RelationalClientError(
                            'Firebird query executed but result cursor release '
                            'failed (' + type(exc).__name__ + ')')
                        error.gds_codes = status_codes(exc)
                        error.native_execution_completed = True
                        raise error from None
            token.closed = True
        result = super().describe_result(token)
        metrics = getattr(token, 'firebird_statement_metrics', None)
        if metrics is not None:
            result['payload']['statement_metrics'] = copy.deepcopy(metrics)
        receipt = getattr(token, 'firebird_transaction_receipt', None)
        if receipt is not None:
            result['payload']['transaction_action'] = copy.deepcopy(receipt)
        observation = getattr(token, 'firebird_fetch_observation', None)
        if observation is not None:
            result['payload']['fetch_observation'] = copy.deepcopy(observation)
        dialect = getattr(token, 'firebird_statement_dialect', None)
        if dialect is not None:
            result['payload']['statement_sql_dialect'] = dialect
        return result

    def runtime_identity(self, request, handle=None):
        if handle is None:
            with self._temporary_operation():
                return super().runtime_identity(request, handle)
        with self._exclusive(handle):
            try:
                version = self.config.version_parser(
                    (handle.info.firebird_version,))
            except Exception as exc:
                raise RelationalClientError(
                    'Firebird attachment version is unavailable (' +
                    type(exc).__name__ + ')') from None
            return {'engine_id': self.config.profile.engine_id,
                    'version': version,
                    'build_id': 'firebird:' + version,
                    'protocol_id': self.config.profile.protocol_id}

    def describe_transaction(self, handle):
        with self._exclusive(handle, allow_lost_observation=True) as state:
            if state.uncommitted_connection_lost:
                return {
                    'driver_observation_only': True,
                    'finality_interpreted_by_common_code': False,
                    'native_observation': (
                        'Firebird TransactionManager / transaction info'
                    ),
                    'state': 'connection_lost',
                    'attachment_live': False,
                    'code': 'TRANSACTION_CONNECTION_LOST',
                    'reconnect_required': True,
                    'had_uncommitted_transaction': True,
                    'native_status_codes': list(state.lost_status_codes),
                    'fields': {},
                    'attachment_fields': {},
                }
            result = super().describe_transaction(handle)
            if state.prepare_state:
                result['prepare_state'] = state.prepare_state
            if result.get('attachment_live') is False:
                if self._can_auto_reconnect(state):
                    try:
                        self._rebind_live_attachment(handle, state)
                        reconnected = super().describe_transaction(handle)
                        if reconnected.get('attachment_live') is not False:
                            return {**reconnected, 'reconnected': True}
                        result = reconnected
                    except Exception:
                        pass
                if state.open_request is not None and state.explicit_transaction_open:
                    state.uncommitted_connection_lost = True
                    state.attachment_liveness_failed = True
                    state.lost_status_codes = tuple(
                        result.get('native_status_codes') or ()
                    )
                    return {
                        **result,
                        'state': 'connection_lost',
                        'code': 'TRANSACTION_CONNECTION_LOST',
                        'reconnect_required': True,
                        'had_uncommitted_transaction': True,
                    }
                state.attachment_liveness_failed = True
            return result

    def control_transaction(self, handle, action):
        with self._exclusive(handle, allow_prepared=action in ('commit', 'rollback')) as state:
            if action not in self.transaction_actions:
                raise RelationalClientError(
                    'Firebird transaction action is unavailable')
            if action == 'prepare':
                transaction = handle.main_transaction
                if not transaction.is_active() or not callable(getattr(transaction._tra, 'prepare', None)):
                    raise RelationalClientError('An active Firebird transaction is required for prepare')
                state.explicit_transaction_open = True
                state.prepare_state = 'unknown'
                try:
                    transaction._tra.prepare()
                except Exception as exc:
                    error = RelationalClientError('Firebird transaction prepare outcome is unavailable')
                    error.gds_codes = status_codes(exc)
                    raise error from None
                state.prepare_state = 'prepared'
                return {'action': 'prepare', 'native_call_made': True}
            receipt = self._finish_transaction(handle, action)
            if state.prepare_state and not receipt['native_call_made']:
                raise RelationalClientError('Firebird did not confirm prepared transaction finality')
            state.prepare_state = None
            state.explicit_transaction_open = False
            state.uncommitted_connection_lost = False
            state.lost_status_codes = ()
            return receipt

    def close_session(self, handle):
        with self._exclusive(handle, closing=True):
            self._close_result_stream(handle)
            result = self._release_attachment(handle)
            self._queries[:] = [query for query in self._queries
                                if query.handle is not handle]
            self._tokens[:] = [token for token in self._tokens
                               if token.connection is not handle]
            with self._admission:
                self._attachment_states.pop(id(handle), None)
            return result

    def _close_result_stream(self, handle):
        state = self._state(handle)
        if state.blob_upload is not None:
            state.blob_upload.close()
            state.blob_upload = None
        if state.result_stream is not None:
            try:
                state.result_stream.close()
            except Exception:
                state.result_cleanup_failed = True
                raise
            state.result_stream = None
        state.stream_owner = None
        state.stream_last_activity = None
        state.stream_expired = False

    def reap_idle_streams(self, now=None):
        """Release idle stream resources, retaining attachment and outcome."""
        if now is None:
            now = time.monotonic()
        with self._admission:
            if self._closed:
                return
            entries = [(handle, self._attachment_states.get(id(handle)))
                       for handle in tuple(self._connections)]
        for handle, state in entries:
            if state is None or not state.lock.acquire(blocking=False):
                continue
            try:
                with self._admission:
                    if self._closed or self._attachment_states.get(
                            id(handle)) is not state:
                        continue
                if (state.query is not None or state.stream_running or
                        state.stream_last_activity is None or
                        now - state.stream_last_activity <
                        stream_leases.IDLE_SECONDS):
                    continue
                if state.result_stream is None and state.blob_upload is None:
                    continue
                self._expire_stream_resources(handle, state)
            finally:
                state.lock.release()

    def _expire_stream_resources(self, handle, state):
        state.stream_expired = True
        owner = state.stream_owner
        activity = state.stream_last_activity
        try:
            self._close_result_stream(handle)
        except Exception:
            state.result_cleanup_failed = True
        finally:
            # Preserve the expired owner until explicit stream/session close.
            state.stream_owner = owner
            state.stream_last_activity = activity
            state.stream_expired = True

    @contextmanager
    def _stream_lease(self, handle, state, action, owner):
        self._check_stream_owner(state, owner)
        if (action != 'close' and state.stream_last_activity is not None and
                time.monotonic() - state.stream_last_activity >=
                stream_leases.IDLE_SECONDS and
                (state.result_stream is not None or
                 state.blob_upload is not None)):
            self._expire_stream_resources(handle, state)
        if state.stream_expired and action != 'close':
            raise RelationalClientError(
                'Firebird stream idle lease expired; close the stream. '
                'The transaction outcome is unchanged')
        try:
            yield
        finally:
            if ((state.result_stream is not None or
                 state.blob_upload is not None) and not state.stream_expired
                    and action != 'download_status'):
                state.stream_last_activity = time.monotonic()
                stream_leases.watch(self)

    @contextmanager
    def _stream_native_call(self, handle, state):
        # Separate from the attachment mutex: cancellation must be deliverable
        # while a native execute/fetch/read holds exclusive attachment access.
        with state.stream_cancel_lock:
            state.stream_running = True
            state.stream_cancel_requested = False
        try:
            yield
        finally:
            with state.stream_cancel_lock:
                state.stream_running = False
                if state.stream_cancel_requested:
                    try:
                        handle._att.cancel_operation(
                            self.module.CancelType.DISABLE)
                        handle._att.cancel_operation(
                            self.module.CancelType.ENABLE)
                    except BaseException:
                        state.cancellation_state_unknown = True
                        raise

    def cancel_result_stream(self, handle, owner=None):
        state = self._state(handle)
        with state.stream_cancel_lock:
            self._check_stream_owner(state, owner)
            if not state.stream_running or state.grid_read_running:
                return {'cancel_request_accepted': False,
                        'outcome': 'no native stream call in progress'}
            self._interrupt_native_call(handle, state)
            return {'cancel_request_accepted': True,
                    'outcome': 'pending native observation'}

    def _interrupt_native_call(self, handle, state):
        state.stream_cancel_requested = True
        handle._att.cancel_operation(self.module.CancelType.RAISE)

    @contextmanager
    def cancellable_grid_read(self, handle, execution):
        # The caller holds the attachment's grid lock. The stream interrupt
        # protocol uses a separate lock so Stop can reach a blocking call.
        state = self._state(handle)
        def interrupt():
            with state.stream_cancel_lock:
                self._interrupt_native_call(handle, state)

        with state.stream_cancel_lock:
            state.grid_read_running = True
        try:
            with self._stream_native_call(handle, state):
                with execution.cancellable_row_read(interrupt):
                    yield
        finally:
            with state.stream_cancel_lock:
                state.grid_read_running = False

    @staticmethod
    def _check_stream_owner(state, owner):
        if owner is not None and (
                not isinstance(owner, str) or not 1 <= len(owner) <= 128):
            raise RelationalClientError('Invalid stream owner')
        if state.stream_owner is not None and state.stream_owner != owner:
            raise RelationalClientError('Stream belongs to another workspace')

    def query_stream(self, handle, request):
        """One bounded pull per call, scoped to a retained native session."""
        from firebird.driver.core import BlobReader
        from .array_stream import ArrayReader
        from .result_stream import BlobUpload, ResultStream
        action = request.get('stream_action')
        owner = request.get('owner_id')
        if action == 'cancel':
            return self.cancel_result_stream(handle, owner)
        if action in ('download_status', 'download_abort'):
            # Local delivery observations never contend with native reads.
            # Abort fences the next yield after the current read settles.
            state = self._state(handle)
            self._check_stream_owner(state, owner)
            stream = state.result_stream
            if (stream is None or state.stream_expired or
                    request.get('stream_reference') != stream.reference or
                    stream.download is None):
                raise RelationalClientError('File delivery is unavailable')
            return stream.download.dispatch(action, request)
        with self._exclusive(handle, stream_access=True,
                             closing=action == 'close') as state, \
                self._stream_lease(handle, state, action, owner):
            self._check_stream_owner(state, owner)
            if action == 'close':
                self._close_result_stream(handle)
                return {'closed': True, 'transaction_finality_changed': False}
            if action == 'upload_begin':
                if state.result_stream is not None:
                    raise RelationalClientError('Close the previous stream')
                if state.blob_upload is not None:
                    raise RelationalClientError('Close the previous upload')
                kind = request.get('value_kind', 'blob')
                if kind not in ('blob', 'array'):
                    raise RelationalClientError('Invalid upload value kind')
                from .array_file import ArrayUpload
                state.blob_upload = (ArrayUpload() if kind == 'array'
                                     else BlobUpload())
                state.stream_owner = owner
                return {kind + '_upload': state.blob_upload.reference}
            if action in ('upload_chunk', 'upload_finish'):
                upload = state.blob_upload
                if upload is None or request.get(upload.kind + '_upload') != (
                        upload.reference):
                    raise RelationalClientError('Upload is unavailable')
                if action == 'upload_chunk':
                    offset = upload.append(request.get('offset'),
                                           request.get('data'))
                    return {'next_offset': offset}
                upload.finish()
                return {upload.kind + '_upload': upload.reference, 'ready': True}
            if action == 'open':
                page_rows = request.get('page_rows', 100)
                if type(page_rows) is not int or not 1 <= page_rows <= 500:
                    raise RelationalClientError('Stream page rows must be an integer from 1 to 500')
                if state.result_stream is not None:
                    raise RelationalClientError('Close the previous stream')
                source = request.get('source')
                if not isinstance(source, str) or not source.strip():
                    raise RelationalClientError('Query source is required')
                if (starts_transaction(source) or
                        transaction_command(source) is not None):
                    raise RelationalClientError(
                        'Use transaction controls outside the stream')
                raw_parameters = request.get('parameters', [])
                if not isinstance(raw_parameters, list):
                    raise RelationalClientError('Parameters must be an array')
                parameters = []
                upload_used = False
                for value in raw_parameters:
                    if isinstance(value, dict) and (
                            'blob_upload' in value or 'array_upload' in value):
                        upload = state.blob_upload
                        if (upload_used or upload is None or not upload.ready
                                or value != {upload.kind + '_upload':
                                             upload.reference}):
                            raise RelationalClientError(
                                'Invalid upload binding')
                        parameters.append(upload.finish())
                        upload_used = True
                    else:
                        parameters.extend(normalize_parameters([value]))
                native_request = {'output_policy': {
                    'client_sql_dialect': request.get(
                        'client_sql_dialect', 3)}}
                requested_dialect(native_request)
                cursor = self._query_cursor(handle, native_request)
                # DialectCursor delegates reads, not attribute writes.
                native_cursor = getattr(cursor, 'cursor', cursor)
                native_cursor.stream_blob_threshold = -1
                native_cursor.stream_arrays = True
                state.result_stream = ResultStream(
                    cursor, [], BlobReader, ArrayReader, page_rows=page_rows,
                    validate_text_encoding=(
                        'utf8' if getattr(handle, 'charset', None) ==
                        'UNICODE_FSS' else None))
                state.stream_owner = owner
                try:
                    with self._stream_native_call(handle, state):
                        cursor.execute(source, parameters)
                        state.result_stream.columns = list(
                            self.config.query_columns_reader(cursor))
                        if not cursor.description:
                            state.result_stream.eof = True
                            return {'stream_reference':
                                    state.result_stream.reference,
                                    'columns': [], 'rows': [], 'sequence': -1,
                                    'end_of_cursor': True, 'rows_read': 0,
                                    'transaction_finality_changed': False}
                        return state.result_stream.fetch(0)
                except Exception:
                    state.result_stream.failed = True
                    raise
                finally:
                    if upload_used:
                        state.blob_upload.close()
                        state.blob_upload = None
            stream = state.result_stream
            if stream is None or request.get('stream_reference') != (
                    stream.reference):
                raise RelationalClientError('Result stream is unavailable')
            if isinstance(action, str) and action.startswith('download_'):
                from .file_download import FileDownload
                if action == 'download_begin':
                    if stream.download is not None and stream.download.active:
                        raise RelationalClientError('File delivery is active')
                    stream.download = FileDownload(
                        stream, request.get('value_kind'),
                        request.get('value_reference'))
                    return stream.download.status()
                if stream.download is None:
                    raise RelationalClientError('File delivery is unavailable')
                with self._stream_native_call(handle, state):
                    return stream.download.dispatch(action, request)
            if stream.download is not None and stream.download.active:
                raise RelationalClientError('Finish or stop file delivery')
            if action == 'next':
                with self._stream_native_call(handle, state):
                    return stream.fetch(request.get('sequence'))
            if action == 'blob':
                with self._stream_native_call(handle, state):
                    return stream.read_blob(request.get('blob_reference'),
                                            request.get('offset'))
            if action == 'array':
                with self._stream_native_call(handle, state):
                    return stream.read_array(request.get('array_reference'),
                                             request.get('offset'))
            raise RelationalClientError('Unknown streaming action')

    def _release_attachment(self, handle):
        state = self._attachment_states.get(id(handle))
        if state and state.prepare_state:
            raise RelationalClientError(
                'Resolve the prepared Firebird transaction with Commit or Rollback first')
        if id(handle) in self._failed_initializations:
            return self._release_failed_initialization(handle)
        if id(handle) in self._server_handles:
            return self._release_server(handle)
        try:
            return super().close_session(handle)
        except Exception as exc:
            codes = status_codes(exc)
            if 335544856 not in codes:  # isc_att_shutdown, native observation
                raise
            # The server has already shut down this attachment. The installed
            # driver can still retain a transaction wrapper and fail rollback
            # before close reaches detach. Explicitly close local resources;
            # do not turn an unrelated/network error into confirmed shutdown.
            cleanup_error = None
            try:
                self.config.session_releaser(handle)
            except Exception as close_error:
                cleanup_error = type(close_error).__name__
            if handle.is_closed() is not True:
                raise RelationalClientError(
                    'Firebird shutdown observed, but local release is '
                    'unconfirmed') from None
            self._forget_connection(handle)
            return {
                'connection_released': True,
                'rollback_completion_confirmed': False,
                'native_attachment_shutdown_observed': True,
                'native_status_codes': list(codes),
                'local_cleanup_error_type': cleanup_error,
                'driver_observation_only': True,
                'finality_interpreted_by_common_code': False,
            }

    def list_resources(self, request):
        handle = request.get('_provider_session_handle')
        if handle is None:
            with self._temporary_operation():
                return super().list_resources(request)
        with self._exclusive(handle):
            return super().list_resources(request)

    def _server_operation_database(self, database):
        # Native Firebird owns filename/alias canonicalization. Forward the
        # reviewed spelling; the application does not infer name equivalence.
        return database

    def run_server_operation(self, request, operation_id, database, options):
        if operation_id == 'database_statistics':
            from .statistics import validate_options
            validate_options(options)
        route = request.get('route') or {}
        if (getattr(getattr(self.config, 'profile', None), 'protocol_id', None) == 'firebird_embedded' or
                isinstance(route, Mapping) and route.get('attachment_mode') == 'embedded'):
            from .local_services import validate_operation
            route = validate_operation(route, operation_id, database, options)
            request = {**request, 'route': route}
        with self._temporary_operation():
            if isinstance(route, Mapping) and route.get('attachment_mode') == 'embedded':
                from .local_services import dispatch_target
                native_database = dispatch_target(database)
                if operation_id == 'backup_logical':
                    from .local_backup import dispatch_options
                    options = dispatch_options(options)
                if operation_id == 'restore_logical':
                    from .local_restore import dispatch_options
                    options = dispatch_options(options)
                if operation_id == 'restore_physical':
                    from .local_physical_restore import dispatch_options
                    options = dispatch_options(options)
            else:
                native_database = database
            scoped_request, scoped_options = self._service_role_scope(
                request, options)
            authentication = service_authentication(
                request.get('route', {}), options)
            request, options = scoped_request, scoped_options
            try:
                result = super().run_server_operation(
                    request, operation_id, native_database, options)
                result['service_authentication_requested'] = authentication
                if (operation_id == 'repair_database' and
                        isinstance(result.get('repair_selection_requested'),
                                   Mapping)):
                    # The task role is deliberately absent from start options:
                    # it was moved to this owned Services API attachment.
                    result['repair_selection_requested'] = {
                        **result['repair_selection_requested'],
                        'sql_role': (
                            request.get('route', {}).get('role') or None)}
                return result
            except RelationalClientError as exc:
                exc.native_status_codes = status_codes(exc)
                exc.service_authentication_requested = authentication
                raise

    @staticmethod
    def _limbo_scope(request, operation, draft):
        if (not isinstance(operation, str) or
                operation not in limbo.ATTACHMENT_OPERATIONS):
            raise RelationalClientError(
                'Unknown Firebird attachment recovery operation')
        if not isinstance(request, Mapping) or not isinstance(
                request.get('route'), Mapping):
            raise RelationalClientError('Firebird recovery route is invalid')
        route = copy.deepcopy(dict(request['route']))
        values = limbo.validate(operation, draft, route.get('database'))
        if values['role']:
            route['role'] = values['role']
        # Always open a fresh owned attachment, never borrow a query session.
        return {'route': route}, values

    def _release_recovery(self, recovery):
        recovery.close()
        if any(connection.is_closed() is not True
               for connection, _ in recovery.participants):
            raise RelationalClientError(
                'Recovery cannot release a borrowed active attachment')
        for connection, _identifier in recovery.participants:
            self._forget_connection(connection)
        self._recoveries.remove(recovery)

    def run_limbo_operation(self, request, operation, draft):
        with self._temporary_operation():
            scoped, values = self._limbo_scope(request, operation, draft)
            connection = self._connect(scoped)
            recovery = None
            observation = failure = None
            try:
                if operation == 'inspect_limbo':
                    observation = {
                        'transactions': limbo.inspect_attachment(
                            connection, self.module),
                        'inventory_complete': True,
                        'peer_states_observed': False,
                    }
                else:
                    recovery = limbo.NativeRecovery(
                        [(connection, values['transaction_id'])],
                        'commit' if operation == 'commit_limbo_local'
                        else 'rollback', self.module)
                    # Retain before dispatch: a failed detach must not let
                    # garbage collection release prepared native handles.
                    self._recoveries.append(recovery)
                    observation = recovery.run()
                observation.update({
                    'schema': 'cdeadmin.firebird-limbo-result.v1',
                    'operation_id': operation,
                    'database': scoped['route']['database'],
                    'scope': 'selected_database_only',
                    'global_outcome_inferred': False,
                    'automatic_mutation_retry': False,
                })
            except Exception as error:
                failure = RelationalClientError(
                    'Firebird prepared transaction operation failed (' +
                    type(error).__name__ + '). Inspect native state before '
                    'any further recovery decision; do not replay this task.')
                failure.native_status_codes = status_codes(error)
            finally:
                try:
                    if recovery is not None:
                        self._release_recovery(recovery)
                    else:
                        self._release_attachment(connection)
                    released = True
                except Exception as error:
                    released = False
                    if observation is None and failure is None:
                        failure = RelationalClientError(
                            'Firebird recovery attachment release unconfirmed')
                        failure.native_status_codes = status_codes(error)
                if observation is not None:
                    observation['attachment_released'] = released
                if failure is not None:
                    failure.attachment_released = released
            if failure is not None:
                raise failure from None
            return observation

    @staticmethod
    def _service_role_scope(request, options):
        # Firebird 5.0.4's database service start SPBs reject SQL_ROLE_NAME.
        # Service::start forwards the attachment role to the native utility.
        # Bind the reviewed task role to this one owned service attachment;
        # never change the saved endpoint or shared driver configuration.
        if (not isinstance(options, Mapping) or
                not isinstance(request, Mapping)):
            raise RelationalClientError('Firebird service request is invalid')
        scoped_request = copy.deepcopy(dict(request))
        scoped_options = copy.deepcopy(dict(options))
        route = scoped_request.get('route', {})
        if not isinstance(route, Mapping):
            raise RelationalClientError('Firebird service route is invalid')
        role = effective_service_role(
            scoped_options.pop('role', None), route.get('role'))
        if role:
            scoped_request['route'] = {
                **route, 'role': role}
        return scoped_request, scoped_options

    def _server_operation_error(self, error):
        codes = status_codes(error)
        diagnostic = ('; native status ' + ', '.join(map(str, codes))
                      if codes else '')
        failure = RelationalClientError(
            'Firebird service operation failed (' + type(error).__name__ +
            diagnostic + '). Completion is unconfirmed; inspect the native '
            'state before deciding what to do. Do not automatically replay '
            'the operation.')
        failure.gds_codes = codes
        failure.native_status_codes = codes
        return failure

    def admin_operation_field_contract(self, request):
        # The shared shutdown descriptor has a typed-name attention field;
        # the native service has no corresponding SPB option. Admit that
        # declared field without replacing the native option validators or
        # silently accepting arbitrary service arguments.
        if (request.get('resource_kind') != 'database' or
                request.get('operation_id') not in {
                    'shutdown_database', 'fixup_database',
                    'restore_logical', 'restore_physical'}):
            return None
        fields = copy.deepcopy(request['legacy_fields'])
        if not any(field['field_id'] == 'confirmation' for field in fields):
            draft = request.get('draft') or {}
            op_id = request.get('operation_id')
            embedded_mode = self.config.profile.protocol_id == 'firebird_embedded'
            restore_flags = draft.get('restore_flags')
            req_confirm = embedded_mode and (
                (op_id == 'restore_logical' and draft.get('replace_existing') is True) or
                (op_id == 'restore_physical' and isinstance(restore_flags, list) and 'IN_PLACE' in restore_flags)
            )
            fields.append({'field_id': 'confirmation', 'label': 'Confirmation',
                           'control': 'text', 'required': req_confirm})
        return {'fields': fields, 'authority': 'ui_descriptors/firebird/operations.json'}

    def validate_admin_operation(self, request):
        result = super().validate_admin_operation(request)
        route = request.get('_provider_route') or {}
        op_id = request.get('operation_id')
        if (not result.get('errors') and request.get('resource_kind') == 'database' and
                op_id in {'restore_logical', 'restore_physical', 'backup_physical'} and
                route.get('attachment_mode') == 'embedded'):
            from .local_services import validate_operation
            draft = request.get('draft', {})
            target_db = (draft.get('restore_database')
                         if op_id in {'restore_logical', 'restore_physical'}
                         else route.get('database'))
            try:
                selected = validate_operation(route, op_id, target_db, draft)
                if op_id == 'backup_physical':
                    from .local_physical_backup import selection
                    selection(selected, draft, require_absent=True)
            except RelationalClientError as error:
                code = ('invalid_local_backup' if op_id == 'backup_physical'
                        else 'invalid_local_restore')
                result.setdefault('errors', []).append({
                    'field_id': None, 'code': code, 'message': str(error)})
        return result

    def plan_admin_operation(self, request):
        with self._temporary_operation():
            plan = super().plan_admin_operation(request)
            payload = plan.get('provider_payload', {})
            # Identity-backed row operations consume a one-use selector at
            # compilation. DML does not have the stored/client DDL dialect
            # ambiguity restriction and must never be compiled a second time.
            if (request.get('operation_id') not in
                    {'insert', 'update', 'delete'}
                    and payload.get('compiled', {}).get('statements') and
                    payload.get('route', {}).get('database')):
                from .ddl_dialect import generated_dialect, observed_dialects
                connection = self._connect({'route': payload['route']})
                try:
                    binding = observed_dialects(connection)
                finally:
                    self._forget_and_close(connection)
                if binding['database_sql_dialect'] == 1:
                    with generated_dialect(1):
                        plan = super().plan_admin_operation(request)
                payload = plan['provider_payload']
                payload['firebird_dialect_binding'] = binding
                plan['command_preview']['firebird_dialect_binding'] = dict(
                    binding)
            if (payload.get('compiled', {}).get('statements') or
                    payload.get('compiled', {}).get('driver_operation') == 'firebird-drop-database'):
                from .metadata_guard import selection, observe
                selected = selection(request, self.config.administration)
                if selected is not None:
                    connection = self._connect({'route': payload['route']})
                    try:
                        payload['firebird_target_binding'] = observe(connection, selected)
                    finally:
                        self._forget_and_close(connection)
                    plan['command_preview']['native_target_revalidation_required'] = True
            if payload.get('compiled', {}).get('driver_operation') == (
                    'firebird-limbo'):
                compiled = payload['compiled']
                scoped, _values = self._limbo_scope(
                    {'route': payload['route']}, compiled['operation_id'],
                    compiled['options'])
                connection = self._connect(scoped)
                self._release_attachment(connection)
            if payload.get('compiled', {}).get('driver_operation') == (
                    'firebird-service'):
                service_route = payload['route']
                if payload['route'].get('attachment_mode') == 'embedded':
                    from . import local_services
                    compiled = payload['compiled']
                    route = local_services.validate_operation(payload['route'],
                        compiled['operation_id'], compiled['database'], compiled.get('options', {}))
                    compiled['database'] = route['database']
                    if compiled['operation_id'] == 'restore_logical':
                        from .local_restore import selection
                        release_catalog = getattr(self, '_release_idle_catalog', None)
                        if callable(release_catalog): release_catalog(route)
                        reviewed = selection(route, compiled.get('options', {}))
                        compiled['local_restore_selection'] = reviewed
                        state = reviewed['outputs'][0]['existing']
                        compiled['local_service_identity'] = ({'path':route['database'], **state} if state else None)
                        plan['command_preview']['local_restore_selection'] = copy.deepcopy(reviewed)
                        plan['impact'] = {'scope':'database', 'execution_host':'application-local',
                            'restore_files':copy.deepcopy(reviewed), 'partial_files_may_remain':True,
                            'canonical_outputs_rename_race_fenced':False}
                        plan.setdefault('warnings', []).append(
                            'Restore can create partial database files or replace the selected primary database. '
                            'Existing native attachments are not disconnected. Canonical output paths have '
                            'no external-process rename fence. Inspect any uncertain result; do not replay automatically.')
                    elif compiled['operation_id'] == 'restore_physical':
                        from .local_physical_restore import selection
                        release_catalog = getattr(self, '_release_idle_catalog', None)
                        if callable(release_catalog): release_catalog(route)
                        reviewed = selection(route, compiled.get('options', {}))
                        compiled['local_physical_restore_selection'] = reviewed
                        state = reviewed['outputs'][0]['existing']
                        compiled['local_service_identity'] = ({'path': route['database'], **state} if state else None)
                        plan['command_preview']['local_physical_restore_selection'] = copy.deepcopy(reviewed)
                        plan['impact'] = {'scope': 'database', 'execution_host': 'application-local',
                            'restore_files': copy.deepcopy(reviewed), 'partial_files_may_remain': True,
                            'canonical_outputs_rename_race_fenced': False}
                        plan.setdefault('warnings', []).append(
                            'Physical restore creates a new database file or applies increments in-place to an '
                            'offline database (leaving it read-only). Existing native attachments are not forced closed. '
                            'Canonical output paths have no external-process rename fence. Inspect any uncertain result; '
                            'do not replay automatically.')
                    else:
                        compiled['local_service_identity'] = local_services.file_identity(route)
                    compiled['execution_host'] = 'application-local'
                    service_route = route
                    if compiled['operation_id'] == 'upgrade_database':
                        from .repair import warnings
                        plan.setdefault('warnings', []).extend(warnings({'repair_action': 'UPGRADE_DB'}))
                    if compiled['operation_id'] == 'backup_logical':
                        from .local_backup import selection
                        compiled['local_backup_outputs'] = selection(route, compiled.get('options', {}))
                        plan['command_preview']['local_backup_outputs'] = copy.deepcopy(compiled['local_backup_outputs'])
                        plan['impact'] = {**(plan.get('impact') or {}),
                            'scope': 'database', 'execution_host': 'application-local',
                            'backup_output_files': copy.deepcopy(compiled['local_backup_outputs']),
                            'existing_files_overwritten': False, 'partial_files_may_remain': True}
                        plan.setdefault('warnings', []).append(
                            'Local backup never overwrites an existing output file. '
                            'Files may be partial after any error; retain the review, inspect '
                            'the native outcome and do not replay automatically. '
                            'Native completion is not proof of a tested restore.')
                    if compiled['operation_id'] == 'backup_physical':
                        from .local_physical_backup import selection
                        compiled['local_physical_backup_outputs'] = selection(route, compiled.get('options', {}))
                        plan['command_preview']['local_physical_backup_outputs'] = copy.deepcopy(compiled['local_physical_backup_outputs'])
                        plan['impact'] = {**(plan.get('impact') or {}),
                            'scope': 'database', 'execution_host': 'application-local',
                            'backup_output_files': copy.deepcopy(compiled['local_physical_backup_outputs']),
                            'existing_files_overwritten': False, 'partial_files_may_remain': True,
                            'canonical_outputs_rename_race_fenced': False}
                        plan.setdefault('warnings', []).append(
                            'Local physical backup creates the canonical output file exclusively without overwriting '
                            'existing files and records it in RDB$BACKUP_HISTORY. Files may be partial after any error; '
                            'inspect the native outcome and do not replay automatically.')
                # Services credentials may differ from a database attachment.
                # Obtain them before the visual layer retains the one-shot
                # plan. A credential refresh can replace the provider binding
                # and must not strand a reviewed plan during Apply. This only
                # attaches/detaches: no service action is started here.
                request, _options = self._service_role_scope(
                    {'route': service_route},
                    payload['compiled'].get('options', {}))
                server = self._connect_server(request)
                self._release_server(server)
            return plan

    def _verify_database_drop(self, connection, request):
        expected = request.get('_firebird_target_binding')
        if expected is not None:
            from .metadata_guard import verify
            verify(connection, expected)

    def _finish_server_operation(self, server, result, failure):
        try:
            receipt = self._release_server(server)
        except RelationalClientError as exc:
            receipt = {
                'connection_released': False,
                'service_handle_released': False,
                'driver_observation_only': True,
                'native_status_codes': list(status_codes(exc)),
                'message': (
                    'Firebird service handle release is unconfirmed. '
                    'Do not replay the operation; its returned outcome '
                    'is separate from handle cleanup.'),
            }
            # Failed attachments remain owned for explicit client release.
            # Never turn a returned native outcome into an unknown outcome,
            # or replace the original operation failure with a detach error.
            if result is None and failure is None:
                raise
        if result is not None:
            result['service_release'] = receipt
        elif failure is not None:
            failure.service_release = receipt

    def apply_admin_operation(self, request):
        payload = request.get('provider_payload') or {}
        compiled = payload.get('compiled') or {}
        local_service = (compiled.get('driver_operation') == 'firebird-service' and
                         payload.get('route', {}).get('attachment_mode') == 'embedded')
        if local_service:
            from . import local_services
            try:
                local_route = local_services.validate_operation(payload['route'], compiled['operation_id'],
                    compiled['database'], compiled.get('options', {}))
                if compiled['operation_id'] == 'restore_logical':
                    from .local_restore import selection, metadata_selection
                    if selection(local_route, compiled.get('options', {}), hash_inputs=False) != metadata_selection(compiled.get('local_restore_selection', {})):
                        raise RelationalClientError('Restore files changed since review; refresh and review again')
                elif compiled['operation_id'] == 'restore_physical':
                    from .local_physical_restore import selection, metadata_selection
                    if selection(local_route, compiled.get('options', {}), hash_inputs=False) != metadata_selection(compiled.get('local_physical_restore_selection', {})):
                        raise RelationalClientError('Physical restore files changed since review; refresh and review again')
                elif compiled.get('local_service_identity') != local_services.file_identity(local_route):
                    raise RelationalClientError('Local database file changed since review; refresh and review again')
                if compiled['operation_id'] == 'backup_logical':
                    from .local_backup import selection
                    if selection(local_route, compiled.get('options', {})) != compiled.get('local_backup_outputs'):
                        raise RelationalClientError('Local backup outputs changed since review; refresh and review again')
                if compiled['operation_id'] == 'backup_physical':
                    from .local_physical_backup import selection
                    if selection(local_route, compiled.get('options', {})) != compiled.get('local_physical_backup_outputs'):
                        raise RelationalClientError('Local physical backup output changed since review; refresh and review again')
                release_catalog = getattr(self, '_release_idle_catalog', None)
                if compiled['operation_id'] in {'repair_database', 'upgrade_database', 'restore_logical', 'restore_physical'} and callable(release_catalog):
                    release_catalog(local_route)
            except RelationalClientError as error:
                error.rejected = error.nothing_changed = True
                error.native_dispatched = error.automatic_retry = False
                raise
        def result_scope(result):
            if local_service:
                result['driver_observation'].update(execution_host='application-local',
                    native_provider='Engine13', network_authentication=False,
                    reviewed_file_identity=compiled['local_service_identity'],
                    file_identity_race_fenced=local_file_fenced,
                    native_filename_policy=('private_inode_alias' if local_file_fenced else 'canonical_filename_rechecked'),
                    native_utility_exit_code=None,
                    native_utility_exit_code_observed=False)
            return result
        def dispatch():
            handle = request.get('_provider_session_handle')
            if handle is None:
                with self._temporary_operation():
                    return result_scope(super(FirebirdQueryClient, self).apply_admin_operation(request))
            with self._exclusive(handle) as state:
                try:
                    return result_scope(super(FirebirdQueryClient, self).apply_admin_operation(request))
                except Exception as error:
                    if diagnostic_flag(error, 'task_rollback_unconfirmed'):
                        state.visual_task_state_unknown = True
                    raise
                except BaseException:
                    state.visual_task_state_unknown = True
                    raise
        if local_service:
            if compiled['operation_id'] == 'restore_logical':
                from .local_restore import execution, observations
                reviewed = compiled['local_restore_selection']
                with self._temporary_operation(), execution(local_route, compiled.get('options', {}), reviewed) as inputs, local_services.restore_target(local_route) as local_file_fenced:
                    result = dispatch()
                    result['driver_observation']['local_restore_files'] = observations(inputs, reviewed)
                    result['restored_database_target'] = {
                        'database':local_route['database'],
                        'display_name':local_route['database'].rsplit('/',1)[-1],
                        'registration_changed':False}
                    return result
            if compiled['operation_id'] == 'restore_physical':
                from .local_physical_restore import execution, observations
                reviewed = compiled['local_physical_restore_selection']
                with self._temporary_operation(), execution(local_route, compiled.get('options', {}), reviewed) as inputs, local_services.restore_target(local_route) as local_file_fenced:
                    result = dispatch()
                    result['driver_observation']['local_restore_files'] = observations(inputs, reviewed)
                    result['restored_database_target'] = {
                        'database': local_route['database'],
                        'display_name': local_route['database'].rsplit('/', 1)[-1],
                        'registration_changed': False}
                    return result
            with self._temporary_operation(), local_services.service_filename(
                    self, local_route, compiled['local_service_identity'],
                    compiled['operation_id'], compiled.get('options', {})) as local_file_fenced:
                if compiled['operation_id'] == 'backup_logical':
                    from .local_backup import reserve, observations
                    with reserve(local_route, compiled.get('options', {}), compiled['local_backup_outputs']) as outputs:
                        result = dispatch()
                        observed = observations(outputs)
                        result['driver_observation']['local_backup_outputs'] = observed
                        result['driver_observation']['outputs_at_reviewed_paths'] = all(
                            row['requested_path_still_names_output'] for row in observed)
                        result['driver_observation']['restore_verified'] = False
                        return result
                if compiled['operation_id'] == 'backup_physical':
                    from .local_physical_backup import execution, observations
                    with execution(local_route, compiled.get('options', {}), compiled['local_physical_backup_outputs']) as outputs:
                        result = dispatch()
                        observed = observations(outputs)
                        result['driver_observation']['local_physical_backup_outputs'] = observed
                        result['driver_observation']['outputs_at_reviewed_paths'] = all(
                            row['requested_path_names_regular_file'] for row in observed)
                        result['driver_observation']['restore_verified'] = False
                        return result
                return dispatch()
        return dispatch()

    def read_admin_rows(self, request):
        handle = request.get('_provider_session_handle')
        if handle is None:
            with self._temporary_operation():
                return super().read_admin_rows(request)
        with self._exclusive(handle):
            return super().read_admin_rows(request)

    def close(self):
        acquired = []
        with self._admission:
            if self._closed:
                return
            if self._opening:
                raise RelationalClientError(
                    'Firebird connections are still opening')
            if self._native_operations:
                raise RelationalClientError(
                    'Firebird native operations are still running')
            try:
                for state in self._attachment_states.values():
                    if not state.lock.acquire(blocking=False):
                        raise RelationalClientError('Firebird session is busy')
                    acquired.append(state.lock)
                    if state.query is not None:
                        raise RelationalClientError(
                            'Firebird queries must finish before closing')
                failures = []
                protected = set()
                for recovery in tuple(self._recoveries):
                    try:
                        self._release_recovery(recovery)
                    except Exception as exc:
                        failures.append(exc)
                        protected.update(id(connection) for connection, _ in
                                         recovery.participants)
                evict_catalog = getattr(self, '_evict_catalog_pool', None)
                if callable(evict_catalog):
                    evict_catalog()
                for handle in tuple(self._connections):
                    if id(handle) in protected:
                        continue
                    try:
                        self._close_result_stream(handle)
                        self._release_attachment(handle)
                    except Exception as exc:
                        failures.append(exc)
                if failures:
                    # Independent attachments still need their release attempt.
                    # Failed handles remain owned for an explicit retry.
                    raise failures[0]
                self._queries.clear()
                self._attachment_states.clear()
                super().close()
                self._closed = True
            finally:
                for lock in reversed(acquired):
                    lock.release()
