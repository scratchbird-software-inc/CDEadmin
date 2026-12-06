##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""How each engine's driver stops a running statement (registered with ``sdk.query_guard``; docs/ANALYTICS_MODULE.md SQ-20).

SQLite and DuckDB interrupt the connection; PostgreSQL cancels it; MySQL and MariaDB stop a statement from a second connection
(``KILL QUERY``), which ``other`` opens; Firebird cancels the operation on the attachment. Importing this module registers all of
them; the code that runs a guarded query imports it.
"""

from __future__ import annotations

from typing import Any, Callable

from ..sdk.query_guard import register_engine_cancel


def _interrupt(connection: Any, _other):
    return connection.interrupt


def _cancel(connection: Any, _other):
    return connection.cancel


def _kill_query(connection: Any, other: Callable[[], Any] | None):
    if other is None:
        raise ValueError('MySQL and MariaDB need a second connection to cancel a statement')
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


def _firebird(connection: Any, _other):
    from firebird.driver import CancelType

    def cancel():
        connection._att.cancel_operation(CancelType.RAISE)
    return cancel


for _engine in ('sqlite', 'duckdb'):
    register_engine_cancel(_engine, _interrupt)
register_engine_cancel('postgresql', _cancel)
for _engine in ('mysql', 'mariadb'):
    register_engine_cancel(_engine, _kill_query)
register_engine_cancel('firebird', _firebird)
