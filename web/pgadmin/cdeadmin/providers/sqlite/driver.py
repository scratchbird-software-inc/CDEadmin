"""SQLite-owned execution, interruption and retained connection lifecycle."""
import copy
import json
import os
import queue
import re
import shutil
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager

from pgadmin.cdeadmin.sdk import RelationalClientError, RelationalDBAPIClient
from .values import parameters, value


def error_identity(exc):
    return {key: item for key, item in {
        'type': type(exc).__name__,
        'sqlite_errorcode': getattr(exc, 'sqlite_errorcode', None),
        'sqlite_errorname': getattr(exc, 'sqlite_errorname', None),
    }.items() if isinstance(item, (str, int))}


def statement_error(exc):
    """The identity of a failed statement plus SQLite's own words for it.

    The editor shows ``message`` when there is one and only the bare type
    ("OperationalError") otherwise.  The statement is the user's own, against
    their own database, and SQLite's message names the object or column at
    fault ("no such table: orders"), so it is bounded and shown.
    """
    identity = error_identity(exc)
    message = str(exc).strip()
    if message:
        identity['message'] = message[:400]
    return identity


def uncertain_error(exc):
    code = getattr(exc, 'sqlite_errorcode', None)
    return code is None or (
        code & 255) in {
        sqlite3.SQLITE_IOERR,
        sqlite3.SQLITE_CORRUPT,
        sqlite3.SQLITE_NOTADB,
        sqlite3.SQLITE_PROTOCOL,
        sqlite3.SQLITE_INTERNAL,
        sqlite3.SQLITE_MISUSE,
    }


class SQLiteConnection(sqlite3.Connection):
    """Retain authorization policy so editor compilation can compose it."""

    def __init__(self, *args, **kwargs):
        from .config_bridge import before_open,finish_open,cancel_open
        staged=before_open()
        try:
            super().__init__(*args, **kwargs)
            self._cdeadmin_config_api=finish_open(staged,self)
        except BaseException:
            cancel_open(staged)
            try:super().close()
            except Exception:pass
            raise
        self._cdeadmin_authorizer = None
        self._cdeadmin_progress_handler = (None, 0)
        self._cdeadmin_extension_directories = []
        self._cdeadmin_loaded_extensions = []
        self._cdeadmin_internal_sql = threading.local()
        self._cdeadmin_session_api = None
        self._cdeadmin_array_api = None
        self._cdeadmin_preupdate_api = None
        self._cdeadmin_trace_callback = None
        self._cdeadmin_pragma_policy_reviews = {}

    def close(self):
        if self._cdeadmin_preupdate_api is not None:
            self._cdeadmin_preupdate_api.close_all()
        if self._cdeadmin_array_api is not None:
            self._cdeadmin_array_api.close_all()
        if self._cdeadmin_session_api is not None:
            self._cdeadmin_session_api.close_all()
        super().close()
        bridge=getattr(self,'_cdeadmin_config_api',None)
        if bridge is not None:bridge.release(self)
        self._cdeadmin_config_api=None
        self._cdeadmin_pragma_policy_reviews.clear()
        self._cdeadmin_session_api = None
        self._cdeadmin_array_api = None
        self._cdeadmin_preupdate_api = None
        for directory in self._cdeadmin_extension_directories:
            shutil.rmtree(directory, ignore_errors=True)
        self._cdeadmin_extension_directories.clear()
        self._cdeadmin_loaded_extensions.clear()

    def __del__(self):
        bridge=getattr(self,'_cdeadmin_config_api',None)
        if bridge is not None and not bridge.closed:
            try:self.close()
            except Exception:pass  # Never claim release if a native owner refused cleanup.

    def set_trace_callback(self, callback):
        if callback is not None and not callable(callback):
            raise TypeError('SQLite trace callback must be callable or None')
        self._cdeadmin_trace_callback = callback
        def trace(source):
            if not getattr(self._cdeadmin_internal_sql, 'session_api', False) and not getattr(self._cdeadmin_internal_sql, 'array_api', False) and not getattr(self._cdeadmin_internal_sql, 'preupdate_api', False):
                return callback(source)
        super().set_trace_callback(None if callback is None else trace)

    def set_authorizer(self, callback):
        super().set_authorizer(callback)
        self._cdeadmin_authorizer = callback

    def set_progress_handler(self, callback, n):
        super().set_progress_handler(callback, n)
        self._cdeadmin_progress_handler = (callback, n) if callback is not None and n > 0 else (None, 0)


