##########################################################################
#
# CDEadmin - Multi-engine Database Administration
#
# Copyright (C) 2013 - 2026, The pgAdmin Development Team
# This software is released under the PostgreSQL Licence
#
##########################################################################

import json
import hashlib
import os
import uuid
from collections import OrderedDict
import pgadmin.browser.server_groups as sg
from flask import render_template, request, make_response, jsonify, \
    current_app, url_for, session
from flask_babel import gettext
from flask_security import current_user, permissions_required
from pgadmin.user_login_check import pga_login_required
from psycopg.conninfo import make_conninfo, conninfo_to_dict

from pgadmin.browser.server_groups.servers.types import ServerType
from pgadmin.browser.utils import PGChildNodeView
from pgadmin.utils.ajax import make_json_response, bad_request, forbidden, \
    make_response as ajax_response, internal_server_error, unauthorized, gone
from pgadmin.utils.crypto import encrypt, decrypt
from pgadmin.utils.menu import MenuItem
from pgadmin.tools.sqleditor.utils.query_history import QueryHistory
from pgadmin.tools.user_management.PgAdminPermissions import AllPermissionTypes

import config
from config import PG_DEFAULT_DRIVER
from pgadmin.model import db, Server, ServerGroup, User, SharedServer
from pgadmin.utils.driver import get_driver
from pgadmin.utils.driver.registry import DriverRegistry
from pgadmin.utils.master_password import get_crypt_key
from pgadmin.cdeadmin.providers.postgresql.connection_target import (
    initial_database,
)
from pgadmin.utils.exception import CryptKeyMissing, ConnectionLost
from pgadmin.tools.schema_diff.node_registry import SchemaDiffRegistry
from pgadmin.browser.server_groups.servers.utils import \
    (is_valid_ipaddress, get_replication_type, convert_connection_parameter,
     check_ssl_fields, get_db_restriction)
from pgadmin.utils.constants import UNAUTH_REQ, MIMETYPE_APP_JS, \
    SERVER_CONNECTION_CLOSED, RESTRICTION_TYPE_SQL
from sqlalchemy import inspect as sa_inspect, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import object_session
from sqlalchemy.orm.attributes import flag_modified
from pgadmin.utils.preferences import Preferences
from .... import socketio as sio
from pgadmin.utils import get_complete_file_path
from pgadmin.settings.utils import with_object_filters
from pgadmin.cdeadmin.endpoints.postgresql_tree import (
    provider_tree_enabled, set_provider_tree, record_inherited_connect,
)
from pgadmin.cdeadmin.endpoints.environment_tags import (
    get_environment_tag, set_environment_tag,
)
from pgadmin.cdeadmin.endpoints import (
    EndpointRegistrationError,
    active_secret_fields,
    registration_profile,
    registration_profile_for_endpoint,
    registration_profiles,
    provider_route_form_values,
    provider_route_options,
    provider_secret_values,
    service_for_app as endpoint_service_for_app,
)
from pgadmin.cdeadmin.security import (
    SecretAccessError,
    decode_credential_bundle,
    encode_credential_bundle,
)
from pgadmin.cdeadmin.core import (
    ProviderPermissionError, ProviderUnavailableError,
)
from pgadmin.cdeadmin.context_menu import (
    database_target_context_actions,
    endpoint_context_actions,
    resource_context_actions,
    resource_group_context_actions,
)
from pgadmin.cdeadmin.navigator import (
    ProviderNavigatorError,
    database_entries,
    decode_navigator_state,
    encode_navigator_state,
    is_loopback_server,
    resource_children,
    resource_native,
    server_display_name,
)
from pgadmin.cdeadmin.data_studio import DataStudioError
from pgadmin.cdeadmin.resources import ResourceGraphError
from pgadmin.cdeadmin.sdk.sql_builder import SqlBuilderError
from pgadmin.cdeadmin.results import ResultRegistryError
from pgadmin.cdeadmin.report_delivery import ReportDeliveryError
from pgadmin.cdeadmin.report_scheduler import ReportSchedulerError
from pgadmin.cdeadmin.semantic_models import SemanticModelError
from pgadmin.cdeadmin.visual_admin import (
    VisualAdminError, VisualAdminExecutionError, VisualAdminValidationError, VisualAdminAccessError,
)
from pgadmin.cdeadmin.visual_admin.execution_errors import (
    execution_failure_response,
)
from pgadmin.cdeadmin.sdk import RelationalCredentialError
from pgadmin.cdeadmin.providers.mysql_family.mysql_session_variables import EditorObservationUnavailable
from pgadmin.cdeadmin.workspace import (
    ProviderWorkspaceError,
    service_for_app as provider_workspace_for_app,
)
from pgadmin.utils.server_access import get_server, \
    get_user_server_query, get_server_group

POSTGRESQL_REPLICATION_TEMPORARY_ACTIONS = frozenset(
    'postgresql_replication_temporary_' + suffix for suffix in (
        'scope', 'review', 'start', 'status', 'list', 'release', 'inventory',
        'command_review', 'command_start', 'command_status', 'command_list', 'command_cancel',
        'stream_preview', 'stream_reconcile', 'stream_remove', 'copy_preview', 'copy_reconcile', 'copy_remove'))


# File-path keys in connection_params that are per-user and must
# not be copied from the owner to a new SharedServer or leaked
# through the property merge.
SENSITIVE_CONN_KEYS = frozenset({
    'passfile', 'sslcert', 'sslkey',
    'sslrootcert', 'sslcrl', 'sslcrldir',
})
_CDE_SERVER_SCOPE_TARGET = 'cdeadmin-server-scope'


def _is_non_owner(server):
    """True if the server is shared and the current user is not
    the owner.  Centralises the check used in 15+ places."""
    return server.shared and server.user_id != current_user.id


def _cde_registration(server):
    endpoint = getattr(server, 'endpoint_profile', None)
    if endpoint is None:
        return registration_profile()
    return registration_profile_for_endpoint(endpoint)


_INTERNAL_USERNAME_SENTINELS = frozenset({
    'endpoint-profile',
    'embedded-process',
})


def _effective_server_username(server, provider_endpoint):
    """Return the configured user for a server, omitting internal sentinels."""
    if not provider_endpoint:
        return server.username
    endpoint = getattr(server, 'endpoint_profile', None)
    if endpoint is not None:
        route_model = min(
            endpoint.routes,
            key=lambda item: item.priority,
            default=None,
        )
        if route_model is not None:
            try:
                route_user = json.loads(route_model.configuration).get('user')
                if isinstance(route_user, str) and route_user.strip():
                    return route_user.strip()
            except (TypeError, ValueError):
                pass
    if (
        isinstance(server.username, str) and
        server.username.strip() and
        server.username not in _INTERNAL_USERNAME_SENTINELS
    ):
        return server.username.strip()
    return None


def inherited_postgresql_tools_apply(profile):
    """Whether the inherited PostgreSQL tools may list this registration.

    Schema Diff and the Query Tool's connection switcher are PostgreSQL
    tools driven through the psycopg3 manager. A provider endpoint of
    another engine has no such manager and must stay off their lists. A
    PostgreSQL registration served by the provider tree stays listed
    (parity matrix blocker 8, owner direction 2026-11-08: PostgreSQL
    moves onto the provider tree without losing its tools). Note,
    2026-11-10: no PostgreSQL provider-endpoint registration exists yet;
    the survey in Claude-temp-directory/2026-11-10-pg-m2 found that the
    provider-endpoint verification path never opens the psycopg3
    manager, so the opt-in must keep the inherited connect path for the
    listed tools to work.
    """
    return (profile['workflow'] != 'provider_endpoint' or
            profile.get('engine_id') == 'postgresql')


def _cde_navigator_parent(profile):
    from pgadmin.browser.server_groups.engine_types import navigator_engine_id
    return f"engine_type_{navigator_engine_id(profile['engine_id'])}"


def _effective_verification_state(server):
    """Return effective runtime verification state, honoring usable auth."""
    runtime = getattr(getattr(server, 'endpoint_profile', None),
                      'runtime_identity', None)
    fallback = getattr(runtime, 'verification_state', 'unverified') or 'unverified'
    try:
        return endpoint_service_for_app(current_app).effective_verification_state(
            server
        )
    except Exception:
        return fallback


def _cde_endpoint_actions(server, profile):
    """Return provider-owned menus for provider endpoints only."""
    if profile['workflow'] != 'provider_endpoint':
        return None
    state = _effective_verification_state(server)
    return endpoint_context_actions(
        profile, state,
        is_password_saved=bool(server.save_password),
        tunnel_password_saved=bool(server.tunnel_password),
        can_manage=not _is_non_owner(server),
        runtime_version=_runtime_node_fields(server)[
            'verified_runtime_version'],
        favourite=_is_favourite(server),
    )


def _tags_with_favourite(server):
    """The registration's tags, with a star chip first for a favourite."""
    tags = list(server.tags or [])
    if _is_favourite(server):
        tags.insert(0, {'text': '\u2605 Favourite'})
    return tags


def _is_favourite(server):
    from pgadmin.cdeadmin.endpoints.favourites import is_favourite
    try:
        return is_favourite(server)
    except Exception:
        return False


def _cde_navigator_url(gid, sid, state):
    """Return an authenticated lazy-child URL for one navigator branch."""
    return url_for(
        'NODE-server.cde_workspace_id', gid=gid, sid=sid,
        navigator=encode_navigator_state(state),
    )


def _server_children_url(gid, sid):
    """Return the canonical child URL without navigator-only ancestors.

    Server nodes are presented beneath an engine connector, but the inherited
    server route remains keyed by server group and server id.  Supplying the
    URL explicitly prevents the client from inserting the engine id into that
    route when it derives a URL from the visual tree hierarchy.
    """
    return url_for('NODE-server.children_id', gid=gid, sid=sid)


_SERVER_SCOPED_ROLE_ENGINES = frozenset({
    'postgresql', 'cockroachdb', 'yugabytedb', 'yugabytedb-ycql',
    'mysql', 'mariadb', 'tidb', 'dolt',
})


def _server_scope_security_specs(profile):
    """Engine-native server-scope security collections below <Server>."""
    if not isinstance(profile, dict):
        return ()
    engine_id = profile.get('engine_id')
    route_kind = profile.get('route_kind')
    profile_id = profile.get('profile_id')
    if route_kind == 'embedded_file' or engine_id in {'sqlite', 'duckdb'}:
        return ()
    if engine_id == 'firebird':
        return (
            ('user', 'Users'),
            ('global-authentication-mapping', 'Global authentication mappings'),
        )
    if engine_id in {'mysql', 'mariadb', 'tidb', 'dolt'}:
        return (
            ('user', 'Users'),
            ('role', 'Roles'),
        )
    if engine_id == 'cockroachdb' or (
        engine_id == 'yugabytedb' and profile_id != 'yugabytedb-ycql'
    ):
        return (('role', 'Roles'),)
    return ()


def _native_create_kinds(visual_admin, engine_id=None):
    """Database-scoped kinds whose create the provider edits natively
    (owner decision 2026-11-11, option 1), for the database node's Create
    submenu; server-scope kinds create from their own groups."""
    kinds = []
    effective_engine = engine_id or (visual_admin or {}).get('engine_id')
    # Server-scope kinds create from their own groups; relation-owned kinds
    # create from the Columns, Constraints, Indexes, ... group of a table.
    # On Firebird, SQL ROLEs live per-database in RDB$ROLES and must stay
    # creatable on <Database>.
    skipped = {'server', 'database', 'user', 'global-authentication-mapping',
               'tablespace', 'pgagent-job',
               'replica-node', 'column', 'constraint', 'index',
               'partitioned-index', 'trigger', 'rule', 'row-policy',
               'partition'}
    if effective_engine is None or effective_engine in _SERVER_SCOPED_ROLE_ENGINES:
        skipped.add('role')
    for item in (visual_admin or {}).get('objects', []):
        kind = item.get('resource_kind')
        if kind in skipped:
            continue
        if 'create' in _native_editor_operations(visual_admin, kind):
            kinds.append(kind)
    return sorted(kinds)


def _cde_database_nodes(gid, sid, profile, catalog, runtime_version=None,
                        native_create_kinds=(), server_verified=True):
    """Place every retained database directly below its owning endpoint."""
    nodes = []
    for entry in database_entries(catalog):
        effective_active = bool(entry['active']) and bool(server_verified)
        state = {
            'scope': 'database',
            'target_id': entry['target_id'],
            'database': entry['database'],
            'display_name': entry['display_name'],
            'parent_path': [],
        }
        target = {
            'target_id': entry['target_id'],
            'database': entry['database'],
            'display_name': entry['display_name'],
            'active': effective_active,
        }
        node_id = hashlib.sha256(
            f"{sid}:{entry['target_id']}".encode('utf-8')
        ).hexdigest()[:24]
        nodes.append({
            'id': f'cde_database_target_{node_id}',
            'label': entry['display_name'],
            'icon': (
                'icon-database'
                if effective_active else 'icon-database-not-connected'
            ),
            'icon_key': 'object.database',
            'inode': True,
            'expandable': True,
            'node_kind': 'database',
            '_type': 'cde_database_target',
            '_id': entry['target_id'],
            '_pid': sid,
            'module': 'pgadmin.node.server',
            'children_url': _cde_navigator_url(gid, sid, state),
            'cde_database': entry['database'],
            'cde_database_active': effective_active,
            'cde_server_verified': bool(server_verified),
            'cde_native_editor_kinds': list(native_create_kinds),
            # PostgreSQL's database workspace form set is not served to the
            # workspace host, so its legacy Alter database dead-ended; the
            # database is edited with the family editor (G-5 click-through,
            # 2026-12-22).  Other engines keep their workspace forms.
            'cde_family_database_editor': profile['engine_id'] == 'postgresql',
            'cde_endpoint': True,
            'cde_engine_id': profile['engine_id'],
            'cde_profile_id': profile['profile_id'],
            'cde_context_actions': (
                None if entry['legacy'] else
                database_target_context_actions(
                    profile, target, runtime_version=runtime_version)
            ),
        })
    return nodes


def _version_support(server):
    """Where the endpoint's verified runtime sits against its profile.

    Recomputed from the stored verified version (reference / tested /
    untested_in_range / newer_than_tracked) so it survives a reload.
    """
    endpoint = getattr(server, 'endpoint_profile', None)
    runtime = getattr(endpoint, 'runtime_identity', None)
    version = getattr(runtime, 'verified_runtime_version', None)
    if not version:
        return None
    try:
        registry = endpoint_service_for_app(current_app).provider_registry
    except EndpointRegistrationError:
        return None  # endpoint service not initialised for this app
    profile = registry.profile_for(
        endpoint.provider_id, endpoint.provider_version)
    if getattr(profile, 'minimum_version', None) is None:
        return None
    return profile.version_support(version)


def _runtime_node_fields(server):
    """Verified runtime facts every endpoint tree node carries.

    The editor and descriptor gates need the verified version after a
    reload too, not only right after a verification response.
    """
    runtime = getattr(getattr(server, 'endpoint_profile', None),
                      'runtime_identity', None)
    has_children = True
    try:
        profile = _cde_registration(server)
        if profile.get('workflow') == 'provider_endpoint':
            catalog = endpoint_service_for_app(current_app).database_catalog(
                server
            )
            has_children = bool(database_entries(catalog)) or bool(
                _server_scope_security_specs(profile)
            )
    except Exception:
        has_children = True
    return {
        'verified_runtime_version': getattr(
            runtime, 'verified_runtime_version', None),
        'version_support': _version_support(server),
        'cde_passwordless': _passwordless(server),
        # Owner decision 2026-11-10: a PostgreSQL registration may be
        # browsed through the provider tree, chosen per server.
        'cde_provider_tree': provider_tree_enabled(server),
        # Foundation F6: the connection's environment tag (DM-D17), or None.
        'cde_environment_tag': get_environment_tag(server),
        'has_children': has_children,
    }


def _passwordless(server):
    """Whether the endpoint's primary route is an explicit passwordless
    account, so the connect flow verifies without prompting for one."""
    routes = getattr(getattr(server, 'endpoint_profile', None), 'routes',
                     None) or []
    route = min(routes, key=lambda item: (item.priority, item.id),
                default=None)
    if route is None:
        return False
    try:
        return json.loads(route.configuration or '{}').get(
            'passwordless') is True
    except (TypeError, ValueError):
        return False


def _native_editor_operations(visual_admin, resource_kind):
    """Lifecycle operations the provider edits natively with a form of
    its own (owner decision 2026-11-11, option 1): the client offers Edit
    and Create for them even when the descriptor bundle has no form."""
    for item in (visual_admin or {}).get('objects', []):
        if item.get('resource_kind') == resource_kind:
            return sorted(
                operation['operation_id']
                for operation in item.get('operations', [])
                if operation.get('operation_id') in {'create', 'alter',
                                                     'drop'} and
                operation.get('execution_route') in {
                    'provider-native', 'provider-visual-admin',
                    'provider-planned', 'relational-admin', None,
                } and
                (operation.get('form') or {}).get('fields'))
    return []


def _unsupported_operations(visual_admin, resource_kind):
    """Operations the endpoint's provider reports as unsupported.

    The provider's flags already account for the runtime version and any
    per-version proof, so descriptor menus can filter without a copy.
    """
    for item in (visual_admin or {}).get('objects', []):
        if item.get('resource_kind') == resource_kind:
            return sorted(
                operation['operation_id']
                for operation in item.get('operations', [])
                if operation.get('native_supported') is False)
    return []


# Server-level collections of the inherited PostgreSQL tree, offered on the
# provider tree with the inherited labels (M3, 2026-11-11).
_PROVIDER_TREE_SERVER_GROUPS = (
    ('role', 'Login/Group Roles'),
    ('tablespace', 'Tablespaces'),
    ('replica-node', 'Replica Nodes'),
    ('pgagent-job', 'pgAgent Jobs'),
)


def _provider_tree_server_groups(gid, sid, profile, server, manager=None):
    """Group nodes for roles, tablespaces and replica nodes under a
    provider-tree server.

    Their children come from the provider navigator at server scope,
    where the PostgreSQL provider lists the inherited roles, tablespaces
    and replica-node templates' rows with their identity chains. Replica
    Nodes and pgAgent Jobs appear under their inherited modules' own
    rules: replication slots exist ('log'); the pgagent schema is usable in
    the maintenance database.
    """
    nodes = []
    replication, pgagent = None, False
    # The provider's visual-administration catalog flags the kinds it edits
    # natively (owner decision 2026-11-11, option 1); absent on failure.
    visual_admin = None
    try:
        endpoint_service = endpoint_service_for_app(current_app)
        context, _endpoint, _root = endpoint_service.workspace(server)
        binding = endpoint_service.provider_registry.resolve(context)
        describe_admin = getattr(
            binding.instance, 'visual_admin_descriptor', None)
        visual_admin = describe_admin() if callable(describe_admin) else None
    except Exception:
        visual_admin = None
    if manager is not None:
        try:
            replication = get_replication_type(
                manager.connection(), manager.version)
        except Exception:
            replication = None
        try:
            from pgadmin.browser.server_groups.servers.pgagent import (
                blueprint as pgagent_module)
            pgagent = bool(pgagent_module.backend_supported(manager, sid=sid))
        except Exception:
            pgagent = False
    for resource_kind, label in _PROVIDER_TREE_SERVER_GROUPS:
        if resource_kind == 'replica-node' and replication != 'log':
            continue
        if resource_kind == 'pgagent-job' and not pgagent:
            continue
        state = {
            'scope': 'kind', 'target_id': _CDE_SERVER_SCOPE_TARGET,
            # The navigator cuts the server's own name off resource paths
            # when the state names it, as the database states do.
            'display_name': server.name,
            'parent_path': [], 'resource_kind': resource_kind,
        }
        token = encode_navigator_state(state)
        node_id = hashlib.sha256(token.encode('ascii')).hexdigest()[:24]
        nodes.append({
            'id': f'cde_resource_group_{node_id}',
            'label': gettext(label),
            'icon': 'icon-coll-object',
            'icon_key': f'object.{resource_kind}',
            'inode': True,
            'expandable': True,
            'node_kind': 'container',
            '_type': 'cde_resource_group',
            '_id': node_id,
            '_pid': sid,
            'module': 'pgadmin.node.server',
            'children_url': _cde_navigator_url(gid, sid, state),
            'cde_database_target_id': _CDE_SERVER_SCOPE_TARGET,
            'cde_endpoint': True,
            'cde_engine_id': profile['engine_id'],
            'cde_profile_id': profile['profile_id'],
            'cde_resource_kind': resource_kind,
            'cde_native_editor': _native_editor_operations(
                visual_admin, resource_kind),
            'cde_context_actions': resource_group_context_actions(
                profile, resource_kind, visual_admin,
                database_target_id=_CDE_SERVER_SCOPE_TARGET,
            ),
        })
    return nodes


def _endpoint_server_security_groups(gid, sid, profile, server, visual_admin=None):
    """Server-level security group nodes for verified provider endpoints."""
    specs = _server_scope_security_specs(profile)
    if not specs:
        return []
    nodes = []
    for resource_kind, label in specs:
        state = {
            'scope': 'kind',
            'target_id': _CDE_SERVER_SCOPE_TARGET,
            'display_name': server.name,
            'parent_path': [],
            'resource_kind': resource_kind,
        }
        token = encode_navigator_state(state)
        node_id = hashlib.sha256(token.encode('ascii')).hexdigest()[:24]
        nodes.append({
            'id': f'cde_resource_group_{node_id}',
            'label': gettext(label),
            'icon': 'icon-coll-object',
            'icon_key': f'object.{resource_kind}',
            'inode': True,
            'expandable': True,
            'has_children': True,
            'node_kind': 'container',
            '_type': 'cde_resource_group',
            '_id': node_id,
            '_pid': sid,
            'module': 'pgadmin.node.server',
            'children_url': _cde_navigator_url(gid, sid, state),
            'cde_database_target_id': _CDE_SERVER_SCOPE_TARGET,
            'cde_endpoint': True,
            'cde_engine_id': profile['engine_id'],
            'cde_profile_id': profile['profile_id'],
            'cde_resource_kind': resource_kind,
            'cde_native_editor': _native_editor_operations(
                visual_admin, resource_kind),
            'cde_context_actions': resource_group_context_actions(
                profile, resource_kind, visual_admin,
                database_target_id=_CDE_SERVER_SCOPE_TARGET,
            ),
        })
    return nodes


def _cde_legacy_route(gid, resource):
    """Return the inherited route chain for a provider resource, if any.

    PostgreSQL resources carry ``sid/did/scid/tid/oid`` and the legacy
    node type from the provider; the tree adds the server group so the
    inherited tools and dialogs can be opened from a provider node.
    """
    extensions = resource.get('extensions') or {}
    chain = (extensions.get('postgresql') or {}).get('legacy_route')
    if not isinstance(chain, dict):
        return None
    return {'gid': gid, **chain}


def _cde_resource_nodes(gid, sid, profile, state, snapshot):
    """Convert provider-neutral navigator presentations to browser nodes."""
    nodes = []
    known_ids = {item['resource_id'] for item in snapshot['resources']}
    base_state = {
        key: state[key] for key in (
            'target_id', 'database', 'display_name', 'object_scope', 'virtual_branch'
        ) if key in state
    }
    for value in resource_children(snapshot['resources'], state,
                                   snapshot.get('visual_admin')):
        if value['node_type'] == 'group':
            child_state = {
                **base_state,
                'scope': value.get('scope', 'kind'),
                'parent_path': value['parent_path'],
                'resource_kind': value['resource_kind'],
            }
            if value.get('virtual_branch'):
                child_state['virtual_branch'] = value['virtual_branch']
            if value.get('object_scope'):
                child_state['object_scope'] = value['object_scope']
            if state.get('resource_id'):
                child_state['resource_id'] = state['resource_id']
            token = encode_navigator_state(child_state)
            node_id = hashlib.sha256(token.encode('ascii')).hexdigest()[:24]
            nodes.append({
                'id': f'cde_resource_group_{node_id}',
                'label': value['label'],
                'icon': 'icon-coll-object',
                'icon_key': f"object.{value['resource_kind']}",
                'inode': True,
                'expandable': bool(value.get('has_children', True)),
                'has_children': bool(value.get('has_children', True)),
                'node_kind': 'container',
                '_type': 'cde_resource_group',
                '_id': node_id,
                '_pid': sid,
                'module': 'pgadmin.node.server',
                'children_url': _cde_navigator_url(
                    gid, sid, child_state
                ),
                'cde_database_target_id': base_state.get('target_id'),
                'cde_endpoint': True,
                'cde_engine_id': profile['engine_id'],
                'cde_profile_id': profile['profile_id'],
                'cde_resource_kind': value['resource_kind'],
                'cde_native_editor': _native_editor_operations(
                    snapshot.get('visual_admin'), value['resource_kind']),
                'cde_context_actions': resource_group_context_actions(
                    profile, value['resource_kind'],
                    snapshot.get('visual_admin'),
                    database_target_id=base_state.get('target_id'),
                    parent_resource=(
                        snapshot['admit'](state['resource_id'])
                        if state.get('resource_id') in known_ids else None),
                    system=child_state.get('object_scope') == 'system',
                ),
            })
            continue
        # The navigator worked from a projection; what goes to the browser is the fully admitted resource.
        resource = snapshot['admit'](value['resource_id'])
        child_state = {
            **base_state,
            'scope': 'resource',
            'parent_path': value['display_path'],
            'resource_id': value['resource_id'],
        }
        if resource_native(resource).get('system_object'):
            child_state['object_scope'] = 'system'
        node_id = hashlib.sha256(
            (value['resource_id'] + (':' + value['section'] if value.get('section') else '')).encode('utf-8')
        ).hexdigest()[:24]
        actions = resource_context_actions(
            profile, resource, snapshot.get('visual_admin'),
            database_target_id=base_state.get('target_id'))
        if value.get('section'):
            actions = [a for a in actions if a.get('arguments', {}).get('tab') == 'object']
            for action in actions:
                action['arguments']['section'] = value['section']
                action['label'] = 'Open ' + value['section']
        nodes.append({
            'id': f'cde_resource_{node_id}',
            'label': value['label'],
            'icon': 'icon-server',
            'icon_key': f"object.{value['resource_kind']}",
            'inode': value['has_children'],
            'expandable': value['has_children'],
            'has_children': bool(value['has_children']),
            'node_kind': 'object',
            '_type': 'cde_resource',
            '_id': node_id,
            '_pid': sid,
            'module': 'pgadmin.node.server',
            'children_url': (
                _cde_navigator_url(gid, sid, child_state)
                if value['has_children'] else None
            ),
            'cde_resource_id': value['resource_id'],
            'cde_database_target_id': base_state.get('target_id'),
            'cde_resource_kind': value['resource_kind'],
            'cde_workspace_url': url_for(
                'NODE-server.cde_workspace_id', gid=gid, sid=sid,
                database_target_id=base_state.get('target_id'),
            ),
            'cde_authority_path': resource['authority_path'],
            'cde_legacy_route': _cde_legacy_route(gid, resource),
            'cde_endpoint': True,
            'cde_engine_id': profile['engine_id'],
            'cde_profile_id': profile['profile_id'],
            'cde_context_actions': actions,
            'cde_unsupported_operations': _unsupported_operations(
                snapshot.get('visual_admin'), value['resource_kind']),
            'cde_native_editor': _native_editor_operations(
                snapshot.get('visual_admin'), value['resource_kind']),
            # The inherited debugger reads the routine's language off the
            # node (M7); the provider's routine facts carry it.
            'language': ((resource.get('extensions') or {}).get(
                'postgresql', {}).get('native', {}).get(
                'routine_facts') or {}).get('lanname'),
            'cde_section': value.get('section'),
        })
    return nodes if profile['engine_id'] == 'firebird' else sorted(nodes, key=lambda item: item['label'].casefold())


