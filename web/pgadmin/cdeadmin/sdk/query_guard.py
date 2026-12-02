##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""Time limit and cancellation for one query (docs/ANALYTICS_MODULE.md SQ-20).

A query runs in the caller's thread; a watchdog thread asks the engine to
stop it when the time is up or when ``cancel()`` is called, using the
driver's own way of doing that. The caller sees ``QueryTimeout`` or
``QueryCancelled`` instead of the driver's error. The default limit is 60
seconds. It guards recursive queries, whose depth the builder cannot know,
as much as any other.
"""
from __future__ import annotations

import threading
from typing import Any, Callable

DEFAULT_TIMEOUT = 60.0
MAX_TIMEOUT = 3600.0


class QueryStopped(RuntimeError):
    """The query was stopped before it finished."""


class QueryTimeout(QueryStopped):
    """The time limit ran out."""


class QueryCancelled(QueryStopped):
    """The user asked to stop it."""


def engine_cancel(engine: str, connection: Any,
                  other: Callable[[], Any] | None = None) -> Callable[[], None]:
    """The cancel call for one connection of ``engine``.

    MySQL and MariaDB stop a statement from a second connection
    (``KILL QUERY``): ``other`` opens one.
    """
    if engine in ('sqlite', 'duckdb'):
        return connection.interrupt
    if engine == 'postgresql':
        return connection.cancel
    if engine in ('mysql', 'mariadb'):
        if other is None:
            raise ValueError('MySQL and MariaDB need a second connection '
                             'to cancel a statement')
        identifier = connection.connection_id

        def kill():
            second = other()
            try:
                cursor = second.cursor()
                cursor.execute(f'KILL QUERY {int(identifier)}')
                cursor.close()
            finally:
                second.close()
        return kill
    if engine == 'firebird':
        from firebird.driver import CancelType

        def cancel():
            connection._att.cancel_operation(CancelType.RAISE)
        return cancel
    raise ValueError(f'no cancel call for {engine}')


class Guard:
    """One guarded run: ``Guard(cancel, timeout).run(function)``."""

    def __init__(self, cancel: Callable[[], None],
                 timeout: float = DEFAULT_TIMEOUT):
        if not isinstance(timeout, (int, float)) or isinstance(
                timeout, bool) or not (0 < timeout <= MAX_TIMEOUT):
            raise ValueError(
                f'The time limit is more than 0 and at most {MAX_TIMEOUT:g} '
                'seconds.')
        self._cancel = cancel
        self.timeout = float(timeout)
        self._reason: str | None = None
        self._done = threading.Event()
        self._lock = threading.Lock()

    def cancel(self):
        """Stop the running query on request (callable from any thread)."""
        self._stop('cancelled')

    def _stop(self, reason):
        with self._lock:
            if self._done.is_set() or self._reason:
                return
            self._reason = reason
        try:
            self._cancel()
        except Exception:
            pass    # the engine may already have finished the statement

    def _raise_if_stopped(self, cause):
        if self._reason == 'timeout':
            raise QueryTimeout(
                f'The query ran longer than {self.timeout:g} seconds '
                'and was stopped.') from cause
        if self._reason == 'cancelled':
            raise QueryCancelled('The query was cancelled.') from cause

    def run(self, function: Callable[[], Any]) -> Any:
        def watch():
            if not self._done.wait(self.timeout):
                self._stop('timeout')
        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            try:
                result = function()
            except Exception as exc:
                self._raise_if_stopped(exc)
                raise
            # MySQL answers a killed SLEEP() with a row, not an error: a
            # result that came back after the stop is not a complete one.
            self._raise_if_stopped(None)
            return result
        finally:
            with self._lock:
                self._done.set()
            watcher.join(1.0)