class Execution:
    def __init__(self, connection, source, bound):
        self.connection = connection
        self.source, self.bound = source, bound
        self.reference = str(uuid.uuid4())
        self.pages = queue.Queue(2)
        self.finished = threading.Event()
        self.stop = threading.Event()
        self.lock = threading.Lock()
        self.error = None
        self.uncertain = False
        self.final = None
        self.metrics = None
        self.worker = threading.Thread(target=self._run, daemon=True,
                                       name='cdeadmin-sqlite-query')

    def _put(self, page):
        while not self.stop.is_set():
            try:
                self.pages.put(page, timeout=.05)
                return
            except queue.Full:
                pass

    def _run(self):
        cursor = None
        started = time.perf_counter()
        dispatched = None
        buffered = 0
        try:
            if self.stop.is_set():
                return
            cursor = self.connection.cursor()
            cursor.execute(self.source, self.bound)
            dispatched = time.perf_counter()
            columns = [{'name': item[0], 'key': str(i), 'ordinal': i,
                        'native_type': 'dynamic'}
                       for i, item in enumerate(cursor.description or ())]
            offset, rows, size = 0, [], 0
            while cursor.description and not self.stop.is_set():
                native = cursor.fetchone()
                if native is None:
                    break
                row = [value(item) for item in native]
                length = len(json.dumps(row, ensure_ascii=True))
                if rows and (len(rows) >= 256 or size + length > 1024 * 1024):
                    self._put(self._page(columns, rows, offset, False, None))
                    offset += len(rows)
                    rows, size = [], 0
                rows.append(row)
                size += length
                buffered += 1
            self._put(self._page(columns, rows, offset, True, cursor.rowcount))
        except Exception as exc:
            self.error = statement_error(exc)
            self.uncertain = uncertain_error(exc)
        finally:
            ended = time.perf_counter()
            self.metrics = {
                'prepare_ms': None,
                'dispatch_ms': round((dispatched - started) * 1000, 3)
                    if dispatched is not None else None,
                'fetch_ms': round((ended - dispatched) * 1000, 3)
                    if dispatched is not None else None,
                'execute_ms': round((ended - started) * 1000, 3),
                'rows_buffered': buffered,
                'plan': None,
                'measurement_scope': (
                    'Client dispatch through final local row fetch and encoding; '
                    'may include consumer backpressure. Preparation is not '
                    'separately measured. No plan is inferred.'),
            }
            if cursor is not None:
                try:
                    cursor.close()
                except Exception as exc:
                    self.error = error_identity(exc)
                    self.uncertain = True
            self.source = self.bound = None
            self.finished.set()

    @staticmethod
    def _page(columns, rows, offset, end, rowcount):
        return {
            'schema': {
                'columns': columns},
            'payload': {
                'rows': rows,
                'has_page': True,
                'row_offset': offset,
                'result_set_index': 0,
                'result_set_end': end,
                'rowcount': rowcount}}

    def cancel(self):
        if self.finished.is_set():
            return False
        self.stop.set()
        self.connection.interrupt()
        return True

    def describe(self):
        with self.lock:
            if self.final is not None:
                return copy.deepcopy(self.final)
            try:
                page = self.pages.get(timeout=.05)
            except queue.Empty:
                page = {'schema': {'columns': []},
                        'payload': {'rows': [], 'has_page': False}}
            complete = self.finished.is_set() and self.pages.empty()
            page.update(result_kind='tabular', complete=complete,
                        stream_reference=self.reference)
            page['payload']['cancel_requested'] = self.stop.is_set()
            if complete:
                page['payload'].update(error=self.error,
                                       session_reuse_blocked=self.uncertain,
                                       statement_metrics=self.metrics)
                self.final = copy.deepcopy(page)
            return page