def has_any(data, keys):
    """
    Checks any one of the keys present in the data given
    """
    if data is None and not isinstance(data, dict):
        return False

    if keys is None and not isinstance(keys, list):
        return False

    for key in keys:
        if key in data:
            return True

    return False


def recovery_state(connection, postgres_version):
    recovery_check_sql = render_template(
        "connect/sql/#{0}#/check_recovery.sql".format(postgres_version))

    status, result = connection.execute_dict(recovery_check_sql)
    if status and 'rows' in result and len(result['rows']) > 0:
        in_recovery = result['rows'][0]['inrecovery']
        wal_paused = result['rows'][0]['isreplaypaused']
    else:
        in_recovery = None
        wal_paused = None
    return status, result, in_recovery, wal_paused


def get_preferences():
    """
    Get preferences setting
    :return: whether to hide shared server or not.
    """
    hide_shared_server = None
    if config.SERVER_MODE:
        pref = Preferences.module('browser')
        hide_shared_server = pref.preference('hide_shared_server').get()

    return hide_shared_server


def server_icon_and_background(
        is_connected, manager, server, provider_verification_state=None):
    """

    Args:
        is_connected: Flag to check if server is connected
        manager: Connection manager
        server: Sever object
        provider_verification_state: Provider endpoint verification state.
            Provider endpoints do not use the PostgreSQL connection manager,
            so a verified endpoint needs its connected icon without claiming
            that a PostgreSQL session exists.

    Returns:
        Server Icon CSS class
    """
    server_background_color = ''
    if server and server.bgcolor:
        server_background_color = ' {0}'.format(
            server.bgcolor
        )
        # If user has set font color also
        if server.fgcolor:
            server_background_color = '{0} {1}'.format(
                server_background_color,
                server.fgcolor
            )

    if provider_verification_state is not None:
        is_connected = provider_verification_state == 'verified'

    if is_connected:
        return 'icon-{0}{1}'.format(
            manager.server_type if manager is not None else 'server',
            server_background_color
        )
    elif server.shared and config.SERVER_MODE:
        return 'icon-shared-server-not-connected{0}'.format(
            server_background_color
        )
    elif server.cloud_status == -1:
        return 'icon-server-cloud-deploy{0}'.format(
            server_background_color
        )
    else:
        return 'icon-server-not-connected{0}'.format(
            server_background_color
        )


class ServerModule(sg.ServerGroupPluginModule):
    _NODE_TYPE = "server"
    LABEL = gettext("Connectors")

    @property
    def node_type(self):
        return self._NODE_TYPE

    @property
    def script_load(self):
        """
        Load the module script for server, when any of the server-group node is
        initialized.
        """
        return sg.ServerGroupModule.node_type

    @staticmethod
    def get_shared_server_properties(server, sharedserver):
        """
        Return shared server properties.

        Overlays per-user SharedServer values onto the owner's Server
        object so each non-owner sees their own customizations.

        The server is expunged from the SQLAlchemy session before
        mutation so that the owner's record is never dirtied.
        :param server:
        :param sharedserver:
        :return: shared server (detached)
        """
        if sharedserver is None:
            return server

        # Detach from session so in-place mutations are never
        # flushed back to the owner's Server row.
        sess = object_session(server)
        if sess is not None:
            # Navigation still needs the engine identity after this object is
            # detached. Load only presentation metadata, not owner credentials
            # or routes; cascade expunge also detaches the endpoint itself.
            endpoint = getattr(server, 'endpoint_profile', None)
            if endpoint is not None:
                _ = endpoint.runtime_identity
            sess.expunge(server)

        server.bgcolor = sharedserver.bgcolor
        server.fgcolor = sharedserver.fgcolor
        server.name = sharedserver.name
        server.role = sharedserver.role
        server.service = sharedserver.service
        server.use_ssh_tunnel = sharedserver.use_ssh_tunnel
        server.tunnel_host = sharedserver.tunnel_host
        server.tunnel_port = sharedserver.tunnel_port
        server.tunnel_authentication = sharedserver.tunnel_authentication
        server.tunnel_username = sharedserver.tunnel_username
        server.tunnel_password = sharedserver.tunnel_password
        server.save_password = sharedserver.save_password
        server.tunnel_identity_file = sharedserver.tunnel_identity_file
        server.tunnel_prompt_password = sharedserver.tunnel_prompt_password

        # Override per-user connection_params keys.  Use the
        # SharedServer value whenever it is present, regardless of
        # whether the owner's Server has the same key.
        s_conn = getattr(server, 'connection_params', None) \
            or {}
        ss_conn = getattr(sharedserver, 'connection_params',
                          None) or {}
        for key in SENSITIVE_CONN_KEYS:
            if key in ss_conn:
                s_conn[key] = ss_conn[key]
            elif key in s_conn:
                # Owner has this key but non-owner doesn't —
                # remove it so the owner's path doesn't leak.
                del s_conn[key]
        server.connection_params = s_conn

        server.servergroup_id = sharedserver.servergroup_id
        server.username = sharedserver.username
        server.server_owner = sharedserver.server_owner
        server.password = sharedserver.password
        server.prepare_threshold = sharedserver.prepare_threshold
        server.passexec_cmd = sharedserver.passexec_cmd
        server.passexec_expiration = sharedserver.passexec_expiration
        server.kerberos_conn = sharedserver.kerberos_conn
        server.tags = sharedserver.tags
        server.post_connection_sql = sharedserver.post_connection_sql

        return server

    def get_servers(self, all_servers, hide_shared_server, gid):
        """
        This function creates list of servers which needs to display
        in browser tree
        :param all_servers:
        :param hide_shared_server:
        :param gid:
        :return: list of servers
        """
        servers = []
        for server in all_servers:
            if server.discovery_id and \
                not server.shared and \
                config.SERVER_MODE and \
                SharedServer.query.filter_by(
                    user_id=current_user.id,
                    osid=server.id).first() is not None \
                    and not hide_shared_server:
                continue

            if _is_non_owner(server):

                shared_server = self.get_shared_server(server, gid)

                if hide_shared_server:
                    # Don't include shared server if hide shared server is
                    # set to true.
                    continue

                server = self.get_shared_server_properties(server,
                                                           shared_server)
            servers.append(server)

        return servers

    def has_tag(self, server, object_filters):
        try:
            # No tags filter, show all
            if len(object_filters['tags']) == 0:
                return True

            # No tags on server, don't show
            if server.tags is None or len(server.tags) == 0:
                return False

            # Check if any of the tag exists
            return any([t['text'] in object_filters['tags']
                        for t in server.tags])
        except Exception as _:
            return True

    @with_object_filters
    @pga_login_required
    def get_nodes(self, gid, object_filters):
        """Servers are exposed by engine roots, not directly by a group."""
        # Keep this registered module available for its menus and routes. The
        # engine_type module owns navigator enumeration.
        if False:  # pragma: no cover - retain generator protocol
            yield None

    def engine_nodes(self, gid, engine_id, parent_id):
        """Yield registered servers belonging to one logical engine root."""
        from pgadmin.browser.server_groups.engine_types import (
            navigator_engine_id,
        )

        hide_shared_server = get_preferences()
        servers = get_user_server_query().filter(
            Server.servergroup_id == gid, Server.is_adhoc == 0)

        driver = DriverRegistry.get('psycopg3')
        servers = self.get_servers(servers, hide_shared_server, gid)
        # Favourites first (DM-CONN-08); the order within each group is kept.
        servers = sorted(
            servers, key=lambda candidate: not _is_favourite(candidate))

        for server in servers:
            connected = False
            manager = None
            errmsg = None
            was_connected = False
            in_recovery = None
            wal_paused = None
            server_type = 'pg'
            user_info = None

            profile = _cde_registration(server)
            if navigator_engine_id(profile['engine_id']) != engine_id:
                continue
            provider_endpoint = profile['workflow'] == 'provider_endpoint'
            embedded_endpoint = (
                provider_endpoint and
                profile.get('route_kind') == 'embedded_file'
            )
            local_endpoint = (
                embedded_endpoint or is_loopback_server(server.host)
            )
            verification_state = (
                _effective_verification_state(server)
                if provider_endpoint else 'legacy'
            )

            # A provider endpoint is not a PostgreSQL session.  Its runtime
            # state and children are owned by the provider contracts, so do
            # not ask the inherited psycopg connection manager to open it.
            if not provider_endpoint:
                try:
                    manager = driver.connection_manager(server.id)
                    conn = manager.connection()
                    was_connected = conn.wasConnected
                    connected = conn.connected()
                    if connected:
                        server_type = manager.server_type
                        user_info = manager.user_info
                except CryptKeyMissing:
                    # show the nodes at least even if not able to connect.
                    pass
                except Exception as e:
                    current_app.logger.exception(e)
                    errmsg = str(e)
            yield self.generate_browser_node(
                "%d" % (server.id),
                parent_id,
                server_display_name(
                    'localhost' if embedded_endpoint else server.host,
                    server.name,
                ),
                server_icon_and_background(
                    connected, manager, server,
                    verification_state if provider_endpoint else None,
                ),
                True,
                self.node_type,
                connected=connected,
                server_type=server_type,
                version=manager.version if manager is not None else None,
                db=manager.db if manager is not None else None,
                user=user_info,
                in_recovery=in_recovery,
                wal_pause=wal_paused,
                host=server.host,
                port=server.port,
                is_password_saved=bool(server.save_password),
                is_tunnel_password_saved=bool(server.tunnel_password),
                was_connected=was_connected,
                errmsg=errmsg,
                user_id=server.user_id,
                username=_effective_server_username(server, provider_endpoint),
                shared=server.shared,
                is_kerberos_conn=bool(server.kerberos_conn),
                gss_authenticated=(
                    manager.gss_authenticated
                    if manager is not None else False
                ),
                cloud_status=server.cloud_status,
                description=server.comment,
                connection_profile_name=server.name,
                cde_local_server=local_endpoint,
                cde_embedded_endpoint=embedded_endpoint,
                tags=_tags_with_favourite(server),
                cde_profile_id=profile['profile_id'],
                cde_endpoint=provider_endpoint,
                **_runtime_node_fields(server),
                cde_engine_id=engine_id,
                children_url=_server_children_url(gid, server.id),
                runtime_verification_state=verification_state,
                cde_context_actions=(
                    endpoint_context_actions(
                        profile, verification_state,
                        is_password_saved=bool(server.save_password),
                        tunnel_password_saved=bool(server.tunnel_password),
                        can_manage=not _is_non_owner(server),
                        runtime_version=_runtime_node_fields(server)[
                            'verified_runtime_version'],
                        favourite=_is_favourite(server),
                    ) if provider_endpoint else None
                ),
                cde_favourite=_is_favourite(server),
            )

    @property
    def jssnippets(self):
        return []

    @property
    def csssnippets(self):
        """
        Returns a snippet of css to include in the page
        """
        snippets = [render_template("css/servers.css")]

        for submodule in self.submodules:
            snippets.extend(submodule.csssnippets)

        for st in ServerType.types():
            snippets.extend(st.csssnippets)

        return snippets

    def register(self, app, options):
        """
        Override the default register function to automagically register
        sub-modules at once.
        """
        driver = get_driver(PG_DEFAULT_DRIVER, app)
        app.jinja_env.filters['qtLiteral'] = driver.qtLiteral
        app.jinja_env.filters['qtIdent'] = driver.qtIdent
        app.jinja_env.filters['qtTypeIdent'] = driver.qtTypeIdent
        app.jinja_env.filters['hasAny'] = has_any

        from .ppas import PPAS

        from .databases import blueprint as module
        self.submodules.append(module)

        from .pgagent import blueprint as module
        self.submodules.append(module)

        from .resource_groups import blueprint as module
        self.submodules.append(module)

        from .roles import blueprint as module
        self.submodules.append(module)

        from .tablespaces import blueprint as module
        self.submodules.append(module)

        from .directories import blueprint as module
        self.submodules.append(module)

        from .replica_nodes import blueprint as module
        self.submodules.append(module)

        from .pgd_replication_groups import blueprint as module
        self.submodules.append(module)

        super().register(app, options)

    # We do not have any preferences for server node.
    def register_preferences(self):
        """
        register_preferences
        Override it so that - it does not register the show_node preference for
        server type.
        """
        ServerType.register_preferences()

    def get_exposed_url_endpoints(self):
        return ['NODE-server.connect_id']

    @staticmethod
    def create_shared_server(data, gid):
        """
        Create shared server
        :param data:
        :param gid:
        :return: None
        """

        shared_server = None
        try:
            db.session.rollback()
            user = User.query.filter_by(id=data.user_id).first()

            # Strip owner's sensitive file paths from
            # connection_params — each user should configure
            # their own SSL/passfile paths.
            safe_conn_params = {}
            if data.connection_params:
                safe_conn_params = {
                    k: v for k, v in
                    data.connection_params.items()
                    if k not in SENSITIVE_CONN_KEYS
                }

            shared_server = SharedServer(
                osid=data.id,
                user_id=current_user.id,
                server_owner=user.username,
                servergroup_id=gid,
                name=data.name,
                host=data.host,
                port=data.port,
                maintenance_db=data.maintenance_db,
                username=data.shared_username,
                save_password=0,
                comment=None,
                role=data.role,
                bgcolor=data.bgcolor if data.bgcolor else None,
                fgcolor=data.fgcolor if data.fgcolor else None,
                service=data.service if data.service else None,
                use_ssh_tunnel=data.use_ssh_tunnel,
                tunnel_host=data.tunnel_host,
                tunnel_port=data.tunnel_port
                if data.tunnel_port else 22,
                tunnel_username=None,
                tunnel_authentication=0,
                tunnel_identity_file=None,
                tunnel_keep_alive=data.tunnel_keep_alive
                if data.tunnel_keep_alive else 0,
                tunnel_prompt_password=0,
                shared=True,
                connection_params=safe_conn_params,
                prepare_threshold=data.prepare_threshold,
                passexec_cmd=None,
                passexec_expiration=None,
                kerberos_conn=False,
                tags=None,
                post_connection_sql=None
            )
            db.session.add(shared_server)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            raise e

    @staticmethod
    def get_shared_server(server, gid):
        """
        Return the SharedServer record for the current user,
        creating one lazily if it doesn't exist.  The unique
        constraint on (osid, user_id) prevents duplicates from
        concurrent requests.
        :param server:
        :param gid:
        :return: shared_server (never None)
        :raises: Exception if SharedServer cannot be created
        """
        shared_server = SharedServer.query.filter_by(
            user_id=current_user.id,
            osid=server.id).first()

        if shared_server is None:
            try:
                ServerModule.create_shared_server(
                    server, int(gid))
            except IntegrityError:
                # Unique constraint violation from a concurrent
                # request — the record now exists.
                db.session.rollback()

            shared_server = SharedServer.query.filter_by(
                user_id=current_user.id,
                osid=server.id).first()

        if shared_server is None:
            raise Exception(
                "Failed to create shared server record "
                "for server {0}".format(server.id))

        return shared_server


class ServerMenuItem(MenuItem):
    def __init__(self, **kwargs):
        kwargs.setdefault("type", ServerModule.node_type)
        super().__init__(**kwargs)


blueprint = ServerModule(__name__)


