##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

"""PostgreSQL provider adapters around preserved pgAdmin behavior.

This module owns PostgreSQL-specific catalog templates, driver calls and
transaction presentation.  Common CDEadmin code treats every provider-native
transaction payload as opaque.
"""

from __future__ import annotations

import copy
import re
import json
import uuid
import threading
from contextlib import ExitStack, contextmanager, nullcontext
from functools import wraps
from dataclasses import dataclass, field
from typing import Any, Mapping

from psycopg import Cursor as NativeCursor
from flask import render_template

from pgadmin.utils.compile_template_name import compile_template_path
from pgadmin.utils.driver.registry import DriverRegistry
from pgadmin.cdeadmin.data_studio import (
    CompletionContribution,
    ExecutionContribution,
    LanguageContribution,
    SessionContribution,
)
from pgadmin.cdeadmin.results import ResultAdapterContribution
from pgadmin.cdeadmin.resources.models import (
    ResourceCommandContribution,
    ResourceInspectorContribution,
)
from pgadmin.cdeadmin.resources.properties import (
    normalize_resource_properties,
)
from pgadmin.cdeadmin.visual_admin import (
    ProviderVisualAdministration,
    enrich_engine_experience,
)
from .execution import (
    Execution, parameters as native_parameters, control as native_control,
)
from .native_admin import (
    _native_target,
    PostgreSQLNativeAdminError, compile_native_admin,
)
from .catalog_capture import CAPTURE_RESOURCE_KINDS
from .support_policy import admission_error, public_version
from .legacy_identity import (
    constraint_indexes, foreign_server_wrappers, implicit_type_ids,
    legacy_route, schema_oids)
from .preserved_surface import (
    SURFACE_ID, adapt_catalog, concept_declarations, administration_operations,
)


# The identity is one module, importable without this one.
from .identity import (  # noqa: E402
    PROFILE_ID, PROFILE_VERSION, PROVIDER_ID, PROVIDER_VERSION,
)
LEGACY_DRIVER_TYPE = 'psycopg3'
APPROVED_DRIVER_VERSIONS = frozenset({'3.2.13', '3.3.4'})
EVIDENCE_REFERENCE = 'cde-prep-050:postgresql-preservation-20260831'
CATALOG_KINDS = frozenset({'database', 'schema', 'table', 'conversion',
                           'operator-class', 'operator-family', 'access-method', 'transform', 'operator', 'aggregate', 'large-object',
                           'role', 'tablespace', 'replica-node',
                           'pgagent-job', 'server-status'})
# Server-level kinds below the server root (M3, 2026-11-11): the inherited
# tree's Login/Group Roles, Tablespaces, Replica Nodes and pgAgent Jobs
# collections.
SERVER_LEVEL_KINDS = frozenset({'role', 'tablespace', 'replica-node',
                                'pgagent-job', 'server-status'})
# Relation kinds whose pg_attribute facts become column children (M3).
COLUMN_OWNER_KINDS = frozenset({'table', 'partitioned-table', 'view',
                                'materialized-view', 'foreign-table'})
# Kinds listed at server scope (M3, 2026-11-11): the inherited tree's
# server-level collections beside the databases.
SERVER_SCOPE_KINDS = ('database', 'role', 'tablespace', 'replica-node',
                      'pgagent-job', 'server-status')
TABULAR_RENDER_CAPABILITY = 'postgresql.result.tabular.render'
SERVER_STATUS_SQL = """SELECT 1 AS oid, 'Server status' AS name,
    pg_catalog.current_setting('server_version') AS version,
    pg_catalog.pg_postmaster_start_time()::pg_catalog.text AS started_at,
    pg_catalog.floor(pg_catalog.date_part('epoch', pg_catalog.now() - pg_catalog.pg_postmaster_start_time()))::pg_catalog.int8 AS uptime_seconds,
    (SELECT pg_catalog.count(*) FROM pg_catalog.pg_stat_activity WHERE backend_type = 'client backend')::pg_catalog.int8 AS connections,
    pg_catalog.current_setting('max_connections')::pg_catalog.int8 AS max_connections,
    pg_catalog.current_setting('superuser_reserved_connections')::pg_catalog.int8 AS superuser_reserved_connections,
    CASE WHEN (SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user)
              OR pg_catalog.pg_has_role(current_user, 'pg_read_all_stats', 'member')
         THEN (SELECT pg_catalog.count(*) FROM pg_catalog.pg_stat_activity
               WHERE backend_type = 'client backend' AND state = 'active')::pg_catalog.int8 END AS active_sessions,
    pg_catalog.pg_is_in_recovery() AS in_recovery,
    pg_catalog.current_setting('data_checksums') AS data_checksums,
    pg_catalog.current_setting('wal_level') AS wal_level,
    pg_catalog.current_setting('server_encoding') AS server_encoding,
    pg_catalog.current_setting('TimeZone') AS time_zone,
    pg_catalog.now()::pg_catalog.text AS observed_at"""

TOOL_DISPOSITIONS = {
    'backup': 'provider-local-existing-tool',
    'restore': 'provider-local-existing-tool',
    'maintenance': 'provider-local-existing-tool',
    'psql': 'provider-local-existing-tool',
    'debugger': 'provider-local-existing-tool',
}

POSTGRESQL_CONCEPT_DECLARATIONS = {
    'relational': concept_declarations(),
}
POSTGRESQL_ADMIN_OPERATIONS = administration_operations()


def _surface_facts(native):
    """Family forms read a resource's native block by field id (the editor
    host spreads it into the dialog's record), so the editor facts are
    surfaced at the top level wherever no native key holds that name
    (owner direction 2026-11-11: the forms show the current values)."""
    for key, facts in list(native.items()):
        if key.endswith('_facts') and isinstance(facts, Mapping):
            for name, value in facts.items():
                native.setdefault(name, value)
    return native



_JSON_TYPE_CODES = (114, 3802)  # json, jsonb


def _decode_json_columns(observation):
    """pgAdmin's driver hands json and jsonb columns back as text. Observation
    rows are structured values, so decode those columns by their declared type
    (never by guessing from the text)."""
    names = [column['name'] for column in observation.get('columns', ())
             if column.get('type_code') in _JSON_TYPE_CODES]
    if not names:
        return observation
    rows = []
    for row in observation.get('rows', ()):
        row = dict(row)
        for name in names:
            if isinstance(row.get(name), str):
                row[name] = json.loads(row[name])
        rows.append(row)
    return dict(observation, rows=rows)

class PostgreSQLProviderError(RuntimeError):
    """A PostgreSQL provider operation cannot be completed safely."""

    @classmethod
    def refusing(cls, source):
        """The provider error for a compiler refusal, keeping the reason code and field it carried."""
        error = cls(str(source))
        error.refusal_code = getattr(source, 'refusal_code', None)
        error.refusal_field = getattr(source, 'refusal_field', None)
        return error


class PostgreSQLStatementRejected(PostgreSQLProviderError):
    """The server rejected the administrative statement before anything
    was committed (owner decision 2026-11-11): the outcome is known, nothing
    changed, and the SQLSTATE and the server's message may be shown."""

    rejected = True
    nothing_changed = True

    def __init__(self, message, sqlstate=None):
        super().__init__(message)
        self.sqlstate = sqlstate
        self.message = message


_SQLSTATE = re.compile(r'^[0-9A-Z]{5}$')


def _rejection(error):
    """Build the rejection from a driver error text or a psycopg error."""
    sqlstate = None
    text = ''
    if isinstance(error, str):
        text = error
        match = re.search(r'SQL state:\s*([0-9A-Z]{5})', text)
        if match:
            sqlstate = match.group(1)
    else:
        diag = getattr(error, 'diag', None)
        sqlstate = (getattr(error, 'sqlstate', None) or
                    getattr(diag, 'sqlstate', None))
        text = (getattr(diag, 'message_primary', None) or str(error))
    if not isinstance(sqlstate, str) or _SQLSTATE.match(sqlstate) is None:
        sqlstate = None
    first = str(text).replace('\x00', '').strip().splitlines()
    message = (first[0] if first else 'the statement was rejected').strip()
    for prefix in ('ERROR:', 'FATAL:'):
        if message.startswith(prefix):
            message = message[len(prefix):].strip()
    return PostgreSQLStatementRejected(message[:500], sqlstate)


def _mapping(value: object) -> dict[str, Any]:
    if isinstance(value, Mapping):
        return dict(value)
    to_dict = getattr(value, 'to_dict', None)
    if callable(to_dict):
        return to_dict()
    raise PostgreSQLProviderError('provider request must be a contract DTO')


def _extension(payload: Mapping[str, Any]) -> dict[str, Any]:
    extensions = payload.get('extensions', {})
    if not isinstance(extensions, Mapping):
        raise PostgreSQLProviderError('extensions must be an object')
    value = extensions.get('postgresql', {})
    if not isinstance(value, Mapping):
        raise PostgreSQLProviderError(
            'extensions.postgresql must be an object'
        )
    return dict(value)


def _required_int(value: Mapping[str, Any], name: str) -> int:
    item = value.get(name)
    if isinstance(item, bool) or not isinstance(item, int):
        raise PostgreSQLProviderError(f'postgresql.{name} must be an integer')
    return item


def _required_text(value, label):
    if not isinstance(value, str) or not value.strip() or '\x00' in value:
        raise PostgreSQLProviderError(f'{label} must not be empty')
    return value.strip()