class SQLiteClient(RelationalDBAPIClient):
    def admin_operation_field_contract(self, request):
        if (request['resource_kind'], request['operation_id']) in {('index', 'create'), ('virtual-table', 'create'), ('fts-table', 'create'), ('trigger', 'create')}:
            from ...ui_descriptors.field_contract import descriptor_field_contract
            return descriptor_field_contract('sqlite', request)
        if (request['resource_kind'], request['operation_id']) != (
                'table', 'create'):
            return None
        from ...ui_descriptors.field_contract import descriptor_field_contract
        declared = descriptor_field_contract('sqlite', request)
        fields = copy.deepcopy(request['legacy_fields'])
        column = next(f for f in declared['fields'] if f['field_id'] == 'columns')
        fields = [column if f['field_id'] == 'columns' else f for f in fields]
        known = {field['field_id'] for field in fields}
        for field in declared['fields']:
            if field['field_id'] in {'strict', 'without_rowid'} - known:
                fields.append(field)
        return {'fields': fields,
                'authority': 'ui_descriptors/sqlite/forms/table.form.json'}

    def plan_admin_operation(self, request):
        from .virtual_inputs import runtime_gate
        runtime_gate(request, self.module.sqlite_version)
        return super().plan_admin_operation(request)

    def validate_admin_operation(self, request):
        from .virtual_inputs import runtime_gate
        try:
            runtime_gate(request, self.module.sqlite_version)
        except RelationalClientError as error:
            return {'errors':[{'field_id':None, 'code':'unsupported_sqlite_constructor', 'message':str(error)}]}
        result = super().validate_admin_operation(request)
        if (request.get('resource_kind'), request.get('operation_id')) == (
                'table', 'create') and request.get('draft', {}).get('strict'):
            from ...ui_descriptors import version_gate_state
            declared = self.admin_operation_field_contract({
                **request, 'legacy_fields': []})
            strict = next(field for field in declared['fields']
                          if field['field_id'] == 'strict')
            available, reason = version_gate_state(
                strict.get('version'), self.module.sqlite_version)
            if not available:
                result['errors'].append({
                    'field_id': 'strict', 'code': 'unsupported_version',
                    'message': reason})
        return result

    def __init__(self, config, module=None):
        super().__init__(config, module)
        if getattr(self.module, 'threadsafety', 0) == 0:
            raise RelationalClientError('SQLite runtime must support threads')
        self._lock = threading.RLock()
        self._executions = []
        self._uncertain = set()
        self._busy = set()
        self._closing = False

    def _connect(self, request):
        with self._lock:
            if self._closing:
                raise RelationalClientError('SQLite client is closed')
            observed = getattr(self.module, 'sqlite_version', None)
            profile = self.config.profile
            if not isinstance(observed, str) or (
                    not profile.accepts_runtime_version(observed)):
                raise RelationalClientError(
                    f'SQLite native runtime {observed} is outside the '
                    f'supported {profile.version_requirement} range')
            handle=super()._connect(request)
            route=self._route(request)
            handle._cdeadmin_filesystem_root=route.get('filesystem_root')
            return handle

    def _require_idle(self, handle):
        if handle not in self._connections:
            raise RelationalClientError('SQLite session is unavailable')
        if id(handle) in self._busy:
            raise RelationalClientError('SQLite session operation is active')
        for token in self._executions:
            if token.connection is handle:
                if token.final is None:
                    raise RelationalClientError(
                        'SQLite session execution is active')
                if token.uncertain:
                    self._uncertain.add(id(handle))
        if id(handle) in self._uncertain:
            raise RelationalClientError(
                'SQLite session state is unknown; close it')

    @contextmanager
    def grid_read(self, handle, execution=None):
        with self._lock:
            self._require_idle(handle)
            self._busy.add(id(handle))
        try:
            if execution is None:
                yield
                return
            previous, interval = handle._cdeadmin_progress_handler

            def progress():
                try:
                    execution.check_stop()
                except RuntimeError:
                    return 1
                return previous() if previous is not None else 0

            with execution.cancellable_row_read(handle.interrupt):
                handle.set_progress_handler(progress, interval or 1000)
                try:
                    yield
                finally:
                    try:
                        handle.set_progress_handler(previous, interval)
                    except Exception:
                        with self._lock:
                            self._uncertain.add(id(handle))
                        raise RelationalClientError(
                            'SQLite row reader progress handler could not be restored; close this session'
                        ) from None
        finally:
            with self._lock:
                self._busy.discard(id(handle))

    @contextmanager
    def _compilation_authorization(self, handle):
        previous = handle._cdeadmin_authorizer
        suppressed = False

        def authorize(action, first, second, database, context):
            nonlocal suppressed
            admitted = (previous(action, first, second, database, context)
                        if previous is not None else sqlite3.SQLITE_OK)
            if admitted == sqlite3.SQLITE_OK and action == sqlite3.SQLITE_PRAGMA:
                # PRAGMA can mutate settings or call the VFS during compilation.
                suppressed = True
                return sqlite3.SQLITE_IGNORE
            return admitted

        handle.set_authorizer(authorize)
        try:
            yield lambda: suppressed
        finally:
            try:
                handle.set_authorizer(previous)
            except Exception:
                with self._lock:
                    self._uncertain.add(id(handle))
                raise RelationalClientError('SQLite editor authorization cleanup is unconfirmed; close this session') from None

    def describe_statement(self, handle, source):
        bridge = getattr(handle, '_cdeadmin_config_api', None)
        native = getattr(bridge.module, 'describe_statement', None) if bridge else None
        if native is None:
            receipt = self.validate_parse_only(handle, source)
            if receipt.get('grammar_valid') is not True:
                raise RelationalClientError(receipt.get('diagnostic', {}).get('message') or receipt['scope'])
            columns, parameters = [], []
            suppressed = receipt['pragma_preparation_suppressed']
        else:
            with self._lock:
                self._require_idle(handle)
                self._busy.add(id(handle))
            try:
                with self._compilation_authorization(handle) as pragma_suppressed:
                    columns, parameters, tail = native(bridge.capsule, source)
                    suppressed = pragma_suppressed()
                remaining = re.sub(r'--[^\n]*|/\*[\s\S]*?(?:\*/|$)', '', tail)
                if remaining.strip(' \t\r\n\f;'):
                    raise RelationalClientError('Select exactly one SQLite statement to prepare')
            finally:
                with self._lock:
                    self._busy.discard(id(handle))
        return {
            'statement_type': 'SQLite native prepare' if native else 'SQLite EXPLAIN compilation',
            'statement_execution_requested': False,
            'columns_complete': bool(native) and not suppressed and all(col['native_type'] for col in columns),
            'parameters_complete': bool(native) and not suppressed and not parameters,
            'pragma_preparation_suppressed': suppressed,
            'columns': columns,
            'parameters': parameters,
        }

    def validate_parse_only(self, handle, source):
        """Compile on the retained SQLite schema without executing the VM."""
        if not isinstance(source, str) or not source.strip():
            raise RelationalClientError('SQLite source is required')
        with self._lock:
            self._require_idle(handle)
            self._busy.add(id(handle))
        try:
            statement = source.strip()
            leading = re.sub(r'^(?:(?:[\s\ufeff]+)|(?:--[^\r\n]*(?:\r?\n|$))|(?:/\*[\s\S]*?\*/))*', '', statement)
            if not re.match(r'^EXPLAIN\b', leading, re.I):
                statement = 'EXPLAIN ' + statement
            if not isinstance(handle, SQLiteConnection):
                return {'grammar_valid': None, 'scope': 'SQLite editor authorization policy is unavailable; compilation was not attempted.'}
            cursor = handle.cursor()
            try:
                with self._compilation_authorization(handle) as pragma_suppressed:
                    cursor.execute(statement)
                    cursor.fetchone()
                    return {'grammar_valid': True, 'pragma_preparation_suppressed': pragma_suppressed(),
                        'scope': 'SQLite native EXPLAIN compilation; PRAGMA settings and VFS callbacks are suppressed; no submitted statement VM was executed.'}
            except sqlite3.ProgrammingError as error:
                if 'binding' in str(error).lower():
                    return {'grammar_valid': None,
                        'scope': 'SQLite parsed a parameterized statement; bindings are required for full native validation.'}
                raise
            except sqlite3.Error as error:
                message = str(error)
                syntax = any(marker in message.lower() for marker in (
                    'syntax error', 'incomplete input', 'unrecognized token'))
                return {'grammar_valid': False if syntax else None,
                    'scope': 'SQLite native compilation; submitted SQL was not executed.',
                    'diagnostic': {'code': 'SQLITE_NATIVE_SYNTAX' if syntax else 'SQLITE_NATIVE_CONTEXT',
                        'message': message[:400], 'severity': 'error' if syntax else 'warning'}}
            finally:
                cursor.close()
        finally:
            with self._lock:
                self._busy.discard(id(handle))

    def execute(self, handle, request):
        source = request.get('source')
        if not isinstance(source, str) or not source.strip():
            raise RelationalClientError('SQLite query source is required')
        bound = parameters(request.get('parameters'))
        with self._lock:
            self._require_idle(handle)
            from .array_bindings import bind_arrays
            source,bound=bind_arrays(handle,source,bound)
            token = Execution(handle, source, bound)
            token.worker.start()
            self._executions.append(token)
            return token

    def describe_result(self, token):
        if token not in self._executions:
            raise RelationalClientError('SQLite result token is invalid')
        return token.describe()

    def cancel(self, token):
        with self._lock:
            if token not in self._executions:
                raise RelationalClientError('SQLite result token is invalid')
            return token.cancel()

    def describe_transaction(self, handle):
        with self._lock:
            uncertain = (id(handle) in self._uncertain or any(
                token.connection is handle and token.uncertain
                for token in self._executions))
            return dict(super().describe_transaction(handle),
                        session_reuse_blocked=uncertain)

    def control_transaction(self, handle, action):
        if action not in self.transaction_actions:
            raise RelationalClientError('SQLite transaction action is invalid')
        with self._lock:
            self._require_idle(handle)
            self._busy.add(id(handle))
        try:
            getattr(handle, action)()
        except Exception as exc:
            with self._lock:
                if uncertain_error(exc):
                    self._uncertain.add(id(handle))
            identity = error_identity(exc)
            raise RelationalClientError(
                'SQLite transaction command failed: ' +
                json.dumps(identity, sort_keys=True)) from None
        finally:
            with self._lock:
                self._busy.discard(id(handle))

    def close_session(self, handle):
        with self._lock:
            if id(handle) in self._busy:
                raise RelationalClientError(
                    'SQLite session operation is active')
            if handle not in self._connections:
                raise RelationalClientError('SQLite session is unavailable')
            for token in self._executions:
                if token.connection is not handle:
                    continue
                token.cancel()
                token.worker.join(timeout=5)
                if not token.finished.is_set():
                    raise RelationalClientError(
                        'SQLite worker still owns the session')
                while token.final is None:
                    token.describe()
                if token.uncertain:
                    self._uncertain.add(id(handle))
            rollback_requested = False
            rollback_error = None
            try:
                if id(handle) not in self._uncertain and handle.in_transaction:
                    rollback_requested = True
                    handle.rollback()
            except Exception as exc:
                rollback_error = error_identity(exc)
                self._uncertain.add(id(handle))
            uncertain = id(handle) in self._uncertain
            self._forget_and_close(handle)
            return {'connection_released': True,
                    'rollback_requested': rollback_requested,
                    'rollback_error': rollback_error,
                    'outcome_unknown': uncertain,
                    'driver_observation_only': True}

    def _forget_and_close(self, connection):
        # Never remove the last owner before native release succeeds.
        try:
            connection.close()
        except Exception:
            self._uncertain.add(id(connection))
            raise RelationalClientError(
                'SQLite connection release failed') from None
        self._forget_connection(connection)
        self._uncertain.discard(id(connection))

    def _discard_failed_session(self, connection):
        self._forget_and_close(connection)

    def run_database_operation(self, connection, route, operation_id, options):
        with self._lock:
            self._require_idle(connection)
            if operation_id == 'backup':
                from ..embedded_route import contained_database
                target = contained_database(
                    dict(route, database=options.get('backup_path')))
                for other in self._connections:
                    database = self._connection_databases.get(id(other))
                    if (other is connection or not database or
                            database == ':memory:'):
                        continue
                    if os.path.realpath(database) == target or (
                            os.path.exists(database) and os.path.exists(target)
                            and os.path.samefile(database, target)):
                        raise RelationalClientError(
                            'SQLite backup destination is attached')
            self._busy.add(id(connection))
        try:
            return super().run_database_operation(connection, route,
                                                  operation_id, options)
        except RelationalClientError as exc:
            if getattr(exc, 'session_reuse_blocked', False):
                with self._lock:
                    self._uncertain.add(id(connection))
            raise
        finally:
            with self._lock:
                self._busy.discard(id(connection))

    def list_resources(self, request):
        with self._lock:
            handle = request.get('_provider_session_handle')
            if handle is not None:
                self._require_idle(handle)
            return super().list_resources(request)

    def close(self):
        with self._lock:
            self._closing = True
            failures = []
            for connection in list(self._connections):
                try:
                    self.close_session(connection)
                except Exception as exc:
                    failures.append(type(exc).__name__)
            if failures:
                raise RelationalClientError(
                    'SQLite session cleanup is incomplete')
            self._executions.clear()