class ServerNode(PGChildNodeView):
    node_type = ServerModule._NODE_TYPE
    node_label = "Server"

    parent_ids = [{'type': 'int', 'id': 'gid'}]
    ids = [{'type': 'int', 'id': 'sid'}]
    operations = dict({
        'obj': [
            {'get': 'properties', 'delete': 'delete', 'put': 'update'},
            {'get': 'list', 'post': 'create'}
        ],
        'nodes': [{'get': 'node'}, {'get': 'nodes'}],
        'sql': [{'get': 'sql'}],
        'msql': [{'get': 'modified_sql'}],
        'stats': [{'get': 'statistics'}],
        'dependency': [{'get': 'dependencies'}],
        'dependent': [{'get': 'dependents'}],
        'children': [{'get': 'children'}],
        'supported_servers.js': [{}, {}, {'get': 'supported_servers'}],
        'endpoint_profiles.js': [{}, {}, {'get': 'endpoint_profiles'}],
        'reload':
            [{'get': 'reload_configuration'}],
        'restore_point':
            [{'post': 'create_restore_point'}],
        'connect': [{
            'get': 'connect_status', 'post': 'connect', 'delete': 'disconnect'
        }],
        'verify_endpoint': [{'post': 'verify_endpoint'}],
        'provider_tree': [{'put': 'provider_tree'}],
        'environment_tag': [{'put': 'environment_tag'}],
        'cde_database_connect': [{'post': 'cde_database_connect'}],
        'cde_routes': [{
            'get': 'cde_routes', 'post': 'cde_routes',
            'put': 'cde_routes', 'delete': 'cde_routes',
        }],
        'cde_workspace': [{
            'get': 'cde_workspace', 'post': 'cde_workspace'
        }],
        'change_password': [{'post': 'change_password'}],
        'wal_replay': [{
            'delete': 'pause_wal_replay', 'put': 'resume_wal_replay'
        }],
        'check_pgpass': [{'get': 'check_pgpass'}],
        'clear_saved_password': [{'put': 'clear_saved_password'}],
        'clear_sshtunnel_password': [{'put': 'clear_sshtunnel_password'}],
    })

    def children(self, gid, sid):
        """Route provider endpoints to the common Resource Explorer."""
        server = get_server(sid)
        profile = _cde_registration(server) if server is not None else None
        if server is not None and profile[
            'workflow'
        ] == 'provider_endpoint':
            if _is_non_owner(server):
                return forbidden(errormsg=gettext(
                    'Only the endpoint owner can browse its resources.'
                ))
            try:
                endpoint_service = endpoint_service_for_app(current_app)
                catalog = endpoint_service.database_catalog(server)
                is_verified = (
                    endpoint_service.effective_verification_state(server) ==
                    'verified'
                )
                visual_admin = None
                if is_verified:
                    try:
                        context, _endpoint, _root = endpoint_service.workspace(
                            server, database_target_id=None
                        )
                    except Exception:
                        try:
                            context, _endpoint, _root = endpoint_service.workspace(
                                server
                            )
                        except Exception:
                            context = None
                    if context is not None:
                        try:
                            binding = endpoint_service.provider_registry.resolve(
                                context
                            )
                            describe_admin = getattr(
                                binding.instance, 'visual_admin_descriptor', None
                            )
                            visual_admin = (
                                describe_admin()
                                if callable(describe_admin) else None
                            )
                        except Exception:
                            visual_admin = None
                nodes = _cde_database_nodes(
                    gid, sid, profile, catalog,
                    runtime_version=_runtime_node_fields(server)[
                        'verified_runtime_version'],
                    native_create_kinds=_native_create_kinds(
                        visual_admin, engine_id=profile['engine_id']
                    ),
                    server_verified=is_verified,
                )
                if is_verified:
                    nodes.extend(_endpoint_server_security_groups(
                        gid, sid, profile, server, visual_admin
                    ))
                return make_json_response(data=nodes)
            except (SecretAccessError, RelationalCredentialError):
                return make_json_response(
                    status=401,
                    success=0,
                    errormsg=gettext(
                        'Endpoint credentials are required to open this '
                        'provider workspace.'
                    ),
                    info='CREDENTIAL_REQUIRED',
                    data={'code': 'CREDENTIAL_REQUIRED', 'gid': gid, 'sid': sid},
                )
            except (EndpointRegistrationError,
                    ProviderNavigatorError) as exc:
                return make_json_response(
                    status=409, success=0, errormsg=str(exc)
                )
            except Exception:
                current_app.logger.exception(
                    'ScratchBird Studio database navigator request failed'
                )
                return make_json_response(
                    status=502, success=0,
                    errormsg=gettext(
                        'The endpoint database navigator is unavailable.'
                    ),
                )
        if server is not None and provider_tree_enabled(server):
            provider_nodes = self._provider_tree_children(
                gid, sid, server, profile)
            if provider_nodes is not None:
                return provider_nodes
        return super().children(gid=gid, sid=sid)

    def _provider_tree_children(self, gid, sid, server, profile):
        """Serve a preserved PostgreSQL server through the provider tree.

        Owner decision 2026-11-10 (M2, option 1): the registration keeps
        the inherited Connect, driver and tools; only the branch below
        the server changes. The inherited connect runs before expansion,
        so an unconnected server falls back to the inherited tree rather
        than failing. Database nodes are the preserved-PostgreSQL
        catalog's targets (``postgresql-database:<oid>``), and their
        children come from the shared workspace navigator, which already
        serves preserved PostgreSQL by OID.
        """
        from pgadmin.cdeadmin.providers.postgresql.support_policy import (
            public_version,
        )
        if _is_non_owner(server):
            return None
        manager = DriverRegistry.get('psycopg3').connection_manager(sid)
        if not manager.connection().connected():
            return None
        try:
            endpoint_service = endpoint_service_for_app(current_app)
            catalog = endpoint_service.database_catalog(server)
            visual_admin = None
            try:
                context, _endpoint, _root = endpoint_service.workspace(server)
                binding = endpoint_service.provider_registry.resolve(context)
                describe_admin = getattr(
                    binding.instance, 'visual_admin_descriptor', None)
                visual_admin = (describe_admin()
                                if callable(describe_admin) else None)
            except Exception:
                visual_admin = None
            nodes = _cde_database_nodes(
                gid, sid, profile, catalog,
                runtime_version=public_version(manager.version),
                native_create_kinds=_native_create_kinds(visual_admin),
            )
            # M3 (2026-11-11): the inherited tree's server-level
            # collections, served by the provider navigator at server scope.
            nodes.extend(_provider_tree_server_groups(
                gid, sid, profile, server, manager))
            return make_json_response(data=nodes)
        except (EndpointRegistrationError, ProviderNavigatorError) as exc:
            return make_json_response(
                status=409, success=0, errormsg=str(exc))

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def environment_tag(self, gid, sid):
        """Set or clear this connection's environment tag (foundation F6)."""
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the server owner can set its environment tag.'))
        data = request.form if request.form else json.loads(
            request.data or '{}')
        try:
            stored = set_environment_tag(server, data.get('tag'))
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            return bad_request(str(exc))
        return make_json_response(
            success=1,
            info=gettext('The environment tag is now %s.') % stored
            if stored else gettext('The environment tag was cleared.'),
            data={'cde_environment_tag': stored})

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def provider_tree(self, gid, sid):
        """Choose the provider or the inherited tree for this server."""
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the server owner can choose its object tree.'))
        data = request.form if request.form else json.loads(
            request.data or '{}')
        enabled = data.get('enabled')
        if isinstance(enabled, str):
            enabled = enabled.lower() in {'true', '1', 'yes'}
        try:
            stored = set_provider_tree(server, bool(enabled))
            db.session.commit()
        except ValueError as exc:
            db.session.rollback()
            return bad_request(str(exc))
        return make_json_response(
            success=1,
            info=gettext('This server now uses the provider tree.')
            if stored else
            gettext('This server now uses the inherited object tree.'),
            data={'cde_provider_tree': stored})

    @pga_login_required
    def cde_database_connect(self, gid, sid):
        """Connect one database of a preserved PostgreSQL server.

        The provider tree browses a database through the inherited
        connection manager, so a database other than the one the server
        connected to needs its own session first. This is the inherited
        per-database connect, addressed by the provider database target.
        """
        from pgadmin.cdeadmin.providers.postgresql.connection_target import (
            database_oid,
        )
        from pgadmin.cdeadmin.endpoints.service import EndpointService
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the server owner can connect its databases.'))
        if not EndpointService._is_preserved_postgresql(server):
            return bad_request(gettext(
                'Only a PostgreSQL registration connects databases this way.'))
        data = request.form if request.form else json.loads(
            request.data or '{}')
        try:
            did = database_oid(data.get('database_target_id'))
        except ValueError as exc:
            return bad_request(str(exc))
        if did is None:
            return bad_request(gettext('A database target is required.'))
        try:
            result = endpoint_service_for_app(current_app).connect_postgresql_database(
                server, did)
        except EndpointRegistrationError as exc:
            return make_json_response(status=409, success=0, errormsg=str(exc))
        except RuntimeError as exc:
            return internal_server_error(errormsg=str(exc))
        return make_json_response(
            success=1, info=gettext('Database connected.'), data=result)

    def update_connection_parameter(self, data, server, sharedserver=None):
        """
        This function is used to update the connection parameters.
        """
        if 'connection_params' in data and \
                hasattr(server, 'connection_params'):
            # For shared servers accessed by non-owners, apply changes
            # to the SharedServer's connection_params (a copy) so we
            # don't mutate the owner's Server record in-place.
            if sharedserver is not None and \
                    server.shared and \
                    server.user_id != current_user.id:
                existing_conn_params = dict(
                    sharedserver.connection_params or {})
            else:
                existing_conn_params = getattr(
                    server, 'connection_params')
            new_conn_params = data['connection_params']
            if 'deleted' in new_conn_params:
                for item in new_conn_params['deleted']:
                    if item['name'] in existing_conn_params:
                        del existing_conn_params[item['name']]
            if 'added' in new_conn_params:
                for item in new_conn_params['added']:
                    existing_conn_params[item['name']] = item['value']
            if 'changed' in new_conn_params:
                for item in new_conn_params['changed']:
                    existing_conn_params[item['name']] = item['value']

            data['connection_params'] = existing_conn_params

    @staticmethod
    def update_tags(data, server):
        """
        This function is used to update tags
        """
        old_tags = getattr(server, 'tags', [])
        # add old_text for comparison
        old_tags = [{**tag, 'old_text': tag['text']}
                    for tag in old_tags] if old_tags is not None else []
        new_tags_info = data.get('tags', None)

        def update_tag(tags, changed):
            for i, item in enumerate(tags):
                if item['old_text'] == changed['old_text']:
                    item = {**item, **changed}
                    tags[i] = item
                    break

        if new_tags_info:
            deleted_ids = [t['old_text']
                           for t in new_tags_info.get('deleted', [])]
            if len(deleted_ids) > 0:
                old_tags = [
                    t for t in old_tags if t['old_text'] not in deleted_ids
                ]

            for item in new_tags_info.get('changed', []):
                update_tag(old_tags, item)

            for item in new_tags_info.get('added', []):
                old_tags.append(item)

            # remove the old_text key
            data['tags'] = [
                {k: v for k, v in tag.items()
                 if k != 'old_text'} for tag in old_tags
            ]

    @pga_login_required
    def nodes(self, gid):
        res = []
        """
        Return a JSON document listing the servers under this server group
        for the user.
        """
        servers = get_user_server_query().filter(
            Server.servergroup_id == gid, Server.is_adhoc == 0)

        driver = get_driver(PG_DEFAULT_DRIVER)

        for server in servers:
            if _is_non_owner(server):
                shared_server = ServerModule.get_shared_server(server, gid)
                server = \
                    ServerModule.get_shared_server_properties(server,
                                                              shared_server)
            profile = _cde_registration(server)
            provider_endpoint = profile['workflow'] == 'provider_endpoint'
            manager = None
            conn = None
            connected = False
            if not provider_endpoint:
                manager = driver.connection_manager(server.id)
                conn = manager.connection()
                connected = conn.connected()
            credential_values = {}
            verification_state = (
                _effective_verification_state(server)
                if provider_endpoint else 'legacy'
            )
            errmsg = None
            in_recovery = None
            wal_paused = None
            server_type = 'pg'
            if connected:
                server_type = manager.server_type
                status, result, in_recovery, wal_paused =\
                    recovery_state(conn, manager.version)
                if not status:
                    connected = False
                    manager.release()
                    errmsg = "{0} : {1}".format(server.name, result)

            res.append(
                self.blueprint.generate_browser_node(
                    "%d" % (server.id),
                    _cde_navigator_parent(profile),
                    server.name,
                    server_icon_and_background(
                        connected, manager, server,
                        verification_state if provider_endpoint else None,
                    ),
                    True,
                    self.node_type,
                    connected=connected,
                    server_type=server_type,
                    version=manager.version if manager is not None else None,
                    db=manager.db if manager is not None else None,
                    host=server.host,
                    user=manager.user_info if connected and manager is not None else None,
                    in_recovery=in_recovery,
                    wal_pause=wal_paused,
                    is_password_saved=bool(server.save_password),
                    is_tunnel_password_saved=bool(server.tunnel_password),
                    errmsg=errmsg,
                    username=server.username,
                    shared=server.shared,
                    cde_profile_id=profile['profile_id'],
                    cde_endpoint=provider_endpoint,
                    **_runtime_node_fields(server),
                    runtime_verification_state=verification_state,
                    cde_engine_id=profile['engine_id'],
                    cde_context_actions=_cde_endpoint_actions(
                        server, profile
                    ),
                    is_kerberos_conn=bool(server.kerberos_conn),
                    gss_authenticated=(
                        False if provider_endpoint or manager is None
                        else manager.gss_authenticated
                    ),
                    description=server.comment,
                    tags=server.tags
                )
            )

        if not len(res):
            return gone(errormsg=gettext(
                'The specified server group with id# {0} could not be found.'
            ))

        return make_json_response(result=res)

    @pga_login_required
    def node(self, gid, sid):
        """Return a JSON document listing the server groups for the user"""
        server = get_server(sid)

        if server is None:
            return make_json_response(
                status=410,
                success=0,
                errormsg=gettext(
                    "Could not find the server with id# {0}."
                ).format(sid)
            )

        if _is_non_owner(server):
            shared_server = ServerModule.get_shared_server(server, gid)
            server = ServerModule.get_shared_server_properties(server,
                                                               shared_server)

        profile = _cde_registration(server)
        provider_endpoint = profile['workflow'] == 'provider_endpoint'
        manager = None
        conn = None
        connected = False
        if not provider_endpoint:
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(
                server.id
            )
            conn = manager.connection()
            connected = conn.connected()
        verification_state = (
            _effective_verification_state(server)
            if provider_endpoint else 'legacy'
        )
        errmsg = None
        in_recovery = None
        wal_paused = None
        if connected:
            try:
                status, result, in_recovery, wal_paused =\
                    recovery_state(conn, manager.version)

                if not status:
                    connected = False
                    manager.release()
                    errmsg = "{0} : {1}".format(server.name, result)

            except ConnectionLost:
                connected = False
                manager.release()

        return make_json_response(
            result=self.blueprint.generate_browser_node(
                "%d" % (server.id),
                _cde_navigator_parent(profile),
                server.name,
                server_icon_and_background(
                    connected, manager, server,
                    verification_state if provider_endpoint else None,
                ),
                True,
                self.node_type,
                connected=connected,
                server_type=manager.server_type if connected and manager is not None else 'pg',
                version=manager.version if manager is not None else None,
                db=manager.db if manager is not None else None,
                user=manager.user_info if connected and manager is not None else None,
                in_recovery=in_recovery,
                wal_pause=wal_paused,
                host=server.host,
                is_password_saved=bool(server.save_password),
                is_tunnel_password_saved=True
                if server.tunnel_password is not None else False,
                errmsg=errmsg,
                shared=server.shared,
                cde_profile_id=profile['profile_id'],
                cde_endpoint=provider_endpoint,
                **_runtime_node_fields(server),
                runtime_verification_state=verification_state,
                cde_engine_id=profile['engine_id'],
                # On the provider tree the server node carries descriptor
                # operations of its own (M6): an empty action list marks it
                # as a provider context node for the client menu.
                cde_context_actions=(
                    _cde_endpoint_actions(server, profile)
                    if _cde_endpoint_actions(server, profile) is not None
                    else ([] if provider_tree_enabled(server) else None)),
                username=server.username,
                is_kerberos_conn=bool(server.kerberos_conn),
                gss_authenticated=(
                    False if provider_endpoint or manager is None
                    else manager.gss_authenticated
                ),
                tags=server.tags
            ),
        )

    def delete_shared_server(self, gid, osid, user_id=None):
        """
        Delete SharedServer records for a given original server.
        :param gid: Server group ID
        :param osid: Original server ID
        :param user_id: If set, only delete for this user.
            If None, delete for ALL users (owner unshare/delete).
        """
        try:
            filters = dict(servergroup_id=gid, osid=osid)
            if user_id is not None:
                filters['user_id'] = user_id
            shared_server = SharedServer.query.filter_by(
                **filters)
            for s in shared_server:
                get_driver(PG_DEFAULT_DRIVER).delete_manager(s.id)
                db.session.delete(s)
            db.session.commit()

        except Exception as e:
            current_app.logger.exception(e)
            return make_json_response(
                success=0,
                errormsg=str(e))

    @pga_login_required
    def delete(self, gid, sid):
        """Delete a server node in the settings database."""
        servers = Server.query.filter_by(user_id=current_user.id, id=sid)
        managed = servers.first()
        if managed is not None and _cde_registration(managed)['engine_id'] == 'mysql':
            return make_json_response(status=409, success=0, errormsg=gettext(
                'Use this MySQL endpoint\'s Remove connection profile form.'))
        server_name = None

        # TODO:: A server, which is connected, cannot be deleted
        if servers is None:
            return make_json_response(
                status=410,
                success=0,
                errormsg=gettext(
                    'The specified server could not be found.\n'
                    'Does the user have permission to access the '
                    'server?'
                )
            )
        else:
            try:
                for s in servers:
                    server_name = s.name
                    get_driver(PG_DEFAULT_DRIVER).delete_manager(s.id)
                    db.session.delete(s)
                db.session.commit()
                self.delete_shared_server(gid, sid)
                QueryHistory.clear_history(current_user.id, sid)

            except Exception as e:
                current_app.logger.exception(e)
                return make_json_response(
                    success=0,
                    errormsg=str(e))

        return make_json_response(success=1,
                                  info=gettext("Server deleted"))

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def update(self, gid, sid):
        """Update the server settings"""
        server = get_server(sid)
        sharedserver = None

        if server is None:
            return make_json_response(
                status=410,
                success=0,
                errormsg=gettext("Could not find the required server.")
            )

        if _cde_registration(server)['engine_id'] == 'mysql':
            return make_json_response(status=409, success=0, errormsg=gettext(
                'Use this MySQL endpoint\'s Edit connection profile form.'))

        if config.SERVER_MODE and server.shared and \
                server.user_id != current_user.id:
            sharedserver = ServerModule.get_shared_server(server, gid)

        # Not all parameters can be modified, while the server is connected
        config_param_map = {
            'name': 'name',
            'host': 'host',
            'port': 'port',
            'db': 'maintenance_db',
            'username': 'username',
            'password': 'password',
            'save_password': 'save_password',
            'gid': 'servergroup_id',
            'comment': 'comment',
            'role': 'role',
            'db_res': 'db_res',
            'db_res_type': 'db_res_type',
            'passexec_cmd': 'passexec_cmd',
            'passexec_expiration': 'passexec_expiration',
            'bgcolor': 'bgcolor',
            'fgcolor': 'fgcolor',
            'service': 'service',
            'use_ssh_tunnel': 'use_ssh_tunnel',
            'tunnel_host': 'tunnel_host',
            'tunnel_port': 'tunnel_port',
            'tunnel_username': 'tunnel_username',
            'tunnel_authentication': 'tunnel_authentication',
            'tunnel_identity_file': 'tunnel_identity_file',
            'tunnel_prompt_password': 'tunnel_prompt_password',
            'tunnel_keep_alive': 'tunnel_keep_alive',
            'shared': 'shared',
            'shared_username': 'shared_username',
            'kerberos_conn': 'kerberos_conn',
            'connection_params': 'connection_params',
            'prepare_threshold': 'prepare_threshold',
            'tags': 'tags',
            'post_connection_sql': 'post_connection_sql'
        }

        disp_lbl = {
            'name': gettext('name'),
            'port': gettext('Port'),
            'db': gettext('Maintenance database'),
            'username': gettext('Username'),
            'comment': gettext('Comments'),
            'role': gettext('Role')
        }

        data = request.form if request.form else json.loads(
            request.data
        )
        endpoint_registration = _cde_registration(server)
        provider_endpoint = (
            endpoint_registration['workflow'] == 'provider_endpoint'
        )
        embedded_endpoint = (
            endpoint_registration.get('route_kind') == 'embedded_file'
        )
        route_fields_changed = any(
            key.startswith('cde_route_') for key in data
        )
        secret_fields_changed = any(
            key.startswith('cde_secret_') and data.get(key) not in {None, ''}
            for key in data
        )
        requested_profile = data.get('cde_profile_id')
        if requested_profile is not None and (
            requested_profile != endpoint_registration['profile_id']
        ):
            return bad_request(errormsg=gettext(
                'An endpoint engine profile cannot be changed after '
                'registration.'
            ))
        if provider_endpoint and any((
            data.get('service'), data.get('use_ssh_tunnel'),
            data.get('shared'),
        )):
            return bad_request(errormsg=gettext(
                'Provider endpoints do not yet admit service, SSH tunnel, '
                'or shared-server registration.'
            ))

        if 'db_res' in data and isinstance(data['db_res'], list):
            data['db_res'] = ','.join(data['db_res'])

        # Update connection parameter if any.
        self.update_connection_parameter(data, server, sharedserver)
        self.update_tags(data, sharedserver or server)

        if 'connection_params' in data and \
            'hostaddr' in data['connection_params'] and \
                not is_valid_ipaddress(data['connection_params']['hostaddr']):
            return make_json_response(
                success=0,
                status=400,
                errormsg=gettext('Not a valid Host address')
            )

        # remove the shared username if shared is updated to False
        if 'shared' in data and data['shared'] is False:
            data['shared_username'] = ''

        manager = None
        conn = None
        connected = False
        if not provider_endpoint:
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()
            connected = conn.connected()

        self._server_modify_disallowed_when_connected(
            connected, data, disp_lbl)

        typed_credential_kinds = None
        submitted_credentials = {}
        if provider_endpoint and endpoint_registration.get('secret_fields'):
            route_model = min(
                server.endpoint_profile.routes,
                key=lambda item: item.priority,
                default=None,
            )
            if route_model is None:
                return make_json_response(
                    success=0,
                    errormsg=gettext('Endpoint route is unavailable.')
                )
            try:
                prospective_route = provider_route_options(
                    endpoint_registration, data,
                    json.loads(route_model.configuration),
                )
                submitted_credentials = provider_secret_values(
                    endpoint_registration, prospective_route, data,
                    require_all=False,
                )
                stored_credentials = {}
                if server.password:
                    _present, crypt_key = get_crypt_key()
                    protected_value = decrypt(server.password, crypt_key)
                    try:
                        stored_credentials = decode_credential_bundle(
                            protected_value
                        )
                    except SecretAccessError:
                        primary = next((
                            field for field in active_secret_fields(
                                endpoint_registration, prospective_route
                            ) if field['primary']
                        ), None)
                        if primary is not None:
                            stored_credentials[primary['secret_kind']] = (
                                protected_value
                            )
                stored_credentials.update(submitted_credentials)
                active_kinds = {
                    field['secret_kind']
                    for field in active_secret_fields(
                        endpoint_registration, prospective_route
                    )
                }
                stored_credentials = {
                    kind: value for kind, value in stored_credentials.items()
                    if kind in active_kinds
                }
                if data.get('cde_verify_now'):
                    missing = [
                        field['label']
                        for field in active_secret_fields(
                            endpoint_registration, prospective_route
                        )
                        if field['required'] and field['secret_kind'] not in (
                            stored_credentials
                        )
                    ]
                    if missing:
                        raise EndpointRegistrationError(
                            'Required credentials are unavailable: ' +
                            ', '.join(missing)
                        )
            except (EndpointRegistrationError, ValueError) as exc:
                return bad_request(errormsg=str(exc))
            save_credentials = data.get(
                'save_password', bool(server.save_password)
            )
            data = dict(data)
            if save_credentials and stored_credentials:
                data['password'] = encode_credential_bundle(
                    stored_credentials
                )
                typed_credential_kinds = sorted(stored_credentials)
            elif data.get('save_password') is False or not save_credentials:
                if data.get('save_password') is False:
                    server.password = None
                typed_credential_kinds = (
                    sorted(stored_credentials)
                    if (server.password and stored_credentials) else []
                )

        idx = self._set_valid_attr_value(gid, data, config_param_map, server,
                                         sharedserver)

        if idx == 0 and not route_fields_changed and not secret_fields_changed:
            return make_json_response(
                success=0,
                errormsg=gettext('No parameters were changed.')
            )

        # tags is JSON type, sqlalchemy sometimes will not detect change
        if 'tags' in data:
            flag_modified(sharedserver or server, 'tags')

        if provider_endpoint:
            route = min(
                server.endpoint_profile.routes,
                key=lambda item: item.priority,
                default=None,
            )
            if route is None:
                return make_json_response(
                    success=0,
                    errormsg=gettext('Endpoint route is unavailable.')
                )
            try:
                existing_route = json.loads(route.configuration)
            except (TypeError, ValueError):
                existing_route = {}
            connection_timeout = (server.connection_params or {}).get(
                'connect_timeout', 10
            )
            if embedded_endpoint:
                database = os.path.realpath(server.maintenance_db)
                route_value = {
                    'database': database,
                    'filesystem_root': os.path.dirname(database),
                    'database_create_root': os.path.dirname(database),
                }
                try:
                    route_value = provider_route_options(
                        endpoint_registration, data, route_value
                    )
                except EndpointRegistrationError as exc:
                    db.session.rollback()
                    return bad_request(errormsg=str(exc))
            else:
                try:
                    route_value = provider_route_options(
                        endpoint_registration, data, existing_route
                    )
                    if typed_credential_kinds:
                        route_value['credential_kinds'] = (
                            typed_credential_kinds
                        )
                    elif typed_credential_kinds == []:
                        route_value.pop('credential_kinds', None)
                except EndpointRegistrationError as exc:
                    db.session.rollback()
                    return bad_request(errormsg=str(exc))
                route_value.update({
                    'host': server.host,
                    'port': server.port,
                    'user': _effective_server_username(server, True),
                    'database': server.maintenance_db,
                    'connection_timeout': connection_timeout,
                })
            route.configuration = json.dumps(
                route_value, sort_keys=True, separators=(',', ':')
            )
            if any(
                field in data
                for field in (
                    'host', 'port', 'username', 'db', 'password',
                    'connection_params',
                )
            ) or route_fields_changed or secret_fields_changed:
                server.endpoint_profile.profile_generation = str(uuid.uuid4())
                server.endpoint_profile.runtime_identity.verification_state = (
                    'stale'
                )

        try:
            db.session.commit()
            if (
                provider_endpoint and not embedded_endpoint and
                isinstance(data.get('db'), str) and data['db'].strip()
            ):
                submitted_db = data['db'].strip()
                endpoint_service_for_app(
                    current_app
                ).retain_registered_database(server, {
                    'database': submitted_db,
                    'display_name': submitted_db.rsplit('/', 1)[-1],
                })
        except Exception as e:
            current_app.logger.exception(e)
            return make_json_response(
                success=0,
                errormsg=str(e)
            )

        verify_warning = None
        if provider_endpoint and data.get('cde_verify_now'):
            transient_secret = (
                None if server.password is not None else (
                    submitted_credentials or data.get('password')
                )
            )
            if server.password is not None or transient_secret:
                try:
                    endpoint_service_for_app(current_app).verify_server(
                        server, transient_secret
                    )
                except EndpointRegistrationError as exc:
                    verify_warning = str(exc)

        # When server is connected, we don't require to update the connection
        # manager. Because - we don't allow to change any of the parameters,
        # which will affect the connections.
        if not provider_endpoint and conn is not None and not conn.connected():
            manager.update(server)
            # Suppress passexec for non-owners so the manager
            # never holds the owner's password-exec command.
            if _is_non_owner(server):
                manager.passexec = None

        payload = dict(
            node=self.blueprint.generate_browser_node(
                "%d" % (server.id),
                _cde_navigator_parent(_cde_registration(server)),
                server.name,
                server_icon_and_background(
                    connected, manager, sharedserver,
                    (
                        _effective_verification_state(server)
                        if provider_endpoint else None
                    ),
                )
                if _is_non_owner(server)
                else server_icon_and_background(
                    connected, manager, server,
                    (
                        _effective_verification_state(server)
                        if provider_endpoint else None
                    ),
                ),
                True,
                self.node_type,
                connected=connected,
                cde_profile_id=endpoint_registration['profile_id'],
                cde_endpoint=provider_endpoint,
                **_runtime_node_fields(server),
                runtime_verification_state=(
                    _effective_verification_state(server)
                    if provider_endpoint else 'legacy'
                ),
                cde_engine_id=endpoint_registration['engine_id'],
                cde_context_actions=_cde_endpoint_actions(
                    server, endpoint_registration
                ),
                shared=server.shared,
                user_id=server.user_id,
                user=manager.user_info if connected and manager is not None else None,
                server_type='pg',  # default server type
                username=server.username,
                role=server.role,
                is_password_saved=bool(server.save_password),
                description=server.comment,
                tags=(sharedserver or server).tags
            )
        )
        if verify_warning:
            payload['info'] = verify_warning
        return jsonify(**payload)

    @staticmethod
    def _update_server_details(server, sharedserver,
                               config_param_map, arg, value):
        if value == '':
            value = None

        if _is_non_owner(server):
            setattr(sharedserver, config_param_map[arg], value)
        else:
            setattr(server, config_param_map[arg], value)

    def _set_valid_attr_value(self, gid, data, config_param_map, server,
                              sharedserver):

        idx = 0

        crypt_key_present, crypt_key = get_crypt_key()
        if not crypt_key_present:
            raise CryptKeyMissing

        # Fields that non-owners must never set on their
        # SharedServer — they enable command/SQL execution
        # or are owner-level concepts not on SharedServer.
        _owner_only_fields = frozenset({
            'passexec_cmd', 'passexec_expiration',
            'db_res', 'db_res_type',
        })

        for arg in config_param_map:
            if arg in data:
                # Non-owners cannot set dangerous fields.
                if _is_non_owner(server) and \
                        arg in _owner_only_fields:
                    continue
                value = data[arg]
                if arg == 'password':
                    value = encrypt(data[arg], crypt_key)
                # sqlite3 do not have boolean type so we need to
                # convert it manually to integer.
                # Only the owner may unshare — this deletes ALL
                # users' SharedServer records.
                if 'shared' in data and not data['shared'] \
                        and not _is_non_owner(server):
                    self.delete_shared_server(gid, server.id)
                if arg in ('sslcompression', 'use_ssh_tunnel',
                           'tunnel_authentication',
                           'kerberos_conn', 'shared'):
                    value = 1 if value else 0
                self._update_server_details(server, sharedserver,
                                            config_param_map, arg,
                                            value)
                idx += 1

        return idx

    def _server_modify_disallowed_when_connected(
            self, connected, data, disp_lbl):

        if connected:
            for arg in (
                    'db', 'role', 'service'
            ):
                if arg in data:
                    return forbidden(
                        errmsg=gettext(
                            "'{0}' cannot be modified "
                            "when the server is connected."
                        ).format(disp_lbl[arg])
                    )

    @pga_login_required
    @with_object_filters
    def list(self, gid, object_filters):
        """
        Return list of attributes of all servers.
        """
        servers = get_user_server_query().filter(
            Server.servergroup_id == gid,
            Server.is_adhoc == 0).order_by(Server.name)
        sg = get_server_group(gid)
        res = []

        driver = get_driver(PG_DEFAULT_DRIVER)

        for server in servers:
            if _is_non_owner(server):
                shared_server = ServerModule.get_shared_server(server, gid)
                server = \
                    ServerModule.get_shared_server_properties(server,
                                                              shared_server)
            manager = driver.connection_manager(server.id)
            conn = manager.connection()
            connected = conn.connected()
            profile = _cde_registration(server)
            provider_endpoint = profile['workflow'] == 'provider_endpoint'
            if provider_endpoint:
                connected = False

            res.append({
                'id': server.id,
                'name': server.name,
                'host': server.host,
                'port': server.port,
                'db': server.maintenance_db,
                'username': _effective_server_username(
                    server, provider_endpoint
                ),
                'gid': server.servergroup_id,
                'group-name': sg.name,
                'comment': server.comment,
                'role': server.role,
                'connected': connected,
                'version': manager.ver,
                'server_type': (
                    profile['experience_family'] if provider_endpoint
                    else manager.server_type if connected else 'pg'
                ),
                'cde_profile_id': profile['profile_id'],
                'cde_endpoint': provider_endpoint,
                'runtime_verification_state': (
                    _effective_verification_state(server)
                    if provider_endpoint else 'legacy'
                ),
                'db_res': get_db_restriction(server.db_res_type, server.db_res)
            })

        return ajax_response(
            response=res
        )

    @pga_login_required
    def properties(self, gid, sid):
        """Return list of attributes of a server"""

        server = get_server(sid)

        if server is None:
            return make_json_response(
                status=410,
                success=0,
                errormsg=self.not_found_error_msg()
            )
        server_owner = None
        sg = ServerGroup.query.filter_by(
            id=server.servergroup_id
        ).first()

        profile = _cde_registration(server)
        provider_endpoint = profile['workflow'] == 'provider_endpoint'
        manager = None
        if provider_endpoint:
            # Keep the inherited PostgreSQL-session flag separate from the
            # provider runtime verification state returned below.
            connected = False
            display_connection_str = None
        else:
            driver = get_driver(PG_DEFAULT_DRIVER)
            manager = driver.connection_manager(sid)
            conn = manager.connection()
            connected = conn.connected()
            display_connection_str = self.update_connection_string(
                manager, server)

        if _is_non_owner(server):
            shared_server = ServerModule.get_shared_server(server, gid)
            server = ServerModule.get_shared_server_properties(server,
                                                               shared_server)
            server_owner = server.server_owner

        use_ssh_tunnel = False
        tunnel_host = None
        tunnel_port = 22
        tunnel_username = None
        tunnel_authentication = False
        tunnel_keep_alive = 0
        connection_params = \
            convert_connection_parameter(server.connection_params)

        if server.use_ssh_tunnel:
            use_ssh_tunnel = bool(server.use_ssh_tunnel)
            tunnel_host = server.tunnel_host
            tunnel_port = server.tunnel_port
            tunnel_username = server.tunnel_username
            tunnel_authentication = bool(server.tunnel_authentication)
            tunnel_keep_alive = server.tunnel_keep_alive

        tags = None
        if server.tags is not None:
            tags = [{**tag, 'old_text': tag['text']}
                    for tag in server.tags]
        response = {
            'id': server.id,
            'name': server.name,
            'server_owner': server_owner,
            'user_id': server.user_id,
            'host': server.host,
            'port': server.port,
            'db': (server.maintenance_db if provider_endpoint else
                   initial_database(server)),
            'password': None if provider_endpoint else server.password,
            'save_password': server.save_password,
            'shared': server.shared if config.SERVER_MODE else None,
            'shared_username': server.shared_username
            if config.SERVER_MODE else None,
            'username': (
                _effective_server_username(server, provider_endpoint)
                if '_effective_server_username' in globals()
                else server.username
            ),
            'gid': str(server.servergroup_id),
            'group-name': sg.name if (sg and sg.name) else gettext('Servers'),
            'comment': server.comment,
            'role': server.role,
            'connected': connected,
            'version': 0 if provider_endpoint else manager.ver,
            'server_type': (
                profile['experience_family'] if provider_endpoint
                else manager.server_type if connected else 'pg'
            ),
            'cde_profile_id': profile['profile_id'],
            'cde_endpoint': provider_endpoint,
            'runtime_verification_state': (
                (
                    _effective_verification_state(server)
                    if '_effective_verification_state' in globals()
                    else server.endpoint_profile.runtime_identity.verification_state
                )
                if provider_endpoint else 'legacy'
            ),
            'bgcolor': server.bgcolor,
            'fgcolor': server.fgcolor,
            'db_res': get_db_restriction(server.db_res_type, server.db_res),
            'db_res_type': server.db_res_type,
            'passexec_cmd': server.passexec_cmd,
            'passexec_expiration': server.passexec_expiration,
            'service': server.service if server.service else None,
            'use_ssh_tunnel': use_ssh_tunnel,
            'tunnel_host': tunnel_host,
            'tunnel_port': tunnel_port,
            'tunnel_username': tunnel_username,
            'tunnel_identity_file': server.tunnel_identity_file
            if server.tunnel_identity_file else None,
            'tunnel_prompt_password': server.tunnel_prompt_password
            if server.tunnel_identity_file else 0,
            'tunnel_authentication': tunnel_authentication,
            'tunnel_keep_alive': tunnel_keep_alive,
            'kerberos_conn': bool(server.kerberos_conn),
            'gss_authenticated': (
                False if provider_endpoint else manager.gss_authenticated),
            'gss_encrypted': (
                False if provider_endpoint else manager.gss_encrypted),
            'cloud_status': server.cloud_status,
            'connection_params': connection_params,
            'connection_string': display_connection_str,
            'prepare_threshold': server.prepare_threshold,
            'tags': tags,
            'post_connection_sql': server.post_connection_sql,
        }

        if provider_endpoint:
            route_model = min(
                server.endpoint_profile.routes,
                key=lambda item: item.priority,
                default=None,
            )
            if route_model is not None:
                try:
                    route_value = json.loads(route_model.configuration)
                except (TypeError, ValueError):
                    route_value = {}
                response.update(provider_route_form_values(
                    profile, route_value
                ))

        return ajax_response(response)

    @staticmethod
    def update_connection_string(manager, server):
        # Get current connection info in dict.
        con_info = conninfo_to_dict(manager.display_connection_string)
        db_name = con_info['dbname'] if 'dbname' in con_info else None

        if 'host' in con_info and 'port' in con_info and 'user' in con_info:
            con_info.pop('host')
            con_info.pop('port')
            con_info.pop('user')

        # Create ordered dict to maintain the order of updated host, port,
        # dbname, user.
        con_info_ord = OrderedDict([('host', server.host),
                                    ('port', server.port),
                                    ('dbname', db_name),
                                    ('user', manager.user)])
        con_info_ord.update(con_info)
        display_conn_string = make_conninfo(**con_info_ord)
        return display_conn_string

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def create(self, gid):
        """Add a server node to the settings database"""
        required_args = ['name']

        data = request.form if request.form else json.loads(
            request.data
        )

        try:
            endpoint_registration = registration_profile(
                data.get('cde_profile_id')
            )
        except EndpointRegistrationError as exc:
            return bad_request(errormsg=str(exc))
        provider_endpoint = (
            endpoint_registration['workflow'] == 'provider_endpoint'
        )
        embedded_endpoint = (
            endpoint_registration.get('route_kind') == 'embedded_file'
        )
        registration_intent = data.get(
            'cde_registration_intent', 'endpoint'
        )
        if registration_intent not in {
            'endpoint', 'register_existing', 'create_database'
        }:
            return bad_request(errormsg=gettext(
                'The endpoint registration action is invalid.'
            ))
        if provider_endpoint and any((
            data.get('service'), data.get('use_ssh_tunnel'),
            data.get('shared'),
        )):
            return bad_request(errormsg=gettext(
                'Provider endpoints do not yet admit service, SSH tunnel, '
                'or shared-server registration.'
            ))

        # Loop through data and if found any value is blank string then
        # convert it to None as after porting into React, from frontend
        # '' blank string is coming as a value instead of null.
        for item in data:
            if data[item] == '':
                data[item] = None

        if embedded_endpoint and (
            not isinstance(data.get('db'), str) or
            not os.path.isabs(data['db'])
        ):
            return bad_request(errormsg=gettext(
                'An embedded endpoint requires an absolute database file.'
            ))
        if embedded_endpoint:
            database_path = os.path.realpath(data['db'])
            if registration_intent != 'create_database' and not (
                os.path.isfile(database_path)
            ):
                return bad_request(errormsg=gettext(
                    'The selected embedded database file does not exist.'
                ))
            if registration_intent == 'create_database':
                if os.path.exists(database_path):
                    return bad_request(errormsg=gettext(
                        'Create database will not overwrite an existing file.'
                    ))
                parent = os.path.dirname(database_path)
                if not os.path.isdir(parent):
                    return bad_request(errormsg=gettext(
                        'The parent directory for the database does not exist.'
                    ))
        targeting = endpoint_registration.get('database_targeting', {})
        explicit_embedded_create = (
            endpoint_registration['profile_id'] == 'firebird-embedded' and
            registration_intent == 'create_database')
        if explicit_embedded_create and not data.get('cde_verify_now'):
            return bad_request(errormsg=gettext(
                'Firebird embedded creation requires immediate verification.'
            ))
        if provider_endpoint and not embedded_endpoint and (
            registration_intent in {'register_existing', 'create_database'}
        ) and not data.get('db'):
            return bad_request(errormsg=gettext(
                'This database action requires a native database name or '
                'database file path.'
            ))
        if registration_intent == 'create_database' and (
            not embedded_endpoint and
            not targeting.get('create_and_activate')
        ):
            return bad_request(errormsg=gettext(
                'This provider does not admit database creation from '
                'server registration.'
            ))

        # Get enc key
        crypt_key_present, crypt_key = get_crypt_key()
        if not crypt_key_present:
            raise CryptKeyMissing

        # The registration form leaves the maintenance database empty (its descriptor default is
        # `postgres`, as psql does); fill it so a registration without a service is not refused.
        if (not provider_endpoint and not embedded_endpoint and
                data.get('db') is None and not data.get('service')):
            data['db'] = 'postgres'

        # Some fields can be provided with service file so they are optional
        generic_user_absent = False
        if provider_endpoint and not embedded_endpoint:
            required_args.extend(['host', 'port'])
            # The legacy username column: the descriptor server form sends
            # what the registration contract declares (owner direction
            # 2026-11-11, one registration path for every engine), so a
            # contract username fills it and an engine without one gets a
            # placeholder, as embedded endpoints do.
            if data.get('username') is None:
                # The route keeps no generic user in that case: a placeholder
                # there would read as a credential to the provider.
                generic_user_absent = True
                data['username'] = (
                    data.get('cde_route_username') or 'endpoint-profile')
            if endpoint_registration.get(
                'database_targeting', {}
            ).get('mode', 'required') == 'required':
                required_args.append('db')
        elif embedded_endpoint:
            required_args.append('db')
        elif 'service' in data and not data['service']:
            required_args.extend([
                'host',
                'port',
                'username',
            ])
            required_args.append('role')
            required_args.append('db')
        elif not provider_endpoint:
            required_args.append('db')
        for arg in required_args:
            if arg not in data or data[arg] is None:
                return make_json_response(
                    status=410,
                    success=0,
                    errormsg=gettext(
                        "Could not find the required parameter ({})."
                    ).format(arg)
                )

        # convert_connection_parameter() is bidirectional: list->dict for
        # save (frontend shape), dict->list for display (DB shape). Here
        # we want the storage shape (dict). If the input is already a
        # dict (e.g. from internal callers / tests that mimic stored
        # form), keep it as-is; otherwise assume frontend list shape and
        # convert.
        raw_params = data.get('connection_params', [])
        if isinstance(raw_params, dict):
            connection_params = raw_params
        else:
            connection_params = convert_connection_parameter(raw_params)

        if 'hostaddr' in connection_params and \
                not is_valid_ipaddress(connection_params['hostaddr']):
            return make_json_response(
                success=0,
                status=400,
                errormsg=gettext('Not a valid Host address')
            )

        # To check ssl configuration
        _, connection_params = check_ssl_fields(connection_params)
        # set the connection params again in the data
        if 'connection_params' in data:
            data['connection_params'] = connection_params

        server = None
        db_restriction = None
        if 'db_res' in data and isinstance(data['db_res'], list):
            db_restriction = ','.join(data['db_res'])
        elif 'db_res' in data and 'db_res_type' in data and \
                data['db_res_type'] == RESTRICTION_TYPE_SQL:
            db_restriction = data['db_res']

        try:
            server = Server(
                user_id=current_user.id,
                servergroup_id=data.get('gid', gid),
                name=data.get('name'),
                host=data.get('host', None),
                # A file-based endpoint (SQLite, DuckDB, embedded Firebird) has no
                # port, but the column is NOT NULL and checked to 1..65534: store
                # the smallest valid value as an unused placeholder.
                port=(data.get('port') if data.get('port') is not None
                      else 1),
                maintenance_db=data.get('db', None),
                username=(
                    'embedded-process' if embedded_endpoint
                    else data.get('username')
                ),
                save_password=1 if data.get('save_password', False) and
                config.ALLOW_SAVE_PASSWORD else 0,
                comment=data.get('comment', None),
                role=data.get('role', None),
                db_res=db_restriction,
                db_res_type=data.get('db_res_type', None),
                bgcolor=data.get('bgcolor', None),
                fgcolor=data.get('fgcolor', None),
                service=data.get('service', None),
                use_ssh_tunnel=1 if data.get('use_ssh_tunnel', False) else 0,
                tunnel_host=data.get('tunnel_host', None),
                tunnel_port=data.get('tunnel_port', 22),
                tunnel_username=data.get('tunnel_username', None),
                tunnel_authentication=1 if data.get('tunnel_authentication',
                                                    False) else 0,
                tunnel_identity_file=data.get('tunnel_identity_file', None),
                tunnel_prompt_password=1 if data.get('tunnel_prompt_password',
                                                     True) else 0,
                tunnel_keep_alive=data.get('tunnel_keep_alive', 0),
                shared=data.get('shared', None),
                shared_username=data.get('shared_username', None),
                passexec_cmd=data.get('passexec_cmd', None),
                passexec_expiration=data.get('passexec_expiration', None),
                kerberos_conn=1 if data.get('kerberos_conn', False) else 0,
                connection_params=connection_params,
                prepare_threshold=data.get('prepare_threshold', None),
                tags=data.get('tags', None),
                post_connection_sql=data.get('post_connection_sql', None)
            )
            if provider_endpoint:
                try:
                    if embedded_endpoint:
                        database = os.path.realpath(data.get('db'))
                        route_configuration = {
                            'database': database,
                            'filesystem_root': os.path.dirname(database),
                            'database_create_root': os.path.dirname(database),
                        }
                    else:
                        route_configuration = {
                            'host': data.get('host'),
                            'port': data.get('port'),
                            'user': (None if generic_user_absent
                                     else data.get('username')),
                            'database': (
                                None if registration_intent ==
                                'create_database' else data.get('db')
                            ),
                            'connection_timeout': connection_params.get(
                                'connect_timeout', 10
                            ),
                        }
                    route_configuration = provider_route_options(
                        endpoint_registration, data, route_configuration
                    )
                    credential_values = provider_secret_values(
                        endpoint_registration, route_configuration, data,
                        require_all=bool(data.get('cde_verify_now')),
                    )
                    if (
                        endpoint_registration.get('secret_fields') and
                        credential_values
                    ):
                        route_configuration['credential_kinds'] = sorted(
                            credential_values
                        )
                except EndpointRegistrationError as exc:
                    return bad_request(errormsg=str(exc))
                server._cde_endpoint_registration = endpoint_registration
                server._cde_endpoint_route_configuration = (
                    route_configuration
                )
                if data.get('save_password'):
                    if credential_values:
                        server.password = encrypt(
                            encode_credential_bundle(credential_values),
                            crypt_key,
                        )
                    elif data.get('password'):
                        server.password = encrypt(data['password'], crypt_key)
            db.session.add(server)
            db.session.commit()
            if provider_endpoint and data.get('db') and (
                registration_intent != 'create_database'
            ):
                endpoint_service_for_app(
                    current_app
                ).retain_registered_database(server, {
                    'database': data['db'],
                    'display_name': data['db'].rsplit('/', 1)[-1],
                })
            connected = False
            verification = None
            user = None
            manager = None
            replication_type = None
            tunnel_password_saved = False

            if provider_endpoint and data.get('cde_verify_now'):
                transient_password = None if server.password is not None else (
                    credential_values or data.get('password')
                )
                active_credentials = active_secret_fields(
                    endpoint_registration, route_configuration
                )
                endpoint_requires_secret = any(
                    field['required'] for field in active_credentials
                ) if active_credentials else (
                    endpoint_registration['requires_secret'] or
                    route_configuration.get('auth_kind') in {
                        'basic', 'bearer'
                    }
                )
                if endpoint_requires_secret and (
                    not transient_password and server.password is None
                ):
                    db.session.delete(server)
                    db.session.commit()
                    return make_json_response(
                        status=401,
                        success=0,
                        errormsg=gettext(
                            'A password is required to verify this endpoint.'
                        )
                    )
                created_embedded = False
                try:
                    endpoint_service = endpoint_service_for_app(current_app)
                    if explicit_embedded_create:
                        created_embedded = True
                        endpoint_service.create_initial_embedded_database(
                            server)
                    verification = endpoint_service.verify_server(
                        server, transient_password)
                except EndpointRegistrationError as exc:
                    if created_embedded:
                        return make_json_response(
                            status=409, success=0, errormsg=gettext(
                                'Embedded database creation or verification '
                                'did not complete. The endpoint was preserved; '
                                'inspect the destination before retrying: '
                                '%(e)s',
                                e=str(exc)),
                            data={'server_id': server.id,
                                  'endpoint_preserved': True})
                    db.session.delete(server)
                    db.session.commit()
                    return make_json_response(
                        status=401, success=0, errormsg=str(exc)
                    )
                if registration_intent == 'create_database' and not (
                    embedded_endpoint
                ):
                    workspace_service = provider_workspace_for_app(
                        current_app
                    )
                    create_request = {
                        'resource_kind': 'database',
                        'operation_id': 'create',
                        'target_resource': None,
                        'draft': (
                            {'database_path': data['db']}
                            if endpoint_registration['engine_id'] ==
                            'firebird' else {'name': data['db']}
                        ),
                    }
                    try:
                        validation = workspace_service.validate_visual_admin(
                            server, create_request
                        )
                        if validation.get('valid') is not True:
                            messages = [
                                item.get('message', '')
                                for item in validation.get('errors', [])
                                if item.get('message')
                            ]
                            raise EndpointRegistrationError(
                                ' '.join(messages) or
                                'The provider rejected database creation.'
                            )
                        plan = workspace_service.plan_visual_admin(
                            server, create_request
                        )
                        if plan.get('state') != 'ready' or not plan.get(
                            'execution_available'
                        ):
                            raise EndpointRegistrationError(
                                ', '.join(plan.get('blockers') or []) or
                                'The provider database plan is not executable.'
                            )
                        workspace_service.apply_visual_admin(server, {
                            'plan_id': plan['plan_id'],
                            'plan_digest': plan['plan_digest'],
                            'confirmed': True,
                        })
                    except Exception as exc:
                        current_app.logger.exception(
                            'Provider database creation failed after endpoint '
                            'registration'
                        )
                        return make_json_response(
                            status=409, success=0,
                            errormsg=gettext(
                                'The endpoint was registered and verified, '
                                'but database creation did not complete: '
                                '%(e)s',
                                e=str(exc),
                            ),
                            data={'server_id': server.id,
                                  'endpoint_preserved': True},
                        )
            elif not provider_endpoint and data.get('connect_now'):
                manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(
                    server.id)
                manager.update(server)
                conn = manager.connection()

                have_password = False
                have_tunnel_password = False
                password = None
                passfile = None
                tunnel_password = ''
                if 'password' in data and data["password"] != '' and \
                        data["password"] is not None:
                    # login with password
                    have_password = True
                    password = data['password']
                    password = encrypt(password, crypt_key)
                elif 'passfile' in data['connection_params'] and \
                        data['connection_params']['passfile'] != '':
                    passfile = data['connection_params']['passfile']

                if 'tunnel_password' in data and data["tunnel_password"] != '':
                    have_tunnel_password = True
                    tunnel_password = data['tunnel_password']
                    tunnel_password = encrypt(tunnel_password, crypt_key)

                status, errmsg = conn.connect(
                    password=password,
                    passfile=passfile,
                    tunnel_password=tunnel_password,
                    server_types=ServerType.types()
                )
                if not status:
                    db.session.delete(server)
                    db.session.commit()
                    return make_json_response(
                        status=401,
                        success=0,
                        errormsg=gettext(
                            "Unable to connect to server:\n\n{}"
                        ).format(errmsg)
                    )
                else:
                    if 'save_password' in data and data['save_password'] and \
                            have_password and config.ALLOW_SAVE_PASSWORD:
                        setattr(server, 'password', password)
                        db.session.commit()

                    if 'save_tunnel_password' in data and \
                        data['save_tunnel_password'] and \
                        have_tunnel_password and \
                            config.ALLOW_SAVE_TUNNEL_PASSWORD:
                        setattr(server, 'tunnel_password', tunnel_password)
                        db.session.commit()

                    replication_type = get_replication_type(conn,
                                                            manager.version)
                    user = manager.user_info
                    connected = True

            return jsonify(
                node=self.blueprint.generate_browser_node(
                    "%d" % server.id,
                    _cde_navigator_parent(endpoint_registration),
                    server.name,
                    server_icon_and_background(
                        connected, manager, server,
                        (
                            verification['verification_state']
                            if provider_endpoint and verification else
                            'unverified' if provider_endpoint else None
                        ),
                    ),
                    True,
                    self.node_type,
                    username=server.username,
                    user=user,
                    connected=connected,
                    replication_type=replication_type,
                    shared=server.shared,
                    server_type=manager.server_type
                    if manager and manager.server_type
                    else 'pg',
                    version=manager.version
                    if manager and manager.version
                    else None,
                    is_kerberos_conn=bool(server.kerberos_conn),
                    gss_authenticated=manager.gss_authenticated if
                    manager and manager.gss_authenticated else False,
                    is_password_saved=bool(server.save_password),
                    is_tunnel_password_saved=tunnel_password_saved,
                    user_id=server.user_id,
                    tags=data.get('tags', None),
                    cde_profile_id=endpoint_registration['profile_id'],
                    cde_endpoint=provider_endpoint,
                    **_runtime_node_fields(server),
                    runtime_verification_state=(
                        verification['verification_state']
                        if verification else 'unverified'
                    ),
                    cde_engine_id=endpoint_registration['engine_id'],
                    cde_context_actions=_cde_endpoint_actions(
                        server, endpoint_registration
                    ),
                )
            )

        except EndpointRegistrationError as exc:
            db.session.rollback()
            return bad_request(errormsg=str(exc))
        except Exception as e:
            # Only remove a row that was actually saved; deleting one whose
            # insert failed raised "is not persisted" and hid the real error.
            if server:
                if sa_inspect(server).persistent:
                    db.session.delete(server)
                    db.session.commit()
                else:
                    db.session.rollback()

            current_app.logger.exception(e)
            return make_json_response(
                status=410,
                success=0,
                errormsg=str(e)
            )

    @pga_login_required
    def sql(self, gid, sid):
        return make_json_response(data='')

    @pga_login_required
    def modified_sql(self, gid, sid):
        return make_json_response(data='')

    @pga_login_required
    def statistics(self, gid, sid):
        from pgadmin.cdeadmin.server_statistics import (
            AUTH_STATS_MESSAGE,
            build_endpoint_statistics,
        )

        auth_msg = gettext(AUTH_STATS_MESSAGE)
        server = get_server(sid)
        if server is None:
            return make_json_response(info=auth_msg)

        profile = _cde_registration(server)
        if profile['workflow'] == 'provider_endpoint':
            database_target_id = request.args.get('database_target_id') or None
            data, info = build_endpoint_statistics(
                server,
                profile,
                database_target_id=database_target_id,
                snapshot_loader=lambda srv, db_target: (
                    provider_workspace_for_app(current_app).navigator_snapshot(
                        srv, database_target_id=db_target
                    )
                ),
            )
            if data is not None:
                return make_json_response(data=data)
            return make_json_response(info=info or auth_msg)

        try:
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()
            if conn.connected():
                status, res = conn.execute_dict(
                    render_template(
                        "/servers/sql/#{0}#/stats.sql".format(manager.version),
                        conn=conn, _=gettext
                    )
                )
                if not status:
                    return internal_server_error(errormsg=res)
                return make_json_response(data=res)
        except Exception:
            return make_json_response(info=auth_msg)

        return make_json_response(info=auth_msg)

    @pga_login_required
    def dependencies(self, gid, sid):
        return make_json_response(data='')

    @pga_login_required
    def dependents(self, gid, sid):
        return make_json_response(data='')

    def supported_servers(self, **kwargs):
        """
        This property defines (if javascript) exists for this node.
        Override this property for your own logic.
        """

        return make_response(
            render_template(
                "servers/supported_servers.js",
                server_types=ServerType.types()
            ),
            200, {'Content-Type': MIMETYPE_APP_JS}
        )

    def endpoint_profiles(self, **kwargs):
        """Return manifest-driven active endpoint registration profiles."""
        profiles = registration_profiles()
        return make_response(
            render_template(
                'servers/endpoint_profiles.js', profiles=profiles
            ),
            200, {'Content-Type': MIMETYPE_APP_JS}
        )

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def verify_endpoint(self, gid, sid):
        """Verify a provider endpoint without invoking PostgreSQL drivers."""
        from pgadmin.cdeadmin.endpoints.credential_storage import (
            encrypted_credentials, protected_configuration_write,
        )
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the endpoint owner can verify its credentials.'
            ))
        profile = _cde_registration(server)
        if profile['workflow'] != 'provider_endpoint':
            return bad_request(gettext(
                'The selected registration uses the preserved PostgreSQL '
                'connection path.'
            ))
        if not profile['available']:
            return bad_request(gettext(
                'The endpoint provider profile is not currently available.'
            ))
        data = request.form if request.form else (
            json.loads(request.data) if request.data else {}
        )
        password = data.get('password') or None
        connect_as = data.get('connect_as') or None
        save_password = data.get('save_password', False)
        if isinstance(save_password, str):
            save_password = {'true': True, 'false': False}.get(save_password)
        if not isinstance(save_password, bool):
            return bad_request(gettext('Save password must be true or false.'))
        endpoint_profile = getattr(server, 'endpoint_profile', None)
        resolve_username = globals().get('_effective_server_username')
        current_username = (
            resolve_username(server, True)
            if callable(resolve_username)
            else getattr(server, 'username', None)
        )
        adopt_default_user = bool(
            endpoint_profile is not None and
            current_username is None and
            connect_as and
            not data.get('database_target_id') and
            profile.get('route_kind') != 'embedded_file'
        )
        if connect_as and save_password and not adopt_default_user:
            return bad_request(gettext(
                'Credentials used to connect as another user are session '
                'only. Edit the connection profile to change and save the '
                'default user credentials.'
            ))
        verification = None
        endpoint_service = endpoint_service_for_app(current_app)
        try:
            # Check policy/key availability before creating a verified session.
            protected_password = encrypted_credentials(password) if (
                password and save_password) else None
            verification = endpoint_service.verify_server(
                server, password, connect_as=connect_as,
                database_target_id=data.get('database_target_id') or None)
            route_model = min(
                getattr(endpoint_profile, 'routes', None) or (),
                key=lambda item: item.priority,
                default=None,
            )
            route_cfg = None
            if route_model is not None:
                try:
                    route_cfg = json.loads(route_model.configuration)
                except (TypeError, ValueError):
                    route_cfg = {}
            repair_empty_credential_kinds = (
                isinstance(route_cfg, dict) and
                route_cfg.get('credential_kinds') == []
            )
            if (
                adopt_default_user or
                protected_password is not None or
                repair_empty_credential_kinds
            ):
                with protected_configuration_write(db.session):
                    if route_model is not None and isinstance(route_cfg, dict):
                        route_dirty = False
                        if adopt_default_user:
                            server.username = connect_as
                            route_cfg['user'] = connect_as
                            route_dirty = True
                            with endpoint_service._principal_lock:
                                endpoint_service._principal_overrides.pop(
                                    endpoint_profile.id, None
                                )
                        if repair_empty_credential_kinds:
                            route_cfg.pop('credential_kinds', None)
                            route_dirty = True
                        if (
                            protected_password is not None and
                            not data.get('database_target_id') and
                            profile.get('secret_fields')
                        ):
                            from pgadmin.cdeadmin.endpoints.profiles import (
                                active_secret_fields as _active_secret_fields,
                            )
                            primary_kinds = [
                                field['secret_kind']
                                for field in _active_secret_fields(
                                    profile, route_cfg
                                )
                                if field.get('primary') or field.get('required')
                            ]
                            if primary_kinds:
                                existing_kinds = [
                                    item for item in (
                                        route_cfg.get('credential_kinds') or []
                                    )
                                    if isinstance(item, str)
                                ]
                                route_cfg['credential_kinds'] = sorted(
                                    set(existing_kinds) | {primary_kinds[0]}
                                )
                                route_dirty = True
                        if route_dirty:
                            route_model.configuration = json.dumps(
                                route_cfg, sort_keys=True,
                                separators=(',', ':'),
                            )
                    if protected_password is not None:
                        target_id = data.get('database_target_id')
                        target = (endpoint_service.
                                  _owned_database_target(endpoint_profile, target_id)
                                  if target_id and endpoint_profile is not None else None)
                        if target is not None and target.registration_credentials:
                            target.registration_password = protected_password
                        else:
                            server.password = protected_password
                            server.save_password = 1
                    db.session.commit()
        except EndpointRegistrationError as exc:
            if verification is not None:
                endpoint_service.forget_server_credentials(server)
            return make_json_response(
                status=401, success=0, errormsg=str(exc)
            )
        final_username = (
            resolve_username(server, True)
            if callable(resolve_username)
            else getattr(server, 'username', None)
        )
        return make_json_response(
            data={
                **verification,
                **({'username': final_username}
                   if callable(resolve_username) else {}),
                'runtime_verification_state': 'verified',
                'is_password_saved': bool(server.save_password),
                'icon': server_icon_and_background(
                    True, None, server, 'verified'),
            },
            info=gettext('Endpoint profile verification succeeded.')
        )

    @permissions_required(AllPermissionTypes.object_register_server)
    @pga_login_required
    def cde_routes(self, gid, sid):
        """Manage credential-free alternate routes for a provider endpoint."""
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the endpoint owner can manage its routes.'
            ))
        profile = _cde_registration(server)
        if profile['workflow'] != 'provider_endpoint':
            return bad_request(gettext(
                'The selected endpoint has no provider-managed routes.'
            ))
        service = endpoint_service_for_app(current_app)
        data = request.get_json(silent=True) or {}
        try:
            if request.method == 'GET':
                payload = service.route_catalog(server)
            elif request.method == 'POST':
                payload = service.create_route(server, data)
            elif request.method == 'PUT':
                payload = service.update_route(
                    server, data.get('route_id'), data
                )
            else:
                payload = service.delete_route(
                    server, data.get('route_id')
                )
        except EndpointRegistrationError as exc:
            db.session.rollback()
            return bad_request(errormsg=str(exc))
        return make_json_response(data=payload)

    @pga_login_required
    def cde_workspace(self, gid, sid):
        """Serve a verified provider endpoint without PostgreSQL routing."""
        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())
        if _is_non_owner(server):
            return forbidden(errormsg=gettext(
                'Only the endpoint owner can open its workspace.'
            ))
        profile = _cde_registration(server)
        if profile['workflow'] not in {
            'provider_endpoint', 'legacy_preserved',
        }:
            return bad_request(gettext(
                'This endpoint has no shared ScratchBird Studio workspace.'
            ))
        service = provider_workspace_for_app(current_app)
        try:
            if request.method == 'GET':
                navigator_token = request.args.get('navigator')
                if navigator_token is None:
                    database_target_id = request.args.get(
                        'database_target_id'
                    )
                    focused_operation_id = request.args.get(
                        'focused_operation_id'
                    )
                    payload = service.bootstrap(
                        server,
                        database_target_id=(
                            database_target_id
                            if database_target_id is not None else Ellipsis
                        ),
                        focused_operation_id=focused_operation_id,
                    )
                else:
                    state = decode_navigator_state(navigator_token)
                    target_id = state.get('target_id')
                    database_target_id = Ellipsis
                    if target_id == _CDE_SERVER_SCOPE_TARGET:
                        database_target_id = None
                    elif target_id is not None:
                        catalog = endpoint_service_for_app(
                            current_app
                        ).database_catalog(server)
                        entries = {
                            item['target_id']: item
                            for item in database_entries(catalog)
                        }
                        entry = entries.get(target_id)
                        if entry is None or any(
                            state.get(key) != entry[key]
                            for key in ('database', 'display_name')
                        ):
                            raise ProviderNavigatorError(
                                'navigator database target is unavailable'
                            )
                        if not entry['legacy']:
                            database_target_id = entry['target_id']
                    snapshot = service.tree_snapshot(
                        server, database_target_id=database_target_id,
                    )
                    payload = _cde_resource_nodes(
                        gid, sid, profile, state, snapshot
                    )
            else:
                if request.form.get('action') == 'sqlite_changeset_conflict_value_download':
                    from pgadmin.cdeadmin.workspace.sqlite_changeset_service import download_conflict_value as download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native conflict value delivery request')
                if request.form.get('action') == 'sqlite_changeset_inspect_download':
                    from pgadmin.cdeadmin.workspace.sqlite_inspection_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native inspection file delivery request')
                if request.form.get('action') == 'sqlite_changeset_diff_download':
                    from pgadmin.cdeadmin.workspace.sqlite_diff_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native comparison file delivery request')
                if request.form.get('action') == 'sqlite_changeset_transform_download':
                    from pgadmin.cdeadmin.workspace.sqlite_transform_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native transform file delivery request')
                if request.form.get('action') == 'sqlite_changeset_upload_download':
                    from pgadmin.cdeadmin.workspace.sqlite_upload_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native intake file delivery request')
                if request.form.get('action') == 'sqlite_changeset_download':
                    from pgadmin.cdeadmin.workspace.sqlite_changeset_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native apply output delivery request')
                if request.form.get('action') == 'sqlite_capture_export_download':
                    from pgadmin.cdeadmin.workspace.sqlite_capture_service import download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        selected = json.loads(body)
                        target = request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected, dict) or selected.get('database_target_id') != target):
                            raise ValueError('File download database scope does not match this workspace')
                        return download(service, server, selected)
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid native capture file delivery request')
                if request.form.get('action') in {'mysql_binlog_download','mariadb_binlog_download','mysql_raw_binlog_download','mysql_instance_backup_download'}:
                    from pgadmin.cdeadmin.workspace.mysql_binlog_service import download
                    from pgadmin.cdeadmin.providers.mysql_family.mysql_binlog_archives import BinlogArchiveError
                    body=request.form.get('payload','')
                    if len(body)>4096:return bad_request('File delivery request is too large')
                    try:return download(service,server,json.loads(body),family={'mariadb_binlog_download':'mariadb','mysql_raw_binlog_download':'mysql-raw','mysql_instance_backup_download':'mysql-instance'}.get(request.form['action'],'mysql'))
                    except (ValueError,TypeError,KeyError,OSError) as error:
                        return bad_request(str(error) if isinstance(error,BinlogArchiveError) else 'Invalid archive file delivery request')
                if request.form.get('action') in {'postgresql_replication_temporary_stream_download', 'postgresql_replication_temporary_copy_download'}:
                    from pgadmin.cdeadmin.workspace.postgresql_replication_temporary_service import stream_download
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        if request.args.get('database_target_id'):
                            raise ValueError('Use the server replication workspace')
                        return stream_download(service, server, json.loads(body),
                            copy=request.form['action'] == 'postgresql_replication_temporary_copy_download')
                    except (ValueError, TypeError, KeyError, OSError):
                        return bad_request('Invalid original replication capture delivery request')
                if request.form.get('action') == 'postgresql_temporary_slots_change_download':
                    from pgadmin.cdeadmin.workspace.postgresql_temporary_slot_service import change_download
                    body=request.form.get('payload','')
                    if len(body)>4096:return bad_request('File delivery request is too large')
                    try:
                        selected=json.loads(body);target=request.args.get('database_target_id')
                        if target is not None and (not isinstance(selected,dict) or selected.get('database_target_id')!=target):raise ValueError('File delivery database scope does not match this workspace')
                        return change_download(service,server,selected)
                    except (ValueError,TypeError,KeyError,OSError):return bad_request('Invalid owned logical capture delivery request')
                if request.form.get('action') == 'postgresql_continuity_logical_stream_download':
                    from pgadmin.cdeadmin.workspace.postgresql_continuity_service import logical_stream_download
                    body=request.form.get('payload','')
                    if len(body)>4096:return bad_request('File delivery request is too large')
                    try:return logical_stream_download(service,server,json.loads(body),database_target_id=request.args.get('database_target_id'))
                    except (ValueError,TypeError,KeyError,OSError):return bad_request('Invalid native logical stream delivery request')
                if request.form.get('action') == 'postgresql_continuity_change_download':
                    from pgadmin.cdeadmin.workspace.postgresql_continuity_service import change_download
                    from pgadmin.cdeadmin.providers.postgresql.continuity import ContinuityError
                    body=request.form.get('payload','')
                    if len(body)>4096:return bad_request('Change delivery request is too large')
                    try:return change_download(service,server,json.loads(body))
                    except (ValueError,TypeError,KeyError,OSError) as error:
                        return bad_request(str(error) if isinstance(error,ContinuityError) else 'Invalid native change delivery request')
                if request.form.get('action') == 'postgresql_large_object_download':
                    from pgadmin.cdeadmin.workspace.postgresql_large_object_service import download
                    from pgadmin.cdeadmin.providers.postgresql.large_object_files import LargeObjectFileError
                    body=request.form.get('payload','')
                    if len(body)>4096:return bad_request('File delivery request is too large')
                    try:
                        data=json.loads(body)
                        target=request.args.get('database_target_id')
                        if target is not None and (not isinstance(data,dict) or data.get('database_target_id')!=target):
                            raise LargeObjectFileError('File download database scope does not match this workspace')
                        return download(service,server,data)
                    except (ValueError,TypeError,KeyError) as error:
                        return bad_request(str(error) if isinstance(error,LargeObjectFileError) else 'Invalid file delivery request')
                if request.form.get('action') == 'firebird_file_download':
                    from pgadmin.cdeadmin.workspace.firebird_download import (
                        response as file_response,
                    )
                    body = request.form.get('payload', '')
                    if len(body) > 4096:
                        return bad_request('File delivery request is too large')
                    try:
                        data = json.loads(body)
                        if not isinstance(data, dict):
                            raise ValueError('Invalid request')
                        return file_response(service, server, data)
                    except (ValueError, TypeError, KeyError):
                        return bad_request('Invalid file delivery request')
                data = request.get_json(silent=True) or {}
                action = data.get('action')
                if action == 'refusal_reason':
                    # Decision 22: the full reason for a refusal, for the endpoint's native
                    # administrator or a user granted the right to see logged reasons.
                    from pgadmin.cdeadmin.visual_admin.refusal_log import lookup as refusal_lookup
                    asked = data.get('request') if isinstance(data.get('request'), dict) else {}
                    allowed = bool(
                        current_user.has_permission(AllPermissionTypes.refusal_view_reasons)
                        or service.native_administrator(server))
                    status, body = refusal_lookup(
                        asked.get('reference'), getattr(getattr(server, 'endpoint_profile', None), 'id', None),
                        allowed)
                    response = make_json_response(status=status, **body)
                    response.headers['Cache-Control'] = 'no-store'
                    return response
                scoped_target = request.args.get('database_target_id')
                if scoped_target and action in POSTGRESQL_REPLICATION_TEMPORARY_ACTIONS:
                    return bad_request(gettext(
                        'Open the server continuity workspace for its registered replication database.'))
                from pgadmin.cdeadmin.workspace.sqlite_operations_hub import SQLITE_OPS_ACTIONS
                from pgadmin.cdeadmin.workspace.duckdb_operations_hub import DUCKDB_OPS_ACTIONS
                if scoped_target and action in {'sqlite_retained_schema','sqlite_retained_schema_receipts'}:
                    if data.get('database_target_id') not in (None,scoped_target):
                        return bad_request('Retained SQLite database scope does not match this workspace.')
                    data['database_target_id']=scoped_target
                if scoped_target and action in {'firebird_eds_pool','firebird_eds_pool_receipts'}:
                    if data.get('database_target_id') not in (None, scoped_target):
                        return bad_request('Native Firebird database scope does not match this workspace.')
                    data['database_target_id'] = scoped_target
                if scoped_target and action == 'mariadb_backup_stages':
                    if data.get('database_target_id') not in (None, scoped_target):
                        return bad_request('Native MariaDB database scope does not match this workspace.')
                    data['database_target_id'] = scoped_target
                if scoped_target and action in {'duckdb_editor_operation','duckdb_session_receipts','duckdb_attachments','duckdb_extensions', 'duckdb_database_copy', 'duckdb_runtime_settings', 'duckdb_retained_schema', 'duckdb_retained_schema_receipts'}:
                    if data.get('database_target_id') not in (None, scoped_target):
                        return bad_request('Native DuckDB database scope does not match this workspace.')
                    data['database_target_id'] = scoped_target
                if scoped_target and action in {
                        'sqlite_changeset_inspect_catalog', 'sqlite_changeset_inspect_review', 'sqlite_changeset_inspect_start', 'sqlite_changeset_inspect_status', 'sqlite_changeset_inspect_cancel', 'sqlite_changeset_inspect_result', 'sqlite_changeset_inspect_list', 'sqlite_changeset_inspect_files', 'sqlite_changeset_inspect_reconcile', 'sqlite_changeset_inspect_remove_artifact', 'sqlite_changeset_diff_catalog', 'sqlite_changeset_diff_tables', 'sqlite_changeset_diff_review', 'sqlite_changeset_diff_start', 'sqlite_changeset_diff_status', 'sqlite_changeset_diff_cancel', 'sqlite_changeset_diff_reconcile', 'sqlite_changeset_diff_list', 'sqlite_changeset_diff_files', 'sqlite_changeset_diff_remove_artifact', 'sqlite_changeset_transform_catalog', 'sqlite_changeset_transform_schemas', 'sqlite_changeset_transform_sources', 'sqlite_changeset_transform_review', 'sqlite_changeset_transform_start', 'sqlite_changeset_transform_status', 'sqlite_changeset_transform_cancel', 'sqlite_changeset_transform_list', 'sqlite_changeset_transform_files', 'sqlite_changeset_transform_reconcile', 'sqlite_changeset_transform_remove_artifact',
                        'sqlite_changeset_upload_catalog', 'sqlite_changeset_upload_create', 'sqlite_changeset_upload_chunk', 'sqlite_changeset_upload_seal', 'sqlite_changeset_upload_status', 'sqlite_changeset_upload_cancel', 'sqlite_changeset_upload_list', 'sqlite_changeset_upload_files', 'sqlite_changeset_upload_reconcile', 'sqlite_changeset_upload_remove_artifact',
                        'sqlite_changeset_conflict', 'sqlite_changeset_decide', 'sqlite_changeset_catalog', 'sqlite_changeset_sources', 'sqlite_changeset_review', 'sqlite_changeset_start', 'sqlite_changeset_status', 'sqlite_changeset_cancel', 'sqlite_changeset_list', 'sqlite_changeset_files', 'sqlite_changeset_reconcile', 'sqlite_changeset_remove_artifact',
                        'sqlite_capture_export_review', 'sqlite_capture_export_start', 'sqlite_capture_export_status', 'sqlite_capture_export_cancel', 'sqlite_capture_export_list', 'sqlite_capture_export_files', 'sqlite_capture_export_reconcile', 'sqlite_capture_export_remove_artifact',
                        'sqlite_recovery_catalog', 'sqlite_recovery_review', 'sqlite_recovery_start', 'sqlite_recovery_status', 'sqlite_recovery_cancel', 'sqlite_recovery_list', 'sqlite_recovery_reconcile', 'sqlite_recovery_remove_images', 'sqlite_recovery_activate',
                        *SQLITE_OPS_ACTIONS,
                        *DUCKDB_OPS_ACTIONS,
                        'postgresql_large_object_create','postgresql_large_object_upload','postgresql_large_object_seal',
                        'postgresql_large_object_start','postgresql_large_object_status','postgresql_large_object_cancel','postgresql_large_object_list','postgresql_large_object_reconcile','postgresql_large_object_remove_artifact',
                        'postgresql_temporary_slots_databases', 'postgresql_temporary_slots_review', 'postgresql_temporary_slots_start', 'postgresql_temporary_slots_status', 'postgresql_temporary_slots_list', 'postgresql_temporary_slots_release', 'postgresql_temporary_slots_reconcile', 'postgresql_temporary_slots_inventory', 'postgresql_temporary_slots_command_review', 'postgresql_temporary_slots_command_start', 'postgresql_temporary_slots_command_status', 'postgresql_temporary_slots_command_list', 'postgresql_temporary_slots_change_preview', 'postgresql_temporary_slots_change_reconcile', 'postgresql_temporary_slots_change_remove', 'postgresql_temporary_slots_command_cancel',
                        'postgresql_recipe_read', 'postgresql_recipe_save',
                        'duckdb_recipe_read', 'duckdb_recipe_save',
                        'sqlite_recipe_read', 'sqlite_recipe_save',
                        'postgresql_data_plan', 'postgresql_data_review', 'postgresql_data_apply', 'postgresql_data_receipt', 'postgresql_data_receipts',
                        'duckdb_data_plan', 'duckdb_data_review', 'duckdb_data_apply', 'duckdb_data_receipt', 'duckdb_data_receipts',
                        'sqlite_data_plan', 'sqlite_data_review', 'sqlite_data_apply', 'sqlite_data_receipt', 'sqlite_data_receipts',
                        'resource_page', 'resource_inspect', 'resource_refresh',
                        'browse_source', 'catalog_diagram', 'catalog_model', 'sql_builder', 'native_forms',
                        'duckdb_catalog_export', 'duckdb_catalog_compare', 'duckdb_data_capture', 'duckdb_test_data', 'duckdb_copy_plan', 'duckdb_attachment_plan', 'duckdb_design_read', 'duckdb_design_save', 'duckdb_schema_plan', 'duckdb_schema_review', 'duckdb_schema_apply', 'duckdb_schema_receipt',
                        'sqlite_catalog_export', 'sqlite_catalog_compare', 'sqlite_data_capture', 'sqlite_data_script', 'sqlite_test_data', 'sqlite_fts_configuration_design', 'sqlite_schema_column_design', 'sqlite_schema_object_design', 'sqlite_schema_rename_design', 'sqlite_schema_plan', 'sqlite_schema_review', 'sqlite_schema_apply', 'sqlite_schema_receipt', 'sqlite_design_read', 'sqlite_design_save',
                        'mariadb_relational_review', 'mariadb_schema_plan', 'mariadb_schema_validate', 'mariadb_schema_review', 'mariadb_schema_apply', 'mariadb_schema_receipt', 'mariadb_catalog_export', 'mariadb_catalog_compare', 'mariadb_data_capture', 'mariadb_native_metadata', 'mariadb_test_data', 'mariadb_recipe_read', 'mariadb_recipe_save', 'mariadb_data_plan', 'mariadb_data_review', 'mariadb_data_apply', 'mariadb_data_receipt', 'mariadb_data_receipts', 'mariadb_design_read', 'mariadb_design_save',
                        'mysql_catalog_export', 'mysql_catalog_compare', 'mysql_sql_export', 'mysql_design_read', 'mysql_design_save', 'mysql_data_capture', 'mysql_data_plan', 'mysql_data_review', 'mysql_data_apply', 'mysql_data_receipt', 'mysql_data_receipts', 'mysql_test_data', 'mysql_recipe_read', 'mysql_recipe_save', 'mysql_schema_plan', 'mysql_schema_validate', 'mysql_schema_review', 'mysql_schema_apply', 'mysql_schema_receipt', 'mysql_relational_review',
                        'firebird_recipe_read', 'firebird_recipe_save', 'postgresql_catalog_export', 'postgresql_catalog_compare', 'postgresql_schema_plan', 'postgresql_relational_review', 'sqlite_relational_review', 'duckdb_relational_review','postgresql_server_catalog', 'postgresql_test_data', 'postgresql_data_capture',
                        'postgresql_schema_review', 'postgresql_schema_apply', 'postgresql_schema_receipt',
                        'postgresql_ops_activity_locks', 'postgresql_ops_session_signal_review', 'postgresql_ops_session_signal_start',
                        'postgresql_ops_stat_statements', 'postgresql_ops_stats_reset_review', 'postgresql_ops_stats_reset_start',
                        'postgresql_ops_pubsub_subscribe', 'postgresql_ops_pubsub_poll', 'postgresql_ops_pubsub_unsubscribe', 'postgresql_ops_pubsub_notify',
                        'postgresql_ops_catalog_search', 'postgresql_ops_copy_export', 'postgresql_ops_copy_import_review', 'postgresql_ops_copy_import_start',
                        'postgresql_ops_bulk_grant_review', 'postgresql_ops_bulk_grant_start',
                        'postgresql_ops_logical_backup_catalog', 'postgresql_ops_logical_backup_review', 'postgresql_ops_logical_backup_start',
                        'firebird_catalog_export', 'firebird_catalog_compare', 'firebird_sql_export', 'firebird_data_export', 'firebird_data_import_plan',
                        'firebird_schema_plan', 'firebird_schema_review',
                        'firebird_schema_apply', 'firebird_schema_receipt',
                        'firebird_design_read', 'firebird_design_save',
                        'firebird_relational_review',
                        'query_history_read', 'query_history_configure', 'query_history_clear', 'query_history_remove', 'firebird_events', 'firebird_trace', 'firebird_lock_print', 'firebird_object_templates', 'firebird_isql_context'}:
                    resource_request = data.get('request') or {}
                    if not isinstance(resource_request, dict) or (
                            resource_request.get('database_target_id') not in
                            (None, scoped_target)):
                        return bad_request(gettext(
                            'Resource request database scope does not match '
                            'the selected workspace.'))
                    data['request'] = {
                        **resource_request,
                        'database_target_id': scoped_target,
                    }
                if action == 'route_list':
                    payload = endpoint_service_for_app(
                        current_app
                    ).route_catalog(server)
                elif action == 'route_create':
                    payload = endpoint_service_for_app(
                        current_app
                    ).create_route(server, data.get('request') or {})
                elif action == 'route_update':
                    route_request = data.get('request') or {}
                    payload = endpoint_service_for_app(
                        current_app
                    ).update_route(
                        server, route_request.get('route_id'), route_request
                    )
                elif action == 'route_delete':
                    route_request = data.get('request') or {}
                    payload = endpoint_service_for_app(
                        current_app
                    ).delete_route(
                        server, route_request.get('route_id')
                    )
                elif action == 'endpoint_profile_read':
                    payload = service.registration_workspace(server)
                elif action == 'endpoint_profile_update':
                    payload = endpoint_service_for_app(
                        current_app
                    ).update_endpoint_profile(
                        server, data.get('request') or {}
                    )
                elif action == 'endpoint_profile_remove':
                    from contextlib import nullcontext
                    removal = service.mysql_backup_scheduler.removal_guard(server) if _cde_registration(server)['engine_id']=='mysql' else nullcontext()
                    with removal:
                        payload = endpoint_service_for_app(current_app).validate_endpoint_removal(server,data.get('request') or {})
                        server_name = server.name
                        DriverRegistry.get('psycopg3').delete_manager(server.id)
                        db.session.delete(server)
                        db.session.commit()
                        self.delete_shared_server(gid,sid)
                        QueryHistory.clear_history(current_user.id,sid)
                    payload.update({
                        'removed': True,
                        'display_name': server_name,
                    })
                elif isinstance(action, str) and action.startswith(
                    'database_target_'
                ):
                    payload = service.database_target_action(
                        server, action, data.get('request') or {}
                    )
                elif action == 'protected_password_result':
                    payload = service.protected_password_result(server, data.get('request'))
                elif action == 'open_session':
                    payload = service.open_session(
                        server, data.get('language_profile'),
                        data.get('database_target_id'),
                        session_purpose=data.get('session_purpose'),
                    )
                elif action == 'execute':
                    payload = service.execute(
                        server,
                        data.get('session_id'),
                        data.get('source'),
                        data.get('parameters'),
                        data.get('database_target_id'),
                        max_rows=data.get('max_rows'),
                        client_sql_dialect=data.get('client_sql_dialect'),
                        script_mode=data.get('script_mode', False),
                        plan_mode=data.get('plan_mode', False),
                        history_sensitive=data.get('history_sensitive', False),
                        profile_mode=data.get('profile_mode', False),
                        statistics_mode=data.get('statistics_mode', False),
                        **({'mysql_query_attributes':data['mysql_query_attributes']} if 'mysql_query_attributes' in data else {}),
                    )
                elif action in {'query_history_read', 'query_history_configure', 'query_history_clear', 'query_history_remove'}:
                    payload = service.query_history_action(server, action, data.get('request'))
                elif action == 'firebird_object_templates':
                    payload = service.firebird_object_templates(server, data.get('request'))
                elif action == 'firebird_isql_context':
                    payload = service.firebird_isql_context(server, data.get('request'))
                elif action == 'firebird_trace':
                    payload = service.firebird_trace_action(server, data.get('request'))
                elif action == 'firebird_lock_print':
                    payload = service.firebird_lock_print_action(server, data.get('request'))
                elif action == 'firebird_host_configuration':
                    payload = service.firebird_host_configuration_action(server, data.get('request'))
                elif action == 'firebird_plugin_deployment':
                    payload = service.firebird_plugin_deployment_action(server, data.get('request'))
                elif action == 'firebird_runtime_lifecycle':
                    payload = service.firebird_runtime_lifecycle_action(server, data.get('request'))
                elif action == 'firebird_database_encryption':
                    payload = service.firebird_database_encryption_action(server, data.get('request'))
                elif action == 'firebird_replication':
                    payload = service.firebird_replication_action(server, data.get('request'))
                elif action == 'firebird_events':
                    payload = service.firebird_event_action(server, data.get('request'))
                elif action == 'metadata_search':
                    payload = service.metadata_search(server, data.get('request'))
                elif action == 'firebird_editor_metadata':
                    payload = service.firebird_editor_metadata(server, data.get('database_target_id'))
                elif action in {'duckdb_editor_operation','duckdb_runtime_settings','duckdb_retained_schema','duckdb_retained_schema_receipts','sqlite_editor_operation','sqlite_retained_schema','sqlite_retained_schema_receipts','firebird_eds_pool','firebird_eds_pool_receipts','duckdb_session_receipts','mariadb_backup_stages', 'duckdb_attachments', 'duckdb_extensions', 'duckdb_database_copy', 'sqlite_extensions', 'sqlite_native_sessions', 'sqlite_native_arrays', 'sqlite_native_preupdate', 'sqlite_connection_settings', 'sqlite_connection_limits', 'sqlite_connection_config', 'mariadb_session_flagsets', 'mariadb_session_variables', 'mariadb_editor_context', 'sqlite_connection_pragmas', 'sqlite_connection_maintenance', 'source_validate', 'source_complete', 'source_catalog', 'native_script_prepare',
                                'native_script_advance', 'native_script_stop',
                                'native_script_discard'}:
                    payload = service.language_tool_action(server, action, data)
                elif action == 'script_preview':
                    from pgadmin.cdeadmin.providers.firebird.scripts import (
                        ScriptPreflightError,
                    )
                    try:
                        payload = service.preview_script(
                            server, data.get('session_id'), data.get('source'),
                            data.get('database_target_id'),
                        )
                    except ScriptPreflightError as exc:
                        return bad_request(errormsg=str(exc))
                elif action == 'query_stream':
                    payload = service.query_stream(
                        server, data.get('session_id'),
                        data.get('request') or {},
                        data.get('database_target_id'),
                    )
                elif action == 'poll':
                    payload = service.poll(
                        server, data.get('occurrence_id'),
                        data.get('database_target_id'), buffer_rows=data.get('buffer_rows'),
                    )
                elif action == 'cancel':
                    payload = service.cancel(
                        server, data.get('occurrence_id'),
                        data.get('database_target_id'),
                    )
                elif action == 'result_page':
                    payload = service.result_page(
                        server, data.get('request') or {}
                    )
                elif action == 'result_export':
                    payload = service.export_result(
                        server, data.get('request') or {}
                    )
                elif action == 'result_compare':
                    payload = service.compare_results(
                        server, data.get('request') or {}
                    )
                elif action == 'result_delivery':
                    payload = service.deliver_result(
                        server, data.get('request') or {}
                    )
                elif action == 'result_delivery_list':
                    payload = service.list_result_deliveries(server)
                elif action == 'transaction':
                    payload = service.transaction(
                        server, data.get('session_id'),
                        data.get('database_target_id'),
                    )
                elif action == 'transaction_action':
                    payload = service.transaction_action(
                        server, data.get('session_id'),
                        data.get('transaction_action'),
                        data.get('database_target_id'),
                    )
                elif action == 'close_session':
                    payload = service.close_session(
                        server, data.get('session_id'),
                        data.get('database_target_id'),
                    )
                elif action == 'reconnect_session':
                    payload = service.reconnect_session(
                        server, data.get('session_id'),
                        data.get('database_target_id'),
                    )
                elif action == 'resource_page':
                    payload = service.resource_page(
                        server, data.get('request') or {}
                    )
                elif action == 'mariadb_relational_review':
                    payload = service.mariadb_relational_review(server, data.get('request'))
                elif action in {'mariadb_schema_plan', 'mariadb_schema_validate'}:
                    payload = service.mariadb_schema_plan(server, data.get('request'), validate=action == 'mariadb_schema_validate')
                elif action in {'mariadb_schema_review', 'mariadb_schema_apply', 'mariadb_schema_receipt'}:
                    payload = service.mariadb_schema_application(server, action, data.get('request'))
                elif action == 'mariadb_server_catalog':
                    payload = service.mariadb_server_catalog(server, data.get('request'))
                elif action == 'mariadb_server_plan':
                    payload = service.mariadb_server_plan(server, data.get('request'))
                elif action in {'mariadb_server_review', 'mariadb_server_apply', 'mariadb_server_receipt', 'mariadb_server_receipts'}:
                    payload = service.mariadb_server_application(server, action.removeprefix('mariadb_server_'), data.get('request'))
                elif action in {'postgresql_recipe_read', 'postgresql_recipe_save',
                                'duckdb_recipe_read', 'duckdb_recipe_save',
                                'sqlite_recipe_read', 'sqlite_recipe_save'}:
                    engine, _recipe, operation = action.split('_')
                    payload = service.native_recipe_asset(server, engine, operation, data.get('request'))
                elif action in {'firebird_recipe_read', 'firebird_recipe_save'}:
                    from pgadmin.cdeadmin.workspace.assets import ProjectAssetError
                    try:
                        payload = service.firebird_recipe_asset(server, action.removeprefix('firebird_recipe_'), data.get('request'))
                    except ProjectAssetError as error:
                        response = make_json_response(status=error.status_code, success=0,
                            errormsg=gettext('The Firebird recipe could not be saved or loaded; refresh before saving again.'),
                            info=('FIREBIRD_RECIPE_CONFLICT' if error.status_code == 409 else 'FIREBIRD_RECIPE_REFUSED'))
                        response.headers['Cache-Control'] = 'no-store'
                        return response
                elif action in {'mariadb_recipe_read', 'mariadb_recipe_save'}:
                    payload = service.mariadb_recipe_asset(server, action.removeprefix('mariadb_recipe_'), data.get('request'))
                elif action in {'postgresql_data_plan', 'duckdb_data_plan', 'sqlite_data_plan'}:
                    payload = service.native_data_plan(server, action.split('_')[0], data.get('request'))
                    payload = {key: value for key, value in payload.items() if key != 'rows'}
                elif action in {'postgresql_data_review', 'postgresql_data_apply', 'postgresql_data_receipt', 'postgresql_data_receipts',
                                'duckdb_data_review', 'duckdb_data_apply', 'duckdb_data_receipt', 'duckdb_data_receipts',
                                'sqlite_data_review', 'sqlite_data_apply', 'sqlite_data_receipt', 'sqlite_data_receipts'}:
                    engine, _data, operation = action.split('_')
                    payload = service.native_data_application(server, engine, operation, data.get('request'))
                elif action == 'mariadb_data_plan':
                    payload = service.mariadb_data_plan(server, data.get('request'))
                    payload = {key: value for key, value in payload.items() if key != 'rows'}
                elif action in {'mariadb_data_review', 'mariadb_data_apply', 'mariadb_data_receipt', 'mariadb_data_receipts'}:
                    payload = service.mariadb_data_application(server, action.removeprefix('mariadb_data_'), data.get('request'))
                elif action == 'mysql_server_catalog':
                    payload = service.mysql_server_catalog(server, data.get('request'))
                elif action == 'mysql_server_plan':
                    payload = service.mysql_server_plan(server, data.get('request'))
                elif action in {'mysql_server_review', 'mysql_server_apply', 'mysql_server_receipt', 'mysql_server_receipts'}:
                    payload = service.mysql_server_application(server, action.removeprefix('mysql_server_'), data.get('request'))
                elif action == 'mysql_relational_review':
                    payload = service.mysql_relational_review(server, data.get('request'))
                elif action in {'mysql_schema_review', 'mysql_schema_apply', 'mysql_schema_receipt'}:
                    payload = service.mysql_schema_application(server, action, data.get('request'))
                elif action in {'mysql_online_ddl_start','mysql_online_ddl_status','mysql_online_ddl_cancel','mysql_online_ddl_observe','mysql_online_ddl_cutover','mysql_online_ddl_replicas'}:
                    payload = service.mysql_online_ddl(server, action.removeprefix('mysql_online_ddl_'), data.get('request'))
                elif action in {'mysql_schema_plan', 'mysql_schema_validate'}:
                    payload = service.mysql_schema_plan(server, data.get('request'), validate=action == 'mysql_schema_validate')
                elif action == 'mysql_test_data':
                    payload = service.mysql_test_data(server, data.get('request'))
                elif action in {'mysql_recipe_read', 'mysql_recipe_save'}:
                    payload = service.mysql_recipe_asset(server, action.removeprefix('mysql_recipe_'), data.get('request'))
                elif action == 'mysql_data_capture':
                    payload = service.mysql_data_capture(server, data.get('request'))
                elif action == 'mysql_data_plan':
                    payload = service.mysql_data_plan(server, data.get('request'))
                    payload = {key: value for key, value in payload.items() if key != 'rows'}
                elif action in {'mysql_data_review', 'mysql_data_apply', 'mysql_data_receipt', 'mysql_data_receipts'}:
                    payload = service.mysql_data_application(server, action.removeprefix('mysql_data_'), data.get('request'))
                elif action in {'mysql_design_read', 'mysql_design_save'}:
                    payload = service.mysql_design_asset(server, action.removeprefix('mysql_design_'), data.get('request'))
                elif action == 'mysql_sql_export':
                    payload = service.mysql_native_metadata(server, data.get('request'))
                elif action == 'mariadb_data_capture':
                    payload = service.mariadb_data_capture(server, data.get('request'))
                elif action in {'mariadb_design_read', 'mariadb_design_save'}:
                    payload = service.mariadb_design_asset(server, action.rsplit('_', 1)[1], data.get('request'))
                elif action == 'mariadb_test_data':
                    payload = service.mariadb_test_data(server, data.get('request'))
                elif action == 'mariadb_native_metadata':
                    payload = service.mariadb_native_metadata(server, data.get('request'))
                elif action == 'duckdb_data_capture':
                    payload = service.duckdb_data_capture(server, data.get('request'))
                elif action == 'duckdb_test_data':
                    payload = service.duckdb_test_data(server, data.get('request'))
                elif action == 'duckdb_copy_plan':
                    payload = service.duckdb_copy_plan(server, data.get('request'))
                elif action == 'duckdb_attachment_plan':
                    payload = service.duckdb_attachment_plan(server, data.get('request'))
                elif action in {'duckdb_design_read', 'duckdb_design_save'}:
                    payload = service.duckdb_design_asset(server, action.rsplit('_', 1)[1], data.get('request'))
                elif action == 'duckdb_schema_plan':
                    payload = service.duckdb_schema_plan(server, data.get('request'))
                elif action in {'duckdb_schema_review', 'duckdb_schema_apply', 'duckdb_schema_receipt'}:
                    payload = service.duckdb_schema_application(server, action, data.get('request'))
                elif action in {'duckdb_catalog_export', 'duckdb_catalog_compare'}:
                    payload = service.duckdb_catalog(server, data.get('request'),
                        compare=action == 'duckdb_catalog_compare')
                elif action in {'sqlite_changeset_conflict', 'sqlite_changeset_decide', 'sqlite_changeset_catalog', 'sqlite_changeset_sources', 'sqlite_changeset_review', 'sqlite_changeset_start', 'sqlite_changeset_status', 'sqlite_changeset_cancel', 'sqlite_changeset_list', 'sqlite_changeset_files', 'sqlite_changeset_reconcile', 'sqlite_changeset_remove_artifact',
                                'sqlite_changeset_inspect_catalog', 'sqlite_changeset_inspect_review', 'sqlite_changeset_inspect_start', 'sqlite_changeset_inspect_status', 'sqlite_changeset_inspect_cancel', 'sqlite_changeset_inspect_result', 'sqlite_changeset_inspect_list', 'sqlite_changeset_inspect_files', 'sqlite_changeset_inspect_reconcile', 'sqlite_changeset_inspect_remove_artifact', 'sqlite_changeset_diff_catalog', 'sqlite_changeset_diff_tables', 'sqlite_changeset_diff_review', 'sqlite_changeset_diff_start', 'sqlite_changeset_diff_status', 'sqlite_changeset_diff_cancel', 'sqlite_changeset_diff_reconcile', 'sqlite_changeset_diff_list', 'sqlite_changeset_diff_files', 'sqlite_changeset_diff_remove_artifact', 'sqlite_changeset_transform_catalog', 'sqlite_changeset_transform_schemas', 'sqlite_changeset_transform_sources', 'sqlite_changeset_transform_review', 'sqlite_changeset_transform_start', 'sqlite_changeset_transform_status', 'sqlite_changeset_transform_cancel', 'sqlite_changeset_transform_list', 'sqlite_changeset_transform_files', 'sqlite_changeset_transform_reconcile', 'sqlite_changeset_transform_remove_artifact',
                                'sqlite_changeset_upload_catalog', 'sqlite_changeset_upload_create', 'sqlite_changeset_upload_chunk', 'sqlite_changeset_upload_seal', 'sqlite_changeset_upload_status', 'sqlite_changeset_upload_cancel', 'sqlite_changeset_upload_list', 'sqlite_changeset_upload_files', 'sqlite_changeset_upload_reconcile', 'sqlite_changeset_upload_remove_artifact'}:
                    payload = service.sqlite_changeset(server, action.removeprefix('sqlite_changeset_'), data.get('request'))
                elif action in {'sqlite_capture_export_review', 'sqlite_capture_export_start', 'sqlite_capture_export_status', 'sqlite_capture_export_cancel', 'sqlite_capture_export_list', 'sqlite_capture_export_files', 'sqlite_capture_export_reconcile', 'sqlite_capture_export_remove_artifact'}:
                    payload = service.sqlite_capture_export(server, action.removeprefix('sqlite_capture_export_'), data.get('request'))
                elif action in {'sqlite_recovery_catalog', 'sqlite_recovery_review', 'sqlite_recovery_start', 'sqlite_recovery_status', 'sqlite_recovery_cancel', 'sqlite_recovery_list', 'sqlite_recovery_reconcile', 'sqlite_recovery_remove_images', 'sqlite_recovery_activate'}:
                    payload = service.sqlite_recovery(server, action.removeprefix('sqlite_recovery_'), data.get('request'))
                elif action in SQLITE_OPS_ACTIONS:
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    payload = service.sqlite_operations(
                        server, action.removeprefix('sqlite_ops_'), data.get('request') or {}, host_authorized=host_authorized)
                elif action in DUCKDB_OPS_ACTIONS:
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    payload = service.duckdb_operations(
                        server, action.removeprefix('duckdb_ops_'), data.get('request') or {}, host_authorized=host_authorized)
                elif action in {'sqlite_catalog_export', 'sqlite_catalog_compare'}:
                    payload = service.sqlite_catalog(server, data.get('request'),
                        compare=action == 'sqlite_catalog_compare')
                elif action == 'sqlite_data_capture':
                    payload = service.sqlite_data_capture(server, data.get('request'))
                elif action == 'sqlite_data_script':
                    payload = service.sqlite_data_script(server, data.get('request'))
                elif action == 'sqlite_test_data':
                    payload = service.sqlite_test_data(server, data.get('request'))
                elif action == 'sqlite_schema_rename_design':
                    payload = service.sqlite_schema_rename_design(server, data.get('request'))
                elif action == 'sqlite_schema_object_design':
                    payload = service.sqlite_schema_object_design(server, data.get('request'))
                elif action == 'sqlite_schema_column_design':
                    payload = service.sqlite_schema_column_design(server, data.get('request'))
                elif action == 'sqlite_fts_configuration_design':
                    payload = service.sqlite_fts_configuration_design(server, data.get('request'))
                elif action == 'sqlite_schema_plan':
                    payload = service.sqlite_schema_plan(server, data.get('request'))
                elif action in {'sqlite_schema_review', 'sqlite_schema_apply', 'sqlite_schema_receipt'}:
                    payload = service.sqlite_schema_application(server, action, data.get('request'))
                elif action in {'sqlite_design_read', 'sqlite_design_save'}:
                    payload = service.sqlite_design_asset(server, action.rsplit('_', 1)[1], data.get('request'))
                elif action in {'mariadb_catalog_export', 'mariadb_catalog_compare'}:
                    payload = service.mariadb_catalog(server, data.get('request'),
                        compare=action == 'mariadb_catalog_compare')
                elif action in {'mysql_catalog_export', 'mysql_catalog_compare'}:
                    payload = service.mysql_catalog(server, data.get('request'),
                        compare=action == 'mysql_catalog_compare')
                elif action in {'postgresql_catalog_export', 'postgresql_catalog_compare', 'postgresql_schema_plan'}:
                    payload = service.postgresql_catalog(server, data.get('request'),
                        compare=action == 'postgresql_catalog_compare', plan=action == 'postgresql_schema_plan')
                elif action == 'postgresql_test_data':
                    payload = service.postgresql_test_data(server, data.get('request'))
                elif action == 'postgresql_data_capture':
                    payload = service.postgresql_data_capture(server, data.get('request'))
                elif action == 'postgresql_server_catalog':
                    payload = service.postgresql_server_catalog(server, data.get('request'))
                elif action in {'postgresql_large_object_create','postgresql_large_object_upload','postgresql_large_object_seal',
                                'postgresql_large_object_start','postgresql_large_object_status','postgresql_large_object_cancel','postgresql_large_object_list','postgresql_large_object_reconcile','postgresql_large_object_remove_artifact'}:
                    try:payload=service.postgresql_large_object_file(server,action.removeprefix('postgresql_large_object_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'postgresql_temporary_slots_databases', 'postgresql_temporary_slots_review', 'postgresql_temporary_slots_start', 'postgresql_temporary_slots_status', 'postgresql_temporary_slots_list', 'postgresql_temporary_slots_release', 'postgresql_temporary_slots_reconcile', 'postgresql_temporary_slots_inventory', 'postgresql_temporary_slots_command_review', 'postgresql_temporary_slots_command_start', 'postgresql_temporary_slots_command_status', 'postgresql_temporary_slots_command_list', 'postgresql_temporary_slots_change_preview', 'postgresql_temporary_slots_change_reconcile', 'postgresql_temporary_slots_change_remove', 'postgresql_temporary_slots_command_cancel'}:
                    try:payload=service.postgresql_temporary_slots(server,action.removeprefix('postgresql_temporary_slots_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in POSTGRESQL_REPLICATION_TEMPORARY_ACTIONS:
                    try:
                        payload = service.postgresql_replication_temporary(server, action.removeprefix('postgresql_replication_temporary_'), data.get('request'))
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action == 'postgresql_host_tools':
                    if scoped_target or data.get('database_target_id') not in (None, ''):
                        return bad_request('Open the server workspace for application-host and whole-cluster utilities.')
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    try:
                        payload = service.postgresql_host_tools(server, data.get('request'), host_authorized=host_authorized)
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'postgresql_config_inspect_file', 'postgresql_config_review_deploy',
                                'postgresql_config_start_deploy', 'postgresql_config_rollback',
                                'postgresql_config_status', 'postgresql_config_list'}:
                    if scoped_target or data.get('database_target_id') not in (None, ''):
                        return bad_request('Open the server workspace for host configuration and TLS certificate management.')
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    try:
                        payload = service.postgresql_configuration(
                            server, action.removeprefix('postgresql_config_'), data.get('request') or {}, host_authorized=host_authorized)
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'postgresql_continuity_release_transport','postgresql_continuity_transport','postgresql_continuity_review', 'postgresql_continuity_start',
                                'postgresql_continuity_status', 'postgresql_continuity_list', 'postgresql_continuity_cancel',
                                'postgresql_continuity_reconcile_writer', 'postgresql_continuity_archives', 'postgresql_continuity_slots',
                                'postgresql_continuity_slot_databases','postgresql_continuity_change_preview',
                                'postgresql_continuity_change_reconcile','postgresql_continuity_logical_stream_preview','postgresql_continuity_logical_stream_reconcile',
                                'postgresql_continuity_archive_holds','postgresql_continuity_archive_hold_register','postgresql_continuity_archive_hold_release',
                                'postgresql_continuity_archive_retention_evaluate','postgresql_continuity_archive_retention_review','postgresql_continuity_archive_retention_start',
                                'postgresql_continuity_restore_review','postgresql_continuity_restore_start',
                                'postgresql_continuity_cutover_review','postgresql_continuity_cutover_start','postgresql_continuity_cutover_rollback',
                                'postgresql_continuity_orchestration_status','postgresql_continuity_stream_restart_review'}:
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    try:
                        payload = service.postgresql_continuity(
                            server, action.removeprefix('postgresql_continuity_'), data.get('request'), host_authorized=host_authorized)
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'postgresql_ha_topology', 'postgresql_ha_review', 'postgresql_ha_start',
                                'postgresql_ha_status', 'postgresql_ha_list'}:
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    try:
                        payload = service.postgresql_ha(
                            server, action.removeprefix('postgresql_ha_'), data.get('request') or {}, host_authorized=host_authorized)
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'postgresql_snapshot_output_plugins', 'postgresql_snapshot_consumer_review',
                                'postgresql_snapshot_consumer_start', 'postgresql_snapshot_consumer_copy',
                                'postgresql_snapshot_consumer_release', 'postgresql_snapshot_consumer_status',
                                'postgresql_snapshot_load_review', 'postgresql_snapshot_load_start',
                                'postgresql_snapshot_load_status'}:
                    try:
                        payload = service.postgresql_snapshot_orchestration(
                            server, action.removeprefix('postgresql_snapshot_'), data.get('request') or {})
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action == 'postgresql_runtime_capabilities':
                    try:
                        payload = service.postgresql_runtime_capabilities(server, data.get('request') or {})
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {
                    'postgresql_ops_activity_locks',
                    'postgresql_ops_session_signal_review',
                    'postgresql_ops_session_signal_start',
                    'postgresql_ops_stat_statements',
                    'postgresql_ops_stats_reset_review',
                    'postgresql_ops_stats_reset_start',
                    'postgresql_ops_pubsub_subscribe',
                    'postgresql_ops_pubsub_poll',
                    'postgresql_ops_pubsub_unsubscribe',
                    'postgresql_ops_pubsub_notify',
                    'postgresql_ops_catalog_search',
                    'postgresql_ops_copy_export',
                    'postgresql_ops_copy_import_review',
                    'postgresql_ops_copy_import_start',
                    'postgresql_ops_bulk_grant_review',
                    'postgresql_ops_bulk_grant_start',
                    'postgresql_ops_logical_backup_catalog',
                    'postgresql_ops_logical_backup_review',
                    'postgresql_ops_logical_backup_start',
                }:
                    host_authorized = bool(current_user.is_authenticated and (
                        not config.SERVER_MODE or current_user.has_role('Administrator')))
                    try:
                        payload = service.postgresql_ops(
                            server, action.removeprefix('postgresql_ops_'), data.get('request') or {}, host_authorized=host_authorized)
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'mysql_spatial_databases','mysql_spatial_tables','mysql_spatial_columns','mysql_spatial_read'}:
                    try:payload=service.mysql_spatial(server,action.removeprefix('mysql_spatial_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_drift_peers','mysql_drift_databases','mysql_drift_tables','mysql_drift_describe',
                                'mysql_drift_start','mysql_drift_status','mysql_drift_cancel','mysql_drift_forget'}:
                    try:payload=service.mysql_drift(server,action.removeprefix('mysql_drift_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_content_search_databases', 'mysql_content_search_tables', 'mysql_content_search_columns',
                                'mysql_content_search_start', 'mysql_content_search_status', 'mysql_content_search_cancel',
                                'mysql_content_search_forget', 'mysql_content_search_row'}:
                    try:
                        payload = service.mysql_content_search(server, action.removeprefix('mysql_content_search_'), data.get('request'))
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'mysql_workload_snapshot', 'mysql_workload_waits', 'mysql_workload_sample',
                                'mysql_workload_plan', 'mysql_workload_slow_table', 'mysql_workload_slow_file'}:
                    try:
                        payload = service.mysql_workload(server, action.removeprefix('mysql_workload_'), data.get('request'))
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'mysql_host_peer','mysql_host_catalog','mysql_host_review','mysql_host_start','mysql_host_status','mysql_host_list','mysql_host_cancel','mysql_host_reconcile','mysql_host_cancel_initialization','mysql_host_acknowledge_initialization','mysql_host_acknowledge_upgrade'}:
                    try:payload=service.mysql_host(server,action.removeprefix('mysql_host_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_utility_catalog','mysql_utility_review','mysql_utility_start','mysql_utility_status','mysql_utility_list','mysql_utility_cancel'}:
                    try:payload=service.mysql_utility(server,action.removeprefix('mysql_utility_'),data.get('request') or {})
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_utility_catalog','mariadb_utility_review','mariadb_utility_start','mariadb_utility_status','mariadb_utility_list','mariadb_utility_cancel'}:
                    try:payload=service.mariadb_utility(server,action.removeprefix('mariadb_utility_'),data.get('request') or {})
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_router_catalog','mysql_router_peer','mysql_router_review','mysql_router_start','mysql_router_status','mysql_router_list','mysql_router_cancel','mysql_router_reconcile','mysql_router_cancel_original','mysql_router_acknowledge'}:
                    try:payload=service.mysql_router(server,action.removeprefix('mysql_router_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_physical_peer','mysql_physical_review','mysql_physical_start','mysql_physical_status','mysql_physical_list','mysql_physical_cancel','mysql_physical_reconcile','mysql_physical_output',
                                'mysql_physical_cutover_review','mysql_physical_cutover_start','mysql_physical_cutover_status','mysql_physical_cutover_cancel','mysql_physical_cutover_list','mysql_physical_cutover_reconcile','mysql_physical_cutover_observe_utilities',
                                'mysql_physical_retention_pin','mysql_physical_retention_review','mysql_physical_retention_start','mysql_physical_retention_status','mysql_physical_retention_reconcile','mysql_physical_retention_abandon',
                                'mysql_physical_retention_batch_review','mysql_physical_retention_batch_list','mysql_physical_retention_batch_status','mysql_physical_retention_batch_advance','mysql_physical_retention_batch_resume','mysql_physical_retention_batch_reconcile','mysql_physical_retention_batch_cancel',
                                'mysql_physical_retention_schedule_review','mysql_physical_retention_schedule_list','mysql_physical_retention_schedule_status','mysql_physical_retention_schedule_enable','mysql_physical_retention_schedule_disable','mysql_physical_retention_schedule_scan','mysql_physical_retention_schedule_rotate',
                                'mysql_physical_check_schedule_review','mysql_physical_check_schedule_list','mysql_physical_check_schedule_status','mysql_physical_check_schedule_enable','mysql_physical_check_schedule_disable','mysql_physical_check_schedule_scan','mysql_physical_check_schedule_rotate','mysql_physical_check_schedule_occurrences','mysql_physical_check_schedule_occurrence','mysql_physical_check_schedule_release',
                                'mysql_physical_backup_schedule_review','mysql_physical_backup_schedule_list','mysql_physical_backup_schedule_status','mysql_physical_backup_schedule_enable','mysql_physical_backup_schedule_disable','mysql_physical_backup_schedule_scan','mysql_physical_backup_schedule_rotate','mysql_physical_backup_schedule_occurrences','mysql_physical_backup_schedule_occurrence','mysql_physical_backup_schedule_release',
                                'mysql_physical_connection_review','mysql_physical_connection_connect','mysql_physical_connection_status','mysql_physical_connection_detach','mysql_physical_connection_info'}:
                    try: payload=service.mysql_physical(server,action.removeprefix('mysql_physical_'),data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_instance_backup_review','mysql_instance_backup_start','mysql_instance_backup_status',
                                'mysql_instance_backup_list','mysql_instance_backup_observe_source_locks','mysql_instance_backup_cancel','mysql_instance_backup_reconcile','mysql_instance_backup_cleanup_script',
                                'mysql_instance_backup_files','mysql_instance_backup_remove_artifact','mysql_instance_backup_removal_reconcile','mysql_instance_backup_pin'}:
                    try: payload = service.mysql_instance_backup(server, action.removeprefix('mysql_instance_backup_'), data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_instance_restore_review','mysql_instance_restore_start','mysql_instance_restore_status',
                                'mysql_instance_restore_list','mysql_instance_restore_cancel', 'mysql_instance_restore_observe_utilities','mysql_instance_restore_sources',
                                'mysql_instance_restore_backups','mysql_instance_restore_inspect','mysql_instance_restore_reconcile','mysql_instance_restore_acknowledge'}:
                    try: payload = service.mysql_instance_restore(server, action.removeprefix('mysql_instance_restore_'), data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_instance_acceptance_review','mysql_instance_acceptance_start','mysql_instance_acceptance_status',
                                'mysql_instance_acceptance_list','mysql_instance_acceptance_observe_utilities','mysql_instance_acceptance_cancel','mysql_instance_acceptance_reconcile','mysql_instance_acceptance_acknowledge'}:
                    try: payload = service.mysql_instance_acceptance(server, action.removeprefix('mysql_instance_acceptance_'), data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_sandbox_catalog','mysql_sandbox_inspect','mysql_sandbox_review','mysql_sandbox_start',
                                'mysql_sandbox_status','mysql_sandbox_list','mysql_sandbox_cancel','mysql_sandbox_reconcile','mysql_sandbox_acknowledge'}:
                    try: payload = service.mysql_sandbox(server, action.removeprefix('mysql_sandbox_'), data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_topology_catalog','mysql_topology_inspect','mysql_topology_inspect_native','mysql_topology_members',
                                'mysql_topology_review','mysql_topology_start','mysql_topology_status','mysql_topology_list',
                                'mysql_topology_cancel','mysql_topology_reconcile','mysql_topology_acknowledge'}:
                    try: payload = service.mysql_topology(server, action.removeprefix('mysql_topology_'), data.get('request'))
                    except ProviderWorkspaceError as error: return bad_request(errormsg=str(error))
                elif action in {'mysql_clone_review','mysql_clone_start','mysql_clone_status','mysql_clone_list','mysql_clone_cancel','mysql_clone_reconcile','mysql_clone_donors'}:
                    try:
                        payload=service.mysql_clone(server,action.removeprefix('mysql_clone_'),data.get('request'))
                    except ProviderWorkspaceError as error:
                        return bad_request(errormsg=str(error))
                elif action in {'mysql_binlog_backup_protection_list','mysql_binlog_backup_protection_review_retire','mysql_binlog_backup_protection_retire',
                                'mysql_binlog_recovery_chain_list','mysql_binlog_recovery_chain_review','mysql_binlog_recovery_chain_activate',
                                'mysql_binlog_recovery_chain_review_retire','mysql_binlog_recovery_chain_retire',
                                'mysql_binlog_source_reset_catalog','mysql_binlog_source_reset_review','mysql_binlog_source_reset_start',
                                'mysql_binlog_source_reset_status','mysql_binlog_source_reset_cancel','mysql_binlog_source_reset_list','mysql_binlog_source_reset_reconcile',
                                'mysql_binlog_source_purge_catalog','mysql_binlog_source_purge_review','mysql_binlog_source_purge_start',
                                'mysql_binlog_source_purge_status','mysql_binlog_source_purge_cancel','mysql_binlog_source_purge_list','mysql_binlog_source_purge_reconcile',
                                'mysql_binlog_catalog','mysql_binlog_review','mysql_binlog_start','mysql_binlog_status',
                                'mysql_binlog_list','mysql_binlog_cancel','mysql_binlog_reconcile','mysql_binlog_files','mysql_binlog_remove_artifact',
                                'mysql_binlog_pin','mysql_binlog_removal_reconcile','mysql_binlog_retention_list','mysql_binlog_retention_status',
                                'mysql_binlog_retention_cancel','mysql_binlog_retention_review','mysql_binlog_retention_start','mysql_binlog_retention_reconcile',
                                'mysql_binlog_retention_schedule_review','mysql_binlog_retention_schedule_enable','mysql_binlog_retention_schedule_disable',
                                'mysql_binlog_retention_schedule_list','mysql_binlog_retention_schedule_status','mysql_binlog_retention_schedule_scan'}:
                    try:payload=service.mysql_binlog(server,action.removeprefix('mysql_binlog_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_binlog_capture_catalog','mysql_binlog_capture_review','mysql_binlog_capture_start','mysql_binlog_capture_status',
                                'mysql_binlog_capture_list','mysql_binlog_capture_cancel','mariadb_binlog_capture_catalog','mariadb_binlog_capture_review',
                                'mariadb_binlog_capture_start','mariadb_binlog_capture_status','mariadb_binlog_capture_list','mariadb_binlog_capture_cancel',
                                'mysql_binlog_capture_reconcile_writer','mariadb_binlog_capture_reconcile_writer',
                                'mysql_binlog_capture_checkpoint_catalog','mysql_binlog_capture_checkpoint_inspect',
                                'mariadb_binlog_capture_checkpoint_catalog','mariadb_binlog_capture_checkpoint_inspect',
                                'mysql_binlog_capture_tail_catalog','mysql_binlog_capture_tail_review','mysql_binlog_capture_tail_start',
                                'mariadb_binlog_capture_tail_catalog','mariadb_binlog_capture_tail_review','mariadb_binlog_capture_tail_start',
                                'mysql_binlog_capture_cleanup_catalog','mysql_binlog_capture_cleanup_review','mysql_binlog_capture_cleanup_start',
                                'mysql_binlog_capture_cleanup_status','mysql_binlog_capture_cleanup_cancel','mysql_binlog_capture_cleanup_list',
                                'mysql_binlog_capture_cleanup_reconcile',
                                'mariadb_binlog_capture_cleanup_catalog','mariadb_binlog_capture_cleanup_review','mariadb_binlog_capture_cleanup_start',
                                'mariadb_binlog_capture_cleanup_status','mariadb_binlog_capture_cleanup_cancel','mariadb_binlog_capture_cleanup_list',
                                'mariadb_binlog_capture_cleanup_reconcile'}:
                    family='mariadb' if action.startswith('mariadb_') else 'mysql'
                    try:payload=service.continuous_binlog(server,action.removeprefix(family+'_binlog_capture_'),data.get('request'),family)
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_raw_binlog_catalog','mysql_raw_binlog_review','mysql_raw_binlog_start','mysql_raw_binlog_status',
                                'mysql_raw_binlog_list','mysql_raw_binlog_cancel','mysql_raw_binlog_reconcile','mysql_raw_binlog_files','mysql_raw_binlog_remove_artifact',
                                'mysql_raw_binlog_pin','mysql_raw_binlog_removal_reconcile','mysql_raw_binlog_retention_list','mysql_raw_binlog_retention_status',
                                'mysql_raw_binlog_retention_cancel','mysql_raw_binlog_retention_review','mysql_raw_binlog_retention_start','mysql_raw_binlog_retention_reconcile',
                                'mysql_raw_binlog_retention_schedule_review','mysql_raw_binlog_retention_schedule_enable','mysql_raw_binlog_retention_schedule_disable',
                                'mysql_raw_binlog_retention_schedule_list','mysql_raw_binlog_retention_schedule_status','mysql_raw_binlog_retention_schedule_scan'}:
                    try:payload=service.mysql_raw_binlog(server,action.removeprefix('mysql_raw_binlog_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mysql_binlog_replay_sources','mysql_binlog_replay_archives','mysql_binlog_replay_boundaries','mysql_binlog_replay_inspect',
                                'mysql_binlog_replay_review','mysql_binlog_replay_start','mysql_binlog_replay_status',
                                'mysql_binlog_replay_list','mysql_binlog_replay_cancel','mysql_binlog_replay_observe_utilities','mysql_binlog_replay_reconcile','mysql_binlog_replay_acknowledge'}:
                    try:payload=service.mysql_binlog_replay(server,action.removeprefix('mysql_binlog_replay_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_binlog_replay_sources','mariadb_binlog_replay_archives','mariadb_binlog_replay_inspect',
                                'mariadb_binlog_replay_review','mariadb_binlog_replay_start','mariadb_binlog_replay_status',
                                'mariadb_binlog_replay_list','mariadb_binlog_replay_cancel','mariadb_binlog_replay_reconcile','mariadb_binlog_replay_acknowledge'}:
                    try:payload=service.mariadb_binlog_replay(server,action.removeprefix('mariadb_binlog_replay_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_binlog_catalog','mariadb_binlog_review','mariadb_binlog_start','mariadb_binlog_status',
                                'mariadb_binlog_list','mariadb_binlog_cancel','mariadb_binlog_reconcile','mariadb_binlog_files','mariadb_binlog_remove_artifact',
                                'mariadb_binlog_pin','mariadb_binlog_removal_reconcile',
                                'mariadb_binlog_retention_evaluate','mariadb_binlog_retention_list','mariadb_binlog_retention_status',
                                'mariadb_binlog_retention_cancel','mariadb_binlog_retention_review','mariadb_binlog_retention_start','mariadb_binlog_retention_reconcile',
                                'mariadb_binlog_hold_list','mariadb_binlog_hold_record_uncertain','mariadb_binlog_hold_review_retire','mariadb_binlog_hold_retire',
                                'mariadb_binlog_recovery_chain_list','mariadb_binlog_recovery_chain_review','mariadb_binlog_recovery_chain_activate',
                                'mariadb_binlog_recovery_chain_review_retire','mariadb_binlog_recovery_chain_retire'}:
                    try:payload=service.mariadb_binlog(server,action.removeprefix('mariadb_binlog_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_physical_inspect','mariadb_physical_review','mariadb_physical_start','mariadb_physical_status',
                                'mariadb_physical_list','mariadb_physical_cancel','mariadb_physical_reconcile','mariadb_physical_stop_recovery',
                                'mariadb_physical_cutover_review','mariadb_physical_cutover_start','mariadb_physical_cutover_status',
                                'mariadb_physical_cutover_list','mariadb_physical_cutover_rollback'}:
                    try:payload=service.mariadb_physical(server,action.removeprefix('mariadb_physical_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_host_inspect_config','mariadb_host_validate_config','mariadb_host_service_status',
                                'mariadb_host_verify_readiness','mariadb_host_review','mariadb_host_start','mariadb_host_status',
                                'mariadb_host_list','mariadb_host_rollback_config'}:
                    try:payload=service.mariadb_host(server,action.removeprefix('mariadb_host_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_upgrade_inspect_source','mariadb_upgrade_preflight','mariadb_upgrade_review',
                                'mariadb_upgrade_start','mariadb_upgrade_status','mariadb_upgrade_list',
                                'mariadb_upgrade_reconcile','mariadb_upgrade_rollback','mariadb_upgrade_stop_target'}:
                    try:payload=service.mariadb_upgrade(server,action.removeprefix('mariadb_upgrade_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'mariadb_galera_inspect','mariadb_galera_inspect_grastate','mariadb_galera_inspect_cluster',
                                'mariadb_galera_review','mariadb_galera_start','mariadb_galera_status','mariadb_galera_list'}:
                    try:payload=service.mariadb_galera(server,action.removeprefix('mariadb_galera_'),data.get('request'))
                    except ProviderWorkspaceError as error:return bad_request(errormsg=str(error))
                elif action in {'postgresql_schema_review', 'postgresql_schema_apply', 'postgresql_schema_receipt'}:
                    payload = service.postgresql_schema_application(server, action, data.get('request'))
                elif action == 'postgresql_relational_review':
                    payload = service.postgresql_relational_review(server, data.get('request'))
                elif action == 'sqlite_relational_review':
                    payload = service.sqlite_relational_review(server, data.get('request'))
                elif action == 'duckdb_relational_review':
                    payload = service.duckdb_relational_review(server, data.get('request'))
                elif action == 'firebird_catalog_export':
                    payload = service.export_firebird_catalog(server, data.get('request'))
                elif action == 'firebird_registered_catalog':
                    payload = service.capture_firebird_registered_catalog(server, data.get('request'))
                elif action in {'firebird_design_read', 'firebird_design_save'}:
                    payload = service.firebird_design_asset(server, action.removeprefix('firebird_design_'), data.get('request'))
                elif action == 'ddn_design_merge':
                    from pgadmin.cdeadmin.workspace.design_conversion import merge_design
                    try:
                        payload = merge_design(data.get('request'))
                    except ValueError as error:
                        return bad_request(errormsg=str(error))
                elif action == 'firebird_relational_review':
                    payload = service.firebird_relational_review(server, data.get('request'))
                elif action == 'firebird_data_import_plan':
                    payload = service.plan_firebird_data_import(server, data.get('request'))
                elif action == 'firebird_data_export':
                    payload = service.export_firebird_data(server, data.get('request'))
                elif action == 'firebird_sql_export':
                    payload = service.export_firebird_sql(server, data.get('request'))
                elif action == 'firebird_catalog_compare':
                    payload = service.compare_firebird_catalog(server, data.get('request'))
                elif action == 'firebird_schema_plan':
                    payload = service.plan_firebird_schema(server, data.get('request'))
                elif action in {'firebird_schema_review', 'firebird_schema_apply', 'firebird_schema_receipt'}:
                    payload = service.firebird_schema_application(server, action, data.get('request'))
                elif action == 'resource_inspect':
                    payload = service.inspect_resource(
                        server, data.get('request') or {}
                    )
                elif action == 'browse_source':
                    payload = service.browse_source(
                        server, data.get('request') or {}
                    )
                elif action == 'native_forms':
                    payload = service.native_forms(
                        server, data.get('request') or {}
                    )
                elif action == 'catalog_diagram':
                    payload = service.catalog_diagram(
                        server, data.get('request') or {}
                    )
                elif action == 'catalog_model':
                    payload = service.catalog_model(
                        server, data.get('request') or {}
                    )
                elif action == 'sql_builder':
                    payload = service.sql_builder(
                        server, data.get('request') or {}
                    )
                elif action == 'resource_refresh':
                    payload = service.refresh_resources(
                        server, data.get('request') or {}
                    )
                elif action == 'visual_admin_validate':
                    payload = service.validate_visual_admin(
                        server, data.get('request')
                    )
                elif action == 'visual_admin_plan':
                    payload = service.plan_visual_admin(
                        server, data.get('request')
                    )
                elif action == 'firebird_recovery_targets':
                    if profile['profile_id'] not in {
                            'firebird-native', 'firebird-embedded'}:
                        raise ProviderWorkspaceError(
                            'Firebird recovery workspace required')
                    choices = []
                    for candidate in Server.query.filter_by(
                            user_id=current_user.id).all():
                        endpoint = getattr(candidate, 'endpoint_profile', None)
                        if getattr(endpoint, 'profile_id', None) not in {
                                'firebird-native', 'firebird-embedded'}:
                            continue
                        catalog = service.endpoint_service.database_catalog(
                            candidate)
                        choices.append({
                            'server_id': candidate.id, 'name': candidate.name,
                            'targets': [{key: item[key] for key in (
                                'target_id', 'display_name', 'database')}
                                for item in catalog.get('targets', [])],
                        })
                    payload = {'endpoints': choices}
                elif action in {
                        'firebird_recovery_preview', 'firebird_recovery_apply',
                        'firebird_recovery_status'}:
                    from pgadmin.cdeadmin.providers.firebird import (
                        recovery_groups,
                    )

                    def owned_participant(identifier):
                        return Server.query.filter_by(
                            id=identifier, user_id=current_user.id).first()

                    try:
                        payload = service.firebird_recovery_action(
                            server, action, data.get('request'),
                            owned_participant)
                    except recovery_groups.RecoveryGroupError as exc:
                        return bad_request(errormsg=str(exc))
                elif action == 'visual_admin_apply':
                    payload = service.apply_visual_admin(
                        server, data.get('request')
                    )
                elif action == 'visual_admin_bulk_plan':
                    payload = service.plan_visual_admin_bulk(
                        server, data.get('request') or {}
                    )
                elif action == 'visual_admin_bulk_apply':
                    payload = service.apply_visual_admin_bulk(
                        server, data.get('request') or {}
                    )
                elif action == 'visual_admin_rows':
                    payload = service.read_visual_admin_rows(
                        server, data.get('request')
                    )
                elif action == 'visual_admin_rows_cancel':
                    payload = service.cancel_visual_admin_rows(
                        server, data.get('request')
                    )
                elif action == 'data_surface_action':
                    payload = service.data_surface_action(
                        server, data.get('request') or {}
                    )
                elif action == 'sql_surface_action':
                    payload = service.sql_surface_action(
                        server, data.get('request') or {}
                    )
                elif isinstance(action, str) and action.startswith(
                    'visual_admin_operation_'
                ):
                    payload = service.visual_admin_operation_action(
                        server, action, data.get('request') or {}
                    )
                elif isinstance(action, str) and action.startswith(
                    'semantic_'
                ):
                    payload = service.semantic_model_action(
                        server, action, data.get('request') or {}
                    )
                elif isinstance(action, str) and action.startswith('bi_'):
                    payload = service.bi_action(
                        server, action, data.get('request') or {}
                    )
                elif isinstance(action, str) and action.startswith(
                    'report_scheduler_'
                ):
                    payload = service.report_scheduler_action(
                        server, action, data.get('request') or {}
                    )
                else:
                    raise ProviderWorkspaceError(
                        'workspace action is unavailable'
                    )
        except (EndpointRegistrationError,
                ProviderNavigatorError) as exc:
            db.session.rollback()
            response = make_json_response(
                status=409, success=0, errormsg=str(exc)
            )
            response.headers['Cache-Control'] = 'no-store'
            return response
        except (SecretAccessError, RelationalCredentialError):
            response = make_json_response(
                status=401,
                success=0,
                errormsg=gettext(
                    'Endpoint credentials are required to open this '
                    'provider workspace.'
                ),
                info='CREDENTIAL_REQUIRED',
                data={'code': 'CREDENTIAL_REQUIRED', 'gid': gid, 'sid': sid},
            )
            response.headers['Cache-Control'] = 'no-store'
            return response
        except EditorObservationUnavailable as exc:
            response = make_json_response(status=409, success=0, errormsg=str(exc),
                info='MYSQL_EDITOR_OBSERVER_UNAVAILABLE', data={
                    'original_session_commands_sent': 0,
                    'original_diagnostics_preserved': True,
                    'native_errno': exc.native_observer_errno})
            response.headers['Cache-Control'] = 'no-store'
            return response
        except SqlBuilderError as exc:
            # The SQL builder's refusals name the option and the engine's
            # declared reason; they echo only the user's own query model.
            response = make_json_response(
                status=400, success=0, errormsg=str(exc),
                info='SQL_BUILDER_REFUSED')
            response.headers['Cache-Control'] = 'no-store'
            return response
        except VisualAdminExecutionError as exc:
            response = make_json_response(**execution_failure_response(exc, gettext))
            response.headers['Cache-Control'] = 'no-store'
            return response
        except (VisualAdminValidationError, VisualAdminAccessError) as exc:
            from pgadmin.cdeadmin.visual_admin.refusals import response as refusal_response
            from pgadmin.cdeadmin.visual_admin.refusal_log import reasons as refusal_reasons
            from pgadmin.cdeadmin.ui_descriptors import service_for_app as ui_descriptors_for_app
            reference, catalog = None, {}
            try:
                # The reason is kept under a reference for those allowed to read it; the log
                # line names the reference, never the reason, and a failure here never hides the refusal.
                body = request.get_json(silent=True) or {}
                asked = body.get('request') if isinstance(body.get('request'), dict) else {}
                operation = '%s/%s' % (asked.get('resource_kind'), asked.get('operation_id'))
                codes = [row.get('code') for row in getattr(exc, 'errors', ()) if isinstance(row, dict)]
                endpoint = getattr(server, 'endpoint_profile', None)
                reference = refusal_reasons().record(
                    endpoint_id=getattr(endpoint, 'id', None), user_id=current_user.id, operation=operation,
                    message=str(exc), codes=codes)
                current_app.logger.info(
                    'Refusal %s: operation=%s endpoint=%s codes=%s', reference, operation,
                    getattr(endpoint, 'id', None), ','.join(str(code) for code in codes))
                catalog = ui_descriptors_for_app(current_app).refusal_messages(profile['engine_id'])
            except Exception:
                current_app.logger.warning('Refusal reason could not be recorded', exc_info=True)
            response = make_json_response(**refusal_response(exc, reference, catalog))
            response.headers['Cache-Control'] = 'no-store'
            return response
        except (
            ProviderWorkspaceError,
            ProviderPermissionError,
            ProviderUnavailableError,
            DataStudioError,
            ResourceGraphError,
            ResultRegistryError,
            ReportDeliveryError,
            ReportSchedulerError,
            VisualAdminError,
            SemanticModelError,
        ):
            current_app.logger.exception(
                'ScratchBird Studio provider workspace request failed'
            )
            response = make_json_response(
                status=400,
                success=0,
                errormsg=gettext(
                    'The provider workspace request could not be completed.'
                ),
            )
            response.headers['Cache-Control'] = 'no-store'
            return response
        except Exception:
            current_app.logger.exception(
                'ScratchBird Studio provider workspace adapter failed'
            )
            response = make_json_response(
                status=502,
                success=0,
                errormsg=gettext(
                    'The endpoint provider did not complete the request.'
                ),
            )
            response.headers['Cache-Control'] = 'no-store'
            return response
        response = make_json_response(data=payload)
        response.headers['Cache-Control'] = 'no-store'
        return response

    def connect_status(self, gid, sid):
        """Check and return the connection status."""
        server = get_server(sid)
        if server is None:
            return make_json_response(
                status=410, success=0,
                errormsg=self.not_found_error_msg()
            )
        profile = _cde_registration(server)
        if profile['workflow'] == 'provider_endpoint':
            runtime = server.endpoint_profile.runtime_identity
            effective_state = _effective_verification_state(server)
            return make_json_response(data={
                'icon': server_icon_and_background(
                    False, None, server, effective_state
                ),
                'connected': False,
                'cde_endpoint': True,
                'cde_profile_id': profile['profile_id'],
                'runtime_verification_state': effective_state,
                'verified_runtime_family': runtime.verified_runtime_family,
                'verified_runtime_version': runtime.verified_runtime_version,
                'version_support': _version_support(server),
            })
        manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
        conn = manager.connection()
        connected = conn.connected()
        in_recovery = None
        wal_paused = None
        errmsg = None
        replication_type = None
        if connected:
            status, result, in_recovery, wal_paused =\
                recovery_state(conn, manager.version)

            if not status:
                connected = False
                manager.release()
                errmsg = "{0} : {1}".format(server.name, result)

            replication_type = get_replication_type(conn, manager.version)

        return make_json_response(
            data={
                'icon': server_icon_and_background(connected, manager, server),
                'connected': connected,
                'replication_type': replication_type,
                'in_recovery': in_recovery,
                'wal_pause': wal_paused,
                'server_type': manager.server_type if connected else "pg",
                'user': manager.user_info if connected else None,
                'errmsg': errmsg
            }
        )

    def is_prompt_tunnel_password(self, server):
        """
        This function will check whether to prompt tunnel password or not.
        """
        prompt_tunnel_password = True
        # In case of identity file check the value of tunnel_prompt_password.
        if server.tunnel_password is not None or \
            (server.tunnel_identity_file is not None and
             server.tunnel_prompt_password != 1):
            prompt_tunnel_password = False

        return prompt_tunnel_password

    def connect(self, gid, sid, is_qt=False, server=None):
        """
        Connect the Server and return the connection object.
        Verification Process before Connection:
            Verify requested server.

            Check the server password is already been stored in the
            database or not.
            If Yes, connect the server and return connection.
            If No, Raise HTTP error and ask for the password.

            In case of 'Save Password' request from user, encrypted Password
            will be stored in the respected server database and
            establish the connection OR just connect the server and do not
            store the password.
        """
        current_app.logger.info(
            'Connection Request for server#{0}'.format(sid)
        )

        # In case of Workspace layout ad-hoc server maybe pass to this
        # function in that case no need to fetch the server detail based on
        # sid.
        if server is None:
            server = get_server(sid)

        if server is None:
            return bad_request(self.not_found_error_msg())

        if _cde_registration(server)['workflow'] == 'provider_endpoint':
            return bad_request(gettext(
                'Provider endpoints must use the ScratchBird Studio endpoint '
                'verification and workspace path.'
            ))

        shared_server = None
        if _is_non_owner(server):
            shared_server = ServerModule.get_shared_server(server, gid)
            server = ServerModule.get_shared_server_properties(server,
                                                               shared_server)

        # Return if username is blank and the server is shared
        if server.username is None and not server.service and \
                server.shared:
            return make_json_response(
                status=200,
                success=0,
                errormsg=gettext(
                    "Please enter the server details to connect")
            )
        if current_user and hasattr(current_user, 'id'):
            # Fetch User Details.
            user = User.query.filter_by(id=current_user.id).first()
            if user is None:
                return unauthorized(gettext(UNAUTH_REQ))
        else:
            return unauthorized(gettext(UNAUTH_REQ))

        data = None
        if request.form:
            data = request.form
        elif request.data:
            data = json.loads(request.data)

        if data is None:
            data = {}

        password = None
        passfile = None
        tunnel_password = None
        save_password = False
        save_tunnel_password = False
        prompt_password = False
        prompt_tunnel_password = False

        # Connect the Server
        manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
        # Update the manager with the server details if not connected and
        # the API call is not made from SQL Editor or View/Edit Data tool
        if not manager.connection().connected() and not is_qt:
            manager.update(server)
            # Re-suppress passexec after update() which rebuilds
            # from the (overlaid) server object.  Belt-and-suspenders:
            # the overlay already defaults passexec to None, but this
            # guards against direct DB edits.
            if _is_non_owner(server):
                manager.passexec = None
        conn = manager.connection()

        # Get enc key
        crypt_key_present, crypt_key = get_crypt_key()
        if not crypt_key_present:
            raise CryptKeyMissing

        # If server using SSH Tunnel
        if server.use_ssh_tunnel:
            if 'tunnel_password' not in data and \
                    server.tunnel_password is None:
                prompt_tunnel_password = self.is_prompt_tunnel_password(server)
            elif 'tunnel_password' not in data and \
                    server.tunnel_password is not None:
                tunnel_password = server.tunnel_password
            else:
                tunnel_password = data['tunnel_password'] \
                    if 'tunnel_password' in data else ''
                save_tunnel_password = data['save_tunnel_password'] \
                    if tunnel_password and 'save_tunnel_password' in data \
                    else False
                # Encrypt the password before saving with user's login
                # password key.
                try:
                    tunnel_password = encrypt(tunnel_password, crypt_key) \
                        if tunnel_password is not None else \
                        server.tunnel_password
                except Exception as e:
                    current_app.logger.exception(e)
                    return internal_server_error(errormsg=str(e))
        if 'password' not in data and (server.kerberos_conn is False or
                                       server.kerberos_conn is None):

            passfile_param = None
            if hasattr(server, 'connection_params') and \
                    'passfile' in server.connection_params:
                passfile_param = server.connection_params['passfile']

            conn_passwd = getattr(conn, 'password', None)
            if conn_passwd is None and not server.save_password and \
                    passfile_param is None and \
                    server.passexec_cmd is None and \
                    server.service is None:
                prompt_password = True
            elif passfile_param and passfile_param != '' and \
                    get_complete_file_path(passfile_param):
                passfile = passfile_param
            else:
                password = conn_passwd or server.password
        else:
            password = data['password'] if 'password' in data else None
            save_password = data['save_password']\
                if 'save_password' in data else False

            try:
                # Encrypt the password before saving with user's login
                # password key.
                password = encrypt(password, crypt_key) \
                    if password is not None else server.password
            except Exception as e:
                current_app.logger.exception(e)
                return internal_server_error(errormsg=str(e))

        # Check do we need to prompt for the database server or ssh tunnel
        # password or both. Return the password template in case password is
        # not provided, or password has not been saved earlier.
        if prompt_password or prompt_tunnel_password:
            return self.get_response_for_password(
                server, 428, prompt_password, prompt_tunnel_password)

        # Check whether to prompt for the tunnel password in case if
        # password is saved in server object or in data.
        prompt_tunnel_password = self.is_prompt_tunnel_password(server)

        try:
            status, errmsg = conn.connect(
                password=password,
                passfile=passfile,
                tunnel_password=tunnel_password,
                server_types=ServerType.types()
            )
        except Exception as e:
            return self.get_response_for_password(
                server, 401, not server.save_password, prompt_tunnel_password,
                getattr(e, 'message', str(e)))

        if not status:
            current_app.logger.error(
                "Could not connect to server(#{0}) - '{1}'.\nError: {2}"
                .format(server.id, server.name, errmsg)
            )
            if errmsg.find('Ticket expired') != -1:
                return internal_server_error(errmsg)

            return self.get_response_for_password(
                server, 401, not server.save_password,
                prompt_tunnel_password, errmsg)
        else:
            if save_password and config.ALLOW_SAVE_PASSWORD:
                try:
                    # 1 is True in SQLite as no boolean type
                    if _is_non_owner(server):
                        setattr(shared_server, 'save_password', 1)
                    else:
                        setattr(server, 'save_password', 1)

                    # Save the encrypted password using the user's login
                    # password key, if there is any password to save
                    if password:
                        if _is_non_owner(server):
                            setattr(shared_server, 'password', password)
                        else:
                            setattr(server, 'password', password)
                    db.session.commit()
                except Exception as e:
                    # Release Connection
                    current_app.logger.exception(e)
                    manager.release(database=server.maintenance_db)
                    conn = None

                    return internal_server_error(errormsg=str(e))

            if save_tunnel_password and config.ALLOW_SAVE_TUNNEL_PASSWORD:
                try:
                    # Save the encrypted tunnel password.
                    if _is_non_owner(server):
                        setattr(shared_server, 'tunnel_password',
                                tunnel_password)
                    else:
                        setattr(server, 'tunnel_password', tunnel_password)
                    db.session.commit()
                except Exception as e:
                    # Release Connection
                    current_app.logger.exception(e)
                    manager.release(database=server.maintenance_db)
                    conn = None

                    return internal_server_error(errormsg=str(e))

            current_app.logger.info('Connection Established for server: \
                %s - %s' % (server.id, server.name))
            # Owner decision 2026-11-10 (M2 option 1): the inherited
            # Connect is the verification of a PostgreSQL registration, so
            # record the observed runtime on its endpoint identity. The
            # connection stands whether or not this bookkeeping succeeds.
            try:
                record_inherited_connect(server, manager.version, db.session)
            except Exception:
                db.session.rollback()
                current_app.logger.exception(
                    'Could not record the PostgreSQL runtime for server#%s',
                    server.id)
            # Update the recovery and wal pause option for the server
            # if connected successfully
            _, _, in_recovery, wal_paused =\
                recovery_state(conn, manager.version)

            replication_type = get_replication_type(conn, manager.version)

            return make_json_response(
                success=1,
                errormsg=errmsg,
                info=gettext("Server connected."),
                data={
                    "sid": server.id,
                    "did": manager.did,
                    'icon': server_icon_and_background(True, manager, server),
                    'connected': True,
                    'server_type': manager.server_type,
                    'replication_type': replication_type,
                    'type': manager.server_type,
                    'version': manager.version,
                    'db': manager.db,
                    'user': manager.user_info,
                    'in_recovery': in_recovery,
                    'wal_pause': wal_paused,
                    'is_password_saved': bool(server.save_password),
                    'is_tunnel_password_saved': True
                    if server.tunnel_password is not None else False,
                    'is_kerberos_conn': bool(server.kerberos_conn),
                    'gss_authenticated': manager.gss_authenticated
                }
            )

    def disconnect(self, gid, sid):
        """Disconnect the Server."""

        server = get_server(sid)
        if server is None:
            return bad_request(self.not_found_error_msg())

        disconnect_profile = _cde_registration(server)
        if (disconnect_profile['workflow'] == 'provider_endpoint' and
                disconnect_profile['engine_id'] in {'firebird', 'mysql'}):
            if _is_non_owner(server):
                return forbidden(errormsg=gettext(
                    'Only the endpoint owner can disconnect its credentials.'))
            try:
                endpoint_service_for_app(current_app).disconnect_server(server)
            except EndpointRegistrationError as exc:
                return make_json_response(
                    status=409, success=0, errormsg=str(exc))
            return make_json_response(
                success=1, info=gettext('Endpoint disconnected.'), data={
                    'icon': server_icon_and_background(
                        False, None, server, 'unverified'),
                    'connected': False,
                    'runtime_verification_state': 'unverified'})

        # Release Connection
        manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
        try:
            status = endpoint_service_for_app(current_app).release_native_connections(
                server, manager.release)
        except EndpointRegistrationError as exc:
            return make_json_response(status=409, success=0, errormsg=str(exc))

        if not status:
            return unauthorized(gettext("Server could not be disconnected."))
        else:
            # Check if any psql terminal is running for the current disconnecting
            # server. If any terminate the psql tool connection.
            if 'sid_soid_mapping' in current_app.config and str(sid) in \
                    current_app.config['sid_soid_mapping'] and \
                    str(sid) in current_app.config['sid_soid_mapping']:
                for i in current_app.config['sid_soid_mapping'][str(sid)]:
                    sio.emit('disconnect-psql', namespace='/pty', to=i)
            return make_json_response(
                success=1,
                info=gettext("Server disconnected."),
                data={
                    'icon': server_icon_and_background(False, manager, server),
                    'connected': False
                }
            )

    def reload_configuration(self, gid, sid):
        """Reload the server configuration"""

        # Reload the server configurations
        manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
        conn = manager.connection()

        if conn.connected():
            # Execute the command for reload configuration for the server
            status, _ = conn.execute_scalar(
                "SELECT pg_catalog.pg_reload_conf();"
            )

            if not status:
                return internal_server_error(
                    gettext("Could not reload the server configuration.")
                )
            else:
                return make_json_response(data={
                    'status': True,
                    'result': gettext('Server configuration reloaded.')
                })

        else:
            return make_json_response(data={
                'status': False,
                'result': SERVER_CONNECTION_CLOSED})

    def create_restore_point(self, gid, sid):
        """
        This method will create named restore point

        Args:
            gid: Server group ID
            sid: Server ID

        Returns:
            None
        """
        try:
            data = None
            if request.form:
                data = request.form
            elif request.data:
                data = json.loads(request.data)
            restore_point_name = data['value'] if data else None
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()

            # Execute SQL to create named restore point. The name is
            # passed as a bound parameter rather than string-formatted
            # into the SQL, so a malicious value cannot escape the
            # quoted literal and inject additional statements.
            if conn.connected():
                if restore_point_name:
                    status, res = conn.execute_scalar(
                        "SELECT pg_catalog.pg_create_restore_point(%s);",
                        (restore_point_name,)
                    )
                    if not status:
                        return internal_server_error(
                            errormsg=str(res)
                        )

                return make_json_response(
                    data={
                        'status': 1,
                        'result': gettext(
                            'Named restore point created: {0}').format(
                                restore_point_name)
                    })

        except Exception as e:
            current_app.logger.error(gettext(
                'Named restore point creation failed ({0})').format(
                    str(e))
            )
            return internal_server_error(errormsg=str(e))

    def change_password(self, gid, sid):
        """
        This function is used to change the password of the
        Database Server.

        Args:
            gid: Group id
            sid: Server id
        """
        try:
            data = None
            if request.form:
                data = request.form
            elif request.data:
                data = json.loads(request.data)

            # Get enc key
            crypt_key_present, crypt_key = get_crypt_key()
            if not crypt_key_present:
                raise CryptKeyMissing

            # Fetch Server Details
            server = get_server(sid, only_owned=False)
            if server is None:
                return bad_request(self.not_found_error_msg())

            # Fetch User Details.
            user = User.query.filter_by(id=current_user.id).first()
            if user is None:
                return unauthorized(gettext(UNAUTH_REQ))

            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()
            is_passfile = False

            # If there is no password found for the server
            # then check for pgpass file
            if not server.password and not manager.password and \
                hasattr(server, 'connection_params') and \
                'passfile' in server.connection_params and \
                manager.get_connection_param_value('passfile') and \
                server.connection_params['passfile'] == \
                    manager.get_connection_param_value('passfile'):
                is_passfile = True

            # Check for password only if there is no pgpass file used
            if not is_passfile and data and \
                    ('password' not in data or data['password'] == ''):
                return make_json_response(
                    status=400,
                    success=0,
                    errormsg=gettext(
                        "Could not find the required parameter(s)."
                    )
                )

            if data and ('newPassword' not in data or
                         data['newPassword'] == '' or
                         'confirmPassword' not in data or
                         data['confirmPassword'] == ''):
                return make_json_response(
                    status=400,
                    success=0,
                    errormsg=gettext(
                        "Could not find the required parameter(s)."
                    )
                )

            if data['newPassword'] != data['confirmPassword']:
                return make_json_response(
                    status=200,
                    success=0,
                    errormsg=gettext(
                        "Passwords do not match."
                    )
                )

            # Check against old password only if no pgpass file
            if not is_passfile:
                decrypted_password = decrypt(manager.password, crypt_key)
                if isinstance(decrypted_password, bytes):
                    decrypted_password = decrypted_password.decode()
                password = data['password']

                # Validate old password before setting new.
                if password != decrypted_password:
                    return unauthorized(gettext("Incorrect password."))

            # Hash new password before saving it.
            password = conn.pq_encrypt_password_conn(data['newPassword'],
                                                     manager.user)
            if password is None:
                return internal_server_error(errormsg="Unable to"
                                                      " change the password.")

            SQL = render_template(
                "/servers/sql/#{0}#/change_password.sql".format(
                    manager.version),
                conn=conn, _=gettext,
                user=manager.user, encrypted_password=password)

            status, res = conn.execute_scalar(SQL)

            if not status:
                return internal_server_error(errormsg=res)

            # Store password in sqlite only if no pgpass file
            if not is_passfile:
                password = encrypt(data['newPassword'], crypt_key)
                # Check if old password was stored in pgadmin4
                # sqlite database. If yes then update that password.
                # For non-owners of shared servers, check the
                # SharedServer record (not the owner's Server).
                if config.ALLOW_SAVE_PASSWORD:
                    if server.shared and \
                            server.user_id != current_user.id:
                        shared_server = \
                            ServerModule.get_shared_server(
                                server, gid)
                        if shared_server and \
                                shared_server.password is not None:
                            setattr(shared_server, 'password',
                                    password)
                            db.session.commit()
                    elif server.password is not None:
                        setattr(server, 'password', password)
                        db.session.commit()
                # Also update password in connection manager.
                manager.password = password
                manager.update_session()

            return make_json_response(
                status=200,
                success=1,
                info=gettext(
                    "Password changed successfully."
                )
            )

        except Exception as e:
            return internal_server_error(errormsg=str(e))

    def wal_replay(self, sid, pause=True):
        """
        Utility function for wal_replay for resume/pause.
        """
        server = get_server(sid)

        if server is None:
            return make_json_response(
                success=0,
                errormsg=self.not_found_error_msg()
            )

        try:
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()
            msg = None
            # Execute SQL to pause or resume WAL replay
            if conn.connected():
                if pause:
                    sql = "SELECT pg_catalog.pg_xlog_replay_pause();"
                    if manager.version >= 100000:
                        sql = "SELECT pg_catalog.pg_wal_replay_pause();"

                    status, res = conn.execute_scalar(sql)
                    if not status:
                        return internal_server_error(
                            errormsg=str(res)
                        )
                    msg = gettext('WAL replay paused')
                else:
                    sql = "SELECT pg_catalog.pg_xlog_replay_resume();"
                    if manager.version >= 100000:
                        sql = "SELECT pg_catalog.pg_wal_replay_resume();"

                    status, res = conn.execute_scalar(sql)
                    if not status:
                        return internal_server_error(
                            errormsg=str(res)
                        )
                    msg = gettext('WAL replay resumed')
                return make_json_response(
                    success=1,
                    info=msg,
                    data={'in_recovery': True, 'wal_pause': pause}
                )
            return gone(errormsg=gettext('Please connect to the server.'))
        except Exception as e:
            current_app.logger.error(
                'WAL replay pause/resume failed'
            )
            return internal_server_error(errormsg=str(e))

    def resume_wal_replay(self, gid, sid):
        """
        This method will resume WAL replay

        Args:
            gid: Server group ID
            sid: Server ID

        Returns:
            None
        """
        return self.wal_replay(sid, False)

    def pause_wal_replay(self, gid, sid):
        """
        This method will pause WAL replay

        Args:
            gid: Server group ID
            sid: Server ID

        Returns:
            None
        """
        return self.wal_replay(sid, True)

    def check_pgpass(self, gid, sid):
        """
        This function is used to check whether server is connected
        using pgpass file or not

        Args:
            gid: Group id
            sid: Server id
        """
        is_pgpass = False
        server = get_server(sid)

        if server is None:
            return make_json_response(
                success=0,
                errormsg=self.not_found_error_msg()
            )

        try:
            manager = get_driver(PG_DEFAULT_DRIVER).connection_manager(sid)
            conn = manager.connection()
            if not conn.connected():
                return gone(
                    errormsg=gettext('Please connect to the server.')
                )

            if (not server.password or not manager.password) and \
                hasattr(server, 'connection_params') and \
                'passfile' in server.connection_params and \
                manager.get_connection_param_value('passfile') and \
                server.connection_params['passfile'] == \
                    manager.get_connection_param_value('passfile'):
                is_pgpass = True
            return make_json_response(
                success=1,
                data=dict({'is_pgpass': is_pgpass}),
            )
        except Exception as e:
            current_app.logger.error(
                'Unable to fetch pgpass status'
            )
            return internal_server_error(errormsg=str(e))

    def get_response_for_password(self, server, status, prompt_password=False,
                                  prompt_tunnel_password=False, errmsg=None):

        if server.use_ssh_tunnel:
            data = {
                "server_label": server.name,
                "username": server.username,
                "tunnel_username": server.tunnel_username,
                "tunnel_host": server.tunnel_host,
                "tunnel_identity_file": server.tunnel_identity_file,
                "tunnel_keep_alive": server.tunnel_keep_alive,
                "errmsg": errmsg,
                "service": server.service,
                "prompt_tunnel_password": prompt_tunnel_password,
                "prompt_password": prompt_password,
                "allow_save_password":
                    True if config.ALLOW_SAVE_PASSWORD and
                    'allow_save_password' in session and
                    session['allow_save_password'] else False,
                "allow_save_tunnel_password":
                    True if config.ALLOW_SAVE_TUNNEL_PASSWORD and
                    'allow_save_password' in session and
                    session['allow_save_password'] else False
            }
            return make_json_response(
                success=0,
                status=status,
                result=data
            )
        else:
            data = {
                "sid": server.id,
                "server_label": server.name,
                "username": server.username,
                "errmsg": errmsg,
                "service": server.service,
                "prompt_password": True,
                "allow_save_password":
                    True if config.ALLOW_SAVE_PASSWORD and
                    'allow_save_password' in session and
                    session['allow_save_password'] else False
            }
            return make_json_response(
                success=0,
                status=status,
                result=data
            )

    def clear_saved_password(self, gid, sid):
        """
        This function is used to remove database server password stored into
        the pgAdmin's db file.

        :param gid:
        :param sid:
        :return:
        """
        try:
            server = get_server(sid, only_owned=False)
            if server is None:
                return make_json_response(
                    success=0,
                    info=self.not_found_error_msg()
                )

            if _cde_registration(server)['workflow'] == 'provider_endpoint':
                credential_server = (ServerModule.get_shared_server(server, gid)
                                     if _is_non_owner(server) else server)
                endpoint_service_for_app(current_app).clear_saved_credentials(credential_server)
                return make_json_response(success=1,
                    info=gettext('Saved endpoint and registration passwords were cleared.'),
                    data={'is_password_saved': False})

            if _is_non_owner(server):
                shared_server = ServerModule.get_shared_server(
                    server, gid)
                setattr(shared_server, 'password', None)
                if shared_server.save_password:
                    setattr(shared_server, 'save_password', 0)
            else:
                setattr(server, 'password', None)
                if server.save_password:
                    setattr(server, 'save_password', 0)
            if _cde_registration(server)['workflow'] == 'provider_endpoint':
                endpoint_service_for_app(
                    current_app
                ).forget_server_credentials(server)
            db.session.commit()
        except Exception as e:
            current_app.logger.error(
                "Unable to clear saved password.\nError: {0}".format(str(e))
            )

            return internal_server_error(errormsg=str(e))

        return make_json_response(
            success=1,
            info=gettext("The saved password was cleared successfully."),
            data={'is_password_saved': False}
        )

    def clear_sshtunnel_password(self, gid, sid):
        """
        This function is used to remove sshtunnel password stored into
        the pgAdmin's db file.

        :param gid:
        :param sid:
        :return:
        """
        try:
            server = get_server(sid, only_owned=False)
            if server is None:
                return make_json_response(
                    success=0,
                    info=self.not_found_error_msg()
                )

            if _is_non_owner(server):
                shared_server = ServerModule.get_shared_server(
                    server, gid)
                setattr(shared_server, 'tunnel_password', None)
            else:
                setattr(server, 'tunnel_password', None)
            db.session.commit()
        except Exception as e:
            current_app.logger.error(
                "Unable to clear ssh tunnel password."
                "\nError: {0}".format(str(e))
            )

            return internal_server_error(errormsg=str(e))

        return make_json_response(
            success=1,
            info=gettext("The saved password was cleared successfully."),
            data={'is_tunnel_password_saved': False}
        )


SchemaDiffRegistry(blueprint.node_type, ServerNode)
ServerNode.register_node_view(blueprint)