def _provider_serialized(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self._state_lock:
            return method(self, *args, **kwargs)
    return call


def _session_serialized(method):
    @_provider_serialized
    @wraps(method)
    def call(self, request):
        payload = _mapping(request)
        session_id = payload.get('session_id')
        if not session_id and payload.get('operation_id'):
            session_id = self._operation(payload['operation_id']).session_id
        state = self._sessions.get(session_id)
        if state is None:
            # Terminal receipts remain observable after explicit session close.
            return method(self, request)
        with state.lock:
            return method(self, request)
    return call


@dataclass
class _SessionState:
    server_id: int
    database_id: int | None
    connection_id: str
    connection: object
    manager: object
    uncertain: bool = False
    attached: bool = False
    row_page: object = None
    row_snapshot: object = None
    prepared_gid: str | None = None
    notifications: object = None
    lock: object = field(default_factory=threading.RLock)


@dataclass
class _OperationState:
    operation: dict[str, Any]
    execution_id: str
    session_id: str
    connection: object
    result: dict[str, Any] | None = None
    execution: object = None


class PostgreSQLCatalogSource:
    """Execute preserved PostgreSQL browser templates without moving them."""

    def __init__(self, driver, renderer=render_template):
        self._driver = driver
        self._renderer = renderer

    def read(
        self,
        catalog_kind: str,
        route: Mapping[str, Any],
        object_id: int | None = None,
    ) -> list[dict[str, Any]]:
        if catalog_kind not in CATALOG_KINDS:
            raise PostgreSQLProviderError(
                f'unsupported PostgreSQL catalog kind {catalog_kind!r}'
            )
        server_id = _required_int(route, 'server_id')
        manager = self._driver.connection_manager(server_id)
        if manager is None:
            raise PostgreSQLProviderError('PostgreSQL server is unavailable')
        if catalog_kind == 'database':
            return self._databases(manager, object_id)
        if catalog_kind in SERVER_LEVEL_KINDS:
            return self._cluster_objects(manager, catalog_kind, object_id)
        database_id = _required_int(route, 'database_id')
        connection = manager.connection(did=database_id)
        if catalog_kind in {'conversion', 'operator-class', 'operator-family', 'access-method', 'transform', 'operator', 'aggregate', 'large-object'}:
            return self._advanced(connection, catalog_kind, route, object_id)
        if catalog_kind == 'schema':
            return self._schemas(manager, connection, route, object_id)
        return self._tables(manager, connection, route, object_id)

    def _advanced(self, connection, kind, route, object_id):
        if not connection.connected():
            raise PostgreSQLProviderError('Connect to the selected database before browsing objects')
        queries = {
            'large-object': ('SELECT c.oid,c.oid::text AS name,pg_catalog.pg_get_userbyid(c.lomowner) AS owner '
                'FROM pg_catalog.pg_largeobject_metadata c', None),
            'aggregate': ('SELECT c.oid, c.proname AS name, n.nspname AS schema, '
                'pg_catalog.pg_get_function_identity_arguments(c.oid) AS identity_arguments '
                ', (pg_catalog.pg_identify_object(\'pg_catalog.pg_proc\'::regclass,c.oid,0)).identity AS sql_identity '
                'FROM pg_catalog.pg_proc c JOIN pg_catalog.pg_aggregate a ON a.aggfnoid=c.oid '
                'JOIN pg_catalog.pg_namespace n ON n.oid=c.pronamespace', 'n.oid'),
            'operator': ('SELECT c.oid, c.oprname AS name, n.nspname AS schema, '
                'CASE WHEN c.oprleft=0 THEN NULL ELSE (pg_catalog.pg_identify_object(\'pg_catalog.pg_type\'::regclass,c.oprleft,0)).identity END AS left_type, '
                '(pg_catalog.pg_identify_object(\'pg_catalog.pg_type\'::regclass,c.oprright,0)).identity AS right_type '
                'FROM pg_catalog.pg_operator c JOIN pg_catalog.pg_namespace n ON n.oid=c.oprnamespace', 'n.oid'),
            'access-method': ('SELECT c.oid, c.amname AS name, c.amtype AS method_type, '
                'c.amhandler::pg_catalog.regproc::text AS handler FROM pg_catalog.pg_am c', None),
            'transform': ("SELECT c.oid, pg_catalog.quote_ident(n.nspname) || '.' || pg_catalog.quote_ident(t.typname) || ' / ' || l.lanname AS name, "
                "pg_catalog.quote_ident(n.nspname) || '.' || pg_catalog.quote_ident(t.typname) AS data_type, l.lanname AS language "
                'FROM pg_catalog.pg_transform c JOIN pg_catalog.pg_language l ON l.oid=c.trflang '
                'JOIN pg_catalog.pg_type t ON t.oid=c.trftype '
                'JOIN pg_catalog.pg_namespace n ON n.oid=t.typnamespace', None),
            'conversion': ('SELECT c.oid, c.conname AS name, n.nspname AS schema '
                'FROM pg_catalog.pg_conversion c JOIN pg_catalog.pg_namespace n ON n.oid=c.connamespace', 'n.oid'),
            'operator-class': ('SELECT c.oid, c.opcname AS name, n.nspname AS schema, a.amname AS index_method '
                'FROM pg_catalog.pg_opclass c JOIN pg_catalog.pg_namespace n ON n.oid=c.opcnamespace '
                'JOIN pg_catalog.pg_am a ON a.oid=c.opcmethod', 'n.oid'),
            'operator-family': ('SELECT c.oid, c.opfname AS name, n.nspname AS schema, a.amname AS index_method '
                'FROM pg_catalog.pg_opfamily c JOIN pg_catalog.pg_namespace n ON n.oid=c.opfnamespace '
                'JOIN pg_catalog.pg_am a ON a.oid=c.opfmethod', 'n.oid'),
        }
        statement, schema_column = queries[kind]
        clauses, parameters = [], []
        if schema_column:
            clauses.append(schema_column + '=%s')
            parameters.append(_required_int(route, 'schema_id'))
        if object_id is not None:
            clauses.append('c.oid=%s')
            parameters.append(object_id)
        if clauses:
            statement += ' WHERE ' + ' AND '.join(clauses)
        statement += ' ORDER BY name, c.oid LIMIT 1001'
        status, result = connection.execute_dict(statement, parameters)
        rows = self._rows(status, result)
        if len(rows) > 1000:
            raise PostgreSQLProviderError('Advanced-object catalog exceeds 1000 objects; narrow the scope')
        return rows

    def _cluster_objects(self, manager, catalog_kind, object_id):
        """Roles, tablespaces, replica nodes and pgAgent jobs from the
        inherited node templates."""
        connection = manager.connection()
        if catalog_kind == 'pgagent-job':
            # pgAgent is an optional extension; return [] cleanly when absent.
            status, installed_res = connection.execute_dict(
                "SELECT pg_catalog.to_regclass('pgagent.pga_job') IS NOT NULL AS installed"
            )
            installed_rows = self._rows(status, installed_res)
            if not installed_rows or not installed_rows[0].get('installed'):
                return []
            # The inherited pgAgent Jobs collection (maintenance database):
            # the job row with its agent, class and last log status.
            sql = self._renderer('pga_job/sql/pre3.4/properties.sql',
                                 jid=object_id, conn=connection)
            status, result = connection.execute_dict(sql)
            rows = [{**row, 'name': row.get('jobname')}
                    for row in self._rows(status, result)]
            if object_id is not None:
                # The editor's initial values (M6): steps, schedules and
                # whether this pgAgent has the connection-string column.
                status, result = connection.execute_dict(
                    "SELECT EXISTS(SELECT 1 FROM information_schema.columns"
                    " WHERE table_schema='pgagent' AND table_name="
                    "'pga_jobstep' AND column_name='jstconnstr')"
                    " AS has_connstr")
                has_connstr = bool(
                    self._rows(status, result)[0].get('has_connstr'))
                status, result = connection.execute_dict(self._renderer(
                    'pga_job/sql/pre3.4/steps.sql', jid=object_id,
                    jstid=None, has_connstr=has_connstr, conn=connection))
                steps = self._rows(status, result)
                status, result = connection.execute_dict(self._renderer(
                    'pga_job/sql/pre3.4/schedules.sql', jid=object_id,
                    jscid=None, conn=connection))
                schedules = self._rows(status, result)
                for row in rows:
                    row.update(has_connstr=has_connstr, steps=steps,
                               schedules=schedules)
            return rows
        if catalog_kind == 'server-status':
            # One read-only reading of what the server reports now, on the user's own connection. A value
            # the server will not show this user is NULL (never zero): sessions of other roles are only
            # described to superusers and members of pg_read_all_stats.
            status, result = connection.execute_dict(SERVER_STATUS_SQL)
            return self._rows(status, result)
        if catalog_kind == 'replica-node':
            # The inherited Replica Nodes collection: pg_stat_replication
            # rows joined to their slots, keyed by the walsender pid. The
            # properties template carries the name and every column.
            template = 'replica_nodes/sql/#{0}#/properties.sql'.format(
                manager.version)
            sql = self._renderer(template, pid=object_id, conn=connection)
            status, result = connection.execute_dict(sql)
            return self._rows(status, result)
        if catalog_kind == 'role':
            template = 'roles/sql/#{0}#/nodes.sql'.format(manager.version)
            sql = self._renderer(template, rid=object_id, conn=connection)
        else:
            template = 'tablespaces/sql/#{0}#/nodes.sql'.format(
                manager.version)
            sql = self._renderer(template, tsid=object_id, conn=connection)
        status, result = connection.execute_dict(sql)
        rows = self._rows(status, result)
        if catalog_kind == 'tablespace':
            rows = self._with_acls(connection, rows, 'pg_tablespace', 'oid', 'spcacl', 'spcacl')
        if catalog_kind == 'role':
            # The inherited role template names the role rolname.
            rows = [{**row, 'name': row.get('rolname')} for row in rows]
            self._enrich_role_rows(connection, rows)
        return rows

    def _enrich_role_rows(self, connection, rows):
        """Enrich role rows with pg_roles attributes, pg_auth_members and rolconfig."""
        if not rows or not callable(getattr(connection, 'execute_dict', None)):
            return
        try:
            st, res = connection.execute_dict(
                "SELECT oid, rolname, rolsuper, rolinherit, rolcreaterole, "
                "rolcreatedb, rolcanlogin, rolreplication, rolbypassrls, "
                "rolconnlimit, CASE WHEN rolvaliduntil IS NULL THEN NULL "
                "ELSE rolvaliduntil::text END AS rolvaliduntil, rolconfig "
                "FROM pg_catalog.pg_roles"
            )
            role_by_name = {
                r['rolname']: r for r in (res.get('rows', []) if st and isinstance(res, Mapping) else ())
                if isinstance(r, Mapping) and r.get('rolname')
            }
        except Exception:
            role_by_name = {}

        membership_by_member = {}
        members_by_role = {}
        try:
            st, res = connection.execute_dict(
                "SELECT r.rolname AS role_name, m.rolname AS member_name, "
                "am.admin_option, am.inherit_option, am.set_option "
                "FROM pg_catalog.pg_auth_members am "
                "JOIN pg_catalog.pg_roles r ON r.oid = am.roleid "
                "JOIN pg_catalog.pg_roles m ON m.oid = am.member "
                "ORDER BY r.rolname, m.rolname"
            )
            if not st:
                st, res = connection.execute_dict(
                    "SELECT r.rolname AS role_name, m.rolname AS member_name, "
                    "am.admin_option, true AS inherit_option, true AS set_option "
                    "FROM pg_catalog.pg_auth_members am "
                    "JOIN pg_catalog.pg_roles r ON r.oid = am.roleid "
                    "JOIN pg_catalog.pg_roles m ON m.oid = am.member "
                    "ORDER BY r.rolname, m.rolname"
                )
            for mrow in (res.get('rows', []) if st and isinstance(res, Mapping) else ()):
                rname = mrow.get('role_name')
                mname = mrow.get('member_name')
                if not rname or not mname:
                    continue
                adm = bool(mrow.get('admin_option', False))
                inh = bool(mrow.get('inherit_option', True))
                set_o = bool(mrow.get('set_option', True))
                membership_by_member.setdefault(mname, []).append({
                    'role': rname, 'admin': adm, 'admin_option': adm,
                    'inherit': inh, 'inherit_option': inh,
                    'set': set_o, 'set_option': set_o,
                })
                members_by_role.setdefault(rname, []).append({
                    'role': mname, 'admin': adm, 'admin_option': adm,
                    'inherit': inh, 'inherit_option': inh,
                    'set': set_o, 'set_option': set_o,
                })
        except Exception:
            pass

        db_settings_by_role = {}
        try:
            st, res = connection.execute_dict(
                "SELECT r.rolname, d.datname AS database, s.setconfig "
                "FROM pg_catalog.pg_db_role_setting s "
                "JOIN pg_catalog.pg_roles r ON r.oid = s.setrole "
                "LEFT JOIN pg_catalog.pg_database d ON d.oid = s.setdatabase "
                "WHERE s.setrole <> 0 ORDER BY r.rolname, d.datname NULLS FIRST"
            )
            for srow in (res.get('rows', []) if st and isinstance(res, Mapping) else ()):
                rname = srow.get('rolname')
                dbname = srow.get('database')
                for cfg in srow.get('setconfig') or ():
                    if isinstance(cfg, str) and '=' in cfg:
                        k, v = cfg.split('=', 1)
                        entry = {'name': k, 'value': v}
                        if dbname:
                            entry['database'] = dbname
                        db_settings_by_role.setdefault(rname, []).append(entry)
        except Exception:
            pass

        for row in rows:
            rname = row.get('rolname') or row.get('name')
            if not rname:
                continue
            extra = role_by_name.get(rname)
            if extra:
                for k in (
                    'rolsuper', 'rolinherit', 'rolcreaterole', 'rolcreatedb',
                    'rolcanlogin', 'rolreplication', 'rolbypassrls',
                    'rolconnlimit', 'rolvaliduntil', 'rolconfig',
                ):
                    if extra.get(k) is not None or k not in row:
                        row[k] = extra.get(k)
            if role_by_name:
                row['rolmembership'] = membership_by_member.get(rname, [])
                row['rolmembers'] = members_by_role.get(rname, [])
                row['db_role_settings'] = db_settings_by_role.get(rname, [])

    def _databases(self, manager, object_id):
        connection = manager.connection()
        template = 'databases/sql/#{0}#/nodes.sql'.format(manager.version)
        sql = self._renderer(
            template,
            did=object_id,
            conn=connection,
            last_system_oid=0,
            show_system_objects=True,
            db_restrictions=None,
        )
        status, result = connection.execute_dict(sql)
        return self._with_acls(connection, self._rows(status, result), 'pg_database', 'did', 'datacl', 'datacl')

    @staticmethod
    def _with_acls(connection, rows, catalog, id_key, acl_column, key):
        """Add each row's stored ACL as aclitem text (``None`` when the column is NULL, which means the
        default ACL, not "nobody"). The inherited node queries do not select it. A failed read leaves the
        rows without the key, and so without grants, rather than reporting a false empty list."""
        if not rows or not callable(getattr(connection, 'execute_dict', None)):
            return rows
        try:
            status, result = connection.execute_dict(
                f"SELECT oid, CASE WHEN {acl_column} IS NULL THEN NULL "
                f"ELSE ARRAY(SELECT a::text FROM unnest({acl_column}) a) END AS acl FROM pg_catalog.{catalog}")
            acls = {int(r['oid']): r.get('acl') for r in (result.get('rows', []) if status and isinstance(result, Mapping) else ())
                    if isinstance(r, Mapping) and r.get('oid') is not None}
        except Exception:
            return rows
        for row in rows:
            identity = row.get(id_key)
            if isinstance(identity, int) and identity in acls:
                row[key] = acls[identity]
        return rows

    def _schemas(self, manager, connection, route, object_id):
        template = 'schemas/{0}/#{1}#/sql/nodes.sql'.format(
            manager.server_type, manager.version
        )
        sql = self._renderer(
            template,
            show_sysobj=bool(route.get('show_system_objects', False)),
            scid=object_id,
            schema_restrictions=None,
            conn=connection,
        )
        status, result = connection.execute_2darray(sql)
        return self._rows(status, result)

    def _tables(self, manager, connection, route, object_id):
        schema_id = _required_int(route, 'schema_id')
        template = '/'.join((
            compile_template_path('tables/sql', manager.version),
            'nodes.sql',
        ))
        sql = self._renderer(
            template,
            scid=schema_id,
            tid=object_id,
        )
        status, result = connection.execute_2darray(sql)
        return self._rows(status, result)

    @staticmethod
    def _rows(status, result):
        if not status:
            raise PostgreSQLProviderError(str(result))
        if not isinstance(result, Mapping) or not isinstance(
            result.get('rows'), list
        ):
            raise PostgreSQLProviderError(
                'PostgreSQL catalog response has no row collection'
            )
        return [dict(row) for row in result['rows']]


class PostgreSQLProvider:
    """Endpoint-isolated facade over the existing PostgreSQL implementation."""

    def __init__(self, context, permissions, driver=None, catalog_source=None):
        self.context = context
        self.permissions = permissions
        self._driver = driver or DriverRegistry.get(LEGACY_DRIVER_TYPE)
        self._catalog = catalog_source or PostgreSQLCatalogSource(self._driver)
        self._sessions: dict[str, _SessionState] = {}
        self._operations: dict[str, _OperationState] = {}
        self._completion_adapters: dict[str, object] = {}
        self._closed = False
        self._state_lock = threading.RLock()
        from .connection_pool import PostgreSQLConnectionPoolRegistry
        self._pools = PostgreSQLConnectionPoolRegistry()
        self._visual_admin = ProviderVisualAdministration(
            context, permissions, 'postgresql', PROFILE_VERSION,
            client=self, operation_gate=self.supports_admin_operation,
        )

    @property
    def pool_registry(self):
        return self._pools

    @staticmethod
    def effective_version_capabilities(native_version):
        from .support_policy import effective_capabilities_for_version
        return effective_capabilities_for_version(native_version)

    @staticmethod
    def supports_admin_operation(resource_kind, operation_id):
        return operation_id in POSTGRESQL_ADMIN_OPERATIONS.get(
            resource_kind, frozenset()
        )

    @staticmethod
    def engine_contract_descriptor():
        from ...engine_contracts import contract_descriptor
        from .contracts import PROFILE,dialect_task_ids
        return contract_descriptor(PROFILE,__name__,dialect_task_ids())

    @staticmethod
    def visual_admin_catalog(catalog):
        """Expose only operations routed to the preserved PostgreSQL UI."""
        return adapt_catalog(catalog)

    @staticmethod
    def _native_admin_route(request):
        route = request.get('_provider_route') or {}
        if not isinstance(route, Mapping):
            raise PostgreSQLProviderError(
                'PostgreSQL provider route is invalid'
            )
        # Database, role and tablespace changes run from the server scope
        # (M4): the attachment is the maintenance database, so no database
        # id.
        kind = request.get('resource_kind')
        optional = (kind in {'database', 'role', 'tablespace', 'server', 'pgagent-job', 'parameter-acl', 'prepared-transaction'}
                    and request.get('operation_id') != 'install-drop-namespace-guard')
        if kind == 'database' and request.get('operation_id') == 'drop':
            # DROP DATABASE cannot run on a connection to that database
            # (M6): it always runs from the server scope attachment.
            return {'server_id': _required_int(route, 'server_id'),
                    'database_id': None}
        if kind == 'database' and request.get('operation_id') == 'alter':
            # ALTER DEFAULT PRIVILEGES acts inside the database (owner
            # direction 2026-11-11): such a plan attaches to it.
            from .databases import has_default_privileges
            draft = request.get('draft') or {}
            if isinstance(draft, Mapping) and has_default_privileges(draft):
                native = _native_target(request)
                meta = native.get('catalog_metadata') or {}
                oid = meta.get('did', native.get('native_identity',
                                                 native.get('oid')))
                if isinstance(oid, str) and oid.isdigit():
                    oid = int(oid)
                if type(oid) is not int:
                    raise PostgreSQLProviderError(
                        'the database identity is not known to the listing')
                return {'server_id': _required_int(route, 'server_id'),
                        'database_id': oid}
        from .maintenance import DATABASE_PICKED, database_reference_oid
        if (kind, request.get('operation_id')) in DATABASE_PICKED:
            # The dialog picks the database these run in (M6).
            draft = request.get('draft') or {}
            try:
                picked = database_reference_oid(
                    draft.get('database') if isinstance(draft, Mapping)
                    else None)
            except Exception as exc:
                raise PostgreSQLProviderError.refusing(exc) from exc
            return {'server_id': _required_int(route, 'server_id'),
                    'database_id': picked}
        return {
            'server_id': _required_int(route, 'server_id'),
            'database_id': (route.get('database_id') if optional and
                            route.get('database_id') is None else
                            _required_int(route, 'database_id')),
        }

    @classmethod
    def _compile_native_admin(cls, request):
        try:
            return compile_native_admin(request)
        except PostgreSQLNativeAdminError as exc:
            raise PostgreSQLProviderError.refusing(exc) from exc

    @staticmethod
    def _check_admin_version(connection, compiled):
        minimum = compiled.get('minimum_server_version')
        if minimum and connection.info.server_version < minimum:
            raise PostgreSQLStatementRejected(f'This native operation requires PostgreSQL {minimum // 10000} or later')

    @staticmethod
    def _admin_warnings(request, compiled):
        warnings = []
        if compiled.get('autocommit'):
            warnings.append('Runs outside a transaction block and cannot be rolled back; an interrupted '
                            'REINDEX CONCURRENTLY can leave an invalid index behind.')
        if request['operation_id'] == 'truncate' and request['resource_kind'] == 'table':
            warnings.append('TRUNCATE permanently removes every row of the table.')
        if compiled.get('server_file_operation'):
            warnings.append('File paths refer to the database server host. Native function privileges and OS file access apply.')
            if compiled['server_file_operation'] == 'export':
                warnings.append('Export can overwrite the selected file. SQL rollback does not undo server filesystem output.')
        return warnings

    def plan_admin_operation(self, request):
        compiled = self._compile_native_admin(request)
        preview_statement = compiled.get('preview_statement', compiled['statement'])
        payload = {
            'resource_kind': request['resource_kind'],
            'operation_id': request['operation_id'],
            'target_resource': copy.deepcopy(request.get('target_resource')),
            'draft': copy.deepcopy(request.get('draft') or {}),
            'route': self._native_admin_route(request),
            'statement': preview_statement,
            'read_only': compiled['read_only'],
            **{key: compiled[key] for key in ('returns_rows', 'post_statement', 'expected_sha256', 'server_file_operation', 'autocommit', 'maintenance', 'minimum_server_version', 'observation_statement', 'reload_conf') if key in compiled},
        }
        from . import checkpoint, prepared_transactions, retained_admin
        checkpoint_peer = None
        prepared_binding = None
        retained_binding = None
        requested_session_id = request.get('session_id')
        if requested_session_id is not None:
            retained_binding = retained_admin.observe_retained_session(
                self, _required_text(requested_session_id, 'session_id'), payload['route'], compiled
            )
            payload['retained_session_binding'] = retained_binding
        elif compiled.get('minimum_server_version') or checkpoint.applies(request) or prepared_transactions.applies_resolution(request):
            session = self.open_session({'route': payload['route']})
            try:
                state = self._sessions[session['session_id']]
                self._ensure_native_connection(state)
                self._check_admin_version(state.connection.conn, compiled)
                if checkpoint.applies(request):
                    checkpoint_peer = checkpoint.peer(state.connection.conn)
                if prepared_transactions.applies_resolution(request):
                    try:
                        prepared_binding = prepared_transactions.verify_binding(
                            state.connection.conn,
                            compiled['maintenance']['expected_binding'],
                        )
                    except PostgreSQLNativeAdminError as err:
                        raise PostgreSQLStatementRejected(str(err)) from None
            finally:
                self.close_session(session)
        planned = {
            'command_preview': {
                'language': 'postgresql-sql',
                'statement': preview_statement,
                'provider_owned': True,
                **({'verification_statement': compiled['post_statement']} if 'post_statement' in compiled else {}),
            },
            'provider_payload': payload,
            'warnings': self._admin_warnings(request, compiled),
            'receipt': {
                'provider_owned': True,
                'automatic_mutation_retry': False,
                'common_transaction_finality_inference': False,
            },
        }
        if prepared_binding is not None:
            payload['prepared_xact_binding'] = prepared_binding
            planned['command_preview']['native_target_identity'] = copy.deepcopy(prepared_binding)
            planned['warnings'].append(
                'Prepared 2PC resolution runs outside a SQL transaction block and cannot be undone. '
                'ScratchBird Studio never guesses external distributed-transaction coordinator decisions; '
                'GID, database, owner and XID are re-verified immediately before dispatch with no automatic replay.'
            )
        if retained_binding is not None:
            planned['command_preview']['retained_session'] = copy.deepcopy(retained_binding)
            planned['warnings'].append(
                'Runs on the selected retained session backend without reconnecting or committing an enclosing caller transaction.'
            )
        if checkpoint_peer is not None:
            payload['checkpoint_peer_identity'] = checkpoint_peer
            planned['command_preview']['native_peer_identity'] = copy.deepcopy(checkpoint_peer)
            planned['warnings'].append('CHECKPOINT runs outside a SQL transaction. Native timeout or cancellation can stop waiting while checkpoint work continues. A lost acknowledgement is unknown, never a rollback or permission to replay. No physical durability beyond the native acknowledgement is inferred.')
        from . import destructive_identity
        if destructive_identity.applies(request):
            self.permissions.require('administer')
            self.permissions.require('execute')
            try:
                expected = destructive_identity.target(request)
            except destructive_identity.IdentityConflict as error:
                raise PostgreSQLStatementRejected(str(error)) from None
            planned['warnings'].append(
                'DROP rechecks the native server, principal, schema and table identity under '
                'native namespace/relation catalog-row locks held through dispatch and commit. Ordinary owners '
                'need the database superuser-installed DROP namespace guard. Where native table '
                'ACLs permit, an additional relation lock is acquired before dispatch; other native '
                'owners use DROP itself to acquire that lock with a 1ms timeout. No extra schema '
                'CREATE rights, temporary guard DDL or table ACL grants are required. '
                'A busy or changed target needs a new review. No unguarded fallback is used.')
            session = self.open_session({'route': payload['route']})
            state = self._sessions[session['session_id']]
            try:
                self._ensure_native_connection(state)
                connection = state.connection
                if connection.transaction_status() != 0:
                    raise PostgreSQLProviderError('DROP identity review requires an idle owned connection')
                status, _ = native_control(connection.conn, 'BEGIN READ ONLY')
                if not status:
                    raise PostgreSQLProviderError('DROP identity review transaction could not start')
                binding = destructive_identity.observe(connection.conn, expected, payload['route'].get('database_id'))
                payload['destructive_identity'] = binding
                planned['command_preview']['native_target_identity'] = copy.deepcopy(binding)
            except destructive_identity.IdentityConflict as error:
                raise PostgreSQLStatementRejected(str(error)) from None
            finally:
                self.close_session(session)
        return planned

    @_provider_serialized
    def apply_admin_operation(self, request):
        payload = request.get('provider_payload') or {}
        if not isinstance(payload, Mapping):
            raise PostgreSQLProviderError('provider plan is invalid')
        route = payload.get('route') or {}
        statement = _required_text(payload.get('statement'), 'statement')
        compiled = self._compile_native_admin(payload)
        compiled_check = {k: v for k, v in compiled.items() if k != 'preview_statement'}
        expected = {
            'statement': compiled['statement']
            if compiled.get('preview_statement', compiled['statement']) == statement
            else statement,
            'read_only': payload.get('read_only'),
        }
        for key in ('returns_rows', 'post_statement', 'expected_sha256', 'server_file_operation', 'autocommit', 'maintenance', 'minimum_server_version', 'observation_statement', 'reload_conf'):
            if key in compiled_check:
                expected[key] = payload.get(key)
        if compiled_check != expected:
            raise PostgreSQLProviderError('Retained administrative statement changed')
        statement = compiled['statement']
        self.permissions.require('data_read' if compiled['read_only'] else 'administer')
        self.permissions.require('execute')
        if payload.get('retained_session_binding'):
            from . import retained_admin
            return retained_admin.apply_on_retained_session(self, payload, compiled)
        database_id = route.get('database_id')
        if database_id is not None:
            database_id = _required_int(route, 'database_id')
        session = self.open_session({'route': route})
        state = self._sessions[session['session_id']]
        response = None
        observation = None
        reload_rows = None
        committing = False
        file_export_dispatched = False
        checkpoint_dispatched = False
        prepared_dispatched = False
        from . import checkpoint, prepared_transactions
        is_checkpoint = checkpoint.applies(payload)
        is_prepared_resolution = prepared_transactions.applies_resolution(payload)
        try:
            self._ensure_native_connection(state)
            connection = state.connection
            self._check_admin_version(connection.conn, compiled)
            if connection.transaction_status() != 0:
                raise PostgreSQLProviderError('Administrative connection must be idle')
            autocommit = compiled.get('autocommit') is True
            if autocommit:
                # VACUUM and REINDEX CONCURRENTLY/SCHEMA/DATABASE are refused inside a transaction block.
                if getattr(connection.conn, 'autocommit', None) is not True:
                    raise PostgreSQLProviderError('Autocommit is required for this maintenance statement')
            else:
                status, _ = native_control(connection.conn,
                    'BEGIN READ ONLY' if compiled['read_only'] else 'BEGIN')
                if not status:
                    raise PostgreSQLProviderError('Administrative transaction could not start')
                status, _ = native_control(connection.conn, 'SET LOCAL standard_conforming_strings = on')
                if not status:
                    raise PostgreSQLProviderError('Administrative literal policy could not be established')
            status, identity = connection.execute_dict(
                'SELECT oid FROM pg_catalog.pg_database WHERE datname = current_database()')
            if not status or (database_id is not None and
                              identity.get('rows') != [{'oid': database_id}]):
                raise PostgreSQLProviderError('Selected administrative database identity changed')
            if payload.get('operation_id') == 'install-drop-namespace-guard':
                with NativeCursor(connection.conn) as installer_cursor:
                    installer_cursor.execute('SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname=CURRENT_USER')
                    if installer_cursor.fetchone() != (True,):
                        raise PostgreSQLStatementRejected('Installing the native namespace DROP guard requires the database superuser')
            from . import destructive_identity
            if destructive_identity.applies(payload):
                try:
                    destructive_identity.lock_and_revalidate(
                        connection.conn, payload, payload.get('destructive_identity'), database_id)
                except destructive_identity.IdentityConflict as error:
                    raise PostgreSQLStatementRejected(str(error)) from None
                except Exception as error:
                    if getattr(error, 'sqlstate', None):
                        raise _rejection(error) from None
                    raise
            if is_checkpoint:
                if not payload.get('checkpoint_peer_identity') or checkpoint.peer(connection.conn) != payload['checkpoint_peer_identity']:
                    raise PostgreSQLStatementRejected('Native checkpoint peer/principal changed; review again')
                timeout = compiled['maintenance']['wait_timeout_ms']
                status, _ = native_control(connection.conn, f"SET statement_timeout = '{timeout}ms'")
                if not status: raise PostgreSQLStatementRejected('Native checkpoint wait policy could not be established')
            if is_prepared_resolution:
                try:
                    prepared_transactions.verify_binding(
                        connection.conn,
                        payload.get('prepared_xact_binding') or compiled['maintenance']['expected_binding'],
                    )
                except PostgreSQLNativeAdminError as err:
                    raise PostgreSQLStatementRejected(str(err)) from None
            file_export_dispatched = compiled.get('server_file_operation') == 'export'
            returns_rows = (compiled['read_only'] or
                            compiled.get('returns_rows'))
            try:
                # The inherited connection puts the SQLSTATE in the formatted
                # message; a clean rejection reports it.
                if is_checkpoint:
                    checkpoint_dispatched = True
                    with NativeCursor(connection.conn) as checkpoint_cursor:
                        checkpoint_cursor.execute(statement)
                        tag = checkpoint_cursor.statusmessage
                    status, result = tag == 'CHECKPOINT', {'command_tag': tag}
                else:
                    if is_prepared_resolution:
                        prepared_dispatched = True
                    status, result = (
                        connection.execute_dict(statement, formatted_exception_msg=True)
                        if returns_rows else
                        connection.execute_void(statement, formatted_exception_msg=True))
            except Exception as exc:
                # A driver that raises on a server error (the harness does)
                # reports the same clean rejection as one that returns it.
                if (getattr(exc, 'diag', None) is None and
                        not getattr(exc, 'sqlstate', None)):
                    raise
                raise _rejection(exc) from None
            if not status:
                # Rejected before any commit: the private attachment rolls back
                # on release, so nothing changed and the outcome is known.
                raise _rejection(result if isinstance(result, str) else '')
            if compiled.get('server_file_operation'):
                rows = result.get('rows', [])
                if (len(rows) != 1 or
                        compiled['server_file_operation'] == 'export' and rows[0].get('native_result') != 1 or
                        compiled['server_file_operation'] == 'import' and
                        (type(rows[0].get('oid')) is not int or not 1 <= rows[0]['oid'] <= 2**32-1)):
                    raise PostgreSQLProviderError('Native PostgreSQL server-file acknowledgement is unavailable')
            if compiled.get('reload_conf'):
                reload_ok, reload_res = connection.execute_dict('SELECT pg_catalog.pg_reload_conf() AS reloaded')
                if not reload_ok:
                    raise PostgreSQLProviderError('PostgreSQL configuration reload failed after ALTER SYSTEM')
                reload_rows = reload_res.get('rows', [])
            if compiled.get('post_statement'):
                status, result = connection.execute_dict(compiled['post_statement'])
                if (not status or len(result.get('rows', [])) != 1 or
                        result['rows'][0].get('observed_sha256') != compiled['expected_sha256']):
                    raise PostgreSQLProviderError('PostgreSQL large-object write verification failed before commit')
            if compiled.get('observation_statement'):
                observed, observation = connection.execute_dict(compiled['observation_statement'])
                if observed:
                    observation = _decode_json_columns(observation)
                if not observed:
                    raise PostgreSQLProviderError('Native administrative readback failed before commit')
            if autocommit:
                # The server committed the statement when it returned; there is no COMMIT to confirm.
                status = True
            else:
                committing = True
                status, command = native_control(connection.conn, 'COMMIT')
                if not status or command != 'COMMIT':
                    raise PostgreSQLProviderError('Administrative commit was not confirmed')
            response = {
                'provider_owned': True, 'native_outcome': 'observed',
                'transaction_outcome': 'committed', 'independent_attachment': True,
                'result': copy.deepcopy(result), 'automatic_retry_performed': False,
                'common_finality_inference': False,
            }
            if is_checkpoint:
                response['transaction_outcome'] = 'not_applicable'
                response['checkpoint_receipt'] = {'native_command_tag':result['command_tag'],
                    'native_peer_identity':copy.deepcopy(payload['checkpoint_peer_identity']),
                    'sql_transaction_applies':False,'rollback_undoes_checkpoint':False,
                    'completion':'native_command_returned','automatic_replay':False,
                    'wait_timeout_ms':compiled['maintenance']['wait_timeout_ms'],
                    'physical_durability_independently_observed':False}
            if reload_rows is not None:
                response['configuration_reload'] = copy.deepcopy(reload_rows)
            if observation is not None:
                response['native_observation'] = copy.deepcopy(observation)
            if compiled.get('maintenance'):
                response['maintenance_receipt'] = dict(
                    compiled['maintenance'], statement=statement, executed=True,
                    transaction_mode='autocommit' if autocommit else 'transaction')
            if compiled.get('server_file_operation'):
                response['file_effects'] = {'host':'database-server','operation':compiled['server_file_operation'],
                    'native_function_acknowledged':True,'independent_file_verification':False,
                    'filesystem_write_rolled_back_by_sql':False}
        except Exception as error:
            if prepared_dispatched and not isinstance(error, PostgreSQLStatementRejected):
                state.uncertain = True
                raise PostgreSQLProviderError('Prepared 2PC resolution outcome is unknown; inspect pg_prepared_xacts before taking further action and do not replay.') from None
            if checkpoint_dispatched and not (isinstance(error, PostgreSQLStatementRejected) and error.sqlstate in {'42501','25001'}):
                state.uncertain = True
                raise PostgreSQLProviderError('Native CHECKPOINT outcome is unknown; cancellation or lost acknowledgement does not undo server checkpoint work. Inspect the server before a new explicit decision; do not replay.') from None
            if committing:
                state.uncertain = True
                raise PostgreSQLProviderError(
                    'PostgreSQL administrative commit outcome is unknown; do not replay' +
                    ('. Database-server file output may already exist and is not undone by SQL rollback'
                     if file_export_dispatched else '')) from None
            if file_export_dispatched:
                raise PostgreSQLProviderError('PostgreSQL server-file export outcome is unconfirmed; SQL rollback does not undo file output. Inspect the destination before retrying') from None
            raise
        finally:
            try:
                closed = self.close_session(session)
                if is_checkpoint and response is not None:
                    response['checkpoint_receipt']['connection_release'] = copy.deepcopy(closed['provider_payload'])
            except Exception:
                if is_checkpoint and response is not None:
                    response['checkpoint_receipt']['connection_release'] = {'connection_released':False,'cleanup_outcome':'unknown'}
                if response is None:
                    if file_export_dispatched:
                        raise PostgreSQLProviderError('PostgreSQL server-file export outcome and connection release remain unconfirmed; SQL rollback does not undo file output. Inspect the destination before retrying') from None
                    raise PostgreSQLProviderError('Administrative connection release remains unconfirmed') from None
                response.update(release_status='unconfirmed',
                                release_pending_session_id=session['session_id'])
            else:
                if response is not None:
                    response['release_status'] = 'confirmed'
        return response

    def is_native_administrator(self, request):
        """Whether the connected account is a PostgreSQL superuser, on the reader's own session
        (Decision 22: such an account may read a logged refusal reason). Anything unclear is no."""
        try:
            route = _mapping(request).get('_provider_route') or {}
            connection = self._driver.connection_manager(_required_int(route, 'server_id')).connection()
            if not connection.connected():
                return False
            status, result = connection.execute_dict(
                'SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = session_user')
            rows = result.get('rows', []) if status and isinstance(result, Mapping) else []
            return bool(rows) and rows[0].get('rolsuper') is True
        except Exception:
            return False

    def visual_admin_descriptor(self):
        """Describe PostgreSQL objects for the common administration UI."""
        descriptor = self._visual_admin.descriptor()
        descriptor['administration_surface'] = {
            'surface_id': 'pgadmin.preserved-postgresql-administration',
            'workflow': 'legacy_preserved',
            'object_dialogs': True,
            'editable_grid': True,
            'maintenance_tools': True,
            'provider_owned': True,
            'common_provider_reimplementation_required': False,
        }
        descriptor['concept_declarations'] = copy.deepcopy(
            POSTGRESQL_CONCEPT_DECLARATIONS
        )
        return enrich_engine_experience(descriptor)

    def validate_visual_admin(self, request):
        return self._visual_admin.validate(request)

    def plan_visual_admin(self, request):
        from pgadmin.cdeadmin.visual_admin import VisualAdminValidationError
        try:
            return self._visual_admin.plan(request)
        except PostgreSQLProviderError as exc:
            msg = str(exc)
            # Whatever raised it, say why in the registered vocabulary (Decision 22): an explicit or known
            # code, a fixed message shown as it stands, or the rule a built message matches; else generic.
            from .refusal_codes import describe
            reason = describe(msg, getattr(exc, 'refusal_code', None), getattr(exc, 'refusal_field', None))
            field_id = reason.field_id
            code = reason.code or 'native_review_refused'
            for delegated in ('columns', 'primary_key', 'foreign_key', 'check_constraint', 'unique_constraint', 'exclude_constraint'):
                if msg.startswith(delegated + ':'):
                    field_id = delegated
                    code = 'delegated_to_child_node'
                    break
            entry = {'field_id': field_id, 'code': code}
            if reason.explanation:
                entry['explanation'] = reason.explanation
            raise VisualAdminValidationError(msg, [entry]) from None

    def apply_visual_admin(self, request):
        return self._visual_admin.apply(request)

    @staticmethod
    def semantic_model_descriptor():
        """Declare PostgreSQL semantic-query compilation explicitly."""
        return {
            'provider_id': PROVIDER_ID,
            'engine_id': 'postgresql',
            'model_family': 'relational',
            'execution_available': True,
            'language_profile': 'postgresql-sql',
            'compiler_kind': 'sql',
            'time_intelligence': {
                'operations': [
                    'as_of', 'range', 'period_to_date',
                    'period_comparison',
                ],
                'periods': [
                    'day', 'week', 'month', 'quarter', 'year',
                    'fiscal_quarter', 'fiscal_year',
                ],
            },
            'analytical_windows': {'operations': [
                'running_sum', 'moving_sum', 'moving_average', 'lag',
                'delta', 'percent_change', 'rank', 'dense_rank',
            ]},
            'materialization': 'provider_planned',
            'reason': None,
        }

    @staticmethod
    def compile_semantic_query(model, query):
        """Compile through the PostgreSQL provider-owned dialect choice."""
        from pgadmin.cdeadmin.semantic_models.compiler import compile_sql
        return compile_sql(model, query, {
            'language_profile': 'postgresql-sql',
            'quote_open': '"', 'quote_close': '"',
            'supports_rollup': True, 'limit_style': 'limit',
            'true_literal': 'TRUE', 'false_literal': 'FALSE',
            'time_operations': (
                'as_of', 'range', 'period_to_date', 'period_comparison',
            ),
            'window_operations': (
                'running_sum', 'moving_sum', 'moving_average', 'lag',
                'delta', 'percent_change', 'rank', 'dense_rank',
            ),
            'contract_complete': True,
        })

    def describe_semantics(self, request):
        """Implement semantic discovery without replacing PostgreSQL UI."""
        _mapping(request)
        return {
            'identity': self._identity(),
            'endpoint_id': self.context.endpoint_id,
            'resource_id': 'postgresql:semantic-model-descriptor',
            'identity_kind': 'provider-native-id',
            'resource_kind': 'semantic-model-descriptor',
            'model_family': 'relational',
            'display_name': 'PostgreSQL semantic model support',
            'parent_resource_id': None,
            'display_path': ['PostgreSQL', 'Semantic models'],
            'authority_path': ['postgresql', 'semantic-model-descriptor'],
            'is_virtual': True, 'generation': PROFILE_VERSION,
            'capability_ids': ['postgresql.semantic-query.execute'],
            'extensions': {
                'postgresql': self.semantic_model_descriptor(),
            },
        }

    def execute_analysis(self, request):
        """Compile and execute a semantic request through PostgreSQL."""
        payload = _mapping(request)
        compiled = self.compile_semantic_query(
            payload.get('semantic_model'), payload.get('semantic_query')
        )
        payload['source'] = compiled['source']
        payload['parameters'] = compiled.get('parameters', {})
        return self.execute(payload)

    def _identity(self) -> dict[str, str]:
        return {
            'contract_version': '1.0.0',
            'provider_id': PROVIDER_ID,
            'provider_version': PROVIDER_VERSION,
            'profile_id': PROFILE_ID,
            'profile_version': PROFILE_VERSION,
            'evidence_reference': EVIDENCE_REFERENCE,
        }

    def _diagnostic(
        self, code: str, message: str, severity: str = 'info',
        retryable: bool = False, details: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            'identity': self._identity(),
            'diagnostic_id': str(uuid.uuid4()),
            'severity': severity,
            'code': code,
            'message': message,
            'retryable': retryable,
            'details': dict(details or {}),
            'extensions': {'postgresql': {'provider_owned': True}},
        }

    def get_legacy_driver(self, driver_type):
        if driver_type != LEGACY_DRIVER_TYPE:
            raise PostgreSQLProviderError(
                'PostgreSQL provider only preserves the psycopg3 driver'
            )
        return self._driver

    @staticmethod
    def _inspect_catalog_resource(binding, resource):
        return binding.instance.inspect_resource(resource)

    @staticmethod
    def _invoke_catalog_inspector(binding, resource, _payload):
        return binding.instance.inspect_resource(resource)

    @classmethod
    def resource_contributions(cls):
        """Describe PostgreSQL explorer behavior without common branching."""
        resource_kinds = (frozenset(POSTGRESQL_ADMIN_OPERATIONS)
                          | CATALOG_KINDS | CAPTURE_RESOURCE_KINDS
                          | {'column'})
        return {
            'inspectors': (
                ResourceInspectorContribution(
                    'postgresql.catalog.inspector',
                    resource_kinds,
                    cls._inspect_catalog_resource,
                ),
            ),
            'commands': (
                ResourceCommandContribution(
                    'postgresql.catalog.inspect',
                    'Inspect properties',
                    'postgresql.catalog.read',
                    resource_kinds,
                    mutation_class='read',
                    required_permission='data_read',
                    invoke=cls._invoke_catalog_inspector,
                ),
            ),
        }

    @staticmethod
    def _studio_open_session(binding, request):
        return binding.instance.open_session(request)

    @staticmethod
    def _studio_describe_transaction(binding, request):
        return binding.instance.describe_transaction(request)

    @staticmethod
    def _studio_control_transaction(binding, request):
        return binding.instance.control_transaction(request)

    @staticmethod
    def _studio_close_session(binding, request):
        return binding.instance.close_session(request)

    @staticmethod
    def _studio_execute(binding, request):
        return binding.instance.execute(request)

    @staticmethod
    def _studio_poll(binding, request):
        result = binding.instance.describe_result(request)
        operation = binding.instance.get_operation(request)
        return operation, result

    @staticmethod
    def _studio_cancel(binding, request):
        return binding.instance.cancel(request)

    @staticmethod
    def _studio_complete(binding, request):
        provider = binding.instance
        with provider._state_lock:
            state = provider._require_idle_session(request.get('session_id'))
            with state.lock:
                completions = provider.complete(request)
                context = provider._editor_context(state, request.get('full_source', ''))
        return {'completions': dict(list(completions.items())[:1000]), 'editor_context': {
            'context': context, 'truncated': len(completions) > 1000,
            'coverage': 'Authorized PostgreSQL session completion', 'completion_count': len(completions)}}

    @classmethod
    def data_studio_contributions(cls):
        """Expose the preserved PostgreSQL Query Tool through common ports."""
        profiles = frozenset({'postgresql-sql'})
        return {
            'languages': (
                LanguageContribution(
                    'postgresql-sql',
                    'PostgreSQL SQL',
                    'text/x-pgsql',
                    frozenset({'relational'}),
                    parameter_shape='object-or-array',
                    dialect_contract_id='postgresql.shared-explain.18.3.v1',
                    dialect_evidence=(
                        'postgresql-18.3-explain-sgml-43bc7ee2b009',
                        'shared-editor-native-plan-estimate-analyze-bindings',
                    ),
                    query_plan_templates=(
                        ('PostgreSQL estimated plan',
                         'EXPLAIN (FORMAT JSON) {source}'),
                        ('Explain Analyze (executes statement)',
                         'EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {source}'),
                    ),
                ),
            ),
            'completions': (
                CompletionContribution(
                    'postgresql.query-tool.completion',
                    profiles,
                    cls._studio_complete,
                ),
            ),
            'sessions': (
                SessionContribution(
                    'postgresql.query-tool.session',
                    profiles,
                    cls._studio_open_session,
                    cls._studio_describe_transaction,
                    frozenset({'commit', 'rollback',
                               'autocommit_on', 'autocommit_off', 'prepare'}),
                    cls._studio_control_transaction,
                    cls._studio_close_session,
                ),
            ),
            'executions': (
                ExecutionContribution(
                    'postgresql.query-tool.execution',
                    profiles,
                    cls._studio_execute,
                    cls._studio_poll,
                    cls._studio_cancel,
                ),
            ),
        }

    @staticmethod
    def _describe_tabular_result(_binding, result):
        extensions = result.get('extensions', {}).get('postgresql', {})
        rows = extensions.get('rows')
        if rows is None:
            rows = []
        if not isinstance(rows, list):
            raise PostgreSQLProviderError(
                'PostgreSQL tabular result rows must be an array'
            )
        return {
            'descriptor_version': '1.0.0',
            'capability_id': TABULAR_RENDER_CAPABILITY,
            'records': copy.deepcopy(rows),
            'limits': {
                'max_records': 10000,
                'max_page_size': 500,
                'max_record_bytes': 256 * 1024,
                'max_descriptor_bytes': 4 * 1024 * 1024,
            },
            'sampling': {'mode': 'head', 'limit': min(
                max(len(rows), 1), 10000
            )},
            'export_policy': {
                'enabled': True,
                'formats': ['csv', 'json', 'xlsx', 'svg', 'pdf', 'ddn'],
                'max_records': 10000,
                'max_bytes': 8 * 1024 * 1024,
                'redact_keys': [],
            },
            'worker_policy': {
                'required': False,
                'timeout_seconds': 2.0,
            },
            'renderer_id': 'cdeadmin.result.tabular.legacy-grid',
            'component_reference': 'SchemaView/DataGridView',
        }

    @classmethod
    def result_contributions(cls):
        """Normalize PostgreSQL rows without copying the production grid."""
        return {
            'adapters': (
                ResultAdapterContribution(
                    'postgresql.result.tabular.adapter',
                    frozenset({'tabular'}),
                    TABULAR_RENDER_CAPABILITY,
                    cls._describe_tabular_result,
                ),
            ),
        }

    def query_tool_connection_manager(self, server_id, legacy_manager):
        """Return the provider-owned manager for the preserved Query Tool."""
        # get_driver() has already resolved this provider and obtained the
        # manager. Do not repeat the lookup: the legacy call owns exception
        # timing and some manager registries expose stateful retrieval.
        if not isinstance(server_id, int):
            raise PostgreSQLProviderError(
                'PostgreSQL server identity must be an integer'
            )
        return legacy_manager

    @staticmethod
    def query_tool_execute_async(connection, source, server_cursor=False):
        """Preserve psycopg3 asynchronous Query Tool execution."""
        return connection.execute_async(
            source, server_cursor=server_cursor
        )

    @staticmethod
    def query_tool_poll(connection, **kwargs):
        """Preserve psycopg3 Query Tool result polling."""
        return connection.poll(**kwargs)

    @staticmethod
    def query_tool_fetch(connection, *args, **kwargs):
        """Preserve psycopg3 Query Tool result-window fetching."""
        return connection.async_fetchmany_2darray(*args, **kwargs)

    def validate_endpoint(self, request):
        payload = _mapping(request)
        try:
            route = payload.get('route', {})
            _required_int(route, 'server_id')
        except PostgreSQLProviderError as exc:
            return self._diagnostic(
                'CDE_PG_ENDPOINT_INVALID', str(exc), severity='error'
            )
        return self._diagnostic(
            'CDE_PG_ENDPOINT_VALID',
            'PostgreSQL endpoint is structurally valid',
        )

    def discover_endpoint(self, request):
        payload = copy.deepcopy(_mapping(request))
        route = payload.get('route', {})
        server_id = _required_int(route, 'server_id')
        manager = self._driver.connection_manager(server_id)
        if manager is None:
            raise PostgreSQLProviderError('PostgreSQL server is unavailable')
        native_version = manager.version
        # The preserved driver exposes libpq's server_version integer;
        # template selection must retain that integer, but profile identity
        # uses PostgreSQL's public major.minor release notation.
        runtime_version = public_version(native_version)
        driver_version = str(self._driver.version())
        # Owner decision 2026-11-08: admit the versions the PostgreSQL
        # project supports (support_policy), not only the tested profile.
        refusal = admission_error(native_version)
        if refusal is not None:
            raise PostgreSQLProviderError(refusal)
        if driver_version not in APPROVED_DRIVER_VERSIONS:
            raise PostgreSQLProviderError(
                'psycopg runtime is outside the approved exact versions'
            )
        payload['identity'] = self._identity()
        payload['verified_runtime'] = {
            'engine': 'PostgreSQL',
            'server_version': runtime_version,
            # The endpoint service records engine_id/version (survey B6,
            # 2026-11-10); both spellings are carried.
            'engine_id': 'postgresql',
            'version': runtime_version,
            'driver': LEGACY_DRIVER_TYPE,
            'driver_version': driver_version,
            'verification_state': 'verified',
        }
        return payload

    def list_resources(self, request):
        self.permissions.require('data_read', 'resource')
        payload = _mapping(request)
        extension = _extension(payload)
        route = payload.get('route') or {}
        if payload.get('resource_kind') == 'server' and route.get('database_id') is not None:
            return self._captured_resources(payload, route)
        catalog_kind = extension.get('child_kind')
        if (payload.get('resource_kind') == 'server' and
                catalog_kind == 'database' and
                extension.get('database_id') is None):
            # Server scope: the inherited tree's databases, roles and
            # tablespaces (M3, 2026-11-11).
            return [
                self._resource(payload, extension, kind, row)
                for kind in SERVER_SCOPE_KINDS
                for row in self._catalog.read(kind, extension)
            ]
        rows = self._catalog.read(catalog_kind, extension)
        return [
            self._resource(payload, extension, catalog_kind, row)
            for row in rows
        ]

    def inspect_resource(self, request):
        self.permissions.require('data_read', 'resource')
        payload = _mapping(request)
        extension = _extension(payload)
        if extension.get('capture_identity'):
            # M3 performance (2026-11-11): the explorer hands inspect the
            # listed resource itself, so re-capturing the whole database to
            # find it again was waste on every click. One catalog row
            # confirms the object still exists; the inherited views then
            # add their panels to the listed resource.
            route = {key: extension[key] for key in ('server_id', 'database_id')}
            native = extension.get('native') or {}
            if not self._native_object_exists(route, native,
                                              extension.get('attnum')):
                raise PostgreSQLProviderError('Selected native catalog object no longer exists')
            resource = copy.deepcopy(payload)
            resource.pop('route', None)
            return self._with_inherited_inspection(resource)
        catalog_kind = extension.get('catalog_kind')
        object_id = _required_int(extension, 'object_id')
        rows = self._catalog.read(catalog_kind, extension, object_id)
        if len(rows) != 1:
            raise PostgreSQLProviderError(
                'PostgreSQL resource identity did not resolve exactly once'
            )
        # The payload is the resource itself; _resource builds from its
        # parent, so the identity (authority and display paths) must be
        # rebuilt from the resource's own, not appended to them.
        parent = {
            'resource_id': payload.get('parent_resource_id'),
            'authority_path': list(payload.get('authority_path', []))[:-2],
            'display_path': (list(payload.get('display_path', []))[:-1]
                             if catalog_kind not in SERVER_LEVEL_KINDS
                             else []),
            'generation': payload.get('generation'),
        }
        return self._with_inherited_inspection(
            self._resource(parent, extension, catalog_kind, rows[0]))

    def _with_inherited_inspection(self, resource):
        """Add the inherited panels' SQL and dependencies to one resource.

        M3 (owner direction 2026-11-08): the provider node shows what the
        inherited tree showed, produced by the inherited views through the
        identity chain. Runs only inside a request, where those views have
        the session and the default connection; otherwise, and on any
        failure, the resource is returned unchanged except for a state.
        """
        from flask import has_request_context
        extension = resource['extensions']['postgresql']
        native = extension.get('native')
        chain = extension.get('legacy_route')
        if not isinstance(native, dict) or not isinstance(chain, dict):
            return resource
        if not has_request_context():
            native['inherited_inspection'] = {
                'states': {'all': 'unavailable: outside a request'}}
            return resource
        from .legacy_views import inherited_inspection

        def connection_for(database_id):
            manager = self._driver.connection_manager(chain['sid'])
            return (manager.connection(did=database_id)
                    if database_id is not None else manager.connection())
        inspected = inherited_inspection(chain, connection_for)
        if 'ddl' in inspected:
            native['ddl'] = inspected['ddl']
        if 'statistics' in inspected:
            native['statistics'] = inspected['statistics']
        if 'dependencies' in inspected:
            # The captured pg_depend rows stay available under their own key.
            if 'dependencies' in native:
                native['dependency_rows'] = native['dependencies']
            native['dependencies'] = inspected['dependencies']
            native['dependents'] = inspected['dependents']
        native['inherited_inspection'] = {'states': inspected['states']}
        self._populate_aclexplode_privileges(resource, connection_for)
        if resource.get('resource_kind') == 'sequence':
            try:
                conn = connection_for(chain.get('did'))
                seq_schema = native.get('schema')
                seq_name = native.get('name') or (native.get('catalog_row') or {}).get('relname')
                if conn and conn.connected() and seq_schema and seq_name:
                    status, rows = conn.execute_dict(
                        'SELECT last_value FROM pg_catalog.pg_sequences '
                        'WHERE schemaname = %(s)s AND sequencename = %(n)s',
                        {'s': seq_schema, 'n': seq_name},
                    )
                    if status and isinstance(rows, dict) and rows.get('rows'):
                        lv = rows['rows'][0].get('last_value')
                        if lv is not None:
                            from .sequences import _wire as _sequence_wire
                            native.setdefault('sequence_facts', {})['current_value'] = _sequence_wire(int(lv))
            except Exception:
                pass
        return resource

    @staticmethod
    def _populate_aclexplode_privileges(resource, connection_for):
        """Populate native['privileges'] via pg_catalog.aclexplode on live inspection."""
        extension = (resource.get('extensions') or {}).get('postgresql') or {}
        native = extension.get('native')
        if not isinstance(native, dict):
            return
        kind = resource.get('resource_kind')
        oid = native.get('oid') if native.get('oid') is not None else extension.get('object_id')
        if isinstance(oid, str) and oid.isdigit():
            oid = int(oid)
        if not isinstance(oid, int) or oid <= 0:
            return
        spec_map = {
            'table': ('pg_class', 'relacl', True),
            'partitioned-table': ('pg_class', 'relacl', True),
            'foreign-table': ('pg_class', 'relacl', True),
            'view': ('pg_class', 'relacl', True),
            'materialized-view': ('pg_class', 'relacl', True),
            'sequence': ('pg_class', 'relacl', True),
            'function': ('pg_proc', 'proacl', True),
            'procedure': ('pg_proc', 'proacl', True),
            'schema': ('pg_namespace', 'nspacl', True),
            'type': ('pg_type', 'typacl', True),
            'domain': ('pg_type', 'typacl', True),
            'database': ('pg_database', 'datacl', False),
        }
        spec = spec_map.get(kind)
        if spec is None:
            return
        catalog_table, acl_col, uses_db = spec
        did = extension.get('database_id') if uses_db else None
        try:
            conn = connection_for(did)
            if not conn or not conn.connected():
                return
            sql = (
                "SELECT pg_catalog.pg_get_userbyid(a.grantor) AS grantor, "
                "CASE WHEN a.grantee = 0 THEN 'PUBLIC' "
                "ELSE pg_catalog.pg_get_userbyid(a.grantee) END AS grantee, "
                "CASE WHEN a.grantee = 0 THEN 'special' "
                "WHEN EXISTS(SELECT 1 FROM pg_catalog.pg_roles r "
                "WHERE r.oid = a.grantee AND r.rolcanlogin) THEN 'user' "
                "ELSE 'role' END AS grantee_kind, "
                "a.privilege_type AS privilege, "
                "a.is_grantable AS grant_option "
                f"FROM pg_catalog.{catalog_table} c, "
                f"LATERAL pg_catalog.aclexplode(c.{acl_col}) a "
                "WHERE c.oid = %s "
                "ORDER BY 2, 4"
            )
            status, res = conn.execute_dict(sql, [oid])
            if status and isinstance(res, Mapping):
                native['privileges'] = [
                    {
                        'grantee': str(r.get('grantee') or 'PUBLIC'),
                        'grantee_kind': str(r.get('grantee_kind') or 'role'),
                        'grantor': str(r.get('grantor') or ''),
                        'privilege': str(r.get('privilege') or '').upper(),
                        'grant_option': bool(r.get('grant_option', False)),
                    }
                    for r in res.get('rows', [])
                    if isinstance(r, Mapping) and r.get('privilege')
                ]
        except Exception:
            pass

    def _native_object_exists(self, route, native, attnum=None):
        """Confirm one captured object on a private attachment."""
        from .catalog_capture import existence_query
        try:
            query = existence_query(native.get('catalog'), native.get('oid'),
                                    attnum)
        except ValueError as exc:
            raise PostgreSQLProviderError(str(exc)) from None
        opened = self.open_session({'route': route})
        try:
            state = self._sessions[opened['session_id']]
            with state.lock:
                self._ensure_native_connection(state)
                status, result = state.connection.execute_dict(query)
        finally:
            self.close_session(opened)
        if not status:
            raise PostgreSQLProviderError(
                'PostgreSQL catalog lookup failed')
        return len((result or {}).get('rows', [])) == 1

    @staticmethod
    def _show_system_objects():
        """The inherited tree's "Show system objects" preference (M3,
        2026-11-11): the provider tree follows the same user choice. False
        outside a user session or when the preference is unavailable."""
        try:
            from pgadmin.utils.preferences import Preferences
            preference = Preferences.module('browser', create=False)
            return bool(preference.preference('show_system_objects').get())
        except Exception:
            return False

    def _captured_resources(self, parent, route, include_system=None):
        if include_system is None:
            include_system = self._show_system_objects()
        capture = self.capture_catalog(route, include_system=include_system)
        # Legacy identity chain (parity matrix blocker 5): the schema OIDs
        # come from the captured namespaces, so the chain costs no query.
        schemas = schema_oids(capture['resources'])
        backed = constraint_indexes(capture['resources'])
        wrappers = foreign_server_wrappers(capture['resources'])
        wrapper_names = {int(r['native']['oid']): r['display_name']
                         for r in capture['resources']
                         if (r.get('native') or {}).get('catalog')
                         == 'pg_foreign_data_wrapper'}
        server_names = {int(r['native']['oid']): r['display_name']
                        for r in capture['resources']
                        if (r.get('native') or {}).get('catalog')
                        == 'pg_foreign_server'}
        relations = {int(r['native']['oid']): (r['native'].get('schema'),
                                              r['display_name'])
                     for r in capture['resources']
                     if (r.get('native') or {}).get('catalog') == 'pg_class'}
        # Domain constraints, composite attributes and OID lookup maps for the type editors.
        domain_constraints, attributes = {}, {}
        types_by_oid, collations_by_oid, opclasses_by_oid, procs_by_oid = {}, {}, {}, {}
        for r in capture['resources']:
            n = r.get('native') or {}
            cat = n.get('catalog')
            oid_val = n.get('oid')
            if cat == 'pg_constraint':
                owner = (n.get('catalog_row') or {}).get('contypid')
                if owner not in (None, '0', 0):
                    domain_constraints.setdefault(int(owner), []).append(
                        {'name': r['display_name'],
                         'definition': n.get('definition'),
                         'catalog_row': n.get('catalog_row')})
            elif cat == 'pg_class':
                attributes[int(oid_val)] = (
                    n.get('children') or {}).get('pg_attribute') or []
            elif cat == 'pg_type' and oid_val is not None:
                types_by_oid[int(oid_val)] = (
                    n.get('definition') or r['display_name'])
            elif cat == 'pg_collation' and oid_val is not None:
                collations_by_oid[int(oid_val)] = r['display_name']
            elif cat == 'pg_opclass' and oid_val is not None:
                opclasses_by_oid[int(oid_val)] = r['display_name']
            elif cat == 'pg_proc' and oid_val is not None:
                procs_by_oid[int(oid_val)] = r['display_name']
        # A partitioned table's partitions, from each child's pg_inherits
        # row, for the Partitions grid (owner direction 2026-11-11).
        partitions_of: dict[int, list] = {}
        for r in capture['resources']:
            n = r.get('native') or {}
            if n.get('catalog') != 'pg_class' or not (
                    n.get('catalog_row') or {}).get('relispartition'):
                continue
            for inherit in (n.get('children') or {}).get('pg_inherits') or []:
                parent_oid = inherit.get('inhparent')
                if isinstance(parent_oid, str) and parent_oid.isdigit():
                    parent_oid = int(parent_oid)
                if type(parent_oid) is int:
                    partitions_of.setdefault(parent_oid, []).append({
                        'oid': n.get('oid'), 'schema': n.get('schema'),
                        'name': r['display_name'],
                        'bound': (n.get('catalog_row') or {}).get(
                            'partition_bound_sql')})
        # Schema-scope VACUUM/ANALYZE name the schema's tables and
        # materialized views (M6): PostgreSQL has no schema form.
        schema_relations: dict[str, list[str]] = {}
        for r in capture['resources']:
            if r.get('resource_kind') in {'table', 'materialized-view'}:
                schema_relations.setdefault(
                    (r.get('native') or {}).get('schema'), []
                ).append(r['display_name'])
        # Array and relation row types stay out, as on the inherited tree.
        hidden_types = implicit_type_ids(capture['resources'], include_system)
        try:
            server_version = int(self._driver.connection_manager(route['server_id']).version)
        except Exception:
            server_version = 0
        result = []
        for item in capture['resources']:
            if item['resource_id'] in hidden_types:
                continue
            native = copy.deepcopy(item['native'])
            native['name'] = item['display_name']
            raw = native.get('catalog_row', {})
            if item['resource_kind'] in {'aggregate', 'function', 'procedure', 'window-function'}:
                # The argument types name an overloadable routine (grants, drops).
                native['identity_arguments'] = raw['identity_arguments']
                if 'argument_types' in raw:
                    native['argument_types'] = raw['argument_types']
            if item['resource_kind'] == 'operator':
                native.update(left_type=raw['left_type_identity'], right_type=raw['right_type_identity'])
            if item['resource_kind'] in {'operator-class', 'operator-family'}:
                native['index_method'] = raw['index_method_name']
            if item['resource_kind'] == 'transform':
                native.update(data_type=raw['data_type_identity'], language=raw['language_name'],
                              name=raw['data_type_identity'] + ' / ' + raw['language_name'])
            if item['resource_kind'] == 'sequence':
                # The alter dialog's initial values (M4, 2026-11-11).
                from .sequences import facts as sequence_facts, privileges as sequence_privileges
                native['sequence_facts'] = sequence_facts(native, relations, attributes)
                native['privileges'] = sequence_privileges(native)
            if item['resource_kind'] == 'extension':
                from .extensions import facts as extension_facts
                native['extension_facts'] = extension_facts(native)
            if item['resource_kind'] == 'policy':
                from .policies import facts as policy_facts
                native['policy_facts'] = policy_facts(native, relations)
            if item['resource_kind'] in {'table', 'partitioned-table'}:
                # The table editor's initial values and the partition side
                # (parent, bound) for the detach operation (M7).
                from .partitions import partition_facts
                from .tables import facts as table_facts, privileges as table_privileges
                native['partitions'] = partitions_of.get(
                    int(native['oid']) if str(native.get('oid')).isdigit()
                    else native.get('oid'), [])
                native['table_facts'] = table_facts(native)
                native['privileges'] = table_privileges(native)
                native['partition_facts'] = partition_facts(native, relations)
                # Not ``parent``: that is this listing's parent resource.
                owner_table = native['partition_facts'].get('parent') or {}
                if owner_table.get('name'):
                    native['parent_table'] = owner_table
            if item['resource_kind'] == 'foreign-table':
                from .foreign_tables import facts as foreign_table_facts
                from .tables import privileges as table_privileges
                native['table_facts'] = foreign_table_facts(
                    native, server_names)
                native['privileges'] = table_privileges(native)
                native['foreign_server'] = native['table_facts']['ftsrvname']
            if item['resource_kind'] == 'constraint':
                # The owning relation and the editor's initial values (M7).
                from .constraints import _oid as constraint_oid
                from .constraints import facts as constraint_facts
                owner = relations.get(constraint_oid(
                    (native.get('catalog_row') or {}).get('conrelid')))
                if owner:
                    native['table'] = owner[1]
                native['constraint_facts'] = constraint_facts(
                    native, relations)
            if item['resource_kind'] == 'domain':
                from .cluster import parse_acl_items
                from .types import domain_facts
                native['domain_facts'] = domain_facts(
                    native, domain_constraints, types_by_oid, collations_by_oid)
                native['privileges'] = parse_acl_items(raw.get('typacl'), {'U': 'USAGE'})
            if item['resource_kind'] == 'type':
                from .cluster import parse_acl_items
                from .types import type_facts
                native['type_facts'] = type_facts(
                    native, attributes, types_by_oid, collations_by_oid,
                    opclasses_by_oid, procs_by_oid)
                native['privileges'] = parse_acl_items(raw.get('typacl'), {'U': 'USAGE'})
            if item['resource_kind'] in {'view', 'materialized-view'}:
                from .views import facts as view_facts, privileges as view_privileges
                native['view_facts'] = view_facts(native)
                native['privileges'] = view_privileges(native)
            if item['resource_kind'] in {'function', 'procedure'}:
                from .routines import facts as routine_facts, privileges as routine_privileges
                native['routine_facts'] = routine_facts(native)
                native['privileges'] = routine_privileges(native)
            if item['resource_kind'] == 'index':
                from .indexes import facts as index_facts
                native['index_facts'] = index_facts(native)
            if item['resource_kind'].startswith('text-search-'):
                from .text_search import facts as text_search_facts
                native['text_search_facts'] = text_search_facts(
                    item['resource_kind'], native)
            if item['resource_kind'] == 'publication':
                from .replication import publication_facts
                native['publication_facts'] = publication_facts(
                    native, relations, attributes,
                    {oid: name for name, oid in schemas.items()})
            if item['resource_kind'] == 'subscription':
                from .replication import subscription_facts
                native['subscription_facts'] = subscription_facts(native)
            if item['resource_kind'] in {'foreign-data-wrapper',
                                         'foreign-server', 'user-mapping'}:
                from .foreign_objects import FACTS as foreign_facts
                key, reader = foreign_facts[item['resource_kind']]
                native[key] = (reader(native, wrapper_names)
                               if item['resource_kind'] == 'foreign-server'
                               else reader(native))
            if item['resource_kind'] in {'cast', 'collation', 'language'}:
                from .catalog_objects import FACTS as catalog_facts
                key, reader = catalog_facts[item['resource_kind']]
                native[key] = reader(native)
            if item['resource_kind'] in {'trigger', 'rule', 'event-trigger'}:
                from .triggers import (
                    event_trigger_facts, rule_facts, trigger_facts)
                reader, key = {
                    'trigger': (trigger_facts, 'trigger_facts'),
                    'rule': (rule_facts, 'rule_facts'),
                    'event-trigger': (event_trigger_facts,
                                      'event_trigger_facts'),
                }[item['resource_kind']]
                native[key] = reader(native)
            if item['resource_kind'] == 'schema':
                from .schemas import facts as schema_facts, privileges as schema_privileges
                native['schema_facts'] = schema_facts(native)
                native['privileges'] = schema_privileges(native)
                native['relations'] = schema_relations.get(
                    item['display_name'], [])
            if item['resource_kind'] == 'database':
                from .cluster import parse_acl_items
                from .databases import PRIVILEGE_CODES as DATABASE_PRIV_CODES
                native['privileges'] = parse_acl_items(raw.get('datacl'), DATABASE_PRIV_CODES)
            from .privileges import apply_default_acl
            apply_default_acl(item['resource_kind'], native, raw, server_version)
            _surface_facts(native)
            resource = {
                'identity': self._identity(), 'endpoint_id': self.context.endpoint_id,
                'resource_id': item['resource_id'], 'identity_kind': 'postgresql-catalog-oid',
                'resource_kind': {'policy': 'row-policy'}.get(
                    item['resource_kind'], item['resource_kind']),
                'model_family': 'relational',
                'display_name': item['display_name'], 'display_path': item['display_path'],
                'parent_resource_id': parent.get('resource_id'),
                'authority_path': list(parent.get('authority_path', [])) + [native['catalog'], str(native['oid'])],
                'is_virtual': False, 'generation': parent.get('generation', self.context.cache_namespace),
                'capability_ids': ['postgresql.catalog.read'],
                'extensions': {'postgresql': {
                    'server_id': route['server_id'], 'database_id': route['database_id'],
                    'catalog_kind': item['resource_kind'], 'object_id': native['oid'],
                    'capture_identity': True, 'native': normalize_resource_properties(native),
                    'legacy_route': legacy_route(
                        route['server_id'], route['database_id'],
                        item['resource_kind'], item['native'], schemas,
                        backed, wrappers)}}}
            result.append(resource)
            # M3 (2026-11-11): columns as children of relations, from the
            # pg_attribute facts capture already attaches; the inherited
            # column node is keyed by the relation OID and the attribute
            # number.
            if item['resource_kind'] in COLUMN_OWNER_KINDS:
                result.extend(self._column_resources(
                    resource, item, route, schemas))
        return result

    def _column_resources(self, relation, item, route, schemas):
        from .cluster import parse_acl_items
        native = item.get('native') or {}
        rows = (native.get('children') or {}).get('pg_attribute') or []
        chain = relation['extensions']['postgresql']['legacy_route']
        columns = []
        for row in rows:
            name = row.get('attname')
            attnum = row.get('attnum')
            if not isinstance(name, str) or not isinstance(attnum, int):
                continue
            column_native = normalize_resource_properties({
                'catalog': 'pg_attribute', 'oid': native.get('oid'),
                'attnum': attnum, 'name': name,
                'schema': native.get('schema'),
                # The owning relation, for the column editor (M7).
                'table': relation['display_name'],
                'data_type': row.get('formatted_type'),
                'not_null': row.get('attnotnull'),
                'comment': row.get('comment'),
                'default_expression': row.get('default_expression'),
                'generated_expression': row.get('generated_expression'),
                'navigator_parent_resource_id': relation['resource_id'],
                # Security labels of this column (owner direction
                # 2026-11-11): the relation's labels with its attnum.
                'security_labels': [
                    label for label in native.get('security_labels') or []
                    if label.get('objsubid') == attnum],
                # Column-level grants live in pg_attribute.attacl; NULL means none beyond the table's.
                'privileges': parse_acl_items(row.get('attacl')),
                'catalog_row': row})
            from .columns import facts as column_facts
            column_native['column_facts'] = column_facts(column_native)
            _surface_facts(column_native)
            columns.append({
                'identity': self._identity(),
                'endpoint_id': self.context.endpoint_id,
                'resource_id': f"{relation['resource_id']}:attnum:{attnum}",
                'identity_kind': 'postgresql-catalog-oid',
                'resource_kind': 'column', 'model_family': 'relational',
                'display_name': name,
                'display_path': list(relation['display_path']) + [name],
                # Captured resources are listed flat under the branch root;
                # the navigator nests them by navigator_parent_resource_id.
                'parent_resource_id': relation['parent_resource_id'],
                'authority_path': list(relation['authority_path']) + [
                    'pg_attribute', str(attnum)],
                'is_virtual': False, 'generation': relation['generation'],
                'capability_ids': ['postgresql.catalog.read'],
                'extensions': {'postgresql': {
                    'server_id': route['server_id'],
                    'database_id': route['database_id'],
                    'catalog_kind': 'column', 'object_id': native.get('oid'),
                    'attnum': attnum, 'capture_identity': True,
                    'native': column_native,
                    'legacy_route': {
                        'sid': route['server_id'],
                        'did': route['database_id'],
                        'scid': chain.get('scid'), 'tid': native.get('oid'),
                        'oid': attnum, 'node_type': 'column'}}}})
        return columns

    def _resource(self, parent, route, catalog_kind, row):
        id_field = {'database': 'did', 'replica-node': 'pid',
                    'pgagent-job': 'jobid'}.get(catalog_kind, 'oid')
        object_id = row.get(id_field)
        name = row.get('name')
        if object_id is None or not isinstance(name, str):
            raise PostgreSQLProviderError(
                'PostgreSQL catalog row lacks provider authority identity'
            )
        authority_path = list(parent.get('authority_path', []))
        authority_path.extend((catalog_kind, str(object_id)))
        display_path = list(parent.get('display_path', []))
        if catalog_kind in SERVER_LEVEL_KINDS:
            # Server-level objects: the navigator places a kind's members
            # one level below the branch, so their path is their own name
            # (the server root carries the server's).
            display_path = []
        display_path.append(name)
        resource_id = 'postgresql:' + '/'.join(authority_path)
        resource_route = {
            key: route[key]
            for key in ('server_id', 'database_id', 'schema_id')
            if key in route
        }
        legacy = None
        if catalog_kind == 'database' or catalog_kind in SERVER_LEVEL_KINDS:
            legacy = {'sid': route.get('server_id'),
                      'did': object_id if catalog_kind == 'database' else None,
                      'scid': None, 'tid': None, 'oid': object_id,
                      'node_type': {'replica-node': 'replica_nodes',
                                    'pgagent-job': 'pga_job'}.get(
                          catalog_kind, catalog_kind)}
        native = {
            **{key: row[key] for key in ('schema', 'name', 'index_method', 'data_type', 'language', 'left_type', 'right_type', 'identity_arguments', 'sql_identity', 'oid') if key in row},
            'catalog_metadata': dict(row),
        }
        if catalog_kind == 'database':
            # The alter dialog's initial values (M4, 2026-11-11).
            from .databases import facts as database_facts
            native['database_facts'] = database_facts(native)
        if catalog_kind == 'role':
            from .cluster import role_facts
            native['role_facts'] = role_facts(native)
        if catalog_kind == 'tablespace':
            from .cluster import tablespace_facts
            native['tablespace_facts'] = tablespace_facts(native)
        if catalog_kind in ('database', 'tablespace'):
            # The ACL the row carries as aclitem text, in the same rows every other object's grants use.
            from .cluster import parse_acl_items
            from .privileges import apply_default_acl
            column, codes = (('datacl', {'C': 'CREATE', 'T': 'TEMPORARY', 'c': 'CONNECT'}) if catalog_kind == 'database'
                             else ('spcacl', {'C': 'CREATE'}))
            if column in row:
                native['privileges'] = parse_acl_items(row.get(column), codes)
                apply_default_acl(catalog_kind, native, row, 0)
        if catalog_kind == 'server-status':
            native['status_facts'] = {key: value for key, value in row.items() if key not in ('oid', 'name')}
        if catalog_kind == 'pgagent-job':
            from .pgagent import facts as job_facts
            native['job_facts'] = job_facts(native)
        _surface_facts(native)
        resource_route.update({
            'catalog_kind': catalog_kind,
            'object_id': object_id,
            **({'legacy_route': legacy} if legacy else {}),
            'legacy_metadata': dict(row),
            'native': normalize_resource_properties(native),
        })
        return {
            'identity': self._identity(),
            'endpoint_id': self.context.endpoint_id,
            'resource_id': resource_id,
            'identity_kind': 'postgresql-oid',
            'resource_kind': catalog_kind,
            'model_family': 'relational',
            'display_name': name,
            'parent_resource_id': parent.get('resource_id'),
            'display_path': display_path,
            'authority_path': authority_path,
            'is_virtual': False,
            'generation': parent.get(
                'generation', self.context.cache_namespace
            ),
            'capability_ids': ['postgresql.catalog.read'],
            'extensions': {'postgresql': resource_route},
        }

    @_provider_serialized
    def open_session(self, request, *, _resolved_database=None):
        self.permissions.require('network')
        if self._closed:
            raise PostgreSQLProviderError('PostgreSQL provider is closed')
        payload = _mapping(request)
        route = payload.get('route', {})
        server_id = _required_int(route, 'server_id')
        database_id = route.get('database_id')
        if database_id is not None:
            database_id = _required_int(route, 'database_id')
            if not 1 <= database_id <= 4294967295:
                raise PostgreSQLProviderError('Selected database OID is invalid')
        principal = route.get('principal_reference', '')
        if principal.startswith('worker:'):
            owner_id = _required_int(route, 'owner_id')
            manager = self._driver.delegated_connection_manager(
                server_id, owner_id,
                route.get('source_kind', 'server'),
            )
        else:
            manager = self._driver.connection_manager(server_id)
        connection_id = str(uuid.uuid4())
        selected_database = {}
        if _resolved_database is not None:
            if not isinstance(_resolved_database, str) or not _resolved_database or '\x00' in _resolved_database or database_id is None:
                raise PostgreSQLProviderError('Exact resolved database name and OID are required')
            selected_database['database'] = _resolved_database
        elif principal.startswith('worker:') and database_id is not None:
            selected_database['database'] = self._resolve_delegated_database(route, database_id)
        connection = manager.connection(
            did=database_id, conn_id=connection_id, auto_reconnect=False,
            async_=False, **selected_database
        )
        session_id = str(uuid.uuid4())
        self._sessions[session_id] = _SessionState(
            server_id, database_id, connection_id, connection, manager
        )
        try:
            self._connect_delegated_route(connection, manager, route)
            self._sessions[session_id].attached = connection.connected()
            if selected_database:
                self._ensure_native_connection(self._sessions[session_id])
                status, result = connection.execute_dict(
                    'SELECT oid FROM pg_catalog.pg_database WHERE datname = current_database()')
                if (not status or len(result.get('rows', [])) != 1 or
                        result['rows'][0]['oid'] != database_id):
                    raise PostgreSQLProviderError('Selected database identity changed')
        except Exception:
            self._sessions[session_id].uncertain = True
            manager.release(conn_id=connection_id)
            self._sessions.pop(session_id, None)
            raise PostgreSQLProviderError(
                'PostgreSQL delegated session could not be opened') from None
        return {
            'identity': self._identity(),
            'session_id': session_id,
            'endpoint_id': self.context.endpoint_id,
            'route_id': str(route.get('route_id', 'legacy-pgadmin-server')),
            'principal_reference': str(
                route.get('principal_reference', 'pgadmin-session')
            ),
            'language_profile': 'postgresql-sql',
            'transaction_model': 'postgresql-native',
            'provider_state': {
                'server_id': server_id,
                'database_id': database_id,
                'connection_id': connection_id,
            },
            'occurrence_id': self.context.session_namespace,
            'limits': {},
            'extensions': {'postgresql': {'provider_owned': True}},
        }

    def capture_catalog(self, route, *, include_system=False):
        """Read native metadata on a private, transaction-bounded attachment."""
        from .catalog_capture import capture
        self.permissions.require('data_read', 'resource')
        opened = self.open_session({'route': route})
        try:
            state = self._sessions[opened['session_id']]
            with state.lock:
                self._ensure_native_connection(state)
                return capture(state.connection.conn, route.get('database_id'),
                               include_system=include_system)
        finally:
            self.close_session(opened)

    @_session_serialized
    def capture_session_catalog(self, request):
        self.permissions.require('data_read', 'resource')
        payload = _mapping(request)
        if payload.get('language_profile') != 'postgresql-sql' or type(payload.get('include_system', False)) is not bool:
            raise PostgreSQLProviderError('Invalid PostgreSQL session catalog selection')
        state = self._require_idle_session(payload.get('session_id'))
        self._ensure_native_connection(state)
        from .session_catalog import observe
        try:
            return observe(state, include_system=payload.get('include_system', False))
        except ValueError as error:
            raise PostgreSQLProviderError(str(error)) from None
        except Exception:
            if state.connection.conn.closed or state.connection.conn.broken:
                state.uncertain = True
            raise PostgreSQLProviderError('Session catalog capture failed; ' +
                ('cleanup is unconfirmed, close this session without replay' if state.uncertain else
                 'pending work and session settings were preserved')) from None

    def _resolve_delegated_database(self, route, database_id):
        # A fresh delegated manager has no interactive db_info cache. Resolve
        # through its own authenticated attachment, never a guessed DB name.
        bootstrap = self.open_session({'route': {
            key: value for key, value in route.items() if key != 'database_id'}})
        try:
            connection = self._sessions[bootstrap['session_id']].connection
            status, result = connection.execute_dict(
                'SELECT datname FROM pg_catalog.pg_database '
                'WHERE oid = %s AND datallowconn', (database_id,))
            rows = result.get('rows', []) if status else []
            if len(rows) != 1 or not isinstance(rows[0].get('datname'), str):
                raise PostgreSQLProviderError('Selected database is unavailable')
            return rows[0]['datname']
        finally:
            self.close_session(bootstrap)

    def _connect_delegated_route(self, connection, manager, route):
        """Connect a worker route without synthesizing an interactive user."""
        references = dict(route.get('credential_references', {}))
        primary = route.get('credential_reference_id')
        primary_kind = route.get('credential_kind', 'database_password')
        if primary is not None:
            references.setdefault(primary_kind, primary)
        if not references:
            return
        unsupported = set(references).difference({
            'database_password', 'tunnel_password',
        })
        if unsupported:
            raise PostgreSQLProviderError(
                'PostgreSQL delegated credential kind is unsupported'
            )
        principal = route.get('principal_reference')
        if not isinstance(principal, str) or not principal.startswith(
                'worker:'):
            raise PostgreSQLProviderError(
                'PostgreSQL delegated route principal is invalid'
            )
        values = {}
        with ExitStack() as stack:
            for kind, reference_id in references.items():
                lease = stack.enter_context(self.permissions.acquire_secret(
                    reference_id, principal, 'connect', kind
                ))
                values[kind] = lease.use(
                    lambda value: bytes(value).decode('utf-8')
                )
            status, error = connection.connect(
                user=manager.user,
                password=values.get('database_password'),
                tunnel_password=values.get('tunnel_password', ''),
            )
            values.clear()
        if not status:
            raise PostgreSQLProviderError(
                'PostgreSQL delegated connection failed'
            )

    @_session_serialized
    def read_visual_admin_rows(self, request):
        from .row_page import RowPage

        self.permissions.require('data_read', 'resource')
        state = self._require_idle_session(request.get('session_id'))
        self._ensure_native_connection(state)
        read_execution = request.get('_row_read_execution')
        native = state.connection.conn

        def native_scope():
            if read_execution is None:
                return nullcontext()
            return read_execution.cancellable_row_read(lambda: native.cancel_safe(timeout=5))
        target = _mapping(request.get('target_resource'))
        extension = _extension(target)
        if (target.get('endpoint_id') != self.context.endpoint_id
                or extension.get('server_id') != state.server_id
                or extension.get('database_id') != state.database_id):
            raise PostgreSQLProviderError('Relation and session database identities do not match')
        oid = _required_int(extension, 'object_id')
        limit = request.get('limit', 200)
        buffer_limit = request.get('buffer_limit', 1000)
        if type(limit) is not int or not 1 <= limit <= 500:
            raise PostgreSQLProviderError('Row page size must be between 1 and 500')
        if type(buffer_limit) is not int or not 1 <= buffer_limit <= 100000:
            raise PostgreSQLProviderError('Row buffer size must be between 1 and 100000')
        if request.get('continuation'):
            if (state.row_page is None or state.row_page.token != request['continuation']
                    or state.row_page.relation_oid != oid):
                raise PostgreSQLProviderError('Row continuation is unavailable')
        else:
            self._close_row_page(state)
            state.row_snapshot = None
            state.row_page = RowPage(
                state.connection.conn, oid, uuid.uuid4().hex, buffer_limit,
                allow_edit='data_write' in self.context.effective_permissions,
                native_scope=native_scope,
            )
            state.row_snapshot = state.row_page
        try:
            result = state.row_page.fetch(limit, native_scope=native_scope)
            if read_execution is not None:
                read_execution.check_stop()
        except Exception:
            state.row_snapshot = None
            self._close_row_page(state)
            raise
        if not result['continuation']:
            self._close_row_page(state)
        return result

    @_session_serialized
    def cancel_visual_admin_rows(self, request):
        state = self._require_idle_session(request.get('session_id'))
        if state.row_page is None or state.row_page.token != request.get('continuation'):
            raise PostgreSQLProviderError('Row continuation is unavailable')
        self._close_row_page(state)
        return {'cancelled': True}

    @staticmethod
    def _close_row_page(state):
        if state.row_page is not None:
            state.row_page.close()
            state.row_page = None

    @_session_serialized
    def mutate_surface_rows(self, request):
        from psycopg import sql

        self.permissions.require('data_write', 'resource')
        self.permissions.require('execute')
        state = self._require_idle_session(request.get('session_id'))
        self._ensure_native_connection(state)
        snapshot = state.row_snapshot
        extension = _extension(_mapping(request.get('target_resource')))
        if (snapshot is None or extension.get('object_id') != snapshot.relation_oid
                or extension.get('server_id') != state.server_id
                or extension.get('database_id') != state.database_id):
            raise PostgreSQLProviderError('PostgreSQL row identity has expired')
        changes = request.get('changes')
        if not isinstance(changes, list) or not 1 <= len(changes) <= 1000:
            raise PostgreSQLProviderError('Invalid PostgreSQL row batch')
        if any(not isinstance(item, dict) or set(item) != {'operation', 'draft'} for item in changes):
            raise PostgreSQLProviderError('Invalid PostgreSQL row operation')
        queries = [snapshot.mutation(item['operation'], item['draft']) for item in changes]
        native = state.connection.conn
        if request.get('preview') is True:
            return {'previews': [statement.as_string(native) for statement, _ in queries]}
        if request.get('preview') is not False:
            raise PostgreSQLProviderError('PostgreSQL row request requires a preview flag')
        self._close_row_page(state)
        already_active = state.connection.transaction_status() != 0
        applying = False
        try:
            with native.transaction():
                with native.cursor() as cursor:
                    cursor.execute(sql.SQL('LOCK TABLE {} IN ROW EXCLUSIVE MODE').format(snapshot.relation))
                    cursor.execute('SELECT pg_catalog.to_regclass(%s)::oid', (snapshot.relation.as_string(native),))
                    if cursor.fetchone()[0] != snapshot.relation_oid:
                        raise PostgreSQLProviderError('PostgreSQL relation identity changed')
                    for statement, bindings in queries:
                        cursor.execute(statement, bindings)
                        if cursor.rowcount != 1:
                            raise PostgreSQLProviderError('A PostgreSQL row changed or is no longer writable. Refresh before retrying.')
                applying = True
            if already_active:
                committed, status = native_control(native, 'COMMIT')
                if not committed or status != 'COMMIT':
                    raise PostgreSQLProviderError('PostgreSQL did not confirm the row batch commit')
        except Exception:
            if applying:
                state.uncertain = True
            raise
        state.row_snapshot = None
        return {'applied': len(queries)}

    def sql_builder_names(self):
        """How the SQL builder writes names: the keyword-aware quoting the
        Browse data route uses, so both write the same text."""
        from pgadmin.utils.driver.psycopg3 import Driver
        return lambda name: Driver.qtIdent(None, str(name))

    def sql_builder_dialect(self):
        from ...sdk import sql_dialects
        return dict(sql_dialects.POSTGRESQL)

    @property
    def profile(self):
        from .contracts import PROFILE
        return PROFILE

    def browse_source(self, request, catalog=()):
        """Browse data (owner direction 2026-11-06) for the provider tree
        (M6, 2026-11-11): editor text reading every column of one relation,
        built from the cached catalog; nothing runs here."""
        from pgadmin.cdeadmin.sdk.browse import BrowseUnavailable, native_of
        from ..browse_builders import postgresql as build
        self.permissions.require('data_read')
        payload = dict(request) if isinstance(request, Mapping) else {}
        try:
            source = build(self, payload, native_of(payload),
                           list(catalog or ()), 'postgresql-sql')
        except BrowseUnavailable as exc:
            raise PostgreSQLProviderError(str(exc)) from exc
        return {'source': source, 'language_profile': 'postgresql-sql'}

    def source_tooling(self, language_profile):
        if language_profile != 'postgresql-sql':
            raise PostgreSQLProviderError('PostgreSQL SQL language binding required')
        return {'validation_authority': 'postgresql-offline-grammar',
                'native_validation_available': True, 'nonexecuting': True,
                'session_catalog': True,
                'parser_binding': 'pglast 8.5; PostgreSQL 18.6; native options revision 2'}

    @_session_serialized
    def validate_source_without_execution(self, request):
        from .language import analyze
        payload = _mapping(request)
        if payload.get('language_profile') != 'postgresql-sql':
            raise PostgreSQLProviderError('PostgreSQL SQL language binding required')
        state = self._require_idle_session(payload.get('session_id'))
        self._ensure_native_connection(state)
        connection = state.connection.conn
        context = self._editor_context(state, payload.get('source'))
        target_ver = payload.get('target_server_version', connection.info.server_version)
        result = analyze(payload.get('source'), script=payload.get('script', False),
                         standard_strings=context['standard_conforming_strings'],
                         backslash_quote=context['backslash_quote'],
                         target_server_version=target_ver)
        result['server_version'] = connection.info.server_version
        result['version_capabilities'] = self.effective_version_capabilities(connection.info.server_version)
        return result

    @staticmethod
    def _editor_context(state, source):
        from .editor_context import observe
        try:
            return observe(state)
        except RuntimeError as error:
            raise PostgreSQLProviderError(str(error)) from None

    def _require_idle_session(self, session_id, *, allow_prepared=False):
        state = self._sessions.get(session_id)
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        if state.uncertain:
            raise PostgreSQLProviderError(
                'PostgreSQL connection state is unknown; close this session')
        if state.prepared_gid and not allow_prepared:
            raise PostgreSQLProviderError('Resolve the prepared PostgreSQL transaction first')
        if any(op.session_id == session_id and not op.operation['terminal']
               for op in self._operations.values()):
            raise PostgreSQLProviderError(
                'PostgreSQL session execution is active')
        return state

    @staticmethod
    def _ensure_native_connection(state):
        if not state.connection.connected():
            if state.attached:
                state.uncertain = True
                raise PostgreSQLProviderError(
                    'PostgreSQL connection was lost; do not replay')
            try:
                status, _detail = state.connection.connect()
            except Exception:
                raise PostgreSQLProviderError(
                    'PostgreSQL connection failed') from None
            if not status:
                raise PostgreSQLProviderError('PostgreSQL connection failed')
        state.attached = True
        from .notifications import attach
        attach(state)

    @_session_serialized
    def describe_transaction(self, request):
        payload = _mapping(request)
        session_id = payload.get('session_id')
        state = self._sessions.get(session_id)
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        if not state.uncertain:
            self._ensure_native_connection(state)
        return {
            'identity': self._identity(),
            'session_id': session_id,
            'transaction_model': 'postgresql-native',
            'provider_payload': {
                'transaction_status': (None if state.uncertain else
                                       state.connection.transaction_status()),
                'autocommit': (None if state.uncertain else
                               getattr(state.connection.conn, 'autocommit', None)),
                'session_reuse_blocked': state.uncertain,
                'prepare_state': ('unknown' if state.uncertain else 'prepared') if state.prepared_gid else None,
                'prepared_transaction_id': state.prepared_gid,
                'interpretation': 'PostgreSQL provider-owned opaque value',
            },
            'authority_reference': 'provider:org.pgadmin.postgresql',
            'extensions': {},
        }

    @_session_serialized
    def notifications_read(self, request):
        """NTF-08: buffered LISTEN/NOTIFY entries of one retained session; never waits on a running statement."""
        from . import notifications
        self.permissions.require('execute')
        payload = _mapping(request)
        state = self._sessions.get(payload.get('session_id'))
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        after = payload.get('after_sequence', 0)
        if type(after) is not int or after < 0:
            raise PostgreSQLProviderError('after_sequence must be a non-negative integer')
        with state.lock:
            try:
                if not state.uncertain:
                    self._ensure_native_connection(state)
            except PostgreSQLProviderError:
                pass  # a lost connection marks the session uncertain; the read then reports it as lost
            executing = any(op.session_id == payload['session_id'] and not op.operation['terminal']
                            for op in self._operations.values())
            try:
                answer = notifications.read(state, after, executing=executing)
            except RuntimeError as error:
                raise PostgreSQLProviderError(str(error)) from None
        return dict(answer, session_id=payload['session_id'])

    @_session_serialized
    def notifications_clear(self, request):
        """NTF-08: empty this session's buffer; nothing changes on the server."""
        from . import notifications
        self.permissions.require('execute')
        payload = _mapping(request)
        state = self._sessions.get(payload.get('session_id'))
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        with state.lock:
            return dict(notifications.clear(state), session_id=payload['session_id'])

    @_session_serialized
    def control_transaction(self, request):
        """Execute native PostgreSQL transaction control on this session."""
        payload = _mapping(request)
        state = self._sessions.get(payload.get('session_id'))
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        action = payload.get('action')
        statements = {'commit': 'COMMIT;', 'rollback': 'ROLLBACK;'}
        policies = {'autocommit_on': True, 'autocommit_off': False}
        if action not in statements and action not in policies and action != 'prepare':
            raise PostgreSQLProviderError(
                'PostgreSQL transaction action is unavailable'
            )
        self.permissions.require('execute')
        with state.lock:
            self._require_idle_session(payload.get('session_id'), allow_prepared=action in statements)
            self._ensure_native_connection(state)
            self._close_row_page(state)
            state.row_snapshot = None
            if action == 'prepare' or state.prepared_gid:
                command = self._control_prepared_transaction(state, action)
                observation = self.describe_transaction(payload)
                observation['provider_payload']['command_status'] = command
                return observation
            if action in policies:
                native = state.connection.conn
                desired = policies[action]
                current = getattr(native, 'autocommit', None)
                if not isinstance(current, bool):
                    raise PostgreSQLProviderError(
                        'PostgreSQL autocommit policy is unavailable')
                if desired != current:
                    if state.connection.transaction_status() != 0:
                        raise PostgreSQLProviderError(
                            'Commit or roll back the pending transaction '
                            'before changing autocommit')
                    try:
                        native.autocommit = desired
                    except Exception:
                        if not state.connection.connected():
                            state.uncertain = True
                        raise PostgreSQLProviderError(
                            'PostgreSQL autocommit change was not acknowledged; '
                            'refresh transaction state before executing') from None
                return self.describe_transaction(payload)
            try:
                status, _detail = native_control(
                    state.connection.conn, statements[action])
            except Exception:
                state.uncertain = True
                raise PostgreSQLProviderError(
                    'PostgreSQL transaction outcome is unknown; '
                    'do not replay') from None
            if not status:
                state.uncertain = True
                raise PostgreSQLProviderError(
                    'PostgreSQL transaction outcome is unknown; do not replay')
        observation = self.describe_transaction({
            'session_id': payload.get('session_id'),
        })
        observation['provider_payload']['command_status'] = _detail
        return observation

    @staticmethod
    def _control_prepared_transaction(state, action):
        from psycopg.pq import ExecStatus, TransactionStatus

        pgconn = state.connection.conn.pgconn
        if action == 'prepare':
            if pgconn.transaction_status != TransactionStatus.INTRANS:
                raise PostgreSQLProviderError('An active PostgreSQL transaction is required to prepare')
            setting = pgconn.exec_(b'SHOW max_prepared_transactions')
            if setting.status != ExecStatus.TUPLES_OK or setting.ntuples != 1:
                raise PostgreSQLProviderError('PostgreSQL prepared transaction capacity is unavailable')
            if setting.get_value(0, 0) == b'0':
                raise PostgreSQLProviderError('PostgreSQL prepared transactions are disabled on this instance')
            state.prepared_gid = f'scratchrobin_{uuid.uuid4().hex}'
            command = 'PREPARE TRANSACTION'
        else:
            if pgconn.transaction_status != TransactionStatus.IDLE:
                raise PostgreSQLProviderError('PostgreSQL prepared transaction resolution requires an idle connection')
            command = 'COMMIT PREPARED' if action == 'commit' else 'ROLLBACK PREPARED'
        gid = state.prepared_gid
        # The GID is generated above and contains only ASCII letters, digits and underscores.
        try:
            result = pgconn.exec_(f"{command} '{gid}'".encode('ascii'))
        except Exception:
            result = None
        if (result is not None and result.status == ExecStatus.COMMAND_OK
                and result.command_status == command.encode('ascii')
                and pgconn.transaction_status == TransactionStatus.IDLE):
            if action != 'prepare':
                state.prepared_gid = None
            return command
        if result is not None:
            from psycopg.pq import DiagnosticField
            code = result.error_field(DiagnosticField.SQLSTATE)
            if (result.status == ExecStatus.FATAL_ERROR and code and not code.startswith(b'08')
                    and pgconn.transaction_status == TransactionStatus.IDLE
                    and (action == 'prepare' or code != b'42704')):
                if action == 'prepare':
                    state.prepared_gid = None
                raise PostgreSQLProviderError(
                    f'PostgreSQL rejected {command}: {code.decode("ascii")}')
        state.uncertain = True
        raise PostgreSQLProviderError(
            f'PostgreSQL outcome is unknown for {gid}; check pg_prepared_xacts before taking further action')

    @_session_serialized
    def recover_surface_transaction(self, request):
        self.permissions.require('execute')
        state = self._require_idle_session(request.get('session_id'))
        self._ensure_native_connection(state)
        action = request.get('resolution')
        gid = request.get('gid')
        if action not in (None, 'commit', 'rollback') or (
                action and (not isinstance(gid, str) or not re.fullmatch(r'scratchrobin_[0-9a-f]{32}', gid))):
            raise PostgreSQLProviderError('Invalid prepared transaction recovery request')
        native = state.connection.conn
        if state.connection.transaction_status() != 0:
            raise PostgreSQLProviderError('Prepared transaction recovery requires an idle connection')
        native.autocommit = True
        with native.cursor() as cursor:
            cursor.execute(
                "SELECT gid, prepared::text FROM pg_catalog.pg_prepared_xacts "
                "WHERE database = current_database() AND owner = current_user "
                "AND gid ~ '^scratchrobin_[0-9a-f]{32}$' "
                "AND (%s::text IS NULL OR gid = %s) ORDER BY prepared DESC, gid LIMIT 200",
                (gid if action else None, gid if action else None),
            )
            rows = cursor.fetchall()
        if action is None:
            return {'transactions': [{'gid': row[0], 'prepared_at': row[1]} for row in rows]}
        if not rows:
            raise PostgreSQLProviderError('The prepared transaction is unavailable to this database and role')
        state.prepared_gid = gid
        try:
            command = self._control_prepared_transaction(state, action)
        finally:
            # The recovery session never owns the prepared work.
            state.prepared_gid = None
        for previous in self._sessions.values():
            if previous.database_id == state.database_id and previous.prepared_gid == gid:
                previous.prepared_gid = None
        return {'gid': gid, 'command_status': command}

    @_session_serialized
    def close_session(self, request):
        """Roll back and release one retained PostgreSQL connection."""
        payload = _mapping(request)
        session_id = payload.get('session_id')
        state = self._sessions.get(session_id)
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        with state.lock:
            if state.prepared_gid:
                raise PostgreSQLProviderError(
                    f'Resolve prepared PostgreSQL transaction {state.prepared_gid} before closing')
            for op in self._operations.values():
                if op.session_id != session_id or op.operation['terminal']:
                    continue
                token = op.execution
                try:
                    token.cancel()
                except Exception:
                    state.uncertain = True
                token.discard.set()
                token.worker.join(timeout=5)
                if not token.finished.is_set():
                    raise PostgreSQLProviderError(
                        'PostgreSQL execution still owns its connection')
                state.uncertain |= token.uncertain
                # Keep the final native observation after release for polling.
                while not op.operation['terminal']:
                    self.describe_result(op.operation)
            self._close_row_page(state)
            rollback_status = False
            rollback_requested = not state.uncertain and state.attached
            try:
                if rollback_requested:
                    rollback_status, _detail = native_control(
                        state.connection.conn, 'ROLLBACK;')
                    if not rollback_status:
                        state.uncertain = True
            except Exception:
                state.uncertain = True
            finally:
                try:
                    state.manager.release(conn_id=state.connection_id)
                except Exception:
                    state.uncertain = True
                    raise PostgreSQLProviderError(
                        'PostgreSQL connection release failed') from None
            self._sessions.pop(session_id, None)
            self._completion_adapters.pop(session_id, None)
        return {
            'session_id': session_id,
            'provider_closed': True,
            'provider_payload': {
                'rollback_requested': rollback_requested,
                'outcome_unknown': state.uncertain,
                'rollback_driver_response': bool(rollback_status),
                'connection_released': True,
            },
            'provider_finality_authority': True,
            'common_finality_interpreted': False,
        }

    @_session_serialized
    def complete(self, request):
        """Use pgAdmin's existing PostgreSQL completion implementation."""
        payload = _mapping(request)
        session_id = payload.get('session_id')
        state = self._sessions.get(session_id)
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        self._require_idle_session(session_id)
        self._ensure_native_connection(state)
        from .editor_context import read_scope
        from psycopg.pq import TransactionStatus
        try:
            with read_scope(state):
                adapter = self._completion_adapters.get(session_id)
                if adapter is None:
                    # Import lazily so provider registration does not make the legacy
                    # Query Tool completion dependency part of common app startup.
                    from pgadmin.utils.sqlautocomplete.autocomplete import (
                        SQLAutoComplete,
                    )
                    adapter = SQLAutoComplete(
                        sid=state.server_id,
                        did=state.database_id,
                        conn=state.connection,
                        manager=state.manager,
                    )
                    # Rebuild native metadata for each request. The legacy adapter
                    # extends cached objects and can retain dropped objects, revoked
                    # visibility or a previous search_path when reused indefinitely.
                    # Session ownership remains cached; catalog suggestions do not.
                result = adapter.get_completions(
                    str(payload.get('full_source', '')),
                    str(payload.get('source_before_cursor', '')),
                )
                if state.connection.conn.info.transaction_status != TransactionStatus.INTRANS:
                    raise PostgreSQLProviderError('Native completion metadata is unavailable')
                return result
        except (ValueError, RuntimeError) as error:
            raise PostgreSQLProviderError(str(error)) from None

    @_session_serialized
    def convert_surface_uuid(self, request):
        from ..surface_uuid import convert_postgresql
        from .editor_context import read_scope

        self.permissions.require('execute')
        state = self._require_idle_session(request.get('session_id'))
        self._ensure_native_connection(state)
        with read_scope(state) as connection:
            return convert_postgresql(connection, request)

    @_session_serialized
    def observe_formatting_context(self, request):
        self.permissions.require('execute')
        state = self._require_idle_session(request.get('session_id'))
        self._ensure_native_connection(state)
        return self._editor_context(state, request.get('source'))

    @_session_serialized
    def describe_surface_statement(self, request):
        """Describe a parsed statement on the retained connection without executing it."""
        from psycopg import adapters
        from psycopg.pq import ExecStatus
        from .editor_context import read_scope

        self.permissions.require('execute')
        session_id = request.get('session_id')
        state = self._require_idle_session(session_id)
        self._ensure_native_connection(state)
        if state.row_page is not None:
            raise PostgreSQLProviderError('Finish reading the active row page before preparing SQL')
        source = request.get('source')
        if not isinstance(source, str) or not source.strip():
            raise PostgreSQLProviderError('Statement source is required')

        def native_type(oid):
            info = adapters.types.get(oid)
            return info.name if info else f'OID {oid}'

        with read_scope(state) as connection:
            encoding = connection.info.encoding
            for command in (
                lambda: connection.pgconn.prepare(b'', source.encode(encoding)),
                lambda: connection.pgconn.describe_prepared(b''),
            ):
                result = command()
                if result.status != ExecStatus.COMMAND_OK:
                    raise PostgreSQLProviderError(
                        result.error_message.decode(encoding, errors='replace').strip()
                        or 'PostgreSQL could not describe the statement'
                    )
            return {
                'statement_type': 'PostgreSQL Parse / Describe',
                'statement_execution_requested': False,
                'columns_complete': True,
                'parameters_complete': True,
                'columns': [
                    {
                        'position': index + 1,
                        'name': result.fname(index).decode(encoding),
                        'native_type': native_type(result.ftype(index)),
                        'type_oid': result.ftype(index),
                    }
                    for index in range(result.nfields)
                ],
                'parameters': [
                    {
                        'position': index + 1, 'name': f'${index + 1}',
                        'native_type': native_type(result.param_type(index)),
                        'type_oid': result.param_type(index),
                    }
                    for index in range(result.nparams)
                ],
            }

    @_session_serialized
    def execute(self, request):
        self.permissions.require('execute')
        payload = _mapping(request)
        session_id = payload.get('session_id')
        state = self._sessions.get(session_id)
        if state is None:
            raise PostgreSQLProviderError('PostgreSQL session is unavailable')
        source = payload.get('source')
        if not isinstance(source, str) or not source.strip():
            raise PostgreSQLProviderError(
                'PostgreSQL query source is required')
        bound = native_parameters(payload.get('parameters'))
        with state.lock:
            self._require_idle_session(session_id)
            self._ensure_native_connection(state)
            self._close_row_page(state)
            state.row_snapshot = None
            if payload.get('output_policy', {}).get('postgresql_plan'):
                from .execution import validate_plan
                validate_plan(state.connection.conn, source, bound)
            execution = Execution(state.connection.conn, source, bound)
            return self._start_execution(payload, session_id, state, execution)

    def _start_execution(self, payload, session_id, state, execution):
        operation_id = str(uuid.uuid4())
        operation = {
            'identity': self._identity(),
            'operation_id': operation_id,
            'operation_kind': 'postgresql-query',
            'target_resource_id': None,
            'capability_id': 'postgresql.query.execute',
            'risk_class': 'unknown',
            'provider_state': {
                'session_id': session_id,
                'accepted': True,
            },
            'terminal': False,
            'provider_receipt': None,
            'extensions': {'postgresql': {'provider_owned': True}},
        }
        self._operations[operation_id] = _OperationState(
            operation, payload.get('execution_id', ''), session_id,
            state.connection, execution=execution,
        )
        try:
            execution.start()
        except Exception:
            self._operations.pop(operation_id, None)
            raise PostgreSQLProviderError(
                'PostgreSQL execution worker could not start') from None
        return copy.deepcopy(operation)

    @_session_serialized
    def cancel(self, request):
        self.permissions.require('execute')
        payload = _mapping(request)
        state = self._operation(payload.get('operation_id'))
        if state.operation['terminal']:
            return copy.deepcopy(state.operation)
        try:
            status = state.execution.cancel()
        except Exception:
            self._sessions[state.session_id].uncertain = True
            raise PostgreSQLProviderError(
                'PostgreSQL cancellation state is unknown') from None
        state.operation['provider_receipt'] = {
            'cancel_request_accepted': bool(status),
            'detail': None,
            'outcome': 'pending-provider-observation',
        }
        return copy.deepcopy(state.operation)

    def script_statement_outcome(self, occurrence):
        from pgadmin.cdeadmin.data_studio.scripts import retained_outcome
        return retained_outcome(occurrence, 'postgresql')

    @_session_serialized
    def describe_result(self, request):
        payload = _mapping(request)
        state = self._operation(payload.get('operation_id'))
        if state.result is not None:
            return copy.deepcopy(state.result)
        page = state.execution.poll()
        complete = page.pop('complete')
        if page.get('session_reuse_blocked'):
            self._sessions[state.session_id].uncertain = True
        result = {
            'identity': self._identity(),
            'result_id': str(uuid.uuid4()),
            'execution_id': state.execution_id,
            'result_kind': 'tabular',
            'schema': {
                'columns': page.pop('columns'),
            },
            'stream_reference': None,
            'complete': complete,
            'continuation': (
                None if complete else state.operation['operation_id']
            ),
            'extensions': {
                'postgresql': {
                    **page,
                    'payload': copy.deepcopy(page),
                    'provider_owned': True,
                }
            },
        }
        if complete:
            state.result = copy.deepcopy(result)
            state.operation['terminal'] = True
        return result

    def select_renderer(self, request):
        """Select the preserved pgAdmin grid for PostgreSQL tabular rows."""
        payload = _mapping(request)
        if payload.get('result_kind') != 'tabular':
            raise PostgreSQLProviderError(
                'PostgreSQL provider has no renderer for this result kind'
            )
        return {
            'identity': self._identity(),
            'endpoint_id': self.context.endpoint_id,
            'resource_id': 'postgresql:renderer:legacy-data-grid',
            'identity_kind': 'provider-renderer-id',
            'resource_kind': 'result-renderer',
            'model_family': 'relational',
            'display_name': 'PostgreSQL tabular data grid',
            'parent_resource_id': None,
            'display_path': ['PostgreSQL', 'Result renderers', 'Data grid'],
            'authority_path': [
                'postgresql', 'result-renderer', 'legacy-data-grid'
            ],
            'is_virtual': True,
            'generation': self.context.cache_namespace,
            'capability_ids': [TABULAR_RENDER_CAPABILITY],
            'extensions': {
                'postgresql': {
                    'component_reference': 'SchemaView/DataGridView',
                    'provider_owned': True,
                },
            },
        }

    def translate_diagnostic(self, request):
        payload = _mapping(request)
        return self._diagnostic(
            str(payload.get('code', 'CDE_PG_DIAGNOSTIC')),
            str(payload.get('message', 'PostgreSQL provider diagnostic')),
            severity=str(payload.get('severity', 'unknown')),
            retryable=bool(payload.get('retryable', False)),
            details=payload.get('details', {}),
        )

    def get_operation(self, request):
        payload = _mapping(request)
        return copy.deepcopy(
            self._operation(payload.get('operation_id')).operation
        )

    def list_tools(self, request):
        _mapping(request)
        return [
            {
                'identity': self._identity(),
                'endpoint_id': self.context.endpoint_id,
                'resource_id': f'postgresql-tool:{tool_id}',
                'identity_kind': 'provider-tool-id',
                'resource_kind': 'tool',
                'model_family': 'relational',
                'display_name': tool_id,
                'parent_resource_id': None,
                'display_path': [tool_id],
                'authority_path': ['postgresql', 'tool', tool_id],
                'is_virtual': True,
                'generation': self.context.cache_namespace,
                'capability_ids': [],
                'extensions': {
                    'postgresql': {
                        'disposition': disposition,
                        'ownership': 'provider-local',
                        'common_service': False,
                    }
                },
            }
            for tool_id, disposition in TOOL_DISPOSITIONS.items()
        ]

    def _operation(self, operation_id):
        try:
            return self._operations[operation_id]
        except KeyError as exc:
            raise PostgreSQLProviderError(
                'PostgreSQL operation is unavailable'
            ) from exc

    @contextmanager
    def profile_change_guard(self):
        """Keep routing/credentials alive until explicitly owned work is closed."""
        with self._state_lock:
            if self._sessions:
                raise PostgreSQLProviderError('Close PostgreSQL SQL sessions before disconnecting')
            yield

    def release_for_profile_change(self):
        self.close()

    @_provider_serialized
    def close(self):
        """Release owned sessions; retain any failed cleanup for retry."""
        self._closed = True
        failures = []
        for session_id in list(self._sessions):
            try:
                self.close_session({'session_id': session_id})
            except Exception as exc:
                failures.append(type(exc).__name__)
        if failures:
            raise PostgreSQLProviderError(
                'PostgreSQL session cleanup is incomplete')
        self._operations.clear()
        self._completion_adapters.clear()
        self._pools.close_all()


def create_provider(context, permissions):
    """Create one endpoint-isolated PostgreSQL provider instance."""
    return PostgreSQLProvider(context, permissions)
